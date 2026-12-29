"""The link for the assistant of PerfLimiter (assistantlink.py), with a made-up model and a made-up Hugging Face. Nothing is contacted and no real model is loaded."""
import fcntl, hashlib, io, json, os, pathlib, runpy, subprocess, sys, tempfile, threading, time
here = pathlib.Path.cwd(); os.environ['DENBOX_NO_KEYCHAIN'] = '1'
L = runpy.run_path(str(here / 'assistantlink.py')); G = L['read'].__globals__; read, Refused, Permission, Engine, Models, Link, Job = (L[k] for k in ('read', 'Refused', 'Permission', 'Engine', 'Models', 'Link', 'Job'))
def ok(t): print('ok  ', t)
def until(f, wait=8):
    end = time.monotonic() + wait
    while time.monotonic() < end:
        v = f()
        if v: return v
        time.sleep(.02)
    raise AssertionError('waited in vain')
def refuses(f, code=None):
    try: f()
    except Refused as e: assert code in (None, e.code), (e.code, str(e)); return str(e)
    raise AssertionError('not refused')

# ---------- what may be asked ----------
line = lambda **v: json.dumps(dict(dict(v=1, id='r1'), **v)).encode()
assert read(line(op='models')) == ('r1', 'models', {}) and read(line(op='chat', key='k', messages=[dict(role='user', content='hi')], limit=20))[1] == 'chat'
bad = [b'', b'x', b'[]', b'1', b'{}', b'\xff\xfe', b'{"v":1,"id":"r1","op":"models","op":"unload"}', b'{"v":1,"id":"r1","op":"chat","key":"k","limit":NaN,"messages":[]}', line(op='models', id='../x'), line(op='models', id=''), line(op='models', id=3), line(op='models', v='1'), line(op='models', v=True),
       line(op='models', extra=1), line(op='download', repo='a/b'), line(op='download', repo='a/b', approved=1), line(op='download', repo='a/b', approved=False), line(op='download', repo=['a/b'], approved=True), line(op='search', text='x'), line(op='remove', key='k'), line(op='pair'),
       line(op='chat', key='k', messages=[]), line(op='chat', key='k', messages=[dict(role='tool', content='x')]), line(op='chat', key='k', messages=[dict(role='user', content='x', name='y')]), line(op='chat', key='k', messages=[dict(role='system', content='x')]),
       line(op='chat', key='k', messages=[dict(role='user', content='x')], limit=10**6), line(op='chat', key='k', messages=[dict(role='user', content='x')], limit=True), line(op='import', path='models'), line(op='models', ceiling=5), line(op='chat', key='k', messages=[dict(role='user', content='x' * 300000)])]
for b in bad:
    try: read(b)
    except (ValueError, UnicodeDecodeError, RecursionError): continue
    raise AssertionError(b[:120])
for op in ('run', 'shell', 'set', '__class__', 'helper'): refuses(lambda: read(line(op=op)), 'unknown')
refuses(lambda: read(line(op=['models'])), 'unknown')
ok('only complete, known requests are taken; a download, a search and a removal need the word that somebody pressed a button')

own = (here / 'assistantlink.py').read_text(); worker = (here / 'assistantworker.py').read_text()
for word in ('_write_active', 'set_active', 'socket', 'http', 'plctl', 'osascript', 'sudo', 'hubvault', 'Vault', 'store.', 'harbor.db'):
    assert word not in own.replace('no socket', '').replace("H['HUB']", ''), word
assert 'http' not in worker and 'subprocess' not in worker and 'open(' not in worker
ok('no port, no web address, no password, no chat of DENBOX AI, no choice of its model and no control of the Mac stands in these two files')

