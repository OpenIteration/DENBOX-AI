"""Models from the command line: found, downloaded after a yes, checked, tested and removed. huggingface.co is a server on this Mac that hands out a very small model of random numbers; only that address
is exchanged, in a copy of models.py. Everything else is the real program in a data folder of its own.    build/runtime/bin/python3 -I tests/test_pull.py"""
import hashlib, http.server, json, os, pathlib, pty, re, signal, socket, subprocess, sys, tempfile, threading, time
http.server.socket.getfqdn = str; here = pathlib.Path(__file__).resolve().parents[1]; PY = sys.executable; room = tempfile.TemporaryDirectory(); T = pathlib.Path(room.name).resolve(); app, home, src = T / 'app', T / 'data', T / 'hub'; app.mkdir(); home.mkdir()
def ok(t): print('ok  ', t, flush=True)
subprocess.run([PY, '-I', str(here / 'tests/tinymodel.py'), str(src), 'qwen3', '73'], check=True, capture_output=True); REPO, SHA = 'made-here/Tiny-Model-4bit', 'c' * 40; files = {p.name: p.read_bytes() for p in src.iterdir()}; asked, slow = [], [0]
def told(): return dict(id=REPO, sha=SHA, cardData=dict(license='mit'), pipeline_tag='text-generation', library_name='mlx', tags=['mlx', 'safetensors'], config=dict(model_type='qwen3'), siblings=[dict(rfilename=n, size=len(b), blobId=hashlib.sha1(b'blob %d\0' % len(b) + b).hexdigest(), **(dict(lfs=dict(sha256=hashlib.sha256(good[n]).hexdigest())) if n.endswith('.safetensors') else {})) for n, b in files.items()])
good = dict(files)
class Hub(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        asked.append((self.path, self.headers.get('Range'), bool(self.headers.get('Authorization')))); path = self.path.split('?')[0]
        if path == '/api/models': data = json.dumps([told()]).encode()
        elif path.startswith('/api/models/' + REPO): data = json.dumps(told()).encode()
        elif path.startswith('/%s/resolve/%s/' % (REPO, SHA)) and path.rsplit('/', 1)[1] in files: data = files[path.rsplit('/', 1)[1]]
        else: return self.send_error(404)
        start = int((self.headers.get('Range') or 'bytes=0-')[6:-1]); self.send_response(206 if start else 200)
        if start: self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, len(data) - 1, len(data)))
        self.send_header('Content-Length', str(len(data) - start)); self.end_headers()
        for i in range(start, len(data), 20000):
            try: self.wfile.write(data[i:i + 20000]); self.wfile.flush()
            except OSError: return
            time.sleep(slow[0] if path.endswith('.safetensors') else 0)
server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Hub); server.daemon_threads = True; threading.Thread(target=server.serve_forever, daemon=True).start()
for f in here.glob('*.py'): (app / f.name).write_bytes(f.read_bytes()); (home / f.name).symlink_to(app / f.name)
a = 'return _opener.open(urllib.request.Request(url, headers=h), timeout=timeout)'; s = (here / 'models.py').read_text(); assert s.count(a) == 1
(app / 'models.py').write_text(s.replace(a, "return _opener.open(urllib.request.Request(url.replace('https://huggingface.co', 'http://127.0.0.1:%d'), headers=h), timeout=timeout)" % server.server_port))
(home / 'denbox-runtime').symlink_to(sys.prefix); (home / 'q4run').symlink_to(here / 'q4run'); [(d / 'tested.json').symlink_to(here / 'tested.json') for d in (app, home)]
env = dict(PATH='/usr/bin:/bin', HOME=str(T), DENBOX_HOME=str(home), DENBOX_NO_KEYCHAIN='1', LANG='en_US.UTF-8', no_proxy='127.0.0.1'); reg = lambda: json.loads((home / 'models/registry.json').read_text()) if (home / 'models/registry.json').exists() else {}
def cli(*a, code=0):
    r = subprocess.run([PY, '-I', str(app / 'cli.py'), *a], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env, timeout=110, cwd=T); assert r.returncode == code, (a, r.returncode, r.stdout[-900:], r.stderr[-1500:]); return r

v = json.loads(cli('search', 'tiny', '--json').stdout); assert [m['repo'] for m in v['models']] == [REPO] and REPO in cli('search', 'tiny').stdout; ok('search: the models of the catalogue, with whether they fit')
n = len(asked); r = cli('pull', REPO, code=3); assert '--yes' in r.stderr and 'mit' in r.stderr and SHA[:12] in r.stderr and not [x for x in asked[n:] if x[0].split('?')[0].endswith('.safetensors')] and not reg(), 'without a yes nothing is loaded'
def typed(word):
    pid, fd = pty.fork()
    if not pid: os.chdir(T); os.execve(PY, [PY, '-I', str(app / 'cli.py'), 'pull', REPO, '--no-test'], env)
    text = b''
    while b'[y/N]' not in text: text += os.read(fd, 4096)
    os.write(fd, word + b'\n')
    while True:
        try: b = os.read(fd, 4096)
        except OSError: break
        if not b: break
        text += b
    return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), text.decode()
