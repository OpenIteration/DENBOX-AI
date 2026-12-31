"""Compute beside Send (compute.py, compute.js): only what an engine really takes is offered, nobody's words become an option of a program, without a setting the engine
starts as before, a setting for one answer goes along once and never into another chat, and what the engine says it took stands apart from what was asked for.
The app and the page are the real ones with made-up models; the packaged llama.cpp runs with a tiny model made here, on the processor only. Nothing of macOS is changed."""
import ast, json, os, pathlib, runpy, subprocess, sys, tempfile, types
here = pathlib.Path(__file__).resolve().parents[1]; sys.dont_write_bytecode = True; sys.path.insert(0, str(here)); os.chdir(here)
C = types.SimpleNamespace(**runpy.run_path('compute.py')); G = C.offers.__globals__
def refused(f, *a, **k):
    try: f(*a, **k)
    except C.Refused as e: return str(e)
    raise SystemExit('not refused: %r %r' % (a, k))
STEPS = [dict(tokens=4096, gb=4.0), dict(tokens=8192, gb=5.0), dict(tokens=0, gb=6.0)]; ALL = frozenset(C.FLAGS.values())
gguf = lambda **k: C.offers(dict(runtime='llama', path='x', file='x'), STEPS, **{**dict(known=ALL, most=8, count=33), **k}); by = lambda offer: {o['id']: o for o in offer}

# 1. What is offered is what the engine has. A missing option, an unknown maximum and another program are said, not drawn as a control
o = by(gguf()); assert not any(x['why'] for x in o.values()) and o['context']['values'] == [4096, 8192] and (o['threads']['least'], o['threads']['most'], o['gpu_layers']['least'], o['gpu_layers']['most']) == (1, 8, 0, 33), o
assert '--gpu-layers' in by(gguf(known=ALL - {'--gpu-layers'}))['gpu_layers']['why'] and 'does not say how many layers' in by(gguf(count=0))['gpu_layers']['why'] and by(gguf(most=0))['threads']['why']
m = by(C.offers(dict(runtime='bundled'), STEPS)); assert not m['context']['why'] and not m['answer']['why'] and all('MLX has no such option' in m[f]['why'] for f in C.FLAGS)
for engine in ('ollama', 'lmstudio', 'cloud'): assert all(x['why'] and not x.get('values') for x in C.offers(dict(runtime=engine), []))
assert all(x['why'] for x in C.offers(None, [])) and 'same memory' in by(C.offers(dict(runtime='bundled'), STEPS[-1:]))['context']['why']
assert all(set(x) >= {'id', 'unit', 'auto', 'why', 'when', 'evidence'} for x in o.values())
# 2. Only whole numbers in bounds, by name
offer = gguf()
for bad in (True, False, 3.0, 2.5, -1, 0, 9, '4', None, [4], '4 --host 0.0.0.0'): refused(C.check, 'threads', bad, offer)
assert C.check('threads', 8, offer) == 8 and C.check('gpu_layers', 0, offer) == 0 and '4,096, 8,192' in refused(C.check, 'context', 5000, offer) and refused(C.check, '--host', 1, offer)
for bad in ({'threads': True}, {'threads': 4.0}, {'host': 1}, {'threads': '4'}, [1], 'x', {'threads': -1}, {'threads': 2 ** 40}): refused(C.shaped, bad)
assert C.options('') == C.options(None) == [] and C.options('{"threads":1,"gpu_layers":0}') == ['--threads', '1', '--gpu-layers', '0']
for bad in ('{"threads":true}', '{"threads":1.0}', '{"threads":0}', '{"threads":100000}', '{"--host":1}', '{"threads":"1 --host 0.0.0.0"}', '[1]', 'x', '{"gpu_layers":-1}'): refused(C.options, bad)
# 3. This answer, this chat, this model, the app. One that does not fit gives way to the next and is named
use, left = C.resolve(offer, dict(threads=2), dict(threads=3, context=8192), dict(threads=4, gpu_layers=10, answer=512)); assert {f: (u['value'], u['scope']) for f, u in use.items()} == dict(context=(8192, 'chat'), answer=(512, 'model'), threads=(2, 'answer'), gpu_layers=(10, 'model')) and not left
use, left = C.resolve(C.offers(dict(runtime='bundled'), STEPS), None, dict(threads=3), dict(context=4096)); assert list(use) == ['context'] and left[0][:2] == ('threads', 'chat') and 'MLX' in left[0][2]
assert C.resolve(offer) == ({}, []) and C.environment({}) == {} and C.environment(C.resolve(offer, dict(context=4096))[0]) == {'HARBOR_COMPUTE': '1'}
assert C.environment(C.resolve(offer, dict(threads=2, gpu_layers=5, answer=1024))[0]) == {'HARBOR_COMPUTE': '1', 'HARBOR_ANSWER': '1024', 'HARBOR_LLAMA': '{"gpu_layers": 5, "threads": 2}'}
# 4. Asked for, taken and measured stand apart; what the engine did not say is not there
r = C.receipt(C.resolve(offer, dict(threads=2, gpu_layers=5))[0], [('context', 'chat', 'why')], dict(name='x'), dict(took=dict(threads=2, context=4096, other=1, gpu_layers='5'), of=33)); assert r['took'] == dict(context=4096, threads=2) and r['of'] == 33 and r['asked']['gpu_layers'] == dict(value=5, scope='answer') and r['left'][0]['field'] == 'context'
assert C.receipt({}, [], {}, None)['took'] == {} and C.receipt({}, [], {}, 'x')['of'] is None
# 5. What is kept: a chat by its number, a model by its edition; damage counts as nothing; an erased chat leaves nothing
with tempfile.TemporaryDirectory() as t:
    P = C.Profiles(pathlib.Path(t) / 'lab/compute.json'); assert P.get('chat', 1) == {}; P.set('chat', 1, dict(threads=2)); P.set('chat', 2, dict(threads=3)); P.set('model', 'a', dict(answer=512), 'r1')
    assert P.get('chat', 1) == dict(threads=2) and P.get('model', 'a', 'r1') == dict(answer=512) and P.get('model', 'a', 'r2') == {} and P.file.parent.stat().st_mode & 0o77 == 0
    before = P.file.read_bytes(); refused(P.set, 'chat', 1, dict(threads=True)); refused(P.set, 'app', 1, {}); refused(P.set, 'answer', 1, dict(threads=1)); assert P.file.read_bytes() == before
    P.forget([1]); assert P.get('chat', 1) == {} and P.get('chat', 2) == dict(threads=3); P._write, was = (lambda v: (_ for _ in ()).throw(OSError(28, 'full'))), P._write; P.forget([5], only=True); P._write = was; P.forget([5], only=True); assert P.get('chat', 2) == {} and P.get('model', 'a', 'r1')
    P.set('model', 'a', {}, 'r1'); assert P.get('model', 'a', 'r1') == {}; P.file.write_text('{"v":99,"chat":{"1":{"set":{"threads":2}}},"model":{}}'); assert P.get('chat', 1) == {}; P.file.write_text('broken'); assert P.get('chat', 1) == {}
