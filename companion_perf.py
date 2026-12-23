"""PerfLimiter as an optional companion: how much memory the GPU may use, read from its own command and nothing else.

PerfLimiter is a separate app that can change macOS's limit for GPU memory. DENBOX only asks one question, `plctl gpu-memory now`,
which answers with the MB a program started now would get. It never changes a setting, never asks for administrator rights and never
runs any other plctl command. Without PerfLimiter everything in DENBOX works as before.

The unit is MiB (1,048,576 bytes), although PerfLimiter writes "MB": GPUMemory.swift divides Metal's recommendedMaxWorkingSetSize by
1_048_576. 38338 is therefore 37.4 GB in the sense of "a Mac with 48 GB".
"""
import contextlib, json, os, pathlib, re, select, signal, stat, subprocess, threading, time

PLACES = ('/usr/local/bin/plctl', '/Applications/PerfLimiter.app/Contents/MacOS/plctl')   # where its installer and the app itself put it
ASK = ('gpu-memory', 'now')                                        # fixed: the only question ever asked
ENV = {'PATH': '/usr/bin:/bin', 'LANG': 'C'}
MOST = 16384                                                       # bytes of answer that are read at all
ADMIN = 80                                                         # macOS's own group for administrators; it may write to /Applications
WRITES = re.compile(r'^ *\d+: .* allow .*\b(write|append|add_file|add_subdirectory|delete|delete_child|writeattr|writeextattr|writesecurity|chown)\b', re.M)
FRESH = 60                                                         # seconds a reading counts; an older one is shown with its age but not used
RETRY = 30                                                         # seconds before a page that is open asks again after a failure
clock = lambda: time.clock_gettime(time.CLOCK_MONOTONIC)           # goes on while the Mac sleeps, unlike time.monotonic()
_known = {}
_open, _over = set(), threading.Event()                            # questions that are being asked now; DENBOX quits


def total_mb():
    return os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') // 2**20


def _chain(path, top):
    """The file and every folder above it, with what would change if somebody replaced one of them."""
    path, out = pathlib.Path(path), []
    for p in (path, *path.parents):
        s = os.lstat(p); out.append((str(p), s))
        if str(p) == top: break
    return out


def _mark(chain):
    return [(p, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_ctime_ns) for p, s in chain]


def trust(path, top='/'):
    """'' if this file may be run, otherwise why not.

    What protects the owner is who can write here: only root or the owner may, for the file and for every folder above it. Whoever
    can act as the owner could start any program as the owner anyway, so a copy inside the owner's own app is accepted too; plctl
    runs without extra rights. The signature check is weaker than it looks. PerfLimiter is signed ad hoc, without a developer
    certificate: a valid signature with the right identifier proves the file is complete and unchanged since it was signed, and that
    it calls itself plctl. It does not prove who made it, because anybody can sign ad hoc with any identifier.
    `top` is for tests only: folders above it are not looked at."""
    try:
        chain = _chain(path, top)
        if _known.get(path) == _mark(chain): return ''
        for p, s in chain:
            file = p == str(path)
            if not (stat.S_ISREG if file else stat.S_ISDIR)(s.st_mode): return '%s is a link or not an ordinary %s.' % (p, 'file' if file else 'folder')
            if s.st_uid not in (0, os.getuid()): return '%s belongs to another user of this Mac.' % p
            if s.st_mode & (0o022 if file or s.st_gid != ADMIN else 0o002): return 'Other users of this Mac can change %s.' % p
        if chain[0][1].st_mode & 0o6000: return 'It would run with more rights than DENBOX has.'
        if not os.access(path, os.X_OK): return 'This account may not run it.'
        extra = subprocess.run(['/bin/ls', '-lde', *(p for p, _ in chain)], capture_output=True, text=True, timeout=5, env=ENV)
        if extra.returncode or WRITES.search(extra.stdout): return 'Other users of this Mac may have been given the right to change it.'
        sign = subprocess.run(['/usr/bin/codesign', '--verify', '--strict', '-R=identifier "com.perflimiter.plctl"', str(path)], capture_output=True, timeout=10, env=ENV)
        if sign.returncode: return 'Its signature is missing, damaged or not that of PerfLimiter.'
        if _mark(_chain(path, top)) != _mark(chain): return 'It changed while it was being checked.'
        _known[path] = _mark(chain)
        return ''
    except (OSError, subprocess.SubprocessError):
        return 'It could not be checked.'


