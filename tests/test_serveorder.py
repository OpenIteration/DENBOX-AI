"""The local API when something goes wrong around it: clients that hang up or do not read, a record that cannot be written, the app that closes, a state file of a service that was ended by force, and
the app that opens while a command downloads or tests a model. The queue is tried with a stand-in for the engine's worker that writes slowly; the service itself is the real one."""
import fcntl, http.client, json, os, pathlib, runpy, signal, socket, subprocess, sys, tempfile, threading, time
here = pathlib.Path.cwd(); PY = sys.executable; os.environ['DENBOX_NO_KEYCHAIN'] = '1'; ok = lambda t: print('ok  ', t, flush=True)
room = tempfile.TemporaryDirectory(); top = pathlib.Path(room.name).resolve(); home = top / 'data'; home.mkdir()
for f in here.glob('*.py'): (home / f.name).symlink_to(f)
(home / 'denbox-runtime').symlink_to(sys.prefix); (home / 'q4run').symlink_to(here / 'q4run')
for n in ('tested.json', 'help.json'): (home / n).symlink_to(here / n)
subprocess.run([PY, '-I', str(here / 'tests/tinymodel.py'), str(home / 'models/tiny'), 'qwen3', '73'], check=True, capture_output=True); KEY = 'made-here/Tiny-Model@' + 'a' * 12
row = dict(repo='made-here/Tiny-Model', commit='a' * 40, path=str(home / 'models/tiny'), runtime='bundled', kind='text', state='READY', installed=time.time(), license='mit', size=1)
(home / 'models/registry.json').write_text(json.dumps({KEY: row})); os.environ['DENBOX_HOME'] = str(home); os.chdir(home); os.umask(0o077)
(top / 'slow.py').write_text('''
import json, os, queue, sys, threading, time
stopped, jobs = set(), queue.Queue()
def take():
    for l in sys.stdin: v = json.loads(l); stopped.add(v['stop']) if 'stop' in v else jobs.put(v)
    os._exit(0)
threading.Thread(target=take, daemon=True).start(); say = lambda **v: print(json.dumps(v), flush=True); say(ready=True, memory=1)
while True:
    j = jobs.get(); n = j['n']; k = 0
    while k < j['limit'] and n not in stopped: say(n=n, text='x' * int(sys.argv[2])); k += 1; time.sleep(float(sys.argv[1]))
    say(n=n, done=dict(stopped=True, text='') if n in stopped else dict(text='x', tokens=k, speed=1.0, read=1, cut=False, memory=1))
''')
pace = ['.02', '1']; S = runpy.run_path(str(here / 'serve.py')); M = S['M']; start = lambda record: subprocess.Popen([PY, '-I', str(top / 'slow.py'), *pace], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
D = M['Desk']('api', window=32768, start=start); D.engine._admit = lambda *a: None; server = S['Server'](0, D, 'test', M['No']); port = server.server_address[1]; threading.Thread(target=server.serve_forever, daemon=True).start(); key = S['Keys']().new('x')['key']
def until(f, s=20, why=''):
    end = time.monotonic() + s
    while not f(): assert time.monotonic() < end, why; time.sleep(.02)
def body(n, **k): return json.dumps(dict(model='Tiny-Model', max_tokens=n, messages=[dict(role='user', content='hi')], **k)).encode()
def ask(n=2, wait=30):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=wait); c.request('POST', '/v1/chat/completions', body(n), {'Authorization': 'Bearer ' + key}); r = c.getresponse(); r.read(); c.close(); return r.status
def send(b, small=False):
    s = socket.socket(); small and s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096); s.connect(('127.0.0.1', port)); s.sendall(b'POST /v1/chat/completions HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nAuthorization: Bearer %s\r\nContent-Length: %d\r\n\r\n' % (port, key.encode(), len(b)) + b); return s
