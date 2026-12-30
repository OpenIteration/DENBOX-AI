"""The forms of the local API (forms.py): what a client sends reaches the engine in one common shape, and what the engine says comes back in the words of that client, whole and in
pieces. The engine is a stand-in that repeats what it was given and calls tools when told to, so nothing here says that a model does it well. The real clients of OpenAI, Anthropic and Ollama:
.engineering/tests/real/clients.py. A schema for the answer is tried with the real engine and a model of random numbers."""
import base64, http.client, io, json, os, pathlib, runpy, subprocess, sys, tempfile, threading, time
here = pathlib.Path.cwd(); PY = sys.executable; os.environ['DENBOX_NO_KEYCHAIN'] = '1'; ok = lambda t: print('ok  ', t, flush=True)
room = tempfile.TemporaryDirectory(); home = pathlib.Path(room.name).resolve() / 'data'; home.mkdir()
for f in here.glob('*.py'): (home / f.name).symlink_to(f)
(home / 'denbox-runtime').symlink_to(sys.prefix); (home / 'q4run').symlink_to(here / 'q4run')
for n in ('tested.json', 'help.json'): (home / n).symlink_to(here / n) if (here / n).exists() else None
subprocess.run([PY, '-I', str(here / 'tests/tinymodel.py'), str(home / 'models/tiny'), 'qwen3', '73'], check=True, capture_output=True)
row = dict(repo='made-here/Tiny-Model', commit='a' * 40, path=str(home / 'models/tiny'), runtime='bundled', kind='text', state='READY', installed=time.time(), license='mit', size=sum(p.stat().st_size for p in (home / 'models/tiny').iterdir()))
(home / 'models/registry.json').write_text(json.dumps({'made-here/Tiny-Model@' + 'a' * 12: row, 'made-here/Eyes@' + 'c' * 12: dict(row, repo='made-here/Eyes', commit='c' * 40, kind='vision')}))
FAKE = r'''
import json, sys
say = lambda **v: print(json.dumps(v), flush=True)
say(ready=True, memory=1)
for l in sys.stdin:
    v = json.loads(l)
    if 'stop' in v: continue
    n = v['n']
    if 'words' in v: say(n=n, done=dict(text='back' if 'tokens' in v['words'] else '', ids=v['words'].get('tokens', [1, 2, 3]), tokens=0, read=3)); continue
    last = v['messages'][-1] if v['messages'] else dict(role='user', content=v['plain']); words = last['content'] if isinstance(last['content'], str) else last['content'][-1].get('text', '')
    done = dict(tokens=7, speed=10.0, read=11, cut='cut' in words, memory=1, hit=(v.get('ends') or [None])[0] if 'hit' in words else None)
    if v.get('count'): say(n=n, done=dict(text='', tokens=0, read=42)); continue
    if 'break' in words: say(n=n, text='half'); say(n=n, error='It broke.', kind='ValueError'); continue
    if 'garbled' in words: say(n=n, error='It wrote a tool call that cannot be read.', kind='Unreadable'); continue
    if v.get('tools') and last['role'] == 'user':
        if 'talk' in words: say(n=n, text='I will look.')
        say(n=n, done=dict(done, text='I will look.' if 'talk' in words else '', calls=[['find', dict(what='ä', n=2)], ['find', {}]][:2 if 'two' in words else 1])); continue
    text = json.dumps({k: x for k, x in v.items() if k != 'n'}, sort_keys=True); mid = len(text) // 2
    say(n=n, text=text[:mid]); say(n=n, text=text[mid:]); say(n=n, done=dict(done, text=text))
'''
(home / 'fake.py').write_text(FAKE); os.chdir(home)
M, S = runpy.run_path('desk.py'), runpy.run_path('serve.py'); No = M['No']
desk = M['Desk']('api', start=lambda record: subprocess.Popen([PY, '-I', 'fake.py'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, start_new_session=True)); desk.can = lambda key, e: ['text', 'tools', *(['pictures'] if 'Eyes' in key else [])]
server = S['Server'](0, desk, 'test', No); port = server.server_address[1]; key = server.keys.new('test')['key']; threading.Thread(target=server.serve_forever, daemon=True).start()

def ask(path, body, whole=False, head=None):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=60); c.request('POST', path, json.dumps(body), head or {'x-api-key': key}); a = c.getresponse(); t = a.read().decode(); c.close(); return a.status, t if whole else json.loads(t)
def events(t):
    """[(name or None, data)] as a client of server-sent events reads them."""
    out = []
    for block in t.split('\n\n'):
        if not block: continue
        rows = dict(l.split(': ', 1) for l in block.split('\n')); out.append((rows.get('event'), rows['data'] if rows['data'] == '[DONE]' else json.loads(rows['data'])))
    return out
