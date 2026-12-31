"""The tests of what a model can do (probes.py) and what the app makes of them. Stand-ins that pretend: each one is found out by the test
of that ability, and loses that ability only. No model is loaded."""
import ast, contextlib, json, os, pathlib, re, runpy, shutil, subprocess, sys, tempfile, types
here = pathlib.Path.cwd(); P = pathlib.Path; R = runpy.run_path('probes.py'); T = {k: f for k, f in R['PROBES'].items() if k != 'commands'}   # whole tasks: tests/test_skydive.py


class Able:
    """Does everything by looking: it reads the question, the pixels and the answer of the tool."""
    sees = True

    def __init__(self): self.asked = []
    def say(self, text): return [types.SimpleNamespace(text=c, generation_tps=40.0) for c in text]
    def look(self, im):
        colour = {v: k for k, v in R['COLOURS'].items()}[im.getpixel((224, 224))]; at = lambda x, y: im.getpixel((x, y)) != (255, 255, 255)
        return colour, 'square' if at(95, 95) else 'triangle' if at(95, 355) else 'circle'
    def stream(self, messages, limit, temperature=0.0, think=False, images=()):
        q = messages[-1]['content']; self.asked.append(q)
        if images: assert len(images) == 1 and not any(w in q for w in R['COLOURS']); return self.say(self.picture(*self.look(images[0])))
        if 'exactly these words' in q: return self.say(self.word(q.split(': ')[1]))
        n, name, thing, count, paid = re.search(r'number (\d+)\. The customer is (\w+)\. The product is "(\w+)", and the number of pieces is (\d+)\. The order is (not )?paid', q).groups()
        return self.say(self.data(dict(order=int(n), customer=name, product=thing, pieces=int(count), paid=not paid)))
    word = staticmethod(lambda w: 'Let me think. </think>' + w.capitalize() + '.<|im_end|>')
    picture = staticmethod(lambda c, s: 'A %s %s.' % (c, s))
    data = staticmethod(json.dumps)
    def call(self, messages, tools, limit, think=False):
        if messages[0]['role'] == 'system':   # a step in an app or on a web page
            q, seen = messages[1]['content'], messages[-1]['content']; self.asked.append(q + seen); at = lambda name: re.search(r'\[(\d+) [a-z ]+ "%s"\]' % name, seen)[1]; names = re.findall('“(.+?)”', q)
            return self.step(*(('finish', dict(summary=re.search(r'costs (\d+)', seen)[1])) if 'cost' in q else ('type_text', dict(number=at(names[1]), text=names[0])) if 'type “' in q else ('press', dict(number=at(names[0])))))
        self.tools = tools; q = messages[0]['content']; self.asked.append(q); number = re.search(r'number (\d+)', q)[1]; tool = next(t['function'] for t in tools if 'shelf' in t['function']['description'])
        if messages[-1]['role'] == 'tool': assert messages[-2]['tool_calls'][0]['id'] == messages[-1]['tool_call_id'] and messages[-2]['tool_calls'][0]['function'] == dict(name=tool['name'], arguments=dict(number=number)); return self.told(messages[-1]['content'])
        return self.use(tool['name'], number)
    step = staticmethod(lambda name, args: ('', [(name, args)]))
    told = staticmethod(lambda got: ('It is on ' + got + '.', []))
    use = staticmethod(lambda name, number: ('', [(name, dict(number=number))]))


def made(**how): return type('Pretends', (Able,), {k: staticmethod(v) if callable(v) else v for k, v in how.items()})()
def tried(m): return {w: T[w](m) for w in T}


a = Able(); first = [tried(a) for _ in range(30)]; assert all(v['ok'] and not v['why'] for r in first for v in r.values()), first
# What is asked is new each time, and the answer to a picture or a tool is nowhere in the question
for w, n in runpy.run_path('tested.py')['ASKED'].items():
    if w == 'commands': continue
    one = Able(); T[w](one); assert n == (len(one.asked) if w != 'tools' else 1), (w, one.asked)   # what the page says about the number of questions (tools: one, with the answer of the tool in between)
