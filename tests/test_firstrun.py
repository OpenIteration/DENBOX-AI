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

# ---------- the one button ----------
def mac(memory, free=500, room=None, cores=40, limit=None, system=27): return dict(memory=memory, free=free and free * GB, room=room or memory and memory * .8, cores=cores, limit=limit or memory and memory * .7, system=system)
def one(memory, free=500, reg={}, skip=(), room=None): return F['easy'](M['RECOMMENDED'], mac(memory, free, room), reg, skip)
VL, BIG, SMALL = 'mlx-community/Qwen3-VL-4B-Instruct-4bit', 'mlx-community/Qwen3-8B-4bit', 'mlx-community/Qwen3-1.7B-4bit'; bad = lambda *repos: {r: dict(repo=r, state='FAILED', installed=1.0) for r in repos}
assert [one(m)['repo'] for m in (8, 16, 24, 48, 128)] == [SMALL, VL, VL, VL, VL] and one(48, room=4)['repo'] == SMALL and one(48, free=4)['repo'] == SMALL
import itertools
every = [c for n in range(4) for c in itertools.combinations((VL, BIG, SMALL), n)]
for m, room_, free_, failed, skip in itertools.product((8, 7.99), (None, 2, 4, 6.4, 7.9), (.5, 2, 3.5, 5.5, 500), every, every):   # 8 GB: never the larger ones, whatever is free, failed or skipped
    o = one(m, free_, bad(*failed), skip, room_); assert not o or o['repo'] == SMALL, (m, room_, free_, failed, skip, o)
for m in (8, 16, 48): o = one(m); assert not o['doubt'] and not o['short'] and not o['smaller'] and o['licence'] == 'Apache 2.0' and not re.search(r'mlx|gguf|bit|repo', o['say'], re.I), o
assert one(48, reg=bad(VL))['repo'] == SMALL and one(48, reg=bad(VL))['smaller'] and one(48, reg=bad(SMALL)) is None and one(48, reg=bad(VL, SMALL)) is None and one(48, reg=bad(BIG))['repo'] == VL   # only ever a smaller one than what failed
assert one(48, reg={'x': dict(repo=VL, state='FAILED')})['repo'] == VL                    # a download that broke off says nothing about the model
assert one(48, skip=[VL])['repo'] == SMALL and one(48, free=1)['short'] and 'does not fit on the disk' in one(48, free=1)['doubt']
assert [F['goes_on'](v) for v in (None, dict(state='PAUSED'), dict(state='PAUSED', held=True), dict(state='INSTALLED'), dict(state='INSTALLED', cut=1), dict(state='INSTALLED', cut=2), dict(state='FAILED'), dict(state='DOWNLOADING'))] == ['', 'resume', '', 'check', 'check', '', '', '']

# The choice for a message that nothing can answer: one pure function, as a table. GB of memory, graphics cores, GB free, and what is taken
least = {m['repo']: m['min_gb'] for m in M['RECOMMENDED']}; pick = lambda m, bad=(), facts=F['FACTS']: F['pick'](m, least, bad, facts); took = lambda *a, facts=F['FACTS'], **k: pick(mac(*a, **k), facts=facts)['repo']
TABLE = [(8, 8, 500, SMALL), (8, 10, 6.6, SMALL), (16, 7, 500, SMALL), (16, 8, 500, VL), (16, 10, 500, VL), (24, 10, 500, VL), (24, 16, 500, VL), (32, 10, 500, VL), (32, 38, 500, VL), (48, 16, 500, VL), (48, 40, 500, VL), (64, 40, 500, VL), (128, 40, 500, VL),
         (48, 40, 8.4, SMALL), (48, 40, 8.5, VL), (48, 40, 6.6, SMALL), (48, 40, 6, None), (8, 8, 2, None)]
