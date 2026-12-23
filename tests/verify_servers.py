"""Other AI programs in the real window, against stand-ins (tests/fakeserver.py): Ollama and LM Studio are not run. Start with
./stage.command servers. Nothing leaves this Mac: Hugging Face lookups answer empty."""
import json, pathlib, subprocess, sys
sys.path.insert(0, '.'); from fakeserver import Fake
app = pathlib.Path('stageapp.py'); src = app.read_text(); assert src.count("   elif op=='recommend':") == 1
src = src.replace("hubvault=extends['Vault']()", "hubvault=extends['Vault'](str(pathlib.Path('servers.keychain').resolve()))"); assert 'servers.keychain' in src   # never the owner's Keychain
app.write_text(src.replace("   elif op=='recommend':", "   elif op=='recommend':reply(dict(listing(),recommended=[]))\n   elif op=='search':reply(dict(rows=[]))\n   elif False:"))
import servers
# Three made-up models: all tests passed, a result of an older engine, and a failed tool test. Their files hold no model.
import tested
made = {}; P = pathlib.Path; P('models').mkdir(exist_ok=True)
for n, c in (('Proven', 'a'), ('Stale', 'b'), ('Partial', 'c')):
    k = 'made__%s@%s' % (n, c * 12); (P('models') / k).mkdir(); (P('models') / k / 'config.json').write_text('{"model_type": "nothing"}')
    made[k] = dict(repo='made/' + n, commit=c * 40, path='models/' + k, runtime='bundled', kind='text', size=1000, state='READY', unpaired='The picture part x.gguf is not used. It was a test.' if n == 'Stale' else None); assert tested.record(k, made[k], tested.identity(k, made[k]), dict(ok=True, load_s=1, tokens_per_s=1, peak_gb=1))
for n, w, ok in (('Proven', 'structured', True), ('Proven', 'tools', True), ('Partial', 'tools', False)): k = next(k for k in made if n in k); assert tested.record(k, made[k], tested.identity(k, made[k], what=w), dict(ok=ok, why='' if ok else 'It wrote about the tool instead of calling it.'))
P('models/registry.json').write_text(json.dumps(made)); v = json.loads(tested.FILE.read_text()); v['rows'][1]['version'] = 'mlx 0.1, mlx-lm 0.1, transformers 0.1'; tested.FILE.write_text(json.dumps(v))
fakes = [Fake(k) for k in servers.KINDS]; model = dict(ollama='llama3.2:latest', lmstudio='qwen/qwen3-8b')
keys = dict(lmstudio='lm-test-key-1'); fakes[1].token = keys['lmstudio']
closed = Fake('ollama'); closed.close()
page = pathlib.Path('servers.html'); page.write_text(page.read_text().replace('REQUEST_JSON', json.dumps([dict(kind=f.kind, name=servers.KINDS[f.kind]['name'], at=f.at, model=model[f.kind], closed=closed.at, key=keys.get(f.kind, '')) for f in fakes])))
out = subprocess.run([sys.executable, '-I', 'stageapp.py', 'servers.html', 'run'], stdout=-1, text=True, timeout=300).stdout
rows = json.loads(next((l for l in out.splitlines() if l.startswith('[[')), '[["no result",false,""]]'))
for l in out.splitlines():
    if not l.startswith(('[[', 'snapshot')): print('PAGE', l[:300])
rows += [['%s: the chat reached only the program that was chosen' % f.kind, sum('Hello from the test' in json.dumps(b) for _, _, b, _ in f.seen) >= 1, f.paths()] for f in fakes]
rows.append(['the key is in no file of the data folder', not any(keys['lmstudio'].encode() in p.read_bytes() for p in pathlib.Path('.').glob('*.json') if p.name != 'servers.html'), ''])
after = [r for r in json.loads(tested.FILE.read_text())['rows'] if 'Stale' in r['key']]; rows_ok = [r['ok'] for r in after]
rows.append(['the failed test is on record for the present engine version', rows_ok == [True, False] and after[1]['version'] != after[0]['version'], after])
bad = 0
for name, ok, detail in rows: print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); bad += not ok
print('PASS connected programs, simulated' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))
