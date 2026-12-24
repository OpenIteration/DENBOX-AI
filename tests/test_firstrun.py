"""The first start (docs/ONBOARDING.md): what is suggested for which purpose and Mac, that nothing is asked or downloaded before a press,
and the way from the download to the first answer. The app's own functions run against made-up models and a stand-in for Hugging Face."""
import ast, contextlib, hashlib, importlib.util, io, json, os, pathlib, re, shutil, sqlite3, subprocess, sys, tempfile, threading, types

P = pathlib.Path; here = P.cwd(); os.environ['DENBOX_NO_KEYCHAIN'] = '1'; sys.dont_write_bytecode = True
import runpy
F = runpy.run_path('firstrun.py'); M = runpy.run_path('models.py'); GB = 2 ** 30

# ---------- what is suggested ----------
NONE = lambda name, kind: None
def ask(memory, free=500, room=None, proof=NONE): return {p['id']: p for p in F['choices'](M['RECOMMENDED'], memory, (room or memory * .8) * GB, free * GB, proof)}
assert list(ask(48)) == ['everyday', 'documents', 'coding', 'own'] and [p['label'] for p in ask(48).values()] == ['Everyday questions', 'My documents', 'Coding', 'I have a model already']
tiers = lambda memory, **k: {i: p['options'][0]['tier'] for i, p in ask(memory, **k).items() if p['options']}
assert tiers(48) == tiers(24) == dict(everyday='compact', documents='balanced', coding='compact'), tiers(48)
assert tiers(16) == dict(everyday='compact', documents='compact', coding='compact') and tiers(8) == dict(everyday='small', documents='small', coding='small')
assert tiers(48, room=4)['everyday'] == 'small'                                          # a lower limit from PerfLimiter counts, not only the size of the Mac
assert tiers(48, free=4)['documents'] == 'small' and tiers(48, free=5.5)['documents'] == 'compact'   # what does not fit on the disk is not suggested first
for memory in (8, 16, 24, 48, 128):
    for i, p in ask(memory).items():
        if i == 'own': assert p['options'] == []; continue
        assert len(p['options']) >= 2, 'at least one alternative'
        for o in p['options']:
            assert o['why'] and '%d GB of memory' % memory in o['memory'] and '%.1f GB' % o['need'] in o['memory'] and 'estimate' in o['memory'], o
            assert o['tested'].startswith('No passed test yet') and 'on your Mac' in o['tested'], o['tested']
            assert o['about'] > 9e8 and o['repo'] in [m['repo'] for m in M['RECOMMENDED']]
        assert len({o['why'] for o in p['options']}) == len(p['options'])
over = next(o for o in ask(8)['documents']['options'] if o['tier'] == 'balanced'); assert over['doubt'] and '24 GB' in over['doubt'] and not ask(8)['documents']['options'][0]['doubt']
assert 'does not fit' in ask(48, free=1)['everyday']['options'][0]['doubt'] and ask(48, free=1)['everyday']['options'][0]['short'] > 0
c = {o['tier']: o['why'] for o in ask(48)['coding']['options']}; assert 'reads pictures' in c['compact'] and all('only if it passes the tool test' in c[t] and 'not done a coding task in our tests' in c[t] for t in c)   # agent.py, fit()
# What our own test showed about a recommended model is not promised here the other way round
for r in json.loads(P('tested.json').read_text())['rows']:
    if r['probe'].startswith('controls') and not r['ok'] and (f := F['FACTS'].get('mlx-community/' + r['name'])): assert 'failed our test for tasks in Mac apps and on the web' in f['why']['coding'] and 'unless it passes on this Mac' in f['why']['coding'], r['name']
assert {m['repo'] for m in M['RECOMMENDED']} == set(F['FACTS']), 'every recommended model needs its size and its reasons'
# The figures are the estimate the app itself makes from the published config, not a guess: the same as on the page, before a download and before an answer
eyes = dict(patch_size=16, spatial_merge_size=2, hidden_size=1024, num_heads=16)
for repo, layers in (('mlx-community/Qwen3-VL-4B-Instruct-4bit', 36), ('mlx-community/Qwen3-8B-4bit', 36), ('mlx-community/Qwen3-1.7B-4bit', 28)):
    f = F['FACTS'][repo]; assert abs(M['estimate'](dict(size=f['about']), dict(num_hidden_layers=layers, num_key_value_heads=8, head_dim=128, torch_dtype='bfloat16', **(dict(vision_config=eyes) if f['kind'] == 'vision' else {}))) - f['need']) <= .1, repo