def seen(text): return json.loads(text)   # what the stand-in was given
A, R, C, O, G = '/v1/messages', '/v1/responses', '/v1/chat/completions', '/api/chat', '/api/generate'; hi = [dict(role='user', content='hello')]; T = 'Tiny-Model'
shape = dict(type='object', properties=dict(what=dict(type='string')), required=['what'])
from PIL import Image
b = io.BytesIO(); Image.new('RGB', (40, 20), 'red').save(b, 'PNG'); PNG = base64.b64encode(b.getvalue()).decode()

# ---------- text: the same thing arrives, whichever form it came in
want = [dict(role='system', content='Be short.'), dict(role='user', content='hello')]
got = [seen(ask(C, dict(model=T, messages=[dict(role='developer', content='Be short.'), dict(role='user', content=[dict(type='text', text='hello')])], temperature=.5, stop='X', max_tokens=9))[1]['choices'][0]['message']['content']),
       seen(ask(R, dict(model=T, instructions='Be short.', input='hello', temperature=.5, max_output_tokens=9))[1]['output'][0]['content'][0]['text']),
       seen(ask(A, dict(model=T, system=[dict(type='text', text='Be short.', cache_control=dict(type='ephemeral'))], messages=hi, temperature=.5, stop_sequences=['X'], max_tokens=9))[1]['content'][0]['text']),
       seen(ask(O, dict(model=T, stream=False, messages=want, options=dict(temperature=.5, stop='X', num_predict=9)))[1]['message']['content']),
       seen(ask(G, dict(model=T, stream=False, system='Be short.', prompt='hello', options=dict(temperature=.5, stop=['X'], num_predict=9)))[1]['response'])]
for n, v in enumerate(got): assert v == dict(messages=want, limit=9, temperature=.5, vary=dict(top_p=1.0), ends=[] if n == 1 else ['X']), (n, v)
s, v = ask(A, dict(model=T, messages=hi, max_tokens=9)); assert v['type'] == 'message' and v['stop_reason'] == 'end_turn' and v['usage'] == dict(input_tokens=11, output_tokens=7) and v['id'].startswith('msg_') and v['model'] == T, v
s, v = ask(R, dict(model=T, input='hello')); assert v['object'] == 'response' and v['status'] == 'completed' and v['store'] is False and v['usage']['total_tokens'] == 18, v
assert ask(A, dict(model=T, messages=[dict(role='user', content='cut')], max_tokens=9))[1]['stop_reason'] == 'max_tokens' and ask(R, dict(model=T, input='cut'))[1]['incomplete_details'] == dict(reason='max_output_tokens')
v = ask(A, dict(model=T, messages=[dict(role='user', content='hit')], max_tokens=9, stop_sequences=['END']))[1]; assert v['stop_reason'] == 'stop_sequence' and v['stop_sequence'] == 'END'
assert ask('/v1/messages/count_tokens', dict(model=T, messages=hi))[1] == dict(input_tokens=42)
ok('text: five forms, one request for the engine; ends, lengths and numbers in the words of each')

