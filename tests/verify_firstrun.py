"""The first start in the real window: from one press to the first answer, with a lost connection, the app ended in the middle, a model that fails its test, a
model that is gone, a full disk and a small Mac.
Hugging Face, the models and the engine are made up; every other connection is refused. Start with ./stage.command firstrun."""
import hashlib, json, os, pathlib, shutil, subprocess, sys, threading, time
P = pathlib.Path; P('project').mkdir(exist_ok=True)
def swap(f, a, b): s = P(f).read_text(); assert s.count(a) == 1, (f, a); P(f).write_text(s.replace(a, b))
os.environ['DENBOX_AUTOSTART'] = '1'   # tests/stage.py
swap('stageapp.py', ' try:\n  for room,text in typed.items():', " try:\n  if pathlib.Path('project/full').exists() and pathlib.Path('project/full').read_text():raise sqlite3.OperationalError('database or disk is full')\n  for room,text in typed.items():")
swap('stageapp.py', 'downloads={};download_gate=', """def refuse(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  open('network-attempt','a').write(repr(args)[:200]+'\\n');raise OSError('The test blocks the network')
sys.addaudithook(refuse)
_manage=store.manage
def full(x):
 if x.get('action')=='draft' and pathlib.Path('project/full').exists() and pathlib.Path('project/full').read_text():raise sqlite3.OperationalError('database or disk is full')
 return _manage(x)
store.manage=full
downloads={};download_gate=""")
swap('stageapp.py', "costly=thismac['costly'];", "thismac=dict(thismac,chip=lambda:dict(cores=40,limit=36.0,system=27));costly=lambda:pathlib.Path('project/dear').read_text() if pathlib.Path('project/dear').exists() else '';")   # what macOS says about the connection is made up too
# A made-up Hugging Face inside models.py: it writes down who asked for what and when, and sends a small model slowly.
P('models.py').write_text(P('models.py').read_text() + '''

import io as _io
_SHA = 'd' * 40; _head = json.dumps({'t': {'dtype': 'U8', 'shape': [24 << 20], 'data_offsets': [0, 24 << 20]}}).encode()
_FILES = {'config.json': b'{"model_type": "qwen3", "num_hidden_layers": 2, "num_key_value_heads": 2, "head_dim": 8}', 'tokenizer.json': b'{"version": "1.0", "model": {"vocab": {"a": 0}}}', 'model.safetensors': len(_head).to_bytes(8, 'little') + _head + bytes(24 << 20)}
class _Slow(_io.BytesIO):
    def read(self, n=-1):
        time.sleep(.6 if n == 1 << 20 else 0)
        if n == 1 << 20 and pathlib.Path('project/hub').exists() and pathlib.Path('project/hub').read_text() == 'offline': raise ConnectionResetError('made up')
        return super().read(n)
def _get(url, token=None, timeout=20, headers=None):
    how = pathlib.Path('project/hub').read_text() if pathlib.Path('project/hub').exists() else ''
    with open('asked.log', 'a') as f: f.write(json.dumps([time.time(), url, bool(token)]) + '\\n')
    if how == 'offline': raise HubError('No connection to Hugging Face. Check your internet connection and try again.', retry=True)
    if how == 'gone' and '/api/models/' in url: raise HubError('That model or file was not found.', status=404)
    start = int((headers or {}).get('Range', 'bytes=0-')[6:-1])
    if '/api/models/' in url: body = json.dumps(dict(id=url.split('/api/models/')[1].split('/revision')[0], sha=_SHA, siblings=[dict(rfilename=n, size=len(b) + (how == 'other'), lfs=dict(sha256=hashlib.sha256(b).hexdigest())) for n, b in _FILES.items()], cardData=dict(license='apache-2.0'), config=dict(model_type='qwen3'))).encode()
    else: body = _FILES[url.split('/resolve/%s/' % _SHA)[1]][start:]
    r = _Slow(body); r.status = 206 if start else 200; r.headers = {'Content-Range': 'bytes %d-%d/%d' % (start, start + len(body) - 1, start + len(body))} if start else {}; return r
PINS = {r: (_SHA, '\\n'.join('%s %d %s' % (n, len(b), hashlib.sha256(b).hexdigest()) for n, b in _FILES.items())) for r in PINS}
def _told(name, usual): p = pathlib.Path('project', name); return float(p.read_text()) * 2**30 if p.exists() and p.read_text() else usual
_memory = memory_gb
def memory_gb(): return _told('memory', _memory() * 2**30) / 2**30
_usage = shutil.disk_usage; shutil.disk_usage = lambda p: __import__('types').SimpleNamespace(free=_told('free', 500 * 2**30))   # the real module of this process: the app asks it too
''')
P('modelcheck.py').write_text('''import json, pathlib, sys, time
if sys.argv[1] == 'supported': print(json.dumps(dict(lm=['qwen3'], vlm=[]))); sys.exit()
time.sleep(1.5); f = pathlib.Path('project/load-fails'); bad = f.exists() and f.read_text() or 'VL' in sys.argv[3] and pathlib.Path('project/vl-fails').exists()
if bad: print(json.dumps(dict(ok=False, error='MemoryError: a made-up failure of the load'))); sys.exit(1)
for what in sys.argv[2].split(','):
    if what != 'picture': print(json.dumps(dict(what=what, ok=True, load_s=1, tokens_per_s=9.0, peak_gb=1.0, kind='text')), flush=True)
''')
# The answer goes the real way (coordinator.py, q4run, worker4.py, qwen.py) up to the engine.
P('mlxengine.py').write_text('''import pathlib, time, types
class Model:
    sees = False; processor = None
    def stream(self, messages, limit, temperature=0.0, think=False, images=()):
        out = 'A made-up answer: the tide follows the moon.'.split(' ')
        for i, w in enumerate(out): time.sleep(.05); yield types.SimpleNamespace(text=w + ' ', count=i + 1, generation_tps=20.0, prompt_tokens=9, cut=False)
    def room(self, limit): return 100000 + limit   # the real engines tell how much a chat may hold
    def close(self): pass
def load(*a, **k):
    time.sleep(1.5); f = pathlib.Path('project/answer-fails')
    if f.exists() and f.read_text(): raise MemoryError('a made-up failure of the load')
    return Model()
''')
P('resources.py').write_text(P('resources.py').read_text() + '''\ndef enough(*a): return not (os.path.exists('project/tight') and open('project/tight').read())
def admit(who, amount):
    if not enough(): raise RuntimeError('%s needs about %.1f GB of free memory, and 1.0 GB is free now. Close other apps and try again, or choose a smaller model in Preferences, Models.' % (who, amount))
''')   # the engine is made up, so the memory that is free on this Mac does not matter
made = P('project/My model'); made.mkdir(); (made / 'config.json').write_text('{"model_type": "qwen3"}'); (made / 'tokenizer.json').write_text('{"version": "1.0", "model": {"vocab": {"a": 0}}}')
h = json.dumps({'t': {'dtype': 'U8', 'shape': [4096], 'data_offsets': [0, 4096]}}).encode(); (made / 'model.safetensors').write_bytes(len(h).to_bytes(8, 'little') + h + bytes(4096))
broken = P('project/Broken model'); broken.mkdir(); (broken / 'config.json').write_text('{"model_type": "qwen3"}')
page = P('firstrun.html'); page.write_text(page.read_text().replace('FOLDERS_HERE', json.dumps([str(broken.resolve()), str(made.resolve())])))
rows, asked = [], lambda: [json.loads(l) for l in P('asked.log').read_text().splitlines()] if P('asked.log').exists() else []


