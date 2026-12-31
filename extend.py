"""Connections to outside tools (MCP), skills and plugins.

- Nothing here starts by itself. A program or web address is contacted only when the owner tests it or approves a call.
- A program runs in a macOS sandbox: it cannot read the home folder or the app's data, and has no network unless the owner allows it.
- The model sees only tools the owner switched on. If a tool's description or inputs change later, it is refused until reviewed.
- Passwords and tokens are kept in the macOS Keychain, never in the database, the log or the model's text.
- A plugin is a folder of skills, prompts and connections. It is copied in switched off, and blocked if its files change.
"""
import base64, contextlib, ctypes, ctypes.util, hashlib, http.client, json, os, pathlib, queue, re, runpy, shlex, shutil, signal, socket, ssl, subprocess, sys, tempfile, threading, time, unicodedata, urllib.parse, uuid

P = pathlib.Path
FLIGHT = runpy.run_path(str(P(__file__).with_name('flight.py')))['shared']()
ONLINE = __import__('runpy').run_path(str(__import__('pathlib').Path(__file__).with_name('online.py')))   # what to say when there is no internet
OWN = runpy.run_path(str(P(__file__).with_name('own.py')))   # what a stored connection looks like
VERSION = '2025-06-18'
KNOWN = ('2025-11-25', '2025-06-18', '2025-03-26', '2024-11-05')
MODERN = '2026-07-28'                               # this version has no greeting: every request says what it speaks
META = 'io.modelcontextprotocol/'
BIG = 4_000_000
PATH = '/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin'
ASK = {'type': 'object', 'properties': {}}
secrets = runpy.run_path(str(P(__file__).resolve().with_name('redact.py')))['secrets']   # finds what looks like a key


class Trouble(Exception):
    """Something the owner can read. sent: the request had gone out and no answer to it came, so nobody here knows whether it was done."""
    sent = False


def unsure(says, sent=True):
    e = Trouble(says)
    e.sent = sent
    return e


class Refusal(Trouble):
    """The server answered with an error of the protocol, in `error`."""


# ---- secrets

class Vault:
    """macOS Keychain items under one service name. `path` selects another keychain, for tests."""
    SERVICE = b'DENBOX AI connection'

    def __init__(self, path=None, password=b'test'):
        self.lib = ctypes.CDLL(ctypes.util.find_library('Security'))
        self.free = ctypes.CDLL(ctypes.util.find_library('CoreFoundation')).CFRelease
        self.free.argtypes = [ctypes.c_void_p]
        self.chain = None
        if path:
            self.chain = ctypes.c_void_p()
            if os.path.exists(path):
                code = self.lib.SecKeychainOpen(os.fsencode(path), ctypes.byref(self.chain)) or self.lib.SecKeychainUnlock(self.chain, ctypes.c_uint32(len(password)), password, ctypes.c_bool(True))
            else:
                code = self.lib.SecKeychainCreate(os.fsencode(path), ctypes.c_uint32(len(password)), password, ctypes.c_bool(False), None, ctypes.byref(self.chain))
            if code:
                raise Trouble('Test keychain failed (%d).' % code)

    def find(self, account, value=False):
        if not self.chain and os.environ.get('DENBOX_NO_KEYCHAIN'):   # every use of the Keychain begins here
            raise Trouble('This is a test, so the Keychain is not used.')
        n, data, item, a = ctypes.c_uint32(), ctypes.c_void_p(), ctypes.c_void_p(), account.encode()
        code = self.lib.SecKeychainFindGenericPassword(self.chain, ctypes.c_uint32(len(self.SERVICE)), self.SERVICE, ctypes.c_uint32(len(a)), a, ctypes.byref(n) if value else None, ctypes.byref(data) if value else None, ctypes.byref(item))
        if code == -25300:
            return None, None
        if code:
            raise Trouble('The Keychain did not allow this (%d).' % code)
        text = None
        if value:
            text = ctypes.string_at(data, n.value).decode()
            self.lib.SecKeychainItemFreeContent(None, data)
        return item, text

    def get(self, account):
        item, text = self.find(account, True)
        if item:
            self.free(item)
        return text

    def put(self, account, text):
        a, b = account.encode(), text.encode()
        item, _ = self.find(account)
        if item:
            code = self.lib.SecKeychainItemModifyAttributesAndData(item, None, ctypes.c_uint32(len(b)), b)
            self.free(item)
        else:
            code = self.lib.SecKeychainAddGenericPassword(self.chain, ctypes.c_uint32(len(self.SERVICE)), self.SERVICE, ctypes.c_uint32(len(a)), a, ctypes.c_uint32(len(b)), b, None)
        if code:
            raise Trouble('The Keychain did not save this (%d).' % code)

    def drop(self, account):
        item, _ = self.find(account)
        if item:
            self.lib.SecKeychainItemDelete(item)
            self.free(item)


# ---- reaching a server

def cancelled(m):
    return dict(jsonrpc='2.0', method='notifications/cancelled', params=dict(requestId=m['id'], reason='No longer needed'))


# Names that a sandbox rule closes, in capitals and small letters alike: macOS 27 compares them so by itself, but nothing promises it for every macOS and disk.
either = lambda *rules: ' '.join('(regex #"%s")' % re.sub('[a-z]', lambda c: '[%s%s]' % (c[0], c[0].upper()), r) for r in rules)
GIT = either(r'/\.git($|/(hooks|config|commondir|modules|worktrees|(info|objects|objects/info)$))', '/(info/attributes|objects/info/alternates)$')
# One common list of names that look like a secret, shared word for word with agent.py (the agent's own reads, its commands and these connected programs). [^/] is one name part; letters match in either case through either(). DATA is where a real secret is kept, so a source file such as secrets.py or credentials.js stays readable.
DATA = r'(json|ya?ml|toml|ini|env|txt|xml|properties|cfg|conf|csv|plist|enc|gpg|db|sqlite3?)'
PRIVATE = either(
    r'/\.env(\.[^/]*)?$',                                 # .env and every .env.something (.env.prod, .env.production.local)
    r'/(\.netrc|\.npmrc|\.pypirc|\.git-credentials|known_hosts)$',
    r'/id_(rsa|dsa|ecdsa|ed25519)([-_.][^/]*)?$',         # a private ssh key (and its .pub beside it)
    r'/(credentials?|secrets?)$',                         # a file called just credentials or secrets
    r'/(credentials?|secrets?)([-_.][^/]*)?\.' + DATA + '$',   # credentials.json, secrets.prod.yml, secrets-prod.env
    r'/service[-_]?account[^/]*\.json$',                  # serviceAccountKey.json and the like
    r'\.(pem|key|keystore|jks|p12|pfx|mobileprovision)$',
    r'\.keychain[^/]*$')
# Files made to be shared, such as .env.example, and the public lists of certificates that programs need for https.
SAMPLES = either(r'/\.env(\.[^/]*)?\.(example|sample|template)$')
PUBLIC = r'(literal "/private/etc/ssl/cert.pem") (regex #"^(/opt/homebrew|/usr/local)/etc/(openssl(@[0-9.]+)?|ca-certificates)/cert\.pem$") (regex #"/certifi/cacert\.pem$")'
# What a rule for these names covers: everything called so except a folder, and except what is listed second. This macOS sandbox has no negative look-ahead.
SECRET = '(require-all (require-not (vnode-type DIRECTORY)) (require-any %s) (require-not (require-any %s)))'
# Disk images stay out of the sandbox. One text for connected programs and for the agent's commands (agent.py).
NODISK = (
    '(deny file-mount)',
    '(deny process-exec (literal "/usr/bin/hdiutil") (literal "/usr/sbin/diskutil"))',
    '(deny mach-lookup (global-name-prefix "com.apple.diskimages") (global-name-prefix "com.apple.DiskArbitration") (global-name-prefix "com.apple.diskarbitration") (global-name-prefix "com.apple.diskmanagement"))')
# What other programs were started with stays theirs. The first two rules are both needed: macOS hands it out if either allows. sysmond tells it, too (pgrep -l),
# and the tools after it read the memory of other programs. The same text in agent.py.
OTHERS = (
    '(deny sysctl-read (sysctl-name-prefix "kern.procargs"))',
    '(deny process-info-pidinfo)', '(allow process-info-pidinfo (target same-sandbox))',
    '(deny mach-lookup (global-name "com.apple.sysmond"))',
    '(deny mach-priv-task-port)', '(allow mach-priv-task-port (target same-sandbox))',
    '(deny process-exec %s)' % ' '.join('(literal "/usr/bin/%s")' % n for n in ('heap', 'vmmap', 'leaks', 'sample', 'malloc_history', 'stringdups', 'gcore')))
# Places outside the home folder that belong to other disks, accounts or programs. What a connection may use there is opened again by name.
DISKS = P('/Volumes')
ELSEWHERE = ('/Volumes', '/Users', '/private/tmp', '/private/var/tmp', '/private/var/folders')


def xcrun_cache():
    """Apple's command-line shims (python3, git, clang) look up their tools in a file named xcrun_db in this account's macOS temp folder. Reading exactly that file keeps them quiet and quick."""
    try:
        t = os.path.realpath(os.confstr(65537))  # _CS_DARWIN_USER_TEMP_DIR
    except (ValueError, OSError):
        return []
    return ['(allow file-read* (regex #"^%s/xcrun_db[^/]*$"))' % re.escape(t)] if t.startswith('/private/var/folders/') else []


def inside(p, roots):
    return any(P(r) in (P(p), *P(p).parents) for r in roots)


def came_with(p):
    """For a program or script named on another disk: the folder with its other files; for a folder named there: that folder. Never a whole disk."""
    p = P(p).resolve()
    if DISKS not in p.parents or inside(p, [P.home().resolve()]):
        return []
    marks = lambda d: any((d / n).is_file() for n in ('package.json', 'pyproject.toml'))
    for d in ([p] if p.is_dir() else [d for d in p.parents if marks(d)][:1] + ([p.parent.parent] if p.parent.name == 'bin' else []) + [p.parent]):
        if DISKS in d.parents and len(d.relative_to(DISKS).parts) > 1:
            return [d]
    return []


def keepout(app, own):
    """Rules that keep DENBOX's own folder closed also when a folder the owner opened contains it, as the home folder does. They go after every allow.
    `own`: what lies in that folder and is given all the same. The same text in agent.py."""
    q = lambda p: json.dumps(str(p), ensure_ascii=False)
    these = '(subpath %s)' % q(app) + ''.join(' (require-not (subpath %s))' % q(p) for p in own if app in P(p).parents)
    return ['(deny file-read-data file-read-xattr file-write* file-link file-clone (require-all %s))' % these,
            '(deny file-write-unlink file-clone %s)' % ' '.join('(literal %s)' % q(p) for p in app.parents if p != p.parent)]   # nor carried away with a folder around it


