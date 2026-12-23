"""Started by routewin.zsh in a staged folder: the model that answers, shown and chosen in the real window. The models are made-up folders and
the worker is a stand-in that says which model it was told, so what is compared here is the real page, the real app and the real record."""
import json, os, pathlib, subprocess, sys
P = pathlib.Path; reg = {}
for name, kind, gb in (('Alpha-8B', 'text', 5), ('Beta-4B', 'text', 3), ('Vista-4B', 'vision', 3), ('Whale-900B', 'text', 900)):
    key = 'org__%s@%s' % (name, name[0].lower().replace('l', 'a').replace('v', 'c').replace('w', 'd') * 12); d = P('models', key); d.mkdir(parents=True); (d / 'config.json').write_text('{"model_type":"llama"}')
    reg[key] = dict(repo='org/' + name, commit='1' * 40, state='READY', size=gb * 2**30, runtime='bundled', kind=kind, path=str(d))
P('models/registry.json').write_text(json.dumps(reg)); first = next(iter(reg)); P('active-model.json').write_text(json.dumps(dict(key=first, **{k: reg[first][k] for k in ('runtime', 'path', 'kind', 'repo', 'commit')})))
P('coordinator.py').unlink(); P('coordinator.py').write_text("import json,os,time\ntime.sleep(1);input();m=os.environ.get('HARBOR_MODEL');print(json.dumps(dict(answer='Asked '+(json.loads(m)['repo'] if m else 'the usual model')+'.')),flush=True)\n")
# Vista passed the tool test, which a coding task asks for; of the others nothing is known
s = P('stageapp.py').read_text(); n = "downloads={};download_gate="; assert s.count(n) == 1
P('stageapp.py').unlink(); P('stageapp.py').write_text(s.replace(n, "_look=hub.TESTED['look'];hub.TESTED['look']=lambda k,e:(lambda v:dict(v,can=dict(v['can'],tools=True)) if 'Vista' in str(k) else v)(_look(k,e))\n" + n))
p = subprocess.run([sys.executable, '-IB', 'stageapp.py', 'routewin.html', 'run'], capture_output=True, text=True, timeout=110); bad = 0
for l in p.stdout.splitlines():
    if not l.startswith(('[[', 'snapshot')): print('PAGE', l[:300])
for name, ok, detail in json.loads(next((l for l in p.stdout.splitlines() if l.startswith('[[')), '[["no result",false,""]]')): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + str(detail)); bad += not ok
if bad: print(p.stderr[-1500:])
print('PASS the model that answers, in the window, simulated' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))
