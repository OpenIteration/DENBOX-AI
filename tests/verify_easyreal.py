"""The first start in the real window with a real model: one message in an empty data folder and no other press, the whole download, a lost connection, the app ended in the
middle, the checksums, the test answer, and the answer to that message. huggingface.co is a server on this Mac that
serves the real files of the model from a folder (read only); every other address is refused. Start with
    DENBOX_MODEL_FOLDER=<folder of mlx-community/Qwen3-VL-4B-Instruct-4bit> ./stage.command easyreal
The answers are real, so the marks of the test window say so. DENBOX_GPU_LOCK=<folder> is made while the model answers, when others share this Mac."""
import hashlib, http.server, json, os, pathlib, re, shutil, subprocess, sys, threading, time
http.server.socket.getfqdn = str   # no name lookup when it starts: GitHub's Macs take 35 s for it
os.environ['DENBOX_AUTOSTART'] = '1'   # tests/stage.py
# The revision is the real one, so the app holds the real files against the sizes and sums written in models.py (PINS).
P = pathlib.Path; REPO, SHA = 'mlx-community/Qwen3-VL-4B-Instruct-4bit', '2fd8dacbdb8f1e54b8c005f081ec5bf79c56376b'; SRC = P(os.environ['DENBOX_MODEL_FOLDER']); RATE = float(os.environ.get('DENBOX_TEST_RATE', 60e6)); P('project').mkdir(exist_ok=True)
files = {p.name: p for p in sorted(SRC.iterdir()) if p.is_file()}; asked = []


def digest(p, h):
    with p.open('rb') as f:
        for b in iter(lambda: f.read(1 << 24), b''): h.update(b)
    return h.hexdigest()


listing = json.dumps(dict(id=REPO, sha=SHA, cardData=dict(license='apache-2.0'), config=dict(model_type='qwen3_vl'), siblings=[dict(
    rfilename=n, size=p.stat().st_size, blobId=digest(p, hashlib.sha1(b'blob %d\0' % p.stat().st_size)), **(dict(lfs=dict(sha256=digest(p, hashlib.sha256()))) if p.stat().st_size > 10e6 else {})) for n, p in files.items()])).encode()
total = sum(p.stat().st_size for p in files.values())
away = lambda: P('project/hub').exists() and P('project/hub').read_text() == 'offline'


class Hub(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        row = dict(at=time.time(), path=self.path, range=self.headers.get('Range'), key=bool(self.headers.get('Authorization')), sent=0); asked.append(row)
        if away(): self.close_connection = True; return                       # the line is dead: nothing comes back
        if self.path.startswith('/api/models/' + REPO):
            self.send_response(200); self.send_header('Content-Length', str(len(listing))); self.end_headers(); self.wfile.write(listing); return
        p = files.get(self.path.split('/resolve/%s/' % SHA)[-1].split('?')[0]) if self.path.startswith('/%s/resolve/%s/' % (REPO, SHA)) else None
        if not p: self.send_error(404); return
        size, start = p.stat().st_size, int((self.headers.get('Range') or 'bytes=0-')[6:-1]); self.send_response(206 if start else 200)
        if start: self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, size - 1, size))
        self.send_header('Content-Length', str(size - start)); self.end_headers()
        with p.open('rb') as f:
            f.seek(start); began = time.time()
            while not away() and (b := f.read(1 << 20)):
                try: self.wfile.write(b)
                except OSError: return
                row['sent'] += len(b); time.sleep(max(0, row['sent'] / RATE - (time.time() - began)))
        self.close_connection = True


server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Hub); server.daemon_threads = True; threading.Thread(target=server.serve_forever, daemon=True).start()
def swap(f, a, b): s = P(f).read_text(); assert s.count(a) == 1, (f, a); P(f).write_text(s.replace(a, b))
# Only the address changes: huggingface.co is this server. Every request, redirect, range, retry and checksum is the app's own.
swap('models.py', 'return _opener.open(urllib.request.Request(url, headers=h), timeout=timeout)', "return _opener.open(urllib.request.Request(url.replace('https://huggingface.co', 'http://127.0.0.1:%d'), headers=h), timeout=timeout)" % server.server_port)
swap('stageapp.py', 'downloads={};download_gate=', """def refuse(event,args):
 if event in ('socket.connect','socket.getaddrinfo') and '127.0.0.1' not in repr(args):
  open('network-attempt','a').write(repr(args)[:200]+'\\n');raise OSError('The test blocks the network')
sys.addaudithook(refuse)
downloads={};download_gate=""")
rows = []