for memory, cores, free, repo in TABLE: assert took(memory, free, cores=cores) == repo, (memory, cores, free, repo, pick(mac(memory, free, cores=cores)))
assert all(F['FACTS'][r]['ran'] for *_, r in TABLE if r) and not F['FACTS'][BIG]['ran']   # Qwen3 8B never ran for real in our tests, so it does not come by itself
# With a real run of it, at the speed its size lets expect, the rule takes it from 24 GB on, and not on a chip that would be slow: no other change is needed
later = {**F['FACTS'], BIG: dict(F['FACTS'][BIG], ran=109)}
for memory, cores, repo in [(8, 10, SMALL), (16, 10, VL), (16, 40, VL), (24, 10, VL), (24, 16, BIG), (32, 10, VL), (32, 38, BIG), (48, 40, BIG), (64, 40, BIG), (128, 60, BIG)]: assert took(memory, cores=cores, facts=later) == repo, (memory, cores, repo)
for k in ('memory', 'limit', 'room', 'cores', 'free', 'system'): v = pick(dict(mac(64), **{k: None})); assert v['repo'] == SMALL and 'could not be read' in v['because'], k   # not known: the smallest
assert pick({})['repo'] == SMALL and pick({}, [SMALL])['repo'] is None and pick(mac(48, system=13))['why'] == 'system'
assert took(48, limit=8) == SMALL and took(48, room=8) == SMALL and pick(mac(48, room=4))['why'] == 'memory'   # a limit of macOS or PerfLimiter counts, with a fifth to spare
assert pick(mac(48), [VL])['repo'] == SMALL and pick(mac(48), [SMALL])['repo'] is None
v = pick(mac(48, 200 / GB * 1e9)); assert v['because'] == 'chosen for 48 GB of memory, 40 graphics cores and 200 GB of free storage' and pick(mac(48, 2))['lack'] > 4e9 and 'best' not in str(v)
for m in (8, 16, 24, 32, 48, 64, 128):
    for free in (500, 7, 6.2, 5, 4, 2):
        o, p = one(m, free), pick(mac(m, free)); assert not o or o['auto'] == bool(p['repo']) and (not p['repo'] or p['repo'] == o['repo']) and (o['auto'] or o['careful']), (m, free, o, p)   # the button and the message bring the same model
assert one(48, reg=bad(VL))['auto'] and one(None, None)['repo'] == SMALL and one(None, None)['auto']
print('ok   the choice for this Mac: 8 to 128 GB, slow and fast chips, little storage, limits, and what could not be read')
print('ok   the one button: a model for the memory and disk of this Mac, a smaller one after a failed test, and what goes on by itself')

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
code = compile(ast.Module([n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ('supported', 'probe', 'trial', 'smoke', 'abilities', 'modelhub', 'begun', 'offered', 'goon', 'lost', 'received', 'refrain', 'away', 'autostart', 'autoend')], []), 'studio.py', 'exec')