print('ok   only what an engine takes, only whole numbers in bounds, in the right order')

# 6. The start of the real engine, word for word
import llamacpp
class Seen(Exception): pass
def start(**env):
    got = []
    class Guard:
        returncode = 0
        def __init__(self, *a, **k): self.stdin = types.SimpleNamespace(write=lambda s: got.append(json.loads(s)), flush=lambda: None, close=lambda: None); self.stdout = types.SimpleNamespace(readline=lambda: ''); self.poll = lambda: 0
    was = llamacpp.subprocess; llamacpp.subprocess = types.SimpleNamespace(**{**vars(subprocess), 'Popen': Guard}); old = dict(os.environ); os.environ.update(env)
    try: llamacpp.Model(dict(path='.', file='m.gguf', size=4, context=4096, kv=8))
    except (llamacpp.EngineError, C.Refused, ValueError) as e: got.append(str(e))
    finally: llamacpp.subprocess = was; os.environ.clear(); os.environ.update(old)
    return got
real = here / 'build/runtime/llama'; home = tempfile.TemporaryDirectory(); os.chdir(home.name)
pathlib.Path('m.gguf').write_bytes(b'GGUF'); os.makedirs('denbox-runtime/llama'); pathlib.Path('denbox-runtime/llama/llama-server').write_text('')
plain = start()[0]['command']; server = str(pathlib.Path('denbox-runtime/llama/llama-server').resolve())
assert plain == [server, '--model', 'm.gguf', '--host', '127.0.0.1', '--port', '0', '--ctx-size', '4096', '--parallel', '1', '--cache-ram', '0', '--no-ui', '--no-slots', '--offline', '--no-warmup', '--cors-origins', 'localhost', '--no-cors-credentials', '--log-colors', 'off', '--log-verbosity', '3'], plain
assert start(HARBOR_LLAMA='')[0]['command'] == plain and start(HARBOR_LLAMA='{"threads":1,"prompt_threads":1,"gpu_layers":7}')[0]['command'] == plain[:-1] + ['4', '--threads', '1', '--threads-batch', '1', '--gpu-layers', '7'] and start(HARBOR_CONTEXT='2048')[0]['command'][9] == '--parallel'
assert len(start(HARBOR_LLAMA='{"threads":"1 --host 0.0.0.0"}')) == 1   # refused before anything was started: only the sentence came
print('ok   without a setting the engine starts as before, word for word; with one, only those three options are added')