def part(name, limit):
    p = subprocess.Popen([sys.executable, '-I', 'stageapp.py', 'easyreal.html', name], stdout=-1, text=True, env=dict(os.environ, DENBOX_TEST_MARK='Test copy, real answers')); stop = threading.Timer(limit, p.kill); stop.start(); lines = []
    for l in p.stdout:
        lines.append(l.rstrip('\n'))
        if l.rstrip().endswith(' KILL'): p.kill()                             # the app is ended by force in the middle of the download
    stop.cancel(); p.wait(); out = '\n'.join(lines).replace(' KILL', ''); got = json.loads(next((l for l in out.splitlines() if l.startswith('[[')), '[["no result",false,""]]'))
    for l in out.splitlines():
        if not l.startswith(('[[', 'snapshot', 'TEST MARK')): print('PAGE', l[:300])
    rows.extend([name + ': ' + n, ok, d] for n, ok, d in got if n not in ('pressed', 'answered')); return {n: d for n, _, d in got}


queue = [0]   # seconds this test waited for others who use the model hardware: not time of the app
def shared(what):
    began = time.time(); lock = os.environ.get('DENBOX_GPU_LOCK')
    if not lock: return what()
    for _ in range(300):
        try: os.mkdir(lock); break
        except FileExistsError: time.sleep(2)
    else: sys.exit('Somebody else uses the model hardware. Nothing was run.')
    queue[0] = time.time() - began
    try: return what()
    finally: os.rmdir(lock)


assert not P('models').exists() and not P('history.db').exists() and not P('active-model.json').exists()
one = part('first', 170); begun = len(asked); sent = sum(r['sent'] for r in asked)
rows.append(['first: only this model was asked for, after the press, without a key', bool(asked) and all(REPO in r['path'] and not r['key'] and r['at'] * 1000 >= float(one.get('pressed', 'inf')) for r in asked), asked[:2]])
rows.append(['first: the app was ended in the middle of the download', 0 < sent < total, [sent, total]])
if not 0 < sent < total: print(rows); sys.exit('The first part did not get far enough. The model was not used.')
two = shared(lambda: part('again', 300)); later = asked[begun:]; big = [r for r in later if r['path'].endswith('model.safetensors')]
rows.append(['again: it went on where it stopped', bool(big) and big[0]['range'] and int(big[0]['range'][6:-1]) > 0 and sum(r['sent'] for r in asked) < total * 1.02, [big, sum(r['sent'] for r in asked), total]])
reg = json.loads(P('models/registry.json').read_text()); e = next(iter(reg.values()), {}); here = P(e.get('path') or 'nothing')
rows.append(['again: the files here are the files there', here.is_dir() and all((here / n).stat().st_size == p.stat().st_size for n, p in files.items() if (here / n).exists()) and digest(here / 'model.safetensors', hashlib.sha256()) == digest(files['model.safetensors'], hashlib.sha256()), sorted(p.name for p in here.iterdir()) if here.is_dir() else ''])
rows.append(['no other connection was tried', not P('network-attempt').exists(), P('network-attempt').read_text() if P('network-attempt').exists() else ''])
bad = 0
for name, ok, detail in rows: print(('ok   ' if ok else 'FAIL ') + name, '| %s' % (detail,) if detail or not ok else ''); bad += not ok
if 'pressed' in one and 'answered' in two: print('From the press to the answer: %.0f s, with %.0f MB/s from the stand-in, a lost connection and a restart (without %.0f s in which the test waited for others)' % ((float(two['answered']) - float(one['pressed'])) / 1000 - queue[0], RATE / 1e6, queue[0]))
print('test answer:', json.dumps(e.get('check'))[:600]); shutil.rmtree('models', ignore_errors=True)   # the copy that this test made
print('PASS the first start with a real model' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))
