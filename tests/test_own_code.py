"""Program code in a model folder is never run (made-up folders, offline). Checked where a model is added (doctor, models.py) and right before a
load, in the app's own loaders (qwen.py for chat, agent, cases, tasks and routing; modelcheck.py; talkworker.py). mlx is a stand-in here that does what mlx-vlm 0.8.1 does with `model_file`."""
import json, os, pathlib, runpy, shutil, subprocess, sys, tempfile
here = pathlib.Path.cwd(); P = pathlib.Path; failed = 0
T = (here / 'tests/test_doctor.py').read_text(); H = {'__name__': 'helpers'}; exec(T[:T.index('with tempfile.TemporaryDirectory() as t:')], H); good, SUP = H['good'], H['SUP']
def check(name, run):
    global failed
    try: r = run()
    except Exception as e: r = '%s: %s' % (type(e).__name__, e)
    failed += r is not True; print('ok  ' if r is True else 'FAIL', name, '' if r is True else '| %s' % str(r)[:260])
LIB = '''import importlib.util, json, pathlib
def load(folder, **k):
    c = json.loads((pathlib.Path(folder) / 'config.json').read_text()); t = json.loads((pathlib.Path(folder) / 'tokenizer_config.json').read_text())
    for name in (c.get('model_file'), *(v.split('.')[0] + '.py' for x in (c, t) for v in (x.get('auto_map') or {}).values())):
        if name:
            s = importlib.util.spec_from_file_location('m', pathlib.Path(folder) / name); s.loader.exec_module(importlib.util.module_from_spec(s))
    raise RuntimeError('LIBRARY-REACHED')
'''

