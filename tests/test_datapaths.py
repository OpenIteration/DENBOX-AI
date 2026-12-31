"""Keeps docs/DATA_PATHS.md honest (P17).

1. Every place in the shipped code that can reach the network, start a program or hand something to macOS or another app is found
   by reading the code (Python as a syntax tree, the other languages by their words) and must stand in the table; and the other way
   round. `python3 -I tests/test_datapaths.py places` prints what it finds.
2. The refusing state of every sensitive way out is tried here, with stand-ins that write down any attempt. Nothing is contacted."""
import ast, contextlib, json, os, pathlib, re, runpy, sqlite3, sys, tempfile, threading, types

P = pathlib.Path; here = P.cwd(); os.environ['DENBOX_NO_KEYCHAIN'] = '1'   # extend.py then refuses the Keychain of this Mac
# Modules that reach the network or start programs: any use of these names counts, called or handed on.
RISKY = dict(subprocess={'Popen', 'run', 'call', 'check_call', 'check_output', 'getoutput', 'getstatusoutput'}, socket={'socket', 'create_connection', 'create_server', 'socketpair', 'getaddrinfo', 'gethostbyname', 'fromfd'},
             os={'system', 'popen', 'openpty', 'forkpty', 'fork', 'posix_spawn', 'posix_spawnp', 'execv', 'execve', 'execvp', 'execvpe', 'execl', 'execle', 'execlp', 'execlpe', 'spawnv', 'spawnve', 'spawnl', 'spawnlp', 'startfile'},
             **{'urllib.request': {'urlopen', 'Request', 'build_opener', 'urlretrieve', 'install_opener'}, 'http.client': {'HTTPConnection', 'HTTPSConnection'}, 'http.server': {'HTTPServer', 'ThreadingHTTPServer', 'BaseHTTPRequestHandler', 'SimpleHTTPRequestHandler', 'CGIHTTPRequestHandler'}, 'ctypes': {'CDLL', 'PyDLL', 'cdll'}})
# Modules nobody here needs. Using one is a new way out that has to be thought about first.
UNUSED = {'requests', 'httpx', 'aiohttp', 'urllib3', 'websocket', 'websockets', 'ftplib', 'smtplib', 'imaplib', 'poplib', 'telnetlib', 'xmlrpc', 'socketserver', 'webbrowser', 'pty', 'multiprocessing', 'asyncio', 'paramiko', 'huggingface_hub', 'openai', 'anthropic', 'sentry_sdk'}
# macOS calls, by method name.
MAC = {'openURL_', 'openFile_', 'openURLs_withAppBundleIdentifier_options_additionalEventParamDescriptor_launchIdentifiers_', 'openURL_configuration_completionHandler_', 'openApplicationAtURL_configuration_completionHandler_', 'openURLs_withApplicationAtURL_configuration_completionHandler_', 'launchApplication_',
       'selectFile_inFileViewerRootedAtPath_', 'activateFileViewerSelectingURLs_', 'generalPasteboard', 'savePanel', 'loadRequest_', 'sharedSession', 'dataTaskWithRequest_completionHandler_', 'dataWithContentsOfURL_', 'executeAndReturnError_',
       'launchedTaskWithLaunchPath_arguments_', 'sharingServiceNamed_', 'defaultUserNotificationCenter', 'currentNotificationCenter', 'postNotificationName_object_userInfo_deliverImmediately_', 'connectionWithRegisteredName_host_'}
OTHER = {'.swift': r'\b(?:Process\(\)|URLSession\b|NWConnection\b|socket\(|\.load\(URLRequest|NSWorkspace\.shared\.open\w*\(|openApplication\(|NSPasteboard\.general|NSSavePanel\(\)|NSOpenPanel\(\)|\.postToPid\(|\.post\(tap:|AXUIElementPerformAction\(|AXUIElementSetAttributeValue\(|dlopen\()',
         '.c': r'\b(?:exec[lv]\w*|system|popen|posix_spawnp?|fork|socket|connect)\(', '.zsh': r'(?:^|[;&|(]\s*|\s)(?:/usr/bin/(?:osascript|curl|open|security|ssh|nc|plutil)|exec|curl|wget|osascript|open|ssh|nc)(?=\s)',
         '.js': r'(?:\bfetch\(|XMLHttpRequest|\bWebSocket\b|EventSource|sendBeacon|window\.open\(|RTCPeerConnection|navigator\.clipboard|importScripts)'}