def fence(home, data, reads=(), writes=(), net=False):
    """Sandbox rules for one connected program. Later rules win."""
    q = lambda p: json.dumps(str(p), ensure_ascii=False)
    user, app = P.home().resolve(), P('.').resolve()   # the real folder, also when the home folder is a link
    base, opened = pathlib.Path(sys.base_prefix).resolve(), (*reads, *writes, data, home)
    above = sorted({str(x) for r in (base, *opened) for p in (P(r), P(r).resolve()) for x in p.parents if inside(x, ELSEWHERE) and not inside(x, (user, app))})
    return '\n'.join([
        '(version 1)', '(allow default)', '(deny network*)', '(deny appleevent-send)', '(deny job-creation)',
        '(deny user-preference-read user-preference-write)',   # not the settings of other apps
        '(deny device-microphone device-camera)',
        '(deny process-exec %s)' % ' '.join('(literal "%s")' % p for p in ('/usr/bin/open', '/usr/bin/osascript', '/bin/launchctl', '/usr/bin/security', '/usr/bin/sandbox-exec', '/usr/bin/sudo', '/usr/bin/crontab', '/usr/bin/at')),
        '(deny mach-lookup (global-name-prefix "com.apple.coreservices.") (global-name-prefix "com.apple.lsd") (global-name-prefix "com.apple.securityd") (global-name "com.apple.SecurityServer") (global-name-prefix "com.apple.pasteboard") (global-name-prefix "com.apple.tccd"))',
        *NODISK, *OTHERS,
        '(deny signal)', '(allow signal (target same-sandbox))',
        *(['(allow network-outbound (remote tcp "*:443") (remote tcp "*:80") (literal "/private/var/run/mDNSResponder"))', '(deny network-outbound (remote ip "localhost:*"))'] if net else ['(deny mach-lookup (global-name "com.apple.dnssd.service"))']),   # without the internet also no names of the internet
        '(deny file-write*)', '(allow file-write* (literal "/dev/null") (literal "/dev/tty") (literal "/dev/dtracehelper"))',
        f'(deny file-read* (subpath {q(user)}) (subpath {q(app)}))', f'(allow file-read-metadata (subpath {q(user)}) (subpath {q(app)}))',
        '(deny file-read* %s)' % ' '.join('(subpath "%s")' % p for p in ELSEWHERE),
        *(['(allow file-read-metadata %s)' % ' '.join('(literal %s)' % q(x) for x in above)] if above else []),   # Node looks at the name and date of every folder above its script, for example /Users, before it starts; only that, not what is in them
        *(f'(allow file-read* (subpath {q(user / d)}))' for d in ('.cargo', '.rustup', '.nvm', '.pyenv', '.rbenv', '.local/bin', '.local/share/uv')),
        f'(allow file-read* (subpath {q(base)}))',  # DENBOX's own Python runtime, read-only
        *xcrun_cache(),
        *(f'(allow file-read* (subpath {q(r)}))' for r in opened),   # its own folder and the project, wherever they lie
        *(f'(allow file-write* (subpath {q(w)}))' for w in (*writes, data, home)),
        '(deny file-write* ' + GIT + ')',   # also not by renaming the folder: DENBOX runs Git outside this sandbox
        # uv (uvx, uv run), the usual way to start a Python server, writes an empty marker named .git into its own cache; without it uv cannot start. Allow exactly that marker, in this program's own folder only,
        '(allow file-write* (regex #"^%s/\\.cache/uv/sdists-v[0-9]+/\\.git$"))' % re.escape(str(data)),
        # and its cache folders themselves stay where they are; uv's own work inside them goes on
        '(deny file-write-unlink (regex #"^%s(/\\.cache(/uv(/sdists-v[0-9]+)?)?)?$"))' % re.escape(str(data)),
        '(deny file-clone (regex #"^%s(/\\.cache(/uv(/sdists-v[0-9]+)?)?)?$"))' % re.escape(str(data)),
        '(deny file-write-unlink file-link ' + SECRET % (PRIVATE, SAMPLES) + ')',   # nor read under another name
        '(deny file-read-data ' + SECRET % (PRIVATE, SAMPLES + ' ' + PUBLIC) + ')',
        # a project that holds the settings of the Mac, as the home folder does: the program reads it, but changes no other app's settings and nothing a shell starts by
        *(['(deny file-write* (require-all (subpath %s) (require-not (subpath %s))))' % (q(user / 'Library'), q(P(data).resolve())), '(deny file-write* (regex #"^%s/\\."))' % re.escape(str(user))]
          if any(inside(user / 'Library', [w]) for w in writes) else []),
        *keepout(app, (*opened, base))] )


def program(name):
    """The full path of a command, looked up only in the usual program folders."""
    if '/' in name:
        p = P(name)
        if p.is_absolute() and p.is_file() and os.access(p, os.X_OK):
            return str(p)
        raise Trouble('There is no program at %s.' % name)
    found = shutil.which(name, path=PATH + ':' + str(P.home() / '.local/bin'))
    if not found:
        raise Trouble('The program “%s” is not installed on this Mac, or not in a usual place. Write its full path.' % name)
    return found


def kept_out(text, opened):
    """What to add when a program says it could not open a file that the rules above close: which one, and that DENBOX did it."""
    for a, b in re.findall(r'(?:not permitted|permission denied|EPERM|EACCES)[^\n/]{0,40}["\'](/[^"\'\n]{1,300})|(?<![\w:/.])(/[^"\'\n:]{1,300})["\']?: (?:operation )?(?:not permitted|permission denied)', text, re.I):
        f = re.sub(r'^/(tmp|var)/', r'/private/\1/', os.path.normpath(a or b))
        named = lambda rules: any(re.search(x, f) for x in re.findall('regex #"(.*?)"', rules))
        if not inside(f, opened):
            if inside(f, (P.home().resolve(), P('.').resolve(), *ELSEWHERE)):
                return ' DENBOX keeps connected programs out of “%s”.' % (a or b)
        elif named(PRIVATE) and not named(SAMPLES):
            return ' DENBOX keeps files that usually hold passwords or keys from connected programs, here “%s”.' % (a or b)
    return ''


def family(mark):
    """Every running process that was started inside the sandbox with this mark, also one that left its group and session:
    a sandbox is inherited and cannot be left. It is known by refusing one made-up name and not another."""
    try:
        lib = ctypes.CDLL(None)
        ask, ids = lib.sandbox_check, (ctypes.c_int * 20000)()
        ask.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
        n = lib.proc_listallpids(ids, ctypes.sizeof(ids))
    except (AttributeError, OSError):
        return []
    refuses = lambda p, name: ask(p, b'mach-lookup', 2, ctypes.c_char_p(name.encode())) == 1
    return [p for p in ids[:max(0, n)] if p > 1 and refuses(p, mark) and not refuses(p, mark + '.not')]


class Program:
    """A server started as a program, speaking one JSON message per line."""
    modern, cover = False, str

    def __init__(self, argv, env, rules, cwd, opened=(), online=False):
        self.opened = opened
        self.temp = tempfile.TemporaryDirectory(prefix='denbox-tool-')
        folder = P(self.temp.name).resolve()
        self.mark = 'denbox.tool.' + uuid.uuid4().hex
        (folder / 'rules.sb').write_text(rules + '\n(deny mach-lookup (global-name "%s"))' % self.mark)
        self.errors = tempfile.TemporaryFile()            # has no name, so what the program prints is in no file one could find
        self.replies, self.news, self.ended = {}, threading.Condition(), False
        self.go = None
        if online:   # one without the right to the internet cannot reach it, so flight mode does not touch it
            try: self.go = FLIGHT.out('D11')
            except FLIGHT.Grounded as e: raise Trouble(str(e))
        try: self.p = subprocess.Popen(['/usr/bin/sandbox-exec', '-f', str(folder / 'rules.sb'), program(argv[0]), *argv[1:]], cwd=cwd, env=env, stdin=-1, stdout=-1, stderr=self.errors, start_new_session=True, pass_fds=(self.go.fd,) if self.go else ())
        except BaseException:
            if self.go: self.go.close()
            raise
        self.out = queue.Queue()                          # written by a thread of its own: a program that stops reading cannot hold up Stop
        threading.Thread(target=self.read, daemon=True).start()
        self.writer = threading.Thread(target=self.send, daemon=True)
        self.writer.start()
        if self.go: self.go.ends(lambda: (self.finish(), self.go.close()))

    def send(self):
        with contextlib.suppress(OSError, ValueError):    # its end is noticed by the reader
            while (m := self.out.get()) is not None:
                self.p.stdin.write(json.dumps(m).encode() + b'\n')
                self.p.stdin.flush()
        with contextlib.suppress(OSError, ValueError):
            self.p.stdin.close()

    def read(self):
        try:
            while line := self.p.stdout.readline(BIG + 1):
                if len(line) > BIG:
                    break
                with contextlib.suppress(ValueError):
                    v = json.loads(line)
                    for m in v if isinstance(v, list) else [v]:
                        self.take(m)
        except (OSError, ValueError):
            pass
        with self.news:
            self.ended = True
            self.news.notify_all()

    def take(self, m):
        if not isinstance(m, dict):
            return
        if 'method' in m:
            if 'id' in m and not self.modern:   # the server asks us something: only a ping is answered
                self.out.put(dict(jsonrpc='2.0', id=m['id'], **(dict(result={}) if m['method'] == 'ping' else dict(error=dict(code=-32601, message='Not supported')))))
        elif 'id' in m:
            with self.news:
                self.replies[m['id']] = m
                self.news.notify_all()

    def ask(self, m, seconds, stop):
        sent = not self.ended
        self.out.put(m)
        if 'id' not in m:
            return None
        try:
            return self.wait(m, seconds, stop)
        except Trouble as e:                              # stopped, too slow or too much: the program is told before it is ended
            e.sent = sent
            if m['method'] != 'initialize':
                self.out.put(cancelled(m))
            raise

    def wait(self, m, seconds, stop):
        end = time.time() + seconds
        with self.news:
            while m['id'] not in self.replies:
                if stop.is_set():
                    raise Trouble('Stopped.')
                if self.ended:
                    if self.go and self.go.cut: raise Trouble(str(FLIGHT.Grounded('D11')))
                    raise Trouble('The program ended. ' + self.tail())
                if time.time() > end:
                    raise Trouble('The program did not answer within %d second%s. %s' % (seconds, '' if seconds == 1 else 's', self.tail()))
                if self.errors.seek(0, 2) > 20_000_000:
                    raise Trouble('The program printed too much.')
                self.news.wait(.2)
            return self.replies.pop(m['id'])

    def tail(self):
        try:
            size = self.errors.seek(0, 2)
            self.errors.seek(max(0, size - 20000))
            covered = re.sub(r'(?m)^\s+at .*\n?', '', self.cover(self.errors.read().decode('utf-8', 'replace')))   # covered before it is cut, or half a password would stay; a stack of a Node program is left out, so its reason is not pushed past the end
        except (OSError, ValueError):
            covered = ''
        text = covered[-500:].strip()
        return ('It said: ' + text if text else '') + kept_out(covered, self.opened)

    def close(self):
        """Asks it to end, first by closing its input and then by a signal, and then ends it and everything it started."""
        self.finish()
        self.writer.join(1)
        self.errors.close()
        self.temp.cleanup()
        if self.go: self.go.close()

    def finish(self):
        self.out.put(None)
        for sign in (signal.SIGTERM, signal.SIGKILL):
            with contextlib.suppress(subprocess.TimeoutExpired):
                self.p.wait(timeout=.5)
            if self.p.returncode is None or sign == signal.SIGKILL:
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    os.killpg(self.p.pid, sign)
        self.p.wait()
        for _ in range(50):                               # one that is just starting another is caught in the next round
            left = family(self.mark)
            if not left:
                break
            for p in left:
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    os.kill(p, signal.SIGKILL)
            time.sleep(.02)


def endpoint(url):
    """(url, host, port, local). https anywhere public, or plain http on this Mac only, also by its IPv6 address ::1."""
    url = str(url).strip()
    p = urllib.parse.urlsplit(url)
    try:
        host, port = p.hostname, p.port
    except ValueError:
        raise Trouble('That is not a web address.')
    if p.scheme == 'http' and host in ('127.0.0.1', 'localhost', '::1') and p.username is None:
        return url, host, port or 80, True
    page = runpy.run_path('webpage.py')
    try:
        url, host = page['address'](url)
    except page['Refused'] as e:
        raise Trouble(str(e).replace('Only https addresses can be read.', 'Use an https address, or http://127.0.0.1 for a server on this Mac.'))
    return url, host, 443, False


def plain(v):
    """A value as it may stand in a web header."""
    v = json.dumps(v) if isinstance(v, (bool, int)) else str(v)
    return v if re.fullmatch(r'[\x21-\x7e]([\x20-\x7e\t]*[\x21-\x7e])?', v) and not re.fullmatch(r'=\?base64\?.*\?=', v) else '=?base64?%s?=' % base64.b64encode(v.encode()).decode()


