"""Flight mode: one switch that keeps DENBOX AI off the internet. docs/FLIGHT.md.

The state is one small file, because the app, the command line, the local API and the link of PerfLimiter are programs of their own. No file: off.
A file that cannot be read: on. Every way out asks here right before it connects (out()) and holds a lock for as long as it is connected. The programs it
starts hold the same lock, so it is there until the last of them is gone, however they end. Turning on writes the state first and then waits for the locks:
who comes later is refused, and "on" is only said when nobody holds one any more.

It is a switch for DENBOX AI. It changes nothing for other programs, for macOS or for the network of this Mac."""
import contextlib, fcntl, itertools, json, os, pathlib, select, socket, subprocess, sys, threading, time, types, urllib.parse, weakref

AT = pathlib.Path('flight')
# Ways out by the rows of docs/DATA_PATHS.md, with what the person reads. HERE: another program on this Mac that DENBOX AI cannot look into.
WAYS = dict(D1='a cloud model', D2='the model catalogue', D3='a model download', D4='a web search', D5='a web page', D6='a law lookup', D8='the browser of a task', D11='a connected program',
            D12='a connected web service', D13='Git', D14='an open terminal', D15='a link in the browser', D25='the program that makes pictures, videos or music', D30='Ollama or LM Studio', D31='your search service', D35='Claude Code')
HERE = {'D12', 'D30', 'D35'}
# The switches below flight mode: one for each group of ways, all in the same file. Flight mode counts before them and leaves them as they are.
GROUPS = dict(cloud=('Cloud models', ('D1',)), models=('Models from Hugging Face', ('D2', 'D3')), web=('Web search and pages', ('D4', 'D5', 'D31')), law=('Law lookup', ('D6',)), browser=('Browser tasks', ('D8',)),
              connections=('Connections', ('D11', 'D12')), git=('Git', ('D13',)), links=('Links into your browser', ('D15',)), terminal=('Terminal', ('D14',)))
GROUP = {w: g for g, (_, ways) in GROUPS.items() for w in ways}
# For a program that DENBOX AI starts and that nobody has to believe: nothing leaves this Mac, connections inside it work. Tried in tests/test_flight.py with an address that belongs to nobody.
# Never "allow network* (local ip localhost)": that lets connections to the outside through.
FENCE = '(version 1)(allow default)(deny network*)(allow network-bind network-inbound (local ip "localhost:*"))(allow network-outbound (remote ip "localhost:*"))(deny mach-lookup (global-name "com.apple.dnssd.service"))'


class Grounded(ValueError):
    """Not done, because flight mode is on or this group is switched off. Nothing was sent, and nobody should try again by itself."""
    def __init__(self, way, text=''):
        self.way = way; v = state()
        if not text and not v['on'] and GROUP.get(way) in v['stopped']: text = '“%s” is switched off in Preferences, Privacy, so DENBOX AI did not use %s.' % (GROUPS[GROUP[way]][0], WAYS[way])
        super().__init__(text or 'Flight mode is on, so DENBOX AI did not use %s. Turn flight mode off to go online.' % WAYS[way])


def state():
    """on, others (programs on this Mac that DENBOX AI cannot look into may be used), stopped (the groups that are switched off by themselves), damaged."""
    try: v = json.loads((AT / 'state.json').read_text())
    except (FileNotFoundError, NotADirectoryError): return dict(on=False, others=False, stopped=[], damaged=False)
    except (OSError, ValueError, RecursionError): v = None
    if isinstance(v, dict) and type(v.get('on')) is type(v.get('others')) is bool:
        s = v.get('stopped', [])
        if isinstance(s, list) and all(isinstance(g, str) and g in GROUPS for g in s): return dict(on=v['on'], others=v['others'], stopped=[g for g in GROUPS if g in s], damaged=False)
    return dict(on=True, others=False, stopped=[], damaged=True)


def refused(way, here=False):
    """Whether flight mode, or the switch of its group, stands in this way. here: it leads to another program on this Mac, not to the internet."""
    v = state(); return not (here and way in HERE and v['others']) if v['on'] else not here and GROUP.get(way) in v['stopped']


def ask(way, here=False):
    if refused(way, here): raise Grounded(way, '' if not here else 'Flight mode is on, so DENBOX AI did not use %s: it cannot see what another program on this Mac sends on. You can allow that in Preferences, Privacy.' % WAYS[way])


_count = itertools.count()