TOOLS = {'bundle.py'}   # run by the developer, never by the app


def shipped():
    """What the app is made of: package/build.command copies every .py of this folder and the built page."""
    for f in sorted(here.glob('*.py')):
        if f.name not in TOOLS and f.name != 'release.py': yield f
    for f in ('q4run', 'package/launcher.zsh', 'package/launcher.c'): yield here / f
    for f in sorted([*here.glob('*.js'), here / 'studio.html', *here.glob('browser/*.swift'), *here.glob('browser/*.js'), *here.glob('control/*.swift'), *here.glob('microphone/*.swift')]): yield f


def program(call, name):
    """What a call starts, as far as the code says it."""
    if not call or not call.args: return name
    a = call.args[0]
    if not isinstance(a, ast.List): return name + '(' + ast.unparse(a)[:40] + ')'
    words = [e.value if isinstance(e, ast.Constant) else None for e in a.elts]
    script = next((w for w in words if isinstance(w, str) and w.endswith('.py')), None)
    return script or (words[0] if words and isinstance(words[0], str) else name + '(' + ast.unparse(a.elts[0])[:40] + (' ' + words[1] if len(words) > 1 and isinstance(words[1], str) else '') + ')')


def python(text, file):
    tree = ast.parse(text); names = {}; found = []
    for n in ast.walk(tree):
        for c in ast.iter_child_nodes(n): c.up = n
        if isinstance(n, ast.Import):
            for a in n.names:
                names[a.asname or a.name.split('.')[0]] = a.name if a.asname else a.name.split('.')[0]
                if a.name.split('.')[0] in UNUSED: found.append((n, 'import ' + a.name))
        elif isinstance(n, ast.ImportFrom):
            if (n.module or '').split('.')[0] in UNUSED: found.append((n, 'import ' + n.module))
            for a in n.names: names[a.asname or a.name] = (n.module or '') + '.' + a.name

    def full(n):
        """The dotted name of an expression, through import aliases and __import__('x')."""
        if isinstance(n, ast.Name): return names.get(n.id, '')
        if isinstance(n, ast.Attribute): return (b + '.' + n.attr) if (b := full(n.value)) else ''
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == '__import__' and n.args and isinstance(n.args[0], ast.Constant): return str(n.args[0].value).split('.')[0]
        if isinstance(n, ast.Call) and full(n.func) == 'importlib.import_module' and n.args and isinstance(n.args[0], ast.Constant): return str(n.args[0].value)
        return ''
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and full(n) .split('.')[0] in UNUSED: found.append((n, 'import ' + full(n)))
        if not isinstance(n, (ast.Name, ast.Attribute)) or not isinstance(n.ctx, ast.Load): continue
        call = n.up if isinstance(n.up, ast.Call) and n.up.func is n else None; module, _, name = full(n).rpartition('.')
        if isinstance(n, ast.Attribute) and n.attr in MAC: found.append((n, n.attr))
        elif name in RISKY.get(module, ()): found.append((n, program(call, name) if module == 'subprocess' else module + '.' + name))
    out = []
    for n, what in found:
        where = []; up = n
        while hasattr(up, 'up'):
            up = up.up
            if isinstance(up, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)): where.insert(0, up.name)
        out.append('%s %s: %s' % (file, '.'.join(where[-2:]) or 'start', what))
    return out


def places():
    found = []
    for f in shipped():
        name, text = str(f.relative_to(here)), f.read_text()
        if f.suffix == '.py': found += python(text, name); continue
        kind = '.zsh' if f.name == 'q4run' else '.js' if f.suffix == '.html' else f.suffix; note = r'^\s*#.*$' if kind == '.zsh' else r'^\s*(?://|\*|/\*).*$'
        found += ['%s: %s' % (name, m.group().strip(' ;&|(\n')) for m in re.finditer(OTHER[kind], re.sub(note, '', text, flags=re.M), re.M)]
    return {k: found.count(k) for k in dict.fromkeys(found)}


