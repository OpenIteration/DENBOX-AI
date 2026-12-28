"""Other AI programs the owner connects (servers.py), against stand-ins that speak their published interfaces. Neither Ollama nor
LM Studio was run for this. Offline: only 127.0.0.1."""
import contextlib, http.server, json, os, pathlib, runpy, shutil, signal, subprocess, sys, tempfile, threading, time
P = pathlib.Path; here = P.cwd(); sys.dont_write_bytecode = True; os.environ['DENBOX_NO_KEYCHAIN'] = '1'; sys.path.insert(0, str(here / 'tests')); from fakeserver import Fake, DIGEST, TAGS
t = tempfile.mkdtemp(prefix='servers-'); data = P(t).resolve(); procs = []
ask = lambda text: [dict(role='system', content='Be brief.'), dict(role='user', content=text)]


def refused(words, f, *a, **k):
    try: f(*a, **k)
    except ValueError as e: assert words in str(e) and len(str(e)) < 330, (words, str(e)); return e
    raise SystemExit('no error: %s %r' % (words, a))


try:
    for f in here.glob('*.py'): shutil.copy(f, data)   # copies: a script finds its modules, and the stand-in for mlx, beside itself
    (data / 'q4run').symlink_to(here / 'q4run'); (data / 'denbox-runtime/bin').mkdir(parents=True); (data / 'denbox-runtime/bin/python3').symlink_to(sys.executable)
    (data / 'mlx').mkdir(); (data / 'mlx/__init__.py').write_text(''); (data / 'mlx/core.py').write_text('class random:\n seed = staticmethod(lambda n: None)\ndef clear_cache(): pass\n')
    (data / 'bin').mkdir(); (data / 'bin/sysctl').write_text('#!/bin/sh\necho 1\n'); (data / 'bin/sysctl').chmod(0o755); os.environ['PATH'] = str(data / 'bin') + ':/usr/bin:/bin:/usr/sbin:/sbin'   # worker4.py asks whether memory is short: here never, whatever this Mac says
    with (data / 'resources.py').open('a') as r: r.write('\ndef sample(label):return dict(pressure=1,free_inactive_bytes=38*1024**3,available_disk=1024**4,total=48*1024**3)\n')
    os.chdir(data); sys.path.insert(0, str(data)); os.environ.update(http_proxy='http://127.0.0.1:9', HTTP_PROXY='http://127.0.0.1:9', all_proxy='http://127.0.0.1:9')
    import servers as S, models as hub
    B = hub.ENGINE

    # ---- the address: only what the owner wrote, this Mac unless confirmed
    A = lambda x: S.address(x, 11434)
    for text in ('localhost', ' 127.0.0.1 ', 'http://localhost:11434/', '[::ffff:127.0.0.1]'): assert A(text) == ('http://127.0.0.1:11434', True), text
    assert A('[::1]:99') == ('http://[::1]:99', True) and A('127.8.8.8:1') == ('http://127.8.8.8:1', True)
    for text in ('192.168.1.5', 'https://box.example:8443', 'http://localhost.evil.example', 'my-mac.local:1'): assert A(text)[1] is False, text
    assert A('https://box.example') == ('https://box.example:443', False) and A('https://localhost/') == ('https://127.0.0.1:443', True) and A('http://box.example')[0] == 'http://box.example:11434' and A('https://box.example:11434')[0] == 'https://box.example:11434'   # https without a port is 443, as in a browser
    for text in ('', None, '0.0.0.0', '[::]', '224.0.0.1', '2130706433', '0x7f000001', 'http://a@127.0.0.1', 'http://evil.example#@127.0.0.1', '127.0.0.1/v1', '127.0.0.1?x=1', 'ftp://127.0.0.1', 'file:///etc/passwd', '127.0.0.1:0', '127.0.0.1:70000', 'a b', '-x', '[fe80::1%25en0]'): refused('not an address', A, text)
    f = Fake('ollama'); real = S.link; S.connect.__globals__['link'] = lambda *a: (_ for _ in ()).throw(AssertionError('contacted before it was confirmed'))
    e = refused('is not this Mac', S.connect, 'ollama', '192.0.2.7:11434'); assert isinstance(e, S.Elsewhere) and 'without encryption' in str(e) and not S.connections()
    refused('is not this Mac', S.connect, 'ollama', 'box.example', 'yes'); S.connect.__globals__['link'] = real   # only a real yes counts
    print('ok   an address is only what the owner wrote; one outside this Mac is not contacted before a second yes')

    # ---- Ollama: connect, list, choose
    v = S.connect('ollama', f.at); rows = {m['model']: m for m in v['models']}
    assert v['version'] == '0.14.2' and v['local'] and v['address'] == 'http://' + f.at and f.paths() == ['/api/version', '/api/tags'] and json.loads(P('servers.json').read_text()) == dict(ollama=dict(address='http://' + f.at, confirmed=False))
    assert rows['llama3.2:latest'] == dict(model='llama3.2:latest', size=2019393189, digest=DIGEST, label='3.2B · Q4_K_M', why='') and 'online' in rows['big:480b-cloud']['why'] and 'search' in rows['embed:latest']['why'] and not rows['thinker:8b']['why']
    r = S.choose('ollama', 'llama3.2:latest'); assert r == dict(runtime='ollama', key='ollama:llama3.2:latest', model='llama3.2:latest', address='http://' + f.at, digest=DIGEST, context=131072, thinks=False, reasons=False)
    refused('online', S.choose, 'ollama', 'big:480b-cloud'); refused('runs online', S.choose, 'ollama', 'sneaky:latest'); refused('search', S.choose, 'ollama', 'embed:latest'); refused('no longer has', S.choose, 'ollama', 'missing')
    f.rows = [dict(name='x\n\x1b[31m'), dict(name=5), 'x', dict(name='ok', size=-1, digest='../..', details=[], capabilities='x')] + [dict(name='m%d' % i) for i in range(900)]
    odd = S.link('ollama', 'http://' + f.at).models(); assert odd[0] == dict(model='ok', size=None, digest=None, label='', why='') and len(odd) < 501; f.rows = None
    for version in (None, 'latest<script>', 7): f.version = version; assert S.link('ollama', 'http://' + f.at).version() is None and S.connect('ollama', f.at)['version'] is None
    f.version = '0.14.2'
    for mode, words in (('other', 'it is not Ollama'), ('huge', 'far more than'), ('deep', 'it is not Ollama'), ('redirect http://127.0.0.1:9 all', 'points to another address')): f.mode = mode; refused(words, S.link('ollama', 'http://' + f.at).models)
    f.mode = ''; print('ok   the model list, unknown versions, online models, wrong and huge replies')

    # ---- answers
    os.environ.pop('HARBOR_CONTEXT', None)
    given = lambda e, **more: dict(runtime=e['runtime'], address=e['address'], model=e['model'], token='', **more)   # what the app gives a worker through its pipe
    fine = lambda: None                                                # stands for the look into the history (tests/test_cloud.py)
    n = len(f.seen); refused('Nothing was sent', S.Model, r); S.allow(given(dict(r, address='http://127.0.0.1:9')), fine); refused('Nothing was sent', S.Model, r); assert len(f.seen) == n   # without it, or for another address, nothing is even asked
    S.allow(given(r)); unchecked = S.Model(r); refused('Nothing was sent', lambda: list(unchecked.stream(ask('PRIVATE'), 100))); assert '/api/chat' not in f.paths()   # nor without that look
    S.allow(given(r), fine); m = S.Model(r); say = lambda text, limit=3072, *a: list(m.stream(ask(text), limit, *a)); text = lambda x: ''.join(s.text for s in x)
    x = say('PRIVATE'); assert text(x) == 'Made-up test answer.' and (x[-1].count, x[-1].generation_tps, x[-1].prompt_tokens, x[-1].cut) == (12, 60.0, 26, False)
    body = f.seen[-1][2]; assert body['options'] == dict(temperature=0.0, num_predict=3072, num_ctx=8192) and body['truncate'] is False and body['shift'] is False and 'think' not in body and body['messages'] == ask('PRIVATE') and 'Authorization' not in f.seen[-1][3]
    say('x' * 30000); assert f.seen[-1][2]['options']['num_ctx'] == 16384; os.environ['HARBOR_CONTEXT'] = '4096'; say('x'); assert f.seen[-1][2]['options']['num_ctx'] == 4096; del os.environ['HARBOR_CONTEXT']
    assert S.window(ask('x'), 100, 2048) == 2048 and S.window(ask('x' * 10**6), 100, None) == 32768
    # Numbers take far more tokens than words of the same length: many models have one token for each digit. The room asked for has to hold a table too
    table = 'time,power,volt\n' + ''.join('%02d:%02d,%.3f,%.1f\n' % (n // 60 % 24, n % 60, n * 7 % 997 / 9, 228 + n % 50 / 10) for n in range(1100)); single = sum(not c.isalpha() and not c.isspace() for c in table)
    assert len(table) < 24000 and 16384 < single + 3072 < 32768; say(table); assert f.seen[-1][2]['options']['num_ctx'] == 32768, (len(table), single, f.seen[-1][2]['options']); say('An ordinary letter about the garden, the roses and the rain. ' * 560); assert f.seen[-1][2]['options']['num_ctx'] == 16384
    think = S.choose('ollama', 'thinker:8b'); S.allow(given(think), fine); n = S.Model(think); assert text(n.stream(ask('x'), 3072, 0.5, True)) == 'Let me see.</think>Made-up test answer.' and f.seen[-1][2]['think'] is True and text(n.stream(ask('x'), 3072)) == 'Made-up test answer.' and f.seen[-1][2]['think'] is False; S.allow(given(r), fine)
    f.think = 300; f.ways = ['low', 'medium', 'high']; always = S.choose('ollama', 'thinker:8b'); f.ways = None; S.allow(given(always), fine); o = S.Model(always); f.ways = ['low']; o = S.Model(always); f.ways = None
    assert always['reasons'] and text(o.stream(ask('x'), 100)) == 'Made-up test answer.' and f.seen[-1][2]['think'] is False and f.seen[-1][2]['options']['num_ctx'] == 8192 and 2000 < f.seen[-1][2]['options']['num_predict'] < 8092; f.think = 0; S.allow(given(r), fine)   # one that Ollama cannot keep from thinking: the room is in the same window
    assert say('cut')[-1].cut and text(say('inline')) == 'Made-up test answer.' and text(say('inline', 3072, 0.0, True)) == 'secret thoughts</think>Made-up test answer.'
    for q, words in (('too long', 'exceeds the context length. That is too long for this model to read at once. Send a shorter message or fewer files'), ('model fails', 'an error was encountered'), ('lost', 'lost in the middle'), ('ends early', 'lost in the middle'), ('garbage', 'not an answer'), ('long line', 'not an answer'), ('empty', 'empty answer'), ('only reasons', 'its reasoning'), ('relayed', 'passed this on to an online service')): refused(words, say, q)
    f.gone.clear(); part = m.stream(ask('forever'), 3072); next(part); part.close(); assert f.gone.wait(3)   # not read to the end: the program is told to stop
    x = say('forever', 20); assert x[-1].cut and len(x) < 100   # it does not keep to the length: ended here
    f.rows = [TAGS[1]]; before = len(f.seen); refused('no longer has', S.Model, r); assert '/api/chat' not in [p for _, p, _, _ in f.seen[before:]]; f.rows = None
    print('ok   streaming, numbers, reasoning, context, cut-off, errors, a lost connection and cancel; the model is looked up before anything is sent')

    # ---- what went wrong, told apart: no encryption there, and a program that is there but slow
    e = str(refused('No encrypted connection answers at ' + f.at, S.connect, 'ollama', 'https://' + f.at)); assert 'http://' in e and 'certificate' not in e, e
    real = S.Link._open
    def quick(s, method, path, body=None, wait=15):   # the wait for the first step is minutes: here a second, with nothing else changed
        make = S.http.client.HTTPConnection
        class Short(make):
            def connect(c): super().connect(); sock = c.sock; c.sock = type('Sock', (), dict(settimeout=lambda x, n: sock.settimeout(1 if n in (15, 460) else n), __getattr__=lambda x, k: getattr(sock, k)))()
        S.http.client.HTTPConnection = Short
        try: return real(s, method, path, body, wait)
        finally: S.http.client.HTTPConnection = make
    S.Link._open = quick; f.mode = 'slow'; l = S.link('ollama', 'http://' + f.at)
    e = str(refused('took too long to begin its answer', lambda: list(l.steps(r, ask('x'), 100, 0.0, False)))); assert 'loading the model' in e and 'Start Ollama' not in e and 'does not answer' not in e, e
    e = refused('answers too slowly', l.models); assert isinstance(e, S.Gone) and 'Start Ollama' not in str(e), e
    f.mode = ''; S.Link._open = real
    # With Deep thinking an empty reply is called empty; the budget is named only where something was reasoned
    S.allow(given(think), fine); n = S.Model(think); steps = n.link.steps; n.link.steps = lambda *a: iter_([('', '', 'stop', {})]); iter_ = lambda v: (x for x in v)
    refused('sent an empty answer', lambda: list(n.stream(ask('x'), 3072, 0.0, True))); n.link.steps = lambda *a: iter_([('', '\n', 'stop', {})]); refused('sent an empty answer', lambda: list(n.stream(ask('x'), 3072, 0.0, True)))
    n.link.steps = lambda *a: iter_([('Let me see.', '', 'length', {})]); assert text(n.stream(ask('x'), 3072, 0.0, True)) == 'Let me see.'; n.link.steps = steps; S.allow(given(r), fine)
    print('ok   no encryption, a slow program and an empty answer are each called what they are')

    # ---- redirects: refused, and the target sees nothing
    trap = Fake('ollama'); f.mode = 'redirect http://%s' % trap.at; refused('points to another address', S.Model, r); f.mode = ''; m2 = S.Model(r); f.mode = 'redirect http://%s' % trap.at
    refused('points to another address', lambda: list(m2.stream(ask('PRIVATE'), 100))); assert not trap.seen; f.mode = ''; trap.close()

    # ---- the choice in the app, and what these engines are not used for
    hub.set_active(server=r); assert hub.active() == r and not hub.trouble() and B['chosen']() == r and B['need'](r)[1] == 1 and B['need'](dict(runtime='bundled'))[1] == 25
    assert [k for k in B['ENGINES'] if not B['own'](k)] == ['cloud', *S.KINDS] and not B['own']('x') and not B['own'](None)
    for bad in (dict(r, address='http://127.0.0.1:1'), dict(r, model=''), dict(r, address=None)):
        hub.set_active(server=bad); assert hub.active() is None and hub.trouble() and refused('', S.Model, bad)
    hub.set_active(server=r)
    P('servers.json').write_text(json.dumps(dict(ollama=dict(address='http://192.0.2.7:1', confirmed=False)))); hub.set_active(server=dict(r, address='http://192.0.2.7:1')); assert 'not confirmed' in hub.trouble()
    P('servers.json').write_text('{'); assert hub.active() is None and 'no longer connected' in hub.trouble(); S.connect('ollama', f.at); hub.set_active(server=r); assert hub.active()
    for k, val in (('HARBOR_CASE', 'x'), ('HARBOR_KNOWLEDGE', '1')):
        os.environ[k] = val; before = len(f.seen); refused('only by models DENBOX AI runs itself', S.Model, r); assert len(f.seen) == before; del os.environ[k]
    run = lambda *a, **env: subprocess.run([sys.executable, '-I', *a], capture_output=True, text=True, timeout=60, env={**os.environ, **env}, input=json.dumps([1, 'What is in my files?', []]) + '\n')
    before = len(f.seen); out = run('coordinator.py', HARBOR_KNOWLEDGE='1').stdout; assert 'Knowledge answers stay on this Mac' in out and len(f.seen) == before, out
    H = runpy.run_path('health.py'); h = H['model_quick'](); assert h['status'] == 'OK' and f.at in h['detail']
    src = (here / 'studio.py').read_text(); assert "hub.SERVER['PRIVATE']" in src and 'not given to another program' in src and "bad=agents['fit'](m," in src; fit = runpy.run_path(str(here / 'agent.py'))['fit']; assert all('runs itself' in fit(dict(runtime=r, kind='vision'), dict(tools=True), mode) for r in ('ollama', 'lmstudio', 'cloud') for mode in ('Ask', 'Agent', 'Browse', 'Computer'))
    print('ok   redirects reach nobody; legal cases, Knowledge and voice are refused before the program is contacted')

    # ---- through the real worker and coordinator, started as the app does; another engine is never used instead
    import sqlite3; d = sqlite3.connect('history.db'); d.executescript("create table rooms(id integer primary key,local text default ''); create table turns(id integer primary key,room int,attached text default '',files text default '[]',kind text default '',stats text default ''); insert into rooms(id) values(1); insert into turns(id,room) values(5,1);"); d.commit(); d.close()   # the message is in a chat that may be given away
    def start(q):
        p = subprocess.Popen([sys.executable, '-I', 'coordinator.py'], stdin=-1, stdout=-1, stderr=subprocess.DEVNULL, text=True, start_new_session=True, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}); procs.append(p)
        p.stdin.write(json.dumps([5, q, [], given(r)]) + '\n'); p.stdin.close(); return p
    p = start('Hello?'); lines = [json.loads(l) for l in p.stdout]; assert lines[-1]['answer'] == 'Made-up test answer.' and lines[-1]['stats'] == dict(tokens=12, speed=60.0, read=26, cut=False, first=lines[-1]['stats']['first']) and 0 <= lines[-1]['stats']['first'] < 30 and dict(status='Waiting for Ollama') in lines, lines
    f.gone.clear(); p = start('forever'); next(l for l in p.stdout if 'stream' in json.loads(l)); began = time.time(); os.killpg(p.pid, signal.SIGTERM); p.wait(2); assert f.gone.wait(3) and time.time() - began < 3
    os.environ['HARBOR_DEPTH'] = 'Deep'; p = start('empty'); last = [json.loads(l) for l in p.stdout][-1]['answer']; del os.environ['HARBOR_DEPTH']; assert 'Ollama sent an empty answer' in last and 'budget' not in last, last
    p = start('lost'); assert 'Could not finish: The connection to Ollama was lost' in [json.loads(l) for l in p.stdout][-1]['answer']
    f.close(); p = start('Hello?'); last = [json.loads(l) for l in p.stdout][-1]['answer']; assert 'Ollama does not answer at ' + f.at in last and 'Start Ollama' in last, last
    assert json.loads(P('active-model.json').read_text()) == r   # still the owner's choice
    assert hub.forget_server('ollama') is True and hub.active() is None and not hub.trouble() and not S.connections()
    print('ok   the worker streams and stops; a program that is not running is named, and nothing else answers instead')

    # ---- LM Studio: the same rules, another interface
    f = Fake('lmstudio'); U = 'http://' + f.at; v = S.connect('lmstudio', f.at); rows = {m['model']: m for m in v['models']}
    assert v['version'] is None and rows['qwen/qwen3-8b'] == dict(model='qwen/qwen3-8b', size=5 * 10**9, digest=None, label='8B · Q4_K_M', why='') and rows['nomic/embed']['why'] and not rows['x/not-loaded']['why'] and f.paths() == ['/api/v1/models']
    r = S.choose('lmstudio', 'qwen/qwen3-8b'); assert (r['runtime'], r['context'], r['loaded'], r['digest']) == ('lmstudio', 40960, 4096, None); hub.set_active(server=r); assert hub.active() == r == B['chosen']()
    refused('does not answer messages', S.choose, 'lmstudio', 'nomic/embed'); refused('no longer has', S.choose, 'lmstudio', 'gone')
    f.mode = 'old'; refused('0.4.0 or later', S.connect, 'lmstudio', f.at)
    for mode, words in (('other', 'it is not LM Studio'), ('huge', 'far more than')): f.mode = mode; refused(words, S.link('lmstudio', U).models)
    f.mode = ''; f.rows = [dict(key='a', type='llm', quantization='x', loaded_instances=[1, dict(config=5), dict(config=dict(context_length='x'))], max_context_length=-4), 5, dict(key='b\n')]; assert S.choose('lmstudio', 'a')['context'] is None; f.rows = None
    # A key, if LM Studio wants one: only for this address, never in an error or a file
    f.token = 'lm-SECRET-1'; refused('asks for a key', S.connect, 'lmstudio', f.at); e = refused('did not accept the key', S.connect, 'lmstudio', f.at, False, 'lm-WRONG'); assert 'WRONG' not in str(e); refused('look like a key', S.connect, 'lmstudio', f.at, False, 'a\r\nX: y')
    for k in ('', 'lm-WRONG'): e = str(refused('key', S.connect, 'lmstudio', f.at, False, k)); assert 'Preferences, Models' in e and ' here' not in e, e   # it is also read in a chat, where there is no field for it
    S.connect('lmstudio', f.at, False, 'lm-SECRET-1'); assert 'SECRET' not in P('servers.json').read_text(); os.environ['HARBOR_SERVER_TOKEN'] = 'lm-SECRET-1'; S.allow(given(r), fine); refused('asks for a key', S.Model, r); del os.environ['HARBOR_SERVER_TOKEN']   # an environment is not where a key comes from
    S.allow(dict(given(r), token='lm-SECRET-1'), fine); m = S.Model(r)
    x = say('PRIVATE'); assert text(x) == 'Made-up test answer.' and (x[-1].count, x[-1].prompt_tokens, x[-1].cut) == (12, 26, False) and x[-1].generation_tps > 0; body = f.seen[-1][2]
    assert set(body) == {'model', 'messages', 'temperature', 'max_tokens', 'stream', 'stream_options'} and body['messages'] == ask('PRIVATE') and f.seen[-1][3]['Authorization'] == 'Bearer lm-SECRET-1'
    assert say('no numbers')[-1].count == 3 and say('cut')[-1].cut and text(say('calls a tool')) == 'Made-up test answer.' and text(say('inline')) == 'Made-up test answer.'
    for q in ('reasons', 'reasoning field'): assert text(say(q)) == 'Made-up test answer.' and text(say(q, 3072, 0.0, True)) == 'Let me see.</think>Made-up test answer.', q
    for q, words in (('too long', 'greater than the context length. That is too long for this model to read at once. Send a shorter'), ('model fails', 'has crashed'), ('lost', 'lost in the middle'), ('ends early', 'lost in the middle'), ('garbage', 'not an answer'), ('long line', 'not an answer'), ('empty', 'empty answer'), ('only reasons', 'its reasoning')): refused(words, say, q)
    # A model that thinks before every answer, as LM Studio's list says of this one, gets room for that beside a short answer, but no more than it was loaded with
    say('PRIVATE', 100); assert 2000 < f.seen[-1][2]['max_tokens'] <= 4096 - 100, f.seen[-1][2]['max_tokens']
    f.think = 300; assert text(say('PRIVATE', 100)) == 'Made-up test answer.'; m.reasons = False; assert text(say('PRIVATE', 100)) == '' and m.reasons and text(say('PRIVATE', 100)) == 'Made-up test answer.'; f.think = 0   # one that its list says nothing about shows it at the first try
    x = say('forever', 20); assert x[-1].cut and len(x) < 100   # that room is not for the words
    n = len(f.seen); refused('room for 4096 tokens', say, 'word ' * 6000); assert len(f.seen) == n   # it surely does not fit: not sent
    f.gone.clear(); part = m.stream(ask('forever'), 3072); next(part); part.close(); assert f.gone.wait(3)
    trap = Fake('lmstudio'); f.mode = 'redirect http://' + trap.at; refused('points to another address', say, 'PRIVATE'); assert not trap.seen; trap.close(); f.mode = ''
    os.environ['HARBOR_CASE'] = 'x'; refused('only by models DENBOX AI runs itself', S.Model, r); del os.environ['HARBOR_CASE']; f.token = None
    p = start('Hello?'); lines = [json.loads(l) for l in p.stdout]; assert lines[-1]['answer'] == 'Made-up test answer.' and lines[-1]['stats']['tokens'] == 12 and dict(status='Waiting for LM Studio') in lines, lines
    f.close(); p = start('Hello?'); assert 'LM Studio does not answer at ' + f.at in [json.loads(l) for l in p.stdout][-1]['answer']
    print('ok   LM Studio: list, key, streaming, reasoning, numbers after the end, too old, unsupported kinds, redirects, a lost connection')
finally:
    for p in procs:
        with contextlib.suppress(OSError): os.killpg(p.pid, signal.SIGKILL)
    os.chdir(here); shutil.rmtree(t, ignore_errors=True)
print('PASS servers: connected programs, simulated')