def plain(address):
    """An address as the person may see it: without a login in it and without what stands behind “?” or “#”, which can hold words of theirs or a key. '' for one inside this Mac."""
    try: u = urllib.parse.urlsplit(str(address)); host = u.hostname or ''; port = ':%d' % u.port if u.port else ''
    except ValueError: return ''
    return '%s://%s%s%s' % (u.scheme, host, port, u.path[:240]) if host and u.scheme in ('http', 'https') and host not in ('127.0.0.1', '::1', 'localhost') else ''


class Pass:
    """The right to be connected, until close(). fd goes to a program that is started for it (pass_fds): then the lock lasts as long as that program and all it starts."""
    def __init__(self, way, here, f): self.way, self.here, self._f, self._ends, self.cut, self.fd = way, here, f, [], False, f.fileno(); self._note = None

    def at(self, address=''):
        """Says which address it is connected with now, for the sign beside the plane (netuse.py). The line is gone when the connection is. It never stands in the way of the connection."""
        if self.here: return self
        with contextlib.suppress(OSError):
            now = AT.resolve() / 'now'; now.mkdir(mode=0o700, exist_ok=True); self._note = self._note or now / ('%d-%d.json' % (os.getpid(), next(_count)))
            new = self._note.with_suffix('.new')
            with open(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w') as f: json.dump(dict(way=self.way, to=plain(address)), f)
            os.replace(new, self._note)
        return self

    def ends(self, how):
        """What closes the connection when flight mode is turned on. If that has happened already, it is done now."""
        self._ends.append(how)
        if self.cut: self._end(how)
        return self

    def _end(self, how):
        with contextlib.suppress(Exception): how()

    def ground(self):
        self.cut = True
        for how in list(self._ends): self._end(how)

    def check(self):
        """After waiting for an answer: whether it may still be used."""
        if self.cut or refused(self.way, self.here): raise Grounded(self.way)

    def close(self):
        with _gate: _open.discard(self)
        if self._note:
            with contextlib.suppress(OSError): self._note.unlink()
        self._ends = []; self._f.close()   # closed, never unlocked: a program that was started for it keeps the lock

    def __enter__(self): return self
    def __exit__(self, *e): self.close()


_open, _gate, _eye, _told = weakref.WeakSet(), threading.Lock(), [None], []


def out(way, here=False, to=''):
    """Before a connection is made. Raises Grounded if flight mode is on. to: the address, for the person to see; None: nothing goes out by itself, so nothing is shown."""
    ask(way, here); AT.mkdir(mode=0o700, exist_ok=True)
    f = open(os.open(AT / (way + '.lock'), os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600), 'r+')
    try:
        fcntl.flock(f, fcntl.LOCK_SH)   # who turns the switch holds it only for a moment, to look
        ask(way, here); p = Pass(way, here, f)
    except BaseException: f.close(); raise
    with _gate: _open.add(p); _watch()
    if refused(way, here): p.ground()   # turned on before the look-out was there
    return p if to is None else p.at(to)


def _watch():
    """One thread for each program that has gone online. It sleeps in macOS until something in the folder changes: no clock, no work."""
    if _eye[0] and _eye[0].is_alive() and _eye[0].name == str(os.stat(AT).st_ino): return   # another number: the folder was removed and made again
    fd = os.open(AT, os.O_RDONLY | os.O_CLOEXEC); q = select.kqueue()
    q.control([select.kevent(fd, select.KQ_FILTER_VNODE, select.KQ_EV_ADD | select.KQ_EV_CLEAR, select.KQ_NOTE_WRITE | select.KQ_NOTE_DELETE | select.KQ_NOTE_RENAME)], 0)

    def look():
        was = state()
        while _eye[0] is threading.current_thread():
            try: q.control(None, 1)
            except OSError: time.sleep(.2)
            now = state()
            if now != was:
                for f in list(_told): threading.Thread(target=f, daemon=True).start()
            was = now
            if now['on'] or now['stopped']:
                with _gate: them = [p for p in list(_open) if not p.cut and refused(p.way, p.here)]
                for p in them: threading.Thread(target=p.ground, daemon=True).start()   # one that hangs does not hold up the others
        q.close(); os.close(fd)
    _eye[0] = threading.Thread(target=look, daemon=True, name=str(os.fstat(fd).st_ino)); _eye[0].start()


def tell(f):
    """f() on a thread of its own whenever the state is another one, whoever changed it: the app, a terminal, another copy of this module."""
    AT.mkdir(mode=0o700, exist_ok=True); _told.append(f)
    with _gate: _watch()


def gone(names):
    """Waits, asleep, until these ways are free, however long that takes."""
    for way in names:
        with contextlib.suppress(OSError), open(AT / (way + '.lock'), 'r+') as f: fcntl.flock(f, fcntl.LOCK_EX)


def left(ways=WAYS):
    """Which of these ways are still in use now, in this program or another one. Those to other programs on this Mac only if they are not allowed."""
    found, v = [], state()
    for way in ways:
        try: f = open(AT / (way + '.lock'), 'r+')
        except OSError: continue
        with f:
            try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                if not (way in HERE and v['others']): found.append(way)
    return found


def shut(v):
    """The ways that nobody may use in this state."""
    return list(WAYS) if v['on'] else [w for g in v['stopped'] for w in GROUPS[g][1]]


def turn(on=None, others=None, wait=6, group=None):
    """The owner's press. Written whole or not at all, also if the power goes. Returns the state and, in `left`, what could not be ended yet: until that is empty, nobody may say that flight mode is on.
    group: (its name, whether it may go online), for one of GROUPS. What is not given stays as it is."""
    if on is others is group is None or any(v is not None and type(v) is not bool for v in (on, others)): raise ValueError('Flight mode is on or off.')
    if group and (len(group) != 2 or group[0] not in GROUPS or type(group[1]) is not bool): raise ValueError('There is no such switch.')
    AT.mkdir(mode=0o700, exist_ok=True)
    with open(AT / 'switch.lock', 'a') as gate:
        fcntl.flock(gate, fcntl.LOCK_EX); was = state(); new = AT / '.state.tmp'
        with open(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600), 'w') as f:
            json.dump(dict(on=was['on'] if on is None else on, others=was['others'] if others is None else others, stopped=[g for g in GROUPS if (not group[1] if group and g == group[0] else g in was['stopped'])], since=time.time()), f); f.flush(); fcntl.fcntl(f, fcntl.F_FULLFSYNC)
        os.replace(new, AT / 'state.json'); d = os.open(AT, os.O_RDONLY)
        try: os.fsync(d)
        finally: os.close(d)
    end = time.monotonic() + wait
    while on is not False and left(shut(state())) and time.monotonic() < end: time.sleep(.05)
    return look()