print('ok   for each purpose: a model that suits the memory and the disk of this Mac, the reason, and an alternative')

# ---------- what is said about tests ----------
row = lambda **k: dict(dict(revision='commit x', runtime='bundled', version='mlx 1', config=dict(kind='vision'), probe='text-2', ok=True, name='Qwen3-VL-4B-Instruct-4bit', mac='Apple M9, 16 GB, macOS 30.1', date='2026-12-01'), **k)
say = lambda *rows, version='mlx 1': F['proof'](list(rows), 'Qwen3-VL-4B-Instruct-4bit', version, 'text-2')
assert say(row()) == dict(ok=True, mac='Apple M9, 16 GB, macOS 30.1', date='2026-12-01') and say(row(ok=False))['ok'] is False
for other in (row(name='Qwen3-VL-4B-Instruct-8bit'), row(name='Qwen3-VL-4B-Instruct-4bit (GGUF)'), row(version='mlx 0'), row(probe='text-1'), row(probe='tools-1'), row(runtime='llama')): assert say(other) is None, other
assert say(row(), version=None) is None and say() is None
t = ask(16, proof=lambda n, k: dict(ok=True, mac='Apple M9, 16 GB', date='2026-12-01'))['everyday']['options'][0]['tested']; assert t.startswith('Passed our text test on another Mac (Apple M9, 16 GB, 2026-12-01)') and 'on your Mac' in t, t
t = ask(16, proof=lambda n, k: dict(ok=False, mac='Apple M9, 16 GB', date='2026-12-01'))['everyday']['options'][0]['tested']; assert t.startswith('Failed our text test'), t
shipped = json.loads(P('tested.json').read_text())['rows']; known = [m['repo'].split('/')[-1] for m in M['RECOMMENDED'] if any(r['ok'] and r['name'] == m['repo'].split('/')[-1] for r in shipped)]
print('ok   a passed test is claimed only for exactly this model, engine version and test (tested.json now: %d of %d)' % (len(known), len(M['RECOMMENDED'])))

# ---------- the app's own functions ----------
SHA = 'd' * 40; REPO = 'mlx-community/Qwen3-1.7B-4bit'; KEY = REPO.replace('/', '__') + '@' + SHA[:12]
head = json.dumps({'t': {'dtype': 'U8', 'shape': [4096], 'data_offsets': [0, 4096]}}).encode()
FILES = {'config.json': json.dumps(dict(model_type='made_up', num_hidden_layers=2, num_key_value_heads=2, head_dim=8)).encode(), 'tokenizer.json': json.dumps({'version': '1.0', 'model': {'vocab': {'a': 0}}}).encode(), 'model.safetensors': len(head).to_bytes(8, 'little') + head + bytes(4096)}
CHECK = '''import json, pathlib, sys
if sys.argv[1] == 'supported': print(json.dumps(dict(lm=['made_up'], vlm=[]))); sys.exit()
bad = pathlib.Path('load-fails').exists()
if bad: print(json.dumps(dict(ok=False, error='MemoryError: made up'))); sys.exit()   # it cannot be loaded: no test has a result of its own
for what in sys.argv[2].split(','):
    if what == 'picture': continue   # a model for text only
    with open('tests-run', 'a') as f: f.write(what + '\\n')
    print(json.dumps(dict(what=what, ok=True, load_s=1, tokens_per_s=9.0, peak_gb=1.0, kind='text')), flush=True)'''
src = (here / 'studio.py').read_text(); tree = ast.parse(src)
code = compile(ast.Module([n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ('supported', 'probe', 'trial', 'smoke', 'abilities', 'modelhub', 'begun')], []), 'studio.py', 'exec')


