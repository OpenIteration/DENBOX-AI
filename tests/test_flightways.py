"""Flight mode at every way out: refused before anything is sent, and ended in the middle if it was running. Real connections and programs; servers on this Mac stand in for the internet, and nothing outside is contacted.
The download is in tests/test_pull.py, Claude Code in tests/test_launch.py, the page in tests/test_flightpage.py."""
import contextlib, http.server, json, os, pathlib, runpy, socket, sqlite3, subprocess, sys, tempfile, threading, time, types, urllib.request
HERE = pathlib.Path.cwd(); PY = sys.executable; P = pathlib.Path; os.environ['DENBOX_NO_KEYCHAIN'] = '1'; ok = lambda t: print('ok  ', t, flush=True); http.server.socket.getfqdn = str
room = tempfile.TemporaryDirectory(); os.chdir(room.name); [P(f.name).symlink_to(f) for f in HERE.glob('*.py')]; sys.path.insert(0, str(HERE)); F = runpy.run_path('flight.py')['shared']()
def load(name): g = runpy.run_path(name); return next(v for v in g.values() if isinstance(v, types.FunctionType) and v.__globals__.get('__file__', '').endswith(name)).__globals__
def says(words, f, *a, **k):
    try: r = f(*a, **k)
    except Exception as e: r = str(e)
    assert words.lower() in str(r).lower(), r
def soon(f):
    """Turns flight mode on while f runs, and says how long f went on after that."""
    at = []; t = threading.Timer(.6, lambda: (at.append(time.monotonic()), at.append(F.turn(True)))); t.start()
    try: f()
    finally: t.join(); F.turn(False)
    assert at[1]['left'] == [], at[1]; assert time.monotonic() - at[0] < 5; return at
got = []
class Web(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        got.append(self.path); self.rfile.read(int(self.headers.get('Content-Length') or 0))
        if self.path.endswith('/api/tags') or 'search' in self.path: b = b'{"models": [], "results": []}'; self.send_response(200); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b); return
        self.send_response(200); self.end_headers()   # an answer that never ends: a word every tenth of a second
        with contextlib.suppress(OSError):
            for i in range(300): self.wfile.write(b'data: {"choices": [{"delta": {"content": "word "}}]}\n\n' if 'chat/completions' in self.path else b'{"message": {"content": "word "}, "done": false}\n'); self.wfile.flush(); time.sleep(.1)
    do_POST = do_GET
web = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Web); web.daemon_threads = True; threading.Thread(target=web.serve_forever, daemon=True).start(); PORT = web.server_port; URL = 'http://127.0.0.1:%d' % PORT
FLY = 'flight mode is on'

# D1
C = load('cloud.py'); C['_open'] = lambda req, timeout: urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(URL + '/v1/chat/completions', data=req.data), timeout=timeout)
hi = [dict(role='user', content='hello')]; m = C['Model'].__new__(C['Model']); m.model, m.token = 'made/up', 't'; words = []
def answer():
    try: [words.append(x) for x in m.steps(hi, 50, 0)]; raise SystemExit('it ended as if it was complete')
    except C['CloudError'] as e: assert 'going online was switched off' in str(e).lower(), e
soon(answer); assert words; n = len(got); F.turn(True); says(FLY, lambda: list(m.steps(hi, 50, 0))); assert len(got) == n; F.turn(False); ok('a cloud answer ends in the middle and says so; a new one is not sent')

# D2: the saved catalogue, and no request
M = load('models.py'); asked = []; M['_ask'] = lambda url, h, timeout: asked.append(url); F.turn(True); says(FLY, M['_get'], 'https://huggingface.co/api/models'); says(FLY, M['details'], 'a/b')
try: M['_get']('https://huggingface.co/a/b/resolve/x/y')
except M['HubError'] as e: assert e.grounded and not e.retry and not e.there
assert not asked; F.turn(False); ok('the catalogue and downloads: nothing is asked')

# D4, D5, D6, D31
R, W, L, X = load('research.py'), load('webpage.py'), load('authority.py'), load('searchers.py'); F.turn(True); looked = []
says(FLY, R['search'], 'search the web for tides'); says(FLY, W['read'], 'https://example.com', resolve=lambda *a, **k: looked.append(a)); assert not looked, 'the name was looked up'; says(FLY, W['request'], 'https://example.com/', 'example.com', '192.0.2.1'); says(FLY, L['get'], 'https://www.ecfr.gov/x'); n = len(got)
says(FLY, X['get'], URL + '/search', {}, 'SearXNG'); assert len(got) == n; F.turn(False); assert X['get'](URL + '/search', {}, 'SearXNG') == dict(models=[], results=[])
deaf = socket.socket(); deaf.bind(('127.0.0.1', 0)); deaf.listen(); soon(lambda: says(FLY, X['get'], 'http://127.0.0.1:%d/slow' % deaf.getsockname()[1], {}, 'SearXNG')); ok('searches, pages and law: refused before the name of a site is looked up; one that waits for an answer is ended')
real = W['subprocess']; W['subprocess'] = types.SimpleNamespace(Popen=lambda c, **k: subprocess.Popen(['/bin/sleep', '30'], **k), PIPE=-1, DEVNULL=-3); soon(lambda: says(FLY, W['request'], 'https://example.com/', 'example.com', '192.0.2.1')); W['subprocess'] = real; ok('a page that is being fetched is ended')