class App:
    """The Models part of the app on a data folder of its own. Threads run at once; every request to Hugging Face is written down."""
    def __init__(self, at):
        os.chdir(at); s = importlib.util.spec_from_file_location('m', 'models.py'); self.hub = hub = importlib.util.module_from_spec(s); s.loader.exec_module(hub); hub._get = self.get; hub.recover()
        self.asked, self.sent, self.down, self.size, self.waited, self.later, self.dear = [], [], False, None, [], [], ''; self.room = True; self.why = None   # why: a question waits, with this said beside it
        class Thread:
            def __init__(s, target=None, args=(), daemon=None): s.start = lambda: target(*args)
        ns = types.SimpleNamespace; self.prefs = {}
        self.g = dict(hub=hub, admit=lambda *a: None, firstrun=ns(**F), RUNTIME=sys.executable, json=json, subprocess=subprocess, fcntl=__import__('fcntl'), shutil=shutil, pathlib=pathlib, os=os, re=re, time=__import__('time'), threading=ns(Thread=Thread, Timer=threading.Timer), shownroute=lambda: None, checking={}, measuring={}, bench=ns(BenchError=type('BenchError', (ValueError,), {})), warm=None, Trouble=RuntimeError, machine_info={}, downloads={}, download_gate=threading.Lock(), suggested=[], _supported={}, doctorlast=[None, None],
                      costly=lambda: self.dear, enough=lambda gb: self.room, TEST_FOLDERS=True, testpick=lambda: self.pick, job=None, boot=dict(safe=False), answerwaiting=lambda: self.waited.append(self.hub.active() and self.hub.active()['key']), quitting=threading.Event(), hubvault=ns(get=lambda n: None), servertoken=lambda k: '', send=self.sent.append, AppHelper=ns(callAfter=lambda f, *a: f(*a), callLater=lambda s, f, *a: self.later.append((s, f, a))), onmain=lambda f: f(), cool=lambda: None,
                      health=ns(record=lambda *a: None, sysctl=lambda n: 'made-up chip'), link=ns(mb=lambda: None), thismac=dict(chip=lambda: dict(cores=40, limit=36.0, system=27)), chip={}, auto=dict(busy=False, lost=False, error='', larger={}, skip=[]),
                      store=ns(waiting=lambda: [(1, 'x')] if self.why is not None else [], waits=lambda r: dict(why=self.why), setting=self.prefs.__setitem__, prefs=self.prefs, diskfull=M_store['diskfull'], FULL=M_store['Store'].FULL)); self.pick = None; exec(code, self.g)
    def get(self, url, token=None, timeout=20, headers=None):
        self.asked.append(url)
        if self.down: raise self.hub.HubError('No connection to Hugging Face. Check your internet connection and try again.', retry=True)
        if '/api/models/' in url: body = json.dumps(dict(id=url.split('/api/models/')[1].split('/revision')[0].split('?')[0], sha=SHA, siblings=[dict(rfilename=n, size=self.size if self.size and n.startswith('model') else len(b), lfs=dict(sha256=hashlib.sha256(b).hexdigest())) for n, b in FILES.items()], cardData=dict(license='mit'), config=dict(model_type='made_up'))).encode()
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
with folder() as t:   # ended in the middle, without Pause: it goes on by itself, also when there is no connection at first
    a = App(t); Download = a.hub.Download; verify = Download._verify; ended = []
    def cut(s, f): ended.append(1); raise SystemExit
    Download._verify = cut
    try: a.do('download', repo=REPO, about=1e9, first=True)
    except SystemExit: pass
    assert ended and a.hub.registry()[KEY]['state'] == 'DOWNLOADING'
    a = App(t); a.down = True; a.sent.clear(); a.g['goon'](); assert a.asked and not a.hub.active() and a.later == [(5, a.g['goon'], (10,))], a.later
    v = [v['modelProgress'] for v in a.sent if 'modelProgress' in v][-1]; assert v['lost'] and v['state'] == 'DOWNLOADING' and v['done'] == v['total'] == sum(map(len, FILES.values())), v
    a.later.clear(); a.g['goon'](60); assert a.later == [(60, a.g['goon'], (60,))]          # less and less often, never less than once a minute
    a.do('pause', key=KEY); a.asked.clear(); a.later.clear(); a.g['goon'](); assert a.states[-1:] == ['PAUSED'] and not a.asked and not a.later and a.do('list')['first']['held']   # pressed: it stays
    a = App(t); a.g['goon'](); assert not a.asked and a.hub.active() is None                                                                    # also after the next start
    a.g['boot']['safe'] = True; a.hub.update(KEY, held=None); a.g['goon'](); assert not a.asked; a.g['boot']['safe'] = False
    a.g['goon'](); assert a.hub.active()['key'] == KEY and a.waited == [KEY, KEY], a.waited                                                      # used, and the waiting question is asked as soon as it is
with folder() as t:   # Pause pressed during the download holds it over a restart; "Go on" ends that
    a = App(t); real = a.hub.Download._file; a.hub.Download._file = lambda s, f: a.do('pause', key=KEY); a.do('download', repo=REPO, about=1e9, first=True); assert a.hub.registry()[KEY]['held'] and a.hub.registry()[KEY]['state'] == 'PAUSED'
    a = App(t); a.g['goon'](); assert not a.asked; a.do('resume', key=KEY); assert a.hub.active()['key'] == KEY and not a.hub.registry()[KEY]['held']
