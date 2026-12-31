"""Model files that are damaged or say something untrue about themselves, all made here and a few kilobytes small: each is refused or named for what it
is, nothing breaks off, and a result never counts for another model. Where the packaged llama.cpp is there, it is asked too. No model code is involved."""
import json, os, pathlib, random, runpy, shutil, struct, sys, tempfile
P = pathlib.Path; HERE = P.cwd(); rng = random.Random(20); SUP = dict(lm=['qwen3', 'llama'], vlm=['qwen3_vl'], gguf=True); GB = 2**30
T = P(tempfile.mkdtemp()).resolve(); os.chdir(T); [shutil.copy(HERE / f, T) for f in ('models.py', 'flight.py', 'online.py', 'backends.py', 'servers.py', 'tested.py', 'llamacpp.py', 'doctor.py', 'modelcheck.py', 'probes.py')]; P('tested.json').write_text('{"rows": []}')
hub = runpy.run_path('models.py'); hub['estimate'].__globals__['memory_gb'] = lambda: 48   # the same Mac everywhere: the result must not depend on the one that runs this test
D, L, X = hub['doctor'](), hub['llama'](), hub['TESTED']; look = lambda p: D['inspect'](p, SUP, 48); texts = lambda r, level='blocker': ' '.join(f['text'] for f in r['findings'] if f['level'] == level)

