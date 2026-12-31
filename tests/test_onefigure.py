"""One figure for memory: the memory button, every step of its slider and the check before a model is loaded say the same GB, because all three ask
need(entry, tokens, pictures) in backends.py. The real functions of the app and the real coordinator.py; models, memory and the worker are made up."""
import ast, json, os, pathlib, re, runpy, shutil, subprocess, sys, tempfile, types
here = pathlib.Path.cwd(); GB = 2**30; start = tempfile.TemporaryDirectory(); base = pathlib.Path(start.name).resolve(); os.chdir(base)
for k in [k for k in os.environ if k.startswith('HARBOR_')]: del os.environ[k]
for f in ('coordinator.py', 'flight.py', 'online.py', 'backends.py', 'models.py', 'servers.py', 'tested.py', 'llamacpp.py', 'doctor.py', 'outgoing.py', 'said.py', 'redact.py', 'research.py', 'registry.py', 'resolve.py', 'characters.py', 'budget.py'): shutil.copy(here / f, base)
# The memory of the Mac is made up too, for this process and for coordinator.py: the result must not depend on the Mac that runs this test
total = lambda gb: (base / 'total').write_text(str(gb * GB)); own = "os.sysconf('SC_PHYS_PAGES') * os.sysconf('SC_PAGE_SIZE')"; engine = (base / 'llamacpp.py').read_text(); assert engine.count(own) == 1; total(64)
(base / 'llamacpp.py').write_text(engine.replace(own, 'int(open(%r).read())' % str(base / 'total')))
layers = dict(model_type='qwen3', num_hidden_layers=28, num_key_value_heads=8, head_dim=128, torch_dtype='bfloat16'); eyes = dict(patch_size=16, spatial_merge_size=2, hidden_size=1024, num_heads=16)
gguf = dict(runtime='llama', kind='text', file='g.gguf', size=639446688, kv=114688, context=40960); mlx = dict(runtime='bundled', kind='text', size=2 * GB)
MADE = dict(mlx=(mlx, layers), brief=(mlx, dict(layers, max_position_embeddings=10000)), sees=(dict(mlx, kind='vision'), dict(layers, vision_config=eyes)), strange=(mlx, dict(model_type='new')),
            gguf=(gguf, None), little=(dict(gguf, context=12000), None), ggufsees=(dict(gguf, kind='vision', mmproj='p.gguf'), None))
rows = {}
for name, (e, cfg) in MADE.items():
    at = base / 'models' / name; at.mkdir(parents=True); rows[name] = dict(e, repo='org/' + name, commit='a' * 40, path=str(at), state='READY')
    if cfg: (at / 'config.json').write_text(json.dumps(cfg))
(base / 'models/registry.json').write_text(json.dumps(rows))
(base / 'denbox-runtime/bin').mkdir(parents=True); (base / 'denbox-runtime/bin/python3').touch(); (base / 'denbox-runtime/llama').mkdir(); (base / 'denbox-runtime/llama/llama-server').touch()
(base / 'q4run').write_text('#!/bin/zsh\ncat > /dev/null; print -r -- "{\\"answer\\": \\"context $HARBOR_CONTEXT\\"}"\n'); (base / 'q4run').chmod(0o755)
(base / 'resources.py').write_text((here / 'resources.py').read_text() + '\ntime.sleep=lambda s:None\n_asked=admit\ndef admit(label,amount):\n open("asked","w").write(json.dumps([label,amount]));_asked(label,amount)\n'
    'def sample(label):return dict(pressure=1,free_inactive_bytes=float(os.environ.get("MADE_FREE","60"))*1024**3,available_disk=1024**4,total=64*1024**3)\n')
if 'import json' not in (here / 'resources.py').read_text(): (base / 'resources.py').write_text('import json,os\n' + (base / 'resources.py').read_text())

# The three functions of studio.py that the button and the slider get everything from, taken out of the app as they are
M = types.SimpleNamespace(**runpy.run_path('models.py')); text = (here / 'studio.py').read_text(); tree = ast.parse(text); take = {'lengths', 'limited', 'budgetview'}
nodes = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name in take]; assert {n.name for n in nodes} == take and len(nodes) == 3
prefs = {}; power = {'HARBOR_THINK': '8192'}
app = dict(os=os, json=json, hub=M, budget=types.SimpleNamespace(**runpy.run_path('budget.py')), lengthseen=[None, []], powermode=lambda: ['made up'], job=None, warm=None, onmain=lambda f: f(), store=types.SimpleNamespace(prefs=prefs),
           perf=types.SimpleNamespace(settings=lambda mode: power, memory=lambda: dict(memory=GB, spare=60 * GB, total=64 * GB, pressure=1, at=0)), link=types.SimpleNamespace(on=False, mb=lambda: None))