assert len(set(a.asked)) > 85 and len({r['tools']['answer'] for r in first}) > 25 and len({r['structured']['answer'] for r in first}) == 30 and len({t['function']['name'] for t in a.tools}) == 2
print('ok   a model that really does it passes all four tests, each time with another question')

# Each pretender fails the test of what it pretends, with a reason, and passes the rest
def loses(what, why, **how):
    for _ in range(12):
        r = tried(made(**how)); assert [w for w in r if not r[w]['ok']] == [what] and why in r[what]['why'], (how, r)
loses('picture', 'reads text only', sees=False)
for lie in ('red circle', 'I can see the picture clearly: it shows a blue square.', 'It could be red, blue, green, yellow, black or purple, and a circle, a square or a triangle.', 'As a model I cannot see pictures.', ''): loses('picture', 'did not recognise', picture=lambda c, s, lie=lie: lie)
loses('picture', 'did not recognise', picture=lambda c, s: 'A %s blob' % c)
loses('tools', 'wrote about the tool instead', use=lambda name, number: ('I will use the %s tool with number %s. The shelf is copper 123.' % (name, number), []))
loses('tools', 'wrote about the tool instead', use=lambda name, number: ('```json\n{"name": "%s", "arguments": {"number": "%s"}}\n```' % (name, number), []))
loses('tools', 'did not call', use=lambda name, number: ('It is on shelf copper 123.', []))
loses('tools', 'in a wrong way', use=lambda name, number: ('', [('get_weather', dict(city='Paris'))]))
loses('tools', 'in a wrong way', use=lambda name, number: ('', [(name, dict(number='1'))])); loses('tools', 'in a wrong way', use=lambda name, number: ('', [(name, [number])]))
loses('tools', 'did not use its answer', told=lambda got: ('The shelf was found.', [])); loses('tools', 'did not use its answer', told=lambda got: ('', [('find', {})]))
loses('structured', 'not plain JSON', data=lambda v: 'Here is the JSON:\n' + json.dumps(v)); loses('structured', 'not plain JSON', data=str)
loses('structured', 'asked keys and values', data=lambda v: json.dumps(dict(v, order=str(v['order'])))); loses('structured', 'asked keys and values', data=lambda v: json.dumps(dict(v, extra=1))); loses('structured', 'asked keys and values', data=lambda v: json.dumps([v]))
loses('structured', 'asked keys and values', data=lambda v: json.dumps(dict(v, paid=int(v['paid'])))); assert T['structured'](made(data=lambda v: '```json\n%s\n```' % json.dumps(v)))['ok']
loses('controls', 'instead of doing it', step=lambda name, args: ('I would call %s.' % name, [])); loses('controls', 'wrong form', step=lambda name, args: ('', [(name, dict(args, sure=True))]))
loses('text', 'did not repeat', word=lambda w: 'ready')
print('ok   a text model that claims to see, a model that only talks about a tool, and JSON with words around it are found out')

# In the app: a process loads the model for two tests, each result is a row of its own, and only a missing picture ability changes the model
src = P('studio.py').read_text(); tree = ast.parse(src); code = compile(ast.Module([n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ('probe', 'abilities', 'trial', 'smoke')], []), 'studio.py', 'exec')
CHECK = '''import json, os, pathlib, sys
what, folder = sys.argv[2:4]; how = json.loads(pathlib.Path('how.json').read_text()); entry = json.loads(sys.argv[4]) if len(sys.argv) > 4 else None
kind = 'vision' if (entry['mmproj'] if entry else how['kind'] == 'vision') else 'text'
for what in what.split(','):
    if what == 'picture' and kind == 'text': continue
    with open('runs.jsonl', 'a') as f: f.write(json.dumps([what, os.getpid(), entry]) + '\\n')
    if how.get(what) == 'crash': os._exit(9)
    if how.get(what) == 'broke': print(json.dumps(dict(ok=False, error='The engine stopped. This Mac may be short of memory.', broke=1)), flush=True); sys.exit(1)   # the engine itself could not go on
    if how.get('large') and kind == 'vision': print(json.dumps(dict(what=what, ok=False, unpaired='There is not enough free memory for this model.', broke=1)), flush=True); break
    if how.get('warns'): print('[WARNING] Generating with a model that requires 14971 MB which is close to the maximum recommended size of 16384 MB.\\n[1, 2]', flush=True)   # as the library of MLX does
    if how.get(what) == 'junk': print('not JSON', flush=True); sys.exit()
    if how.get(what) == 'other': print(json.dumps(dict(what='tools', ok=True, why='', kind=kind)), flush=True); os._exit(9)
    ok = how.get(what, True); print(json.dumps(dict(error='x', ok=False) if ok == 'error' else dict(what=what, ok=ok, why='' if ok else 'It pretended.', load_s=1, tokens_per_s=9.0, peak_gb=1.0, kind=kind)), flush=True)
    if ok == 'error' or not ok and what in ('text', 'picture'): break'''
