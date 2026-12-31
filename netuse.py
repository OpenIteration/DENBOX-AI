"""What DENBOX AI does on the internet right now: how fast, and with which address (docs/FLIGHT.md, “The sign beside the plane”).

Every way out leaves a line in `flight/now` for as long as it is open (flight.py, Pass.at): which way it is and the address without what stands behind “?”. This file reads those lines and counts the bytes. It
opens no connection and sees no content. The bytes come from macOS itself (`nettop`), once a second and only while something is open; those of DENBOX AI, of the programs it started and of its browser are
added up, connections inside this Mac are left out. What macOS does for it, such as looking up names, is not in it. When nothing is open, nothing runs: one thread sleeps in macOS until the folder changes."""
import contextlib, ctypes, json, os, pathlib, pty, select, subprocess, threading, time

NETTOP = ['/usr/bin/nettop', '-P', '-x', '-n', '-d', '-t', 'external', '-J', 'bytes_in,bytes_out', '-L', '0', '-s']
STANDING = {'D8', 'D11', 'D14'}   # open for long, mostly without a byte: a browser, a connected program, a terminal
AFTER = 3        # seconds that are still measured after the last connection
KEPT = 12        # addresses that are remembered until the app is closed


def lines(at):
    """The ways that are open now: [dict(way, to, since)], the newest last. A line of a program that is gone is removed."""
    out = []
    for f in at.glob('*.json') if at.is_dir() else ():
        try: pid = int(f.name.split('-')[0]); v = json.loads(f.read_text()); os.kill(pid, 0)
        except (ProcessLookupError, IndexError): f.unlink(missing_ok=True); continue
        except (OSError, ValueError): continue   # just being written or removed
        if isinstance(v, dict) and isinstance(v.get('way'), str) and isinstance(v.get('to'), str): out.append(dict(way=v['way'], to=v['to'][:300], since=f.stat().st_mtime if f.exists() else 0))
    return sorted(out, key=lambda v: v['since'])


class Ours:
    """Which processes belong to this app: those it started, theirs, and those for which macOS holds it responsible, like the network process of its browser."""
    def __init__(self, me=None):
        self.me, self.known, self.parents = me or os.getpid(), {}, {}
        self.owner = getattr(ctypes.CDLL(None), 'responsibility_get_pid_responsible_for_pid', None); self.own = bool(self.owner) and self.owner(self.me) == self.me   # started from a terminal, the terminal is responsible

    def __call__(self, pid):
        if pid not in self.known:
            if len(self.known) > 4000: self.known.clear()
            self.known[pid] = pid == self.me or self.own and self.owner(pid) == self.me or self.child(pid)
        return self.known[pid]

    def child(self, pid):
        if pid not in self.parents: self.parents = {int(a): int(b) for a, b in (l.split() for l in subprocess.run(['/bin/ps', '-axo', 'pid=,ppid='], capture_output=True, text=True).stdout.splitlines())}
        for _ in range(30):
            pid = self.parents.get(pid, 0)
            if pid == self.me: return True
            if pid < 2: return False
        return False


class Meter:
    """tell(view) from a thread of its own whenever there is something new. view: on [dict(way, to)], down and up in bits per second (None: not measured), total [down, up] in bytes, before [dict(to, way, at)]."""
    def __init__(self, at, tell, ours=None, command=NETTOP, clock=time.time):
        self.at, self.tell, self.ours, self.command, self.clock = pathlib.Path(at) / 'now', tell, ours or Ours(), command, clock
        self.on, self.before, self.total, self.rate, self.p, self.pace, self.over, self.said, self.lock = [], [], [0, 0], None, None, 0, threading.Event(), None, threading.Lock()

    def start(self):
        self.at.mkdir(mode=0o700, parents=True, exist_ok=True); lines(self.at); threading.Thread(target=self.look, daemon=True).start(); return self

    def view(self): return dict(on=[{k: v[k] for k in ('way', 'to')} for v in self.on], down=self.rate and self.rate[0], up=self.rate and self.rate[1], total=list(self.total), before=self.before[::-1])

    def say(self):
        v = self.view()
        if v != self.said: self.said = v; self.tell(v)

    def look(self):
        fd = os.open(self.at, os.O_RDONLY | os.O_CLOEXEC); q = select.kqueue(); quiet = None
        q.control([select.kevent(fd, select.KQ_FILTER_VNODE, select.KQ_EV_ADD | select.KQ_EV_CLEAR, select.KQ_NOTE_WRITE)], 0)
        while not self.over.is_set():
            now = lines(self.at)
            for v in now:
                if v['to'] and (not self.before or self.before[-1]['to'] != v['to']): self.before = [b for b in self.before if b['to'] != v['to']][-KEPT + 1:] + [dict(to=v['to'], way=v['way'], at=self.clock())]
            self.on = now
            if now: quiet = None; self.measure(5 if all(v['way'] in STANDING and not v['to'] for v in now) else 1)
            elif self.p and quiet is None: quiet = time.monotonic() + AFTER
            if quiet and time.monotonic() >= quiet: quiet = None; self.rest()
            self.say()
            try: q.control(None, 1, max(0.05, quiet - time.monotonic()) if quiet else None)
            except OSError: time.sleep(.2)
        q.close(); os.close(fd)

    # ---- the bytes
    def measure(self, pace):
        with self.lock:
            if self.over.is_set() or self.p and self.p.poll() is None and self.pace == pace: return
            self._end()
            try:
                m, s = pty.openpty()   # through a pipe its lines would come late
                try: self.p = subprocess.Popen([*self.command, str(pace)], stdin=subprocess.PIPE, stdout=s, stderr=subprocess.DEVNULL, start_new_session=True)
                except OSError: os.close(m); self.p = None; return   # then the addresses are shown without a speed
                finally: os.close(s)
            except OSError: return
            self.pace = pace; threading.Thread(target=self.read, args=(self.p, m, pace), daemon=True).start()

    def read(self, p, fd, pace):
        rest, now, first, last = b'', None, True, time.monotonic()
        try:
            while p is self.p:
                try: got = os.read(fd, 65536)
                except OSError: break
                if not got: break
                *whole, rest = (rest + got).split(b'\n')
                for l in whole:
                    part = l.decode('utf-8', 'replace').strip().split(',')
                    if part[0] == 'time':   # a new second begins: the one before is complete
                        if now is not None and p is self.p:
                            if first: first = False   # what was sent before the measuring began
                            else: t = time.monotonic(); self.add(now, max(t - last, pace * .5))
                        now, last = [0, 0], time.monotonic(); continue
                    try: pid, down, up = int(part[1].rsplit('.', 1)[1]), int(part[2]), int(part[3])
                    except (IndexError, ValueError): continue
                    if now is not None and (down or up) and self.ours(pid): now[0] += max(0, down); now[1] += max(0, up)
        finally: os.close(fd)

    def add(self, got, seconds): self.total = [a + b for a, b in zip(self.total, got)]; self.rate = [round(x * 8 / seconds) for x in got]; self.say()

    def _end(self):
        p, self.p = self.p, None
        if p:
            with contextlib.suppress(OSError): p.kill()
            p.wait()
            with contextlib.suppress(OSError): p.stdin.close()

    def rest(self):
        with self.lock: self._end(); self.rate = None

    def close(self): self.over.set(); self.rest(); (self.at / 'end').touch() if self.at.is_dir() else None; (self.at / 'end').unlink(missing_ok=True)