home = pathlib.Path.cwd()
with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t).resolve(); os.chdir(t); (t / 'gpu.lock').touch()

    # ---------- the permission ----------
    P = Permission(); assert P.view()['state'] == 'none' and not P.good(None) and not P.good('')
    word = P.give('PerfLimiter'); raw = L['RECORD'].read_text(); assert P.good(word) and not P.good(word + 'x') and not P.good(None) and word not in raw and L['RECORD'].stat().st_mode & 0o777 == 0o600
    second = P.give('PerfLimiter'); assert P.good(second) and not P.good(word)
    P.allow(False); assert P.off() and not P.good(second); refuses(lambda: P.give('PerfLimiter'), 'off'); P.forget(); assert P.off()
    P.allow(True); assert P.view()['state'] == 'none' and not P.good(second); L['RECORD'].write_text('{"state":"on"}'); assert not P.good(second); L['RECORD'].write_text('[[['); assert P.view()['state'] == 'damaged' and not P.good(second); L['RECORD'].unlink()
    ok('the permission: asked for once, kept as a sum, taken away in DENBOX AI, and not given back by PerfLimiter')

    # ---------- the model in memory ----------
    fake = t / 'fake.py'; fake.write_text('''
import json, os, sys, threading, queue, time
key = sys.argv[1]; q = queue.Queue(); stopped = set()
def inbox():
    for l in sys.stdin:
        v = json.loads(l)
        stopped.add(v['stop']) if 'stop' in v else q.put(v)
    os._exit(0)
threading.Thread(target=inbox, daemon=True).start(); say = lambda **v: print(json.dumps(v), flush=True)
if key == 'bad': say(failed='The files changed.'); sys.exit()
if key == 'dead': os._exit(9)
print('a warning of a library', flush=True); say(ready=True, memory=1000)
while True:
    j = q.get(); n = j['n']; what = j['messages'][-1]['content']
    if what == 'crash': os._exit(7)
    if what == 'broke': say(n=n, error='No memory', broke=1); continue
    if what == 'silent': time.sleep(60)
    for i in range(400 if what == 'long' else 3):
        if n in stopped: say(n=n, done=dict(stopped=True, text='')); break
        say(n=n, text=key + str(i) + ' '); time.sleep(.01)
    else: say(n=n, done=dict(text='whole', tokens=3, memory=2000))
''')
    started = []
    def start(rec): p = subprocess.Popen([sys.executable, '-I', str(fake), rec['key']], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, start_new_session=True); started.append(p); return p
    asked = []; admit = lambda who, gb: asked.append((who, gb)); said = []
    def ask(e, text='hi', key='a', job=None, tell=None): return e.ask(job or Job('chat'), dict(key=key), ('Model', 5), [dict(role='user', content=text)], 100, tell or (lambda **v: said.append(v)))
    e = Engine(start, admit, tick=.05); e.keep = 60; v = ask(e)
    assert v['text'] == 'whole' and asked == [('Model', 5)] and [s for s in said if 'state' in s] == [dict(state='loading'), dict(state='reading')] and ''.join(s.get('text', '') for s in said) == 'a0 a1 a2 ' and e.alive() and e.bytes == 2000
    said.clear(); ask(e); assert len(started) == 1 and len(asked) == 1 and said[0] == dict(state='reading')
    ask(e, key='b'); assert len(started) == 2 and started[0].poll() is not None and e.key == 'b'
    ok('one model at a time: the memory check before it is loaded, pieces as they come, loaded once for several questions, the old one gone before a new one')
    j = Job('chat'); got = []; th = threading.Thread(target=lambda: got.append(ask(e, 'long', 'b', j))); said.clear(); th.start(); until(lambda: len(said) > 5); at = time.monotonic(); j.off.set(); th.join(5); assert got[0].get('stopped') and time.monotonic() - at < 1 and e.alive()
    j = Job('chat'); got.clear(); th = threading.Thread(target=lambda: got.append(ask(e, 'silent', 'b', j))); th.start(); time.sleep(.3); at = time.monotonic(); j.off.set(); th.join(8); assert got[0].get('stopped') and time.monotonic() - at < 5 and not e.alive() and started[-1].poll() is not None
    ok('Stop ends an answer at once and keeps the model; an engine that does not listen is ended')
    assert 'unexpectedly' in refuses(lambda: ask(e, 'crash'), 'crash') and not e.alive(); assert ask(e)['text'] == 'whole'; refuses(lambda: ask(e, 'broke'), 'model'); assert not e.alive()
    assert 'changed' in refuses(lambda: ask(e, key='bad'), 'load'); refuses(lambda: ask(e, key='dead'), 'crash'); assert not e.alive() and ask(e)['text'] == 'whole'
    ok('an engine that ends, cannot load or has no memory is named, and the next question loads it anew')
    def short(who, gb): raise RuntimeError('needs about 5.0 GB')
    f = Engine(start, short, tick=.05); n = len(started); assert '5.0 GB' in refuses(lambda: ask(f), 'memory') and len(started) == n
    e.keep = .3; until(lambda: not e.alive()); assert e.why == 'idle'; until(lambda: started[-1].poll() is not None)
    e.keep = 60; ask(e)
    with open('gpu.lock', 'a') as other:
        fcntl.flock(other, fcntl.LOCK_EX); until(lambda: not e.alive()); assert e.why == 'denbox'
        j = Job('chat'); got.clear(); said.clear(); th = threading.Thread(target=lambda: got.append(ask(e, job=j))); th.start(); until(lambda: said); assert said == [dict(state='waiting')] and not e.alive(); j.off.set(); th.join(3); assert got[0]['stopped']
        th = threading.Thread(target=lambda: got.append(ask(e))); th.start(); time.sleep(.3); assert len(got) == 1
    th.join(8); assert got[-1]['text'] == 'whole'
    ok('it is let go when idle and as soon as another part of DENBOX AI needs the engine; a question waits for that and can be called off')
    level = [1]; G['pressure'] = lambda: level[0]; level[0] = 2; until(lambda: not e.alive()); assert e.why == 'memory'; level[0] = 1; ask(e)
    j = Job('chat'); got.clear(); th = threading.Thread(target=lambda: got.append(ask(e, 'long', job=j))); th.start(); time.sleep(.2); level[0] = 4; th.join(6); assert got[0].get('stopped') and j.why == 'memory'; level[0] = 1
    ok('short memory: the idle model goes, and at a critical level the answer ends too'); e.drop()
    with open('gpu.lock', 'a') as other: fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)

    # ---------- the models ----------
    runs = here; os.environ.pop('HARBOR_MODEL', None)
    H = runpy.run_path(str(here / 'models.py')); hg = H['registry'].__globals__; F = runpy.run_path(str(here / 'firstrun.py'))
    contacted = []
    def none(url, *a, **k): contacted.append(url); raise H['HubError']('Hugging Face could not be reached.')
    hg['_get'] = none
    def tiny(n=64):
        import struct
        head = json.dumps(dict(w=dict(dtype='U8', shape=[n], data_offsets=[0, n]))).encode(); return struct.pack('<Q', len(head)) + head + b'\1' * n
    bodies = {'model.safetensors': tiny(4 * 2**20), 'config.json': json.dumps(dict(model_type='qwen3')).encode(), 'tokenizer.json': b'{}'}; commit = 'c' * 40
    def look(repo, revision=None, token=None, say=''):
        contacted.append('look ' + repo); assert token is None and revision in (None, commit)
        files = [dict(name=n, size=len(b), sha256=hashlib.sha256(b).hexdigest(), blob=None) for n, b in bodies.items()]
        return dict(repo=repo, commit=commit, gated=False, private=False, license='mit', files=files, download=[dict(f) for f in files], size=sum(f['size'] for f in files), gguf=[], custom_code=False, model_type='qwen3', source='s', publisher=repo.split('/')[0])
    H['tested'] = look; H['config'] = lambda i: json.loads(bodies['config.json']); fits = ['supported', [], 'text']; H['compatibility'] = lambda *a: tuple(fits)
    hg['KEEP'] = 0   # the test needs no reserve on the disk
    M = Models(H, F, dict(admit=admit)); M._can.update(lm={'qwen3'}, vlm=set(), gguf=False)
    slow = [0]
    class Answer(io.BytesIO):
        def __init__(self, b, status, headers): super().__init__(b); self.status, self.headers = status, headers
        def read1(self, n=-1): time.sleep(slow[0]); return super().read1(2**16)
    def get(url, token=None, timeout=20, headers=None):
        contacted.append(url); assert token is None; b = bodies[url.rsplit('/', 1)[1]]; r = (headers or {}).get('Range'); at = int(r[6:-1]) if r else 0
        return Answer(b[at:], 206 if at else 200, {'Content-Length': str(len(b) - at), **({'Content-Range': 'bytes %d-%d/%d' % (at, len(b) - 1, len(b))} if at else {})})
    r = M.recommend(); assert not contacted and [m['kind'] for m in r['models']] == ['lightweight', 'balanced', 'advanced'] and all(m['about'] and m['license'] and m['size'] and type(m['size']) is int and m['need'] and m['reason'] and m['tests'] and m['source'].startswith('https://huggingface.co/') for m in r['models'])
    gb = [16]; H['memory_gb'] = lambda: gb[0]; H['room'] = lambda c=None: gb[0] * .8 * 2**30; pick = lambda: next((m['kind'] for m in M.recommend()['models'] if m['suggested']), None)
    assert pick() == 'balanced'; gb[0] = 128; assert pick() == 'balanced'; gb[0] = 8; assert pick() == 'lightweight'; gb[0] = 4; assert pick() is None and all(m['doubt'] for m in M.recommend()['models']); gb[0] = 48
    ok('recommendations: three kinds, known without a connection, and never the largest because it fits')
    hg['_get'] = get; events = []; tell = lambda **v: events.append(v); v = M.download('org/Tiny-1B-4bit', tell); key = v['key']; row = H['registry']()[key]
    assert v['state'] == 'INSTALLED' and row['state'] == 'INSTALLED' and not row.get('by') and not M.going and {e_['state'] for e_ in events} >= {'DOWNLOADING', 'VERIFYING'} and not pathlib.Path('active-model.json').exists()
    contacted.clear(); assert M.download('org/Tiny-1B-4bit', tell)['state'] == 'HERE' and not [c for c in contacted if c.startswith('http')]
    ok('a download is looked up, received, checked and installed by models.py; a model that is here is not loaded again, and the choice of DENBOX AI stays')
    row = M.listing()['models'][0]; assert row['parameters'] == '1 billion' and row['quantization'] == '4-bit' and row['usable'] and str(t) not in json.dumps(M.listing()) and 'path' not in row
    refuses(lambda: M.record(key), 'untested'); H['update'](key, state='READY'); assert M.record(key)[0]['key'] == key; refuses(lambda: M.record('nobody'), 'gone')
    pathlib.Path('active-model.json').write_text(json.dumps(dict(runtime='bundled', key=key, path='x'))); refuses(lambda: M.remove(key), 'inuse'); assert M.listing()['models'][0]['denbox']; pathlib.Path('active-model.json').unlink()
    M.remove(key); assert not M.listing()['models']
    ok('a model answers only after its test; the one DENBOX AI uses is not removed from here; no folder of this Mac is told')
    slow[0] = .02; out = []; th = threading.Thread(target=lambda: out.append(M.download('org/Tiny-1B-4bit', tell))); th.start(); until(lambda: M.going.get(key) and M.going[key].done > 2**18); refuses(lambda: M.download('org/Other', tell), 'busy'); M.pause(key); th.join(8)
    assert out[0]['state'] == 'PAUSED' and M.listing()['downloads'][0]['state'] == 'PAUSED' and M.listing()['downloads'][0]['done'] > 0; contacted.clear(); slow[0] = 0; got_ = M.resume(key, tell); assert got_['state'] == 'INSTALLED'; M.remove(key)
    slow[0] = .02; out.clear(); th = threading.Thread(target=lambda: out.append(M.download('org/Tiny-1B-4bit', tell))); th.start(); until(lambda: M.going.get(key) and M.going[key].done > 2**18); M.pause(key, True); th.join(8); assert out[0]['state'] == 'CANCELED' and not M.listing()['downloads'] and not (H['STAGING'] / key).exists(); slow[0] = 0
    H['tested'] = lambda *a, **k: (lambda i: ([f.update(sha256='0' * 64) for f in i['download'] if f['name'] == 'model.safetensors'], i)[1])(look(*a, **k)); assert 'no longer the ones' in refuses(lambda: M.download('org/Tiny-1B-4bit', tell), 'download') and not H['installed'](); H['tested'] = look; H['discard'](key)
    whole = get; hg['_get'] = lambda url, *a, **k: Answer(b'\2' + bodies['model.safetensors'][1:], 200, {'Content-Length': str(len(bodies['model.safetensors']))}) if url.endswith('.safetensors') else whole(url, *a, **k)
    assert 'checksum' in refuses(lambda: M.download('org/Hurt-1B-4bit', tell), 'download') and not H['installed'](); hg['_get'] = whole; H['discard'](next(k for k in H['registry']() if 'Hurt' in k))
    fits[:] = ['incompatible', ['Needs program code from the model repository.'], 'text']; assert 'program code' in refuses(lambda: M.download('org/Tiny-1B-4bit', tell), 'incompatible'); fits[:] = ['supported', [], 'text']
    ok('pause keeps what came, resume goes on, cancel leaves nothing, a wrong sum installs nothing, a model with code of its own is refused')

    # ---------- two programs, one list ----------
    code = "import runpy,sys; H=runpy.run_path(%r); [H['update']('%%s-%%d' %% (sys.argv[1], n), state='PAUSED') for n in range(40)]" % str(here / 'models.py')
    both = [subprocess.Popen([sys.executable, '-I', '-c', code, w]) for w in 'xy']; assert [p.wait(60) for p in both] == [0, 0] and len([k for k in H['registry']() if k[1] == '-']) == 80
    H['update']('x-1', state='DOWNLOADING', by='assistant'); H['update']('x-2', state='DOWNLOADING'); H['update']('x-3', state='SMOKE TEST', by='assistant')
    with open('assistant.lock', 'a') as held:
        fcntl.flock(held, fcntl.LOCK_EX); H['recover'](); g = H['registry'](); assert (g['x-1']['state'], g['x-2']['state'], g['x-3']['state']) == ('DOWNLOADING', 'PAUSED', 'SMOKE TEST')
    H['update']('x-2', state='DOWNLOADING'); H['recover']('assistant'); g = H['registry'](); assert (g['x-1']['state'], g['x-2']['state'], g['x-3']['state']) == ('PAUSED', 'DOWNLOADING', 'INSTALLED') and not g['x-1']['by']
    H['update']('x-1', state='DOWNLOADING', by='assistant'); H['recover'](); assert H['registry']()['x-1']['state'] == 'PAUSED'
    with hg['_reg_lock']: H['_save']({})
    ok('two programs write the list of models without losing a row, and each puts only its own cut-off work right')

    # ---------- the conversation ----------
    class Pipe:
        def __init__(self): self.lines, self.q = [], threading.Condition()
        def write(self, b):
            with self.q: self.lines.append(json.loads(b)); self.q.notify_all()
        def flush(self): pass
        def end(self, rid, wait=8): return until(lambda: next((v for v in self.lines if v['id'] == rid and 'event' not in v), None), wait)
    pipe = Pipe(); e = Engine(start, admit, tick=.05); k = Link('9.9', M, e, out=pipe); put = lambda rid, op, **x: k.take(json.dumps(dict(v=1, id=rid, op=op, **x)).encode() + b'\n')
    put('1', 'models'); assert pipe.end('1')['code'] == 'hello'; put('2', 'hello', app='PerfLimiter', version='1', protocols=[7]); assert pipe.end('2')['code'] == 'protocol'
    put('3', 'hello', app='PerfLimiter', version='1', protocols=[1, 7]); v = pipe.end('3')['ok']; assert v['protocol'] == 1 and not v['paired'] and v['version'] == '9.9'
    for n, (op, x) in enumerate(dict(models={}, status={}, recommend={}, unload={}, search=dict(text='', approved=True), download=dict(repo='org/Tiny-1B-4bit', approved=True), chat=dict(key='a', messages=[dict(role='user', content='x')])).items()): contacted.clear(); put('u%d' % n, op, **x); assert pipe.end('u%d' % n)['code'] == 'pair' and not contacted
    put('4', 'pair', approved=True); word = pipe.end('4')['ok']['token']; put('5', 'models'); assert pipe.end('5')['ok']['models'] == []
    H['update'](key, repo='org/Tiny-1B-4bit', state='READY', runtime='bundled', path=str(t), kind='text', size=1000)
    put('6', 'chat', key=key, messages=[dict(role='user', content='hi')]); assert pipe.end('6')['ok']['text'] == 'whole' and [v['event'].get('text') for v in pipe.lines if v['id'] == '6' and 'event' in v and 'text' in v['event']]
    put('7', 'chat', key=key, messages=[dict(role='user', content='long')]); until(lambda: any(v['id'] == '7' and 'text' in v.get('event', {}) for v in pipe.lines)); put('8', 'chat', key=key, messages=[dict(role='user', content='hi')]); assert pipe.end('8')['code'] == 'busy'
    put('9', 'cancel', what='7'); assert pipe.end('9')['ok']['found'] and pipe.end('7')['ok']['stopped']; put('10', 'status'); assert pipe.end('10')['ok']['loaded'] == key; put('11', 'unload'); pipe.end('11'); assert not e.alive()
    k.take(b'{"v":1,"id":"z","op":"models","op":"models"}\n'); assert pipe.lines[-1]['code'] == 'invalid' and pipe.lines[-1]['id'] is None
    put('12', 'chat', key=key, messages=[dict(role='user', content='hi')]); pipe.end('12'); Permission().allow(False); put('13', 'models'); assert pipe.end('13')['code'] == 'off' and not e.alive(); put('14', 'pair', approved=True); assert pipe.end('14')['code'] == 'off'; Permission().allow(True)
    put('15', 'models'); assert pipe.end('15')['code'] == 'pair'; put('16', 'pair', approved=True); pipe.end('16'); put('17', 'chat', key=key, messages=[dict(role='user', content='hi')]); pipe.end('17'); assert e.alive()
    k.serve(io.BytesIO(b'x' * (L['MOST'] + 10))); assert pipe.lines[-1]['error'] == 'The request is too long.' and not e.alive()
    ok('hello, permission, answers in pieces, one at a time, Cancel, a refusal in DENBOX AI that counts at once, and an end that leaves nothing loaded')

    # ---------- the program itself ----------
    env = {'PATH': '/usr/bin:/bin', 'HOME': str(t), 'DENBOX_NO_KEYCHAIN': '1'}
    r = subprocess.run([sys.executable, '-I', str(here / 'assistantlink.py')], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env, timeout=30); assert r.returncode == 2 and json.loads(r.stdout)['code'] == 'parent'
    # A running program that calls itself PerfLimiter in its signature is let in, and another one is not
    import shutil, tempfile
    with tempfile.TemporaryDirectory() as t:
        # Built here: a copy of a program of macOS signed again is not started by every macOS (arm64e)
        made = os.path.join(t, 'made'); subprocess.run(['/usr/bin/clang', '-arch', 'arm64', '-x', 'c', '-o', made, '-'], input=b'#include <unistd.h>\nint main(void) { sleep(30); return 0; }', check=True, capture_output=True)
        for name, good in (('com.perflimiter.app', True), ('com.perflimiter.app.other', False), ('com.example.app', False)):
            f = os.path.join(t, 'program'); pathlib.Path(f).unlink(missing_ok=True); shutil.copy(made, f); subprocess.run(['/usr/bin/codesign', '-f', '-s', '-', '-i', name, f], check=True, capture_output=True)
            p = subprocess.Popen([f]); told = lambda: [p.poll()] + [subprocess.run(['/usr/bin/codesign', *x, str(p.pid)], capture_output=True, text=True).stderr[:300] for x in (['--verify'], ['-dv'])]
            try: assert (runpy.run_path(str(here / 'assistantlink.py'))['parent'](p.pid) == '') is good, (name, told())
            finally: p.kill(); p.wait()
    run = "import runpy,sys; sys.exit(runpy.run_path(%r)['main'](check=None, version='t'))" % str(here / 'assistantlink.py')
    r = subprocess.run([sys.executable, '-I', '-c', run], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env, timeout=30); assert r.returncode == 3 and json.loads(r.stdout)['code'] == 'setup' and 'Open DENBOX AI once' in r.stdout
    os.symlink(sys.prefix, 'denbox-runtime'); os.symlink(here / 'models.py', 'models.py')
    p = subprocess.Popen([sys.executable, '-I', '-c', run], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env); p.stdin.write(json.dumps(dict(v=1, id='1', op='hello', app='P', version='1', protocols=[1])) + '\n'); p.stdin.flush(); assert json.loads(p.stdout.readline())['ok']['version'] == 't'
    r = subprocess.run([sys.executable, '-I', '-c', run], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env, timeout=30); assert r.returncode == 4 and json.loads(r.stdout)['code'] == 'busy'
    p.stdin.close(); assert p.wait(10) == 0; p.stdout.close()
    ok('only PerfLimiter starts it, only for a DENBOX AI that is set up, one at a time, and it ends with the pipe')
    os.chdir(home)

W = runpy.run_path(str(here / 'assistantworker.py'), run_name='worker'); s = W['Said'](); out = [s.add(p) for p in ('<think>', 'secret', '</think>', '\n\nHi <', '|im', '_end|>')] + [s.add('', last=True)]; assert ''.join(out) == 'Hi ' and 'secret' not in ''.join(out)
s = W['Said'](); assert ''.join([s.add(p) for p in ('a <', ' b', '<|im_en')] + [s.add('', last=True)]) == 'a < b<|im_en'
ok('the reasoning of a model and its end marks are not shown')
print('PASS the link for the assistant of PerfLimiter')
