"""What the built-in MLX engine can really do, one line for each ability, and what each line proves.

    build/runtime/bin/python3 -I tests/qualify_mlx.py                                  the libraries, with two tiny models made here
    build/runtime/bin/python3 -I tests/qualify_mlx.py --text FOLDER_OR_GGUF            a real text model
    build/runtime/bin/python3 -I tests/qualify_mlx.py --pictures FOLDER                a real picture model (docs/MODEL_COMPATIBILITY.md names one)
    … --rounds 20 --log FILE                                                           more rounds of each, and every single failure in a file

--quick (for check.command) shortens the long conversation of the tiny models. Needs nothing private and no network: every picture and conversation is made here. The two tiny models hold random numbers. They have the
parts, the names of the parts, the 4-bit packing and the settings of the models DENBOX recommends (Qwen3-8B-4bit and Qwen3-VL-4B-Instruct-4bit,
written down below and not taken from the library), so a part that a new library version renames or drops is found. What they answer means
nothing: they prove that a question, a conversation or a picture takes the right way, never that a model understands it.
A real text model may be a GGUF file of the Qwen3 family in Q8_0: its weights are packed into an MLX folder first, with its own tokenizer.
Tiny models run on the processor (--gpu: on the graphics chip, as in the app), real ones on the graphics chip. Close other models before a real run."""
import argparse, contextlib, hashlib, importlib.metadata, json, os, pathlib, random, re, runpy, shutil, signal, subprocess, sys, tempfile, time
ap = argparse.ArgumentParser(); ap.add_argument('--text'); ap.add_argument('--pictures'); ap.add_argument('--rounds', type=int, default=3); ap.add_argument('--quick', action='store_true', help='tiny models with a shorter conversation and a lower limit, for check.command'); ap.add_argument('--gpu', action='store_true', help='the tiny models on the graphics chip too'); ap.add_argument('--log', help='write the lines as JSON'); A = ap.parse_args()
P = pathlib.Path; HERE = P(__file__).resolve().parents[1]; REAL = bool(A.text or A.pictures)
os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1'); sys.dont_write_bytecode = True
import mlx.core as mx
# Before the libraries are imported: they keep it for good. mlx_vlm asks the device for a figure that only a graphics chip has
DEVICE = '0' if REAL or A.gpu else 'chip = mx.device_info(); mx.set_default_device(mx.cpu); mx.device_info = lambda *a: chip'
exec(DEVICE)
sys.path.insert(0, str(HERE))
import mlx_lm, mlx_vlm, mlxengine, outgoing, qwen
from PIL import Image, ImageDraw
probes = runpy.run_path(str(HERE / 'probes.py')); attach = runpy.run_path(str(HERE / 'attachments.py')); Image.MAX_IMAGE_PIXELS = None   # the large pictures are ours
SYSTEM = dict(role='system', content='You are a helpful assistant.'); user = lambda text: dict(role='user', content=text)

# ---- two tiny models, laid out like the recommended ones ----
MARKS = ['<|endoftext|>', '<|im_start|>', '<|im_end|>', '<|vision_start|>', '<|vision_end|>', '<|vision_pad|>', '<|image_pad|>', '<|video_pad|>', '<tool_call>', '</tool_call>', '<think>', '</think>']
CALLS = ("{% if tools %}<|im_start|>system\n# Tools\n{% for tool in tools %}{{ tool | tojson }}\n{% endfor %}Answer with <tool_call>\n{\"name\": ..., \"arguments\": ...}\n</tool_call><|im_end|>\n{% endif %}{% for m in messages %}<|im_start|>{{ m.role }}\n"
         "{% if m.content is string %}{{ m.content }}{% else %}{% for c in m.content %}{% if c.type == 'image' %}<|vision_start|><|image_pad|><|vision_end|>{% else %}{{ c.text }}{% endif %}{% endfor %}{% endif %}"
         "{% for tool_call in m.tool_calls or [] %}{% set tool_call = tool_call.function %}<tool_call>\n{\"name\": \"{{ tool_call.name }}\", \"arguments\": {{ tool_call.arguments | tojson }}}\n</tool_call>{% endfor %}<|im_end|>\n{% endfor %}{% if add_generation_prompt %}<|im_start|>assistant\n")
# Qwen3 thinks unless told not to. The template of Qwen3-VL-Instruct has no word about thinking
TEMPLATES = dict(text=CALLS + "{% if enable_thinking is defined and enable_thinking is false %}<think>\n\n</think>\n\n{% endif %}{% endif %}", pictures=CALLS + '{% endif %}')


def tokenizer(folder, template):
    from tokenizers import Tokenizer, decoders, models, pre_tokenizers
    from transformers import PreTrainedTokenizerFast
    t = Tokenizer(models.BPE(vocab={c: i for i, c in enumerate(sorted(pre_tokenizers.ByteLevel.alphabet()))}, merges=[])); t.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False); t.decoder = decoders.ByteLevel()
    f = PreTrainedTokenizerFast(tokenizer_object=t, eos_token='<|im_end|>', pad_token='<|endoftext|>', additional_special_tokens=MARKS, chat_template=template); f.save_pretrained(folder)
    return {m: f.convert_tokens_to_ids(m) for m in MARKS}, len(f)