if sys.argv[1:] == ['places']:
    for k, n in places().items(): print(k + (' ×%d' % n if n > 1 else ''))
    sys.exit()


# ---------- 1. the table and the code say the same
rows = {}
for line in (here / 'docs/DATA_PATHS.md').read_text().splitlines():
    cells = [c.strip() for c in line.split('|')][1:-1]
    if cells and re.fullmatch(r'D\d+', cells[0]):
        assert len(cells) == 10 and all(cells), 'a row with a missing answer: ' + cells[0]; assert cells[0] not in rows; rows[cells[0]] = cells
found = {k + (' ×%d' % n if n > 1 else '') for k, n in places().items()}
listed = {p for c in rows.values() for p in re.findall(r'`([^`]+)`', c[7])}
assert found and not found - listed, 'NOT IN docs/DATA_PATHS.md. Think about what goes out there, to whom and after which question, then add it:\n  ' + '\n  '.join(sorted(found - listed))
assert not listed - found, 'in docs/DATA_PATHS.md but no longer in the code:\n  ' + '\n  '.join(sorted(listed - found))
assert (here / 'release.py').read_bytes() == (here / 'studio.py').read_bytes(), 'studio.py and release.py differ, and only one of them was read'
check = (here / 'check.command').read_text()
for c in rows.values():
    for t in re.findall(r'`(tests/[^`]+)`', c[8]): assert t in check, '%s names %s, which check.command does not run' % (c[0], t)
# Flight mode: each way out says what is left of it, and those that are refused are the ones that flight.py knows, asked for by name in the code of their places.
grounded = {i for i, c in rows.items() if '**Refused**' in c[9]}; F = runpy.run_path(str(here / 'flight.py'))
assert grounded == set(F['WAYS']), 'flight.py and the column “Flight mode” name different rows: %s' % sorted(grounded ^ set(F['WAYS'])); assert all(c[9].startswith(('Goes on', 'A new one', '**Refused**')) for c in rows.values())
code = {f.name: f.read_text() for f in shipped() if f.name != 'flight.py'}
for i in sorted(grounded): assert any(("'%s'" % i if i != 'D25' else 'FLIGHT.engine') in code.get(f, '') for f in re.findall(r'\w+\.py', rows[i][7])), 'nothing in the places of %s asks flight mode' % i
for f, text in code.items():   # and whoever asks a server elsewhere, or starts something that does, has the switch in the same file
    if f.endswith('.py') and re.search(r'HTTPSConnection\(|build_opener\(|/usr/bin/curl|getaddrinfo\(|\.openURL_\(', text): assert 'flight' in text, f + ' goes online and does not know flight mode'
# The finder itself: ways around the usual spelling are seen too.
tricks = ['import http.server\nhttp.server.HTTPServer(("",1),None)', 'from http.server import ThreadingHTTPServer as T\nT(("",1),None)', 'import subprocess as s\ns.run(["/usr/bin/nc"])', 'from subprocess import Popen as P\nP(["/usr/bin/nc"])', '__import__("subprocess").run(["/usr/bin/nc"])', 'import subprocess\nf=subprocess.run', 'import os\nos.system("nc")', 'import socket\nsocket.create_connection(("a",1))',
          'import urllib.request\nurllib.request.urlopen("https://a")', 'from urllib.request import urlopen\nurlopen("https://a")', 'import requests', 'from smtplib import SMTP', 'def f():\n import webbrowser', 'A.NSWorkspace.sharedWorkspace().openURL_(u)', 'import http.client as h\nh.HTTPSConnection("a")', 'import importlib\nimportlib.import_module("subprocess").run(["/usr/bin/nc"])']