with folder() as t:   # 16 GB in all, 5 GB free: the model is here, and its test answer finds no room
    a = App(t); said = 'Qwen3-1.7B-4bit needs about 6.6 GB of free memory, and 5.0 GB is free now. Close other apps and try again, or choose a smaller model in Preferences, Models.'
    def full(*x): raise RuntimeError(said)
    a.g['admit'] = full; a.room = False; a.do('download', repo=REPO, about=1e9, first=True); f = a.do('list'); v = f['first']; assert (v['state'], v['error'], v['goes']) == ('INSTALLED', said, True) and not a.hub.active() and a.later[-1][0] == 60, (v, a.later)
    assert not f['easy'], f['easy']   # nothing is smaller than this one
    n = len(a.later); a.sent.clear(); a.g['goon'](); assert not a.sent and len(a.later) == n + 1 and not P('tests-run').exists()   # still no room: nothing is started, and nothing flickers
    a.hub.update(KEY, repo=VL); assert a.do('list')['easy']['repo'] == SMALL; a.hub.update(KEY, repo=REPO)   # the larger one has a smaller one beside it
    a.g['admit'] = lambda *x: None; a.room = True; a.g['goon'](); assert a.hub.active()['key'] == KEY and not a.do('list')['first']   # an app was closed: it goes on by itself
with folder() as t:   # between the press and the first byte the record has no state yet
    a = App(t); a.hub.update(KEY, first=True, repo=REPO); assert a.do('list')['first']['repo'] == REPO
with folder() as t:   # a phone's hotspot or Low Data Mode: what goes on by itself waits for another network, a press decides otherwise
    a = App(t); Download = a.hub.Download; real = Download._file
    def drop(s, f): a.dear = 'Through a phone.'; assert s.dear(); s.pause()   # as _file does after a lost connection (test_transfer.py)
    Download._file = drop; a.do('download', repo=REPO, about=1e9, first=True); Download._file = real; a.g['goon']()   # in the app it is called on the main thread, a moment later
    v = [v['modelProgress'] for v in a.sent if 'modelProgress' in v][-1]; assert (v['state'], v['dear']) == ('PAUSED', 'Through a phone.') and a.later[-1][0] == 60 and not a.hub.registry()[KEY].get('held'), (v, a.later)
    f = a.do('list')['first']; assert f['dear'] and not f['goes']; a.asked.clear(); a = App(t); a.dear = 'Through a phone.'; a.g['goon'](); assert not a.asked and a.do('list')['dear']
    a.dear = ''; assert a.do('list')['first']['goes']; a.g['goon'](); assert a.hub.active()['key'] == KEY   # another network: it goes on by itself
with folder() as t:
    a = App(t); a.dear = 'Through a phone.'; seen = []; real = a.hub.Download.run; a.hub.Download.run = lambda s: (seen.append(s.dear), real(s)); a.do('download', repo=REPO, about=1e9, first=True); assert seen == [None] and a.hub.active()['key'] == KEY   # pressed there: that is what was wanted
with folder() as t:   # a test answer that was cut off is tried again; a model that does not fit is refused before the download, and a smaller one is offered
    a = App(t); a.do('download', repo=REPO, about=1e9, first=True); P('active-model.json').unlink(); a.hub.update(KEY, first=True, state='LOADING', cut=None); a = App(t); a.g['goon'](); assert a.hub.active()['key'] == KEY and not a.asked
    P('active-model.json').unlink(); a.hub.update(KEY, first=True, state='LOADING', cut=1); a = App(t); a.g['goon'](); assert not a.hub.active() and a.do('list')['first']['state'] == 'INSTALLED'   # ended twice during the load: not a third time by itself
    a.do('check', key=KEY); assert a.hub.active()['key'] == KEY and not a.hub.registry()[KEY].get('cut')
    a.hub.compatibility = lambda *x: ('incompatible', ['Needs about 99.0 GB.'], 'text'); a.hub.RECOMMENDED = [dict(m) for m in a.hub.RECOMMENDED]; v = a.do('download', repo=VL, about=9e9, first=True, skip=[]); assert v['refused'] == 'Needs about 99.0 GB.' and v['easy']['repo'] != VL, v
    assert isinstance(a.do('download', repo=VL), str)