# ---------- a text as it is, and its numbers: without messages and without the chat template
P = '/v1/completions'; same_ = dict(messages=[], plain=' Once ', limit=9, temperature=.5, vary=dict(top_p=.9, seed=3), ends=['X'])
s, v = ask(P, dict(model=T, prompt=' Once ', max_tokens=9, temperature=.5, top_p=.9, seed=3, stop='X')); assert s == 200 and v['object'] == 'text_completion' and v['id'].startswith('cmpl-') and seen(v['choices'][0]['text']) == same_ and v['usage']['total_tokens'] == 18, v
assert seen(ask(G, dict(model=T, prompt=' Once ', raw=True, stream=False, options=dict(num_predict=9, temperature=.5, top_p=.9, seed=3, stop='X')))[1]['response']) == same_ and seen(ask(P, dict(model=T, prompt=['a']))[1]['choices'][0]['text'])['plain'] == 'a'
e = events(ask(P, dict(model=T, prompt='a', stream=True, stream_options=dict(include_usage=True)), True)[1]); assert e[-1][1] == '[DONE]' and e[-2][1]['usage']['total_tokens'] == 18 and seen(''.join(x['choices'][0]['text'] for _, x in e[:-2]))['plain'] == 'a' and e[-3][1]['choices'][0]['finish_reason'] == 'stop' and all('delta' not in json.dumps(x) for _, x in e)
for path, body, want_ in ((P, dict(prompt=['a', 'b']), 'one text'), (P, dict(prompt=[1, 2]), 'one text'), (P, dict(prompt=''), 'prompt'), (P, dict(prompt='a', suffix='b'), 'suffix'), (P, dict(prompt='a', echo=True), 'echo'), (P, dict(prompt='a', messages=hi), 'messages'), (G, dict(prompt='a', raw=True, system='b'), 'raw'), (G, dict(prompt='a', raw=True, format='json'), 'raw'), (G, dict(prompt='a', raw=1), 'raw')):
    s, v = ask(path, dict(body, model=T)); assert s == 400 and want_ in str(v['error']), (body, v)
K, B = '/denbox/v1/tokenize', '/denbox/v1/detokenize'; assert ask(K, dict(model=T, text='abc')) == (200, dict(model=T, tokens=[1, 2, 3], count=3)) and ask(B, dict(model=T, tokens=[5])) == (200, dict(model=T, text='back'))
for path, body in ((K, dict(text=5)), (K, {}), (B, dict(tokens=['a'])), (B, dict(tokens=[-1])), (B, dict(tokens=[True])), (B, {}), (K, dict(text='a', tokens=[1]))): assert ask(path, dict(body, model=T))[0] == 400, body
ok('a text as it is: OpenAI Completions and raw of Ollama; numbers of a text and back')

# ---------- in pieces: the pieces make the whole, and each form has its own one end
e = events(ask(A, dict(model=T, messages=hi, max_tokens=9, stream=True), True)[1]); assert [n for n, _ in e] == ['message_start', 'content_block_start', 'content_block_delta', 'content_block_delta', 'content_block_stop', 'message_delta', 'message_stop'] and all(v['type'] == n for n, v in e) and seen(''.join(v['delta']['text'] for n, v in e if n == 'content_block_delta'))['messages'] == hi and e[-2][1]['usage']['output_tokens'] == 7, e
e = events(ask(R, dict(model=T, input='hello', stream=True), True)[1]); assert [n for n, _ in e] == ['response.created', 'response.in_progress', 'response.output_item.added', 'response.content_part.added', 'response.output_text.delta', 'response.output_text.delta', 'response.output_text.done', 'response.content_part.done', 'response.output_item.done', 'response.completed'], e
assert [v['sequence_number'] for _, v in e] == list(range(len(e))) and e[-1][1]['response']['output'][0] == e[-2][1]['item'] and ''.join(v['delta'] for n, v in e if n.endswith('text.delta')) == e[-1][1]['response']['output'][0]['content'][0]['text'] and len({v['response']['id'] for n, v in e if 'response' in v}) == 1
for path, body, last in ((C, dict(messages=[dict(role='user', content='break')]), 'error'), (A, dict(messages=[dict(role='user', content='break')], max_tokens=9), 'error'), (R, dict(input='break'), 'response.failed')):
    t = ask(path, dict(body, model=T, stream=True), True)[1]; e = events(t); assert (e[-1][0] or 'error') == last and 'It broke.' in json.dumps(e[-1][1]) and '[DONE]' not in t and 'message_stop' not in t and 'response.completed' not in t, e