def mirror(schema):
    """{header: path to the input} for inputs the server wants repeated in headers (x-mcp-header). None if a rule is broken."""
    found, all_ = {}, json.dumps(schema).count('"x-mcp-header":')
    def look(s, path):
        for k, v in (s.get('properties') or {}).items():
            if isinstance(v, dict):
                if 'x-mcp-header' in v:
                    name = v['x-mcp-header']
                    if isinstance(name, str) and re.fullmatch(r"[\w!#$%&'*+.^`|~-]{1,100}", name, re.A) and v.get('type') in ('string', 'integer', 'boolean'):
                        found.setdefault(name.lower(), (name, path + [k]))
                look(v, path + [k])
    try:
        look(schema, [])
    except (AttributeError, RecursionError):
        return None
    return {name: path for name, path in found.values()} if len(found) == all_ else None


class Site:
    """A server at a web address. Redirects are not followed, so a token cannot be carried elsewhere."""
    modern, cover = False, str

    def __init__(self, url, token, headers=None):
        self.url, self.host, self.port, self.local = endpoint(url)
        self.token, self.session, self.version, self.mirror, self.headers = token, None, None, {}, headers or {}
        p = urllib.parse.urlsplit(self.url)
        self.path = (p.path or '/') + ('?' + p.query if p.query else '')

    def open(self, seconds):
        try: go = FLIGHT.out('D12', here=self.local, to=self.url)
        except FLIGHT.Grounded as e: raise Trouble(str(e))
        try: return FLIGHT.hold(go, self.line(seconds))
        except BaseException: go.close(); raise

    def line(self, seconds):
        if self.local:   # `localhost` is tried as 127.0.0.1 first, then as ::1: a server may listen on only one of the two
            c = http.client.HTTPConnection('127.0.0.1' if self.host == 'localhost' else self.host, self.port, timeout=seconds)
            if self.host == 'localhost':
                def connect():
                    try:
                        c.sock = socket.create_connection(('127.0.0.1', self.port), seconds)
                    except ConnectionRefusedError:
                        c.sock = socket.create_connection(('::1', self.port), seconds)
                c.connect = connect
            return c
        page = runpy.run_path('webpage.py')
        try:
            ip = page['public'](self.host)
        except page['Refused'] as e:
            raise Trouble(str(e))
        c = http.client.HTTPSConnection(self.host, 443, timeout=seconds)
        context = ssl.create_default_context(cafile='/etc/ssl/cert.pem')
        def connect():
            c.sock = context.wrap_socket(socket.create_connection((ip, 443), min(15, seconds)), server_hostname=self.host)
            c.sock.settimeout(seconds)
        c.connect = connect
        return c

    def head(self, m):
        head = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream', 'User-Agent': 'mcp-client'}
        for k, v in self.headers.items():                 # a plugin may name the header its service wants
            if self.token or '${TOKEN}' not in v:
                head[k] = v.replace('${TOKEN}', self.token or '')
        if self.token and not any('${TOKEN}' in v for v in self.headers.values()):
            head['Authorization'] = 'Bearer ' + self.token
        if self.session:
            head['Mcp-Session-Id'] = self.session
        if self.version:
            head['MCP-Protocol-Version'] = self.version
        if self.modern and m:
            head['Mcp-Method'], p = m['method'], m['params']
            if m['method'] == 'tools/call':
                head['Mcp-Name'] = plain(p['name'])
                for name, path in self.mirror.get(p['name'], {}).items():
                    v = p['arguments']
                    for k in path:
                        v = v.get(k) if isinstance(v, dict) else None
                    if v is not None:
                        head['Mcp-Param-' + name] = plain(v)
        return head

    def quick(self, verb, m=None):
        """A last word to the server. Whether it arrives does not matter any more."""
        with contextlib.suppress(Trouble, OSError, ValueError, http.client.HTTPException, AttributeError):
            c = self.open(2)
            try:
                c.request(verb, self.path, json.dumps(m).encode() if m else None, self.head(m))
                c.getresponse().read(1000)
            finally:
                c.close()

    def ask(self, m, seconds, stop):
        c, done, late, wire, sent = self.open(seconds), threading.Event(), threading.Event(), [], False
        def watch():
            end = time.time() + seconds
            while not done.wait(.2):
                if wire and (stop.is_set() or time.time() > end):
                    late.set()
                    with contextlib.suppress(OSError):
                        wire[0].shutdown(socket.SHUT_RDWR)
                    return
        threading.Thread(target=watch, daemon=True).start()
        try:
            c.connect()
            wire.append(c.sock)                           # kept here: http.client forgets it when the server will close
            if stop.is_set():
                raise OSError
            body, head = json.dumps(m).encode(), self.head(m)
            sent = True
            c.request('POST', self.path, body, head)
            r = c.getresponse()
            if r.status in (401, 403):
                raise Trouble('The site refused access (%d). Check the access token%s. Signing in through a browser is not supported.' % (r.status, '' if not self.token else ': it may have expired or been withdrawn' if r.status == 401 else ': it may not allow this'))
            if 300 <= r.status < 400:
                raise Trouble('The site redirects to another address. Enter the final address instead.')
            if r.status == 404 and self.session:
                self.session = None
                raise Trouble('The site no longer knows this connection. The next call opens a new one.')
            if r.status in (400, 404) and 'id' in m:       # a server of 2026-07-28 or later says here what it speaks or what was wrong
                with contextlib.suppress(ValueError):
                    v = json.loads(r.read(100_000))
                    if isinstance(v, dict) and isinstance(v.get('error'), dict) and isinstance(v['error'].get('code'), int):
                        return v
            if r.status not in (200, 202):
                raise unsure('The site answered with error %d.' % r.status, r.status >= 500)
            session = r.getheader('Mcp-Session-Id')
            if session and not self.modern and re.fullmatch(r'[\x21-\x7e]{1,500}', session):
                self.session = session
            if 'id' not in m or r.status == 202:
                return None
            if 'text/event-stream' in (r.getheader('Content-Type') or ''):
                seen, data = 0, []
                while line := r.readline(BIG):
                    seen += len(line)
                    if seen > BIG:
                        raise unsure('The answer was too large.')
                    line = line.decode('utf-8', 'replace').rstrip('\r\n')
                    if line.startswith('data:'):
                        data.append(line[5:].lstrip())
                    elif not line and data:
                        event, data = '\n'.join(data), []
                        if not event.strip():                 # an event with empty data carries no message
                            continue
                        v = json.loads(event)
                        for x in v if isinstance(v, list) else [v]:
                            if x.get('id') == m['id'] and 'method' not in x:
                                return x
                raise ValueError('it closed the connection without an answer')
            raw = r.read(BIG + 1)
            if len(raw) > BIG:
                raise unsure('The answer was too large.')
            v = json.loads(raw)
            return next((x for x in v if x.get('id') == m['id']), {}) if isinstance(v, list) else v
        except (OSError, http.client.HTTPException, ValueError, AttributeError) as e:
            raise unsure('Stopped.' if stop.is_set() else 'The site did not answer in time.' if late.is_set() else ONLINE['AGAIN'] if ONLINE['told'](e) == ONLINE['AGAIN'] else 'The site could not be used: %s.' % (self.cover(str(e))[:200] or type(e).__name__), sent)
        finally:
            done.set()
            c.close()                                     # for a server of 2026-07-28 or later this is the message to stop
            if late.is_set() and 'id' in m and m['method'] != 'initialize' and not self.modern:
                self.quick('POST', cancelled(m))

    def close(self):
        if self.session:
            self.quick('DELETE')


def newer(error):
    """The versions named by a server that no longer knows the greeting (MCP 2026-07-28 and later), or None."""
    data = error.get('data') if isinstance(error, dict) else None
    listed = data.get('supported') if isinstance(data, dict) else None
    return [v for v in listed if isinstance(v, str) and re.fullmatch(r'\d{4}-\d\d-\d\d', v)][:5] or None if isinstance(listed, list) else None


class Client:
    """One open connection. Greets as the versions up to 2025-11-25 do, so nothing changes for them; a server that answers
    this with an error is asked once whether it speaks 2026-07-28."""
    modern, me = False, dict(name='mcp-client', version='1')

    def __init__(self, way, stop, cover=str):
        self.way, self.stop, self.n, self.left, self.cover = way, stop, 0, [], cover
        way.cover = cover
        try:
            v = self.ask('initialize', dict(protocolVersion=VERSION, capabilities={}, clientInfo=self.me), 60)
        except Refusal as e:
            return self.meet(e)
        if v.get('protocolVersion') not in KNOWN:
            raise Trouble('It speaks a version of MCP this app does not know.')
        if isinstance(way, Site):
            way.version = v['protocolVersion']
        self.name(v.get('serverInfo'))
        way.ask(dict(jsonrpc='2.0', method='notifications/initialized'), 15, stop)

    def name(self, info):
        self.server = self.cover(str(info.get('name', '')) if isinstance(info, dict) else '')[:80]

    def meet(self, first):
        listed = newer(first.error)
        if listed and MODERN not in listed:
            raise Trouble('It only speaks versions of MCP this app does not know (%s).' % ', '.join(listed))
        self.modern = self.way.modern = True
        if isinstance(self.way, Site):
            self.way.version = MODERN
        try:
            v = self.ask('server/discover', {}, 20)
        except Trouble:
            raise first
        listed = newer(dict(data=dict(supported=v.get('supportedVersions')))) or []
        if MODERN not in listed:
            raise Trouble('It only speaks versions of MCP this app does not know (%s).' % ', '.join(listed))
        self.name((v.get('_meta') or {}).get(META + 'serverInfo') if isinstance(v.get('_meta'), dict) else None)

    def ask(self, method, params, seconds):
        self.n += 1
        if self.modern:
            params = dict(params, _meta={META + 'protocolVersion': MODERN, META + 'clientInfo': self.me, META + 'clientCapabilities': {}})
        m = self.way.ask(dict(jsonrpc='2.0', id=self.n, method=method, params=params), seconds, self.stop)
        if not isinstance(m, dict) or 'error' in m or not isinstance(m.get('result'), dict):
            e = m.get('error') if isinstance(m, dict) else None
            r = Refusal('It answered with an error: ' + self.cover(str(e.get('message', '') if isinstance(e, dict) else 'no result'))[:400])
            r.error, r.sent = e, not e
            raise r
        kind = m['result'].get('resultType', 'complete')
        if self.modern and kind != 'complete':
            raise Trouble('It asks for more information during the call. That is not supported, so the call was not finished.' if kind == 'input_required' else 'It gave a kind of answer this app does not know.')
        return m['result']

    def tools(self):
        """The tools that can be used. The names of the others are in `left`."""
        found, cursor, out = [], None, Tools()
        for _ in range(20):
            v = self.ask('tools/list', dict(cursor=cursor) if cursor else {}, 60)
            found += v.get('tools') or []
            cursor = v.get('nextCursor')
            if not cursor or len(found) > 300:
                break
        for t in found[:300]:
            with contextlib.suppress(ValueError):
                t = json.loads(self.cover(json.dumps(t, ensure_ascii=False)))   # a server may repeat our password anywhere
            good, rules = describe(t), {}
            if good and self.modern and isinstance(self.way, Site):
                rules = mirror(good['schema'])
            if good and rules is not None:
                out.append(good)
                if isinstance(self.way, Site):
                    self.way.mirror[good['name']] = rules
            else:
                out.left.append(str(t.get('name', '') if isinstance(t, dict) else '')[:60] or 'a tool without a name')
        if cursor or len(found) > 300:
            out.left.append('everything after the first %d' % min(300, len(found)))
        self.left = out.left
        return out

    def call(self, name, args):
        v = self.ask('tools/call', dict(name=name, arguments=args), 180)
        parts = []
        for c in v.get('content') or []:
            if not isinstance(c, dict):
                continue
            if c.get('type') == 'text':
                parts.append(str(c.get('text', '')))
            elif c.get('type') == 'resource' and isinstance(c.get('resource'), dict) and 'text' in c['resource']:
                parts.append(str(c['resource']['text']))
            else:
                parts.append('[%s left out: only text is passed on]' % str(c.get('type', 'something'))[:30])
        if not parts and v.get('structuredContent') is not None:
            parts.append(json.dumps(v['structuredContent'], ensure_ascii=False))
        text, failed = self.cover('\n'.join(parts))[:60000] or '[no text]', bool(v.get('isError'))
        return text + (kept_out(text, self.way.opened) if failed and isinstance(self.way, Program) else ''), failed


