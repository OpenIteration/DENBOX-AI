"""PerfLimiter as an optional companion: how much memory the GPU may use, read from its own command and nothing else.

PerfLimiter is a separate app that can change macOS's limit for GPU memory. DENBOX only asks one question, `plctl gpu-memory now`,
which answers with the MB a program started now would get. It never changes a setting, never asks for administrator rights and never
runs any other plctl command. Without PerfLimiter everything in DENBOX works as before.

The unit is MiB (1,048,576 bytes), although PerfLimiter writes "MB": GPUMemory.swift divides Metal's recommendedMaxWorkingSetSize by
1_048_576. 38338 is therefore 37.4 GB in the sense of "a Mac with 48 GB".
"""
import os, pathlib, re, select, signal, stat, subprocess, time

PLACES = ('/usr/local/bin/plctl', '/Applications/PerfLimiter.app/Contents/MacOS/plctl')   # where its installer and the app itself put it
ASK = ('gpu-memory', 'now')                                        # fixed: the only question ever asked
ENV = {'PATH': '/usr/bin:/bin', 'LANG': 'C'}
MOST = 16384                                                       # bytes of answer that are read at all
ADMIN = 80                                                         # macOS's own group for administrators; it may write to /Applications
WRITES = re.compile(r'^ *\d+: .* allow .*\b(write|append|add_file|add_subdirectory|delete|delete_child|writeattr|writeextattr|writesecurity|chown)\b', re.M)
clock = lambda: time.clock_gettime(time.CLOCK_MONOTONIC)           # goes on while the Mac sleeps, unlike time.monotonic()
_known = {}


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


def _run(path, wait):
    """(exit code, answer). Raises TimeoutError when it takes too long; nothing it started is left behind then."""
    p = subprocess.Popen([str(path), *ASK], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=ENV, cwd='/', start_new_session=True)
    end, raw, done = clock() + wait, b'', False
    try:
        while len(raw) <= MOST:
            if not select.select([p.stdout], [], [], max(0, end - clock()))[0]: raise TimeoutError
            part = os.read(p.stdout.fileno(), 4096)
            if not part: code = p.wait(max(.1, end - clock())); done = True; return code, raw
            raw += part
        return None, raw
    except subprocess.TimeoutExpired:
        raise TimeoutError
    finally:
        if not done:                                               # everything it started, also when it has ended itself
            try: os.killpg(p.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError): pass
            try: p.wait(1)
            except subprocess.TimeoutExpired: pass
        p.stdout.close()


def read(places=PLACES, top='/', wait=5, total=None):
    """One reading. Takes up to `wait` seconds, so never call it on the main thread.
    state: ready (then `mb` is the limit in MiB) | missing | denied | old | hung | malformed. `at` is when the question was asked, so
    the age of an answer is never understated. The arguments are for tests; the app uses none of them."""
    total = total or total_mb(); found = None
    for path in places:
        if not os.path.lexists(path): continue
        at, when = clock(), time.time()
        got = dict(state='denied', why=trust(path, top), mb=None, total=total, at=at, when=when)
        if not got['why']:
            before = _mark(_chain(path, top)[:1])
            try:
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