def part(name):
    p = subprocess.Popen([sys.executable, '-I', 'stageapp.py', 'firstrun.html', name], stdout=-1, text=True); lines = []; limit = threading.Timer(240, p.kill); limit.start()
    for l in p.stdout:
        lines.append(l.rstrip('\n'))
        if l.rstrip().endswith(' KILL'): p.kill()     # the app is ended by force in the middle of the download
    limit.cancel(); p.wait(); out = '\n'.join(lines).replace(' KILL', '')
    got = json.loads(next((l for l in out.splitlines() if l.startswith('[[')), '[["no result",false,""]]')); rows.extend([name + ': ' + n, ok, d] for n, ok, d in got if n != 'pressed')
    for n, ok, d in got:
        if not ok: print('PART %s FAIL %s | %s' % (name, n, d), flush=True)   # at once: a later part may not come so far
    for l in out.splitlines():
        if not l.startswith(('[[', 'snapshot', 'TEST MARK')): print('PAGE', l[:300])
    rows.append([name + ': the window is marked as a test copy', 'TEST MARK True' in out, out[:200]])
    return out, next((float(d) / 1000 for n, _, d in got if n == 'pressed'), None)


def fresh():
    for f in ('history.db', 'active-model.json', 'asked.log'): P(f).unlink(missing_ok=True)
    shutil.rmtree('models', ignore_errors=True)


part('own'); rows.append(['own: huggingface.co was never asked', not asked(), asked()[:3]]); fresh()
_, _ = part('sent'); log = asked(); rows.append(['sent: huggingface.co was asked about this model only, once by the message and once by the press', len([u for _, u, _ in log if '/api/models/' in u]) == 2 and all('mlx-community/Qwen3-VL-4B-Instruct-4bit' in u and not k for _, u, k in log), log]); fresh()
part('other'); log = asked(); rows.append(['other: only the known revision was asked for, and no file', bool(log) and all('/revision/' + 'd' * 40 in u for _, u, _ in log), log]); fresh()
_, pressed = part('start'); log = asked(); rows.append(['start: huggingface.co was asked only after the message, about this model only, without a key', bool(log) and pressed and all(t >= pressed - .05 and 'mlx-community/Qwen3-VL-4B-Instruct-4bit' in u and not k for t, u, k in log), log[:2] + [pressed]])
before = len(log); part('again'); more = asked()[before:]; rows.append(['again: it went on where it stopped, with the same model', bool(more) and all('Qwen3-VL-4B' in u for _, u, _ in more) and P('active-model.json').exists(), more])
shutil.rmtree(next(P('models').glob('*Qwen3-VL*'))); part('gone'); fresh(); P('project/vl-fails').unlink(missing_ok=True)
part('pause'); part('paused'); part('full'); part('kept')
out, _ = part('lost'); rows.append(['lost: quitting on a full disk asks first and says why', 'QUIT? The message you typed could not be saved' in out and 'disk is full' in out, out[-300:]])
P('project/full').unlink(missing_ok=True); fresh(); part('phone'); fresh(); part('tight'); fresh(); P('project/free').write_text('2'); part('room'); fresh(); P('project/memory').write_text('8'); part('small'); P('project/memory').unlink(); rows.append(['small: nobody was asked', not asked(), asked()[:2]])
rows.append(['no other connection was tried', not P('network-attempt').exists(), P('network-attempt').read_text() if P('network-attempt').exists() else ''])
bad = 0
for name, ok, detail in rows: print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); bad += not ok
print('PASS the first start, simulated' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))