def tiny(folder, kind, lose=None):
    """lose: the name of a part to leave out, which the library has to notice."""
    folder.mkdir(); ids, size = tokenizer(folder, TEMPLATES[kind]); weights = {}; mx.random.seed(11)
    def plain(name, *shape, scale=.02): weights[name] = (mx.random.normal(shape) * scale if len(shape) > 1 else mx.ones(shape)).astype(mx.bfloat16)
    def packed(name, out, into):
        w = mx.random.normal((out, into)) * .3
        if out == size:   # words: the marks for an end, for thinking and for a tool never win, so it is known how an answer goes
            for k in ('<|im_end|>', '<|endoftext|>', '<think>', '</think>', '<tool_call>'): w[ids[k]] = 0
        weights.update(zip((name + '.weight', name + '.scales', name + '.biases'), mx.quantize(w.astype(mx.bfloat16), group_size=64, bits=4)))
    def layer(name, out, into): plain(name + '.weight', out, into, scale=.1); weights[name + '.bias'] = mx.zeros((out,), mx.bfloat16)
    def norm(name, width): plain(name + '.weight', width); weights[name + '.bias'] = mx.zeros((width,), mx.bfloat16)
    pre = 'language_model.model.' if kind == 'pictures' else 'model.'; packed(pre + 'embed_tokens', size, 128); plain(pre + 'norm.weight', 128)
    for n in range(2):
        at = '%slayers.%d.' % (pre, n)
        for name, out, into in (('self_attn.q_proj', 256, 128), ('self_attn.k_proj', 128, 128), ('self_attn.v_proj', 128, 128), ('self_attn.o_proj', 128, 256), ('mlp.gate_proj', 256, 128), ('mlp.up_proj', 256, 128), ('mlp.down_proj', 128, 256)): packed(at + name, out, into)
        for name, width in (('self_attn.q_norm', 128), ('self_attn.k_norm', 128), ('input_layernorm', 128), ('post_attention_layernorm', 128)): plain(at + name + '.weight', width)
    shape = dict(hidden_size=128, num_hidden_layers=2, intermediate_size=256, num_attention_heads=2, num_key_value_heads=1, head_dim=128, rms_norm_eps=1e-6, vocab_size=size, hidden_act='silu', attention_bias=False, eos_token_id=ids['<|im_end|>'])
    pack = dict(group_size=64, bits=4, mode='affine')
    if kind == 'text':
        packed('lm_head', size, 128); config = dict(shape, model_type='qwen3', architectures=['Qwen3ForCausalLM'], max_position_embeddings=40960, rope_theta=1000000, rope_scaling=None, tie_word_embeddings=False, torch_dtype='bfloat16', use_sliding_window=False)
    else:
        v = 'vision_tower.'; plain(v + 'patch_embed.proj.weight', 64, 2, 16, 16, 3, scale=.05); weights[v + 'patch_embed.proj.bias'] = mx.zeros((64,), mx.bfloat16); plain(v + 'pos_embed.weight', 2304, 64)
        for n in range(4):
            for name, out, into in (('attn.qkv', 192, 64), ('attn.proj', 64, 64), ('mlp.linear_fc1', 128, 64), ('mlp.linear_fc2', 64, 128)): layer('%sblocks.%d.%s' % (v, n, name), out, into)
            for name in ('norm1', 'norm2'): norm('%sblocks.%d.%s' % (v, n, name), 64)
        for name, width in [('merger', 64)] + [('deepstack_merger_list.%d' % n, 256) for n in range(3)]: norm(v + name + '.norm', width); layer(v + name + '.linear_fc1', 256, 256); layer(v + name + '.linear_fc2', 128, 256)
        config = dict(model_type='qwen3_vl', architectures=['Qwen3VLForConditionalGeneration'], tie_word_embeddings=True, eos_token_id=None, image_token_id=ids['<|image_pad|>'], video_token_id=ids['<|video_pad|>'], vision_start_token_id=ids['<|vision_start|>'], vision_end_token_id=ids['<|vision_end|>'],
                      text_config=dict(shape, model_type='qwen3_vl_text', tie_word_embeddings=True, max_position_embeddings=262144, rope_theta=5000000, rope_scaling=dict(mrope_interleaved=True, mrope_section=[24, 20, 20], rope_type='default'), dtype='bfloat16'),
                      vision_config=dict(model_type='qwen3_vl', depth=4, hidden_size=64, intermediate_size=128, num_heads=2, in_channels=3, patch_size=16, spatial_merge_size=2, temporal_patch_size=2, out_hidden_size=128, num_position_embeddings=2304, deepstack_visual_indexes=[0, 1, 2], tie_word_embeddings=True, hidden_act='gelu_pytorch_tanh'))
        (folder / 'preprocessor_config.json').write_text(json.dumps(dict(image_processor_type='Qwen2VLImageProcessorFast', processor_class='Qwen3VLProcessor', patch_size=16, merge_size=2, temporal_patch_size=2, image_mean=[.5] * 3, image_std=[.5] * 3, size=dict(shortest_edge=65536, longest_edge=16777216), min_pixels=None, max_pixels=None)))
        # The recommended picture model carries the index of the model it was packed from: other files, other names (seen 2026-12-23)
        (folder / 'model.safetensors.index.json').write_text(json.dumps(dict(metadata=dict(total_size=1), weight_map={k.replace('language_model.model', 'model.language_model').replace('vision_tower', 'model.visual'): 'model-00001-of-00002.safetensors' for k in weights if not k.endswith(('.scales', '.biases'))})))
    if lose: del weights[lose]
    mx.save_safetensors(str(folder / 'model.safetensors'), weights, metadata=dict(format='mlx')); (folder / 'config.json').write_text(json.dumps(dict(config, quantization=pack, quantization_config=pack))); return folder