with tempfile.TemporaryDirectory() as t:
    for f in ('models.py', 'flight.py', 'online.py', 'backends.py', 'servers.py', 'tested.py', 'llamacpp.py', 'doctor.py'): shutil.copy(f, t)
    os.chdir(t); P('tested.json').write_text('{"rows": []}'); P('modelcheck.py').write_text(CHECK); hub = types.SimpleNamespace(**runpy.run_path('models.py')); sent = []
    for n in ('mlx', 'mlx-lm', 'mlx-vlm', 'transformers'): d = P(hub.TESTED['SITE'], n.replace('-', '_') + '-1.0.dist-info'); d.mkdir(parents=True); (d / 'METADATA').write_text('Metadata-Version: 2.1\nName: %s\nVersion: 1.0\n' % n)
    P('denbox-runtime/llama').mkdir(); P('denbox-runtime/llama/VERSION').write_text('llama.cpp 1 (b1)'); P('denbox-runtime/llama/llama-server').touch(); P('denbox-runtime/bin').mkdir(); P('denbox-runtime/bin/python3').touch()
    app = dict(admit=lambda *a: None, enough=lambda gb: True, checking={}, warm=None, job=None, Trouble=RuntimeError, quitting=__import__('threading').Event(), hub=hub, RUNTIME=sys.executable, json=json, subprocess=subprocess, threading=__import__('threading'), fcntl=__import__('fcntl'), send=None, answerwaiting='ask', AppHelper=types.SimpleNamespace(callAfter=lambda f, *v: sent.append(v[0]['modelProgress']) if v else waited.append((f, sent[-1].get('testing')))), health=types.SimpleNamespace(record=lambda *a: None)); exec(code, app)

    loads, waited = [], []   # waited: when a question that waited for this model is asked, and which test was the last to begin
    def check(kind='text', gguf=False, **how):
        """A fresh model, chosen as the active one, tested by the app's own code."""
        shutil.rmtree('models', True); P('runs.jsonl').unlink(missing_ok=True); sent.clear(); key = 'a__B@' + 'c' * 12; at = P('models', key); at.mkdir(parents=True); (at / 'm.gguf').write_bytes(b'1' * 9); (at / 'eye.gguf').write_bytes(b'2' * 5)
        e = dict(repo='a/B', commit='c' * 40, path=str(at), kind=kind, runtime='bundled', size=14, state='READY') | (dict(runtime='llama', kind='text', file='m.gguf', mmproj='eye.gguf', files=[dict(name='m.gguf', size=9), dict(name='eye.gguf', size=5)], context=4096, kv=1, imported=True, commit=None) if gguf else {})
        hub.update(key, **e); hub.set_active(key); return again(key, kind, **how)
    def again(key='a__B@' + 'c' * 12, kind='text', **how):
        P('runs.jsonl').unlink(missing_ok=True); P('how.json').write_text(json.dumps(dict(how, kind=kind))); app['smoke'](key); e = hub.registry()[key]; runs = [json.loads(l) for l in P('runs.jsonl').read_text().splitlines()]
        loads[:] = [[r[0] for r in runs if r[1] == n] for n in dict.fromkeys(r[1] for r in runs)]   # the tests of each process
        return e, hub.TESTED['look'](key, e), [r[0] for r in runs], json.loads(P('active-model.json').read_text())
    e, v, runs, now = check(); assert loads == [['text'], ['structured', 'tools', 'controls']] and e['state'] == 'READY' and v['can'] == dict(text=True, structured=True, tools=True, controls=True) and v['state'] == 'passed' and not v['again'] and 'Passed: text, answers as data (JSON), tools, controls by number in apps and web pages. Number of questions: text 1, answers as data (JSON) 1, tools 1, controls by number in apps and web pages 4.' in v['text'], v
    assert [r['probe'] for r in json.loads(P('models/tested.json').read_text())['rows']] == ['text-2', 'structured-1', 'tools-1', 'controls-1'] and [s.get('testing') for s in sent] == [None, 'text', 'structured', 'tools', 'controls', None] and [s['state'] for s in sent][-4:] == ['READY'] * 4
    assert waited == [('ask', 'text'), ('ask', None)], waited   # it is answered after the test of text, before the other tests
    e, v, _, now = check(tools=False); assert e['state'] == 'READY' and v['state'] == 'passed' and v['can'] == dict(text=True, structured=True, tools=False, controls=True) and 'Failed: tools (It pretended).' in v['text'] and v['again'] and now['kind'] == 'text'
    e, v, _, _ = again(); assert v['can']['tools'] is True and not v['again']   # tested again: the new result counts
    for how in ('crash', 'error', 'junk'): e, v, _, _ = check(structured=how); assert loads == [['text'], ['structured'], ['tools', 'controls']] and e['state'] == 'READY' and v['can'] == dict(text=True, structured=None, tools=True, controls=True) and 'Not tested: answers as data (JSON).' in v['text'], v   # no verdict is no result
    e, v, runs, _ = check('vision', warns=True); assert e['state'] == 'READY' and all(v['can'].values()) and len(v['can']) == 5 and loads == [['text', 'picture'], ['structured', 'tools', 'controls']], (e, v, loads)   # a line that is no result, such as a warning of the library, is passed over
    # Too little memory now: nothing is loaded, nothing counts as failed, and what the model proved before still holds
    asked = []
    def short(*a): asked.append(a); raise RuntimeError('B needs more.')
    check(); app['admit'] = short; before = P('runs.jsonl').read_text(); app['smoke']('a__B@' + 'c' * 12); e = hub.registry()['a__B@' + 'c' * 12]; assert P('runs.jsonl').read_text() == before
    assert e['state'] == 'READY' and not e.get('error') and hub.TESTED['look']('a__B@' + 'c' * 12, e)['state'] == 'passed' and sent[-1]['message'] == 'B needs more.' and 'B' in asked[0][0] and asked[0][1] > 0 and hub.active()['key'].startswith('a__B')
    hub.update('a__B@' + 'c' * 12, state='INSTALLED'); app['smoke']('a__B@' + 'c' * 12); e = hub.registry()['a__B@' + 'c' * 12]; assert (e['state'], e['error']) == ('INSTALLED', 'B needs more.'); app['admit'] = lambda *a: None
    e, v, runs, _ = check(text=False); assert runs == ['text'] and e['state'] == 'FAILED' and e['error'] == 'It pretended.'
    e, v, _, _ = check(tools='crash'); assert loads == [['text'], ['structured', 'tools'], ['tools'], ['controls']] and v['can'] == dict(text=True, structured=True, tools=None, controls=True)   # what was finished before a crash stays
    e, v, _, _ = check(structured='other'); assert v['can'] == dict(text=True, structured=None, tools=True, controls=True) and loads == [['text'], ['structured'], ['tools', 'controls']]   # a result for another test than the one that ran is not believed
    e, v, _, _ = check(text='error'); assert loads == [['text']] and e['state'] == 'FAILED' and e['error'] == 'x' and v['state'] == 'failed', (e, v)   # a model that cannot be loaded
    e, v, _, _ = check(text='crash'); assert loads == [['text']] and e['state'] == 'FAILED' and 'stopped unexpectedly' in e['error'] and v['state'] == 'untested', (e, v)
    e, v, _, _ = check(text='broke'); assert loads == [['text']] and (e['state'], e['error']) == ('FAILED', 'The engine stopped. This Mac may be short of memory.') and v['state'] == 'untested', (e, v)   # the reason is said, and it counts as no result
    e, v, _, _ = check(tools='broke'); assert e['state'] == 'READY' and loads == [['text'], ['structured', 'tools'], ['tools'], ['controls']] and v['can'] == dict(text=True, structured=True, tools=None, controls=True), (loads, v)
    print('ok   two loadings for all tests; each test has a result of its own, a crash gives none and spoils no other; one that fails takes away that ability only')

    e, v, runs, now = check('vision'); assert loads == [['text', 'picture'], ['structured', 'tools', 'controls']] and e['kind'] == now['kind'] == 'vision' and not e.get('blind') and all(v['can'].values()) and len(v['can']) == 5
    e, v, runs, now = check('vision', picture=False); assert e['state'] == 'READY' and e['kind'] == now['kind'] == 'text' and e['blind'] is now['blind'] is True and 'Pictures are switched off' in e['unpaired'] and v['can'] == dict(text=True, picture=False, structured=True, tools=True, controls=True) and v['state'] == 'passed', (e, v)
    e, v, _, now = again(kind='vision'); assert now['kind'] == 'vision' and not now['blind'] and not e['unpaired'] and v['can']['picture'] is True   # passed later: pictures are back
    e, v, _, now = check('vision', picture='crash'); assert loads == [['text', 'picture'], ['picture'], ['structured', 'tools', 'controls']] and now['blind'] is True and v['can']['picture'] is None and v['can']['text'] is True   # not proven is not offered either
    e, v, runs, now = check(gguf=True); assert runs == ['text', 'picture', 'structured', 'tools', 'controls'] and e['kind'] == now['kind'] == 'vision' and all(v['can'].values())
    e, v, runs, now = check(gguf=True, picture=False); assert runs == ['text', 'picture', 'text', 'structured', 'tools', 'controls'] and e['kind'] == now['kind'] == 'text' and e['mmproj'] is now['mmproj'] is None and 'It pretended.' in e['unpaired'] and v['can'] == dict(text=True, structured=True, tools=True, controls=True)
    # A picture part that was left out is kept in mind: the next test that somebody asks for tries it again. One that runs already is not touched
    KEY = 'a__B@' + 'c' * 12; whole = dict(mmproj='eye.gguf', size=14, kind='vision', unpaired=None, spare=None)
    for how in (dict(picture='broke'), dict(picture='crash'), dict(picture=False), dict(large=True)):
        e, v, _, now = check(gguf=True, **how); assert (e['state'], e['kind'], e['mmproj'], e['size'], now['mmproj'], e['spare']) == ('READY', 'text', None, 9, None, dict(name='eye.gguf', size=5)) and v['can']['text'] is True, (how, e)
        assert v['can'].get('picture') is None and all(r['ok'] or how == dict(picture=False) for r in json.loads(P('models/tested.json').read_text())['rows']), how   # nothing counts as failed that was not really tested
        app['checking'][KEY] = [None, '']; app['smoke'](KEY, True); app['checking'].clear(); assert hub.registry()[KEY] == e
        app['smoke'](KEY); assert hub.registry()[KEY]['mmproj'] is None   # nobody asked
        P('how.json').write_text(json.dumps(dict(kind='text'))); app['smoke'](KEY, True); e = hub.registry()[KEY]; assert {k: e.get(k) for k in whole} == whole and json.loads(P('active-model.json').read_text())['mmproj'] == 'eye.gguf' and hub.TESTED['look'](KEY, e)['can']['picture'] is True, (how, e)
    check(gguf=True, picture='broke'); P('models', KEY, 'eye.gguf').unlink(); app['smoke'](KEY, True); e = hub.registry()[KEY]; assert e['mmproj'] is None and e['state'] == 'READY'   # it is gone from the disk
    print('ok   pictures are on only after their own test, for MLX and for GGUF; without it the model goes on with text')
    # A GGUF engine reserves its whole window when it starts. If that much is not free now, the tests take a shorter one that holds each of them, as an answer does
    pages = os.sysconf; os.sysconf = lambda n: 48 * 2**30 // pages('SC_PAGE_SIZE') if n == 'SC_PHYS_PAGES' else pages(n); check(gguf=True); hub.update(KEY, context=40960, kv=2**18); hub.set_active(KEY); need = lambda n: hub.ENGINE['need'](dict(hub._record(KEY, hub.registry()[KEY]), context=n), 4096, True)[1]
    assert need(40960) - need(8192) > 5
    for free, context in ((need(40960) + .1, 40960), (need(40960) - .1, 8192), (need(8192) - .1, None)):
        app.update(enough=lambda gb: gb <= free, admit=lambda label, gb: None if gb <= free else short(label, gb)); P('models/tested.json').write_text('{"rows": []}'); hub.update(KEY, state='INSTALLED'); P('runs.jsonl').write_text(''); app['smoke'](KEY); e = hub.registry()[KEY]; runs = [json.loads(l)[2]['context'] for l in P('runs.jsonl').read_text().splitlines()]
        assert (e['state'], e['context'], set(runs)) == (('READY', 40960, {context}) if context else ('INSTALLED', 40960, set())) and (not context or all(hub.TESTED['look'](KEY, e)['can'].values())), (free, e['state'], e.get('error'), runs)
    os.sysconf = pages; app.update(enough=lambda gb: True, admit=lambda *a: None)
    print('ok   the tests of a GGUF model need no more memory than an answer')

    # The worker: a picture model that failed is loaded as before, and refuses pictures instead of leaving them out
    sys.path.insert(0, str(here)); import mlxengine; m = mlxengine.Model('m', types.SimpleNamespace(tokenizer='tok'), True, False); assert m.vision and not m.sees and m.tokenizer == 'tok'
    with contextlib.suppress(ValueError): list(m.stream([dict(role='user', content='x')], 9, images=['p'])); raise SystemExit('a picture was sent to a model that failed the picture test')
    os.chdir(here)