for t in tricks: assert python(t, 'x.py'), 'not seen: ' + t
assert not python('import subprocess,os,urllib.parse\ntry:os.kill(1,2)\nexcept subprocess.TimeoutExpired:urllib.parse.quote("a")', 'x.py')
for kind, t in (('.js', 'fetch("https://a")'), ('.swift', 'let p = Process()'), ('.zsh', 'x=1; curl https://a'), ('.c', 'system("a")')): assert re.search(OTHER[kind], t, re.M), kind

# ---------- 2. the refusing states
tried = []
class Never:
    """Stands where the way out would be. Any use of it is written down."""
    def __init__(self, name): self.name = name
    def __getattr__(self, n): return Never(self.name + '.' + n)
    def __call__(self, *a, **k): tried.append((self.name, a)); raise OSError('refused by the test')


def load(name, **stand):
    g = runpy.run_path(str(here / name)); real = next(v for v in g.values() if isinstance(v, types.FunctionType) and v.__globals__.get('__file__', '').endswith(name)).__globals__; real.update(stand); return real


def says(words, f, *a, **k):
    try: r = f(*a, **k)
    except (Exception, SystemExit) as e: r = str(e)
    assert words.lower() in str(r).lower(), r


def closed(status=0, headers={}):
    return lambda req, **k: tried.append((req.full_url, dict(req.header_items())))


CHECKS = {}
def way(*ids):
    def go(f): CHECKS.update({i: f for i in ids})
    return go


@way('D1')
def cloud():
    sys.path.insert(0, str(here)); g = load('cloud.py', _open=closed()); a = dict(runtime='cloud', model='made/up'); hi = [dict(role='user', content='hello')]
    says('Nothing was sent', g['Model'], a); says('nothing was sent', g['allow'], None, 'm'); says('nothing was sent', g['allow'], dict(mark='other', model='made/up', token='t'), 'm')
    g['allow'](dict(mark='m', model='made/other', token='t', secrets=[]), 'm'); says('Nothing was sent', g['Model'], a)
    g['allow'](dict(runtime='cloud', mark='m', model='made/up', token='t', secrets=[]), 'm'); m = g['Model'](a); says('Nothing was sent', lambda: list(m.stream(hi, 9)))   # without the look into the history
    private = lambda: (_ for _ in ()).throw(ValueError('private now')); g['allow'](dict(runtime='cloud', mark='m', model='made/up', token='t', secrets=[]), 'm', private); m = g['Model'](a); says('private now', lambda: list(m.stream(hi, 9)))
    g['allow'](dict(runtime='cloud', mark='m', model='made/up', token='t', secrets=[]), 'm', lambda: None); m = g['Model'](a); says('Nothing was sent', lambda: list(m.stream([dict(role='user', content='password: ' + 'made-up-1')], 9)))
    for k in ('HARBOR_CASE', 'HARBOR_KNOWLEDGE'):
        os.environ[k] = 'x'
        try: says('nothing was sent', g['Model'], a)
        finally: del os.environ[k]
    assert g['_NoRedirect']().redirect_request(1, 2, 3) is None and g['ROUTER'].startswith('https://router.huggingface.co/')
    assert not tried; says('', lambda: list(m.stream(hi, 9))); assert len(tried) == 1; tried.clear()   # and the open state really is open


