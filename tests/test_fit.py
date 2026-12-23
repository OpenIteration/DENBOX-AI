"""Does a model fit? The memory estimate against figures worked out by hand, and the units at their boundaries. Made-up models only."""
import json, math, os, pathlib, runpy, tempfile
here = pathlib.Path.cwd(); M = runpy.run_path(str(here / 'models.py')); G = M['fit'].__globals__; fit, cache, picture, room = M['fit'], M['cache_range'], M['picture_range'], M['room']
GB, MB = 2**30, 2**20; G['memory_gb'] = lambda: 48.0
BASE = dict(model_type='qwen3', num_hidden_layers=36, num_key_value_heads=8, head_dim=128, torch_dtype='bfloat16')
# Conversation: 2 (key and value) x 36 layers x 8 heads x 128 wide x 2 bytes x 8192 tokens = 1,207,959,552 bytes = 1.125 GiB
assert cache(BASE, 8192) == (1207959552, 1207959552) and 1207959552 / GB == 1.125 and cache(BASE, 4096) == (603979776,) * 2 and cache(BASE, 32768) == (4831838208,) * 2
assert cache(dict(BASE, torch_dtype='float32'), 8192) == (2415919104,) * 2 and cache({k: v for k, v in BASE.items() if k != 'torch_dtype'}, 8192) == (1207959552, 2415919104)   # precision not stated: 16 to 32 bit
assert cache(dict(text_config={k: v for k, v in BASE.items() if k != 'torch_dtype'}, dtype='float16'), 8192) == (1207959552,) * 2                                              # stated only outside the text part
heads = {k: v for k, v in BASE.items() if k not in ('num_key_value_heads', 'head_dim')} | dict(num_attention_heads=32, hidden_size=4096)
assert cache(heads, 8192) == (150994944, 4831838208)                                          # not stated how many share: 1 head to 32 heads
assert cache(dict(heads, num_key_value_heads=8), 8192) == (1207959552,) * 2                   # width 4096 / 32 = 128
# A window: 26 layers, every 6th full (4 of them), the others 512 tokens: 2 x 1 x 256 x 2 x (4 x 8192 + 22 x 512) = 45,088,768 bytes
gem = dict(model_type='gemma3_text', num_hidden_layers=26, num_key_value_heads=1, head_dim=256, sliding_window=512, sliding_window_pattern=6, torch_dtype='bfloat16')
assert cache(gem, 8192) == (45088768,) * 2 and cache(gem, 256) == (2 * 256 * 2 * 26 * 256,) * 2
kinds = ['sliding_attention'] * 22 + ['full_attention'] * 4; assert cache(dict(gem, sliding_window_pattern=None, layer_types=kinds), 8192) == (45088768,) * 2
whole = 2 * 256 * 2 * 26 * 8192
assert cache(dict(gem, model_type='qwen3', layer_types=kinds), 8192) == (45088768, whole)      # the runtime does not use the window of this type: up to the full cache
assert cache({k: v for k, v in gem.items() if k != 'sliding_window_pattern'}, 8192) == (2 * 256 * 2 * 26 * 512, whole)   # which layers have it is not stated
assert cache(dict(gem, sliding_window_pattern=None, use_sliding_window=False), 8192) == (whole,) * 2
assert cache(dict(gem, layer_types=['linear_attention'] * 22 + ['full_attention'] * 4), 8192) == (2 * 256 * 2 * 4 * 8192, whole)   # another kind of layer: from nothing to a full cache
# Not enough to go on: unknown, never a figure
for c in (None, {}, 'x', [], dict(BASE, num_hidden_layers=None), dict(BASE, num_hidden_layers='36'), dict(BASE, num_hidden_layers=-36), dict(BASE, num_hidden_layers=10**6), dict(BASE, head_dim=True), dict(BASE, kv_lora_rank=512)): assert cache(c, 8192) is None, c
# One picture of 1024 x 1024: 64 x 64 = 4096 parts of 16, 1024 tokens. Least 4096 x 1024 x 2; most 4096 x 1024 x 16 + 16 heads x 4096 x 4096 x 4
eyes = dict(patch_size=16, spatial_merge_size=2, hidden_size=1024, num_heads=16)
assert picture(dict(BASE, vision_config=eyes)) == ((8388608, 1140850688), 1024) and picture(BASE) == () and picture(None) == ()
for v in ({}, dict(eyes, patch_size=0), dict(eyes, spatial_merge_size=None), 'x'): assert picture(dict(vision_config=v)) is None

