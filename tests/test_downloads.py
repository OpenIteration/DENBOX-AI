"""Downloads of GGUF variants, and what holds for every format: only files that are the published ones are installed, and a download goes on
only with the revision and the files it began with. A stand-in for Hugging Face answers from memory (.engineering/tests/download/fakehub.py)."""
import errno, hashlib, io, json, os, pathlib, struct, sys, tempfile, types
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
    assert all(u.startswith('https://huggingface.co/') for u in w.urls); os.chdir(base)
print('PASS downloads')
