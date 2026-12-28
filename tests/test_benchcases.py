"""Measuring two models (bench.py), the cases a person meets with folders and models of their own: files that are empty or named like an address, a chat template
that begins the reasoning itself, Stop while a large file is read, and the question with given passages. Stand-ins for the engines; no model is loaded."""
import json, os, pathlib, runpy, shutil, subprocess, sys, tempfile, threading, time
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; P = pathlib.Path; GB = 2 ** 30; wrong = []


def check(name, test):
    try: ok = test()
    except Exception as e: ok = '%s: %s' % (type(e).__name__, e)
    print(('ok   ' if ok is True else 'FAIL ') + name, '' if ok is True else '| ' + str(ok)[:700]); ok is True or wrong.append(name)


ENGINE = '''import json, os, time
class Clock:   # made up, so that a busy Mac changes no result
    more = 0.0
    def __call__(self): return 1000.25 + self.more
clock = Clock(); time.monotonic = clock
class Step:
    cut = False; thought = False; cached = 0
    def __init__(self, text, count): self.text, self.count, self.generation_tps, self.prompt_tokens = text, count, 1.0, 28
class Model:
    def __init__(self, entry, measure=False): self.e = entry; self.pid = os.getpid(); self.context = int(os.environ['HARBOR_CONTEXT']); self.layers = [29, 29]; clock.more += 4
    def stream(self, messages, limit, temperature, think):
        clock.more += 1.0; open('asked.log', 'a').write(json.dumps([self.e['name'], messages]) + '\\n')
        words = [w + ' ' for w in self.e['says'].split(' ')] if 'Numbered passages' in messages[0]['content'] else ['light '] * 300
        if words == ['fails ']: raise ValueError('It cannot do that.')
        for n, w in enumerate(words, 1): clock.more += .01; yield Step(w, n)
    def close(self): pass
def footprint(pid): return 2 * 10**9
'''
CALM = dict(cpu=3, gpu=1, pressure='normal', swap=0.0, heat=0, low=False, plugged=True, battery=90)
MAC = dict(app=dict(platform='mac', version='0.0.1', commit=None, changed=True, build='development'), machine=dict(model='Mac1,1', processor='Chip', cores=10, memory=dict(value=48.0, unit='GiB'), gpu=None, gpu_memory=None, driver=None),
           os=dict(name='macOS', version='27.3', build='1A1'), app_mode='Balanced')
T = tempfile.TemporaryDirectory(prefix='bench-'); t = P(T.name).resolve(); shutil.copytree(HERE / 'shared', t / 'shared')
for f in ('bench.py', 'health.py', 'knowledge.py', 'own.py', 'casestore.py'): shutil.copy(HERE / f, t)
(t / 'llamacpp.py').write_text(ENGINE); os.chdir(t); B = runpy.run_path('bench.py'); C = runpy.run_path('shared/perf/check.py')
STILL = type('Still', (), dict(monotonic=staticmethod(lambda: 1000.0), __getattr__=lambda s, n: getattr(time, n)))()


def model(name, says='', **extra):
    folder = P('files', name); shutil.rmtree(folder, ignore_errors=True); folder.mkdir(parents=True); (folder / 'model.gguf').write_bytes(name.encode() * 9)
    for n, data in extra.get('files', {}).items(): (folder / n).write_bytes(data)
    return dict(key='k:' + name, name=extra.get('called', name), repository=extra.get('repository'), revision=extra.get('repository') and 'c' * 40, format='gguf', quantization='Q8_0', files=sorted(folder.iterdir()), version='llama.cpp 1', runtime='llama.cpp', need=5 * GB, entry=dict(runtime='llama', name=name, size=GB, says=says))
def run(a, b, rounds=6, stop=None, tell=lambda t: None, **more):
    g = B['measure'].__globals__; g['time'] = STILL if stop is None else time
    return B['measure']([a, b], MAC, rounds=rounds, room=38 * GB, free=30 * GB, sample=lambda: dict(CALM), tell=tell, python=sys.executable, pause=0, settle=0, patience=0, stop=stop, **more)