def unpacked(gguf, folder):
    """An MLX folder with the weights of a Qwen3 GGUF file in Q8_0. MLX reads them as they are (8 bits, groups of 32); only the names differ."""
    from tokenizers import AddedToken, Tokenizer, decoders, models, normalizers, pre_tokenizers, Regex
    from transformers import PreTrainedTokenizerFast
    w, m = mx.load(gguf, return_metadata=True); n = lambda k: m['qwen3.' + k].item()
    if m.get('general.architecture') != 'qwen3' or 'token_embd.scales' not in w: raise SystemExit('Only a GGUF file of the Qwen3 family in Q8_0 can be used here.')
    names = [('attn_output', 'self_attn.o_proj'), ('token_embd', 'model.embed_tokens'), ('output_norm', 'model.norm'), ('output.', 'lm_head.'), ('blk.', 'model.layers.')] + [(a + '_norm', 'self_attn.%s_norm' % a[-1]) for a in ('attn_q', 'attn_k')] + \
            [('attn_norm', 'input_layernorm'), ('ffn_norm', 'post_attention_layernorm')] + [('attn_' + a, 'self_attn.%s_proj' % a) for a in 'qkv'] + [('ffn_' + a, 'mlp.%s_proj' % a) for a in ('gate', 'up', 'down')]
    def named(k):
        for a, b in names: k = k.replace(a, b)
        return k
    folder.mkdir(); mx.save_safetensors(str(folder / 'model.safetensors'), {named(k): v for k, v in w.items()}, metadata=dict(format='mlx')); words, kinds = m['tokenizer.ggml.tokens'], m['tokenizer.ggml.token_type'].tolist()
    t = Tokenizer(models.BPE(vocab={x: i for i, x in enumerate(words)}, merges=[tuple(x.split(' ')) for x in m['tokenizer.ggml.merges']])); t.normalizer = normalizers.NFC(); t.decoder = decoders.ByteLevel()
    t.pre_tokenizer = pre_tokenizers.Sequence([pre_tokenizers.Split(Regex(r"(?i:'s|'t|'re|'ve|'m|'ll|'d)|[^\r\n\p{L}\p{N}]?\p{L}+|\p{N}| ?[^\s\p{L}\p{N}]+[\r\n]*|\s*[\r\n]+|\s+(?!\S)|\s+"), 'isolated'), pre_tokenizers.ByteLevel(add_prefix_space=False, use_regex=False)])   # tokenizer.ggml.pre = qwen2
    t.add_special_tokens([AddedToken(x, normalized=False, special=True) for x, k in zip(words, kinds) if k == 3]); t.add_tokens([AddedToken(x, normalized=False) for x, k in zip(words, kinds) if k == 4]); end = m['tokenizer.ggml.eos_token_id'].item()
    PreTrainedTokenizerFast(tokenizer_object=t, eos_token=words[end], pad_token=words[m['tokenizer.ggml.padding_token_id'].item()], chat_template=m['tokenizer.chat_template']).save_pretrained(folder); pack = dict(group_size=32, bits=8)
    (folder / 'config.json').write_text(json.dumps(dict(model_type='qwen3', architectures=['Qwen3ForCausalLM'], hidden_size=n('embedding_length'), num_hidden_layers=n('block_count'), intermediate_size=n('feed_forward_length'), num_attention_heads=n('attention.head_count'),
        num_key_value_heads=n('attention.head_count_kv'), head_dim=n('attention.key_length'), rms_norm_eps=n('attention.layer_norm_rms_epsilon'), rope_theta=n('rope.freq_base'), max_position_embeddings=n('context_length'), vocab_size=len(words), tie_word_embeddings='output.weight' not in w, eos_token_id=end, quantization=pack))); return folder


# ---- one line for each ability ----
rows, first, failed = [], [], []
TINY, TRUE, FAKE = 'real library, tiny model of random numbers', 'real library, real model', 'stand-in for the model'