assert json.loads(ask(O, dict(model=T, messages=[dict(role='user', content='break')]), True)[1].splitlines()[-1]) == dict(error='It broke.')
ok('in pieces: every form in its own order, and an answer that breaks off never looks whole')

# ---------- tools: proposed to the client, never called here
fn = dict(name='find', description='Finds.', parameters=shape); two = [dict(role='user', content='talk two')]; tool = [dict(type='function', function=fn)]; given = dict(what='ä', n=2)
v = ask(C, dict(model=T, messages=two, tools=tool, tool_choice='auto', parallel_tool_calls=True))[1]['choices'][0]; m = v['message']; assert v['finish_reason'] == 'tool_calls' and m['content'] == 'I will look.' and json.loads(m['tool_calls'][0]['function']['arguments']) == given and len({c['id'] for c in m['tool_calls']}) == 2, v
back = seen(ask(C, dict(model=T, tools=tool, messages=two + [m] + [dict(role='tool', tool_call_id=c['id'], content='found') for c in m['tool_calls']]))[1]['choices'][0]['message']['content']); assert back['tools'] == tool and [x['role'] for x in back['messages']] == ['user', 'assistant', 'tool', 'tool'] and back['messages'][1]['tool_calls'][0]['function']['arguments'] == given and [x['tool_call_id'] for x in back['messages'][2:]] == [c['id'] for c in back['messages'][1]['tool_calls']] and all(len(x['tool_call_id']) == 9 and x['name'] == 'find' for x in back['messages'][2:]), back
e = [d for _, d in events(ask(C, dict(model=T, messages=two, tools=tool, stream=True), True)[1]) if d != '[DONE]']; c = [x for d in e for x in d['choices'][0]['delta'].get('tool_calls', [])]; assert [x['index'] for x in c] == [0, 1] and json.loads(c[0]['function']['arguments']) == given and e[-1]['choices'][0]['finish_reason'] == 'tool_calls'
v = ask(A, dict(model=T, messages=two, max_tokens=9, tools=[dict(name='find', description='Finds.', input_schema=shape)]))[1]; assert v['stop_reason'] == 'tool_use' and [x['type'] for x in v['content']] == ['text', 'tool_use', 'tool_use'] and v['content'][1]['input'] == given
back2 = seen(ask(A, dict(model=T, max_tokens=9, tools=[dict(name='find', description='Finds.', input_schema=shape)], messages=two + [dict(role='assistant', content=v['content']), dict(role='user', content=[dict(type='tool_result', tool_use_id=x['id'], content=[dict(type='text', text='found')]) for x in v['content'][1:]])]))[1]['content'][0]['text']); assert back2['tools'] == back['tools'] and [{k: y for k, y in x.items() if k not in ('tool_calls', 'tool_call_id')} for x in back2['messages']] == [{k: y for k, y in x.items() if k not in ('tool_calls', 'tool_call_id')} for x in back['messages']]
e = events(ask(A, dict(model=T, messages=[dict(role='user', content='one')], max_tokens=9, stream=True, tools=[dict(name='find', input_schema=shape)]), True)[1]); assert [n for n, _ in e] == ['message_start', 'content_block_start', 'content_block_delta', 'content_block_stop', 'message_delta', 'message_stop'] and e[1][1]['content_block']['input'] == {} and json.loads(e[2][1]['delta']['partial_json']) == given and e[4][1]['delta']['stop_reason'] == 'tool_use'
v = ask(R, dict(model=T, input='talk two', tools=[dict(type='function', **fn)]))[1]; assert [x['type'] for x in v['output']] == ['message', 'function_call', 'function_call'] and json.loads(v['output'][1]['arguments']) == given
back3 = seen(ask(R, dict(model=T, tools=[dict(type='function', **fn)], input=[dict(role='user', content='talk two')] + v['output'] + [dict(type='function_call_output', call_id=x['call_id'], output='found') for x in v['output'][1:]]))[1]['output'][0]['content'][0]['text']); assert [x['role'] for x in back3['messages']] == ['user', 'assistant', 'tool', 'tool'] and back3['messages'][1]['content'] == 'I will look.'
e = events(ask(R, dict(model=T, input='talk two', stream=True, tools=[dict(type='function', **fn)]), True)[1]); done = [d['item'] for n, d in e if n == 'response.output_item.done']; assert done == e[-1][1]['response']['output'] and [d['output_index'] for n, d in e if n == 'response.output_item.added'] == [0, 1, 2]
v = ask(O, dict(model=T, stream=False, messages=two, tools=tool))[1]; assert v['message']['tool_calls'][0]['function'] == dict(name='find', arguments=given)
old = [dict(c, id=None) for c in v['message']['tool_calls']]; back4 = seen(ask(O, dict(model=T, stream=False, tools=tool, messages=two + [dict(role='assistant', content='', tool_calls=old), dict(role='tool', tool_name='find', content='a'), dict(role='tool', tool_name='find', content='b')]))[1]['message']['content']); ids = [c['id'] for c in back4['messages'][1]['tool_calls']]; assert [x['tool_call_id'] for x in back4['messages'][2:]] == ids and len(set(ids)) == 2
assert 'tools' not in seen(ask(C, dict(model=T, messages=hi, tools=tool, tool_choice='none'))[1]['choices'][0]['message']['content']); s, v = ask(C, dict(model=T, messages=[dict(role='user', content='garbled')], tools=tool)); assert s == 500 and v['error']['code'] == 'tools'
ok('tools: proposed in four forms, whole and in pieces; their results find the way back to the call they belong to')

