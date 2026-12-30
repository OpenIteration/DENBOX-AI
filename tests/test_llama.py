"""The packaged llama.cpp itself, started as the app starts it (llamacpp.py, with its sandbox): an answer, the exact count of tokens, and calls of tools.
The model is made here and its weights are set by hand: after each sign comes a chosen one, and inside a call the grammar of the engine decides the rest.
On the processor only, in about a second. Nothing is downloaded. Without an engine in build/runtime there is only a note."""
import array, json, os, pathlib, struct, sys, tempfile
P = pathlib.Path; HERE = P.cwd(); real = HERE / 'build/runtime/llama'
if not (real / 'llama-server').exists(): print('note no engine in build/runtime, so nothing was tried'); sys.exit()
sys.dont_write_bytecode = True; sys.path.insert(0, str(HERE)); import llamacpp

s = lambda x: struct.pack('<Q', len(x.encode())) + x.encode()
def value(v):
    if isinstance(v, str): return struct.pack('<I', 8) + s(v)
    if isinstance(v, float): return struct.pack('<If', 6, v)
    if isinstance(v, list): return struct.pack('<IIQ', 9, 8 if isinstance(v[0], str) else 5, len(v)) + b''.join(s(x) if isinstance(x, str) else struct.pack('<i', x) for x in v)
    return struct.pack('<II', 4, v)
plain = [*range(33, 127), *range(161, 173), *range(174, 256)]; ALPHABET = [chr(b) for b in plain] + [chr(256 + n) for n in range(256 - len(plain))]   # how GPT-2 writes the 256 bytes
MARKS = ['<|end|>', '<|start|>', '<tool_call>', '</tool_call>']; WORDS = MARKS + ALPHABET + ['Ġt', 'he']; V = len(WORDS); E = (V + 15) // 16 * 16; LINE = 'Ċ'; at = {w: i for i, w in enumerate(WORDS)}
HEAD = ("{% if tools %}<|start|>system\n{% for t in tools %}{{ t | tojson }}\n{% endfor %}<|end|>\n{% endif %}{% for m in messages %}<|start|>{{ m.role }}\n{{ m.content or '' }}"
        "{% for c in m.tool_calls or [] %}<tool_call>\nFORM\n</tool_call>{% endfor %}<|end|>\n{% endfor %}{% if add_generation_prompt %}<|start|>assistant:{% endif %}")
JSON = HEAD.replace('FORM', '{"name": "{{ c.function.name }}", "arguments": {{ c.function.arguments | tojson }}}')
TAGS = HEAD.replace('FORM', '<function={{ c.function.name }}>\n{% for k, v in c.function.arguments | items %}<parameter={{ k }}>\n{{ v }}\n</parameter>\n{% endfor %}</function>')


def started(follows, likes=(), template=JSON):
    """The engine with a model that writes follows[sign] after each sign. likes: what it prefers a little where the grammar leaves a choice."""
    out = array.array('f', bytes(4 * V * E)); one = array.array('f', [1.] * E).tobytes(); none = lambda *d: (d, bytes(4 * d[0] * d[1])); same = array.array('f', bytes(4 * V * E))
    for a, b in follows.items(): out[at[b] * E + at[a]] = 1.
    for i in range(V): same[i * E + i] = 1.
    for w, x in dict(likes).items():
        for i in range(E): out[at[w] * E + i] += x
    meta = {'general.architecture': 'llama', 'llama.context_length': 4096, 'llama.embedding_length': E, 'llama.block_count': 1, 'llama.feed_forward_length': 64, 'llama.attention.head_count': 2, 'llama.attention.layer_norm_rms_epsilon': 1e-5,
            'tokenizer.ggml.model': 'gpt2', 'tokenizer.ggml.pre': 'default', 'tokenizer.ggml.tokens': WORDS, 'tokenizer.ggml.token_type': [3, 3, 4, 4] + [1] * (V - 4), 'tokenizer.ggml.merges': ['Ġ t', 'h e'], 'tokenizer.ggml.eos_token_id': 0, 'tokenizer.chat_template': template}
    parts = {'token_embd': ((E, V), same.tobytes()), 'output_norm': ((E,), one), 'output': ((E, V), out.tobytes()), 'blk.0.attn_norm': ((E,), one), 'blk.0.ffn_norm': ((E,), one), **{'blk.0.attn_' + k: none(E, E) for k in ('q', 'k', 'v', 'output')},
             'blk.0.ffn_gate': none(E, 64), 'blk.0.ffn_up': none(E, 64), 'blk.0.ffn_down': none(64, E)}
    head = b'GGUF' + struct.pack('<IQQ', 3, len(parts), len(meta)) + b''.join(s(k) + value(v) for k, v in meta.items()); data = b''
    for n, (d, b) in parts.items(): head += s(n + '.weight') + struct.pack('<I', len(d)) + b''.join(struct.pack('<Q', x) for x in d) + struct.pack('<IQ', 0, len(data)); data += b + bytes(-len(b) % 32)
    raw = head + bytes(-len(head) % 32) + data; P('m.gguf').write_bytes(raw); return llamacpp.Model(dict(path='.', file='m.gguf', size=len(raw), context=4096, kv=8 * E))