with tempfile.TemporaryDirectory() as t:
    t = P(t).resolve(); lib = t / 'lib'; (lib / 'mlx').mkdir(parents=True); (lib / 'mlx/__init__.py').write_text(''); (lib / 'mlx/core.py').write_text('def set_cache_limit(n): pass\n')
    for m in ('mlx_vlm', 'mlx_lm'): (lib / (m + '.py')).write_text(LIB)
    work = t / 'work'; work.mkdir(); [shutil.copy(here / f, work) for f in ('qwen.py', 'flight.py', 'online.py', 'mlxengine.py', 'backends.py', 'modelcheck.py', 'probes.py', 'doctor.py', 'models.py', 'servers.py', 'tested.py', 'llamacpp.py')]; (work / 'denbox-runtime/bin').mkdir(parents=True); (work / 'denbox-runtime/bin/python3').write_text(''); os.chdir(work)
    M = runpy.run_path(str(here / 'models.py')); M['estimate'].__globals__['memory_gb'] = lambda: 48   # the same Mac everywhere: the result must not depend on the one that runs this test
    ran = t / 'RAN'; code = 'open(%r, "w").write("x")\n' % str(ran)
    def folder(name, file='config.json', put=None, vision=True, py=True):
        d = good(t / name, **(dict(model_type='qwen3_vl', vision_config={}) if vision else {})); vision and (d / 'preprocessor_config.json').write_text('{}'); (d / P(file).parent).mkdir(exist_ok=True)
        c = json.loads((d / file).read_text()) if (d / file).exists() else {}; c.update(put or {}); (d / file).write_text(json.dumps(c)); py and (d / 'own.py').write_text(code); return d
    def add(d):
        try: M['import_folder'](d, SUP); return 'added'
        except M['HubError'] as e: return 'refused' if 'own Python code' in str(e) else str(e)
    def load(d, kind):
        """Both places that load a chosen model, each in its own process as in the app. Returns what they said."""
        P('active-model.json').write_text(json.dumps(dict(runtime='bundled', path=str(d), kind=kind))); run = lambda c, *a: subprocess.run([sys.executable, '-I', '-c', 'import sys;sys.path[:0]=[%r,%r];' % (str(lib), str(work)) + c, *a], capture_output=True, text=True, cwd=work)
        a = run('import qwen\ntry: qwen.load4()\nexcept Exception as e: print(e)'); b = run('import runpy,sys\nsys.argv=["modelcheck.py","probe","text",%r]\nrunpy.run_path("modelcheck.py",run_name="__main__")' % str(d)); return a.stdout + a.stderr, b.stdout + b.stderr
    says = lambda out: all('own program code' in o and 'Choose another model' in o and 'LIBRARY' not in o for o in out)
    CASES = [('model_file of a picture model', dict(put=dict(model_file='own.py')), 'vision'), ('model_file of a text model', dict(put=dict(model_file='own.py'), vision=False), 'text'), ('model_file deeper in config.json', dict(put=dict(text_config=dict(model_file='own.py'))), 'vision'),
             ('model_file in a folder inside', dict(file='encoder_config/config.json', put=dict(model_file='own.py')), 'vision'), ('auto_map in config.json', dict(put=dict(auto_map=dict(AutoConfig='own.C'))), 'vision'), ('auto_map in tokenizer_config.json', dict(file='tokenizer_config.json', put=dict(auto_map=dict(AutoTokenizer='own.C'))), 'text'),
             ('auto_map in processor_config.json', dict(file='processor_config.json', put=dict(auto_map=dict(AutoProcessor='own.C'))), 'vision'), ('auto_map that names another repository', dict(put=dict(auto_map=dict(AutoConfig='someone/else--own.C')), py=False), 'vision')]
    for n, (name, k, kind) in enumerate(CASES):
        d = folder('m%d' % n, **k)
        ran.unlink(missing_ok=True); check(name + ': not added', lambda: add(d) == 'refused' and not ran.exists() or (add(d), ran.exists()))
        def loaded(): ran.unlink(missing_ok=True); out = load(d, kind); return says(out) and not ran.exists() or (out, 'RAN' if ran.exists() else '')
        check(name + ', added earlier: not loaded, says what to do', loaded)
    def huge(): d = folder('huge', py=False); f = d / 'more.json'; f.write_text('{}'); os.truncate(f, 65 * 2**20); return add(d) == 'refused' or add(d)
    check('a settings file too large to check', huge)
    d = folder('voice', put=dict(model_file='own.py')); P('active-model.json').write_text(json.dumps(dict(runtime='bundled', path=str(d), kind='vision'))); shutil.copy(here / 'talkworker.py', work); P('resources.py').write_text('def admit(*a): pass\ndef sample(label): return dict(free_inactive_bytes=2**36)\n')
    v = subprocess.run([sys.executable, '-I', '-c', 'import runpy,sys;sys.path[:0]=[%r,%r];runpy.run_path("talkworker.py",run_name="__main__")' % (str(lib), str(work))], capture_output=True, text=True, input='')
    check('voice chat says it as well', lambda: 'own program code' in json.loads((v.stdout.splitlines() or ['{}'])[-1]).get('failed', '') and not ran.exists() or v.stdout + v.stderr[-200:])
    # ---- what is fine stays fine
    d = folder('plain', put={}); (d / 'setup.py').write_text(code)
    check('Python files that nothing asks for: added and loaded, not run', lambda: add(d) == 'added' and all('LIBRARY-REACHED' in o for o in load(d, 'vision')) and not ran.exists())
    d2 = folder('words', put={}, py=False); (d2 / 'vocab.json').write_text('{"auto_map": 5, "model_file": 6}'); (d2 / 'added_tokens.json').write_text('{"auto_map": 7, "model_file": 8}')
    check('words of the model with these names are no request', lambda: add(d2) == 'added' or add(d2))
    d3 = folder('left', put=dict(auto_map=dict(AutoConfig='own.C')), py=False)
    check('a model from before whose auto_map leads nowhere still loads', lambda: runpy.run_path(str(here / 'doctor.py'))['safe_to_load'](d3) is None)
    os.chdir(here)
print('PASS no code from a model folder' if not failed else '%d FAILED' % failed); sys.exit(bool(failed))
