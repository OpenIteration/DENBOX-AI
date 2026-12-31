"""One rule for memory: what the page shows, the check before an answer, model tests, the agent, voice, legal cases and scheduled tasks. Readings and models are made up:
no memory is taken and no model is loaded. GB here are 2**30 bytes, as on the page."""
import json, os, pathlib, re, runpy, shutil, sqlite3, subprocess, sys, tempfile, types
here = pathlib.Path.cwd(); GB = 2**30; R = runpy.run_path(str(here / 'resources.py')); admit = R['admit']; G = admit.__globals__; now = {}; slept = []
G['time'] = types.SimpleNamespace(sleep=slept.append, time=lambda: 0.0)
G['sample'] = lambda label: dict(pressure=now['pressure'], free_inactive_bytes=now['free'] * GB, available_disk=now['disk'] * GB, total=now['total'] * GB)
def mac(total, free, pressure=1, disk=100): now.update(total=total, free=free, pressure=pressure, disk=disk); slept.clear()
def refused(name, amount):
    try: admit(name, amount); return ''
    except RuntimeError as e: return str(e)
M = runpy.run_path(str(here / 'models.py')); F = M['fit'].__globals__; COMMIT = 'a' * 40; os.environ.pop('HARBOR_CONTEXT', None); os.environ.pop('HARBOR_BENCH_LIMIT', None)
layers = lambda n, heads, wide: dict(model_type='qwen3', num_hidden_layers=n, num_key_value_heads=heads, head_dim=wide, torch_dtype='bfloat16')
SHAPE = dict(small=(1.0, layers(28, 8, 128)), middle=(4.6, layers(36, 8, 128)), large=(40.0, layers(64, 8, 128)), strange=(2.0, dict(model_type='new')))
eyes = dict(patch_size=16, spatial_merge_size=2, hidden_size=1024, num_heads=16)
start = tempfile.TemporaryDirectory(); os.chdir(start.name); rows = {}
for name, (size, cfg) in SHAPE.items():
    at = pathlib.Path('models', name); at.mkdir(parents=True); (at / 'config.json').write_text(json.dumps(cfg)); rows[name] = dict(repo='org/' + name, commit=COMMIT, path=str(at), runtime='bundled', kind='text', state='READY', size=int(size * GB))
save = lambda: pathlib.Path('models/registry.json').write_text(json.dumps(rows)); save()
record = lambda name: M['_record'](name, rows[name])            # exactly what a worker is told
need = runpy.run_path(str(here / 'backends.py'))['need']

# Each Mac, nearly idle and busy. Before this rule every one of these answers wanted 25 GB. By hand, for 10,000 tokens:
# small 1.0 x 1.08 + 1.75 + 1.07 = 3.90 GB, middle 4.6 x 1.08 + 1.75 + 1.37 = 8.09 GB, large over 45 GB
idle = {8: 4.0, 16: 9.5, 24: 16.0, 32: 23.0, 48: 38.0}; busy = {8: 1.5, 16: 4.0, 24: 5.0, 32: 8.5, 48: 9.0}; got = {}
for total in idle:
    for state, free in (('idle', idle[total]), ('busy', busy[total])):
        for name in ('small', 'middle', 'large'): mac(total, free); got[total, state, name] = not refused(*need(record(name), 10000))
yes = {k for k, v in got.items() if v}
assert yes == {(t, 'idle', 'small') for t in idle} | {(t, 'busy', 'small') for t in idle if t >= 16} | {(t, 'idle', 'middle') for t in idle if t >= 16} | {(t, 'busy', 'middle') for t in (32, 48)}, sorted(yes)

# The figure is the upper end the page shows for the same length
for name in ('small', 'middle', 'large'):
    for n in (4096, 8192, 32768): assert abs(need(record(name), n)[1] - M['fits'](n)[name]['high'] / GB) < 1e-9
