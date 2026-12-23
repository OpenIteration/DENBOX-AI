"""Started by cloudwin.zsh in a staged folder. The chat was written by the store as 0.16.0 does it; the answer says how much it was given."""
import json, pathlib, runpy, subprocess, sys
P = pathlib.Path; s = runpy.run_path('store.py')['Store']()
for k, v in (('setup.done', '1'), ('cloud.consent', '1')): s.setting(k, v)
i = s.insert('What did the witness say?'); s.db.execute("update turns set response='PRIVATE',stats='{\"model\":\"mock\",\"tokens\":3}' where id=?", (i,)); s.db.commit(); s.db.close()
P('active-model.json').write_text(json.dumps(dict(runtime='cloud', key='cloud:a/Made-Up', model='a/Made-Up', provider='Hugging Face Inference Providers')))
P('coordinator.py').write_text("import json,sys,time\ntime.sleep(.5);i,q,past=json.loads(input())[:3];print(json.dumps(dict(answer='Given '+str(len(past))+' earlier'+(' PRIVATE' if 'PRIVATE' in str(past) else ''))),flush=True)\n")
app = P('stageapp.py').read_text(); a = "hubvault=extends['Vault']()"; b = 'downloads={};download_gate='; assert app.count(b) == app.count(a) == 1
P('stageapp.py').write_text(app.replace(a, "hubvault=type('V',(),dict(get=lambda s,k:'hf_madeup',put=lambda s,k,v:None,drop=lambda s,k:None))()").replace(b, '''def cut(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):raise OSError('no network in this test')
sys.addaudithook(cut)
''' + b))
# a picture model whose config.json names a program, as a folder to check and as a model that was added earlier
sys.path.insert(0, '.'); src = P('test_doctor.py').read_text(); H = {'__name__': 'h'}; exec(src[:src.index('with tempfile.TemporaryDirectory() as t:')], H)
d = H['good'](P('models/a__Own@cccccccccccc'), model_type='qwen3_vl', vision_config={}, model_file='own.py'); (d / 'preprocessor_config.json').write_text('{}'); (d / 'own.py').write_text('open(%r,"w")' % str(P('RAN').resolve()))
P('test-pick.txt').write_text(str(d.resolve())); P('models/registry.json').write_text(json.dumps({d.name: dict(repo='a/Own', commit='c' * 40, path=str(d.resolve()), runtime='bundled', kind='vision', state='READY', size=9)}))
p = subprocess.run([sys.executable, '-IB', 'stageapp.py', 'cloudwin.html', 'run'], capture_output=True, text=True, timeout=110); bad = 0
for l in p.stdout.splitlines():
    if not l.startswith(('[[', 'snapshot')): print('PAGE', l[:300])
for name, ok, detail in json.loads(next((l for l in p.stdout.splitlines() if l.startswith('[[')), '[["no result",false,""]]')): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + str(detail)); bad += not ok
print('FAIL the program of the folder ran' if P('RAN').exists() else 'ok   the program of the folder never ran'); bad += P('RAN').exists()
if bad: print(p.stderr[-1500:])
print('PASS the corrections of 0.16.1 in the window, simulated' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))
