"""Models that need OpenCV, which the app does not contain since 0.16.3 (docs/DEPENDENCIES.md): refused in plain words where a model is added and right before a
load, also those added earlier. Made-up folders, offline; mlx is a stand-in. Then the real libraries, read only: no other kind of model may come to need it."""
import ast, importlib.util, json, os, pathlib, runpy, shutil, subprocess, sys, tempfile
here = pathlib.Path.cwd(); P = pathlib.Path; failed = 0
T = (here / 'tests/test_doctor.py').read_text(); H = {'__name__': 'helpers'}; exec(T[:T.index('with tempfile.TemporaryDirectory() as t:')], H); good = H['good']
SUP = dict(lm=['qwen3'], vlm=['qwen3_vl', 'multi_modality', 'minicpm_ocr', 'lfm3_vl', 'fastvlm', 'llava_qwen2', 'kimi_vl'])
def check(name, r):
    global failed; failed += r is not True; print('ok  ' if r is True else 'FAIL', name, '' if r is True else '| %s' % str(r)[:300])
with tempfile.TemporaryDirectory() as t:
    t = P(t).resolve(); lib = t / 'lib'; (lib / 'mlx').mkdir(parents=True); (lib / 'mlx/__init__.py').write_text(''); (lib / 'mlx/core.py').write_text('def set_cache_limit(n):pass\n')
    for m in ('mlx_vlm', 'mlx_lm'): (lib / (m + '.py')).write_text("def load(*a, **k): raise RuntimeError('LIBRARY-REACHED')\n")
    work = t / 'work'; work.mkdir(); [shutil.copy(here / f, work) for f in ('qwen.py', 'mlxengine.py', 'backends.py', 'modelcheck.py', 'probes.py', 'doctor.py', 'models.py', 'servers.py', 'tested.py', 'llamacpp.py', 'bench.py')]; (work / 'denbox-runtime/bin').mkdir(parents=True); (work / 'denbox-runtime/bin/python3').write_text(''); os.chdir(work)
    M = runpy.run_path(str(here / 'models.py')); M['estimate'].__globals__['memory_gb'] = lambda: 48; D = runpy.run_path(str(here / 'doctor.py')); left = D.get('left_out', lambda c: 'no such check')
    says = lambda s, more='': all(w in s for w in (word, 'DENBOX AI does not contain', more)) and 'LIBRARY' not in s and 'cv2' not in s
    def add(d):
        try: M['import_folder'](d, SUP); return 'added'
        except M['HubError'] as e: return str(e)
    def load(d):
        P('active-model.json').write_text(json.dumps(dict(runtime='bundled', path=str(d), kind='vision'))); run = lambda c, say='': (lambda r: r.stdout + r.stderr)(subprocess.run([sys.executable, '-I', '-c', 'import sys;sys.path[:0]=[%r,%r];' % (str(lib), str(work)) + c], input=say, capture_output=True, text=True, cwd=work))
        job = json.dumps(dict(entry=dict(runtime='bundled', path=str(d), kind='vision'), context=512, message='x', at=0)) + '\n'   # measuring two models
        return run('import qwen\ntry: qwen.load4()\nexcept Exception as e: print(e)'), run('import runpy,sys\nsys.argv=["modelcheck.py","probe","text",%r]\nrunpy.run_path("modelcheck.py",run_name="__main__")' % str(d)), run('import bench; bench.worker()', job)
    word = 'OpenCV'; ON = dict(adaptive_small_image_upsize=True)
    for n, (name, mt, file, put, stop, *more) in enumerate([('Janus and DeepSeek-VL', 'multi_modality', 'preprocessor_config.json', {}, True), ('MiniCPM-OCR that measures small writing', 'minicpm_ocr', 'preprocessor_config.json', ON, True), ('the same, saved in the other file', 'minicpm_ocr', 'processor_config.json', dict(image_processor=ON), True),
                                                     ('MiniCPM-OCR as published', 'minicpm_ocr', 'preprocessor_config.json', {}, False), ('MiniCPM-OCR with it switched off', 'minicpm_ocr', 'preprocessor_config.json', dict(adaptive_small_image_upsize=False), False), ('the picture model offered first', 'qwen3_vl', 'preprocessor_config.json', ON, False),
                                                     ('D1 of Liquid AI', 'lfm3_vl', 'preprocessor_config.json', {}, True, dict(architectures=['D1Model'])), ('an ordinary LFM3 picture model', 'lfm3_vl', 'preprocessor_config.json', {}, False, dict(architectures=['Lfm3VlForConditionalGeneration'])), ('Sapiens2', 'sapiens2', 'preprocessor_config.json', {}, True),
                                                     ('FastVLM', 'fastvlm', 'preprocessor_config.json', {}, True), ('FastVLM under its other name', 'llava_qwen2', 'preprocessor_config.json', {}, True), ('Kimi-VL, whose text part mlx-lm still has', 'kimi_vl', 'preprocessor_config.json', {}, True)]):
        d = good(t / ('m%d' % n), model_type=mt, vision_config={}, **(more[0] if more else {})); word = 'program parts' if n > 5 else 'OpenCV'; (d / 'preprocessor_config.json').write_text('{}'); (d / file).write_text(json.dumps(put))
        a, b, r = add(d), load(d), D['inspect'](d, SUP, 48); hits = [f for f in r['findings'] if f['code'] == 'LIBRARY_LEFT_OUT']
        if stop:
            check(name + ': not added, says why', says(a) or a); check(name + ', added earlier: not loaded, says what to do', all(says(o, 'Choose another model in Preferences, Models, and remove this one there.') for o in b) or b)
            check(name + ': the report names it once, as the one reason to stop', len(hits) == 1 and r['verdict'] == 'blocked' and says(hits[0]['text']) and [f for f in r['findings'] if f['level'] == 'blocker'] == hits or r['findings'])
        else: check(name + ': added and loaded as before', a == 'added' and all('LIBRARY-REACHED' in o or 'It stopped: RuntimeError.' in o for o in b) and not hits or (a, b, hits))
    word = 'OpenCV'; row = lambda mt: M['compatibility'](dict(files=[dict(name='model.safetensors', size=10**9)], size=10**9), SUP, dict(model_type=mt, vision_config={}, num_hidden_layers=2, num_key_value_heads=2, hidden_size=64, num_attention_heads=2))
    told = M['compatibility'](dict(files=[dict(name='model.safetensors', size=10**9)], size=10**9, model_type='multi_modality'), SUP, None); check('the catalog says it also when it knows only the type', told[0] == 'incompatible' and says(' '.join(told[1])) or told)
    st, why, kind = row('multi_modality'); check('the catalog says it before a download', st == 'incompatible' and says(' '.join(why)) or (st, why)); check('the catalog still offers the others', row('qwen3_vl')[0] == 'supported' or row('qwen3_vl'))
    gg = t / 'gguf'; gg.mkdir(); H['gguf'](gg / 'm.gguf'); (gg / 'config.json').write_text('{"model_type": "multi_modality", "vision_config": {}}'); r = D['inspect'](gg, dict(SUP, gguf=True), 48); check('a GGUF file is not stopped by it: llama.cpp needs none of these parts', r['verdict'] == 'passed' or r['findings'])
    check('each way a folder can name D1 is refused', all('program parts' in str(left(c)) for c in (dict(model_type='d1'), dict(model_type='d1_omni'), dict(model_type='d1_lfm3_vl'), dict(model_type='d1_lfm3_omni'), dict(model_type='lfm2_vl', auto_map=dict(AutoModel='modeling_d1.D1Model')), dict(model_type='lfm3_omni', architectures=['D1Model']))))
    check('an ordinary LFM2 picture model is not', left(dict(model_type='lfm2_vl', architectures=['Lfm2VlForConditionalGeneration'], auto_map={})) is None)
    check('capital letters change nothing', says(str(left(dict(model_type='Multi_Modality')))) or 'let through'); check('damaged settings do not stop the check', all(left(c) is None for c in ({}, dict(model_type=None), dict(model_type=7), [], None, dict(model_type='lfm3_vl', architectures=5, auto_map=[1]), dict(model_type='lfm3_vl', architectures=[None], auto_map=dict(AutoModel=3)))) or 'stopped')
    lists = {k: D.get(k, frozenset()) for k in ('LEFT_OUT', 'COPIES')}; pic = lambda k: left(dict(model_type=k, vision_config={})); lone = lambda k: left(dict(model_type=k))
    check('each kind on the two lists is refused as a picture model', len(lists['LEFT_OUT']) > 60 and len(lists['COPIES']) > 25 and not (no := [k for k in lists['LEFT_OUT'] | lists['COPIES'] if 'program parts' not in str(pic(k))]) or no)
    check('names with a hyphen too', all('program parts' in str(pic(k)) and lone(k) is None for k in ('lille-130m', 'nemotron-nas', 'phi-msft')) or 'let through')
    check('and as a text model only where mlx-lm has no part for it', not (odd := [k for k in lists['LEFT_OUT'] if 'program parts' not in str(lone(k))] + [k for k in lists['COPIES'] if lone(k)]) or odd)
    os.chdir(here)