def number(raw, total):
    """The MB in an answer, or None. One whole number and nothing else: no unit, no sign, no second line. Between 1 GB and all the
    memory of this Mac, which also refuses an answer in bytes, KB or GB."""
    m = re.fullmatch(rb'([0-9]{1,8})\n?', raw)
    mb = int(m[1]) if m else 0
    return mb if 1024 <= mb <= total else None


def _group(p):
    try: os.killpg(p.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError): pass


def _ended(p, wait):
    """Waits for the end of a program without collecting it, so that macOS cannot give its number to another one yet."""
    with contextlib.closing(select.kqueue()) as q:
        try: got = q.control([select.kevent(p.pid, select.KQ_FILTER_PROC, select.KQ_EV_ADD, select.KQ_NOTE_EXIT)], 1, wait)
        except ProcessLookupError: return                          # it had ended before the question
    if not got: raise TimeoutError


def _run(path, wait):
    """(exit code, answer). Raises TimeoutError when it takes too long; nothing it started is left behind then."""
    if _over.is_set(): raise OSError
    p = subprocess.Popen([str(path), *ASK], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=ENV, cwd='/', start_new_session=True); _open.add(p)
    end, raw, done = clock() + wait, b'', False
    try:
        if _over.is_set(): raise OSError
        while len(raw) <= MOST:
            if not select.select([p.stdout], [], [], max(0, end - clock()))[0]: raise TimeoutError
            part = os.read(p.stdout.fileno(), 4096)
            if not part:
                _ended(p, max(.1, end - clock())); _group(p)       # it has ended, but its number is still taken: whatever it left behind goes too
                code = p.wait(1); done = True; return code, raw
            raw += part
        return None, raw
    except subprocess.TimeoutExpired:
        raise TimeoutError
    finally:
        if not done:                                               # everything it started, also when it has ended itself
            _group(p)
            try: p.wait(1)
            except subprocess.TimeoutExpired: pass
        p.stdout.close(); _open.discard(p)


def read(places=PLACES, top='/', wait=5, total=None, still=lambda: True):
    """One reading. Takes up to `wait` seconds, so never call it on the main thread.
    state: ready (then `mb` is the limit in MiB) | missing | denied | old | hung | malformed. `at` is when the question was asked, so
    the age of an answer is never understated. still: asked right before the start, because checking the file takes a moment in which
    the owner may have disconnected. The other arguments are for tests; the app uses none of them."""
    total = total or total_mb(); found = None
    for path in places:
        if not os.path.lexists(path): continue
        at, when = clock(), time.time()
        got = dict(state='denied', why=trust(path, top), mb=None, total=total, at=at, when=when)
        if not got['why']:
            before = _known[path][:1]                              # the file as it was checked, not as it is by now
            try:
                if not still(): return dict(got, why='No longer connected.')
                if _mark(_chain(path, top)[:1]) != before: got.update(why='It changed after it was checked.'); found = found or got; continue
                code, raw = _run(path, wait)
                mb = number(raw, total)
                if _mark(_chain(path, top)[:1]) != before: got.update(why='It was replaced while it was answering.')
                elif code == 0 and mb: return dict(got, state='ready', why='', mb=mb)
                # A plctl from before this command answers with its help text. The text is not read, only its shape: more than one line, or an error.
                elif code is not None and code >= 0 and not mb and (code or raw.count(b'\n') > 1): got.update(state='old')
                else: got.update(state='malformed')
            except TimeoutError: got.update(state='hung')
            except OSError: got.update(why='macOS did not let DENBOX start it.')
        found = found or got
        if got['state'] == 'hung': break                           # one wait is enough
    return found or dict(state='missing', why='', mb=None, total=total, at=clock(), when=time.time())