class Tools(list):
    """Usable tools, and in `left` the names of those that were left out."""
    def __init__(self):
        super().__init__()
        self.left = []


def describe(t):
    """Keeps what the owner reviews and the model is told, with a fingerprint of exactly that."""
    if not isinstance(t, dict) or not re.fullmatch(r'[\w./:-]{1,128}', str(t.get('name', ''))):
        return None
    schema = t.get('inputSchema') if isinstance(t.get('inputSchema'), dict) else ASK
    core = dict(name=t['name'], about=str(t.get('description') or '')[:4000], schema=schema)
    raw = json.dumps(core, sort_keys=True)
    return None if len(raw) > 60000 else dict(core, hash=hashlib.sha256(raw.encode()).hexdigest())


def brief(schema):
    """The inputs as told to the model, without long extras."""
    if len(json.dumps(schema)) <= 3000:
        return schema
    kinds = {k: {a: (b[:200] if isinstance(b, str) else b) for a, b in v.items() if a in ('type', 'description', 'enum') and len(json.dumps(b)) < 1500} for k, v in list((schema.get('properties') or {}).items())[:30] if isinstance(v, dict)}
    return dict(type='object', properties=kinds, required=[k for k in schema.get('required') or [] if k in kinds])


def coerce(args, schema):
    """The model writes every value as text. Turns them into the types the tool asks for."""
    kinds, out = schema.get('properties') or {}, {}
    for k, v in args.items():
        if k not in kinds and kinds:
            raise Trouble('This tool has no input called “%s”. It takes: %s.' % (k[:60], ', '.join(list(kinds)[:30])))
        spec = kinds.get(k) if isinstance(kinds.get(k), dict) else {}
        kind = spec.get('type')
        kind = kind if isinstance(kind, list) else [kind]
        for branch in (spec.get('anyOf') or []) + (spec.get('oneOf') or []):   # a field written as a choice (anyOf/oneOf): a plain text stays text when text is one of the choices
            if isinstance(branch, dict):
                kind += branch['type'] if isinstance(branch.get('type'), list) else [branch.get('type')]
        kind = [t for t in kind if t] or [None]
        if 'string' not in kind and any(x in kind for x in ('integer', 'number', 'boolean', 'object', 'array', 'null')) or kind == [None]:
            try:
                v = json.loads(v.strip().lower() if 'boolean' in kind else v)
            except ValueError:
                if kind != [None]:
                    raise Trouble('The input “%s” must be %s, written as JSON.' % (k[:60], ' or '.join(map(str, kind))))
        out[k] = v
    missing = [k for k in schema.get('required') or [] if k not in out]
    if missing:
        raise Trouble('Missing input: %s.' % ', '.join(map(str, missing[:20])))
    return out


# ---- skills and plugins

def header(text):
    """The few simple `name: value` lines between --- marks at the top, and the rest."""
    m = re.match(r'﻿?---\s*\n(.*?)\n---\s*(?:\n|$)(.*)', text, re.S)
    if not m:
        return {}, text
    top, last = {}, None
    for line in m[1].split('\n'):
        if k := re.match(r'([\w-]+):\s*(.*)', line):
            last = k[1].lower()
            top[last] = '' if k[2] in ('|', '>', '|-', '>-') else k[2].strip().strip('"\'')
        elif last and line.startswith((' ', '\t')):
            top[last] = (top[last] + ' ' + line.strip()).strip()
    return top, m[2].strip()


def plainfile(path, limit=200000):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        return None
    try:
        return path.read_text('utf-8')
    except UnicodeDecodeError:
        return None


def skills_in(folder):
    """[(name, about, only for the owner to choose, file)] for every <folder>/<any>/SKILL.md."""
    found = []
    if not folder.is_dir() or folder.is_symlink():
        return found
    for d in sorted(folder.iterdir())[:200]:
        text = None if d.is_symlink() else plainfile(d / 'SKILL.md')
        if text:
            top, _ = header(text)
            name = re.sub(r'[^\w -]', '', top.get('name') or d.name).strip()[:60]
            if name:
                found.append((name, top.get('description', '')[:400], top.get('disable-model-invocation', '').split('#')[0].strip(' "\'').lower() not in ('', 'false', 'no', 'off', 'null', '~'), d / 'SKILL.md'))
    return found


def listing(folder):
    """Every file as ([path, may be run], digest), in a fixed order. Links and odd files are refused."""
    total, size = 0, 0
    for d, dirs, files in os.walk(folder):
        dirs.sort()
        for n in sorted(f for f in files if f != '.DS_Store') + [x for x in dirs if os.path.islink(os.path.join(d, x))]:
            p = P(d, n)
            if p.is_symlink() or not p.is_file():
                raise Trouble('The folder contains a link or special file (%s), so it was not added.' % p.relative_to(folder))
            total, size = total + 1, size + p.stat().st_size
            if total > 3000 or size > 60_000_000:
                raise Trouble('That folder is too large for a plugin (over 3,000 files or 60 MB).')
            yield [str(p.relative_to(folder)), bool(p.stat().st_mode & 0o111)], hashlib.sha256(p.read_bytes()).digest()


def measure(folder):
    """Fingerprint of every file and its path."""
    digest = hashlib.sha256()
    for name, inside in listing(folder):
        digest.update(json.dumps(name).encode() + inside)
    return digest.hexdigest()


PLACES = ('CLAUDE_PLUGIN_ROOT', 'CLAUDE_PLUGIN_DATA', 'CLAUDE_PROJECT_DIR', 'DENBOX_PYTHON')   # the last one is the Python that comes with DENBOX
SETS = ('PATH', 'HOME', 'TMPDIR')                 # and DYLD_…, LD_…: set by DENBOX, never by a plugin or a password


def reach(n, s):
    """One entry of a plugin's .mcp.json as a connection, or the reason why it is left out."""
    if not isinstance(s, dict):
        return 'it cannot be read'
    if '${user_config.' in json.dumps(s):
        return 'it needs settings that cannot be filled in here'
    given = lambda t: re.sub(r'\$\{(\w+):-([^}]*)\}', lambda m: '${%s}' % m[1] if m[1] in PLACES else m[2], str(t))
    asks = lambda t: [v for v in re.findall(r'\$\{(\w+)\}', t) if v not in PLACES]
    if s.get('command'):
        target, env = [given(a) for a in [s['command'], *(s.get('args') or [])]], {str(k): given(v) for k, v in (s.get('env') or {}).items()}
        if open_ := asks(' '.join(target)):
            return 'it puts %s into the command line, where other programs on this Mac can read it' % ', '.join(open_[:5])
        wanted = sorted(set(asks('\n'.join(env.values()))))
        if taken := [k for k in [*env, *wanted] if k in SETS or k.startswith(('DYLD_', 'LD_'))]:
            return 'it changes %s' % ', '.join(taken[:5])
        if not all(re.fullmatch(r'[A-Za-z_]\w{0,60}', w) for w in wanted):
            return 'one of its passwords has a name that cannot be used'
        return dict(name=n, kind='program', target=target, env=env, secrets=wanted)
    if not s.get('url'):
        return 'it names neither a program nor an address'
    if s.get('type') in ('sse', 'ws'):
        return 'it uses %s, which is not supported' % dict(sse='the old HTTP+SSE way', ws='WebSocket')[s['type']]
    if s.get('headersHelper') is not None:
        return 'it runs a command to make its headers'
    if s.get('oauth') is not None:
        return 'it needs signing in through a browser'
    url, env = given(s['url']), heads({str(k): given(v) for k, v in (s.get('headers') or {}).items()})
    if isinstance(env, str):
        return env
    if '${' in url:
        return 'its address is not complete'
    try:
        endpoint(url)
    except Trouble as e:
        return 'its address cannot be used. ' + str(e)
    return dict(name=n, kind='web', target=url, env=env, secrets=['TOKEN'] if '${TOKEN}' in ''.join(env.values()) else [])


def hooks(folder, named):
    """How many commands would run by themselves and when, for the label. They are only counted."""
    found = {}
    def count(v):
        for event, groups in v.items() if isinstance(v, dict) else []:
            for g in groups if isinstance(groups, list) else []:
                found[str(event)[:40]] = found.get(str(event)[:40], 0) + len((g.get('hooks') if isinstance(g, dict) else None) or [])
    with contextlib.suppress(ValueError, AttributeError, TypeError):
        count(json.loads(plainfile(folder / 'hooks/hooks.json') or '{}').get('hooks'))
    for v in named if isinstance(named, list) else [named]:
        with contextlib.suppress(TypeError, AttributeError):
            count(v.get('hooks', v) if isinstance(v, dict) else None)
    n = sum(found.values())
    return 'hooks (%d command%s: %s)' % (n, '' if n == 1 else 's', ', '.join(sorted(found)[:12])) if n else 'hooks'


# (a file or folder of the plugin, a name in plugin.json, what it is called, why it is not used)
UNUSED = (('hooks', 'hooks', 'hooks', 'These commands would run by themselves. DENBOX AI never runs them.'),
          ('agents', 'agents', 'agents', 'DENBOX AI has its own agent.'),
          ('.lsp.json', 'lspServers', 'language servers', 'These programs are never started.'),
          ('output-styles', 'outputStyles', 'output styles', 'Not supported.'), ('workflows', 'workflows', 'workflows', 'Not supported.'), ('themes', 'themes', 'themes', 'Not supported.'),
          ('monitors', 'monitors', 'monitors', 'These commands would run by themselves. DENBOX AI never runs them.'),
          ('bin', '', 'programs in bin', 'Never started. Only a connection you allow starts a program.'),
          ('', 'mcpServers', 'connections named in plugin.json', 'Only the file .mcp.json is read.'), ('', 'skills', 'skill folders named in plugin.json', 'Only the folder “skills” is read.'), ('', 'commands', 'prompts named in plugin.json', 'Only the folder “commands” is read.'),
          ('', 'userConfig', 'settings to fill in', 'They cannot be filled in here.'), ('', 'channels', 'channels', 'Not supported.'), ('', 'dependencies', 'other plugins it needs', 'They are not added with it.'), ('', 'engines', 'the app version it asks for', 'It is not compared with this app.'))


def inspect(folder):
    """What a plugin folder offers, and in `skipped` what is not taken over and why. Reads only; runs nothing."""
    folder = P(folder)
    manifest = next((t for f in ('.claude-plugin/plugin.json', 'denbox-plugin.json') if (t := plainfile(folder / f))), None)
    if manifest is None:
        raise Trouble('That folder is not a plugin. It has no .claude-plugin/plugin.json or denbox-plugin.json.')
    try:
        m = json.loads(manifest)
        name = m['name']
        assert isinstance(name, str)
    except (ValueError, KeyError, TypeError, AssertionError):
        raise Trouble('The plugin’s description file cannot be read.')
    name = re.sub(r'[^\w-]', '-', name)[:50].strip('-')
    if not name:
        raise Trouble('The plugin has no usable name.')
    extra = {**m, **(m['experimental'] if isinstance(m.get('experimental'), dict) else {})}
    parts = [(key, label, why) for f, key, label, why in UNUSED if f and (folder / f).exists() or key and extra.get(key)]
    skipped = [[hooks(folder, extra.get(key)) if label == 'hooks' else label, why] for key, label, why in parts]
    found = skills_in(folder / 'skills')
    used = {f.parent.name for *_, f in found}
    if (folder / 'skills').is_dir() and not (folder / 'skills').is_symlink():
        skipped += [['skill “%s”' % d.name[:60], 'Its SKILL.md is a link, too large or not text.'] for d in sorted((folder / 'skills').iterdir()) if d.name not in used and os.path.lexists(d / 'SKILL.md')][:50]
    if (folder / 'SKILL.md').is_file():
        skipped.append(['SKILL.md at the top', 'Only skills in the folder “skills” are read.'])
    prompts = []
    if (folder / 'commands').is_dir() and not (folder / 'commands').is_symlink():
        for f in sorted((folder / 'commands').glob('*.md'))[:100]:
            if text := plainfile(f, 50000):
                top, body = header(text)
                prompts.append([f.stem[:60], top.get('description', '')[:300], body.replace('$ARGUMENTS', '').strip()])
            else:
                skipped.append(['prompt “%s”' % f.stem[:60], 'It is a link, empty, too large or not text.'])
    links, text = [], plainfile(folder / '.mcp.json')
    if text:
        try:
            servers = json.loads(text)
            servers = list(servers.get('mcpServers', servers).items())
        except (ValueError, AttributeError):
            raise Trouble('The plugin’s .mcp.json cannot be read.')
        names = set()
        for n, s in servers[:20]:
            try:
                l = 'it has no usable name' if not slug(n) else 'another connection has the same name' if slug(n) in names else reach(n, s)
            except (AttributeError, TypeError, ValueError):
                l = 'it cannot be read'
            if isinstance(l, dict):
                links.append(l)
                names.add(slug(n))
            else:
                skipped.append(['connection “%s”' % n[:60], l[0].upper() + l[1:] + ('' if l.endswith('.') else '.')])
        if len(servers) > 20:
            skipped.append(['connections 21 to %d' % len(servers), 'A plugin can bring 20 at most.'])
    elif os.path.lexists(folder / '.mcp.json'):
        skipped.append(['.mcp.json', 'It is a link, empty, too large or not text.'])
    says = m['access'] if isinstance(m.get('access'), dict) else {}   # what its maker says about it; what it may really do, the owner and the sandbox decide
    access = [[k, [str(v)[:200] for v in says[k][:10]]] for k in ('reads', 'writes', 'sends') if isinstance(says.get(k), list) and says[k]]
    return dict(name=name, access=access, version=str(m.get('version', ''))[:30], about=str(m.get('description', ''))[:500], skills=[[n, a] for n, a, *_ in found], manual=[n for n, _, own, _ in found if own], prompts=prompts, links=links, ignored=[label for _, label, _ in parts], skipped=skipped)