assert abs(need(record('small'), 8192)[1] - (1.08 + 1.75 + 2 * 28 * 8 * 128 * 2 * 8192 / GB)) < 1e-6 and need(record('small'))[1] == need(record('small'), 32768)[1]   # nobody said how long: the longest there is
# A record without a row in the list, for example from an older version: the size comes from the files
rows['gone'] = rows.pop('small'); save(); (pathlib.Path('models/small/model.safetensors')).write_bytes(b'x' * 1000); at = dict(record('gone'), key='other'); assert abs(need(at, 8192)[1] - 2.625) < 1e-5
pathlib.Path('models/small/model.safetensors').unlink(); assert need(at, 8192)[1] == 25                                       # no size anywhere counts as large
rows['small'] = rows.pop('gone'); save()
# Unknown counts as large, and says so. A damaged entry does not make it small
for bad in (None, 0, -5, '1', True):
    rows['small']['size'] = bad; save(); label, gb = need(record('small'), 8192); assert gb == 25 and 'not known' in label, (bad, label, gb)
rows['small']['size'] = GB; save(); label, gb = need(record('strange'), 8192); assert gb == 25 and 'not known' in label and 'strange' in label
rows['strange']['size'] = 30 * GB; save(); assert need(record('strange'), 8192)[1] > 30; rows['strange']['size'] = 2 * GB; save()
# A picture counts when one is there, each by itself
cfg = dict(SHAPE['middle'][1], vision_config=eyes); pathlib.Path('models/middle/config.json').write_text(json.dumps(cfg)); a, b, c = (need(record('middle'), 8192, n)[1] for n in (0, 1, 3))
assert abs(a - (4.6 * 1.08 + 1.75 + 1.125)) < 1e-6 and b == M['fits'](8192)['middle']['high'] / GB and abs((c - a) - 3 * (b - a)) < 1e-6
pathlib.Path('models/middle/config.json').write_text(json.dumps(dict(cfg, vision_config={}))); assert need(record('middle'), 8192)[1] == a and need(record('middle'), 8192, 1)[1] == 25
pathlib.Path('models/middle/config.json').write_text(json.dumps(SHAPE['middle'][1]))

# Measured on this Mac: only for exactly this model, engine and version
T = M['TESTED']; T['version'].__globals__['version'] = lambda e: 'mlx 1'; row = dict(T['identity']('middle', rows['middle']), ok=True, key='middle', peak_gb=4.0)
def tested(**k): pathlib.Path('models/tested.json').write_text(json.dumps(dict(rows=[dict(row, **k)], prints={})))
F['TESTED'] = T; inner = lambda n='middle': M['need'](record(n), 8192)[1]; estimate = 4.6 * 1.08 + 1.75 + 1.125
tested(); assert abs(inner() - (4.05e9 / GB + 1.75 + 1.125)) < 1e-6 and M['fits'](8192)['middle']['parts'][0]['source'] == 'measured'
for other in (dict(revision='commit ' + 'b' * 40), dict(version='mlx 0'), dict(runtime='llama'), dict(ok=False), dict(peak_gb=None), dict(peak_gb='4.0')): tested(**other); assert abs(inner() - estimate) < 1e-6, other
rows['middle']['check'] = dict(ok=True, peak_gb=0.1); save(); assert abs(inner() - estimate) < 1e-6                          # a test answer that does not say which version it was
two = [dict(row), dict(row, probe='picture-2', peak_gb=5.0)]; pathlib.Path('models/tested.json').write_text(json.dumps(dict(rows=two, prints={}))); assert abs(inner() - (5.05e9 / GB + 1.75 + 1.125)) < 1e-6   # the most of all its tests

# The owner's own oMLX keeps its limit, a program that counts its own memory needs almost nothing here
assert need(dict(runtime='omlx', repo='x/Big', path='/nowhere'))[1] == 25 and need(dict(runtime='ollama', model='m'))[1] == 1 == need(dict(runtime='cloud', model='m'))[1]
# GGUF: its whole context at once, and on a small Mac one it can hold
L = runpy.run_path(str(here / 'llamacpp.py')); tiny = dict(size=639446688, kv=114688, context=40960); w = L['window']
assert w(tiny, 48 * GB) == w(tiny, 16 * GB) == 32768 and 4096 <= w(tiny, 8 * GB) < 16384 and tiny['size'] * 1.15 / GB + 1.5 + 114688 * w(tiny, 8 * GB) / GB < 4