def line(engine, ability, proof, f, *a):
    if proof == TRUE and int(subprocess.check_output(['/usr/sbin/sysctl', '-n', 'kern.memorystatus_vm_pressure_level'])) > 1: raise SystemExit('Stopped: this Mac is short of memory. Close other programs and start again.')
    t = time.monotonic(); failed.clear()
    try: seen, ok = f(*a), True
    except Exception as e: seen, ok = '%s: %s' % (type(e).__name__, e), False
    rows.append(dict(engine=engine, ability=ability, proof=proof, ok=ok, seen=seen, failed=list(failed), seconds=round(time.monotonic() - t, 1))); print('%s  %-8s  %-26s  %s, %.0f s\n      %s' % ('ok  ' if ok else 'FAIL', engine, ability, proof, rows[-1]['seconds'], seen), flush=True)


def watch(lib):
    """Keeps the numbers the model gave for the first word of each answer: they show whether two questions were the same to it."""
    real = lib.stream_generate
    def f(*a, **k):
        for n, r in enumerate(real(*a, **k)):
            if not n: first.append(r.logprobs.astype(mx.float32))
            yield r
    lib.stream_generate = f


def same(a, b): return mx.allclose(a, b, atol=1e-3).item()


def ask(m, messages, limit=40, **k):
    out = ''
    for r in m.stream(messages, limit, **k): out += r.text
    return out, r


@contextlib.contextmanager
def worker(folder, kind, question, past=(), pictures=(), **env):
    """The program that writes the answers in the app, as the app starts it, with a data folder of its own."""
    with tempfile.TemporaryDirectory() as t:
        d = P(t).resolve(); [shutil.copy(f, d) for f in HERE.glob('*.py')]; (d / 'denbox-runtime/bin').mkdir(parents=True); (d / 'denbox-runtime/bin/python3').touch()   # only looked for
        (d / 'active-model.json').write_text(json.dumps(dict(runtime='bundled', key='k', path=str(folder), kind='vision' if kind == 'pictures' else 'text')))
        if sum(f.stat().st_size for f in P(folder).glob('*.safetensors')) < 2**27:   # a tiny model: whether this Mac is short of memory just now says nothing about it
            (d / 'bin').mkdir(); (d / 'bin/sysctl').write_text('#!/bin/sh\necho 1\n'); (d / 'bin/sysctl').chmod(0o755); env['PATH'] = '%s:/usr/bin:/bin:/usr/sbin:/sbin' % (d / 'bin')
        start = 'import runpy, sys; sys.path.insert(0, "."); import mlx.core as mx; %s; runpy.run_path("worker4.py", run_name="__main__")' % DEVICE
        p = subprocess.Popen([sys.executable, '-I', '-c', start], cwd=d, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True, env={**{k: v for k, v in os.environ.items() if not k.startswith('HARBOR')}, 'HARBOR_IMAGES': json.dumps(list(map(str, pictures))), **env})
        p.stdin.write(json.dumps([1, question, list(past)]) + '\n'); p.stdin.close()
        try: yield p
        finally:
            with contextlib.suppress(ProcessLookupError, PermissionError): os.killpg(p.pid, signal.SIGKILL)
            p.wait(); p.stdout.close(); p.stderr.close()


def answer(*a, **k):
    with worker(*a, **k) as p:
        got = [json.loads(l) for l in p.stdout]
        if not got or 'answer' not in got[-1]: raise AssertionError('no answer: ' + p.stderr.read()[-300:])
        return got[-1], [g['stream'] for g in got if 'stream' in g]


def every(what, f, n=None):
    """Each round by itself, all of them, also after one that failed. All have to be right; every failure is counted and kept."""
    n = n or A.rounds; bad = []
    for k in range(n):
        try: f()
        except (AssertionError, ValueError) as e: bad.append('round %d: %s' % (k + 1, str(e)[:300]))
    failed.extend(bad); assert not bad, '%d of %d rounds right (%s): %s' % (n - len(bad), n, what, '; '.join(bad[:3])); return '%s, %d of %d rounds' % (what, n, n)


def rounds(m, what, real):
    """A test the app runs after a download (probes.py). A tiny model must fail it with a reason, and without breaking off."""
    if not real:
        v = probes['PROBES'][what](m); assert not v['ok'] and v['why'], v; return 'the test of the app ended with a verdict: ' + v['why']
    got = [probes['PROBES'][what](m) for _ in range(A.rounds)]; good = sum(v['ok'] for v in got); failed.extend('round %d: %s (%s)' % (n, v['why'], v['answer']) for n, v in enumerate(got, 1) if not v['ok']); assert good * 2 > A.rounds, '%d of %d: %s' % (good, A.rounds, got); return '%d of %d rounds of the test of the app passed' % (good, A.rounds)