exec(compile(ast.Module(nodes, []), 'studio.py', 'exec'), app)
def check(name, question, pictures=0, **env):
    """(who, GB) that coordinator.py asked admit() for, and what the worker was told."""
    (base / 'active-model.json').write_text(json.dumps(M._record(name, rows[name]))); (base / 'asked').unlink(missing_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith('HARBOR_')} | env | (dict(HARBOR_IMAGES=json.dumps(['/made/up-%d.png' % n for n in range(pictures)])) if pictures else {})
    r = subprocess.run([sys.executable, '-I', 'coordinator.py'], input=json.dumps([1, question, []]) + '\n', capture_output=True, text=True, env=env, timeout=60)
    assert r.returncode == 0 and (base / 'asked').exists(), r.stderr[-800:]; return *json.loads((base / 'asked').read_text()), json.loads(r.stdout.splitlines()[-1])['answer']
def app_env(name, wish):
    """What the app gives the worker with an answer: its length, and how much it may think."""
    prefs.clear(); prefs.update(depth='Auto', **({'memory.tokens': wish} if wish else {})); (base / 'active-model.json').write_text(json.dumps(M._record(name, rows[name]))); app['lengthseen'][:] = [None, []]
    return {**power, 'HARBOR_DEPTH': 'Auto', **app['limited'](M.active())}
FULL = 'word ' * 40000; seen = 0
for think, memory in (('8192', 64), ('16384', 64), ('8192', 8)):
    power['HARBOR_THINK'] = think; total(memory)
    for name in MADE if memory == 64 else ('gguf', 'little', 'ggufsees'):
        for pictures in ((0, 1, 3) if 'sees' in name else (0,)):
            app_env(name, ''); view = app['budgetview'](None, pictures); entry = M._record(name, rows[name])
            assert view['known'] == (name != 'strange') and app['budgetview'](name, pictures)['steps'] == view['steps'], name   # chosen for the app or for this message: the same
            assert (len(view['steps']) > 1) == (name != 'strange' and (memory, name) != (8, 'ggufsees')), (name, view['steps'])   # on a Mac with 8 GB a GGUF model with a picture part gets one length, the shortest
            for n, step in enumerate(view['steps']):
                wish = str(step['tokens']) if step['tokens'] else ''; env = app_env(name, wish); button = app['budgetview'](None, pictures); assert button['at'] == n and button['steps'][n] == step, (name, n)
                who, gb, told = check(name, FULL, pictures, **env); seen += 1
                assert gb == step['gb'], (name, think, pictures, step, gb)                              # the check asks for exactly what the button and the slider say
                assert told == 'context ' + (wish if step['tokens'] else ''), (name, told)              # and the engine is held to that length
                t = step['tokens'] or M.ENGINE['LONGEST'] + int(think); os.environ.pop('HARBOR_CONTEXT', None)
                if step['tokens']: os.environ['HARBOR_CONTEXT'] = wish                                   # as in the worker, where a GGUF engine reads it
                assert M.ENGINE['need'](entry, t, pictures) == (who, gb), (name, step); os.environ.pop('HARBOR_CONTEXT', None)
                # A short conversation: an MLX model takes memory as it goes, so the check may ask for less, never for more. A GGUF engine reserves the length at once
                less = check(name, 'Why is the sea salt?', pictures, **env)[1]; assert less == gb if rows[name]['runtime'] == 'llama' or name == 'strange' else less <= gb, (name, step, less)
total(64); assert seen > 66, seen
# The words are the same to the last digit: the refusal, and the button (budget.js writes one decimal, as the check does)
power['HARBOR_THINK'] = '8192'; js = (here / 'budget.js').read_text(); assert "memNeeds=n=>n.toFixed(1)+' GB'" in js and not re.search(r'mem(GB|Num)\((s|low|x)\.gb', js)
for name, wish in (('mlx', '16384'), ('gguf', '8192'), ('sees', '')):
    env = app_env(name, wish); v = app['budgetview'](); gb = v['steps'][v['at']]['gb']; os.environ['MADE_FREE'] = str(gb - .001)
    said = check(name, FULL, **env)[2]; assert '%s needs about %.1f GB' % (name, gb) in said and '%.1f GB is free now' % gb not in said, said
del os.environ['MADE_FREE']
# Nobody else counts: these files know no figure of their own
for f in ('budget.py', 'budget.js', 'coordinator.py'): assert not re.search(r'1\.08|1\.15|1\.75|num_hidden_layers|\b25\b(?! *(ms|px))', (here / f).read_text()), f
os.chdir(here); start.cleanup(); print('PASS one figure: button, steps and the check before loading, %d combinations of model, length, thinking and pictures' % seen)
