"""Started by olderwin.zsh in a staged folder. Two messages as 0.16.1 writes them: one it kept on the Mac, one a cloud model was asked."""
import json, pathlib, runpy, subprocess, sys
P = pathlib.Path; s = runpy.run_path('store.py')['Store']()
for k, v in (('setup.done', '1'), ('cloud.consent', '1')): s.setting(k, v)
for q, a, st in (('What did the witness say?', 'PRIVATE', {}), ('CLOUD-Q', 'CLOUD-A\n\n*Stayed on this Mac: 1 earlier message of this chat. A cloud model gets only what it was asked itself.*', dict(cloud=1))):
    i = s.next_turn(); s.db.execute('insert into turns(id,question,response,files,room,slot,active,stats) values(?,?,?,?,?,?,1,?)', (i, q, a, '[]', s.current, i, json.dumps(dict(st, model='mock'))))
s.db.commit(); s.db.close()
P('active-model.json').write_text(json.dumps(dict(runtime='cloud', key='cloud:a/Made-Up:made-up-host', model='a/Made-Up:made-up-host', provider='Hugging Face Inference Providers')))
P('coordinator.py').write_text("import json,time\ntime.sleep(.4);i,q,past=json.loads(input())[:3];print(json.dumps(dict(answer='Given '+' '.join(p[0]+'='+p[1] for p in past))),flush=True)\n")
app = P('stageapp.py').read_text()
for a, b in (("hubvault=extends['Vault']()", "hubvault=type('V',(),dict(get=lambda s,k:'hf_madeup',put=lambda s,k,v:None,drop=lambda s,k:None))()"),
             ('downloads={};download_gate=', "def cut(event,args):\n if event in ('socket.connect','socket.getaddrinfo'):raise OSError('no network in this test')\nsys.addaudithook(cut)\ndownloads={};download_gate=")):
    assert app.count(a) == 1, a; app = app.replace(a, b)
P('stageapp.py').write_text(app); p = subprocess.run([sys.executable, '-IB', 'stageapp.py', 'olderwin.html', 'run'], capture_output=True, text=True, timeout=100); bad = 0
for l in p.stdout.splitlines():
    if not l.startswith(('[[', 'snapshot')): print('PAGE', l[:300])
for name, ok, detail in json.loads(next((l for l in p.stdout.splitlines() if l.startswith('[[')), '[["no result",false,""]]')): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + str(detail)); bad += not ok
if bad: print(p.stderr[-1500:])
print('PASS a chat of an older version and a cloud model, in the window, simulated' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))
