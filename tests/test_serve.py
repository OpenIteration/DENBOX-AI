"""One request, three ways: the command line, the local API and the app's own record of runs, with a real engine and a very small model of random numbers made here.
Everything runs as the real programs in a data folder of its own, on a free port of 127.0.0.1. The model understands nothing: this shows that the way is right, never that an answer is good."""
import datetime, http.client, json, os, pathlib, runpy, shutil, signal, socket, subprocess, sys, tempfile, threading, time
here = pathlib.Path.cwd(); PY = sys.executable; os.environ['DENBOX_NO_KEYCHAIN'] = '1'
def ok(t): print('ok  ', t, flush=True)
def until(f, wait=60, what=''):
    end = time.monotonic() + wait
    while time.monotonic() < end:
        v = f()
        if v: return v
        time.sleep(.05)
    raise AssertionError('waited in vain ' + what)
room = tempfile.TemporaryDirectory(); home = pathlib.Path(room.name).resolve() / 'data folder'; home.mkdir()
for f in here.glob('*.py'): (home / f.name).symlink_to(f)
(home / 'denbox-runtime').symlink_to(sys.prefix); (home / 'q4run').symlink_to(here / 'q4run')
for n in ('tested.json', 'help.json'): (home / n).symlink_to(here / n) if (here / n).exists() else None
env = dict(PATH='/usr/bin:/bin', HOME=str(home.parent), DENBOX_HOME=str(home), DENBOX_NO_KEYCHAIN='1', LANG='en_US.UTF-8')
def cli(*a, given='', code=0, wait=90, **more):
    r = subprocess.run([PY, '-I', str(here / 'cli.py'), *a], input=given, capture_output=True, text=True, env=dict(env, **more), timeout=wait, cwd=room.name)
    assert r.returncode == code, (a, r.returncode, r.stdout[-600:], r.stderr[-900:]); return r

# ---------- a model that is really there
subprocess.run([PY, '-I', str(here / 'tests/tinymodel.py'), str(home / 'models/tiny'), 'qwen3', '73'], check=True, capture_output=True)
KEY, SHA = 'made-here/Tiny-Model@' + 'a' * 12, 'a' * 40
row = dict(repo='made-here/Tiny-Model', commit=SHA, path=str(home / 'models/tiny'), runtime='bundled', kind='text', state='READY', installed=time.time(), license='mit', size=sum(p.stat().st_size for p in (home / 'models/tiny').iterdir()))
(home / 'models/registry.json').write_text(json.dumps({KEY: row, 'made-here/Not-Tested@' + 'b' * 12: dict(row, repo='made-here/Not-Tested', commit='b' * 40, state='INSTALLED')}))
(home / 'active-model.json').write_text(json.dumps(dict(key=KEY, repo=row['repo'], commit=SHA, path=row['path'], runtime='bundled', kind='text'))); chosen = (home / 'active-model.json').read_bytes()

# ---------- the command line alone
v = json.loads(cli('list', '--json').stdout); tiny = next(m for m in v['models'] if m['key'] == KEY); assert tiny['usable'] and len(tiny['digest']) == 64 and [m['usable'] for m in v['models'] if m['key'] != KEY] == [False], v
assert 'Tiny-Model' in cli('list').stdout and cli('version').stdout.strip() and json.loads(cli('show', 'Tiny-Model', '--json').stdout)['digest'] == tiny['digest']
r = cli('run', 'Tiny-Model', 'Say something', '--max-tokens', '40', '--json'); lines = [json.loads(l) for l in r.stdout.splitlines()]; end = lines[-1]
assert end['state'] == 'done' and end['model'] == KEY and end['digest'] == tiny['digest'] and end['tokens'] == 40 and len(lines) > 9 and 'zzzy' in end['answer'] and end['id'].startswith('run-') and ''.join(l.get('text', '') for l in lines[:-1]).strip() == end['answer'].strip(), end
first = end['id']; plain = cli('run', 'Tiny-Model', '--max-tokens', '4', given='Text from a pipe'); assert plain.stdout and 'run-' not in plain.stdout, 'results on stdout, everything else on stderr'
p = subprocess.Popen([PY, '-I', str(here / 'cli.py'), 'run', 'Tiny-Model', 'x', '--max-tokens', '4'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env); assert 'Waiting for the text from the pipe' in p.stderr.readline(); p.stdin.write('late'); assert p.communicate(timeout=60)[0].strip() and p.returncode == 0, 'an open pipe is waited for, and it says so'
assert 'not on this' in cli('run', 'No-Such', 'x', code=4).stderr and 'test' in cli('run', 'Not-Tested', 'x', code=3).stderr.lower(); cli('nonsense', code=2); cli('run', 'Tiny-Model', code=2)
ok('command line: lists, shows and answers with the real engine; results on stdout, a reason and an exit code for each refusal')

# ---------- the local API: nothing listens before it is asked for, and nothing without a key
key = json.loads(cli('keys', 'new', 'test client', '--json').stdout); boss = json.loads(cli('keys', 'new', 'owner', '--admin', '--json').stdout)
raw = (home / 'serve-keys.json').read_text(); assert key['key'] not in raw and boss['key'] not in raw and (home / 'serve-keys.json').stat().st_mode & 0o777 == 0o600
with socket.socket() as s: s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]
cli('server', 'status', code=1); r = json.loads(cli('server', 'start', '--port', str(port), '--context', '32768', '--json').stdout); assert r['port'] == port and r['address'] == '127.0.0.1'
def ask(method, path, body=None, token=key['key'], head=None, raw=None, wait=90):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=wait); h = {**({'Authorization': 'Bearer ' + token} if token else {}), 'Content-Type': 'application/json', **(head or {})}
    c.request(method, path, raw if raw is not None else None if body is None else json.dumps(body), h); a = c.getresponse(); data = a.read(); c.close()
    try: return a.status, json.loads(data), a
    except ValueError: return a.status, data.decode(), a