@way('D30')
def program():
    sys.path.insert(0, str(here)); kinds = dict(ollama=11434, lmstudio=1234); o = load('outgoing.py')
    with contextlib.chdir(tempfile.mkdtemp()):
        db = sqlite3.connect('history.db'); db.executescript("create table rooms(id integer primary key,local text default ''); create table turns(id integer primary key,room int,attached text default '',files text default '[]',kind text default '',stats text default ''); insert into rooms values(1,''),(2,'case'),(3,'voice'); insert into turns(id,room) values(1,1),(2,2),(3,3)"); db.commit()
        for kind, port in kinds.items():
            for host, far in (('127.0.0.1', False), ('192.0.2.7', True), ('my-mac.local', True)):
                a = dict(runtime=kind, address='http://%s:%d' % (host, port), model='m'); assert o['asks'](a) is far; P('servers.json').write_text(json.dumps({kind: dict(address=a['address'], confirmed=far)}))
                g = load('servers.py', link=Never('link')); says('Nothing was sent', g['Model'], a); g['allow'](dict(a, address='http://127.0.0.1:1')); says('Nothing was sent', g['Model'], a); assert not tried
                says('legal case', o['gate'], a, dict(a, mark='m'), 2, 'm'); says('spoken', o['gate'], a, dict(a, mark='m'), 3, 'm'); says('in no chat', o['gate'], a, dict(a, mark='m'), 9, 'm'); says('Nothing was sent', o['gate'], a, None, 1, 'm')
                for other in (dict(address='http://127.0.0.1:1'), dict(model='x'), dict(runtime='cloud')): says('model that answers changed', o['gate'], a, {**a, 'mark': 'm', **other}, 1, 'm')
                if far: says('needs your yes', o['gate'], a, a, 1, 'm'); says('not what you were shown', o['gate'], a, dict(a, mark='other'), 1, 'm')
                assert o['gate'](a, dict(a, mark='m') if far else a, 1, 'm') is None;
                for k, v in (('HARBOR_CASE', 'x'), ('HARBOR_KNOWLEDGE', '1')):
                    os.environ[k] = v
                    try: says('only by models DENBOX AI runs itself', g['Model'], a)
                    finally: del os.environ[k]
        db.close()
    assert not tried and 'HARBOR_SERVER_TOKEN' not in ''.join(f.read_text() for f in here.glob('*.py')), 'the key of LM Studio is in an environment again'


@way('D26')
def limiter():
    g = load('companion_perf.py'); assert g['ASK'] == ('gpu-memory', 'now'); asked = []; l = g['Link'](False, lambda: asked.append(1)); l.refresh(); l.born('answer', None); assert not asked and l.view()['state'] == 'off', 'PerfLimiter was asked while it is off'


@way('D32')
def assistant():
    """Without the owner's yes nothing is started, listed or looked up, and a request for Hugging Face must say that a button was pressed."""
    g = load('assistantlink.py'); line = lambda op, **x: json.dumps(dict(v=1, id='a', op=op, **x)).encode()
    with tempfile.TemporaryDirectory() as t:
        asked, out = [], []; pipe = types.SimpleNamespace(write=lambda b: out.append(json.loads(b)), flush=lambda: None); allow = g['Permission'](pathlib.Path(t) / 'link.json')
        none = types.SimpleNamespace(acquire=lambda **k: True, release=lambda: None); l = g['Link']('t', types.SimpleNamespace(going={}), types.SimpleNamespace(turn=none, drop=lambda why='': None), allow, pipe); l.work = lambda *a: asked.append(a)
        l.take(line('models')); l.take(line('hello', app='x', version='1', protocols=[1], token='made up')); hi = [dict(role='user', content='hello')]
        for op, x in dict(models={}, chat=dict(key='k', messages=hi), search=dict(text='', approved=True), download=dict(repo='a/b', approved=True)).items(): l.take(line(op, **x)); assert out[-1]['code'] == 'pair', out[-1]
        l.take(line('pair', approved=True)); allow.allow(False); l.take(line('chat', key='k', messages=hi)); assert out[-1]['code'] == 'off' and not asked
        for op, x in dict(search=dict(text=''), details=dict(repo='a/b'), download=dict(repo='a/b'), resume=dict(key='k')).items(): says('a field is missing', g['read'], line(op, **x))


@way('D2', 'D3')
def models():
    import urllib.request
    g = load('models.py', _opener=types.SimpleNamespace(open=closed()))
    for u in ('http://huggingface.co/x', 'https://huggingface.co.example.com/x', 'https://example.com/huggingface.co', 'file:///etc/hosts'): says('outside huggingface.co', g['_get'], u, 'token')
    r = g['_Redirect'](); q = urllib.request.Request('https://huggingface.co/x', headers={'Authorization': 'Bearer t'})
    says('not HTTPS', r.redirect_request, q, None, 302, '', {}, 'http://files.example.com/x')
    assert not r.redirect_request(q, None, 302, '', {}, 'https://files.example.com/x').has_header('Authorization') and r.redirect_request(q, None, 302, '', {}, 'https://huggingface.co/y').has_header('Authorization')


