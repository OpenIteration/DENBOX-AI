"""A new customer in the real window: no runtime, model or engines besides the app's own. Start with ./stage.command fresh.
Downloads a real model from Hugging Face; the second part runs with HTTPS blocked by an unreachable proxy.
`./stage.command newcomer` is the part before any download, with every connection refused inside the app."""
import json, os, pathlib, subprocess, sys
os.environ['DENBOX_AUTOSTART'] = '1'   # tests/stage.py
bad = 0
parts = ('newcomer',) if sys.argv[1:] == ['newcomer'] else ('first', 'second')
if parts == ('newcomer',):   # a connection attempt is refused and recorded
    p = pathlib.Path('stageapp.py'); s = p.read_text(); assert s.count('downloads={};download_gate=') == 1
    p.write_text(s.replace('downloads={};download_gate=', """def refuse(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  pathlib.Path('network-attempt').touch();raise OSError('The test blocks the network')
sys.addaudithook(refuse)
downloads={};download_gate="""))
for part in parts:
    env = dict(os.environ, **({'https_proxy': 'http://127.0.0.1:9', 'HTTPS_PROXY': 'http://127.0.0.1:9'} if part != 'first' else {}))
    out = subprocess.run([sys.executable, '-I', 'stageapp.py', 'fresh.html', part], stdout=-1, text=True, timeout=5400, env=env).stdout
    lines = [l for l in out.splitlines() if not l.startswith('snapshot')]
    result = next((l for l in lines if l.startswith('[[')), '[["no result",false,""]]')
    for extra in lines:
        if extra != result: print('PAGE', extra[:300])
    for name, ok, detail in json.loads(result):
        print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + detail); bad += not ok
if parts[0] == 'first':
    reg = json.loads(pathlib.Path('models/registry.json').read_text())
    print('registry', {k: (v['state'], v.get('check')) for k, v in reg.items()})
print('PASS ' + '+'.join(parts) if not bad else f'{bad} FAILED'); sys.exit(bool(bad))