# ---- MLX folders ----
def weights(dtype='F32'): h = json.dumps({'a.weight': dict(dtype=dtype, shape=[16 // D['ST_DTYPES'][dtype]], data_offsets=[0, 16])}).encode(); return struct.pack('<Q', len(h)) + h + b'\0' * 16
CONFIG = dict(model_type='qwen3', num_hidden_layers=2, num_attention_heads=2, hidden_size=64, eos_token_id=2)
SEES = dict(CONFIG, model_type='qwen3_vl', vision_config=dict(patch_size=16, hidden_size=64, num_heads=2, spatial_merge_size=2), text_config=dict(CONFIG, layer_types=['full_attention'], sliding_window=4, eos_token_id=[2]), quantization=dict(bits=4, group_size=64))
def files(config): return {'config.json': config, 'tokenizer.json': dict(added_tokens=[dict(id=2, content='</s>')], model={}), 'tokenizer_config.json': dict(eos_token=dict(content='</s>'), chat_template='x'), 'generation_config.json': dict(eos_token_id=[2]), 'preprocessor_config.json': {}, 'model.safetensors.index.json': dict(weight_map={'a.weight': 'model.safetensors'})}
def folder(name, config=CONFIG, dtype='F32', **other):
    d = T / name; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True); (d / 'model.safetensors').write_bytes(weights(dtype)); [(d / f).write_text(json.dumps(v)) for f, v in {**files(config), **other}.items()]; return d
def places(v, at=()):
    yield at
    for k, x in (v.items() if isinstance(v, dict) else enumerate(v) if isinstance(v, list) else ()): yield from places(x, at + (k,))
ODD = [None, True, 0, -1, 1.5, '', 'x', [], [[]], [{}], {}, {'a': []}, 10**30, float('nan'), [None], {'content': []}, '../x', [1, 'a']]
assert look(folder('m'))['verdict'] == look(folder('m', SEES))['verdict'] == 'passed'
for n in range(1500):
    v = files(json.loads(json.dumps(SEES)))
    for _ in range(rng.choice((1, 1, 2, 3))):
        at = rng.choice([p for p in places(v) if p]); x = v
        for k in at[:-1]: x = x[k]
        x[at[-1]] = json.loads(json.dumps(rng.choice(ODD)))
    d = folder('m', None, **v); D['markdown'](look(d))
    try: hub['import_folder'](d, SUP)
    except hub['HubError']: pass
print('ok   1,500 folders with settings of the wrong kind: the doctor and the import always end with a report')

import mlx.core as mx
mx.set_default_device(mx.cpu)
for t in D['ST_DTYPES']:   # asked from the library itself, so a new version cannot make the list wrong unseen
    d = folder('number', dtype=t); r = look(d)
    try: mx.eval(mx.load(str(d / 'model.safetensors'))); reads = True
    except RuntimeError: reads = False
    assert (r['verdict'] == 'passed') == reads and (reads or t in texts(r)), (t, reads, r['findings'])
print('ok   a number type that MLX cannot read is named before anything is loaded')

for n in ('m [4bit]', 'm*', 'what?'): assert 'signs' in texts(look(folder(n))), n   # MLX would find no weights there, or those of the folder beside it
assert 'signs' in texts(look(folder('up [1]/m'))) and str(T) not in json.dumps(look(folder('up [1]/m'))) and look(folder('m (4-bit), ü'))['verdict'] == 'passed'
print('ok   a folder whose name MLX reads as a pattern is refused with what to do')

M = runpy.run_path('modelcheck.py'); loads = []
class Text:
    sees = False
    def stream(self, *a, **k): return iter(())
    def close(self): pass
M['probes'].__globals__['runpy'] = type('R', (), dict(run_path=staticmethod(lambda p: dict(load=lambda f, vision: loads.append(vision) or Text()) if p.endswith('mlxengine.py') else runpy.run_path(p))))
for config, sees in ((dict(CONFIG, vision_config=None), False), (dict(CONFIG, vision_config='yes'), False), (SEES, True)):
    d = folder('eyes', config); key = hub['import_folder'](d, SUP); assert (hub['registry']()[key]['kind'] == 'vision') == sees == (look(d)['facts']['kind'] == 'vision'); list(M['probes'](['text'], str(d))); assert loads.pop() == sees, config
print('ok   an empty note about pictures does not make a text model a picture model')

# ---- a result counts for one model ----
for n in ('mlx', 'mlx-lm', 'mlx-vlm', 'transformers'): d = P(X['SITE'], n.replace('-', '_') + '-1.0.dist-info'); d.mkdir(parents=True); (d / 'METADATA').write_text('Metadata-Version: 2.1\nName: %s\nVersion: 1.0\n' % n)
P('denbox-runtime/llama').mkdir(); P('denbox-runtime/llama/VERSION').write_text('llama.cpp 1 (b1)'); sha = 'a' * 40; ids = ('o__Both@' + sha[:12], 'o__Both--Q4@' + sha[:12])   # one repository that holds the model for both engines
for k, ok, e in zip(ids, (False, True), (dict(runtime='bundled'), dict(runtime='llama', file='m.gguf', context=512, kv=1, variant='Q4'))):
    d = T / 'models' / k; d.mkdir(parents=True); (d / 'm.gguf').write_bytes(b'1'); hub['update'](k, repo='o/Both', commit=sha, path=str(d), kind='text', state='READY', size=1, **e); e = hub['registry']()[k]; assert X['record'](k, e, X['identity'](k, e, True), dict(ok=ok, why='' if ok else 'It failed.'))
row = dict(repo='o/Both', commit=sha, format='Safetensors', weightBytes=1, weightCeiling=1, pipeline=None, gated=False, custom_code=False, architecture=None)
assert hub['_known']([row])[0]['tested'] == 'failed' and hub['_known']([dict(row, format='GGUF')])[0]['tested'] == 'untested'
print('ok   what the GGUF variant of a repository passed is not said of its MLX model')

# ---- GGUF files ----
s = lambda x: struct.pack('<Q', len(x.encode())) + x.encode()
def value(v):
    if isinstance(v, str): return struct.pack('<I', 8) + s(v)
    if isinstance(v, float): return struct.pack('<If', 6, v)
    if isinstance(v, list): return struct.pack('<IIQ', 9, 8 if isinstance(v[0], str) else 5, len(v)) + b''.join(s(x) if isinstance(x, str) else struct.pack('<i', x) for x in v)
    return struct.pack('<II', 4, v)
WORDS = ['<s>', '</s>', '<unk>'] + [chr(c) for c in range(33, 127)] + ['Ġ', 'Ċ', 'Ġt', 'he']; E, V = 32, len(WORDS)
META = {'general.architecture': 'llama', 'general.file_type': 0, 'llama.context_length': 512, 'llama.embedding_length': E, 'llama.block_count': 1, 'llama.feed_forward_length': 64, 'llama.attention.head_count': 2, 'llama.attention.layer_norm_rms_epsilon': 1e-5, 'tokenizer.ggml.model': 'gpt2',
        'tokenizer.ggml.pre': 'default', 'tokenizer.ggml.tokens': WORDS, 'tokenizer.ggml.merges': ['Ġ t', 'h e'], 'tokenizer.ggml.bos_token_id': 0, 'tokenizer.ggml.eos_token_id': 1, 'tokenizer.chat_template': '{% for m in messages %}{{ m.content }}{% endfor %}'}
SHAPES = {'token_embd.weight': (E, V), 'output_norm.weight': (E,), 'output.weight': (E, V), **{'blk.0.%s.weight' % k: v for k, v in dict(attn_norm=(E,), attn_q=(E, E), attn_k=(E, E), attn_v=(E, E), attn_output=(E, E), ffn_norm=(E,), ffn_gate=(E, 64), ffn_down=(64, E), ffn_up=(E, 64)).items()}}
def gguf(meta={}, again=(), shapes={}, cut=0, start=b'GGUF\3\0\0\0', name='m.gguf'):
    kv = [s(k) + value(v) for k, v in {**META, **meta}.items() if v is not None] + [s(k) + value(v) for k, v in again]; sh = {k: v for k, v in {**SHAPES, **shapes}.items() if v}; head = start + struct.pack('<QQ', len(sh), len(kv)) + b''.join(kv); at = 0
    for n, d in sh.items(): head += s(n) + struct.pack('<I', len(d)) + b''.join(struct.pack('<Q', x) for x in d) + struct.pack('<IQ', 0, at); size = 4 * d[0] * (d[1] if len(d) > 1 else 1); at += -(-size // 32) * 32
    p = T / 'g'; p.mkdir(exist_ok=True); p = p / name; raw = head + b'\0' * (-len(head) % 32) + struct.pack('<f', .05) * (at // 4); p.write_bytes(raw[:len(raw) - cut]); return p
assert look(gguf())['verdict'] == 'passed'
for says, bits, label in ((0, 32, 'F32'), (15, 32, 'F32'), (2, 32, 'F32'), (7, 32, 'F32')): assert look(gguf({'general.file_type': says}))['facts']['quantization'] == dict(bits=bits, mode=label), says
print('ok   how strongly a file is compressed is taken from its weights where its label is untrue')
REFUSED = dict(twice=dict(again=[('llama.block_count', 1)]), twice2=dict(again=[('tokenizer.ggml.pre', 'default')]), other=dict(again=[('general.architecture', 'qwen3')]), align=dict(meta={'general.alignment': 0}), align3=dict(meta={'general.alignment': 3}), cut=dict(cut=1), cut2=dict(cut=4000), version=dict(start=b'GGUF\1\0\0\0'), swapped=dict(start=b'GGUF\0\0\0\3'),
               kind=dict(meta={'general.architecture': 'bert'}), unknown=dict(meta={'general.architecture': 'nothing'}), words=dict(meta={'tokenizer.ggml.model': None}), part=dict(meta={'split.count': 2}))
for n, k in REFUSED.items(): assert look(gguf(**k))['verdict'] == 'blocked', n
for n in (0, 2**31): r = look(gguf(meta={'llama.context_length': n})); assert r['verdict'] == 'blocked' and 'context length' in texts(r), n   # the engine loads these and ends in the first answer, as if memory were short
print('ok   %d damaged or lying GGUF files are refused before the engine sees them' % len(REFUSED))

# What only the engine notices, and what it writes then (llama.cpp 1.2.0, its own lines, the path made up). The owner has to learn the reason, without the path
END = ["E llama_model_load_from_file_impl: failed to load model", "E srv    load_model: failed to load model, '/Users/somebody/Library/Application Support/x/m.gguf'", 'E srv  server_run_i: exiting due to model loading error']
ONLY = [(dict(shapes={'blk.0.attn_q.weight': None}), "tensor 'blk.0.attn_q.weight' not found", "E llama_model_load: error loading model: check_tensor_dims: tensor 'blk.0.attn_q.weight' not found"), (dict(meta={'llama.context_length': None}), 'key not found in model: llama.context_length', 'E llama_model_load: error loading model: error loading model hyperparameters: key not found in model: llama.context_length'),
        (dict(shapes={'blk.0.attn_q.weight': (E, 16)}), 'has wrong shape', "E llama_model_load: error loading model: check_tensor_dims: tensor 'blk.0.attn_q.weight' has wrong shape; expected     32,     32, got     32,     16,      1,      1"), (dict(meta={'tokenizer.ggml.pre': 'odd'}), "unknown pre-tokenizer type: 'odd'", "E llama_model_load: error loading model: error loading model vocabulary: unknown pre-tokenizer type: 'odd'"),
        (dict(meta={'tokenizer.chat_template': '{% if %}'}), 'chat template', 'E srv          init: init: chat template parsing error: std::exception'), (dict(again=[('llama.block_count', 1)]), "duplicate key 'llama.block_count'", "E gguf_init_from_reader: duplicate key 'llama.block_count' for KV pair 15\nE gguf_init_from_reader: failed to read key-value pairs\nE llama_model_load: error loading model: llama_model_loader: failed to load model from /Users/somebody/m.gguf")]
for _, says, line in ONLY: got = L['why'](['I loading', *line.split('\n'), *END], 1); assert says in got and 'somebody' not in got and '/' not in got, got
assert 'm.gguf' in L['why'](END, 1) and 'somebody' not in L['why'](END, 1) and 'code 3' in L['why'](['nothing said'], 3)
print('ok   a GGUF model that cannot be loaded is explained with the reason the engine gives')
real = HERE / 'build/runtime/llama'
if (real / 'llama-server').exists():
    shutil.rmtree('denbox-runtime/llama'); P('denbox-runtime/llama').symlink_to(real)
    def engine(**k):
        p = gguf(**k)
        try: m = L['Model'](dict(file=p.name, path=str(p.parent), size=p.stat().st_size, context=512, kv=128))
        except L['EngineError'] as e: return str(e)
        try: return ''.join(c.text for c in m.stream([dict(role='user', content='the t')], 4)) and 'it answers'
        finally: m.close()
    assert engine() == 'it answers'
    for n, k in REFUSED.items(): got = engine(**k); assert got != 'it answers', n
    for k, says, _ in ONLY: got = engine(**k); assert says in got and str(T) not in got, (says, got)
    print('ok   the packaged llama.cpp itself: runs the sound file, refuses all of these, and its reasons are shown')
else: print('note the packaged llama.cpp is not here, so only its recorded lines were used')

# ---- figures in the documentation that come from the engine ----
os.chdir(HERE); have = runpy.run_path('modelcheck.py')['supported'](); said = P('docs/MODEL_COMPATIBILITY.md').read_text(); assert '`mlx_lm` (%d types) or `mlx_vlm` (%d types)' % (len(have['lm']), len(have['vlm'])) in said
print('ok   the numbers of model types in the documentation are those of the engine'); shutil.rmtree(T); print('PASS lying model files')
