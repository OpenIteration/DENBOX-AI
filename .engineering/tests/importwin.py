"""Started by importwin.zsh in a staged folder: a model with a missing shard is added in the real window: refused, the shard put back, Check
again, added. The folders are made up and the test of the model is a stand-in that always passes; the check of the files is the real one."""
import json, os, pathlib, subprocess, sys
P = pathlib.Path; T = P('test_doctor.py').read_text(); H = {'__name__': 'helpers'}; exec(T[:T.index('with tempfile.TemporaryDirectory() as t:')], H)
d = H['good'](P('Garden-4B').resolve()); (d / 'model.safetensors').unlink()
for i in (1, 2): H['st'](d / ('model-%05d-of-00002.safetensors' % i), {'t%d' % i: ('F32', [256])})
P('late').mkdir(); (d / 'model-00002-of-00002.safetensors').rename('late/shard')
o = H['good'](P('Own-Code').resolve(), model_file='own.py'); (o / 'own.py').write_text('open(%r,"w").write("x")' % str(P('RAN').resolve()))
l = H['good'](P('Linked').resolve()); (l / 'README.md').unlink(); P('late/other').write_text('x'); (l / 'README.md').symlink_to(P('late').resolve() / 'other')
P('modelcheck.py').unlink(); P('modelcheck.py').write_text("import json,sys\nprint(json.dumps(dict(lm=['qwen3'],vlm=[]) if sys.argv[1]=='supported' else dict(ok=True,kind='text',load_s=0.1,peak_gb=1)))\n")
s = P('stageapp.py').read_text(); a = "  if action=='harness':\n"; assert s.count(a) == 1
P('stageapp.py').write_text(s.replace(a, a + "   if x.get('late'):os.rename('late/shard',x['late']);send({'notice':'shard back'})\n"))
P('importwin.html').write_text(P('importwin.html').read_text().replace('ROOT', str(P().resolve())))
p = subprocess.run([sys.executable, '-IB', 'stageapp.py', 'importwin.html', 'run'], capture_output=True, text=True, timeout=110); bad = 0
for x in p.stdout.splitlines():
    if not x.startswith(('[[', 'snapshot')): print('PAGE', x[:300])
for name, ok, detail in [*json.loads(next((x for x in p.stdout.splitlines() if x.startswith('[[')), '[["no result",false,""]]')), ['the code in the folder never ran', not P('RAN').exists(), '']]:
    print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + str(detail)); bad += not ok
if bad: print(p.stderr[-1500:])
print('PASS adding a model from a folder, in the window, simulated' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))