class App:
    """The Models part of the app on a data folder of its own. Threads run at once; every request to Hugging Face is written down."""
    def __init__(self, at):
        os.chdir(at); s = importlib.util.spec_from_file_location('m', 'models.py'); self.hub = hub = importlib.util.module_from_spec(s); s.loader.exec_module(hub); hub._get = self.get; hub.recover()
        self.asked, self.sent, self.down, self.size = [], [], False, None
        class Thread:
            def __init__(s, target=None, args=(), daemon=None): s.start = lambda: target(*args)
        ns = types.SimpleNamespace; self.prefs = {}
        self.g = dict(hub=hub, admit=lambda *a: None, firstrun=ns(**F), RUNTIME=sys.executable, json=json, subprocess=subprocess, fcntl=__import__('fcntl'), shutil=shutil, pathlib=pathlib, os=os, re=re, time=__import__('time'), threading=ns(Thread=Thread, Timer=threading.Timer), shownroute=lambda: None, checking={}, measuring={}, bench=ns(BenchError=type('BenchError', (ValueError,), {})), warm=None, Trouble=RuntimeError, machine_info={}, downloads={}, download_gate=threading.Lock(), suggested=[], _supported={}, doctorlast=[None, None],
                      TEST_FOLDERS=True, testpick=lambda: self.pick, job=None, quitting=threading.Event(), hubvault=ns(get=lambda n: None), servertoken=lambda k: '', send=self.sent.append, AppHelper=ns(callAfter=lambda f, *a: f(*a)), onmain=lambda f: f(), cool=lambda: None,
                      health=ns(record=lambda *a: None, sysctl=lambda n: 'made-up chip'), link=ns(mb=lambda: None), store=ns(prefs=self.prefs, diskfull=M_store['diskfull'], FULL=M_store['Store'].FULL)); self.pick = None; exec(code, self.g)
    def get(self, url, token=None, timeout=20, headers=None):
        self.asked.append(url)
        if self.down: raise self.hub.HubError('No connection to Hugging Face. Check your internet connection and try again.')
        if '/api/models/' in url: body = json.dumps(dict(id=REPO, sha=SHA, siblings=[dict(rfilename=n, size=self.size if self.size and n.startswith('model') else len(b), lfs=dict(sha256=hashlib.sha256(b).hexdigest())) for n, b in FILES.items()], cardData=dict(license='mit'), config=dict(model_type='made_up'))).encode()
        else: body = FILES[url.split('/resolve/%s/' % SHA)[1]]
        r = io.BytesIO(body); r.status = 200; r.headers = {}; return r
    def do(self, op, **args):
        self.sent.clear(); self.g['modelhub'](dict(args, op=op, id=1)); return next((v['dev'].get('ok', v['dev'].get('error')) for v in self.sent if 'dev' in v), None)
    states = property(lambda s: [v['modelProgress']['state'] for v in s.sent if 'modelProgress' in v])


M_store = runpy.run_path('store.py')
@contextlib.contextmanager
def folder():
    with tempfile.TemporaryDirectory() as t:
        t = P(t).resolve()
        for f in ('models.py', 'backends.py', 'servers.py', 'tested.py', 'llamacpp.py', 'doctor.py'): shutil.copy(here / f, t)
        os.chdir(t); P('tested.json').write_text('{"rows": []}'); P('modelcheck.py').write_text(CHECK)
        for n in ('mlx', 'mlx-lm', 'transformers'): d = P(M['TESTED']['SITE'], n.replace('-', '_') + '-1.0.dist-info'); d.mkdir(parents=True); (d / 'METADATA').write_text('Metadata-Version: 2.1\nName: %s\nVersion: 1.0\n' % n)
        try: yield t
        finally: os.chdir(here)


with folder() as t:
    a = App(t); v = a.do('firstrun'); assert not a.asked and [p['id'] for p in v['purposes']] == ['everyday', 'documents', 'coding', 'own'] and v['available'] > 0 and v['first'] is None and v['active'] is None, v
    a.do('list'); assert not a.asked and not P('models').exists()
    print('ok   the first screen asks nobody and writes nothing')

    a.down = True; e = a.do('download', repo=REPO, about=1e9, first=True); assert 'No connection' in e and not a.do('list')['first'] and not a.g['downloads']; a.down = False
    a.size = int(2e9); v = a.do('download', repo=REPO, about=1e9, first=True); assert list(v) == ['larger'] and v['larger'] > 2e9 - 1 and not P('models').exists() and not a.g['downloads'], v   # more than was said: asked again with the real size
    a.size = None; a.asked.clear(); v = a.do('download', repo=REPO, about=1e9, first=True); assert v['key'] == KEY and all(u.startswith('https://huggingface.co/') and REPO in u for u in a.asked), v
    assert a.states[-1] == 'READY' and [s for s in a.states if s in ('VERIFYING', 'INSTALLED', 'LOADING')] == ['VERIFYING', 'INSTALLED', 'LOADING'], a.states
    assert P('tests-run').read_text().split() == ['text', 'structured', 'tools', 'controls']
    assert a.hub.active()['key'] == KEY and a.do('list')['first'] is None
    print('ok   one press: asked, downloaded, checked, tested and, as nothing was chosen, used; a larger download than announced is asked about first')