@way('D4')
def search():
    s = load('research.py', FLIGHT=types.SimpleNamespace(output=lambda way, *a, **k: Never('curl')(*a, **k), refused=lambda way: False))['search']; assert s('What is a tide? Search the web for it.') is None and s('Tell me about tides') is None
    says('legal case', s, 'search the web for tides', True)
    for t in ('ann@example.com', 'https://example.com', '12345678', 'my password', 'api key abc', '4111 1111 1111 1111', '123-45-6789', '+1 415 555 0132', 'hf_' + 'A1b2C3d4E5f6G7h8I9j0K1l2', 'ghp_' + 'abcdefghijklmnopqrstuvwxyz0123', 'passwd: Tr0ub4dor&3', 'PIN is 4821'): says('public topic', s, 'search the web for ' + t)
    assert not tried; s('search the web for tides'); assert all(a[0][1] == '-q' and a[0][-1].startswith(('https://en.wikipedia.org/', 'https://api.crossref.org/')) for _, a in tried) and len(tried) == 2; tried.clear()
    for t in ('news of 2026-12-24', 'ferry times 24.12.2026', 'wars 1914 1918 1939 1945'): s('search the web for ' + t); assert len(tried) == 2, t; tried.clear()   # a day is no long number


@way('D5')
def page():
    g = load('webpage.py', subprocess=Never('subprocess')); ip = lambda a: lambda *x, **k: [(0, 0, 0, '', (a, 443))]
    for u in ('http://example.com', 'https://a:b@example.com', 'https://example.com:8080', 'https://localhost', 'https://192.168.1.1', 'https://x.local', 'file:///etc/hosts'): says('', g['read'], u); assert not tried, u
    for a in ('127.0.0.1', '10.0.0.2', '192.168.1.9', '169.254.1.1', '::1'): says('private network', g['read'], 'https://example.com', resolve=ip(a))
    says('different site', g['read'], 'https://example.com', lambda *a: (302, {'location': 'https://example.org/'}, b''), ip('93.184.216.34'))


@way('D6')
def law():
    g = load('authority.py', FLIGHT=types.SimpleNamespace(output=lambda way, *a, **k: Never('curl')(*a, **k))); says('', g['get'], 'https://www.ecfr.gov/x'); assert tried.pop()[1][0][:2] == ['/usr/bin/curl', '-q'] and not tried   # -q: the settings of the owner's own curl, a proxy or a login, do not count here
    g = load('authority.py', get=Never('get')); cs = g['cs']
    with contextlib.chdir(tempfile.mkdtemp()):
        db = cs.connect(); c = cs.case_id(db, 'Alder'); P('a.txt').write_text('x'); cs.add_document(db, c, 'a.txt', 'a.txt', [['In spring, Tamrin lived near the river.']])
        says('Nothing was sent', g['handle'], db, c, 'Show 8 CFR 208.13'); says('Nothing was sent', g['handle'], db, c, 'find regulations about asylum'); assert not tried
        g['handle'](db, c, 'enable online research'); says('Nothing was sent', g['handle'], db, c, 'find regulations about Tamrin'); assert not tried
        says('nothing was sent', g['handle'], db, c, 'verify 25 I. & N. Dec. 100'); assert not tried
        g['handle'](db, c, 'disable online research'); says('Nothing was sent', g['handle'], db, c, 'find regulations about asylum'); assert not g['handle'](db, c, 'Hello'); db.close()


class Glass:
    """A browser window or app helper that must not be asked to do anything."""
    def __init__(self, **v): self.v = v
    def ask(self, op, stop, **k):
        if op in self.v: return self.v[op]
        tried.append((op, k)); raise OSError(op)