# Still a safety limit
mac(48, 40, pressure=2); assert 'memory is short' in refused('Tiny', 0.1) and slept == [1, 2, 4, 8]; mac(48, 40, pressure=4); assert refused('Tiny', 0.1)
mac(48, 40, disk=4); assert 'disk' in refused('Tiny', 0.1) and 'memory' not in refused('Tiny', 0.1)
F['memory_gb'] = lambda: float(now['total'])
for total in idle:
    most = max(M['room'](), M['room'](1 << 30)) / GB if not mac(total, total) else 0                                         # as if nothing else were running: macOS keeps its part
    assert not refused('Edge', most - .01) and 'more than' in refused('Edge', most + .01) and most <= total * .9 and not slept
mac(48, 40); assert refused('Odd', float('nan'))
for name in ('resources.py', 'backends.py', 'models.py'): assert not re.search(r'environ[^\n]*(MEMORY|FREE|FORCE|ADMIT|SKIP)|prefs', (here / name).read_text()), name   # no switch
# The words: which model, how much, how much there is, what helps
mac(16, 3.14159); text = refused(*need(record('middle'), 8192)); assert all(s in text for s in ('middle', '7.8 GB', '3.1 GB', 'Close other apps', 'smaller model', 'Preferences, Models')), text
mac(16, 9); text = refused(*need(record('large'), 8192)); assert 'large' in text and '16 GB' in text and 'Close other apps' not in text and 'smaller model' in text and not slept, text
mac(48, 9); text = refused('image', 13); assert 'picture' in text and '13.0 GB' in text and 'smaller model' not in text; assert 'video' in refused('LTX', 24)
# Text is counted with care: digits and signs one by one, other alphabets, never more than a message may have
count = runpy.run_path(str(here / 'backends.py'))['tokens']; assert count('') == 0 and count('word ' * 100) >= 125 and count('1234567890') >= 10 and count('1,2,3,4') >= 7 and count('漢字' * 50) >= 100 and count('x' * 10**6) == 32768

# An answer from start to end, by the program that answers chats and scheduled tasks, with a stand-in for the worker: 16 GB, a small model, a long chat, pictures
for f in ('coordinator.py', 'flight.py', 'online.py', 'backends.py', 'models.py', 'servers.py', 'tested.py', 'llamacpp.py', 'doctor.py', 'outgoing.py', 'said.py', 'redact.py', 'research.py', 'registry.py', 'resolve.py', 'characters.py'): shutil.copy(here / f, start.name)
pathlib.Path('q4run').write_text('#!/bin/zsh\ncat > /dev/null; print -r -- "{\\"answer\\": \\"It answered, context $HARBOR_CONTEXT\\"}"\n'); os.chmod('q4run', 0o755); pathlib.Path('denbox-runtime/bin').mkdir(parents=True); pathlib.Path('denbox-runtime/bin/python3').touch()
pathlib.Path('denbox-runtime/llama').mkdir(); pathlib.Path('denbox-runtime/llama/llama-server').touch()
def answer(entry, total, free, past=(), **env):
    pathlib.Path('active-model.json').write_text(json.dumps(entry))
    pathlib.Path('resources.py').write_text((here / 'resources.py').read_text() + '\ntime.sleep=lambda s:None\n_asked=admit\ndef admit(label,amount):\n open("asked","w").write(str(amount));_asked(label,amount)\ndef sample(label):return dict(pressure=1,free_inactive_bytes=%r*1024**3,available_disk=1024**4,total=%r*1024**3)\n' % (free, total))
    for f, own in (('llamacpp.py', "os.sysconf('SC_PHYS_PAGES') * os.sysconf('SC_PAGE_SIZE')"), ('models.py', "os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES')")):   # the made-up Mac, not the one that runs this test
        text = (here / f).read_text(); assert text.count(own) == 1; pathlib.Path(f).write_text(text.replace(own, str(total * GB)))
    env = {k: v for k, v in os.environ.items() if not k.startswith('HARBOR_')} | env
    r = subprocess.run([sys.executable, '-I', 'coordinator.py'], input=json.dumps([1, 'Why is the sea salt?', list(past)]) + '\n', capture_output=True, text=True, env=env, timeout=60)
    said = [json.loads(l) for l in r.stdout.splitlines()]; assert said and 'answer' in said[-1], r.stderr[-800:]; return said[-1]['answer'], float(pathlib.Path('asked').read_text())