# D30: only with the owner's word for other programs of this Mac
S = load('servers.py'); link = S['Ollama']('ollama', URL) if 'Ollama' in S else next(c for c in S.values() if isinstance(c, type) and issubclass(c, S['Link']) and c is not S['Link'])('ollama', URL)
tags = lambda: link._open('GET', '/api/tags')[0].close(); tags(); n = len(got); F.turn(True); says(FLY, link._open, 'GET', '/api/tags'); assert len(got) == n; F.turn(True, others=True); tags(); assert len(got) == n + 1
far = type(link)('ollama', 'http://192.0.2.7:11434'); began = time.monotonic(); says(FLY, far._open, 'GET', '/api/tags'); assert time.monotonic() - began < 1; F.turn(False, others=False)
seen = []
def read():
    c, r = link._open('GET', '/forever')
    try: seen.extend(iter(r.readline, b''))
    except OSError: pass
    finally: c.close()
soon(read); assert seen; ok('Ollama and LM Studio: only at an address on this Mac, and only if the owner allows it; a running answer is ended')

# D11, D12
E = load('extend.py'); rules = '(version 1)(allow default)'; tool = lambda online: E['Program']([PY, '-I', '-c', 'import subprocess, sys; subprocess.Popen(["/bin/sleep", "60"]); sys.stdin.read()'], dict(os.environ), rules, room.name, online=online)
p = tool(True); time.sleep(.3); assert F.left() == ['D11']; v = F.turn(True); assert v['left'] == [] and p.p.poll() is not None, v; p.close(); says(FLY, tool, True); q = tool(False); assert q.p.poll() is None and F.left() == []; q.close()
says(FLY, lambda: E['Site'](URL + '/mcp', None).open(5)); F.turn(True, others=True); c = E['Site'](URL + '/mcp', None).open(5); c.request('GET', '/api/tags'); c.getresponse().read(); c.close(); assert F.left() == []; F.turn(False, others=False); ok('connections: a program with the internet is ended with all it started, one without it goes on; a service on this Mac only if allowed')

# D8, D15, D13, D14
B = load('browse.py'); F.turn(True); started = []; B['subprocess'] = types.SimpleNamespace(Popen=lambda *a, **k: started.append(a), DEVNULL=-3, SubprocessError=subprocess.SubprocessError, TimeoutExpired=subprocess.TimeoutExpired); w = B['Window'](print); says(FLY, w.ask, 'open', threading.Event(), url='https://example.com'); assert not started; F.turn(False)
D = load('devspace.py'); repo = P('repo').resolve(); repo.mkdir(); git = lambda *a: subprocess.run(['/usr/bin/git', '-C', str(repo), '-c', 'user.name=T', '-c', 'user.email=t@example.com', *a], check=True, capture_output=True); git('init', '-q'); (repo / 'a').write_text('1'); git('add', 'a'); git('commit', '-qm', 'x'); git('remote', 'add', 'origin', 'https://example.invalid/x.git')
dev = D['Dev'](sqlite3.connect(':memory:'), lambda v: None, None); dev.trusted = True; dev.root = repo; F.turn(True); began = time.monotonic(); says(FLY, dev.call, repo, 'pull', '--ff-only', '--progress'); says(FLY, dev.call, repo, 'push', '--progress', 'origin', 'HEAD'); assert time.monotonic() - began < 3
assert 'a' in dev.call(repo, 'ls-files'); says('not allowed', dev.call, repo, 'fetch', 'origin'); ok('Git: no pull and no push, work in the folder goes on, and a fetch that somebody hid in a step is not allowed')
runs = []; real = D['subprocess']
class Shell(types.SimpleNamespace):
    def __getattr__(self, n): return getattr(real, n)
def popen(c, **k): runs.append((c, k)); raise OSError('not started by this test')   # the shell of the owner is never run here
D['subprocess'] = Shell(Popen=popen)
for on in (True, False): F.turn(on); says('not started', D['Terminal'], 1, room.name, lambda v: None)
assert runs[0][0][:3] == ['/usr/bin/sandbox-exec', '-p', F.FENCE] and not runs[0][1]['pass_fds'] and runs[1][0][0] == PY and runs[1][1]['pass_fds'] and F.left() == []; D['subprocess'] = real; ok('a new terminal is inside the fence in flight mode, and otherwise as before; a browser is not started')

# D25: an engine that tries to go out
OUT = 'import socket,sys\ns=socket.socket();s.settimeout(1)\ntry: s.connect(("192.0.2.1",80))\nexcept PermissionError: sys.exit(7)\nexcept OSError: sys.exit(3)'; assert F.engine([PY, '-I', '-c', OUT]).returncode == 3; F.turn(True); assert F.engine([PY, '-I', '-c', OUT]).returncode == 7; F.turn(False); ok('the programs that make pictures and videos cannot go out')
print('PASS flight mode at every way out'); sys.stdout.flush(); os._exit(0)