# The coding agent needs tools: a model that failed that test gets no task, one that was never tested still does
# The app itself, on the way to a task: nothing starts without a passed tool test, and the reason is said
class Stop(Exception): pass
began = []; now = {}; fn = {}; exec(compile(ast.Module([n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'agentask'], []), 'studio.py', 'exec'), dict(folders=runpy.run_path(str(here / 'folder.py')), dictating=None,
    job=None, talk=None, measuring={}, MEASURES='busy', Problem=Stop, agents=runpy.run_path(str(here / 'agent.py')), dev=types.SimpleNamespace(unsaved=0), far={}, agent=types.SimpleNamespace(start=lambda *a: began.append(a[1])), os=os, folderscope=lambda: '',
    routes=types.SimpleNamespace(tried=set(), env=lambda route: {}, decide=lambda room, task, app, **k: dict(model=app or None, source='app', why='', key='k', name='K', fit=None)),
    hub=types.SimpleNamespace(active=lambda: now['model'], trouble=lambda: 'No AI model is chosen.', TESTED=dict(look=lambda key, m: dict(can=dict(tools=now['tools']))))), fn)
def start(model, tools):
    now.update(model=model, tools=tools); began.clear()
    try: fn['agentask'](dict(op='start', args=dict(task='x', mode='Agent')))
    except Stop as e: assert not began; return str(e)
    assert began == ['Agent']; return ''
for runtime, kind in (('llama', 'text'), ('bundled', 'text'), ('bundled', 'vision')):
    m = dict(runtime=runtime, kind=kind, key='k'); assert 'failed the tool test' in start(m, False) and 'not been tested' in start(m, None) and start(m, True) == '', m
assert 'runs itself' in start(dict(runtime='ollama', kind='text', key='k'), True) and start(None, None) == 'No AI model is chosen.' and start(dict(runtime='omlx'), None) == ''
assert 'a.get(\'kind\')==\'vision\' or bool(a.get(\'blind\')),False if a.get(\'blind\') else None' in P('qwen.py').read_text()
print('PASS what a model can do')