# What there is. PerfLimiter's MB are MiB: 38338 is 40,200,306,688 bytes, not 38,338,000,000
assert room() == 0.8 * 48 * GB and room(38338) == 40200306688 and room(1024) == GB
assert room(44 * 1024) == 48 * GB - 4.8 * GB and room(49152) == 43.2 * GB                      # always at least 10% (or 4 GB) for macOS and the other apps
G['memory_gb'] = lambda: 16.0; assert room(10922) == 10922 * MB and room(16384) == 12 * GB; G['memory_gb'] = lambda: 48.0

# The parts, their sources and the sum. 10 GiB of weights: least 10 + 0.2 + 1.125, most 10 x 1.08 + 1.75 + 1.125
f = fit(10 * GB, BASE); p = {x['name']: x for x in f['parts']}
assert abs(f['low'] / GB - 11.325) < 1e-9 and abs(f['high'] / GB - 13.675) < 1e-9 and f['verdict'] == 'fits' and f['context'] == 8192
assert round(f['high'] / GB, 1) == M['estimate'](dict(size=10 * GB), BASE) == 13.7             # the careful figure used for downloads is the upper end
assert [(n, p[n]['source']) for n in p] == [('model', 'file'), ('work', 'estimate'), ('talk', 'estimate')]
# The boundary between fitting and not, to one MiB on both ends
up, down = math.ceil(f['high'] / MB), math.ceil(f['low'] / MB); v = lambda mb: fit(10 * GB, BASE, ceiling=mb)['verdict']
assert (v(up), v(up - 1), v(down), v(down - 1)) == ('fits', 'tight', 'tight', 'over')
# A model whose need lies between 38338 million bytes and 38338 MiB: 1.08 x 33,715,728,166 + 1.75 GiB + 1.125 GiB = 39.5 thousand million
f = fit(33715728166, BASE, ceiling=38338); assert 38338 * 10**6 < f['high'] < 38338 * MB and round(f['high'] / 1e9, 1) == 39.5 and f['verdict'] == 'fits'
# The test answer writes its memory in 1,000,000,000 bytes: 3.3 is 3.07 GiB. It replaces the guess for weights, and says so
f = fit(3.1 * GB, BASE, peak_gb=3.3); m = f['parts'][0]; assert m['source'] == 'measured' and abs(m['low'] - 3.25e9) < 1 and abs(m['high'] - 3.35e9) < 1 and round((m['low'] + m['high']) / 2 / GB, 2) == 3.07
assert [x['source'] for x in f['parts']] == ['measured', 'estimate', 'estimate'] and f['low'] < fit(3.1 * GB, BASE)['high']
for bad in (None, 0, -1, '3.3', True): assert fit(3 * GB, BASE, peak_gb=bad)['parts'][0]['source'] == 'file'
# A picture adds its own work and its tokens: 1024 x 147456 bytes
f = fit(4 * GB, dict(BASE, vision_config=eyes)); x = f['parts'][-1]; assert (x['name'], x['low'], x['high']) == ('picture', 8388608, 1140850688 + 1024 * 147456)
# Unknown stays unknown, except that too much is too much
f = fit(3 * GB, None); assert f['high'] is None and f['verdict'] == 'unknown' and f['parts'][-1] == dict(name='talk', source='unknown', low=0, high=None) and f['low'] == 3 * GB + 0.2 * GB
assert fit(60 * GB, None)['verdict'] == 'over' and fit(None, BASE)['verdict'] == 'unknown' and fit(None, BASE)['parts'][0]['source'] == 'unknown' and fit(4 * GB, dict(BASE, vision_config={}))['verdict'] == 'unknown'
assert fit(20 * GB, BASE, offload=True)['parts'][0]['low'] == 0                                # part of the weights stays on disk: how much is not known
assert fit(GB, dict(BASE, max_position_embeddings=2048), 32768)['context'] == 2048             # never more than the model can read
assert fit(GB, BASE, 32768)['high'] - fit(GB, BASE, 8192)['high'] == 3 * 1207959552
# A GGUF model takes its whole context when it loads, whatever length is planned: 28 layers x 8 heads x 128 wide x 4 bytes = 114,688 bytes a token
gguf = dict(runtime='llama', path='/nowhere', file='a.gguf', size=639446688, context=40960, kv=114688); real, G['installed'] = G['installed'], lambda: {'g': gguf, 'h': dict(gguf, kv=None)}
os.environ.pop('HARBOR_CONTEXT', None); os.environ.pop('HARBOR_BENCH_LIMIT', None); L = M['llama'](); full = L['window']; L['window'] = lambda e: full(e, 48 * GB); f = M['fits'](4096); x = f['g']; talk = x['parts'][-1]
assert x['context'] == 32768 and talk == dict(name='talk', source='estimate', low=114688 * 32768, high=114688 * 32768) and [q['name'] for q in x['parts']] == ['model', 'work', 'talk'] and x == M['fits'](32768)['g']
assert x['low'] < 4.03e9 + 639446688 < x['high']                                             # what this model really took on an M4 Max: 4.03 thousand million bytes beside its file
assert f['h']['verdict'] == 'unknown' and f['h']['high'] is None                                 # a file that does not say how it is built
G['installed'] = real
# A lower limit never refuses a download, a higher one lets a larger model through
info = lambda n: dict(files=[dict(name='model.safetensors', size=n)], size=n, gated=False, custom_code=False, model_type='qwen3'); C = lambda n, mb=None: M['compatibility'](info(n), dict(lm={'qwen3'}, vlm=set()), BASE, mb)[0]
assert C(32 * GB) == 'supported' and C(35 * GB) == 'incompatible' and C(35 * GB, 38338) == 'incompatible' and C(35 * GB, 43 * 1024) == 'supported' and C(32 * GB, 8 * 1024) == 'supported' and C(41 * GB, 49152) == 'incompatible'
# The first choice follows the limit: one that fits, else one that may, never one that does not
row = lambda name, verdict=None, low=0: dict(repo=name, status='supported', min_gb=low, storage=dict(shortfall=0), **(dict(fit=dict(verdict=verdict)) if verdict else {})); best = M['recommended_repo']
assert best([row('a', 'fits'), row('b', 'fits')], 48) == 'a' and best([row('a', 'over'), row('b', 'fits')], 48) == 'b' and best([row('a', 'tight'), row('b', 'fits')], 48) == 'b' and best([row('a', 'tight'), row('b', 'over')], 48) == 'a'
assert best([row('a', 'over')], 48) is None and best([row('a'), row('b')], 48) == 'a' and best([row('a', 'unknown'), row('b', 'over')], 48) == 'a'
# All models at once: installed ones from their own config.json, looked-at ones from memory, damaged ones as unknown
with tempfile.TemporaryDirectory() as t:
    os.chdir(t); G['seen'].clear()
    for name, text in (('good', json.dumps(BASE)), ('bad', '{broken'), ('list', '[1]')): pathlib.Path('models/' + name).mkdir(parents=True); pathlib.Path('models/%s/config.json' % name).write_text(text)
    pathlib.Path('models/none').mkdir()
    pathlib.Path('models/registry.json').write_text(json.dumps({n: dict(path='models/' + n, state='READY', runtime='bundled', kind='text', size=10 * GB, repo='x/' + n, **(dict(check=dict(ok=True, peak_gb=10.9)) if n == 'good' else {})) for n in ('good', 'bad', 'list', 'none')}))
    M['look'](dict(repo='org/new', size=5 * GB, download=[dict(size=5 * GB)]), BASE); M['look'](dict(repo='org/nosize', size=0, download=[dict(size=None)]), BASE)
    # Measured counts only with a test of exactly this model by this engine version; the note of a test answer alone does not say which version it was
    assert M['fits'](8192)['good']['parts'][0]['source'] == 'file'; T = M['TESTED']; T['version'].__globals__['version'] = lambda e: 'mlx 1'; (pathlib.Path('models/good/model.safetensors')).write_bytes(b'1')
    now = T['identity']('good', dict(M['installed']()['good']), True); pathlib.Path('models/tested.json').write_text(json.dumps(dict(json.loads(pathlib.Path('models/tested.json').read_text()), rows=[dict(now, ok=True, key='good', peak_gb=10.9)])))
    a = M['fits'](8192, 38338); assert set(a) == {'good', 'bad', 'list', 'none', 'org/new', 'org/nosize'} and a['good']['parts'][0]['source'] == 'measured' and a['good']['room'] == 38338 * MB
    assert all(a[n]['verdict'] == 'unknown' and a[n]['low'] > 10 * GB for n in ('bad', 'list', 'none')) and a['org/new']['verdict'] == 'fits' and a['org/nosize']['verdict'] == 'unknown'
    b = M['fits'](8192, 8 * 1024 + 320); assert b['good']['verdict'] == 'over' and b['org/new']['verdict'] == 'fits' and M['fits']('x')['good']['context'] == 8192 == M['fits'](-5)['good']['context'] == M['fits'](None)['good']['context']
    for n in range(80): M['look'](dict(repo='org/%d' % n, size=1, download=[]), None)
    assert len(G['seen']) == 60 and 'org/79' in G['seen'] and 'org/new' not in G['seen']; json.dumps(M['fits']()); os.chdir(here)
print('PASS memory fit: conversation, windows, pictures, limits in MiB, measured and estimated parts, unknown stays unknown')