said, quick = answer(record('small'), 16, 9.0, HARBOR_DEPTH='Quick'); assert said.startswith('It answered') and 3.3 < quick < 3.6, (said, quick)
auto = answer(record('small'), 16, 9.0)[1]; deep = answer(record('small'), 16, 9.0, HARBOR_THINK='16384')[1]; assert abs(auto - quick - 4096 * 114688 / GB) < 1e-6 and abs(deep - auto - 8192 * 114688 / GB) < 1e-6
long = answer(record('small'), 16, 9.0, [['Tell me more. ' * 80, ' '.join('The tide of day %d is high.' % n for n in range(115)), '[]']] * 8)[1]; assert auto + .8 < long < auto + 3.4, (auto, long)   # the earlier messages count
said, _ = answer(record('middle'), 16, 3.0); assert 'middle needs about' in said and '3.0 GB is free now' in said, said
# A long chat never asks for more than a new one when memory is short: then the conversation is held shorter (worker4.py leaves out what is oldest). What the new message and its answer need is kept
chat = [['Is this right? ' + ' '.join('Tide %d was high.' % n for n in range(620)), ' '.join('Yes %d.' % n for n in range(330)), '[]']] * 8; _, most = answer(record('small'), 16, 14.0, chat); said, part = answer(record('small'), 16, 4.5, chat); held = int(said.split()[-1])
assert most > 6 and 4.2 < part <= 4.5 and abs(part - (1.08 + 1.75 + 114688 * held / GB)) < 1e-6 and held > 14000, (most, said, part)
said, _ = answer(record('small'), 16, 4.5, chat, HARBOR_CONTEXT='32768'); assert 'small needs about' in said, said                     # a length the owner chose is not changed behind their back
pathlib.Path('models/small/config.json').write_text(json.dumps(dict(SHAPE['small'][1], vision_config=eyes))); sees = dict(record('small'), kind='vision'); said, part = answer(sees, 16, 5.2, chat, HARBOR_IMAGES='["photo.png"]'); held = int(said.split()[-1])
assert part <= 5.2 and abs(part - need(sees, held - 1024, 1)[1]) < 1e-6, (said, part); pathlib.Path('models/small/config.json').write_text(json.dumps(SHAPE['small'][1]))   # what a picture takes comes on top
said, least = answer(record('small'), 16, 3.0, chat); assert 'small needs about' in said and abs(least - auto) < .1, (said, least, auto)   # too little for a new chat too: refused as before
gguf = dict(key='g', runtime='llama', kind='text', repo='org/G', path=str(pathlib.Path(start.name, 'models/small')), file='g.gguf', commit=None, size=639446688, kv=114688, context=40960)
said, whole = answer(gguf, 48, 30); assert said == 'It answered, context ' and whole > 5; said, part = answer(gguf, 16, 4.0); assert re.search(r'context \d{4,5}$', said) and 3 < part < 4, (said, part)   # GGUF: only as much context as this answer can use