# ---- the real libraries: every place that loads cv2, by reading them. A new place after a raised version must be looked at before it ships.
spec = importlib.util.find_spec('mlx_vlm')
if spec and spec.origin and here / 'build/runtime' in P(spec.origin).parents:
    top, inside = set(), set(); root = P(spec.origin).parent
    def walk(n, first, f):
        for c in ast.iter_child_nodes(n):
            if isinstance(c, ast.Import) and any(a.name.split('.')[0] == 'cv2' for a in c.names) or isinstance(c, ast.ImportFrom) and (c.module or '').split('.')[0] == 'cv2': (top if first else inside).add(f)
            walk(c, first and not isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)), f)
    for p in root.rglob('*.py'):
        s = p.read_bytes()
        if b'cv2' in s: walk(ast.parse(s), True, str(p.relative_to(root)))
    check('mlx-vlm loads cv2 at the start of the known files only', top == {'models/multi_modality/vision.py'} or top)
    known = {'utils.py', 'models/minicpm_ocr/processing_minicpm_ocr.py'}   # videos, drawing and kinds that do not chat; for MiniCPM-OCR see doctor.left_out
    check('and later, inside a function, in the known files only', inside == known or inside ^ known); check('OpenCV is not in the runtime', importlib.util.find_spec('cv2') is None or 'cv2 is there')
    gone = [x for x in ('mlx_vlm/decide.py', 'mlx_vlm/models/d1', 'mlx_vlm/models/d1_omni', 'mlx_vlm/models/d1_lfm3_vl', 'mlx_vlm/models/d1_lfm3_omni', 'mlx_vlm/models/sapiens2', 'transformers/models/sapiens2', 'transformers/models/tipsv2_dpt', 'reportlab/fonts', 'mlx_audio/ui', 'scipy/odr', 'scipy/.dylibs') if (root.parent / x).exists()]; check('nor are the other parts left out for their licence', not gone or gone)
    # what the app says must fit what is there: the two lists in doctor.py, licences/index.json and the folders of mlx-vlm and mlx-lm
    index = json.loads((here / 'licences/index.json').read_text()); names = {pathlib.PurePath(x).name for e in index['left_out'] for x in e['paths'] if x.startswith(('mlx_vlm/models/', 'transformers/models/')) and not x.endswith(('.py', '*'))} | {'d1', 'd1_omni', 'd1_lfm3_vl', 'd1_lfm3_omni'}
    env = dict(os.environ, HF_HUB_OFFLINE='1'); sup = json.loads(subprocess.run([sys.executable, '-I', str(here / 'modelcheck.py'), 'supported'], capture_output=True, text=True, env=env).stdout.splitlines()[-1]); lm, vlm = set(sup['lm']), set(sup['vlm'])
    remap = json.loads(subprocess.run([sys.executable, '-I', '-c', 'import json; from mlx_vlm.utils import MODEL_REMAPPING as m; print(json.dumps(m))'], capture_output=True, text=True, env=env).stdout.splitlines()[-1])
    small = {x.lower().replace('-', '_') for x in lm}; other = {a for a, b in remap.items() if b in names and a not in lm and b not in small}; text = {k for k in names if k in small}; text |= {a.replace('-', '_') for a, b in remap.items() if b in text}
    check('the app refuses the kinds that were taken out, and no others', lists['COPIES'] == text and lists['LEFT_OUT'] == names - text | other or (sorted(lists['COPIES'] ^ text), sorted(lists['LEFT_OUT'] ^ (names - text | other))))
    check('none of them is still in mlx-vlm, and no kind that is there is refused', not (bad := [k for k in vlm if pic(k) and k != 'multi_modality'] + sorted(names & vlm)) or bad)
    check('Ling 3 is a text model that still loads', 'bailing_hybrid' in lm or 'not in the list'); check('nothing that was left out is in the runtime', not (o := [str(f) for _, f in runpy.run_path(str(here / 'package/origins.py'))['gone'](here / 'build/runtime')]) or o[:5])
else: print('note  no built runtime here, so the libraries were not read')
print('PASS models that need a part left out of the app' if not failed else '%d FAILED' % failed); sys.exit(bool(failed))