class Link:
    """The connection the owner switches on in Preferences, Performance. Off until then, and off means nothing is ever started.
    A reading lives only in memory, so it cannot outlast the app or a restart of the Mac, which resets the limit."""

    def __init__(self, on=False, read=None):
        self.on, self._read, self.last, self.good = bool(on), read or self._ask, None, None
        self._gate, self._lock, self._turn, self._born = threading.Lock(), threading.Lock(), 0, {}

    def _ask(self):
        turn = self._turn
        return read(still=lambda: self.on and turn == self._turn)

    def switch(self, on):
        """Connects or disconnects. A question from before is ended with everything it started: nobody waits for its answer."""
        with self._lock: self.on, self.last, self.good, self._turn = bool(on), None, None, self._turn + 1
        for p in list(_open):
            if p.poll() is not None: continue                      # it has ended, and its number may belong to another program by now
            try: os.killpg(p.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError): pass

    def close(self):
        """DENBOX quits: nothing more is asked, and a question still open is ended."""
        _over.set(); self.switch(False)

    def refresh(self, age=0):
        """Asks PerfLimiter unless the last answer is younger than `age` seconds. Never on the main thread. An answer that arrives
        after the owner disconnected (or connected anew) belongs to the past and is dropped."""
        turn = self._turn
        with self._gate:
            last = self.last
            if last and age and clock() - last['at'] < (age if last['state'] == 'ready' else max(age, RETRY)): return self.view()
            if self.on and turn == self._turn:
                got = self._read()
                with self._lock:
                    if turn == self._turn: self.last, self.good = got, got if got['state'] == 'ready' else self.good
        return self.view()

    def mb(self):
        """The limit for programs started now in MiB, or None when it is not known at this moment."""
        with self._lock: r = self.last
        return r['mb'] if self.on and r and r['state'] == 'ready' and 0 <= clock() - r['at'] <= FRESH else None

    def born(self, kind, p):
        """Notes the limit that a model process DENBOX has just started begins with: a program keeps the limit from its start. Returns at
        once; the reading runs beside it. kind: voice (kept loaded between turns), answer or agent (they end with their work)."""
        turn = self._turn
        def ask():
            got = self._read() if turn == self._turn else dict(state='off')
            with self._lock:
                if got['state'] == 'ready' and turn == self._turn: self._born[kind] = (p, got['mb'], got['at'])
        if self.on: threading.Thread(target=ask, daemon=True).start()

    def older(self):
        """DENBOX's own model processes that run now and began under another limit than the one that applies now: [(kind, their limit)].
        Only what was read is compared. A process that was started while PerfLimiter was not connected is not mentioned."""
        now = self.mb()
        with self._lock:
            for kind in [k for k, (p, _, _) in self._born.items() if p.poll() is not None]: del self._born[kind]
            return [] if now is None else [(kind, mb) for kind, (_, mb, at) in self._born.items() if mb != now and self.last and self.last['at'] > at]

    def view(self):
        """What the page shows. mb and age are those of the last good reading; `used` says whether DENBOX plans with it."""
        with self._lock: last, good = self.last, self.good
        return dict(on=self.on, state='off' if not self.on else last['state'] if last else 'asking', why=last['why'] if last else '', mb=good['mb'] if good else None,
                    total=total_mb() if not good else good['total'], older=self.older(), age=round(clock() - good['at']) if good else None, used=self.mb() is not None)


def report(raw, now=None, total=None):
    """Reads version 1 of the status report proposed in docs/PERFLIMITER.md. No PerfLimiter has that command yet, so the app does not
    call this; the tests keep the proposal and its rules exact. ValueError says why a report is refused. Unknown keys are ignored."""
    now, total = time.time() if now is None else now, total or total_mb()
    if len(raw) > MOST: raise ValueError('too long')
    v = json.loads(raw)
    whole = lambda n, low, high: type(n) is int and low <= n <= high
    if not isinstance(v, dict) or v.get('schema') != 'perflimiter.report': raise ValueError('not a PerfLimiter report')
    if v.get('version') != 1: raise ValueError('a version this DENBOX does not know')
    if not isinstance(v.get('units'), dict) or v['units'].get('memory') != 'MiB': raise ValueError('memory is not in MiB')
    if type(v.get('time')) not in (int, float) or not -5 <= now - v['time'] <= FRESH: raise ValueError('not a current reading')
    m, l = v.get('gpu_memory'), v.get('limits')
    if not isinstance(m, dict) or type(m.get('available')) is not bool or not isinstance(l, dict) or type(l.get('available')) is not bool: raise ValueError('incomplete')
    out = dict(time=v['time'], mb=None, setting=None, limits=None)
    if m['available']:
        if m.get('total') != total or not whole(m.get('new_process'), 1024, total): raise ValueError('a memory size that cannot be right')
        if m.get('setting') is not None and not whole(m['setting'], 0, total): raise ValueError('a memory size that cannot be right')
        out.update(mb=m['new_process'], setting=m.get('setting'))    # setting 0: macOS decides
    if l['available']:
        if l.get('state') not in ('off', 'on', 'held') or type(l.get('verified')) is not bool or not all(whole(l.get(k), 0, 100) for k in ('cpu_percent', 'gpu_percent')): raise ValueError('limits that cannot be right')
        out['limits'] = {k: l[k] for k in ('state', 'verified', 'cpu_percent', 'gpu_percent')}
    return out