# ---------- pictures: only inside the request, only for a model that sees
pics = [(C, dict(messages=[dict(role='user', content=[dict(type='image_url', image_url=dict(url='data:image/png;base64,' + PNG, detail='low')), dict(type='text', text='what')])]), lambda v: v['choices'][0]['message']['content']),
        (R, dict(input=[dict(role='user', content=[dict(type='input_image', image_url='data:image/png;base64,' + PNG), dict(type='input_text', text='what')])]), lambda v: v['output'][0]['content'][0]['text']),
        (A, dict(max_tokens=9, messages=[dict(role='user', content=[dict(type='image', source=dict(type='base64', media_type='image/png', data=PNG)), dict(type='text', text='what')])]), lambda v: v['content'][0]['text']),
        (O, dict(stream=False, messages=[dict(role='user', content='what', images=[PNG])]), lambda v: v['message']['content']), (G, dict(stream=False, prompt='what', images=[PNG]), lambda v: v['response'])]
for path, body, text in pics:
    v = seen(text(ask(path, dict(body, model='Eyes'))[1])); assert v['pictures'] == [PNG] and v['messages'] == [dict(role='user', content=[dict(type='image'), dict(type='text', text='what')])], (path, v)
    s, v = ask(path, dict(body, model=T)); assert s == 400 and 'text only' in json.dumps(v), v
for u in ('https://example.com/a.png', 'file:///etc/passwd', 'data:image/svg+xml;base64,' + PNG, 'data:image/png;base64,!!', 'data:image/png;base64,' + base64.b64encode(b'%PDF-1.4 ').decode(), 7, None):
    s, v = ask(C, dict(model='Eyes', messages=[dict(role='user', content=[dict(type='image_url', image_url=dict(url=u))])])); assert s == 400, (u, v)
assert ask(C, dict(model='Eyes', messages=[dict(role='user', content=[dict(type='image_url', image_url=dict(url='data:image/png;base64,' + PNG))] * 5)]))[0] == 400
ok('pictures: five forms, at their place in the conversation; no address or file is ever opened')