def slug(text):
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')[:40]


def spare(top, name):
    """A folder in `top` that is not taken yet: the short ASCII form of the name when that is free, otherwise a short hash of the whole name (so a name in any script, or one that only differs past the first letters, still gets its own folder)."""
    base = slug(name)
    if base and not (top / base).exists():
        return top / base
    tag = hashlib.sha1(name.encode('utf-8')).hexdigest()[:10]
    return top / ('%s-%s' % (base[:29], tag) if base else tag)


def heads(given):
    """The headers of a web service in .mcp.json with one password at most, called TOKEN from here on; or why not."""
    if not isinstance(given, dict) or not all(isinstance(v, str) and re.fullmatch(r'[\x20-\x7e]{0,500}', v) for v in given.values()):
        return 'its headers cannot be read'
    for k in given:
        if not re.fullmatch(r"[\w!#$%&'*+.^`|~-]{1,100}", k, re.A) or k.lower() in ('host', 'connection', 'content-length', 'content-type', 'transfer-encoding', 'accept', 'cookie') or k.lower().startswith('mcp-'):
            return 'it sets the header %s' % k[:60]
    if len(set(re.findall(r'\$\{([^}]*)\}', ''.join(given.values())))) > 1:
        return 'it needs more than one password'
    return {k: re.sub(r'\$\{[^}]*\}', '${TOKEN}', v) for k, v in given.items()}


COLUMNS = ('id', 'name', 'kind', 'target', 'env', 'secrets', 'net', 'folder', 'isOn', 'tools', 'tested', 'plugin', 'note', 'scope')
KEEP = 3                                          # versions of a plugin that stay beside the one in use


# Where something may be used, as text in the database: '' every project, 'new' none yet, otherwise a list of folders.
def spread(text):
    return None if text == '' else [] if text == 'new' else json.loads(text)


def moved(text, where, here):
    """The same after the owner's choice: `add` or `drop` the open project, `all` or `none`."""
    if where in ('add', 'drop') and not here:
        raise Trouble('Open a project folder first.')
    if where not in ('add', 'drop', 'all', 'none'):
        raise Trouble('That choice does not exist.')
    return '' if where == 'all' else '[]' if where == 'none' else json.dumps([p for p in spread(text) or [] if p != here] + ([here] if where == 'add' else []))


def without(text, was, now):
    """What is left of one choice of projects after another one went from `was` to `now`. It never grows."""
    mine, was, now = spread(text), spread(was), spread(now)
    if now is None or was is not None and set(was) <= set(now):
        return text
    if mine is None:
        return json.dumps(now)
    return json.dumps([p for p in mine if p in now or was is not None and p not in was])


def settled(l):
    """A connection of a plugin's folder as it is stored: a web service with the usual spelling of its address and with room for one access token, which a plugin need not mention."""
    return dict(l, target=endpoint(l['target'])[0], secrets=['TOKEN']) if l['kind'] == 'web' else l


def alike(a, b):
    """The same connection in two versions of a plugin: same program or address, settings and passwords asked for."""
    try:
        a, b = settled(a), settled(b)
    except Trouble:   # an address that cannot be used
        return False
    return all(a[k] == b[k] for k in ('kind', 'target', 'env', 'secrets'))


def opened(folder):
    """The same folder, after the folders in it may be changed again: some programs close their own, as Go does with its cache, and what is in them would stay behind."""
    todo = [folder]
    while todo:
        with contextlib.suppress(OSError):
            os.chmod(d := todo.pop(), 0o700, follow_symlinks=False)
            todo += [e.path for e in os.scandir(d) if e.is_dir(follow_symlinks=False)]
    return folder


def fits(r, project):
    return r['scope'] is None or bool(project) and str(project) in r['scope']


def owner(kind, target, env=None):
    """Stands for the program or address a password was entered for, with the settings it gets: they can name an address, too."""
    return hashlib.sha256(json.dumps([kind, target] + ([env] if env else []), sort_keys=True).encode()).hexdigest()


# ---- the owner's list