with folder() as t:   # the chosen model is gone: the button brings one that is used. A choice that broke later is left alone (below)
    a = App(t); P('active-model.json').write_text(json.dumps(dict(runtime='bundled', key='gone@' + 'a' * 12, path='models/gone', kind='text'))); why = a.hub.trouble(); v = a.do('list'); assert 'no longer on this Mac' in why and v['trouble'] == why and v['easy'] and not v['bare']
    a.do('download', repo=REPO, about=1e9, first=True); assert a.hub.active() and a.hub.active()['key'] == KEY
with folder() as t:   # the chosen model itself was removed and is downloaded again: it does not answer before its new test has passed
    a = App(t); a.do('download', repo=REPO, about=1e9, first=True); shutil.rmtree(P('models') / KEY); assert not a.hub.active() and a.hub.chosen() == KEY; a.waited.clear(); a.size = None
    trial, seen = a.g['trial'], []; a.g['trial'] = lambda key: seen.append((a.hub.registry()[KEY]['state'], a.hub.active())) or trial(key)
    a.do('download', repo=REPO, about=1e9, first=True); assert seen and all(v[1] is None for v in seen) and a.hub.active()['key'] == KEY and a.waited, seen
print('ok   what was begun goes on after a lost connection and a restart, unless Pause was pressed')
# ---------- a message without a model starts the download ----------
def fresh(t, memory=8):
    a = App(t); a.hub.memory_gb = lambda: memory; a.go = a.g['autostart']; a.asks = lambda: len([u for u in a.asked if '/api/models/' in u]); a.auto = lambda: a.do('list')['auto']; a.off = lambda: a.prefs.get('auto.off') == '1'; return a
with folder() as t:   # nothing before a message; one message brings one download, and the model is used
    a = fresh(t); a.go(); a.go(); assert not a.asked and a.auto() == dict(why='', lost=False, busy=False, error=''); e = a.do('list')['easy']; assert e['auto'] and e['repo'] == SMALL
    a.why = ''; Thread = a.g['threading'].Thread; held = []; a.g['threading'].Thread = type('T', (), dict(__init__=lambda s, target=None, args=(), daemon=None: setattr(s, 'start', lambda: held.append((target, args)))))
    a.go(); a.go(); assert len(held) == 1 and a.g['auto']['busy'] and not a.asked   # two messages quickly after each other: one download
    a.g['threading'].Thread = Thread; held[0][0](*held[0][1]); assert a.hub.active()['key'] == KEY and a.waited and a.asks() == 1 and not a.g['auto']['busy'] and a.prefs['setup.done'] == '1'
    a.go(); assert a.asks() == 1 and a.do('list')['auto'] is None   # a model answers now
with folder() as t:   # what is said below the question: which model, and why this one
    a = fresh(t); a.why = ''; real = a.hub.Download.run; a.hub.Download.run = lambda s: None; a.go(); f = a.do('list')['first']; assert f['repo'] == SMALL and re.fullmatch(r'chosen for 8 GB of memory, 40 graphics cores and \d+ GB of free storage', f['because']) and f['size'], f
    a.g['downloads'].clear(); a.go(); assert a.asks() == 1; a.hub.Download.run = real
with folder() as t:   # no internet: it says so, tries again, and begins when the connection is back
    a = fresh(t); a.why = ''; a.down = True; a.go(); assert a.auto()['lost'] and not a.auto()['why'] and not a.do('list')['first']; a.go(); a.down = False; a.go(); assert a.hub.active()['key'] == KEY
with folder() as t:   # unless it is canceled meanwhile; a restart changes nothing about that, a press does
    a = fresh(t); a.why = ''; a.down = True; a.go(); a.do('autooff'); a.down = False; n = len(a.asked); a.go(); assert a.off() and len(a.asked) == n and a.auto() == dict(why='off', lost=False, busy=False, error='')
    kept = a.prefs; a = fresh(t); a.prefs.update(kept); a.why = ''; a.go(); a.g['goon'](); assert not a.asked and a.auto()['why'] == 'off'
    a.do('download', repo=SMALL, about=1e9, first=True); assert a.hub.active()['key'] == KEY and not a.off()