def look():
    """For a page or a person: the state and what is still connected although it should not be."""
    v = state(); return dict(v, left=left(shut(v)))


def output(way, command, seconds=60, **more):
    """What a program that goes online prints, like subprocess.check_output. Turning flight mode on ends it."""
    with out(way) as p:
        run = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, pass_fds=(p.fd,), **more); p.ends(run.kill)
        try: said, wrong = run.communicate(timeout=seconds)
        except BaseException: run.kill(); run.wait(); raise
        p.check()
    if run.returncode: raise subprocess.CalledProcessError(run.returncode, command, said, wrong)
    return said


def hold(p, thing, sock=lambda c: c.flight_line):
    """Ties a pass to a connection, or to an answer that is read bit by bit: closing one closes both, and flight mode cuts the line, so that a read that waits comes back at once."""
    shut = thing.close; thing.flight_line = None
    if hasattr(thing, 'connect'):   # kept here: http.client lets go of its socket while the answer is still being read
        join = thing.connect
        def connect():
            join(); thing.flight_line = thing.sock
            if p.cut: thing.sock.close(); raise ConnectionAbortedError('flight mode')
        get = thing.getresponse
        def getresponse():
            inside[0] = True   # it closes the connection by itself when the answer is the last one, and the answer is read after that
            try: return get()
            finally: inside[0] = False
        thing.connect, thing.getresponse = connect, getresponse
    inside = [False]
    def close():
        try: shut()
        finally: inside[0] or p.close()
    def cut():
        s = sock(thing); s and socket.socket.shutdown(s, socket.SHUT_RDWR)   # not that of an SSL socket: after it, a read would give the bytes as they came
    thing.close = close; thing.flight = p; p.ends(cut); return thing


def was_cut(thing):
    """Whether flight mode ended this connection, for the words of the error."""
    p = getattr(thing, 'flight', None); return bool(p and p.cut)


def fenced(command):
    """The command inside a sandbox without internet, if flight mode is on; else the command as it is."""
    return ['/usr/bin/sandbox-exec', '-p', FENCE, *command] if state()['on'] else list(command)


def engine(command, **more):
    """subprocess.run for a program of others that DENBOX AI brings along and that works on this Mac only. With flight mode on, macOS holds it to that; one that runs already is waited for."""
    try: p = out('D25')
    except Grounded: return subprocess.run(fenced(command), **more)
    with p: return subprocess.run(command, pass_fds=(p.fd,), **more)


def shared():
    """The one copy of this module in a program: the parts of DENBOX AI load each other as separate copies, and all have to know the same open connections."""
    return sys.modules.setdefault('denbox_flight', types.SimpleNamespace(**{k: v for k, v in globals().items() if not k.startswith('__')}))