cli = lambda *a: subprocess.run([PY, '-I', str(here / 'cli.py'), *a], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
others = []
try:
    got = []; long = threading.Thread(target=lambda: got.append(ask(150, 110))); long.start(); until(lambda: D.engine.now)
    for _ in range(8): s = send(body(2)); n = len(D.line); until(lambda: len(D.line) >= n); time.sleep(.05); s.close()
    until(lambda: len(D.line) == 1, 2, 'who hung up gives the place back while another answer is written'); assert long.is_alive() and ask() == 200; long.join(); assert got == [200]
    ok('clients that hang up while they wait leave the queue at once')

    log = home / 'runs.jsonl'; got = []; t = threading.Thread(target=lambda: got.append(ask(60, 110))); t.start(); until(lambda: D.engine.now); time.sleep(.3); log.chmod(0o400); t.join(); log.chmod(0o600); assert got == [200] and not D.line and not D.jobs and ask(wait=10) == 200
    ok('a record that cannot be written ends neither the answer nor the queue')

    D.engine.drop('test'); pace[:] = ['0', '4000']; s = send(body(9000, stream=True), True); until(lambda: D.engine.now); t = time.monotonic(); until(lambda: not D.engine.now, 25, 'a client that does not read must not keep the engine'); assert time.monotonic() - t < 15; s.close(); D.engine.drop('test'); pace[:] = ['.02', '1']; assert ask() == 200
    ok('a client that does not read its answer lets go of the engine after a few seconds')
    server.shutdown(); D.close(); server.server_close()

    with socket.socket() as s: s.bind(('127.0.0.1', 0)); free = s.getsockname()[1]
    app = "import runpy, sys; outlive = runpy.run_path('guard.py')['begin'](); print(runpy.run_path('serve.py')['begin'](int(sys.argv[1]), 8192, 7, free=outlive)['pid'])"   # as release.py does it
    r = subprocess.run([PY, '-I', '-c', app, str(free)], capture_output=True, text=True, timeout=60); time.sleep(3); v = S['running'](); assert v and v['pid'] == int(r.stdout) and v['keep'] == 7, (r.stderr, v)
    for f in ('studio.py', 'release.py'): assert "serving['begin'](" in (here / f).read_text() and 'free=outlive' in (here / f).read_text().split("serving['begin'](", 1)[1][:160], f
    assert cli('server', 'restart').returncode == 0 and (w := S['running']())['keep'] == 7 and w['pid'] != v['pid'] and w['port'] == free, w
    ok('the service goes on when the app that started it closes, and a restart keeps all its settings')

    (home / '.serve.tmp').mkdir(); k2 = S['Keys']().new('y')['key']; c = http.client.HTTPConnection('127.0.0.1', free, timeout=60); c.request('POST', '/v1/chat/completions', body(3), {'Authorization': 'Bearer ' + k2}); assert c.getresponse().status == 200; c.close(); time.sleep(1.5); assert S['running']()['pid'] == w['pid'], 'it goes on'; (home / '.serve.tmp').rmdir()
    with open(home / 'runs.jsonl', 'a') as f: f.write('{"id": "run-')
    n = len(S['view']()['runs']); c = http.client.HTTPConnection('127.0.0.1', free, timeout=60); c.request('POST', '/v1/chat/completions', body(3), {'Authorization': 'Bearer ' + k2}); assert c.getresponse().status == 200; c.close(); r = json.loads(cli('runs', '--json').stdout)['runs'][0]; assert r['surface'] == 'api' and r['state'] == 'done' and S['view']()['runs'][0]['id'] == r['id']
    lone = 'run-' + '1' * 24; (home / 'runs.jsonl').open('a').write(json.dumps(dict(id=lone, n=2, at=time.time(), state='done')) + '\n'); assert lone in cli('runs').stdout and S['view']()
    ok('a disk that is full does not end the service, and a line that was cut off costs only itself')

    os.kill(S['running']()['pid'], signal.SIGKILL); until(lambda: not S['running']()); stranger = subprocess.Popen(['/bin/sleep', '60']); others.append(stranger); (home / 'serve.json').write_text(json.dumps(dict(w, pid=stranger.pid, loaded=dict(key='k'))))
    seen = set(); on = threading.Thread(target=lambda: cli('server', 'start', '--port', str(free))); on.start()
    while on.is_alive(): seen.add((S['running']() or {}).get('pid')); time.sleep(.001)
    assert stranger.pid not in seen and S['running']()['pid'] in seen | {S['running']()['pid']}; S['end'](); assert stranger.poll() is None
    ok('the number of a service that was ended by force is never taken for the new one')

    H = runpy.run_path(str(here / 'models.py')); k = 'pub__Model@' + 'c' * 12; begun = dict(repo='pub/Model', commit='c' * 40, state='DOWNLOADING', by='assistant', path=str(home / 'models' / k)); H['update'](k, **begun); H['update'](KEY, state='LOADING', by='assistant')
    busy = subprocess.Popen([PY, '-I', '-c', "import runpy, sys\nwith runpy.run_path(sys.argv[1])['working'](): print(1, flush=True); sys.stdin.read()", str(here / 'cli.py')], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True); others.append(busy); busy.stdout.readline()
    state = lambda: {n: e['state'] for n, e in H['registry']().items()}
    for who in (None, 'assistant'): H['recover'](who); assert state() == {KEY: 'LOADING', k: 'DOWNLOADING'}, state()
    busy.stdin.close(); busy.wait(); H['recover'](); assert state() == {KEY: 'INSTALLED', k: 'PAUSED'}, state()
    text = (here / 'cli.py').read_text(); assert text.count('with working(): ') == 2
    ok('the app leaves alone what a command downloads or tests now, and puts right what was cut off')
finally:
    try: S['end']()
    except (ValueError, OSError): pass
    for p in others:
        if p.poll() is None: p.kill()
print('PASS the local API when things go wrong')