with folder() as t:   # canceled, then pressed: from the first moment it is the model of the first start again
    a = fresh(t); a.hub.update(KEY, state='CANCELED', repo=SMALL); a.hub.Download.run = lambda s: None; a.do('download', repo=SMALL, about=1e9, first=True); assert a.do('list')['first']['key'] == KEY
for at in (0, .5, .99):   # canceled at the start, in the middle, near the end: the question stays, and nothing begins again for it or the next one
    with folder() as t:
        a = fresh(t); a.why = ''; D = a.hub.Download; real = D._file
        def cut(s, f):
            if f['name'] != 'model.safetensors' and at: return real(s, f)
            if at: p = s.stage / f['name']; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(FILES[f['name']][:int(4170 * at)])
            a.g['modelhub'](dict(op='cancel', key=s.key)); return real(s, f)
        D._file = cut; a.go(); D._file = real; assert a.off() and not a.do('list')['first'] and not (a.hub.STAGING / KEY).exists(), (at, a.hub.registry()); n = len(a.asked); a.go(); a.go(); a.why = ''; a.go(); a.g['goon'](); assert len(a.asked) == n and not a.hub.active() and a.auto()['why'] == 'off', at
with folder() as t:   # paused: it stays so, also after a restart and another message
    a = fresh(t); a.why = ''; D = a.hub.Download; real = D._file; D._file = lambda s, f: (a.g['modelhub'](dict(op='pause', key=s.key)), real(s, f))[1]; a.go(); D._file = real; assert a.hub.registry()[KEY]['held']
    a = fresh(t); a.why = ''; a.go(); a.g['goon'](); assert not a.asked and a.do('list')['first']['state'] == 'PAUSED'; a.do('resume', key=KEY); assert a.hub.active()['key'] == KEY
with folder() as t:   # ended in the middle: the next start goes on, and only once
    a = fresh(t); a.why = ''; a.hub.Download.run = lambda s: None; a.go(); a = fresh(t); a.why = ''; assert a.do('list')['first']; a.hub.update(KEY, state='PAUSED'); a.g['goon'](); a.go(); assert a.hub.active()['key'] == KEY and a.asks() == 1
with folder() as t:   # the test answer fails: the reason stands there, and nothing else begins
    a = fresh(t); a.why = ''; P('load-fails').touch(); a.go(); n = len(a.asked); a.go(); assert a.do('list')['first']['state'] == 'FAILED' and not a.hub.active() and len(a.asked) == n
def never(why, set, memory=8):
    with folder() as t:
        a = fresh(t, memory); a.why = ''; set(a); a.go(); a.go(); v = a.auto(); assert not a.asked and v['why'] == why and not a.hub.active(), (why, v, a.asked)
have = lambda state: lambda a: a.hub.update('import:' + 'e' * 12, path=str(P('.').resolve()), runtime='bundled', kind='text', state=state, repo='local/Mine', size=1, imported=True)
record = lambda **k: lambda a: P('active-model.json').write_text(json.dumps(k))
never('have', have('READY')); never('have', have('INSTALLED')); never('dear', lambda a: setattr(a, 'dear', 'Through a phone.')); never('safe', lambda a: a.g['boot'].update(safe=True))
never('room', lambda a: a.g.update(shutil=types.SimpleNamespace(disk_usage=lambda p: types.SimpleNamespace(free=5e9)))); never('room', lambda a: a.g['chip'].update(cores=40, limit=3.0, system=27))
never('away', record(runtime='bundled', key='gone@' + 'a' * 12, path='/Volumes/Not there/Model', kind='text')); never('away', record(runtime='ollama')); never('away', lambda a: P('active-model.json').write_text('{damaged'))
with folder() as t:   # a model whose folder was deleted is no reason to wait
    a = fresh(t); a.why = ''; record(runtime='bundled', key='gone@' + 'a' * 12, path='models/gone', kind='text')(a); a.go(); assert a.hub.active()['key'] == KEY
