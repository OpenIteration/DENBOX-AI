"""Other AI programs and a cloud model in the real window, against stand-ins (tests/fakeserver.py and one below): Ollama, LM Studio and
Hugging Face are not used. Start with ./stage.command servers. Nothing leaves this Mac: Hugging Face lookups answer empty."""
import json, pathlib, subprocess, sys
sys.path.insert(0, '.'); from fakeserver import Fake
app = pathlib.Path('stageapp.py'); src = app.read_text(); assert src.count("   elif op=='recommend':") == 1
src = src.replace("hubvault=extends['Vault']()", "hubvault=extends['Vault'](str(pathlib.Path('servers.keychain').resolve()))"); assert 'servers.keychain' in src   # never the owner's Keychain
app.write_text(src.replace("   elif op=='recommend':", "   elif op=='recommend':reply(dict(listing(),recommended=[]))\n   elif op in ('search','cloudmodels'):reply(dict(rows=[]))\n   elif False:"))
# The address of another computer (192.0.2.7 is kept for examples) and that of the cloud lead to stand-ins on this Mac.
import http.server, runpy, threading
def swap(f, a, b): p = pathlib.Path(f); s = p.read_text(); assert s.count(a) == 1, a; p.write_text(s.replace(a, b))
cloud = []
class Cloud(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        cloud.append((json.loads(self.rfile.read(int(self.headers['Content-Length']))), self.headers.get('Authorization'))); self.send_response(200); self.end_headers()
        self.wfile.write(b'data: ' + json.dumps(dict(choices=[dict(delta=dict(content='A made-up cloud answer.'))])).encode() + b'\n\ndata: [DONE]\n\n')
http.server.socket.getfqdn = str   # no name lookup when it starts: GitHub's Macs take 35 s for it
web = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Cloud); threading.Thread(target=web.serve_forever, daemon=True).start()
swap('servers.py', 'http.client.HTTPConnection(u.hostname, u.port,', "http.client.HTTPConnection('127.0.0.1' if u.hostname == '192.0.2.7' else u.hostname, u.port,")
swap('cloud.py', "'https://router.huggingface.co/v1/chat/completions'\n", "'http://127.0.0.1:%d/v1/chat/completions'\n" % web.server_port)
token = 'hf_' + 'MadeUpTokenForThisTest0123456789'; runpy.run_path('extend.py')['Vault'](str(pathlib.Path('servers.keychain').resolve())).put('huggingface', token)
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
rows += [['%s elsewhere: only the message with a yes arrived, once' % f.kind, [sum(t in json.dumps(b) for _, _, b, _ in f.seen) for t in ('Elsewhere yes', 'Elsewhere no')] == [1, 0], f.paths()] for f in fakes]
rows.append(['cloud: only the message with a yes arrived, once, with the key', len(cloud) == 1 and 'Cloud yes' in json.dumps(cloud[0][0]) and 'Cloud no' not in json.dumps(cloud) and cloud[0][1] == 'Bearer ' + token, cloud])
rows.append(['the key is in no file of the data folder', not any(k.encode() in p.read_bytes() for k in (keys['lmstudio'], token) for p in pathlib.Path('.').glob('*.json') if p.name != 'servers.html'), ''])
after = [r for r in json.loads(tested.FILE.read_text())['rows'] if 'Stale' in r['key']]; rows_ok = [r['ok'] for r in after]
rows.append(['the failed test is on record for the present engine version', rows_ok == [True, False] and after[1]['version'] != after[0]['version'], after])
bad = 0
for name, ok, detail in rows: print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); bad += not ok
print('PASS connected programs, simulated' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))