# 7. The packaged build itself: its options, and what it says it took
if (real / 'llama-server').exists():
    assert C.flags(real / 'llama-server') == ALL; count = []; was = G['subprocess']; G['subprocess'] = types.SimpleNamespace(run=lambda *a, **k: count.append(1)); assert C.flags(real / 'llama-server') == ALL and not count; G['subprocess'] = was   # asked once for a build
    src = (here / 'tests/test_llama.py').read_text(); space = dict(__name__='made'); os.chdir(here); pathlib.Path  # the model of that test
    os.chdir(home.name); import shutil; shutil.rmtree('denbox-runtime/llama'); pathlib.Path('denbox-runtime/llama').symlink_to(real)
    head = src[src.index('s = lambda x'):src.index('T = tempfile.')]; exec('import array, os, pathlib, struct\nimport llamacpp\nP = pathlib.Path\n' + head, space)
    kept = llamacpp.OPTIONS; llamacpp.OPTIONS = kept[:0] + ('--device', 'none') + kept; os.environ['HARBOR_LLAMA'] = '{"threads":2,"prompt_threads":3}'
    m = space['started']({':': 'H', 'H': 'e', 'e': 'y', 'y': '<|end|>'})
    try: took, of = m.took(); text = ''.join(c.text for c in m.stream([dict(role='user', content='Hi')], 9)); assert text == 'Hey' and took['threads'] == 2 and took['prompt_threads'] == 3 and took['context'] == 4096, (text, took, of); print('ok   the packaged engine itself reports', took, of)
    finally: m.close(); del os.environ['HARBOR_LLAMA']; llamacpp.OPTIONS = kept
    entry = dict(path='.', file='m.gguf'); assert C.layers(entry) == 2 and C.layers(dict(path='.', file='none.gguf')) is None
else: print('note no engine in build/runtime, so its options were not read')
os.chdir(here)