# ---- files in the folder of a model
def shown(files):
    P('models/measured.json').unlink(missing_ok=True); v = run(model('Alpha', files=files), model('Beta')); B['keep'](v); rows = B['results']()
    return len(rows) == 1 and {f['name'] for f in rows[0]['records'][0]['model']['files']} == {'model.gguf', *files} and v['comparable']['ok'] or [C['problems'](r) for r in v['records']]
check('an empty file in the folder of a model: the measurement is shown', lambda: shown({'added.txt': b''}))
check('a file name like logo@2x.png: the same', lambda: shown({'logo@2x.png': b'x'}))
def unsound():
    try: run(dict(model('Alpha'), name='anna@example.org'), model('Beta'), rounds=1)
    except B['BenchError'] as e: return 'nothing was kept' in str(e) and 'names a person' in str(e) or str(e)
    return 'ended as if it had been kept'
check('a record that would not be shown ends the measurement with its reason', unsound)

# ---- Stop while a large file is read
def stopped():
    a = model('Alpha'); big = P('files/Alpha/model.gguf')
    with open(big, 'wb') as f: f.truncate(30 * GB)   # a file with a hole: it takes no room on the disk
    stop = threading.Event(); told = []; at = []
    threading.Timer(1, lambda: (at.append(time.monotonic()), stop.set())).start()
    try: run(a, model('Beta'), stop=stop, tell=told.append)
    except B['BenchError'] as e: late = time.monotonic() - at[0]; return 'Stopped' in str(e) and late < 2 and not any('Beta' in s for s in told) or (str(e), late, told)
    finally: big.unlink()
check('Stop ends the reading of a file of 30 GB within two seconds', stopped)
def whole():
    import hashlib
    a = model('Alpha', files={'b.bin': os.urandom(2 ** 24 + 5)}); v = run(a, model('Beta'), rounds=1); return [f['sha256'] for f in v['records'][0]['model']['files']] == [hashlib.sha256(f.read_bytes()).hexdigest() for f in a['files']]
check('and the checksums are those of the whole files', whole)

# ---- the chat template begins the reasoning
W = t / 'worker'; W.mkdir(); [shutil.copy(HERE / f, W) for f in ('bench.py', 'llamacpp.py')]; shutil.copy(HERE / 'mlxengine.py', W / 'real.py')
(W / 'mlx').mkdir(); (W / 'mlx/__init__.py').write_text(''); (W / 'mlx/core.py').write_text('gpu = 1\ndef default_device(): return type("D", (), dict(type=1))\n')
(W / 'mlxengine.py').write_text('''import json, os, pathlib, runpy, time, types
R = runpy.run_path(str(pathlib.Path(__file__).with_name('real.py'))); J = json.loads(os.environ['CASE'])
class Tok:
    chat_template = '{{messages}}<think>'
    def apply_chat_template(self, m, **k): return [1] * 20
    def decode(self, ids): return 'assistant\\\\n' + J['prompt']
def load(*a):
    m = R['Model'](None, Tok(), False); now = [time.monotonic()]; time.monotonic = lambda: now[0]
    def run(ids, limit, temp=0.0, **k):
        for n, w in enumerate(J['words'], 1): now[0] += .01; yield types.SimpleNamespace(text=w, generation_tokens=n, generation_tps=100.0, prompt_tokens=20)
    m.run = run; return m
''')
def first(prompt, words):
    code = "import sys, runpy; sys.path.insert(0, %r); sys.argv = ['bench.py', 'worker']; runpy.run_path('bench.py', run_name='__main__')" % str(W)
    r = subprocess.run([sys.executable, '-I', '-c', code], input=json.dumps(dict(entry=dict(runtime='bundled', path=str(W), kind='text'), message='q', context=8192, at=time.monotonic())) + '\n{}\n', capture_output=True, text=True, cwd=W, env=dict(os.environ, CASE=json.dumps(dict(prompt=prompt, words=words))))
    return [json.loads(l) for l in r.stdout.splitlines()][-1:] or [r.stderr[-600:]]
