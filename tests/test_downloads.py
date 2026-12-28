"""Downloads of GGUF variants, and what holds for every format: only files that are the published ones are installed, and a download goes on
only with the revision and the files it began with. A stand-in for Hugging Face answers from memory (.engineering/tests/download/fakehub.py)."""
import contextlib, errno, hashlib, http.client, io, json, os, pathlib, re, socket, struct, sys, tempfile, threading, time, types, urllib.error
sys.dont_write_bytecode = True; here = pathlib.Path.cwd(); P = pathlib.Path; sys.path.insert(0, str(here / '.engineering/tests/download'))
import fakehub
from fakehub import COMMIT, MIB
src = (here / 'tests/test_doctor.py').read_text(); space = dict(struct=struct); exec(src[src.index('def gguf('):src.index('with tempfile.TemporaryDirectory()')], space); write = space['gguf']   # its writer of small GGUF files
NUMBERS = {'llama.context_length': 8192, 'llama.block_count': 2, 'llama.attention.head_count': 4, 'llama.attention.head_count_kv': 4, 'llama.embedding_length': 32}
REPO, SUP = 'maker/Tiny-GGUF', dict(lm={'qwen3'}, vlm=set(), gguf=True); GB = 2**30


def make(name, **how):
    p = P('make.gguf'); write(p, **how); data = p.read_bytes(); p.unlink(); return data


class World:
    """A new folder for models, and a repository with the files given."""
    def __init__(self, files, arch='llama', more=None):
        self.dir = P(tempfile.mkdtemp(dir=base)); os.chdir(self.dir)
        for f in here.glob('*.py'): (self.dir / f.name).symlink_to(f)
        self.m, self.hub, self.sleeps = fakehub.load(here / 'models.py'); self.files = files; self.hub.files = files; self.sha, self.arch, self.more, self.free = COMMIT, arch, more or {}, 500 * GB
        self.m.shutil.disk_usage = lambda p: types.SimpleNamespace(free=self.free); self.m.memory_gb = lambda: 32.0; files_only = self.hub.get; self.urls = []; self.m.ROOT.mkdir()
        def get(url, token=None, timeout=20, headers=None):
            self.urls.append(url)
            if '/api/models/' in url:
                row = lambda n, b: dict(rfilename=n, size=len(b), blobId=hashlib.sha1(b'blob %d\0' % len(b) + b).hexdigest(), **({} if n.endswith('.json') else dict(lfs=dict(sha256=hashlib.sha256(b).hexdigest()))))
                return io.BytesIO(json.dumps(dict(dict(id=REPO, sha=self.sha, gated=False, cardData=dict(license='mit'), gguf=dict(architecture=self.arch), siblings=[row(n, b) for n, b in self.files.items()]), **self.more)).encode())
            return files_only(url, token, timeout, headers)
        self.m._get = get
    def start(self, variant, commit='main', on_event=None):
        info = self.m.details(REPO, commit); r = fakehub.Run(self.m, self.hub, self.sleeps, {}, on_event); r.d = self.m.Download(self.m.pick(info, variant, SUP), r._emit); r.d.stop = fakehub.QuickEvent(); return r
    def go(self, *a, **k): return self.start(*a, **k).go()
    def row(self, r): return self.m.registry()[r.d.key]
    def pause_at(self, name, n, variant, how='paused'):
        self.hub.plan[name] = [('ok', n, lambda: self.now.d.pause(how))]; self.now = self.start(variant); return self.now.go()