# 8. The app and the page: once, in its chat, with the message it was made for
sys.path.insert(0, str(here / '.engineering/tests/composer')); src = (here / 'tests/test_routing.py').read_text(); space = dict(__name__='made', __file__=str(here / 'tests/test_routing.py')); exec(compile(src[:src.index("@case('without")], str(here / 'tests/test_routing.py'), 'exec'), space)
SRC = ast.parse((here / 'release.py').read_text()); GG = lambda k: dict(key=k, repo='org/' + k, runtime='llama', path='m', file=k + '.gguf', kind='text', state='READY', commit='1' * 40, size=5)
d = space['Desk'](GG('Gamma'))
try:
    g = d.g; g['compute'].offers.__globals__.update(flags=lambda: ALL, cores=lambda: 8, layers=lambda e: 33); g['lengths'] = lambda model, pictures=0: STEPS; g['hub'].ENGINE['need'] = lambda *a: ('Gamma', 5.0)
    for n in SRC.body:
        if isinstance(n, ast.FunctionDef) and n.name in ('edition', 'computed'): exec(compile(ast.Module(body=[n], type_ignores=[]), 'release.py', 'exec'), g)
    told = lambda: {k: v for k, v in d.jobs[-1].env.items() if k in ('HARBOR_COMPUTE', 'HARBOR_LLAMA', 'HARBOR_ANSWER', 'HARBOR_CONTEXT')}; once = lambda v: d.js('computeOnce.set(current,%s);computeChip();1' % json.dumps(v)); chat = d.store.current
    stats = lambda: json.loads(d.store.db.execute('select stats from turns where id=?', (d.row(),)).fetchone()[0] or '{}')
    d.load(); assert d.say() and told() == {} and not g['computing'], told()                         # nobody set anything: as before
    once(dict(threads=4, context=4096)); d.app.type('Half a thought'); d.do(action='new', project='', temp=False); assert d.store.current != chat and d.say('Elsewhere') and told() == {}, 'a setting went into another chat'
    d.do(action='select', id=chat); assert d.js('computeOnce.has(current)') and d.say() and told() == {'HARBOR_COMPUTE': '1', 'HARBOR_CONTEXT': '4096', 'HARBOR_LLAMA': '{"threads": 4}', **({'HARBOR_DEPTH': 'Quick'} if 0 else {})}, told()
    turn = d.row(); assert turn in g['computing'] and g['computing'][turn][2]['key'] == 'Gamma'   # and finish() of the app sets it beside the answer, with what the worker reported and without what it did not
    space_ = dict(g, job=1, lookups={}, noteover=lambda *a: None, perf=types.SimpleNamespace(remember=lambda *a: None), sweep=lambda: None, stopped=set(), breaker=types.SimpleNamespace(worked=lambda: None), warm=None, talkanswer=lambda *a: None, companion=lambda *a: None, answered_by={turn: ('Gamma', 'Gamma')})
    exec(compile(ast.Module(body=[n for n in SRC.body if isinstance(n, ast.FunctionDef) and n.name == 'finish'], type_ignores=[]), 'release.py', 'exec'), space_); space_['finish'](1, turn, dict(answer='An answer.', stats=dict(tokens=3, speed=9.5, read=5, cut=False, took=dict(threads=4, context=4096), of=None)))
    s = stats(); assert s['compute']['asked']['threads'] == dict(value=4, scope='answer') and s['compute']['took'] == dict(threads=4, context=4096) and 'took' not in s and 'of' not in s and s['tokens'] == 3 and turn not in g['computing'], s
    d.load(); assert d.js("computeSaid(JSON.parse(rows.at(-1)[8])).join('|')") == 'conversation: asked for 4,096, the engine took 4,096|threads for writing: asked for 4, the engine took 4|memory: not measured'
    assert not d.js('computeOnce.size') and d.say() and told() == {}, 'used twice'
    # refused aloud, and it stays with the message that comes back
    once(dict(threads=99)); n = len(d.jobs); assert not d.say('Too many threads') and len(d.jobs) == n and 'can be 1 to 8' in d.notices() and d.js('q.value') == 'Too many threads' and d.js("computeOnce.get(current).threads") == 99
    for bad in (dict(threads=True), dict(threads='4 --host 0.0.0.0'), dict(host=1), [1], 'x'): d.do(action='ask', q='Hi', room=d.store.current, files=[], compute=bad); assert len(d.jobs) == n, bad
    d.js("computeOnce.clear();q.value='';1"); d.notices()
    # chat and model, and the order between them
    P = g['profiles']; P.set('chat', chat, dict(threads=3)); P.set('model', 'Gamma', dict(threads=5, answer=512), '1' * 40); assert d.say() and told()['HARBOR_LLAMA'] == '{"threads": 3}' and told()['HARBOR_ANSWER'] == '512'
    once(dict(threads=1)); assert d.say() and told()['HARBOR_LLAMA'] == '{"threads": 1}'; assert d.retry() and told()['HARBOR_LLAMA'] == '{"threads": 3}'   # asked again: as the chat has it now, not as that once
    P.set('model', 'Gamma', dict(answer=512), 'another edition'); assert d.say() and 'HARBOR_ANSWER' not in told()
    # legal cases and live voice keep their own lengths
    d.project('Case: Alder'); d.g['caseenv'] = lambda extra={}: {**extra, 'HARBOR_CASE': 'Alder'}; assert d.say() and told() == {}; d.g['caseenv'] = lambda extra={}: dict(extra); d.project(''); d.do(action='ask', q='Hi', room=d.store.current, files=[], style='Spoken'); assert told() == {}; d.b.answer('x'); d.app.pump()
    # a message that waits takes its setting with it, and gives it back when it is called off
    d.app.type('First'); d.app.send(); once(dict(threads=2)); d.app.type('Second'); d.js('queueMessage()'); assert not d.js('computeOnce.size') and d.js('queued.send.compute.threads') == 2; d.js('unqueue()'); assert d.js('computeOnce.get(current).threads') == 2
    d.js("computeOnce.clear();q.value='';1"); d.b.answer('done'); d.app.pump()
    # erased with its chat
    assert P.get('chat', chat); d.store.purge([chat]); assert not P.get('chat', chat)
    assert not d.b.harness_faults(), d.b.errors
finally: d.close()
print('ok   one answer, one chat: used once, refused aloud, given back, and never in another chat')
print('PASS Compute')