THOUGHT = ['Okay, '] + ['the user wants a lighthouse. '] * 99; SAID = ['Answer. '] * 200
def times(prompt, words, thought):
    v, = first(prompt, words); return isinstance(v, dict) and not v.get('error') and v['text'].startswith('Answer. Answer.') and v['tokens'] == dict(reasoning=thought, answer=200) and v['ms']['first_text'] - v['ms']['first_token'] == thought * 10 or v
check('the model writes both marks of its reasoning', lambda: times('', ['<think>', *THOUGHT, '</think>', *SAID], 102))
check('the start mark stands in the prompt: the reasoning is not the answer', lambda: times('<think>\n', [*THOUGHT, '</think>', *SAID], 101))
check('the same where nobody says so beforehand', lambda: times('', [*THOUGHT, '</think>', *SAID], 101))
check('reasoning that does not end is no answer', lambda: 'no answer' in (v := first('<think>\n', THOUGHT)[0]).get('error', '') or v)
check('an answer without reasoning', lambda: times('', SAID, 0))

# ---- answering from given passages
RIGHT = '18 boats may start [1]. One has to be 14 years old [2]. The course is 1,250 metres long [3]. It costs 35 dollars [5]. 40 minutes before the start [6].'
def scored():
    c = B['coverage']; return [(v['right'], v['wrong'], v['left']) for v in map(c, (RIGHT, RIGHT.replace('35 dollars [5]', '28 dollars [4]'), RIGHT.replace('[1]', '[2]').replace('years old [2]', 'years old [1]'), 'I do not know.', '18, 14, 1250, 35 and 40 [1][2][3][5][6].', RIGHT.replace('[6]', '')))]
check('counted are the statements with just the passage that holds them', lambda: (v := scored()) == [(5, 0, 0), (4, 0, 1), (3, 2, 0), (0, 0, 5), (0, 5, 0), (4, 1, 0)] or v)
def page():
    P('asked.log').unlink(missing_ok=True); v = run(model('Alpha', RIGHT), model('Beta', RIGHT.replace('[3]', '[4]')), cite=True); B['keep'](v); r = B['view'](B['results']()[0]); g = {row[0]: row[1:] for row in r['given']['table']}
    asked = [json.loads(l) for l in P('asked.log').read_text().splitlines()]; ours = [a for a in asked if 'Numbered passages' in a[1][0]['content']]
    return g['Statements with the right passage'] == ['5 of 5', '4 of 5'] and g['With a wrong passage or none'] == ['0', '1'] and set(g) >= {'Until the first word', 'Writing', 'Highest memory use until then'} and not any('passage' in row[0].lower() for row in r['table']) and len(r['table']) == 10 \
        and [a[0] for a in ours] == ['Alpha', 'Beta'] and ours[0][1] == ours[1][1] and len(asked) == 28 and v['comparable']['ok'] and r['given']['texts'][0].startswith('18 boats') or (r['given'], len(asked))
check('each model is asked once, the same, and it has rows of its own apart from the speed', page)
def failed():
    r = B['view'](run(model('Alpha', RIGHT), model('Beta', 'fails'), cite=True)); return 'It did not work: It cannot do that' in r['given']['table'][0][2] and r['ok'] or r['given']
check('a model that cannot answer it: said there, and the measurement goes on', failed)
def named():
    a, b = (model(n, repository=n + '/Same-4B', called='Same-4B') for n in ('one', 'two')); return B['view'](run(a, b, rounds=1))['names'] == ['Same-4B · one', 'Same-4B · two']
check('two models of one name are shown with their publishers', named)
os.chdir(HERE); T.cleanup(); print('%s measuring, special cases: %d failed' % ('FAIL' if wrong else 'PASS', len(wrong))); sys.exit(bool(wrong))