msg = [dict(role='user', content='Say something')]
try:
    assert ask('GET', '/healthz', token='')[:2] == (200, dict(ok=True)); assert ask('GET', '/v1/models', token='')[0] == 401 and ask('GET', '/v1/models', token='dbx-wrong')[0] == 401
    assert ask('GET', '/v1/models', head=dict(Host='evil.example'))[0] == 403 and ask('GET', '/v1/models', head=dict(Origin='https://evil.example'))[0] == 403
    s, v, a = ask('GET', '/v1/models'); assert s == 200 and [m['id'] for m in v['data'] if m['abilities'] != ['embeddings']] == ['Tiny-Model'] and v['data'][0]['digest'] == tiny['digest'] and not any(k.lower().startswith('access-control') for k, _ in a.getheaders()), v
    assert ask('GET', '/v1/models/Tiny-Model')[1]['id'] == 'Tiny-Model' and ask('GET', '/v1/models/none')[0] == 404
    heard = subprocess.run(['/usr/sbin/lsof', '-nP', '-a', '-p', str(json.loads(cli('server', 'status', '--json').stdout)['pid']), '-iTCP', '-sTCP:LISTEN', '-Fn'], capture_output=True, text=True).stdout; assert [l for l in heard.splitlines() if l[0] == 'n'] == ['n127.0.0.1:%d' % port], ('only this Mac reaches it', heard)
    ok('local API: off until started, on 127.0.0.1 only, a key for everything, no page of a website gets in')

    s, v, a = ask('POST', '/v1/chat/completions', dict(model='Tiny-Model', messages=msg, max_tokens=40, temperature=0)); assert s == 200 and v['object'] == 'chat.completion' and v['model'] == 'Tiny-Model' and v['choices'][0]['message']['role'] == 'assistant' and v['choices'][0]['finish_reason'] in ('stop', 'length') and v['usage']['total_tokens'] == v['usage']['prompt_tokens'] + v['usage']['completion_tokens'] > 1, v
    whole = v['choices'][0]['message']['content']; assert 'zzzy' in whole and v['choices'][0]['finish_reason'] == 'length'
    s, w, _ = ask('POST', '/v1/chat/completions', dict(model='Tiny-Model', messages=msg, max_tokens=40, stop=['zy', 'never'])); assert w['choices'][0]['message']['content'] == whole[:whole.index('zy')].strip() and w['choices'][0]['finish_reason'] == 'stop', w
    second = a.getheader('X-Request-Id'); assert second.startswith('run-') and v['id'] == 'chatcmpl-' + second[4:]
    s, text, a = ask('POST', '/v1/chat/completions', dict(model='Tiny-Model', messages=msg, max_tokens=40, temperature=0, stream=True, stream_options=dict(include_usage=True))); ev = [l[6:] for l in text.split('\n\n') if l]; assert a.getheader('Content-Type').startswith('text/event-stream') and ev[-1] == '[DONE]', text[:300]
    ev = [json.loads(e) for e in ev[:-1]]; assert ev[0]['choices'][0]['delta']['role'] == 'assistant' and ''.join(e['choices'][0]['delta'].get('content', '') for e in ev if e['choices']) == whole.strip() and len(ev) > 9 and [e['choices'][0]['finish_reason'] for e in ev if e['choices']][-1] and ev[-1]['choices'] == [] and ev[-1]['usage'] == v['usage'], ev
    s, text, a = ask('POST', '/api/chat', dict(model='Tiny-Model', messages=msg, options=dict(num_predict=40, temperature=0))); ev = [json.loads(l) for l in text.splitlines()]; assert a.getheader('Content-Type') == 'application/x-ndjson' and ev[-1]['done'] and not any(e['done'] for e in ev[:-1]) and ''.join(e['message']['content'] for e in ev) == whole and len(ev) > 9 and ev[-1]['eval_count'] == v['usage']['completion_tokens'] and ev[-1]['total_duration'] > 0, ev[-1]
    s, g, _ = ask('POST', '/api/generate', dict(model='Tiny-Model', prompt='Say something', stream=False, options=dict(num_predict=40, temperature=0))); assert s == 200 and g['response'] == v['choices'][0]['message']['content'] and g['done'], g
    assert ask('GET', '/api/tags')[1]['models'][0]['digest'] == tiny['digest'] and ask('GET', '/api/ps')[1]['models'][0]['name'] == 'Tiny-Model' and ask('GET', '/api/version')[1]['version'] and ask('POST', '/api/show', dict(model='Tiny-Model'))[1]['details']['format'] == 'mlx'
    ok('local API: the same answer whole and in pieces, in the forms of OpenAI and Ollama, with one end each and the real numbers of tokens')

    kept = lambda k, path='/api/chat', **m: ask('POST', path, dict(dict(model='Tiny-Model', stream=False, options=dict(num_predict=2), keep_alive=k), **(m or dict(messages=msg)))); left = lambda: [datetime.datetime.fromisoformat(m['expires_at'].replace('Z', '+00:00')).timestamp() - time.time() for m in ask('GET', '/api/ps')[1]['models']]
    for k, want in ((600, 600), ('10m', 600), ('1h', 3600), ('0h1m30s', 90), (None, 120)): assert kept(k)[0] == 200 and want - 9 < left()[0] <= want + 1, (k, left())
    assert kept('20m', '/api/generate', prompt='Hello')[0] == 200 and 1190 < left()[0] < 1202
    for k in (-1, '-1', '-5m', '2h', 3601, 1e300, True, 'ten', '10', '', [], {}, '9' * 50 + 'h'): s, v, _ = kept(k); assert s == 400 and 'keep_alive' in json.dumps(v), (k, s, v)
    assert 1100 < left()[0] < 1202, 'a refused request changes nothing'; assert kept(0)[0] == 200; end = time.time() + 10
    while left(): assert time.time() < end, 'let go of after the answer'; time.sleep(.2)
    assert kept('500ms')[0] == 200 and ask('POST', '/v1/chat/completions', dict(model='Tiny-Model', messages=msg, max_tokens=2))[0] == 200 and 110 < left()[0] < 121, 'it counts for one answer only'
    ok('local API: one request says how long the model stays loaded, from nothing to an hour')

    bad = [(dict(messages=msg), 400), (dict(model='none', messages=msg), 404), (dict(model='Not-Tested', messages=msg), 409), (dict(model='Tiny-Model', messages=[]), 400), (dict(model='Tiny-Model', messages=msg, n=2), 400), (dict(model='Tiny-Model', messages=msg, tools=[dict(type='function')]), 400),
           (dict(model='Tiny-Model', messages=msg, max_tokens=True), 400), (dict(model='Tiny-Model', messages=msg, max_tokens=-1), 400), (dict(model='Tiny-Model', messages=msg, temperature=9), 400), (dict(model='Tiny-Model', messages=msg, launch_flags='--x'), 400), (dict(model='../../x', messages=msg), 404),
           (dict(model='Tiny-Model', messages=[dict(role='user', content=[dict(type='image_url', image_url=dict(url='file:///etc/passwd'))])]), 400), (dict(model='Tiny-Model', messages=[dict(role='user', content='word ' * 20000)]), 400)]
    for body, want in bad: s, v, _ = ask('POST', '/v1/chat/completions', body); assert s == want and v['error']['message'], (str(body)[:200], s, v)
    for text in ('', '{', '[]', '{"model":"a","model":"b"}', '{"a":NaN}', '[' * 100000): assert ask('POST', '/v1/chat/completions', raw=text)[0] == 400, text[:40]
    assert ask('POST', '/v1/chat/completions', raw='x', head={'Content-Length': str(10 ** 9)})[0] == 413 and ask('DELETE', '/v1/models')[0] == 405 and ask('GET', '/v1/nothing')[0] == 404 and ask('POST', '/api/pull', dict(model='x'))[0] == 404
    assert ask('POST', '/denbox/v1/admin/unload', {})[0] == 403 and ask('GET', '/api/ps')[1]['models'] and ask('POST', '/denbox/v1/admin/unload', {}, token=boss['key'])[0] == 200 and not ask('GET', '/api/ps')[1]['models']
    ok('local API: what it cannot do is refused by name, and a key for answers cannot administer')

    vary = lambda path='/v1/chat/completions', **k: (lambda v: v.get('choices', [{}])[0].get('message', {}).get('content') or v.get('message', {}).get('content'))(ask('POST', path, dict(model='Tiny-Model', messages=msg, stream=False, **k))[1]); one = vary(temperature=1.5, seed=7, max_tokens=40)
    assert one == vary(temperature=1.5, seed=7, max_tokens=40) == vary('/api/chat', options=dict(temperature=1.5, seed=7, num_predict=40)) and one != vary(temperature=1.5, seed=8, max_tokens=40) and vary(temperature=1.5, seed=7, top_p=.01, max_tokens=40) == vary(max_tokens=40) != one, one
    again = [cli('run', 'Tiny-Model', 'Say something', '--temperature', '1.5', '--seed', n, '--max-tokens', '40').stdout for n in ('7', '7', '8')]; assert again[0] == again[1] != again[2], again
    ok('the same seed gives the same answer again, another one gives another, and top_p narrows the choice')

    # ---------- refused requests leave nothing behind for the next one, and strangers do not hold places
    def raw(b, wait=3):
        with socket.create_connection(('127.0.0.1', port), timeout=wait) as s:
            s.sendall(b); got = b''
            try:
                while x := s.recv(65536): got += x
                return got, True
            except TimeoutError: return got, False
    H_ = b'Host: 127.0.0.1:%d\r\n' % port; inner = b'GET /healthz HTTP/1.1\r\n' + H_ + b'\r\n'
    for head in (b'POST /x HTTP/1.1\r\nOrigin: https://a.example\r\n', b'GET /healthz HTTP/1.1\r\n', b'POST /healthz HTTP/1.1\r\n'):
        got, closed = raw(head + H_ + b'Content-Length: %d\r\n\r\n' % len(inner) + inner); assert closed and got.count(b'HTTP/1.1 ') == 1, got
    assert b' 400 ' in raw(b'GET http://[ HTTP/1.1\r\n' + H_ + b'\r\n')[0]
    t_ = time.monotonic(); idle = [socket.create_connection(('127.0.0.1', port)) for _ in range(32)]; time.sleep(7); assert ask('GET', '/v1/models')[0] == 200, 'connections that say nothing are closed after five seconds'; [s.close() for s in idle]
    bad_ = dict(huge=dict(max_tokens=10 ** 400), number=dict(messages=[*msg, dict(role='tool', tool_call_id={}, content='x')]), calls=dict(messages=[dict(role='assistant', content='a', tool_calls=5), *msg]), half=dict(messages=[dict(role='user', content='\ud800')]),
                itself=dict(response_format=dict(type='json_schema', json_schema=dict(name='x', schema={'$ref': '#'}))), circle=dict(response_format=dict(type='json_schema', json_schema=dict(name='x', schema={'$defs': dict(a={'$ref': '#/$defs/b'}, b={'$ref': '#/$defs/a'}), '$ref': '#/$defs/a'}))))
    for n_, b in bad_.items(): s, v = ask('POST', '/v1/chat/completions', dict(dict(model='denbox', messages=msg, max_tokens=4), **b))[:2]; assert s == 400, (n_, s, v)
    s, v = ask('POST', '/v1/chat/completions', dict(model='denbox', messages=msg, max_tokens=4, user='x' * (5 << 20)))[:2]; assert s == 200, v
    ok('a refused request ends its connection, silent strangers lose theirs, and odd values get 400 by name')

    ids_ = json.loads(cli('tokenize', 'Tiny-Model', '\x1b]0;x\x07', '--json').stdout)['tokens']; assert '\x1b' not in cli('tokenize', 'Tiny-Model', '--back', *map(str, ids_)).stdout, 'a text cannot send orders to the terminal'

    # ---------- a stranger who speaks slowly, a refusal that can be read, and HEAD
    slow_ = [socket.create_connection(('127.0.0.1', port)) for _ in range(32)]; t_ = time.monotonic()
    while time.monotonic() - t_ < 7:
        for s in slow_:
            try: s.sendall(b'G')
            except OSError: pass
        time.sleep(1)
    assert ask('GET', '/v1/models')[0] == 200, 'five seconds are for the whole connection'; [s.close() for s in slow_]
    big_ = b'x' * (3 << 20); got, closed = raw(b'POST /v1/chat/completions HTTP/1.1\r\n' + H_ + b'Authorization: Bearer no\r\nContent-Length: %d\r\n\r\n' % len(big_) + big_, 8); assert closed and got.startswith(b'HTTP/1.1 401 '), got[:80]
    c_ = http.client.HTTPConnection('127.0.0.1', port, timeout=20)
    for m_, want_ in (('HEAD', 405), ('GET', 200), ('HEAD', 405), ('GET', 200)): c_.request(m_, '/v1/models', headers={'Authorization': 'Bearer ' + key['key']}); r = c_.getresponse(); r.read(); assert r.status == want_, (m_, r.status)
    c_.close(); s, v = ask('POST', '/v1/chat/completions', dict(model='denbox', messages=msg, max_tokens=4, response_format=dict(type='json_schema', json_schema=dict(name='x', schema=dict(anyOf=[{'$ref': '#'}])))))[:2]; assert s == 400 and 'Guidance' not in json.dumps(v), (s, v)
    s, v = ask('POST', '/v1/chat/completions', dict(model='denbox', messages=msg, max_tokens=4, response_format=dict(type='json_schema', json_schema=dict(name='x', schema=dict(enum=[{'$ref': '#/enum/0'}, 'a'])))))[:2]; assert s == 200, (s, v)
    ok('five seconds count for the whole connection, a refusal reaches who sends much, HEAD has no body, and a schema without an end is named')

    # ---------- presets: a name of the owner's for a model with instructions and settings
    (home.parent / 'Modelfile').write_text('# mine\nFROM Tiny-Model\nSYSTEM """\nBe short.\nBe kind.\n"""\nPARAMETER temperature 0.8\nPARAMETER seed 5\nPARAMETER num_predict 9\nPARAMETER stop "QQ"\n')
    v = json.loads(cli('create', 'Brief', '--modelfile', str(home.parent / 'Modelfile'), '--top-p', '0.5', '--json').stdout); assert v == dict(created='brief', model='Tiny-Model', system='Be short.\nBe kind.', temperature=.8, seed=5, limit=9, stop=['QQ'], top_p=.5), v
    asked = dict(messages=msg, model='Tiny-Model', max_tokens=9, temperature=.8, top_p=.5, seed=5, stop=['QQ']); C_ = '/v1/chat/completions'; text_ = lambda b: ask('POST', C_, b)[1]['choices'][0]['message']['content']
    same = text_(dict(asked, messages=[dict(role='system', content='Be short.\nBe kind.'), *msg])); three = [same, text_(dict(model='brief', messages=msg)), cli('run', 'brief', msg[0]['content'], '--quiet').stdout.rstrip('\n')]; assert three[0] == three[1] and ''.join(c for c in three[0] if c in '\n\t' or c.isprintable()).strip() == three[2].strip(), ('the preset has to give what its parts give', three)
    n_ = lambda b: ask('POST', C_, b)[1]['usage']; assert n_(dict(model='brief', messages=[dict(role='system', content='Other.'), *msg]))['prompt_tokens'] == n_(dict(asked, messages=[dict(role='system', content='Other.'), *msg]))['prompt_tokens'] and n_(dict(model='brief', messages=msg, max_tokens=2))['completion_tokens'] <= 2, 'what the request says comes first'
    l_ = {m['id']: m for m in ask('GET', '/v1/models')[1]['data']}; assert l_['brief']['parent'] == 'Tiny-Model' and l_['brief']['digest'] != l_['Tiny-Model']['digest'] and ask('GET', '/v1/models/brief')[1]['id'] == 'brief' and 'brief' in [m['name'] for m in ask('GET', '/api/tags')[1]['models']]
    s_ = ask('POST', '/api/show', dict(model='brief'))[1]; assert s_['system'] == 'Be short.\nBe kind.' and 'num_predict 9' in s_['parameters'] and 'stop "QQ"' in s_['parameters'] and 'brief' in cli('list').stdout and 'Be kind.' in cli('show', 'brief').stdout
    assert cli('cp', 'brief', 'second').returncode == 0 and cli('cp', 'Tiny-Model', 'short-name').returncode == 0 and cli('run', 'short-name', 'x', '--max-tokens', '2', '--quiet').returncode == 0
    for a_, code_, want_ in ((('create', 'brief', '--from', 'Tiny-Model'), 3, '--force'), (('create', 'tiny-model', '--from', 'Tiny-Model'), 2, 'already a model'), (('create', 'denbox', '--from', 'Tiny-Model'), 2, 'already a model'), (('create', 'x', '--from', 'brief'), 2, 'not on another'), (('create', 'x', '--from', 'nothing'), 4, 'not on this'), (('create', '../x', '--from', 'Tiny-Model'), 2, 'small letters'), (('create', 'x', '--from', 'Tiny-Model', '--temperature', '9'), 2, 'temperature'), (('rm', 'second'), 3, '--yes')):
        r = cli(*a_, code=code_); assert want_ in r.stderr, (a_, r.stderr)
    for bad in ('FROM ./x.gguf', 'FROM Tiny-Model\nTEMPLATE x', 'FROM Tiny-Model\nADAPTER x', 'FROM Tiny-Model\nPARAMETER mirostat 1', 'FROM Tiny-Model\nPARAMETER seed x', 'SYSTEM x', 'FROM Tiny-Model\nSYSTEM """x'): (home.parent / 'Modelfile').write_text(bad); cli('create', 'x', '--modelfile', str(home.parent / 'Modelfile'), code=2)
    assert cli('rm', 'second', '--yes').returncode == 0 and {p['name'] for p in json.loads(cli('list', '--json').stdout)['presets']} == {'brief', 'short-name'} and tiny['usable'] and oct((home / 'presets.json').stat().st_mode & 0o777) == '0o600'
    assert not any(w in (home / f).read_text() for f in ('runs.jsonl', 'serve.json') for w in ('Be kind', 'Be short', 'QQ')), 'no word of a preset goes into a record'
    (home / 'presets.json').write_text('{'); assert ask('POST', C_, dict(model='brief', messages=msg))[0] == 409 and ask('GET', '/v1/models')[0] == 200 and ask('POST', C_, dict(model='Tiny-Model', messages=msg, max_tokens=2))[0] == 200 and (home / 'presets.json').read_text() == '{'; (home / 'presets.json').unlink()
    ok('presets: from a Modelfile or by hand, the same answer as with their parts, the request comes first, no name of a model is taken, and a damaged file is left as it is')

    # ---------- a text as it is, and its numbers, by the engine itself
    from transformers import AutoTokenizer
    whole_ = AutoTokenizer.from_pretrained(str(home / 'models/tiny')).apply_chat_template(msg, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    a_, b_ = ask('POST', '/v1/chat/completions', dict(model='Tiny-Model', messages=msg, max_tokens=12))[1], ask('POST', '/v1/completions', dict(model='Tiny-Model', prompt=whole_, max_tokens=12))[1]
    assert a_['choices'][0]['message']['content'].strip() == b_['choices'][0]['text'].strip() and a_['usage']['prompt_tokens'] == b_['usage']['prompt_tokens'], 'the chat template written out by hand has to give the same answer as the conversation'
    for t in ('Hello, world: ä 猫 🙂', ' two  spaces\n'):
        v = ask('POST', '/denbox/v1/tokenize', dict(model='Tiny-Model', text=t))[1]; assert v['count'] == len(v['tokens']) > 0 and ask('POST', '/denbox/v1/detokenize', dict(model='Tiny-Model', tokens=v['tokens']))[1]['text'] == t, v
    s, v, _ = ask('POST', '/denbox/v1/detokenize', dict(model='Tiny-Model', tokens=[2 ** 30])); assert s >= 400 and 'no token' in v['error']['message'], v
    ids = cli('tokenize', 'Tiny-Model', 'Hello there').stdout.split(); assert ids and cli('tokenize', 'Tiny-Model', '--back', *ids).stdout == 'Hello there\n'
    ok('a text as it is goes to the engine without a chat template, and its numbers lead back to the same text')

    # ---------- numbers for texts, by the sentence model that comes with macOS
    W = 'macos-sentences'; E = '/v1/embeddings'
    if any(m['id'] == W for m in ask('GET', '/v1/models')[1]['data']):
        import array, base64, math
        near = lambda x, y: sum(p * q for p, q in zip(x, y)); texts = ['The cat sleeps on the sofa.', 'A kitten is napping on the couch.', 'Quarterly revenue grew by nine percent.']
        s, v, a = ask('POST', E, dict(model=W, input=texts)); x = [d['embedding'] for d in v['data']]; assert s == 200 and [d['index'] for d in v['data']] == [0, 1, 2] and all(len(d) == 512 and abs(math.hypot(*d) - 1) < 1e-6 for d in x) and near(x[0], x[1]) > near(x[0], x[2]) + .05 and v['usage']['prompt_tokens'] > 15, v
        packed = array.array('f', base64.b64decode(ask('POST', E, dict(model=W, input=texts[0], encoding_format='base64'))[1]['data'][0]['embedding'])); assert max(abs(p - q) for p, q in zip(packed, x[0])) < 1e-6
        assert ask('POST', '/api/embed', dict(model=W, input=texts))[1]['embeddings'] == x and ask('POST', '/api/embeddings', dict(model=W, prompt=texts[1]))[1] == dict(embedding=x[1]) and json.loads(cli('embed', texts[2]).stdout) == x[2] and len(cli('embed', given='\n'.join(texts)).stdout.splitlines()) == 3
        r = ask('GET', '/denbox/v1/runs/' + a.getheader('X-Request-Id'))[1]; assert r['state'] == 'done' and r['name'] == W and 'kitten' not in (home / 'runs.jsonl').read_text()
        for body, want in ((dict(model=W, input='house ' * 300), 'too long'), (dict(model=W, input=[texts[0], 'word ' * 255]), 'Text 2'), (dict(model=W, input=[]), 'input'), (dict(model=W, input=[[1, 2]]), 'input'), (dict(model=W, input=' '), 'input'), (dict(model=W, input='x', dimensions=256), '512'), (dict(model='Tiny-Model', input='x'), W)):
            s, v, _ = ask('POST', E, body); assert s in (400, 404) and want in v['error']['message'], (body, s, v)
        assert ask('POST', '/v1/chat/completions', dict(model=W, messages=msg))[0] == 400 and ask('POST', '/api/embed', dict(model=W, input='x', truncate=True))[0] == 400 and ask('GET', '/v1/models/' + W)[1]['dimensions'] == 512
        ok('embeddings: near texts are near, the same numbers over every way in, and a text that is too long is refused, never cut')
    else: assert ask('POST', E, dict(model=W, input='x'))[0] == 409; print('NOT CHECKED: this Mac does not have the sentence model of macOS, so no embeddings were made')

    # ---------- Stop: by the other side hanging up, by number, and while waiting; then the next request works
    long = dict(model='Tiny-Model', messages=msg, max_tokens=16000, stream=True, temperature=0)   # long enough to be stopped: the tiny model writes thousands of tokens a second

    def begin():
        c = http.client.HTTPConnection('127.0.0.1', port, timeout=60); c.request('POST', '/v1/chat/completions', json.dumps(long), {'Authorization': 'Bearer ' + key['key']}); a = c.getresponse(); a.readline(); return c, a, a.getheader('X-Request-Id')
    state = lambda i: ask('GET', '/denbox/v1/runs/' + i)[1]
    c, a, i = begin(); assert state(i)['state'] == 'running'; a.close(); c.close(); t = time.monotonic(); until(lambda: state(i)['state'] == 'cancelled', 15); assert time.monotonic() - t < 5
    c, a, i = begin(); waits = []; q = threading.Thread(target=lambda: waits.append(ask('POST', '/v1/chat/completions', dict(model='Tiny-Model', messages=msg, max_tokens=4)))); q.start(); until(lambda: any(r['state'] == 'queued' for r in ask('GET', '/denbox/v1/runs')[1]['runs']), 10)
    s, v, _ = ask('POST', '/denbox/v1/runs/%s/cancel' % i, {}); assert s == 200 and v['found']; rest = a.read().decode(); assert 'cancelled' in rest and '[DONE]' not in rest; c.close(); q.join(60); assert waits[0][0] == 200, waits
    mine = json.loads(cli('keys', 'new', 'somebody else', '--json').stdout)['key']; assert ask('GET', '/denbox/v1/runs/' + i, token=mine)[0] == 404 and ask('POST', '/denbox/v1/runs/%s/cancel' % second, {}, token=mine)[0] == 404 and ask('GET', '/denbox/v1/runs', token=mine)[1]['runs'] == []
    e = ask('GET', '/denbox/v1/runs/%s/events?after=0' % i)[1]['events']; assert [x['n'] for x in e] == list(range(1, len(e) + 1)) and [x['state'] for x in e if x['state'] in ('done', 'cancelled', 'failed', 'interrupted')] == ['cancelled'] and ask('GET', '/denbox/v1/runs/%s/events?after=%d' % (i, len(e)))[1]['events'] == []
    ok('Stop: hanging up and cancelling both end the answer, a waiting request then gets its own, and nobody sees the runs of another key')

    # ---------- its description, the examples as they stand in docs/examples, and the commands of the owner for it
    s, d, _ = ask('GET', '/openapi.json'); O = runpy.run_path(str(here / 'openapi.py')); F = runpy.run_path(str(here / 'forms.py'))['AT']; assert s == 200 and d == json.loads((here / 'docs/openapi.json').read_text()) and ask('GET', '/openapi.json', token='')[0] == 401, 'docs/openapi.json is old: build/runtime/bin/python3 -I openapi.py'
    assert set(F) <= set(d['paths']) and all(set(d['paths'][p]['post']['requestBody']['content']['application/json']['schema']['properties']) == set(C.TAKEN) | {k for k, x in C.NEUTRAL.items() if x} | set(C.IGNORED) for p, C in F.items())
    for path, ways in d['paths'].items():
        for way in ways:
            s, v, _ = ask(way.upper(), path.replace('{model}', 'Tiny-Model').replace('{run}', i), {} if way == 'post' else None); assert s != 405 and (s in (200, 400, 403, 409) or 'such' in str(v) or 'model_not_found' in str(v) or 'macos-sentences' in str(v)), (path, way, s, v)
            assert ask('GET' if way == 'post' else 'DELETE', path.replace('{model}', 'Tiny-Model').replace('{run}', i))[0] in (404, 405), path
    using = dict(os.environ, DENBOX_KEY=key['key'], DENBOX_URL='http://127.0.0.1:%d' % port); told = []; E = here / 'docs/examples'
    for cmd, right in ((['/bin/sh', str(E / 'chat.sh')], lambda o: json.loads(o)['object'] == 'chat.completion'), ([PY, '-I', str(E / 'chat.py')], lambda o: len(o) > 20), *([([shutil.which('node'), str(E / 'chat.mjs')], lambda o: o.count("'") + o.count('"') == 6)] if shutil.which('node') else []), *([([shutil.which('pwsh'), '-NoProfile', '-File', str(E / 'chat.ps1')], lambda o: len(o) > 20)] if shutil.which('pwsh') else [])):
        r = subprocess.run(cmd, env=using, capture_output=True, text=True, timeout=90); assert r.returncode == 0 and right(r.stdout.strip()), (cmd, r.stdout[-400:], r.stderr[-600:]); told.append(cmd[-1].rsplit('.')[-1])
        assert subprocess.run(cmd, env=dict(using, DENBOX_KEY='wrong'), capture_output=True, text=True, timeout=90).returncode, 'an example says so when it is refused'
    ok('the description matches what is taken, and these examples run: %s; not on this computer: %s' % (', '.join(told), ', '.join({'sh', 'py', 'mjs', 'ps1'} - set(told)) or 'none'))
    until(lambda: json.loads(cli('ps', '--json').stdout)['models'], 10); assert 'Tiny-Model' in cli('ps').stdout and 'out of memory' in cli('unload').stdout and json.loads(cli('ps', '--json').stdout)['models'] == [] and 'no model' in cli('unload').stdout
    old = json.loads(cli('server', 'status', '--json').stdout); new = json.loads(cli('server', 'restart', '--json').stdout); assert new['pid'] != old['pid'] and (new['port'], new['context']) == (old['port'], old['context']) == (port, 32768) and ask('GET', '/v1/models')[0] == 200
    form = dict(type='object', properties=dict(yes=dict(type='boolean')), required=['yes'], additionalProperties=False); pathlib.Path(room.name, 'form.json').write_text(json.dumps(form)); pathlib.Path(room.name, 'a.png').write_bytes(b'\x89PNG\r\n' + b'0' * 40)
    for given in ('form.json', json.dumps(form)): assert type(json.loads(cli('run', 'Tiny-Model', 'Is it?', '--schema', given, '--temperature', '0').stdout)['yes']) is bool
    assert 'text only' in cli('run', 'Tiny-Model', 'What is it?', '--picture', 'a.png', code=2).stderr; cli('run', 'Tiny-Model', 'x', '--schema', 'none.json', code=2); cli('run', 'Tiny-Model', 'x', '--picture', 'none.png', code=2); cli('run', 'Tiny-Model', '--picture', 'a.png', code=2)
    for sh, x in (('bash', ['-n']), ('zsh', ['-n'])): (home / 'c').write_text(cli('completion', sh).stdout); assert subprocess.run(['/bin/' + sh, *x, str(home / 'c')], capture_output=True).returncode == 0
    r = subprocess.run(['/bin/bash', '-c', '. "$0"; COMP_WORDS=(denbox server re); COMP_CWORD=2; _denbox; echo ${COMPREPLY[@]}', str(home / 'c')], capture_output=True, text=True) if (home / 'c').write_text(cli('completion', 'bash').stdout) else None; assert r.stdout.strip() == 'restart', r
    ok('the owner sees and unloads the model in memory, restarts at the same address, and asks for JSON of a given form from the command line')

    # ---------- one record for all ways in
    runs = {r['id']: r for r in json.loads(cli('runs', '--last', '500', '--json').stdout)['runs']}; assert runs[first]['surface'] == 'cli' and runs[second]['surface'] == 'api' and runs[first]['digest'] == runs[second]['digest'] == tiny['digest'] and runs[second]['state'] == 'done'
    assert all('Say something' not in p.read_text(errors='replace') for p in home.glob('runs*') if p.is_file()), 'no words of a conversation in the record'
    assert ask('GET', '/denbox/v1/runs/' + first, token=boss['key'])[1]['digest'] == tiny['digest'] and ask('GET', '/denbox/v1/runs/' + first)[0] == 404
    # ---------- a key taken back counts at once; a server that is killed leaves no run that seems to go on
    cli('keys', 'revoke', key['id']); assert ask('GET', '/v1/models')[0] == 401; key = dict(key, key=boss['key']); c, a, i = begin(); pid = json.loads(cli('server', 'status', '--json').stdout)['pid']; os.kill(pid, signal.SIGKILL); c.close()
    until(lambda: json.loads(cli('runs', 'show', i, '--json').stdout)['state'] == 'interrupted', 20); cli('server', 'status', code=1)
    until(lambda: subprocess.run(['/usr/bin/pgrep', '-f', str(home)], capture_output=True).returncode == 1 or not subprocess.run(['/usr/sbin/lsof', '-t', str(home / 'models/tiny/model.safetensors')], capture_output=True).stdout, 15, 'for the worker to end')
    cli('server', 'start', '--port', str(port)); assert ask('GET', '/denbox/v1/runs/' + second, token=boss['key'])[1]['state'] == 'done'; s, v, _ = ask('POST', '/v1/chat/completions', dict(model='Tiny-Model', messages=msg, max_tokens=40, temperature=0), token=boss['key']); assert s == 200
    taken = cli('server', 'start', '--port', str(port), code=1).stderr; assert 'already' in taken
    ok('one record for the command line and the API, with the same fingerprint of the model; it outlasts a crash, and a run that was cut off says so')
finally: r = subprocess.run([PY, '-I', str(here / 'cli.py'), 'server', 'stop'], env=env, capture_output=True, text=True, timeout=60)
assert r.returncode == 0, r.stderr
with socket.socket() as s: assert s.connect_ex(('127.0.0.1', port)), 'nothing listens after Stop'
assert (home / 'active-model.json').read_bytes() == chosen, 'the model chosen in DENBOX AI is not touched'
# ---------- the app: its real functions that take a question and end an answer say what goes into the record, and what does not
sys.path.insert(0, str(here / '.engineering/tests/stream')); import fakeworker
with tempfile.TemporaryDirectory() as t:
    os.chdir(t); b = fakeworker.Backend(here / 'release.py'); s = b.ns['store']
    b.ask('SECRETWORD one', fakeworker.FakeWorker([{'answer': 'SECRETWORD', 'stats': dict(tokens=3, read=9, speed=5.5, cut=False)}])); b.work()
    w = fakeworker.FakeWorker([{'stream': 'Because'}, lambda: b.ns['stop'](), {'answer': 'x'}]); b.ask('Two', w); b.work()
    got = list(b.noted); assert [x[0] for x in got] == ['begin', 'done', 'begin', 'cancelled'] and got[0][1] == got[1][1] and got[1][2] == dict(tokens=3, read=9, speed=5.5, cut=False) and set(got[0][2]) == {'name', 'key'} and 'SECRETWORD' not in str(got), got
    for more in (dict(temp=True), dict(temp=False, project='Case: Roe')):
        s.manage(dict(action='new', **more)); i = s.insert('SECRETWORD'); n = len(b.noted); b.ns['noteborn'](i, 'M', 'k'); assert len(b.noted) == n, more
    os.chdir(here)
R = runpy.run_path('runs.py')['Record'](home); i = R.begin('app', model=KEY, digest=tiny['digest'], name='Tiny-Model'); assert R.step(i, 'done', tokens=3) and not R.step(i, 'failed') and R.one(i)['state'] == 'done'   # one end, and the first one counts
seen = json.loads(cli('runs', 'show', i, '--json').stdout); assert (seen['surface'], seen['digest'], [e['n'] for e in seen['events']]) == ('app', tiny['digest'], [1, 2]), seen
ok('the app writes the same record: an answer, a stopped one, and nothing of a temporary chat or a legal case')
ok('after Stop nothing listens, and the choice of the app is as it was'); print('PASS one request, three ways')