with folder() as t:   # another download runs; a reason stands beside the question already; a cloud model is chosen
    a = fresh(t); a.why = ''; a.g['downloads']['other@' + 'a' * 12] = None; a.go(); assert not a.asked; a.g['downloads'].clear(); a.why = 'It does not run inside DENBOX AI.'; a.go(); assert not a.asked
    a.why = ''; a.hub.set_active(cloud=dict(model='a/b', provider='Hugging Face Inference Providers')); a.go(); assert not a.asked and a.hub.active()
with folder() as t:   # much larger than was said: it waits for a press, with the real size
    a = fresh(t); a.why = ''; a.size = int(2e9); a.go(); v = a.do('list'); assert v['auto']['why'] == 'larger' and v['easy']['about'] > 2e9 - 1 and not a.g['downloads']; n = a.asks(); a.go(); assert a.asks() == n
with folder() as t:   # it cannot be used here after all: the next smaller one is taken
    a = fresh(t, 48); a.why = ''; real = a.hub.compatibility; a.hub.compatibility = lambda i, *x: ('incompatible', ['No.'], 'text') if i['repo'] == VL else real(i, *x); a.go(); a.go(); assert a.hub.active()['repo'] == SMALL and [r for r in (VL, SMALL) if any(r in u for u in a.asked)] == [VL, SMALL]