@way('D8')
def browser():
    g = load('browse.py', subprocess=Never('subprocess')); no = lambda **k: (False, False, ''); b = g['Browse'](Glass(describe={}), threading.Event(), no, public=lambda h: '93.184.216.34')
    says('declined', b.act, 'open_page', dict(address='https://example.com/')); says('already declined', b.act, 'open_page', dict(address='https://example.com/other'))
    for u in ('http://example.com', 'https://127.0.0.1', 'file:///etc/hosts'): says('', b.act, 'open_page', dict(address=u))
    stop = threading.Event(); stop.set(); says('Stopped', g['Window'](print).ask, 'open', stop, url='https://example.com')


@way('D9')
def control():
    g = load('control.py', subprocess=Never('subprocess')); no = lambda **k: (False, False, ''); apps = [dict(name=n, bundle=b, path='', pid=1) for n, b in (('Garden Notes', 'org.example.garden'), ('Terminal', 'com.apple.Terminal'), ('DENBOX AI', 'local.denbox.ai'), ('Safari', 'com.apple.Safari'))]
    c = g['Control'](Glass(apps=dict(apps=apps)), threading.Event(), no); says('Choose an app', c.act, 'press', dict(number='1'))
    for n in ('Terminal', 'DENBOX AI', 'Safari'): says('', c.act, 'use_app', dict(app=n)); assert not c.app, n
    says('declined', c.act, 'use_app', dict(app='Garden Notes')); assert not c.app
    for name, bundle in (('Emacs', 'org.gnu.Emacs'), ('MacVim', 'org.vim.MacVim'), ('IDLE', 'org.python.IDLE'), ('TextMate', 'com.macromates.TextMate'), ('Nova', 'com.panic.Nova'), ('KeeWeb', 'net.antelle.keeweb'), ('SafeInCloud', 'com.safeincloud.mac'),
                         ('gpt4all', 'gpt4all'), ('AnythingLLM', 'com.anythingllm'), ('OpenUncensored', 'com.openuncensored.desktop'), ('oMLX', 'app.omlx'), ('RustDesk', 'com.carriez.rustdesk'), ('iPhone Mirroring', 'com.apple.ScreenContinuity'), ('System Information', 'com.apple.SystemProfiler')):
        assert g['refusal'](bundle, name), name
    assert not any(g['refusal'](b, n) for n, b in (('Garden Notes', 'org.example.garden'), ('Notes', 'com.apple.Notes'), ('TextEdit', 'com.apple.TextEdit'), ('Preview', 'com.apple.Preview'), ('Calendar', 'com.apple.iCal')))


@way('D10')
def command():
    import http.server; http.server.socket.getfqdn = str   # no name lookup when it starts: GitHub's Macs take 35 s for it
    got = []; web = http.server.HTTPServer(('127.0.0.1', 0), type('H', (http.server.BaseHTTPRequestHandler,), dict(do_GET=lambda s: (got.append(s.path), s.send_response(200), s.end_headers()), log_message=lambda *a: None))); threading.Thread(target=web.serve_forever, daemon=True).start()
    g = load('agent.py'); d = P(tempfile.mkdtemp()).resolve(); ask = 'curl -s --max-time 3 http://127.0.0.1:%d/x' % web.server_port
    import subprocess; subprocess.run(ask.split(), timeout=9); assert got.pop() == '/x' and g['sandboxed'](ask, d, threading.Event())[0] != 0 and not got, 'the sandbox let a request out'; web.shutdown()


@way('D11', 'D12')
def connection():
    g = load('extend.py', subprocess=Never('subprocess'), socket=Never('socket')); A = load('agent.py'); db = sqlite3.connect(':memory:'); keep = {}
    x = g['Extend'](db, None, types.SimpleNamespace(find=lambda a: (None, None), put=keep.__setitem__, drop=keep.pop, get=keep.get)); x.save(dict(name='Shop', kind='web', target='https://example.com/mcp')); x.save(dict(name='Tool', kind='program', target=['/bin/echo', 'a'])); assert x.offer() == {} and not tried
    for u in ('http://example.com/mcp', 'https://10.0.0.1/', 'https://a:b@example.com'): says('', g['endpoint'], u)
    logged = []; me = types.SimpleNamespace(module={**g, 'connect': Never('connect')}, Problem=ValueError, question=lambda *a, **k: (False, False, ''), onmain=lambda f: f(), extend=types.SimpleNamespace(log=lambda *a: logged.append(a), permit=lambda t, project: x.permit(t, project)))
    run = dict(allowed=set(), refused=[], open={}, root=None); t = dict(link=1, tool='order', label='Shop', where='https://example.com', about='', schema=dict(properties={}), hash='h')
    says('switched off', A['Agent'].outside, me, run, {}, t, {}); assert not logged and not run['open'] and not tried   # the real look before a call: nothing was switched on
    me.extend.permit = lambda *a: None; says('declined', A['Agent'].outside, me, run, {}, t, {}); says('Declined already', A['Agent'].outside, me, run, {}, t, {}); assert logged and not run['open']