# A project with a model of its own: that one is counted, not the one for everything
_, own = answer(record('large'), 16, 9.0, HARBOR_MODEL=json.dumps(record('small'))); assert abs(own - auto) < 1e-9
said, _ = answer(record('small'), 48, 3.0, HARBOR_MODEL=json.dumps(record('middle'))); assert 'middle needs about' in said and 'small needs' not in said, said
# When a chosen model does not fit, the choice of models says the same figure
pathlib.Path('models/tested.json').unlink(); db = sqlite3.connect(':memory:'); db.execute('create table rooms(id integer primary key,project text,assistant int)'); db.execute("insert into rooms values(1,'',null)"); db.execute('create table turns(id integer,pick text)')
mac(16, 9); routes = runpy.run_path(str(here / 'routing.py'))['Routes'](db, types.SimpleNamespace(**M)); routes.set('', 'chat', 'large'); r = routes.decide(1, 'chat', None); assert r['fit']['needs'] / GB == need(record('large'), 8192)[1] and '%.1f GB of memory' % need(record('large'), 8192)[1] in r['why'], r

# The check before a download, the page and the check before an answer give one figure
for name, (size, cfg) in SHAPE.items(): assert M['estimate'](dict(size=int(size * GB)), cfg) == round(need(record(name), 8192)[1], 1), name
# What the estimate counts on: MLX may not hold back more than this. Without the limit it kept nearly a second copy of a long conversation
E = (here / 'mlxengine.py').read_text(); assert 'set_cache_limit(KEEP)' in E and 'KEEP = 128 * 2**20' in E
# It is never below what was measured with the app's own engine on an M4 Max (docs/BENCHMARKS.md): (shape, size in GB, tokens, pictures, whole process in GB)
MEASURED = json.loads((here / 'fixtures/memory-measured.json').read_text()); full = MEASURED['shapes']
for shape, size, tokens, pics, whole in MEASURED['mlx']:
    f = M['fit'](size * GB, full[shape], tokens, pictures=pics); assert f['high'] / GB >= whole + .2, (shape, tokens, pics, f['high'] / GB, whole)
for size, tokens, whole in MEASURED['gguf']: assert (M['fit'](size, None, tokens, held=114688 * tokens))['high'] / GB >= whole + .2, (tokens, whole)
assert len({(s, t) for s, _, t, *_ in MEASURED['mlx']}) >= 16

# Nobody asks for a fixed amount for a model any more
os.chdir(here)
for f in sorted(here.glob('*.py')):
    for n, args in enumerate(re.findall(r"admit'?\]?\)?\(([^\n]*)", f.read_text())): assert not re.search(r"Qwen4|'this model'", args), (f.name, args[:80])
# Whatever loads a model asks first
for f in ('worker4.py', 'talkworker.py', 'agentworker.py', 'legalworker.py', 'visual.py', 'linkedworker.py'): assert 'load4()' in (here / f).read_text(), f
worker = (here / 'linkedworker.py').read_text(); assert worker.index("['admit'](*") < worker.index('load4()')   # it asks before it loads
for f in ('coordinator.py', 'talkworker.py', 'agentworker.py', 'legalflow.py', 'visual.py'): assert re.search(r"\['admit'\]\(\*", (here / f).read_text()), f
assert {p.name for p in here.glob('*.py') if re.search(r'mlx_(lm|vlm)\.load\(', p.read_text())} == {'mlxengine.py'}               # one place loads a language model, and it sets MLX's limit
assert not {p.name for p in here.glob('*.py') if re.search(r'load4\(\)', p.read_text())} - {'worker4.py', 'talkworker.py', 'agentworker.py', 'legalworker.py', 'visual.py', 'qwen.py',
    'modelcheck.py', 'linkedworker.py', 'assistantworker.py'}   # the test of the model in the owner's oMLX; probe() in studio.py asks first, tests/test_ownomlx.py checks that nothing starts without room
link = (here / 'assistantlink.py').read_text(); assert link.index('self._admit(*') < link.index('self._start(record)')   # PerfLimiter's assistant: the check is asked before the worker that loads is started
studio = (here / 'studio.py').read_text(); assert studio.count("admit(*hub.ENGINE['need']") == 1 and studio.count('stop=stop,admit=admit') == 1   # a model test, and each load of a comparison
start.cleanup(); print('PASS memory rule: five sizes of Mac, three models, idle and busy; one figure for page and check; unknown counts as large; pressure, disk and the part of macOS still refuse')