c, t = typed(b'n'); assert c == 3 and 'Nothing was done' in t and not reg(), (c, t); ok('pull: size, licence and revision are shown first, and without a yes nothing is loaded')

slow[0] = .15; p = subprocess.Popen([PY, '-I', str(app / 'cli.py'), 'pull', REPO, '--yes', '--no-test', '--json'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env, cwd=T, preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL)); end = time.monotonic() + 40
while time.monotonic() < end and not [f for f in home.rglob('model.safetensors') if 20000 < f.stat().st_size]: time.sleep(.05)
assert p.poll() is None, 'it is still loading'; p.send_signal(signal.SIGINT); out, err = p.communicate(timeout=30); assert p.returncode == 130 and 'Paused' in err and [e['state'] for e in reg().values()] == ['PAUSED'], (p.returncode, out[-500:], err[-900:], reg())
# Flight mode, turned on in another terminal while the download runs
slow[0] = .15; p = subprocess.Popen([PY, '-I', str(app / 'cli.py'), 'pull', REPO, '--yes', '--no-test'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env, cwd=T); n = len(asked); end = time.monotonic() + 40
while not [x for x in asked[n:] if x[0].split('?')[0].endswith('.safetensors')]: assert time.monotonic() < end; time.sleep(.05)
time.sleep(.4); v = json.loads(cli('flight', 'on', '--json').stdout); assert v['on'] and v['left'] == [], v; said = p.communicate(timeout=20); assert p.returncode, said; n = len(asked); e = list(reg().values())[0]; assert e['state'] == 'PAUSED' and e['held'], e
assert 'Flight mode is on' in cli('search', 'tiny').stderr + cli('pull', REPO, '--yes', code=1).stderr and len(asked) == n, 'asked in flight mode'; assert 'makes no internet connections' in cli('flight').stdout and cli('list', '--json').returncode == 0
assert 'Nothing goes on by itself' in cli('flight', 'off').stdout; time.sleep(.5); assert len(asked) == n; ok('flight mode: the download pauses with what it has, nothing is asked, and afterwards nothing goes on by itself')
slow[0] = 0; n = len(asked); r = cli('pull', REPO, '--yes', '--no-test'); assert [x for x in asked[n:] if x[1] and x[0].split('?')[0].endswith('.safetensors')] and [e['state'] for e in reg().values()] == ['INSTALLED'], (asked[n:], reg()); KEY = next(iter(reg()))
assert not any(x[2] for x in asked) and 'already' in cli('pull', REPO, '--yes').stdout and 'test' in cli('run', 'Tiny-Model-4bit', 'x', code=3).stderr.lower(); ok('pull: Control-C pauses, the same command goes on where it was, every file is checked, and untested it does not answer')
r = cli('test', 'Tiny-Model-4bit', code=1); assert 'did not pass' in r.stdout and reg()[KEY]['state'] == 'FAILED' and not (home / 'active-model.json').exists(); ok('test: a model of random numbers does not pass, the command says so, and nothing is chosen')

(home / 'active-model.json').write_text(json.dumps(dict(key=KEY, repo=REPO, commit=SHA, path=reg()[KEY]['path'], runtime='bundled', kind='text'))); r = cli('rm', 'Tiny-Model-4bit', '--yes', code=3); assert 'chosen in the app' in r.stderr and reg()[KEY]; (home / 'active-model.json').unlink()
cli('rm', 'Tiny-Model-4bit', code=3); at = home / reg()[KEY]['path']; assert at.is_dir(); cli('rm', 'Tiny-Model-4bit', '--yes'); assert not at.exists() and not reg(); cli('rm', 'Tiny-Model-4bit', '--yes', code=4); ok('rm: only after a yes, never the model chosen in the app, and then its files are gone')
files['model.safetensors'] = good['model.safetensors'][:-9] + b'x' * 9; r = cli('pull', REPO, '--yes', code=1); assert 'checksum' in r.stderr and not [e for e in reg().values() if e['state'] in ('READY', 'INSTALLED')], r.stderr; cli('pull', 'made-here/Nothing', '--yes', code=4); cli('pull', '../x', '--yes', code=1)
ok('pull: a file that is not what was published is thrown away, and a name that is not there is said so'); print('PASS models from the command line')