def text(m, folder, kind, real):
    if real:
        out, r = ask(m, [SYSTEM, user('What is the capital of France? Answer with one word.')], 200); assert 'Paris' in out and not r.cut, out
        got, _ = answer(folder, kind, 'What is the capital of France? Answer with one word.'); assert 'Paris' in got['answer'] and not got['stats']['cut'], got; return rounds(m, 'text', real) + '; the program of the app answered “%s” in %d tokens and ended by itself' % (got['answer'], got['stats']['tokens'])
    ids = m.ids([SYSTEM, user('Hello')]); out, r = ask(m, [SYSTEM, user('Hello')]); assert (r.prompt_tokens, r.count, r.cut) == (len(ids), 40, True), (r.prompt_tokens, r.count, r.cut); a = first[-1]
    ask(m, [SYSTEM, user('Hullo')]); assert not same(a, first[-1]); out2, _ = ask(m, [SYSTEM, user('Hello')]); assert out2 == out and same(a, first[-1]), 'the same question gave another answer'
    # The mark that ends an answer: a copy of the model for which a token this answer holds is that mark
    seen = [int(x.token) for x in m.run(ids, 40)]; mark = seen[len(seen) // 2]; stop = folder.with_name(kind + '-ends'); shutil.copytree(folder, stop); c = json.loads((stop / 'config.json').read_text()); c['eos_token_id'] = mark; c.get('text_config', {})['eos_token_id'] = mark; (stop / 'config.json').write_text(json.dumps(c))
    e = mlxengine.load(str(stop), kind == 'pictures'); _, r = ask(e, [SYSTEM, user('Hello')]); e.close(); assert r.count == seen.index(mark) + 1 and not r.cut, (r.count, seen.index(mark), r.cut)
    got, _ = answer(folder, kind, 'Tell me about lighthouses.'); assert got['stats']['tokens'] and got['stats']['read'] > 100, got
    return 'reads exactly the prompt of the chat template, repeats itself for the same question, ends at the end mark (%d tokens) and at the limit; the program of the app answers with it' % r.count


def long(m, folder, kind, real):
    turns = [('Turn %d: what do you know about %s number %d?' % (n, random.choice(probes['THINGS']), n), ' '.join('It is a %s %s.' % (random.choice(probes['KINDS']), random.choice(probes['THINGS'])) for _ in range(60 if real else 20)), '[]') for n in range(8 if A.quick and not real else 40)]
    if real:
        def once():
            nonlocal r; code = str(random.randrange(1000, 10000)); past = [('The code of the red door is %s. Please remember it.' % code, 'I will remember it.', '[]')] + turns; out, r = ask(m, [SYSTEM] + outgoing.history(past) + [user('What is the code of the red door? Answer with the number only.')], 200)
            assert code in out, '%r instead of %s after %d tokens' % (out[:80], code, r.prompt_tokens)
        r = None; done = every('a number from the first message found again', once); return '%s, after %d tokens' % (done, r.prompt_tokens)
    messages = [SYSTEM] + outgoing.history(turns) + [user('And now?')]; ids = m.ids(messages); _, r = ask(m, messages, 4); a = first[-1]; assert r.prompt_tokens == len(ids) > (2000 if A.quick else 12000), (r.prompt_tokens, len(ids))
    messages[1] = user('Turn 0: something else entirely, please?'); ask(m, messages, 4); assert not same(a, first[-1]), 'the first message did not reach the model'
    most = 4096 if A.quick else 32768; os.environ['HARBOR_BENCH_LIMIT'] = str(most); pad = most - len(m.ids([SYSTEM, user('')])); _, r = ask(m, [SYSTEM, user('x' * pad)], 2); assert r.prompt_tokens == most
    for more in [{}] + [dict(images=[Image.new('RGB', (64, 64))])] * (kind == 'pictures'):
        try: ask(m, [SYSTEM, user('x' * (pad + 1))], 2, **more); raise AssertionError('a prompt over the limit was read' + (' with a picture' if more else ''))
        except ValueError as e: assert 'too long' in str(e), e
    del os.environ['HARBOR_BENCH_LIMIT']; return 'all %d tokens of %d turns are read, a change in the first message changes the answer; %d tokens are read, one more is refused in words' % (len(ids), len(turns), most)


def stop(m, folder, kind, real):
    quell = {}; src = (HERE / 'studio.py').read_text(); exec('import os, signal, subprocess, time\n' + re.search(r'^def quell\(.*?(?=^def )', src, re.M | re.S)[0], quell)
    with worker(folder, kind, 'Write a very long story about a lighthouse, with as many details as you can.') as p:
        for l in p.stdout:
            v = json.loads(l); assert 'answer' not in v, 'it had ended before it could be stopped: %s' % v
            if 'Generating' in v.get('status', ''): break
        t = time.monotonic(); quell['quell'](p); took = time.monotonic() - t; assert p.poll() is not None and took < 2, took
        try: os.killpg(p.pid, 0); raise AssertionError('something of it still runs')
        except (ProcessLookupError, PermissionError): pass
    steps = m.stream([SYSTEM, user('Count from one to a hundred.')], 500); [next(steps) for _ in range(3)]; steps.close(); a = first[-1]
    ask(m, [SYSTEM, user('Count from one to a hundred.')], 3); assert same(a, first[-1]), 'the answer after a stopped one differs'
    return 'the program was gone %.2f s after Stop, in the middle of an answer; a question after an answer that was broken off is answered as if new' % took


def think(m, folder, kind, real):
    q = 'Anna has 3 boxes with 14 apples each and gives 9 apples away. How many apples are left?'; quiet, deep = (m.ids([SYSTEM, user(q)], t) for t in (False, True)); can = 'enable_thinking' in m.tokenizer.chat_template
    got, streamed = answer(folder, kind, q, HARBOR_DEPTH='Deep'); plain, _ = answer(folder, kind, q)
    assert '<think>' not in got['answer'] + plain['answer'], (got, plain)
    if not can:   # the recommended picture model: what it writes is the answer, not thinking that never ended
        assert quiet == deep and 'reasoning budget' not in got['answer'] and streamed, 'thought to be thinking: %s' % got['answer'][:90]; return 'this model has no thinking to switch on: with Deep its answer is shown as it is written, like any other'
    assert quiet != deep and m.tokenizer.decode(quiet).endswith('<think>\n\n</think>\n\n'), 'the switch does not reach the prompt'
    if not real:
        assert 'reasoning budget' in got['answer'] and got['stats']['tokens'] == 8192 and not streamed, got; return 'the switch changes the prompt; thinking that does not end within 8,192 tokens is not shown as an answer, and the app says so'
    out, r = ask(m, [SYSTEM, user(q)], 8192, think=True); thought, mark, said = out.partition('</think>'); assert mark and len(thought) > 40 and '33' in said, out[-200:]; assert '33' in got['answer'] and got['stats']['tokens'] > plain['stats']['tokens'], (got, plain)
    return 'it thought for %d characters, then answered 33; in the app the thinking is not shown (%d tokens with Deep, %d without)' % (len(thought), got['stats']['tokens'], plain['stats']['tokens'])


def reader(m):
    """The real reader of tool calls in the library, for the template of this model, given written answers."""
    given = [probes['tool']('find_box', 'Finds a box.', number='Number')]; one = '<tool_call>\n{"name": "find_box", "arguments": {"number": "12"}}\n</tool_call>'
    e = mlxengine.Model(m.model, m.processor, m.vision); e.run = lambda ids, limit, *more: [mlxengine.Step(e.said, 1, 1., len(ids), False)]
    for e.said, want in (('I look.\n' + one + '<|im_end|>', ('I look.', [('find_box', dict(number='12'))])), (one + '\n' + one, ('', [('find_box', dict(number='12'))] * 2)), ('I would use the tool find_box.', ('I would use the tool find_box.', []))): got = e.call([user('Where is box 12?')], given, 9); assert got == want, (got, want)
    e.said = one[:40]
    try: e.call([user('Where is box 12?')], given, 9); raise AssertionError('half a call was taken for one')
    except ValueError as x: assert 'cannot be read' in str(x)
    return 'one call, two calls, only talk about a tool, and half a call are told apart by the reader the library picks for this template'


def drawn(d):
    """Everything a person may attach, made here."""
    (d / 'pics').mkdir(exist_ok=True); f = lambda n: d / 'pics' / n
    for n, c, s in (('red.png', 'red', 'circle'), ('blue.png', 'blue', 'square')): probes['draw'](c, s).save(f(n))
    flag = Image.new('RGB', (1200, 800), (220, 20, 20)); ImageDraw.Draw(flag).rectangle((0, 400, 1200, 800), fill=(20, 60, 220)); flag.save(f('flag.png'))   # red above, blue below
    x = Image.Exif(); x[0x0112] = 6; flag.transpose(Image.Transpose.ROTATE_90).save(f('turned.png'), exif=x)   # as a phone writes it: lying, with a note how to turn it
    big = Image.new('RGB', (7000, 5000), 'white'); ImageDraw.Draw(big).ellipse((1500, 500, 5500, 4500), fill=(20, 150, 40)); big.save(f('big.png')); Image.new('RGB', (9000, 8000)).save(f('huge.png')); Image.new('RGB', (12000, 20), 'white').save(f('strip.png'))
    whole = f('flag.png').read_bytes(); flag.save(f('whole.jpg')); photo = f('whole.jpg').read_bytes()
    for n, b in (('cut.png', whole[:len(whole) // 2]), ('cut.jpg', photo[:len(photo) // 2]), ('zeros.png', bytes(4000)), ('words.jpg', b'This is not a picture.\n' * 50), ('head.png', whole[:40])): f(n).write_bytes(b)
    return f


def one(m, f, folder, real):
    if real: return rounds(m, 'picture', real)
    q = [SYSTEM, user('What is this?')]; a, b = (ask(m, q, images=qwen.pictures([f(n)]))[1] for n in ('red.png', 'blue.png')); assert not same(*first[-2:]), 'two different pictures were the same to the model'
    words = len(m.ids([SYSTEM, user([dict(type='image'), dict(type='text', text='What is this?')])])); assert a.prompt_tokens == b.prompt_tokens == words - 1 + 14 * 14, (a.prompt_tokens, words)   # 448 points: 14 × 14 parts of 32
    got, _ = answer(folder, 'pictures', 'What is this?', pictures=[f('red.png')]); assert got['stats']['tokens'] and got['stats']['read'] > 14 * 14, got
    return 'a picture of 448 × 448 becomes 196 tokens before the question, and another picture gives other numbers; the program of the app takes it'


def several(m, f, folder, real):
    if real:
        def once():
            c = random.sample(sorted(probes['COLOURS']), 2); out, _ = ask(m, [user('There are two pictures, each with one coloured shape. What colour is the shape in the first picture, and what colour in the second? Answer with the two colours only, in this order.')], 600, images=[probes['draw'](x, 'square') for x in c])
            got = [w for w in re.findall('[a-z]+', probes['after'](out).lower().replace('violet', 'purple')) if w in probes['COLOURS']]; assert got == c, '%s instead of %s' % (out[:80], c)
        return every('the colours of two pictures named in their order', once)
    q = [SYSTEM, user('Compare.')]; run = lambda *n: ask(m, q, images=qwen.pictures([f(x) for x in n]))[1].prompt_tokens; single = run('red.png'); two = run('red.png', 'blue.png'); a = first[-1]; run('blue.png', 'red.png'); assert not same(a, first[-1]), 'the order of the pictures made no difference'
    assert two - single == 14 * 14 + 2 and run(*['red.png'] * 4) - single == 3 * (14 * 14 + 2) == run(*['red.png'] * 6) - single, two   # each with the marks before and after it
    return 'two pictures are both read, and in their order; four at most'


def odd(m, f, folder, real):
    prepared = {n: P.cwd() / 'drafts' / attach['stage'](f(n), n)['file'] for n in ('flag.png', 'turned.png', 'big.png', 'strip.png')}; size = {n: qwen.pictures([p])[0].size for n, p in prepared.items()}
    assert size['flag.png'] == size['turned.png'] == (1024, 683) and size['big.png'] == (1024, 732), size
    try: attach['stage'](f('huge.png'), 'huge.png'); raise AssertionError('72 million points were accepted')
    except attach['Refused'] as e: assert 'too many pixels' in str(e)
    if real:
        for n in ('flag.png', 'turned.png'): out, _ = ask(m, [user('The picture has two coloured halves, one above the other. What colour is the upper half? Answer with one word.')], 600, images=qwen.pictures([prepared[n]])); assert 'red' in probes['after'](out).lower() and 'blue' not in probes['after'](out).lower(), (n, out)
        out, _ = ask(m, [user('What shape is in this picture, and what colour is it? Answer with two words.')], 600, images=qwen.pictures([prepared['big.png']])); assert 'green' in out.lower() and 'circle' in out.lower(), out
    else:
        q = [SYSTEM, user('What is this?')]; _, r = ask(m, q, images=qwen.pictures([prepared['flag.png']])); ask(m, q, images=qwen.pictures([prepared['turned.png']])); assert same(*first[-2:]), 'the turned picture is another one to the model'
        ask(m, q, images=qwen.pictures([f('turned.png')])); assert not same(*first[-2:]), 'this check cannot tell a turned picture'; _, b = ask(m, q, images=qwen.pictures([prepared['big.png']])); assert b.prompt_tokens - r.prompt_tokens == 32 * (23 - 21), (b.prompt_tokens, r.prompt_tokens)
    got, _ = answer(folder, 'pictures', 'What is this?', pictures=[prepared['strip.png']]); assert got.get('stats', {}).get('tokens'), 'a very narrow picture: ' + got['answer']
    return 'a photo stored lying is the same to the model as the upright one%s; 7000 × 5000 points become 1024 × 732; 72 million are refused in words; a strip of 12000 × 20 is read' % (', and its upper half is named rightly' if real else '')


def words_in(m, f, folder, real):
    """Real models only: a tiny one takes the same way as with any picture."""
    from PIL import ImageFont
    def once():
        code = '%s %d' % (random.choice(probes['THINGS']).upper(), random.randrange(1000, 10000)); im = Image.new('RGB', (900, 500), 'white'); d = ImageDraw.Draw(im); d.text((60, 60), 'Delivery note', fill='black', font=ImageFont.load_default(36)); d.text((60, 200), code, fill='black', font=ImageFont.load_default(56)); d.text((60, 380), 'Handle with care', fill='gray', font=ImageFont.load_default(28))
        out, _ = ask(m, [user('The second line of this note is a word and a number. Write only that line.')], 200, images=[im]); assert code in ' '.join(probes['after'](out).upper().split()), '%r instead of %s' % (out[:80], code)
    return every('one line of a printed note read exactly', once)


def chart(m, f, folder, real):
    from PIL import ImageFont
    def once():
        names = random.sample(['North', 'South', 'East', 'West', 'Coast', 'Hills'], 4); tall = random.sample([20, 40, 60, 80, 100], 4); im = Image.new('RGB', (1000, 700), 'white'); d = ImageDraw.Draw(im); font = ImageFont.load_default(28)
        for v in range(0, 101, 20): y = 600 - v * 5; d.line((110, y, 960, y), fill='lightgray'); d.text((40, y - 18), str(v), fill='black', font=font)
        for n, (name, v) in enumerate(zip(names, tall)): x = 150 + n * 210; d.rectangle((x, 600 - v * 5, x + 130, 600), fill=(20, 60, 220)); d.text((x + 20, 620), name, fill='black', font=font)
        for ask_, want in (('Which region has the highest bar? Answer with its name only.', names[tall.index(max(tall))]), ('What value does the bar of %s reach on the scale? Answer with the number only.' % names[0], str(tall[0]))):
            out, _ = ask(m, [user('This is a bar chart. ' + ask_)], 200, images=[im]); assert re.findall(r'\w+', probes['after'](out).lower()) == [want.lower()], '%s → %r instead of %s; bars %s' % (ask_[:40], out[:80], want, dict(zip(names, tall)))
    return every('the highest bar of a made-up chart named, and the height of one read', once)


def broken(m, f, folder, real):
    for n in ('cut.png', 'cut.jpg', 'zeros.png', 'words.jpg', 'head.png'):
        try: attach['stage'](f(n), n); raise AssertionError(n + ' was accepted')
        except attach['Refused'] as e: assert str(e), n
    kept = P.cwd() / 'drafts' / attach['stage'](f('flag.png'), 'flag.png')['file']; kept.write_bytes(kept.read_bytes()[:900]); got, _ = answer(folder, 'pictures', 'What is this?', pictures=[kept]); assert got['answer'].startswith('Could not finish') and 'No such file' not in got['answer'] and 'stats' not in got, got
    return 'five damaged files are refused when they are attached, and one damaged afterwards ends with a message and no answer (“%s”)' % got['answer'][:90]


def main(home):
    os.chdir(home); attach['stage'].__globals__['DRAFTS'] = home / 'drafts'; watch(mlx_lm); watch(mlx_vlm)
    print('Engine: ' + ', '.join('%s %s' % (n, importlib.metadata.version(n)) for n in ('mlx', 'mlx-lm', 'mlx-vlm', 'transformers')))
    given = {k: v for k, v in (('text', A.text), ('pictures', A.pictures)) if v} or dict(text=None, pictures=None)
    for kind, path in given.items():
        real = bool(path); proof = TRUE if real else TINY
        folder = tiny(home / kind, kind) if not real else unpacked(path, home / kind) if path.endswith('.gguf') else P(path).resolve(); m = mlxengine.load(str(folder), kind == 'pictures')
        print('\n%s: %s, model type %s' % (kind, path or 'tiny model of random numbers', json.loads((folder / 'config.json').read_text())['model_type']))
        if real:   # which model exactly: the sums stand on its page at Hugging Face too
            for w in sorted(P(path).glob('*.safetensors')) if P(path).is_dir() else [P(path)]:
                with w.open('rb') as o: print('  %s: %d bytes, SHA-256 %s' % (w.name, w.stat().st_size, hashlib.file_digest(o, 'sha256').hexdigest()))
        for name, f in (('text', text), ('a long conversation', long), ('stop', stop), ('thinking', think)): line(kind, name, proof, f, m, folder, kind, real)
        for name, what in (('data as JSON', 'structured'), ('tools', 'tools'), ('controls by number', 'controls')): line(kind, name, proof, rounds, m, what, real)
        line(kind, 'tools: reading a call', FAKE, reader, m)
        if kind == 'pictures':
            f = drawn(home)
            for name, g in (('one picture', one), ('several pictures', several), ('turned and very large', odd), *((('words in a picture', words_in), ('a chart', chart)) if real else ()), ('damaged pictures', broken)): line(kind, name, proof, g, m, f, folder, real)
        if not real: line(kind, 'a missing part is noticed', proof, missing, home, kind)
        m.close()
    bad = [r for r in rows if not r['ok']]; print('\n%d of %d lines hold.' % (len(rows) - len(bad), len(rows)), 'Real text model: %s. Real picture model: %s.' % tuple('yes' if x else 'NOT TESTED in this run' for x in (A.text, A.pictures)))
    if A.log: P(A.log).write_text(json.dumps(rows, indent=1, ensure_ascii=False) + '\n')
    if not A.pictures: print('Whether a model understands pictures is not shown by this run.')
    print('FAIL' if bad else 'PASS the MLX engine, as far as each line says'); return bool(bad)


def missing(home, kind):
    lose = 'model.layers.1.self_attn.q_norm.weight' if kind == 'text' else 'vision_tower.deepstack_merger_list.1.linear_fc2.weight'
    try: mlxengine.load(str(tiny(home / (kind + '-short'), kind, lose)), kind == 'pictures')
    except ValueError as e: assert lose in str(e), e; return 'a model without %s is not loaded' % lose
    raise AssertionError('loaded without ' + lose)


if __name__ == '__main__':
    if A.log: A.log = str(P(A.log).resolve())
    for k in ('text', 'pictures'):
        if getattr(A, k): setattr(A, k, str(P(getattr(A, k)).resolve(strict=True)))
    with tempfile.TemporaryDirectory() as t: sys.exit(main(P(t).resolve()))
