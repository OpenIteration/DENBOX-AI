"""A task that DENBOX does alone, in the real window with a real model: the card, the work, the file, pause, stop, the app ended by force and going on. The web is made up
(madeupweb.py, on this Mac), and every address outside this Mac is refused. Start with
    DENBOX_MODEL_FOLDER=<folder of mlx-community/Qwen3-VL-4B-Instruct-4bit> ./stage.command workreal
Hold the lock of the graphics chip while it runs, when others share this Mac."""
import json, os, pathlib, sqlite3, subprocess, sys, threading
P = pathlib.Path; SRC = P(os.environ['DENBOX_MODEL_FOLDER']).resolve(); REPO, SHA = 'mlx-community/Qwen3-VL-4B-Instruct-4bit', '2fd8dacbdb8f1e54b8c005f081ec5bf79c56376b'
P('project').mkdir(exist_ok=True); P('models').mkdir(exist_ok=True); key = REPO.replace('/', '__') + '@' + SHA[:12]   # as after a download, but the files stay where they are and are only read
e = dict(repo=REPO, commit=SHA, path=str(SRC), runtime='bundled', kind='vision', size=sum(p.stat().st_size for p in SRC.iterdir() if p.is_file()), state='READY')
P('models/registry.json').write_text(json.dumps({key: e})); P('active-model.json').write_text(json.dumps(dict(key=key, **{k: e.get(k) for k in ('runtime', 'path', 'kind', 'repo', 'commit', 'blind')})))
s = P('stageapp.py').read_text(); at = 'downloads={};download_gate='; assert s.count(at) == 1
P('stageapp.py').write_text(s.replace(at, """def refuse(event,args):
 if event in ('socket.connect','socket.getaddrinfo') and '127.0.0.1' not in repr(args):
  open('network-attempt','a').write(repr(args)[:200]+'\\n');raise OSError('The test blocks the network')
sys.addaudithook(refuse)
_made=runpy.run_path('madeupweb.py');_town=_made['Town'](_made['WORLD'],slow=.2);works.web=_town.web
downloads={};download_gate="""))
rows = []


def part(name, limit):
    p = subprocess.Popen([sys.executable, '-I', 'stageapp.py', 'workreal.html', name], stdout=-1, text=True, env=dict(os.environ, DENBOX_TEST_MARK='Test copy, real answers')); stop = threading.Timer(limit, p.kill); stop.start(); lines = []
    for l in p.stdout:
        lines.append(l.rstrip('\n'))
        if l.rstrip().endswith(' KILL'): p.kill()   # the app is ended by force in the middle of a task
    stop.cancel(); p.wait(); out = '\n'.join(lines).replace(' KILL', ''); got = json.loads(next((l for l in out.splitlines() if l.startswith('[[')), '[["no result",false,""]]'))
    for l in out.splitlines():
        if not l.startswith(('[[', 'snapshot', 'TEST MARK')): print('PAGE', l[:300])
    rows.extend([name + ': ' + n, ok, d] for n, ok, d in got)


part('first', 600); part('again', 400)
db = sqlite3.connect('history.db'); runs = db.execute('select id,state,answer from agent_runs order by id').fetchall()
rows.append(['the first task is done and its file is there', bool(runs) and runs[0][1] == 'done' and (f := P('checkpoints/%d/work' % runs[0][0])).is_dir() and any(f.rglob('weights.csv')), runs[:1]])
for f in P('checkpoints').rglob('*.csv'): print('FILE', f, '|', f.read_text()[:600])
rows.append(['no other connection was tried', not P('network-attempt').exists(), P('network-attempt').read_text() if P('network-attempt').exists() else ''])
bad = 0
for name, ok, detail in rows: print(('ok   ' if ok else 'FAIL ') + name, '| %s' % (detail,) if detail or not ok else ''); bad += not ok
print('states:', [r[:2] for r in runs]); print('PASS a task done alone, with a real model' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))