class Extend:
    """Owns the lists. Methods run on the main thread unless marked; `emit` may be called from any."""
    def __init__(self, db, trash, vault=None):
        self.db, self.trash, self.vault_ = db, trash, vault
        old = db.execute("select 1 from sqlite_master where name='plugins'").fetchone() and not db.execute("select 1 from sqlite_master where name='skill_use'").fetchone()
        db.executescript('''
            create table if not exists links(id integer primary key,name text unique collate nocase,kind text,target text,env text default '{}',secrets text default '[]',net integer default 0,folder text default 'No',isOn integer default 0,tools text default '[]',tested real,plugin text default '');
            create table if not exists tool_log(id integer primary key,at real,link text,tool text,args text,outcome text,ms integer,size integer);
            create table if not exists plugins(name text primary key,version text,about text,print text,isOn integer default 0,added real);
            create table if not exists plugin_versions(id integer primary key,name text,version text,about text,print text,isOn integer,added real,at text,links text,since real);
        ''')
        have = {c[1] for c in db.execute('pragma table_info(links)')}
        if 'note' not in have:
            db.execute("alter table links add column note text default '[]'")   # names of tools that cannot be used
        if 'scope' not in have:
            db.execute("alter table links add column scope text default ''")    # '' is every project, as before there was a choice; new ones start with none
        if 'at' not in {c[1] for c in db.execute('pragma table_info(plugins)')}:
            db.execute("alter table plugins add column at text default ''")     # its folder in `plugins`; '' is its name
        for t in ('plugins', 'plugin_versions'):
            if 'place' not in {c[1] for c in db.execute('pragma table_info(%s)' % t)}:
                db.execute("alter table %s add column place text default ''" % t)   # the folder it was copied from; '' is not known
        db.execute('begin')   # the table and what goes into it arrive together: if the first start ends here, the next one does all of it
        db.execute('create table if not exists skill_use(source text,name text collate nocase,scope text,primary key(source,name))')
        if old:   # skills that were there before the choice of projects stay as they are
            for n, in db.execute('select name from plugins').fetchall():
                db.executemany("insert or ignore into skill_use values(?,?,'')", [(n, s) for s, *_ in skills_in(self.home(n) / 'skills')])
        db.commit()

    @property
    def vault(self):
        if self.vault_ is None:
            self.vault_ = Vault()
        return self.vault_

    # ---- connections
    def links(self):
        keys = ('id', 'name', 'kind', 'target', 'env', 'secrets', 'net', 'folder', 'on', 'tools', 'tested', 'plugin', 'left', 'scope')
        rows = [dict(zip(keys, r)) for r in self.db.execute('select id,name,kind,target,env,secrets,net,folder,isOn,tools,tested,plugin,note,scope from links order by name')]
        for r in rows:
            r['damaged'] = not OWN['whole'](dict(r, note=r['left']))
            if r['damaged']:   # its values cannot be read: it is listed so that it can be removed, and does nothing
                r.update(name=str(r['name']), kind='program', target='[]', env='{}', secrets='[]', net=0, folder='No', on=0, tools='[]', tested=None, left='[]', scope='new')
            r['target'], r['env'], r['secrets'], r['tools'], r['left'] = (json.loads(r[k]) for k in ('target', 'env', 'secrets', 'tools', 'left'))
            r['where'], r['scope'] = r['scope'], spread(r['scope'])      # None: every project. Otherwise the folders it may be used in
            r['account'] = 'connection %d ' % r['id']
        return rows

    def link(self, i):
        for r in self.links():
            if r['id'] == int(i):
                return r
        raise Trouble('That connection is no longer listed.')

    def save(self, x, plugin=''):
        if x.get('id') and (was := self.link(x['id']))['plugin']:   # a plugin decides what runs; the owner decides what it may do
            x, plugin = dict(x, **{k: was[k] for k in ('name', 'kind', 'target', 'secrets')}), was['plugin']
        name = re.sub(r'\s+', ' ', str(x.get('name', ''))).strip()[:50]
        if not any(ch.isalnum() for ch in name):
            raise Trouble('Give the connection a name with letters or digits.')
        kind, net, folder = x.get('kind'), bool(x.get('net')), x.get('folder') if x.get('folder') in ('No', 'Read', 'Change') else 'No'
        if kind == 'web':
            target, net, folder = endpoint(x['target'])[0], True, 'No'
            if typed_secret(target):
                raise Trouble('The web address holds a key. Take it out and put it into Access token: that field is kept in your Keychain.')
            names = ['TOKEN']
            if not re.fullmatch(r'[\x21-\x7e]*', str((x.get('values') or {}).get('TOKEN') or '').strip()):
                raise Trouble('An access token has only letters, digits and signs, without spaces or line breaks.')
        elif kind == 'program':
            target = x['target']
            if isinstance(target, str):
                try:
                    target = shlex.split(target)
                except ValueError:
                    raise Trouble('The command has an unfinished quotation mark.')
            if not target or len(json.dumps(target)) > 4000:
                raise Trouble('Write the command that starts the program.')
            if not plugin:
                program(target[0])
                if typed_secret(target):
                    raise Trouble('The command holds a key or password. Take it out and enter it below as a password: those are kept in your Keychain and given to the program as a variable.')
            names = [n for n in x.get('secrets') or [] if n]
            if not all(re.fullmatch(r'[A-Za-z_]\w{0,60}', n) for n in names) or set(SETS) & set(names) or any(n.startswith(('DYLD_', 'LD_')) for n in names):
                raise Trouble('A password name must look like API_KEY.')
        else:
            raise Trouble('Choose a program or a web address.')
        i = x.get('id')
        if i and self.link(i)['damaged']:
            raise Trouble('The settings of “%s” are damaged. Remove it and add it again.' % self.link(i)['name'])
        if any(r['id'] != i and (r['name'].strip().lower() == name.lower() or (slug(name) and slug(r['name']) == slug(name))) for r in self.links()):   # by the name itself, so two names in a non-ASCII script no longer look the same through an empty slug
            raise Trouble('There is already a connection called “%s”.' % name)
        if i:
            old = self.link(i)
            same = alike(old, dict(old, kind=kind, target=target)) and (not any(self.vault.find(old['account'] + n)[0] for n in old['secrets']) or self.meant(old['id'], kind, target, old['env']))   # only a password that is stored has to be for this one
            if not same:   # a different server must not receive the old one's passwords or approvals
                for n in old['secrets']:
                    self.vault.drop(old['account'] + n)
                self.vault.drop(old['account'] + 'for')
            else:
                for n in set(old['secrets']) - set(names):
                    self.vault.drop(old['account'] + n)
            self.db.execute('update links set name=?,kind=?,target=?,secrets=?,net=?,folder=?,isOn=isOn*?,tools=?,tested=?,scope=? where id=?', (name, kind, json.dumps(target), json.dumps(names), net, folder, same, json.dumps(old['tools'] if same else []), old['tested'] if same else None, old['where'] if same else 'new', i))
            self.less(old, lambda l: l.update(net=l['net'] and int(net), folder=min(l['folder'], folder, key=('No', 'Read', 'Change').index)))
        else:
            # Never reuse a number: a leftover Keychain item must not reach a new connection.
            i = self.number()
            self.db.execute('insert into links(id,name,kind,target,env,secrets,net,folder,plugin,scope) values(?,?,?,?,?,?,?,?,?,\'new\')', (i, name, kind, json.dumps(target), json.dumps(x.get('env') or {}), json.dumps(names), net, folder, plugin))
        self.db.commit()
        for n, v in (x.get('values') or {}).items():
            if n in names and str(v).strip():
                self.vault.put('connection %d for' % i, owner(kind, target, self.link(i)['env']))
                self.vault.put('connection %d %s' % (i, n), str(v).strip())
        return i

    def number(self):
        used = [i for i, in self.db.execute('select id from links')] + [l['id'] for k in self.kept() for l in k['links']]
        return max([int(time.time()), *(i + 1 for i in used)])

    def remove(self, i):
        r = self.link(i)
        for n in [*r['secrets'], 'for'] if r['secrets'] else []:
            self.vault.drop(r['account'] + n)
        self.db.execute('delete from links where id=?', (r['id'],))
        self.db.commit()
        self.forget(r['id'])

    def switch(self, i, on):
        r = self.link(i)
        if on and not r['tested']:
            raise Trouble('Connect once first, so you can see its tools.')
        if on and r['plugin']:
            self.intact(r['plugin'])
        self.db.execute('update links set isOn=? where id=?', (bool(on), r['id']))
        self.db.commit()
        if on and r['where'] == 'new' and self.here():
            self.scope(i, 'add')
        if not on:
            self.less(r, lambda l: l.update(isOn=0))

    def here(self):
        """The open project; the agent fills this in."""

    def scope(self, i, where):
        """In which projects a connection may be used."""
        r = self.link(i)
        now = moved(r['where'], where, str(self.here() or ''))
        self.db.execute('update links set scope=? where id=?', (now, r['id']))
        self.db.commit()
        self.less(r, lambda l: l.update(scope=without(l['scope'], r['where'], now)))

    def lend(self, name, where):
        """In which projects the agent may pick a skill. The owner can always pick it."""
        s = self.skill(name)
        self.db.execute('insert or replace into skill_use values(?,?,?)', (s['source'], s['name'], moved(s['where'], where, str(self.here() or ''))))
        self.db.commit()

    def permit(self, t, project):
        """Looks again, right before a call, whether everything the owner allowed is still so."""
        r = next((r for r in self.links() if r['id'] == t['link']), None)
        if not r or not r['on'] or r['plugin'] and not self.active(r['plugin']):
            raise Trouble('This connection was switched off.')
        if not fits(r, project):
            raise Trouble('This connection is not allowed in this project.')
        if (r['net'], r['folder']) != (t['net'], t['folder']):   # a program that is running still has what it was given
            raise Trouble('What this connection may reach was changed.')
        now = next((q for q in r['tools'] if q['name'] == t['tool']), None)
        if not now or not now.get('on') or now['hash'] != t['hash']:
            raise Trouble('This tool was switched off or changed.')
        if r['plugin']:
            self.intact(r['plugin'])

    def active(self, plugin):
        row = self.db.execute('select isOn from plugins where name=?', (plugin,)).fetchone()
        return bool(row and row[0])

    def allow(self, i, name, on):
        r = self.link(i)
        for t in r['tools']:
            if t['name'] == name:
                t['on'] = bool(on)
                t.pop('changed', None)
        self.db.execute('update links set tools=? where id=?', (json.dumps(r['tools']), r['id']))
        self.db.commit()
        if not on:
            self.less(r, lambda l: l.update(tools=json.dumps([dict(t, on=False) if t['name'] == name else t for t in json.loads(l['tools'])])))

    def less(self, r, change):
        """What the owner takes away from a plugin's connection is taken away in its other versions too, so that no change of
        version brings it back. What the owner allows counts for the version in use only."""
        if not r['plugin']:
            return
        for k in self.kept(r['plugin']):
            for l in k['links']:
                if slug(l['name']) == slug(r['name']):
                    change(l)
            self.db.execute('update plugin_versions set links=? where id=?', (json.dumps(k['links']), k['id']))
        self.db.commit()

    def meant(self, i, kind, target, env):
        """Whether the passwords of connection i were entered for this program or address. Earlier versions did not write down for which, or not the settings: such a one counts, unless this
        history came back with a backup (the row for all skills, see own.py). Then the numbers may be those of other connections, and it is entered again."""
        was = self.vault.get('connection %d for' % i)
        return was == owner(kind, target, env) or was in (None, owner(kind, target)) and not self.db.execute("select 1 from skill_use where source='' and name='*'").fetchone()

    def saved(self, i, names):
        """Which passwords of connection i are in the Keychain. If the Keychain does not answer, none: using or saving one says why, and the rest of the page is not held up."""
        with contextlib.suppress(Trouble):
            return [n for n in names if self.vault.find('connection %d %s' % (i, n))[0]]
        return []

    def ready(self, i):
        """Everything needed to connect, gathered on the main thread."""
        r = self.link(i)
        if r['damaged']:
            raise Trouble('The settings of “%s” are damaged, so it cannot be used. Remove it and add it again.' % r['name'])
        r['values'] = {n: v for n in r['secrets'] if (v := self.vault.get(r['account'] + n))}
        if r['values']:   # entered for one program or address, and given to no other, whatever the list says now
            if self.meant(r['id'], r['kind'], r['target'], r['env']):
                now = owner(r['kind'], r['target'], r['env'])
                if self.vault.get(r['account'] + 'for') != now: self.vault.put(r['account'] + 'for', now)   # an earlier version saved it
            else:
                raise Trouble('The password of “%s” was saved for another program or address, or before a backup was restored, so it is not used. Enter it again under Edit.' % r['name'])
        missing = [n for n in r['secrets'] if n not in r['values']]
        if missing and r['kind'] == 'program':
            raise Trouble('“%s” needs %s first. Add it under Edit.' % (r['name'], ', '.join(missing)))
        if r['plugin']:
            self.intact(r['plugin'])
            r['root'] = str(self.home(r['plugin']).resolve())
        return r

    def learned(self, i, tools):
        """Stores what a test found. New or changed tools wait for the owner."""
        r = self.link(i)
        old = {t['name']: t for t in r['tools']}
        for t in tools:
            was = old.get(t['name'])
            t['on'] = bool(was and was['hash'] == t['hash'] and was.get('on'))
            if was and was['hash'] != t['hash'] and was.get('on') or was and was.get('changed') and not t['on']:
                t['changed'] = True
        self.db.execute('update links set tools=?,note=?,tested=? where id=?', (json.dumps(tools), json.dumps(getattr(tools, 'left', [])[:50]), time.time(), r['id']))
        self.db.commit()

    def offer(self, project=None, task=''):
        """Tools for the agent in this project: {name the model uses: details}. Contacts nothing. When there are more than a model gets, those that fit the words of the task come first."""
        rows = self.links(); got = self.offered(project, rows)
        if '' not in got or not task: return got
        every = [(r, t) for r in rows if r['on'] and fits(r, project) for t in r['tools'] if t.get('on')]
        near = runpy.run_path(str(pathlib.Path(__file__).resolve().with_name('toolindex.py')))['nearest'](task, [(t['name'], r['name'], t['about']) for r, t in every])
        return self.offered(project, [dict(every[i][0], tools=[every[i][1]]) for i in near])

    def offered(self, project, rows):
        out, size, whole = {}, 0, {}   # whole: whether the files of a plugin are as they were, looked at once although it can have many rows here
        for r in rows:
            if not r['on'] or not fits(r, project):
                continue
            if (p := r['plugin']) and p not in whole:
                try:
                    self.intact(p)
                    whole[p] = self.active(p)
                except Trouble:
                    whole[p] = False
            if p and not whole[p]:
                continue
            for t in r['tools']:
                if t.get('on'):
                    # Descriptions share the model's memory with the task, so there is a limit.
                    size += min(len(t['about']), 700) + len(json.dumps(brief(t['schema'])))
                    if len(out) >= 40 or size > 24000:
                        out.setdefault('', []).append(t['name'])
                        continue
                    n = ('%s__%s' % (slug(r['name']).replace('-', '_')[:24], re.sub(r'\W', '_', t['name'])))[:80]
                    while n in out:
                        n += '_2'
                    out[n] = dict(link=r['id'], net=r['net'], folder=r['folder'], label=r['name'], tool=t['name'], hash=t['hash'], schema=t['schema'], about=t['about'],
                                  where='https://' + endpoint(r['target'])[1] if r['kind'] == 'web' and not r['target'].startswith('http://') else 'a server on this Mac' if r['kind'] == 'web' else 'a program on this Mac' + (' that may use the internet' if r['net'] else ', without internet'))
        return out

    def log(self, link, tool, args, outcome, ms, size):
        self.db.execute('insert into tool_log(at,link,tool,args,outcome,ms,size) values(?,?,?,?,?,?,?)', (time.time(), link, tool, args[:1000], outcome, ms, size))
        self.db.execute('delete from tool_log where id<=(select max(id) from tool_log)-1000')
        self.db.commit()

    # ---- skills
    def places(self, project=None):
        yield '', P('skills')
        for n, in self.db.execute('select name from plugins where isOn=1 order by name'):
            yield n, self.home(n) / 'skills'
        if project:
            for d in ('.denbox/skills', '.claude/skills'):
                yield 'project', P(project) / d

    def skills(self, project=None):
        """[{name, about, from, file}] with the owner's own first. The same name counts once."""
        out, seen = [], set()
        use = {(s, n.lower()): w for s, n, w in self.db.execute('select source,name,scope from skill_use')}
        for source, folder in self.places(project):
            if source and source != 'project':
                try:
                    self.intact(source)
                except Trouble:
                    continue
            for n, a, own, f in skills_in(folder):
                if n.lower() not in seen:
                    seen.add(n.lower())
                    where = '' if source == 'project' else use.get((source, n.lower()), 'new' if source else use.get(('', '*'), ''))   # '*' after a restore: none is on until the owner says so
                    out.append(dict(name=n, about=a, manual=own, source=source, file=str(f), where=where, scope=spread(where)))
        return out[:60]

    def skill(self, name, project=None):
        for s in self.skills(project):
            if s['name'].lower() == str(name).strip().lower():
                text = header(P(s['file']).read_text('utf-8'))[1]
                return dict(s, text=text if len(text) <= 12000 else text[:12000] + '\n\n[The rest of this skill was left out: it is longer than 12,000 characters.]')
        raise Trouble('There is no skill called “%s”.' % str(name)[:60])

    def write(self, x):
        name, about, text = re.sub(r'[^\w -]', '', str(x.get('name', ''))).strip()[:60], re.sub(r'\s+', ' ', str(x.get('about', ''))).strip()[:400], str(x.get('text', '')).strip()[:12000]
        if not any(ch.isalnum() for ch in name) or not text:
            raise Trouble('A skill needs a name and instructions.')
        old = str(x.get('old') or '')
        mine = {s['name'].lower(): P(s['file']).parent for s in self.skills() if not s['source']}
        manual = any(s['manual'] for s in self.skills() if not s['source'] and old and s['name'].lower() == old.lower())
        if name.lower() in mine and name.lower() != old.lower():       # a name, not a folder: two names that look different but share a folder no longer clash
            raise Trouble('You already have a skill with that name.')
        folder = mine.get(old.lower()) or spare(P('skills'), name)     # keep the folder of the skill being edited; a new one gets a free folder, by hash when the name has no usable ASCII form
        folder.mkdir(parents=True, exist_ok=True)
        (folder / '.new').write_text('---\nname: %s\ndescription: %s\n%s---\n%s\n' % (name, about.replace('---', '–'), 'disable-model-invocation: true\n' if manual else '', text), 'utf-8')
        os.replace(folder / '.new', folder / 'SKILL.md')
        if not old:                                       # written here and now, so it may be used, also after a restore that switched the others off
            self.db.execute("insert or replace into skill_use values('',?,'')", (name,))
            self.db.commit()
        if old and old.lower() != name.lower():
            self.db.execute("update or replace skill_use set name=? where source='' and name=?", (name, old))
            self.db.commit()

    def erase(self, name):
        s = self.skill(name)
        if s['source']:
            raise Trouble('That skill belongs to a plugin. Switch the plugin off instead.')
        self.trash(P(s['file']).parent)
        self.db.execute("delete from skill_use where source='' and name=?", (s['name'],))
        self.db.commit()

    # ---- plugins
    def home(self, name):
        row = self.db.execute('select at from plugins where name=?', (name,)).fetchone()
        return self.spot(row and row[0] or name)

    @staticmethod
    def spot(name, top='plugins'):
        """The folder of that name directly in `plugins` or `tooldata`. The name comes from the history: whatever is not a plain name, or is a link, stands for a folder that is not there."""
        f = P(top) / str(name)
        return f if re.fullmatch(r'\w[\w-]{0,79}(@[0-9]{1,24})?', str(name)) and not f.is_symlink() and f.resolve().parent == P(top).resolve() else P(top) / '.none'

    def forget(self, i):
        """The data of a connection is deleted for good, so it has to be the folder of a number, directly in `tooldata`."""
        f = self.spot(i, 'tooldata')
        if type(i) is int and f.is_dir():
            shutil.rmtree(opened(f), ignore_errors=True)

    def holds(self, i):
        """Whether connection i has saved something in its folder. `tmp` is made by DENBOX."""
        f = self.spot(i, 'tooldata')
        try:
            return f.is_dir() and any(n not in ('tmp', '.DS_Store') for n in os.listdir(f))
        except OSError:   # its program closed it
            return True

    def sound(self, folder, mark):
        try:
            return measure(folder) == mark
        except (Trouble, OSError):
            return False

    def intact(self, name):
        row = self.db.execute('select print from plugins where name=?', (name,)).fetchone()
        if not row or not self.sound(self.home(name), row[0]):
            raise Trouble('The files of the plugin “%s” changed after you added it, so it is blocked. Remove it and add it again.' % name)

    def plugins(self):
        out = []
        for n, v, a, on, added in self.db.execute('select name,version,about,isOn,added from plugins order by name').fetchall():
            try:
                self.intact(n)
                out.append(dict(inspect(self.home(n)), on=bool(on), added=added))
            except Trouble as e:
                out.append(dict(name=n, version=v, about=a, on=False, broken=str(e), access=[], skills=[], manual=[], prompts=[], links=[], ignored=[], skipped=[]))
            out[-1]['kept'] = [dict(id=k['id'], version=k['version'], since=k['since'], on=bool(k['isOn'])) for k in self.kept(n)]
        return out

    def add(self, folder, expect):
        """Copies a plugin the owner has just looked at. It stays off."""
        x = inspect(folder)
        self.apart(x['name'])
        if self.db.execute('select 1 from plugins where name=?', (x['name'],)).fetchone():
            raise Trouble('“%s” is already added. Remove it first to replace it.' % x['name'])
        if measure(folder) != expect:
            raise Trouble('The folder changed while you were looking at it. Open it again.')
        self.free(x['links'])
        target = P('plugins') / x['name']
        if target.exists():
            used = [self.home(n) for n, in self.db.execute('select name from plugins')] + [self.spot(k['at']) for k in self.kept()]
            if any(f.exists() and os.path.samefile(f, target) for f in used):   # never the folder of a plugin that is here
                raise Trouble('The folder for “%s” is in use by another plugin. Remove that one first.' % x['name'])
            shutil.rmtree(target)
        target.parent.mkdir(exist_ok=True)
        shutil.copytree(folder, target, ignore=shutil.ignore_patterns('.DS_Store'))
        done = []
        try:
            if measure(target) != expect:
                raise Trouble('The copy does not match the folder. Nothing was added.')
            self.db.execute('insert into plugins(name,version,about,print,added,place) values(?,?,?,?,?,?)', (x['name'], x['version'], x['about'], expect, time.time(), self.place(folder)))
            for l in x['links']:
                done.append(self.save(l, plugin=x['name']))
        except Exception:
            self.db.rollback()
            for i in done:
                self.db.execute('delete from links where id=?', (i,))
            self.db.execute('delete from plugins where name=?', (x['name'],))
            self.db.commit()
            shutil.rmtree(target, ignore_errors=True)
            raise
        self.db.commit()
        return x['name']

    def apart(self, name):
        """A Mac's disk does not usually tell capitals from small letters, so two plugins whose names differ only in that would have one folder."""
        same = lambda n: unicodedata.normalize('NFC', str(n)).casefold()
        for n, in self.db.execute('select name from plugins').fetchall():
            if n != name and same(n) == same(name):
                raise Trouble('You already have a plugin called “%s”. “%s” differs from it only in capitals, so the two cannot both be added. Remove the first one to add this one.' % (n, name))

    def free(self, links, plugin=None):
        for l in links:
            if not slug(l['name']) or any(slug(r['name']) == slug(l['name']) and (not plugin or r['plugin'] != plugin) for r in self.links()):
                raise Trouble('It brings a connection called “%s”, and you already have one with that name.' % l['name'])

    # Every version has its own folder, its own connections with their permissions, their own data and passwords. Changing the
    # version changes only the database, in one step, so there is always one complete version in use.
    def kept(self, name=None):
        keys = ('id', 'name', 'version', 'about', 'print', 'isOn', 'added', 'at', 'links', 'since', 'place')
        rows = self.db.execute('select %s from plugin_versions where ?1 is null or name=?1 order by since desc,id desc' % ','.join(keys), (name,)).fetchall()
        return [dict(zip(keys, r), links=[l for l in OWN['read'](r[8], list) if isinstance(l, dict) and OWN['whole'](l)]) for r in rows]   # the number names a folder in `tooldata`

    def rows(self, plugin):
        return [r for r in (dict(zip(COLUMNS, r)) for r in self.db.execute('select %s from links where plugin=? order by id' % ','.join(COLUMNS), (plugin,))) if OWN['whole'](r)]

    def samples(self):
        """The plugins that come with the app, as readable source (samples/README.md)."""
        have, out = dict(self.db.execute('select name,print from plugins').fetchall()), []
        for f in sorted(P('samples').glob('*/.claude-plugin/plugin.json')):
            x = inspect(f.parent.parent)
            out.append(dict(id=f.parent.parent.name, name=x['name'], about=x['about'], added=x['name'] in have, differs=x['name'] in have and have[x['name']] != measure(f.parent.parent)))
        return out

    def sample(self, name):
        if name not in [s['id'] for s in self.samples()]:
            raise Trouble('That sample is not part of this app.')
        return (P('samples') / name).resolve()

    def look(self, folder):
        """What a folder offers, and for a plugin that is already there, what would change."""
        x = inspect(folder)
        self.apart(x['name'])
        row = self.db.execute('select version,print from plugins where name=?', (x['name'],)).fetchone()
        if row:
            x['update'] = self.changes(x, folder, *row)
        return x

    def place(self, folder):
        f = P(folder).resolve(); return 'the samples of DENBOX' if f.parent == P('samples').resolve() else str(f)

    def changes(self, x, folder, version, mark):
        home, new = self.home(x['name']), measure(folder)
        whole = self.sound(home, mark)
        if new == mark and whole:
            raise Trouble('This is the version of “%s” you already have.' % x['name'])
        if any(k['print'] == new and self.sound(self.spot(k['at']), new) for k in self.kept(x['name'])):
            raise Trouble('This version of “%s” is still here. Choose it among its other versions.' % x['name'])
        def read(f, get, other):
            try:
                return get(f)
            except (Trouble, OSError):
                return other
        was, now = read(home, lambda f: {n[0]: (n[1], d) for n, d in listing(f)}, {}), {n[0]: (n[1], d) for n, d in listing(folder)}
        before = read(home, inspect, None) or dict(access=[], skills=[], prompts=[], skipped=[])
        have = {slug(r['name']): dict(r, **{k: json.loads(r[k]) for k in ('target', 'env', 'secrets', 'tools')}) for r in self.rows(x['name'])}
        more, less, keeps = [], [], []
        for l in x['links']:
            o = have.pop(slug(l['name']), None)
            if o and alike(o, l):
                on = sum(bool(t.get('on')) for t in o['tools'])
                can = [*(['may use the internet'] if o['net'] or o['kind'] == 'web' else []), *(['may %s the open project' % dict(Read='read', Change='change')[o['folder']]] if o['folder'] != 'No' else []),
                       *(['gets its saved passwords'] if self.saved(o['id'], o['secrets']) else []), *(['%d allowed tool%s, if unchanged' % (on, '' if on == 1 else 's')] if on else [])]
                keeps.append('Connection “%s”: %s' % (l['name'], ', '.join(can) or 'no permissions'))
            else:
                if o and self.holds(o['id']):
                    less.append('The data that “%s” saved. It stays with the present version, under “Other versions”.' % l['name'])
                more.append(('Connection “%s” is set up differently. It begins again without its permissions and passwords: ' if o else 'New connection “%s”: ') % l['name'] + (l['target'] if l['kind'] == 'web' else shlex.join(l['target'])))
                if asks := [n for n in l['secrets'] if not o or n not in o['secrets']]:
                    more.append('Connection “%s” asks for %s' % (l['name'], ', '.join(asks)))
        said = {(k, v) for k, vs in before['access'] for v in vs}
        more += ['It says that it %s %s' % (k, v) for k, vs in x['access'] for v in vs if (k, v) not in said and v != 'nothing' and not v.startswith('nothing ')]
        less += ['Connection “%s” is gone' % r['name'] + ('. The data it saved stays with the present version, under “Other versions”.' if self.holds(r['id']) else '') for r in have.values()]
        for k, word in (('skills', 'skill'), ('prompts', 'prompt')):
            a, b = {s[0] for s in before[k]}, {s[0] for s in x[k]}
            more += ['New %s “%s”' % (word, n) for n in sorted(b - a)]
            less += ['The %s “%s” is gone' % (word, n) for n in sorted(a - b)]
        less += ['Version %s, which you had before. It goes to the Trash, with the data its connections saved.' % (k['version'] or 'without a number') for k in self.kept(x['name'])[KEEP - 1:] if any(self.holds(l['id']) for l in k['links'])]
        last, here = self.db.execute('select place from plugins where name=?', (x['name'],)).fetchone()[0], self.place(folder)
        return dict(version=version, place=dict(last=last, now=here) if last != here else None, repair=not whole, more=more, less=less, keeps=keeps, new=sorted(now.keys() - was.keys())[:200], gone=sorted(was.keys() - now.keys())[:200], changed=sorted(n for n in now.keys() & was.keys() if now[n] != was[n])[:200])

    def update(self, folder, expect):
        """Puts a version the owner has just looked at in place of the one in use, switched off. The other one is kept."""
        x = inspect(folder)
        name = x['name']
        row = self.db.execute('select version,print from plugins where name=?', (name,)).fetchone()
        if not row:
            raise Trouble('That plugin is no longer listed.')
        if measure(folder) != expect:
            raise Trouble('The folder changed while you were looking at it. Open it again.')
        self.changes(x, folder, *row)
        self.free(x['links'], name)
        have, links, first = {slug(r['name']): r for r in self.rows(name)}, [], self.number()
        at = '%s@%d' % (name, time.time_ns())
        made, copied = [P('plugins') / at], []
        try:
            shutil.copytree(folder, made[0], ignore=shutil.ignore_patterns('.DS_Store'))
            if measure(made[0]) != expect:
                raise Trouble('The copy does not match the folder. Nothing was changed.')
            for i, l in enumerate(map(settled, x['links']), first):
                o = have.get(slug(l['name']))
                new = dict(id=i, name=l['name'], kind=l['kind'], target=json.dumps(l['target']), env=json.dumps(l['env']), secrets=json.dumps(l['secrets']), net=int(l['kind'] == 'web'), folder='No', isOn=0, tools='[]', tested=None, plugin=name, note='[]', scope='new')
                if o and alike({k: json.loads(o[k]) if k != 'kind' else o[k] for k in ('kind', 'target', 'env', 'secrets')}, l):
                    new.update({k: o[k] for k in ('net', 'folder', 'tools', 'scope')})
                    copied.append((o, new))
                    if (P('tooldata') / str(o['id'])).is_dir():   # a copy, so the new version cannot spoil the data of the other one
                        made.append(P('tooldata') / str(i))
                        said = subprocess.run(['/bin/cp', '-Rc', str(P('tooldata') / str(o['id'])), str(made[-1])], capture_output=True, text=True).stderr
                        if [s for s in said.splitlines() if not s.endswith('(not copied).')]:
                            raise Trouble('The data of “%s” could not be copied. Nothing was changed.' % l['name'])
                links.append(new)
            self.swap(name, dict(version=x['version'], about=x['about'], print=expect, isOn=0, added=time.time(), at=at, links=links, place=self.place(folder)))
        except BaseException:
            self.db.rollback()
            for f in made:
                shutil.rmtree(opened(f), ignore_errors=True)
            raise
        for o, new in copied:   # after the change, so that no password is left behind without its connection
            whose = lambda r: (r['kind'], json.loads(r['target']), json.loads(r['env']))
            with contextlib.suppress(Trouble):   # a missing one is asked for before the connection is used
                if (names := json.loads(o['secrets'])) and self.meant(o['id'], *whose(o)):
                    for n in names:
                        if v := self.vault.get('connection %d %s' % (o['id'], n)):
                            self.vault.put('connection %d for' % new['id'], owner(*whose(new)))
                            self.vault.put('connection %d %s' % (new['id'], n), v)
        for k in self.kept(name)[KEEP:]:
            self.retire(name, k)

    def swap(self, name, new):
        """One step in the database: the version in use is set aside with its permissions, and `new` takes its place."""
        keys = ('version', 'about', 'print', 'isOn', 'added', 'at', 'place')
        now = self.db.execute('select version,about,print,isOn,added,at,place from plugins where name=?', (name,)).fetchone()
        self.db.execute('insert into plugin_versions(name,version,about,print,isOn,added,at,links,since,place) values(?,?,?,?,?,?,?,?,?,?)', (name, *now[:5], now[5] or name, json.dumps(self.rows(name)), time.time(), now[6]))
        self.db.execute('delete from links where plugin=?', (name,))
        for l in new['links']:
            self.db.execute('insert into links(%s) values(%s)' % (','.join(COLUMNS), ','.join('?' * len(COLUMNS))), [l[c] for c in COLUMNS])
        self.db.execute('update plugins set version=?,about=?,print=?,isOn=?,added=?,at=?,place=? where name=?', (*(new[k] for k in keys), name))
        self.db.commit()

    def back(self, name, i):
        """Uses another version again, with the permissions it had, less what the owner took away since."""
        k = next((k for k in self.kept(name) if k['id'] == int(i)), None)
        if not k:
            raise Trouble('That version is no longer here.')
        if not self.sound(self.spot(k['at']), k['print']):
            raise Trouble('The files of that version changed, so it is not used. The present version stays.')
        self.free(k['links'], name)
        try:
            self.db.execute('delete from plugin_versions where id=?', (k['id'],))
            self.swap(name, k)
        except BaseException:
            self.db.rollback()
            raise

    def retire(self, name, k):
        """Moves a version that is too old to the Trash with everything its connections saved. Nobody asked for this, so it can be brought back from there. If macOS refuses, the version stays as it is, and the next update tries again."""
        home, moved = self.spot(k['at']), []
        try:
            home.mkdir(exist_ok=True)
            for l in k['links']:
                f, to = self.spot(l['id'], 'tooldata'), home / ('Saved by %s (%s)' % (slug(l['name']), l['id']))
                if f.is_dir():
                    opened(f).rename(to)
                    moved.append((f, to))
            self.trash(home)
        except Exception:
            for f, to in moved:
                with contextlib.suppress(OSError):
                    to.rename(f)
        else:
            with contextlib.suppress(Trouble):   # a Keychain that does not answer: tried again, too
                self.discard(name, k['id'])

    def discard(self, name, i):
        """Removes a version that is not in use, with its data and passwords."""
        for k in self.kept(name):
            if k['id'] == int(i):
                for l in k['links']:
                    for n in [*names, 'for'] if (names := json.loads(l['secrets'])) else []:
                        self.vault.drop('connection %d %s' % (l['id'], n))
                    self.forget(l['id'])
                self.db.execute('delete from plugin_versions where id=?', (k['id'],))
                self.db.commit()
                if self.spot(k['at']).exists():
                    self.trash(self.spot(k['at']))

    def plug(self, name, on):
        if on:
            self.intact(name)
        self.db.execute('update plugins set isOn=? where name=?', (bool(on), name))
        if not on:
            self.db.execute('update links set isOn=0 where plugin=?', (name,))
            self.db.execute('update plugin_versions set isOn=0 where name=?', (name,))
        elif self.here():   # its skills may be picked in this project, unless the owner chose before
            self.db.executemany('insert or ignore into skill_use values(?,?,?)', [(name, s, json.dumps([str(self.here())])) for s, *_ in skills_in(self.home(name) / 'skills')])
        self.db.commit()

    def unplug(self, name):
        if not self.db.execute('select 1 from plugins where name=?', (name,)).fetchone():
            raise Trouble('That plugin is no longer listed.')
        for r in self.links():
            if r['plugin'] == name:
                self.remove(r['id'])
        for k in self.kept(name):
            self.discard(name, k['id'])
        home = self.home(name)
        self.db.execute('delete from plugins where name=?', (name,))
        self.db.execute('delete from skill_use where source=?', (name,))
        self.db.commit()
        for f in [home, self.spot(name), *(f for f in P('plugins').glob('*@*') if f.name.rpartition('@')[0] == name)]:   # also what an update left that was cut off
            if f.exists():
                self.trash(f)

    def view(self):
        links = self.links()
        for r in links:
            r['pluginOff'] = bool(r['plugin']) and not self.active(r['plugin'])   # the connection may be On with its tools allowed, but while its plugin is off the agent is offered nothing
            r['saved'] = self.saved(r['id'], r['secrets'])
            r['sets'] = ', '.join('%s=%s' % (k, '••••' if re.search('key|token|secret|pass', k, re.I) or typed_secret(str(v)) else v) for k, v in r['env'].items())   # shown beside the command: a setting can change what it does
            r['command'] = shlex.join(r['target']) if r['kind'] == 'program' else r['target']
            r['tools'] = [dict(name=t['name'], about=t['about'], on=bool(t.get('on')), changed=bool(t.get('changed')), inputs=list((t['schema'].get('properties') or {}))[:30]) for t in r['tools']]
            del r['target'], r['account'], r['env'], r['where']
        logs = [list(r) for r in self.db.execute('select at,link,tool,args,outcome,ms,size from tool_log order by id desc limit 100')]
        return dict(links=links, plugins=self.plugins(), skills=[{k: s[k] for k in ('name', 'about', 'source', 'manual', 'scope')} for s in self.skills()], log=logs, samples=self.samples(), project=str(self.here() or ''))