# ---------- what is not understood is refused by name, in the words of each form
no = [(C, dict(tool_choice='required', tools=tool), 'tool_choice'), (C, dict(top_p=0), 'top_p'), (C, dict(top_p=1.5), 'top_p'), (C, dict(seed=-1), 'seed'), (C, dict(seed=True), 'seed'), (C, dict(tools=[dict(type='web_search')]), 'tools'), (C, dict(tools=tool * 2), 'tools'), (C, dict(tools=[dict(type='function', function=dict(name='a b'))]), 'tools'), (C, dict(response_format=dict(type='json_schema')), 'response_format'), (C, dict(response_format=dict(type='json_schema', json_schema=dict(schema={'$ref': 'https://example.com/x.json'}))), None),
      (C, dict(messages=hi + [dict(role='tool', tool_call_id='nobody', content='x')]), 'messages'), (C, dict(messages=[dict(role='assistant', content='x')]), 'messages'), (C, dict(tools=tool, response_format=dict(type='json_object')), None), (R, dict(previous_response_id='resp_1', input='x'), 'previous_response_id'), (R, dict(input=[dict(type='computer_call')]), 'input'), (R, dict(input='x', tools=[dict(type='web_search')]), 'tools'),
      (A, dict(max_tokens=None), None), (A, dict(max_tokens=9, thinking=dict(type='enabled', budget_tokens=1024)), None), (A, dict(max_tokens=9, tools=[dict(type='bash_20250124', name='bash')]), None), (A, dict(max_tokens=9, messages=[dict(role='user', content=[dict(type='document', source={})])]), None), (O, dict(think=True), None), (O, dict(keep_alive='5m'), None), (O, dict(options=dict(mirostat=2)), None), (O, dict(options=dict(seed='1')), None), (O, dict(format='xml'), None)]
for path, body, param in no:
    s, v = ask(path, {**dict(model=T), **(dict(messages=hi) if path != R else {}), **body}); text = v['error'] if isinstance(v['error'], str) else v['error']['message']; assert s == 400 and text and (path != A or v['type'] == 'error' and v['error']['type'] == 'invalid_request_error') and (param is None or v['error']['param'] == param), (path, body, s, v)
s, v = ask(A, dict(model=T, messages=hi, max_tokens=9), head={'x-api-key': 'wrong'}); assert s == 401 and v['type'] == 'error' and v['error']['type'] == 'authentication_error'
ok('refusals: by name and in the form of the client'); server.shutdown(); desk.close(); server.server_close()

# ---------- a schema for the answer, with the real engine: even a model of random numbers has to follow it
real = M['Desk']('api', window=2048); form = dict(type='object', properties=dict(name=dict(type='string', maxLength=12), done=dict(type='boolean'), kind=dict(enum=['a', 'b'])), required=['name', 'done', 'kind'], additionalProperties=False)
try:
    v = real.ask(real.shape(T, hi, limit=900, schema=form)); got = json.loads(v['answer']); assert set(got) == {'name', 'done', 'kind'} and type(got['done']) is bool and got['kind'] in 'ab' and len(got['name']) <= 12 and not v['cut'], v
    v = real.ask(real.shape(T, hi, limit=3, schema=form)); assert v['cut']   # too little room: said, not hidden
    try: real.ask(real.shape(T, hi, limit=50, schema=dict(type='object', properties=dict(a=dict(type='string', pattern='(')))))
    except No as e: assert e.code == 'schema' and e.status == 400, (e.code, str(e))
    else: raise AssertionError('a schema nobody can follow was taken')
    n = real.ask(real.shape(T, hi, count=True)); assert n['read'] > 1 and n['tokens'] == 0
    plain = real.ask(real.shape(T, hi, limit=20)); assert plain['answer'] and plain['read'] == n['read'], 'what was counted is what is read'
finally: real.close()
ok('schema: a model of random numbers writes valid JSON with the asked keys; a schema that cannot be followed is refused; counting gives the number that is really read')
print('PASS forms of the local API')