T = tempfile.TemporaryDirectory(); os.chdir(P(T.name).resolve()); P('denbox-runtime').mkdir(); P('denbox-runtime/llama').symlink_to(real); llamacpp.OPTIONS += ('--device', 'none', '--threads', '2')
ASK = [dict(role='user', content='Read a.txt')]; TOOL = [dict(type='function', function=dict(name='read_file', description='Read a file', parameters=dict(type='object', properties=dict(path=dict(type='string'), start=dict(type='string')), required=['path'])))]
CALL = {':': '<tool_call>', '<tool_call>': LINE, LINE: '{', '{': '"', '"': 'a', 'a': '.', '.': 't', 't': 'x', 'x': '"', '</tool_call>': '<|end|>'}
def failed(m, *a):
    try: return m.call(*a)
    except llamacpp.EngineError as e: return type(e).__name__, str(e)

m = started({':': 'H', 'H': 'e', 'e': 'y', 'y': '<|end|>'})
try:
    got = [(c.text, c.count, c.prompt_tokens, c.cut) for c in m.stream(ASK, 50)]; n = m.count(ASK); assert got == [('H', 1, n, False), ('e', 2, n, False), ('y', 3, n, False), ('', 4, n, False)], (got, n)
    assert [(c.text, c.cut) for c in m.stream(ASK, 2)] == [('H', False), ('e', False), ('', True)] and m.call(ASK, TOOL, 50) == ('Hey', [])
    print('ok   the engine answers sign by sign, counts as we do, and says when the room was used up')
    got = [(c.text, c.cut) for c in m.stream([], 50, plain='a <|start|> b: H')]; assert ''.join(t for t, _ in got) == 'ey' and not got[-1][1] and ''.join(c.text for c in m.stream([], 1, plain='H')) == 'e' and [c.cut for c in m.stream([], 1, plain='H')][-1], got   # goes on after its last sign, and nothing is put around it
    for t in ('Hey the ä\n', '<|start|>He'): assert m.text(m.tokens(t)) == t, t
    assert len(m.tokens('<|start|>He')) == 3
    print('ok   a text as it is, and the numbers of a text and back')
    form = dict(type='object', properties=dict(kind=dict(enum=['He', 'Hey']), done=dict(type='boolean')), required=['kind', 'done'], additionalProperties=False)
    got = json.loads(''.join(c.text for c in m.stream(ASK, 60, schema=form))); assert set(got) == {'kind', 'done'} and got['kind'] in ('He', 'Hey') and type(got['done']) is bool, got   # by itself it writes: Hey
    try: list(m.stream(ASK, 20, schema=dict(type='no such type')))
    except llamacpp.Schema as e: assert 'cannot be followed' in str(e)
    else: raise AssertionError('a schema nobody can follow was taken')
    told = ASK + [dict(role='assistant', content='', tool_calls=[dict(id='abcdefghi', type='function', function=dict(name='read_file', arguments=dict(path='a')))]), dict(role='tool', tool_call_id='abcdefghi', name='read_file', content='Hello')]
    assert ''.join(c.text for c in m.stream(told, 9)) == 'Hey' and m.count(told) > m.count(ASK)   # calls of before are read without any tool on offer
    print('ok   an answer follows a JSON schema, whatever the model would have written, and a schema nobody can follow is refused')
finally: m.close()

m = started(CALL, {'"': .01, '}': .02, '</tool_call>': .3, '<|end|>': .5})
try:
    came = []; got = m.call(ASK, TOOL, 200, alive=lambda: came.append(1)); assert got == ('', [('read_file', dict(path='a.tx'))]) and len(came) > 10, (got, len(came))
    again = ASK + [dict(role='assistant', content='', tool_calls=[dict(id='abcdefghi', type='function', function=dict(name='read_file', arguments=dict(path='a.tx')))]), dict(role='tool', tool_call_id='abcdefghi', name='read_file', content='Hello')]
    assert m.size(again, TOOL) > m.size(ASK, TOOL) > m.count(ASK) and m.call(again, TOOL, 200) == got
    assert failed(m, ASK, TOOL, 30) == ('Unreadable', 'It wrote a tool call that cannot be read.')   # the room ends inside the call
    print('ok   a call of a tool comes in pieces and is put together, and one that is not complete is not used')
finally: m.close()

m = started({':': '<tool_call>', '<tool_call>': LINE, LINE: '<', '<': 'K', 'K': '<|end|>'}, template=TAGS)
try: assert failed(m, ASK, TOOL, 60) == ('Unreadable', 'It wrote a tool call that cannot be read.')   # the engine itself refuses it: "does not match the expected format"
finally: m.close()
print('ok   a call that the engine itself cannot read can be asked for again'); os.chdir(HERE); T.cleanup(); print('PASS the packaged llama.cpp')