with folder() as t:
    a = App(t); P('load-fails').touch(); a.do('download', repo=REPO, about=1e9, first=True); f = a.do('list')['first']; assert f['key'] == KEY and f['state'] == 'FAILED' and 'made up' in f['error'] and a.hub.active() is None, f
    a = App(t); f = a.do('list')['first']; assert f['state'] == 'FAILED'   # also after a restart
    P('load-fails').unlink(); a.do('check', key=KEY); assert a.hub.active()['key'] == KEY and a.do('list')['first'] is None and len(a.asked) == 0
    print('ok   a model that could not be loaded can be tested again, without a new download, and is used then')

with folder() as t:   # stopped half way, quit, opened again
    a = App(t); Download = a.hub.Download; real = Download._verify; Download._verify = lambda s, f: s.pause(); a.do('download', repo=REPO, about=1e9, first=True); f = a.do('list')['first']; assert f['state'] == 'PAUSED' and a.hub.active() is None, f
    a = App(t); f = a.do('list')['first']; assert f['state'] == 'PAUSED' and f['size'] and not a.asked; a.do('resume', key=KEY); assert a.hub.active()['key'] == KEY
    a.hub.update(KEY, first=True); a.hub.recover()
with folder() as t:   # the choice of a person is never replaced
    a = App(t); a.hub.update('import:' + 'e' * 12, path=str(t), runtime='bundled', kind='text', state='READY', repo='local/Mine', size=1, imported=True); a.hub.set_active('import:' + 'e' * 12)
    a.do('download', repo=REPO, about=1e9, first=True); assert a.hub.registry()[KEY]['state'] == 'READY' and a.hub.active()['repo'] == 'local/Mine'
    # A model chosen for a project or a kind of task still answers there, also when the first model becomes the usual one by itself.
    db = sqlite3.connect(':memory:'); db.executescript("create table rooms(id integer,project text,assistant text,trashed integer);create table turns(id integer,room integer,active integer,attached text,pick text);create table assistants(id integer,docs text);insert into rooms values(1,'Boat',null,0),(2,'',null,0)")
    r = runpy.run_path(str(here / 'routing.py'))['Routes'](db, a.hub); r.set('Boat', 'chat', 'import:' + 'e' * 12); P('active-model.json').unlink(); a.hub.update(KEY, first=True); a.do('check', key=KEY); assert a.hub.active()['key'] == KEY
    assert [r.decide(i, 'chat', a.hub.active(), anyway=True)['model']['repo'] for i in (1, 2)] == ['local/Mine', REPO]
    P('active-model.json').write_text('{damaged'); a.hub.update(KEY, first=True); a.do('check', key=KEY); assert a.hub.active() is None and a.hub.trouble()   # there was a choice: it is not known which
    P('active-model.json').write_text('{"runtime": "none", "key": null}'); a.do('check', key=KEY); assert a.hub.active() is None   # an ordinary test chooses nothing
with folder() as t:   # and an ordinary download from Preferences, Models chooses nothing either
    a = App(t); a.do('download', repo=REPO, commit=SHA); assert a.hub.registry()[KEY]['state'] == 'READY' and a.hub.active() is None and a.do('list')['first'] is None
print('ok   it goes on after a restart; a model that was chosen by hand is never replaced, and other downloads choose nothing')

with folder() as t:   # without internet: a folder on this Mac
    mine = t / 'My model'; mine.mkdir()
    for n, b in FILES.items(): (mine / n).write_bytes(b)
    a = App(t); a.down = True; assert a.do('import', first=True)['active'] is None and not a.sent[1:]   # nothing picked
    a.pick = str(mine); v = a.do('import', first=True); assert not a.asked and v.get('active'), v; assert v['active']['repo'] == 'local/My-model' and v['first'] is None and (mine / 'model.safetensors').exists(), v
    a.pick = str(t / 'nothing'); P('nothing').mkdir(); v = a.do('import', first=True); assert v['doctor']['verdict'] == 'blocked' and v['active']['repo'] == 'local/My-model'
    print('ok   a model folder on this Mac is checked, tested and used without a single request')