def typed_secret(target):
    """Whether a command or web address the owner typed holds a password. It would be stored in the history and in backups,
    and a command line can be read by every program on this Mac."""
    words = [target] if isinstance(target, str) else [str(t) for t in target]
    flag = re.compile(r'(?i)--?[\w-]*(?:key|token|password|passwd|secret)(=.*)?')
    pair = re.compile(r'(?i)(?:^|[?&])(?:--?e(?:nv)?=)?[\w.-]*(?:key|token|password|passwd|secret)=(?![$/.])[^&#]{6,}')   # a key as part of a web address (?tavilyApiKey=…) or of a command (NOTION_TOKEN=…)
    return any(secrets(w) for w in words) or any(pair.search(w) for w in words) or any((m := flag.fullmatch(a)) and (m[1] or '=' + b)[1:2] not in ('', '$', '-', '/', '.') for a, b in zip(words, words[1:] + ['']))


def connect(r, stop, project=None):
    """Any thread. Opens a connection from what `ready` gathered."""
    cover = lambda t: hide(t, r)
    if r['kind'] == 'web':
        way = Site(r['target'], r['values'].get('TOKEN'), r['env'])
        try:
            return Client(way, stop, cover)
        except BaseException:
            way.close()
            raise
    data = P('tooldata') / str(r['id'])
    data.mkdir(parents=True, exist_ok=True)
    data = data.resolve()
    (data / 'tmp').mkdir(exist_ok=True)
    root = r.get('root')
    known = dict(r['values'], **(dict(CLAUDE_PLUGIN_ROOT=root, CLAUDE_PLUGIN_DATA=str(data), DENBOX_PYTHON=os.path.realpath(sys.executable), CLAUDE_PROJECT_DIR=str(project if project and r['folder'] != 'No' else data)) if root else {}))
    fill = lambda t: re.sub(r'\$\{(\w+)\}', lambda m: known.get(m[1], ''), t)
    env = dict({k: fill(v) for k, v in r['env'].items() if k not in SETS and not k.startswith(('DYLD_', 'LD_'))}, **r['values'])
    env.setdefault('LANG', 'en_US.UTF-8')
    env.update(PATH=PATH, HOME=str(data), TMPDIR=str(data / 'tmp'))
    reads, writes = [root] if root else [], []
    if project and r['folder'] != 'No':
        (writes if r['folder'] == 'Change' else reads).append(project)
        env['DENBOX_PROJECT'] = str(project)
    exe = P(program(fill(r['target'][0]) if root else r['target'][0]))
    reads += [exe, exe.resolve()]
    env['PATH'] += ':' + str(exe.parent)   # what it starts by name (npx starts node) is found beside it too, if the usual folders have none of that name
    if (exe.parent.parent / 'pyvenv.cfg').is_file() and not inside(P.home().resolve(), [exe.parent.parent.resolve()]):
        reads.append(exe.parent.parent.resolve())
    venv = exe.resolve().parent.parent   # pipx starts its programs through a link; only its own folders are opened by way of a link
    if venv.parent == P.home().resolve() / '.local/pipx/venvs' and (venv / 'pyvenv.cfg').is_file():
        reads.append(venv)
    for part in r['target'][1:]:   # a script the owner named is part of the command, so it may be read
        if part.startswith('/') and P(part).is_file():
            reads += [P(part), P(part).resolve()]
    if not root:
        reads += [d for part in (exe, *r['target'][1:]) if str(part).startswith('/') and P(part).exists() for d in came_with(part)]
    if root and any(n in r['values'] for a in r['target'] for n in re.findall(r'\$\{(\w+)\}', a)):
        raise Trouble('This plugin puts a password on the command line of its program, where every other program can read it. It was not started.')
    argv = [fill(a) if root else a for a in r['target']]
    way = Program(argv, env, fence(data, data, reads, writes, bool(r['net'])), str(project if project and r['folder'] != 'No' else data), (data, *reads, *writes), bool(r['net']))
    try:
        return Client(way, stop, cover)
    except BaseException:
        way.close()
        raise


def hide(text, r):
    """Removes the connection's own passwords from anything shown, logged or given to the model."""
    for v in sorted(r['values'].values(), key=len, reverse=True):
        if len(v) >= 4:
            for form in (v, json.dumps(v)[1:-1], urllib.parse.quote(v, ''), urllib.parse.quote_plus(v), base64.b64encode(v.encode()).decode(), base64.urlsafe_b64encode(v.encode()).decode()):
                text = text.replace(form, '[hidden]')
    return text