@way('D13')
def git():
    g = load('devspace.py', subprocess=Never('subprocess')); says('Trust this folder', g['Dev'].git, types.SimpleNamespace(trusted=False), '/', 'push')


@way('D15')
def link():
    sys.path.insert(0, str(here / '.engineering/tests/composer')); import rig
    g = load('donate.py')
    with contextlib.chdir(tempfile.mkdtemp()):
        P('donate').mkdir(); P('donate/payment-links.json').write_text(json.dumps(dict(stripe='https://buy.stripe.com.example.com/x', paypal='http://paypal.me/x'))); says('not set up', g['link_for'], 'stripe', 5); says('not set up', g['link_for'], 'paypal')
        P('artifacts').mkdir(); b = rig.Backend(here / 'release.py'); b.ns['A'].NSWorkspace = Never('NSWorkspace'); b.ns['launch'] = Never('launch'); b.ns['donations'] = types.SimpleNamespace(**g)
        for u in ('https://example.com/', 'http://doi.org/x', 'https://doi.org.example.com/', 'file:///etc/hosts', 'javascript:alert(1)'): b.handle(dict(action='link', href=u))
        b.handle(dict(action='supportlink', kind='stripe', amount=5)); assert not tried, tried
        b.store.manage(dict(action='new', project='Case: Alder')); b.handle(dict(action='web', url='https://example.com')); assert 'legal case' in b.sent[-1]['notice'] and not tried
        b.handle(dict(action='link', href='https://doi.org/x')); assert tried[0][0] == 'NSWorkspace.sharedWorkspace' and len(tried) == 1; tried.clear(); b.close()


@way('D18')
def saved():
    with contextlib.chdir(tempfile.mkdtemp()):
        B = load('backup.py'); assert set(B['FILES']) == {'history.db', 'session.json'} and set(B['DIRS']) == {'artifacts', 'cases', 'knowledge', 'drafts', 'skills'}, 'a backup holds more than the table says'
        key = 'hf_' + 'MadeUp0123456789abcdefgh'; H = load('health.py'); H['record']('test', 'failed with ' + key + ' at ' + str(P.home() / 'x')); text = H['report']('1', [], 'OK'); assert 'failed with' in text and key not in text and str(P.home()) not in text


@way('D29')
def window():
    page = (here / 'studio.html').read_text(); policy = re.search(r'Content-Security-Policy" content="([^"]+)"', page)[1]; assert "default-src 'none'" in policy and 'http' not in policy and 'connect-src' not in policy, policy
    app = (here / 'studio.py').read_text(); assert "'url-filter':'^https?://'},'action':{'type':'block'}" in app and "default-src 'none'" in re.search(r'rules="([^"]+)"', app)[1]
    assert app.count("open('built.html')") == 1 and app.index('addContentRuleList_(rules)') < app.index("open('built.html')"), 'the page is shown before its block rule is in place'


named = {i for i, c in rows.items() if '`tests/test_datapaths.py`' in c[8]}
assert named == set(CHECKS), 'rows and refusal checks differ: %s' % sorted(named ^ set(CHECKS))
for f in dict.fromkeys(CHECKS.values()):
    tried.clear(); f(); assert not tried, (f.__name__, tried)
print('PASS data paths: %d places in the code, all in the table; %d ways out refuse as described' % (len(found), len(CHECKS)))