def big(**how): return make('x', more=NUMBERS, names=['t'], dims=(MIB // 2,), **how)[:-32] + bytes(2 * MIB)   # one tensor of 2 MiB
def refused(what, *words):
    try: what()
    except Exception as e: assert all(w in str(e) for w in words), (str(e), words); return
    raise AssertionError('not refused: %s' % (words,))
def no_trace(w, r): assert not r.d.final.exists() and w.row(r)['state'] != 'INSTALLED' and not w.m.installed(), w.row(r)


with tempfile.TemporaryDirectory(prefix='downloads-') as base:
    base = str(P(base).resolve()); os.chdir(base); BIG = big(); Q8 = make('b', more={**NUMBERS, 'general.file_type': 7}); assert len(BIG) > 2 * MIB
    PART = [make('p', names=['p%d' % i], more={'split.no': i - 1, 'split.count': 2, 'split.tensors.count': 2, **(NUMBERS if i == 1 else {})}, drop=[] if i == 1 else ['general.architecture', 'tokenizer.ggml.model']) for i in (1, 2)]
    FILES = {'Tiny-Q4_0.gguf': BIG, 'Tiny-Q8_0.gguf': Q8, 'F16/Tiny-F16-00001-of-00002.gguf': PART[0], 'F16/Tiny-F16-00002-of-00002.gguf': PART[1], 'README.md': b'text', 'setup.py': b'print(1)'}; Q4 = 'Tiny-Q4_0.gguf'

    # ---- one variant: only its files, by the exact revision, with a record the engine can use; variants live side by side
    w = World(FILES); r = w.go('Q4_0'); e = w.row(r); assert r.state == 'INSTALLED', r.message
    assert r.d.key == 'maker__Tiny-GGUF--Q4_0@' + COMMIT[:12] and w.m.KEY.match(r.d.key) and [p.name for p in r.d.final.iterdir()] == [Q4] and (r.d.final / Q4).read_bytes() == BIG and not r.d.stage.exists()
    assert (e['runtime'], e['file'], e['commit'], e['license'], e['variant'], e['context'], e['kv'], e['size'], e['mmproj'], e['want'], e.get('imported')) == ('llama', Q4, COMMIT, 'mit', 'Q4_0', 8192, 4 * 2 * 4 * 8, len(BIG), None, None, None), e
    assert e['files'] == [dict(name=Q4, size=len(BIG), sha256=hashlib.sha256(BIG).hexdigest())] and all('/resolve/' + COMMIT + '/' in u for u in w.urls if '/api/' not in u) and [q['name'] for q in w.hub.requests] == [Q4]
    s = w.go('F16'); f = w.row(s); assert s.state == 'INSTALLED' and sorted(p.name for p in s.d.final.iterdir()) == ['Tiny-F16-0000%d-of-00002.gguf' % i for i in (1, 2)] and f['file'] == 'Tiny-F16-00001-of-00002.gguf' and f['size'] == sum(map(len, PART))
    (w.dir / 'denbox-runtime/llama').mkdir(parents=True); (w.dir / 'denbox-runtime/llama/llama-server').write_text(''); os.environ['HARBOR_MODEL'] = json.dumps(w.m._record(s.d.key, f)); assert w.m.ENGINE['chosen']()['file'] == f['file']; del os.environ['HARBOR_MODEL']
    R = w.m.TESTED['revision']; assert R(r.d.key, e) == 'commit %s %s' % (COMMIT, Q4) != R(s.d.key, f) and w.m._record(r.d.key, e)['variant'] == 'Q4_0'
    assert set(w.m.installed()) == {r.d.key, s.d.key}; w.m.remove(r.d.key); assert set(w.m.installed()) == {s.d.key} and s.d.final.is_dir() and not r.d.final.exists()
    refused(lambda: w.start('Q2_K'), 'not in this revision'); refused(lambda: w.start(None), 'several variants')
    print('ok   one variant is downloaded by itself: only its files, its own place, record and test results')

    # ---- pause, continue, cancel, quit
    w = World(FILES); r = w.pause_at(Q4, MIB, 'Q4_0'); part = r.d.stage / Q4; assert r.state == 'PAUSED' and part.stat().st_size == MIB and w.row(r)['variant'] == 'Q4_0'; no_trace(w, r)
    r = w.go('Q4_0', COMMIT); assert r.state == 'INSTALLED' and w.hub.asked(Q4) == [None, 'bytes=%d-' % MIB] and (r.d.final / Q4).read_bytes() == BIG
    w = World(FILES); r = w.pause_at(Q4, MIB, 'Q4_0', 'canceled'); assert r.state == 'CANCELED' and not r.d.stage.exists(); no_trace(w, r); w.m.discard(r.d.key); assert not w.m.registry()
    w = World(FILES); r = w.pause_at(Q4, MIB, 'Q4_0'); w.m.update(r.d.key, state='DOWNLOADING'); w.m.recover(); assert w.row(r)['state'] == 'PAUSED'; w.m.cleanup_partials(); assert r.d.stage.is_dir() and w.go('Q4_0', COMMIT).state == 'INSTALLED'
    # pause while the files are being checked: nothing is installed
    w = World(FILES); r = w.start('Q4_0', on_event=lambda v, d: v['state'] == 'VERIFYING' and d.pause('paused')).go(); assert r.state == 'PAUSED'; no_trace(w, r); assert w.go('Q4_0', COMMIT).state == 'INSTALLED' and w.hub.asked(Q4) == [None]
    # cut connection, also in the second part of a split model
    w = World(FILES); w.hub.plan[Q4] = [('cut', MIB), ('chunked-cut', 1000), ('error', 503)]; r = w.go('Q4_0'); assert r.state == 'INSTALLED' and w.hub.asked(Q4) == [None, 'bytes=%d-' % MIB] + ['bytes=%d-' % (MIB + 1000)] * 2   # what arrived of a cut chunk is kept, and the checksum covers it
    two = 'F16/Tiny-F16-00002-of-00002.gguf'; w = World(FILES); w.hub.plan[two] = [('cut', 40)]; r = w.go('F16'); assert r.state == 'INSTALLED' and w.hub.asked(two) == [None, 'bytes=40-']
    w = World(FILES); gone = []   # "the network is down" comes as a plain error of the system: that is the connection, not the disk
    def down(url, token=None, timeout=20, headers=None, get=w.m._get):
        r = get(url, token, timeout, headers)
        if Q4 in url and not gone:
            def fail(*a): raise OSError(errno.ENETDOWN, 'Network is down')
            gone.append(1); r.read = r.read1 = fail
        return r
    w.m._get = down; r = w.go('Q4_0'); assert r.state == 'INSTALLED' and gone, r.message
    w = World(FILES); w.hub.plan[Q4] = [('cut', 100000)] * 8; r = w.go('Q4_0'); assert r.state == 'INSTALLED' and len(w.hub.asked(Q4)) == 9, (r.state, r.message)   # each time it came further
    w = World(FILES); w.hub.plan[Q4] = [('error', 503)] * 8; r = w.go('Q4_0'); assert r.state == 'FAILED' and len(w.hub.asked(Q4)) == 6, (r.state, r.message)   # nothing came
    print('ok   pause, continue, cancel, quitting and a cut connection: what arrived is kept, and nothing half is installed')

    # ---- the original revision only
    w = World(FILES); r = w.pause_at(Q4, MIB, 'Q4_0'); w.sha = 'd' * 40; w.files = dict(FILES, **{Q4: Q8})   # the publisher has moved on
    refused(lambda: w.start('Q4_0', COMMIT), 'another revision'); other = w.start('Q4_0'); assert other.d.key != r.d.key and (r.d.stage / Q4).stat().st_size == MIB   # the new revision is another download
    w.sha = COMMIT; s = w.go('Q4_0', COMMIT); assert s.state == 'FAILED' and s.message == w.m.CHANGED and not s.requests and (r.d.stage / Q4).stat().st_size == MIB; no_trace(w, s)   # the same revision with another list of files
    w.files = FILES; assert w.go('Q4_0', COMMIT).state == 'INSTALLED' and w.hub.asked(Q4)[-1] == 'bytes=%d-' % MIB
    for paused, plan in ((True, ('size', len(BIG) + 7)), (True, ('size', len(BIG) - 7)), (False, ('size', len(BIG) + 7)), (False, ('endless',)), (True, ('error', 416))):   # another file under the same address
        w = World(FILES); r = w.pause_at(Q4, MIB, 'Q4_0') if paused else None; w.hub.plan[Q4] = [plan]; r = w.go('Q4_0', COMMIT if paused else 'main')
        assert r.state == 'FAILED' and r.message == w.m.CHANGED and len(r.requests) == 1, (plan, r.state, r.message); no_trace(w, r); assert not (r.d.stage / Q4).exists() or (r.d.stage / Q4).stat().st_size <= len(BIG)
    w = World(FILES); w.pause_at(Q4, MIB, 'Q4_0'); w.hub.plan[Q4] = [('shift',)]; r = w.go('Q4_0', COMMIT); assert r.state == 'INSTALLED' and (r.d.final / Q4).read_bytes() == BIG   # asked again
    print('ok   a download goes on only with the revision and the files it began with')

    # ---- corruption
    w = World(FILES); w.hub.plan[Q4] = [('wrong',)]; r = w.go('Q4_0'); assert r.state == 'FAILED' and 'does not match the checksum' in r.message and not (r.d.stage / Q4).exists(); no_trace(w, r)
    w = World(FILES); r = w.pause_at(Q4, MIB, 'Q4_0'); p = r.d.stage / Q4; p.write_bytes(b'x' * MIB); r = w.go('Q4_0', COMMIT); assert r.state == 'FAILED' and not p.exists(); no_trace(w, r); assert w.go('Q4_0', COMMIT).state == 'INSTALLED'
    w = World(FILES); r = w.pause_at(Q4, MIB, 'Q4_0'); (r.d.stage / 'planted.gguf').write_bytes(Q8); (r.d.stage / 'link.json').symlink_to('/etc/hosts'); r = w.go('Q4_0', COMMIT); assert r.state == 'INSTALLED' and [p.name for p in r.d.final.iterdir()] == [Q4] and P('/etc/hosts').exists()
    # exactly as published, and still no model that can be used
    for bad, words in ((make('b', arch='future'), 'Architecture "future"'), (BIG[:-MIB], 'cannot be used'), (b'GGUF' + b'\0' * 50, 'cannot be used'), (make('b', more=NUMBERS, drop=['tokenizer.ggml.model']), 'no tokenizer')):
        w = World({Q4: bad}); r = w.go('Q4_0'); assert r.state == 'FAILED' and 'The files are as published' in r.message and words in r.message, r.message; no_trace(w, r)
    w = World({n: b for n, b in FILES.items() if 'F16' in n} | {two: PART[0]}); r = w.go('F16'); assert r.state == 'FAILED' and 'does not match its name' in r.message; no_trace(w, r)
    print('ok   wrong bytes are removed, and files that are no usable model are not installed')

    # ---- the disk
    w = World(FILES); w.free = 2 * GB; r = w.go('Q4_0'); assert r.state == 'FAILED' and 'Not enough free disk space' in r.message and not r.requests
    w = World(FILES); w.free = w.m.KEEP + 1; r = w.go('Q4_0'); need, free = map(float, re.findall(r'([\d.]+) GB (?:needed|are free)', r.message)); assert r.state == 'FAILED' and free < need, r.message   # what is free never reads as enough
    w = World(FILES); w.hub.plan[Q4] = [('ok', MIB, lambda: setattr(w, 'free', GB // 2))]; r = w.go('Q4_0')
    assert r.state == 'FAILED' and r.message == w.m.FULL and 0 < (r.d.stage / Q4).stat().st_size < len(BIG), (r.state, r.message); no_trace(w, r); w.free = 500 * GB; have = (r.d.stage / Q4).stat().st_size
    assert w.go('Q4_0', COMMIT).state == 'INSTALLED' and w.hub.asked(Q4)[-1] == 'bytes=%d-' % have
    w = World(FILES); w.m.os = types.SimpleNamespace(**{k: getattr(os, k) for k in dir(os) if not k.startswith('__')})
    def full(a, b): raise OSError(errno.ENOSPC, 'No space left on device')
    w.m.os.replace = full; r = w.go('Q4_0'); assert r.state == 'FAILED' and r.message == w.m.FULL; no_trace(w, r); w.m.os.replace = os.replace; assert w.go('Q4_0', COMMIT).state == 'INSTALLED' and w.hub.asked(Q4) == [None]
    print('ok   a full disk is said before and during a download, and what arrived is kept')

    # ---- the picture part
    VISION = {k.replace('llama.', 'qwen3vl.'): v for k, v in NUMBERS.items()}; see = make('v', arch='qwen3vl', more={**VISION, 'qwen3vl.embedding_length': 64}); eye = lambda **k: make('e', arch='clip', more={'general.type': 'mmproj', 'clip.has_vision_encoder': True, 'clip.projector_type': 'qwen3vl_merger', 'clip.vision.projection_dim': 64, **k}, drop=['tokenizer.ggml.model', 'tokenizer.chat_template'])
    files = {'See-Q4_0.gguf': see, 'mmproj-See-F16.gguf': eye(), 'mmproj-See-F32.gguf': eye()}; w = World(files, 'qwen3vl'); r = w.go('Q4_0'); e = w.row(r)
    assert r.state == 'INSTALLED' and e['mmproj'] == 'mmproj-See-F16.gguf' and e['kind'] == 'text' and not e['unpaired'] and len(e['files']) == 2 and e['size'] == len(see) + len(eye()) and sorted(p.name for p in r.d.final.iterdir()) == ['See-Q4_0.gguf', 'mmproj-See-F16.gguf'], (r.message, e)   # pictures only after their test
    assert w.m.TESTED['revision'](r.d.key, e).endswith(' See-Q4_0.gguf + mmproj-See-F16.gguf')
    w = World(dict(files, **{'mmproj-See-F16.gguf': eye(**{'clip.vision.projection_dim': 65})}), 'qwen3vl'); r = w.go('Q4_0'); e = w.row(r)   # of another model, whatever it is called
    assert r.state == 'INSTALLED' and e['mmproj'] is None and 'mmproj-See-F16.gguf' in e['unpaired'] and [f['name'] for f in e['files']] == ['See-Q4_0.gguf'] and e['size'] == len(see) and [p.name for p in r.d.final.iterdir()] == ['See-Q4_0.gguf'], (r.message, e)
    w = World({'See-Q4_0.gguf': see}, 'qwen3vl'); r = w.go('Q4_0'); assert r.state == 'INSTALLED' and w.row(r)['unpaired']
    print('ok   a picture part is kept only with the model it fits; otherwise the model is text only and says why')

    # ---- an MLX model follows the same rules
    MLX = dict(fakehub.FILES); w = World(MLX, None); name = fakehub.BIG
    def mlx(info=None): r = fakehub.Run(w.m, w.hub, w.sleeps, {}); r.d = w.m.Download(info or w.m.details(REPO, COMMIT), r._emit); r.d.stop = fakehub.QuickEvent(); return r
    first = mlx(); w.hub.plan[name] = [('ok', MIB, lambda: first.d.pause('paused'))]; assert first.go().state == 'PAUSED'
    w.files = dict(MLX, **{name: fakehub.safetensors(100)}); r = mlx().go(); assert r.state == 'FAILED' and r.message == w.m.CHANGED and not r.requests; no_trace(w, r)
    w.files = MLX; w.hub.plan[name] = [('size', len(MLX[name]) + 1)]; r = mlx().go(); assert r.state == 'FAILED' and r.message == w.m.CHANGED; no_trace(w, r)
    r = mlx().go(); assert r.state == 'INSTALLED' and w.row(r)['runtime'] == 'bundled' and not w.row(r)['variant'] and w.hub.asked(name)[-1] == 'bytes=%d-' % MIB
    print('ok   MLX downloads keep to their revision and files in the same way')

    # ---- a second copy of the weights, which the runtime does not load, is neither downloaded nor counted
    two = dict(MLX, **{'consolidated.safetensors': MLX[name], 'original/model.safetensors': MLX[name], 'config.json': json.dumps(dict(model_type='qwen3')).encode()}); w = World(two, None); cfg = dict(model_type='qwen3')
    i = w.m.details(REPO, COMMIT); all_of = i['size']; t = w.m.trim(i, cfg); assert {f['name'] for f in t['download']} == {'config.json', name, 'tokenizer.json'} and t['size'] == all_of - 2 * len(MLX[name]) == sum(f['size'] for f in t['download'])
    assert w.m.trim(i, None) is i and w.m.trim(i, dict(cfg, vision_config={}))['size'] == t['size'] and w.m.trim(dict(i, download=[f for f in i['download'] if f['name'] != name]), cfg)['size'] == all_of   # nothing that is loaded would be left
    r = mlx(dict(i, kind='text')); w.hub.plan[name] = [('ok', MIB, lambda: r.d.pause('paused'))]; assert r.go().state == 'PAUSED'; r = mlx(dict(t, kind='text')).go()   # begun by a version that asked for all of them
    assert r.state == 'INSTALLED' and w.row(r)['size'] == t['size'] and not (r.d.final / 'consolidated.safetensors').exists() and w.hub.asked(name)[-1] == 'bytes=%d-' % MIB, r.message
    large = lambda *names: dict(files=[dict(name=n, size=int(14.5e9)) for n in names], size=int(14.5e9) * len(names), gated=False, custom_code=False, model_type='qwen3')
    shape = dict(cfg, num_hidden_layers=36, num_key_value_heads=8, head_dim=128, torch_dtype='bfloat16'); say = lambda *n: w.m.compatibility(large(*n), SUP, shape)
    assert say(name)[0] == say(name, 'consolidated.safetensors')[0] == 'supported' and say(name, 'model-00001-of-00001.safetensors')[0] == 'incompatible', say(name, 'consolidated.safetensors')
    print('ok   weight files that the runtime does not load are left out of the download and of the size')

    # ---- a file that is as published and has a header of another shape: the download ends, and the next one can begin
    for head in ([], {'t': {'dtype': 'U8'}}, {'t': 3}, {'t': {'data_offsets': [0, '4']}}, {'t': {'data_offsets': [0]}}, {'t': {'data_offsets': [4, 0]}}, 7):
        text = json.dumps(head).encode(); w = World(dict(MLX, **{name: len(text).to_bytes(8, 'little') + text + bytes(4)}), None); r = mlx().go()
        assert not r.escaped and r.state == 'FAILED' and 'damaged header' in r.message and w.row(r)['state'] == 'FAILED', (head, r.escaped, r.state, r.message); no_trace(w, r)
    w = World(MLX, None); r = mlx(); r.d._verify = lambda f: {}['other']
    with contextlib.redirect_stderr(io.StringIO()): r.go()
    assert not r.escaped and r.state == 'FAILED' and 'KeyError' in r.message and w.row(r)['state'] == 'FAILED', (r.escaped, r.state)
    print('ok   a weight file with an odd header, and any other error, ends the download with a final state')

    # ---- a line that goes silent, before the answer and in the middle of a file
    for sent in (0, MIB):
        w = World(MLX, None); real, quiet, near = w.m._get, socket.create_server(('127.0.0.1', 0)), []
        def serve(quiet=quiet, near=near, sent=sent):
            c = quiet.accept()[0]; near.append(c); c.recv(65536)
            if sent: c.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n' % len(MLX[name]) + MLX[name][:sent])
        def get(url, token=None, timeout=20, headers=None):
            if name not in url: return real(url, token, timeout, headers)
            c = http.client.HTTPConnection('127.0.0.1', quiet.getsockname()[1], timeout=20); c.request('GET', '/'); return c.getresponse()
        w.m._get = get; threading.Thread(target=serve, daemon=True).start(); r = mlx(); t = threading.Thread(target=r.go, daemon=True); t.start(); end = time.time() + 10
        while time.time() < end and not (near and (not sent or (r.d.stage / name).exists() and (r.d.stage / name).stat().st_size == sent or r.d.done >= sent)): time.sleep(.02)
        time.sleep(.2); began = time.time(); r.d.pause('canceled' if sent else 'paused'); t.join(15); took = time.time() - began
        assert took < 3 and r.state == ('CANCELED' if sent else 'PAUSED') and not r.escaped, (sent, took, r.state, r.message); [x.close() for x in near + [quiet]]
    print('ok   Pause and Cancel end a download at once on a line that has gone silent')

    # ---- Cancel is final
    w = World(FILES); r = w.start('Q4_0'); w.hub.plan[Q4] = [('ok', MIB, lambda: (r.d.pause('canceled'), r.d.pause('paused')))]; r.go(); assert r.state == 'CANCELED' and not r.d.stage.exists(), r.state
    w = World(FILES); r = w.start('Q4_0'); w.hub.plan[Q4] = [('cut', MIB)]; r.d.dear = lambda: (r.d.pause('canceled'), True)[1]; r.go(); assert r.state == 'CANCELED' and not r.d.stage.exists(), r.state
    print('ok   a pause that follows Cancel does not bring the download back')

    # ---- too many requests: as long as Hugging Face asks for, and an end that does not promise another try
    def busy(w, wait, times):
        real, left = w.m._get, [times]
        def get(url, *a, **k):
            if '/resolve/' in url and left[0]: left[0] -= 1; w.urls.append(url); raise w.m.HubError('Hugging Face is limiting requests. Trying again shortly.', retry=True, status=429, wait=wait)
            return real(url, *a, **k)
        w.m._get = get; return lambda: times - left[0]
    w = World(FILES); n = busy(w, 300, 9); r = w.go('Q4_0'); assert (r.state, r.message, n()) == ('FAILED', 'Hugging Face is limiting requests. Wait 300 seconds before retrying.', 1), (r.message, n())
    w = World(FILES); n = busy(w, 40, 1); r = w.go('Q4_0'); assert r.state == 'INSTALLED' and r.d.stop.waits[0] >= 40, r.d.stop.waits
    w = World(FILES); n = busy(w, None, 9); r = w.go('Q4_0'); assert (r.state, r.message, n()) == ('FAILED', 'Hugging Face is limiting requests. Try again later.', 6), (r.message, n())
    w = World(FILES); n = busy(w, 300, 2); r = w.start('Q4_0'); r.d.patient = True; r.go(); assert r.state == 'INSTALLED' and [x >= 300 for x in r.d.stop.waits] == [True] * 2 and '300 seconds' in [e['lost'] for e in r.events if e.get('lost')][0]
    print('ok   the wait that Hugging Face asks for is kept, and said')

    # ---- another proxy, and one that refuses
    fresh = lambda: fakehub.importlib.util.spec_from_file_location('m', str(here / 'models.py')); s = fresh(); m = fakehub.importlib.util.module_from_spec(s)
    asked, answer = [], [b'502 Bad Gateway']
    def proxy():
        srv = socket.create_server(('127.0.0.1', 0)); port = srv.getsockname()[1]
        def serve():
            while True:
                try: c = srv.accept()[0]
                except OSError: return
                if c.recv(65536).startswith(b'CONNECT huggingface.co:443'): asked.append(port)
                c.sendall(b'HTTP/1.1 ' + answer[0] + b'\r\n\r\n'); c.close()
        threading.Thread(target=serve, daemon=True).start(); return srv, 'http://127.0.0.1:%d' % port, port
    before = dict(os.environ); a, b = proxy(), proxy()
    for k in [k for k in os.environ if k.lower().endswith('_proxy')]: del os.environ[k]
    try:
        def ask():
            try: m._get('https://huggingface.co/api/models', timeout=5)
            except m.HubError as e: return e
        os.environ['https_proxy'] = a[1]; s.loader.exec_module(m); assert 'answered 502' in str(ask()); os.environ['https_proxy'] = b[1]; ask(); assert asked == [a[2], b[2]], asked
        answer[0] = b'407 Proxy Authentication Required'; e = ask(); assert 'proxy' in str(e) and 'sign-in' in str(e) and e.retry and e.there and e.status is None, str(e)
        answer[0] = b'403 Forbidden'; assert 'does not let this Mac reach huggingface.co' in str(ask()); os.environ['https_proxy'] = 'http://127.0.0.1:1'; e = ask(); assert str(e).startswith('No connection') and not e.there
    finally: os.environ.clear(); os.environ.update(before); a[0].close(); b[0].close()
    w = World(FILES); real = w.m._get; left = [2]
    def refused_by_proxy(url, *a, **k):
        if '/resolve/' in url and left[0]: left[0] -= 1; raise w.m._refusal(urllib.error.URLError(OSError('Tunnel connection failed: 407 Proxy Authentication Required')))
        return real(url, *a, **k)
    w.m._get = refused_by_proxy; r = w.go('Q4_0'); assert r.state == 'INSTALLED' and all('sign-in' in e['lost'] for e in r.events if e.get('lost')) and not left[0]
    print('ok   a new proxy is used at once, and a proxy that refuses is named')

    # ---- a damaged list of models
    for bad in (None, '[]', 'null', '{"a": ', '[' * 200000):
        w = World(FILES); r = w.go('Q4_0'); w.m.update(r.d.key, state='READY'); w.m.set_active(r.d.key); f = w.m.REGISTRY; f.write_bytes(bytes(f.stat().st_size)) if bad is None else f.write_text(bad); was = f.read_bytes()
        assert set(w.m.installed()) == {r.d.key} and not w.m.trouble(), (bad or 'zeros')[:9]
        w.m.recover(); assert (w.m.ROOT / 'registry-damaged.json').read_bytes() == was and set(json.loads(f.read_text())) == {r.d.key}
        w.m.update('other@' + 'a' * 12, state='PAUSED'); assert len(w.m.registry()) == 2; w.m.remove(r.d.key); assert not r.d.final.exists() and r.d.key not in w.m.registry()
        w.m.KEPT.write_text('null'); f.write_text(bad or '\0'); assert w.m.registry() == {}; w.m.recover()   # both of them
    w = World(FILES); r = w.go('Q4_0'); w.m.KEPT.unlink(); w.m.recover(); assert json.loads(w.m.KEPT.read_text()) == w.m.registry()   # from a version that kept no copy
    print('ok   a damaged list of models is set aside and the copy of it is used')
    assert all(u.startswith('https://huggingface.co/') for u in w.urls); os.chdir(base)
print('PASS downloads')