print('ok   a message without a model brings the model for this Mac, once; canceled, paused, another network, another model and a full disk are respected')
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
    app = rig.App(t); b = app.backend; b.model = None; room = app.js('current'); waiting = lambda: app.js('waits&&waits.q'); jobs = b.jobs
    app.type('What is a tide?'); app.send(); app.wait(1000); assert waiting() == 'What is a tide?' and app.composer()['text'] == '' and not app.notices() and not app.turns(room) and not jobs, app.composer()
    app.type('And a wave?'); app.send(); app.wait(1000); assert waiting() == 'What is a tide?' and app.composer()['text'] == 'And a wave?' and 'waiting in this chat already' in app.notices()[0]   # nothing is lost, nothing is replaced
    app.wait(600); app.restart(); b = app.backend; b.model = None; assert waiting() == 'What is a tide?' and app.composer()['text'] == 'And a wave?'   # both survive a restart
    b.ns['answerwaiting'](); app.pump(); assert waiting() and not b.jobs                                 # still no model
    app.js("post('unwait',{room:current,edit:true})"); assert waiting() is None and app.composer()['text'] == 'What is a tide?\n\nAnd a wave?'   # edited: what was typed meanwhile stays
    app.type('What is a tide?'); app.send(); assert waiting() == 'What is a tide?'; app.js("post('unwait',{room:current})"); assert waiting() is None and app.composer()['text'] == '' and app.notices() == ['Taken back'] and b.store.db.execute('select title from rooms where id=?', (room,)).fetchone()[0] == 'New chat'
    app.drop('notes.txt'); app.wait(1000); app.pump(); app.type('What is a tide?'); app.send(); assert waiting() == 'What is a tide?' and app.composer()['files'] == [] and app.js('waits.files.length') == 1, app.composer()
    # Never by itself to a model that DENBOX does not run on this Mac
    b.model = dict(runtime='cloud', key='cloud:x', model='x/y'); b.ns['answerwaiting'](); app.pump(); assert not b.jobs and waiting() and 'not sent to it by itself' in app.js('waits.why') and not app.turns(room)
    b.model = dict(runtime='bundled', key='mock'); b.ns['answerwaiting'](); app.pump(); assert not b.jobs   # the owner was told; now it is their press
    app.type('Typed meanwhile'); app.js("post('ask',{waited:1,room:current})"); assert len(b.jobs) == 1 and waiting() is None and app.turns(room)[0]['question'] == 'What is a tide?' and app.turns(room)[0]['attached'] == ['notes.txt'] and app.composer()['text'] == 'Typed meanwhile', (app.turns(room), app.composer())
    b.ns['answerwaiting'](); app.js("post('ask',{waited:1,room:current})"); assert len(b.jobs) == 1 and len(app.turns(room)) == 1; b.answer(); app.pump(); app.notices()
    # Once, by itself, also in a chat that is not open; the open chat stays as it is
    b.model = None; app.type('Why is the sky blue?'); app.send(); assert waiting() == 'Why is the sky blue?'; other = app.new_chat(); app.type('Half a sen'); b.model = dict(runtime='bundled', key='mock'); b.ns['answerwaiting'](); app.pump()
    assert len(b.jobs) == 2 and app.js('current') == other and app.composer()['text'] == 'Half a sen' and app.turns(room)[-1]['question'] == 'Why is the sky blue?' and not app.turns(other) and b.ns['background'][0] == room, app.turns(room)
    b.ns['background'] = None; b.answer(); b.ns['answerwaiting'](); app.pump(); assert len(b.jobs) == 2 and len(app.turns(room)) == 2 and not app.notices()
    for how in ('archive', 'trash'):   # put aside: it is not asked there, and is asked when the chat is back
        b.model = None; app.js("post('select',{id:%d})" % room); app.type('Put aside: ' + how); app.send(); assert waiting(); n = len(b.jobs)
        b.store.db.execute('update rooms set %s=1 where id=?' % dict(archive='archive', trash='trashed')[how], (room,)); b.store.db.commit(); app.js("post('select',{id:%d})" % other); b.model = dict(runtime='bundled', key='mock'); b.ns['answerwaiting'](); app.pump(); assert len(b.jobs) == n and b.store.waits(room)
        b.store.db.execute('update rooms set archive=0,trashed=0 where id=?', (room,)); b.store.db.commit(); b.ns['answerwaiting'](); app.pump(); assert len(b.jobs) == n + 1 and not b.store.waits(room); b.ns['background'] = None; b.answer(); app.pump()
    b.model = None; b.store.manage(dict(action='new', temp=True)); secret = b.store.current; b.store.wait('Only for now', [], '', secret); assert [r[0] for r in b.store.waiting()] == [secret]; b.store.manage(dict(action='select', id=other)); assert not b.store.waiting() and not b.store.db.execute("select 1 from rooms where waiting<>''").fetchone()   # a temporary chat takes its question with it
    # Really sent in a temporary chat: nothing of it is written down for the wait, it stays in the message box, and it starts no download. In another chat it does.
    app.js("post('new',{temp:1})"); secret = b.store.current; n = len(b.starts); app.notices(); app.type('Said in private'); app.send(); assert secret != other and app.js('q.value') == 'Said in private' and 'cannot wait here' in ' '.join(app.notices()) and not waiting() and len(b.starts) == n
    assert b'Said in private' not in P('history.db').read_bytes() + (P('history.db-wal').read_bytes() if P('history.db-wal').exists() else b''); app.type('')
    app.js("post('select',{id:%d})" % other); app.type('Said here'); app.send(); assert b.starts[n:] == [other] and waiting(); app.js("post('unwait',{room:current})"); app.pump()
    app.js("post('select',{id:%d})" % other); app.notices(); app.type(''); room = other; app.js("post('ask',{q:'First',replace:1,room:current})"); app.notices()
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
os.chdir(here); print('ok   a question waits for the model, is asked once, never by a cloud model by itself; text typed on a full disk is not lost by quitting')

# ---------- the page ----------
page = (here / 'studio.html').read_text() + ''.join((here / f).read_text() for f in ('hub.js', 'firstrun.js')); assert "'recommend'" not in (here / 'firstrun.js').read_text()
assert "hubState?.active?' You can keep chatting meanwhile.'" in page and page.count('keep chatting') == 1   # never said while no model could answer
assert 'P(\'firstrun.js\')' in (here / 'bundle.py').read_text()
print('PASS the first start: suggestions with reasons, nothing asked before a press, recovery, and typed text that stays')