with folder() as t:   # a disk that is nearly full
    a = App(t); real = a.hub.shutil.disk_usage; low = [False]; usage = types.SimpleNamespace(**{k: getattr(shutil, k) for k in dir(shutil) if not k.startswith('__')}); usage.disk_usage = lambda p: types.SimpleNamespace(free=2 ** 30 - 1 if low[0] else 9 * GB); a.hub.shutil = usage; a.g['shutil'] = usage
    get = a.hub._get
    def filling(url, *x, **k):
        if url.endswith('model.safetensors'): low[0] = True; __import__('time').sleep(.5)   # something else fills the disk while the model arrives
        return get(url, *x, **k)
    a.hub._get = filling; a.do('download', repo=REPO, about=1e9, first=True); f = a.do('list')['first']; assert f['state'] == 'FAILED' and 'almost full' in f['error'] and 'progress is kept' in f['error'], f
    low[0] = False; a.hub._get = get; a.do('resume', key=KEY); assert a.hub.active()['key'] == KEY
    a.hub.shutil = shutil
    a = App(t); a.hub.shutil = usage; low[0] = True; a.hub.discard; shutil.rmtree('models'); P('active-model.json').unlink(); a.do('download', repo=REPO, about=1e9, first=True); f = a.do('list')['first']; assert f['state'] == 'FAILED' and 'Not enough free disk space' in f['error'] and f['repo'] and f['commit'], f   # so that Try again works
    update = a.hub.update
    def full(*x, **k): raise OSError(28, 'No space left on device')
    a.hub.update = full; e = a.do('download', repo=REPO, about=1e9, first=True); assert e == M_store['Store'].FULL and not a.g['downloads'], e; a.hub.update = update
    print('ok   the download stops before it takes the last room, which chats and typed text need, and goes on when there is room')

# ---------- a question while the model is on its way, and typed text on a full disk ----------
sys.path.insert(0, str(here / '.engineering/tests/composer')); import rig
with tempfile.TemporaryDirectory() as t:
    app = rig.App(t); b = app.backend; b.model = None; b.ns['begun'] = lambda: True; app.type('What is a tide?'); app.send(); app.wait(1000)
    said = app.notices(); assert app.composer()['text'] == 'What is a tide?' and len(said) == 1 and 'stays in the message box' in said[0] and '[Preferences opened]' not in said, said
    b.ns['begun'] = lambda: False; app.send(); app.wait(1000); assert app.composer()['text'] == 'What is a tide?' and 'Choose an AI model first' in app.notices()[0]
    # A full disk: the text stays in the box, quitting asks first and says why, and with room again it is saved.
    app.type('Saved before'); app.wait(600); room = app.js('current'); real = b.store.db; texts = []
    class Full:
        def __getattr__(s, n): return getattr(real, n)
        def execute(s, q, *a):
            if q.startswith('update rooms set draft'): raise sqlite3.OperationalError('database or disk is full')
            return real.execute(q, *a)
    Alert = b.ns['A'].NSAlert; Alert.setInformativeText_ = lambda s, v: texts.append(v); b.store.db = b.ns['db'] = Full(); app.type('Typed on a full disk'); app.wait(600)
    assert app.composer()['text'] == 'Typed on a full disk' and 'disk is full' in app.notices()[-1] and app.stored(room)['draft'] == 'Saved before'
    b.errors.clear(); b.ns['app'].terminate_(None); assert not b.terminated and b.alerts == 1 and 'disk is full' in texts[0] and 'typed' in texts[0], texts
    b.errors.clear(); b.store.db = b.ns['db'] = real; assert app.quit() is True and app.composer()['text'] == 'Typed on a full disk'; app.close()
with tempfile.TemporaryDirectory() as t:   # an answer that failed is asked for again while the next question is typed
    app = rig.App(t); app.type('First'); app.send(); app.backend.answer('Could not finish: made up'); app.pump(); app.type('The next question'); app.wait(600); turn = app.js('rows.at(-1)[0]')
    app.js("post('ask',{q:'First',replace:%d})" % turn); assert app.composer()['text'] == 'The next question'; app.backend.answer(); app.restart(); assert app.composer()['text'] == 'The next question', app.composer(); app.close()
os.chdir(here); print('ok   text typed before the model is there, or on a full disk, stays in the message box and is not lost by quitting')

# ---------- the page ----------
page = (here / 'studio.html').read_text() + ''.join((here / f).read_text() for f in ('hub.js', 'firstrun.js')); assert "'recommend'" not in (here / 'firstrun.js').read_text()
assert "hubState?.active?' You can keep chatting meanwhile.'" in page and page.count('keep chatting') == 1   # never said while no model could answer
assert 'P(\'firstrun.js\')' in (here / 'bundle.py').read_text()
print('PASS the first start: suggestions with reasons, nothing asked before a press, recovery, and typed text that stays')
