"""Two models measured the same way (bench.py): the same question and limits, taking turns, the first answer after loading apart from the
following ones, one after the other if both do not fit, and every disturbed run marked. Stand-ins for the engine and for the readings of
this Mac; no model is loaded. The records follow the rules both apps share (shared/perf)."""
import copy, json, os, pathlib, runpy, shutil, sys, tempfile, threading, time
sys.dont_write_bytecode = True; here = pathlib.Path.cwd(); P = pathlib.Path; GB = 2**30
ENGINE = '''import json, os, pathlib, time
class Clock:   # made up: it goes on only by what the stand-in says it took, so that a busy Mac changes no result. The app sends at 1000 (below), and a process needs a quarter of a second to start
    more = 0.0
    def __call__(self): return 1000.25 + self.more
clock = Clock(); time.monotonic = clock; log = lambda *a: open('engine.log', 'a').write(json.dumps([*a]) + '\\n')
class Step:
    cut = False; thought = False; cached = 0
    def __init__(self, text, count, prompt): self.text, self.count, self.generation_tps, self.prompt_tokens = text, count, 1.0, prompt
class Model:
    def __init__(self, entry, measure=False):
        assert measure; self.e = entry; self.n = 0; other = [p.name for p in pathlib.Path('.').glob('loaded-*')]
        if entry.get('alone') and other and sum(l.startswith('["load", "' + entry['name']) for l in open('engine.log')) >= entry['alone'] - 1: raise ValueError('There is not enough free memory for this model.')
        if entry.get('broken'): raise ValueError('It cannot be loaded.')
        self.mark = pathlib.Path('loaded-' + entry['name']); self.mark.touch(); log('load', entry['name'], other); clock.more += entry.get('load', 4)
        self.pid = os.getpid(); self.context = entry.get('gets') or int(os.environ['HARBOR_CONTEXT']); self.layers = entry.get('layers', [29, 29])
    def stream(self, messages, limit, temperature, think):
        self.n += 1; e = self.e; log('ask', e['name'], messages, limit, temperature, think, self.n)
        if e.get('warns'): print('[WARNING] Generating with a model that requires 14971 MB.\\n7', flush=True)
        if e.get('crash') == self.n: os._exit(9)
        if e.get('hang'): time.sleep(60)
        clock.more += 1.0; made = 0
        for i in range(e.get('thinks', 0)): made += 1; clock.more += .01; s = Step('', made, 28); s.thought = True; yield s
        for i in range(e.get('words', 300)): made += 1; clock.more += 1 / e.get('speed', 100); yield Step('light ', made, 28)
        s = Step('', made + 1, 28); s.cached = e.get('cached', 0) if self.n > 1 else 0; s.cut = made >= limit; yield s
    def close(self): self.mark.unlink(missing_ok=True); log('close', self.e['name'])
def footprint(pid): return 2 * 10**9
'''
CALM = dict(cpu=3, gpu=1, pressure='normal', swap=0.0, heat=0, low=False, plugged=True, battery=90)
MAC = dict(app=dict(platform='mac', version='0.0.1', commit=None, changed=True, build='development'), machine=dict(model='Mac1,1', processor='Chip', cores=10, memory=dict(value=48.0, unit='GiB'), gpu=None, gpu_memory=None, driver=None),
           os=dict(name='macOS', version='27.3', build='1A1'), app_mode='Balanced')

with tempfile.TemporaryDirectory(prefix='bench-') as t:
    t = str(P(t).resolve()); shutil.copy(here / 'bench.py', t); shutil.copy(here / 'health.py', t); shutil.copytree(here / 'shared', P(t, 'shared')); P(t, 'llamacpp.py').write_text(ENGINE); os.chdir(t); B = runpy.run_path('bench.py'); B['measure'].__globals__['time'] = type('Still', (), dict(monotonic=staticmethod(lambda: 1000.0), __getattr__=lambda s, n: getattr(time, n)))(); C = runpy.run_path('shared/perf/check.py')

    def model(name, need=5 * GB, **how):
        folder = P('files', name); folder.mkdir(parents=True, exist_ok=True); (folder / (name + '.gguf')).write_bytes(name.encode() * 9)
        return dict(key='k:' + name, name=name, repository=None, revision=None, format='gguf', quantization='Q8_0', files=[folder / (name + '.gguf')], version='llama.cpp 1.2.0 (b13368), more', runtime='llama.cpp', need=need, entry=dict(runtime='llama', name=name, size=len(name) * 9, **how))
    shown = lambda v: B['view'](v)
    def run(a, b, readings=None, rounds=6, room=38 * GB, free=30 * GB, **more):
        P('engine.log').unlink(missing_ok=True); told = []; seen = [0]
        def sample():
            seen[0] += 1; return dict(CALM, **(readings or {}).get(seen[0], {}))
        v = B['measure']([a, b], MAC, rounds=rounds, room=room, free=free, sample=sample, tell=told.append, python=sys.executable, pause=0, settle=0, patience=0, **more)
        log = [json.loads(l) for l in P('engine.log').read_text().splitlines()]; assert ('crash' in str(a) or not list(P('.').glob('loaded-*'))) and told; [p.unlink() for p in P('.').glob('loaded-*')]
        for r in v['records']: assert C['problems'](r) == [], C['problems'](r)
        # Before round 1 each model is loaded and asked once with the same question, both beside each other if the rounds are like that. It is no run, and the result says so with its times.
        n, m = a['name'], b['name']; beside = log[2][0] == 'load'; assert [l[:2] for l in log[:6]] == ([['load', n], ['ask', n], ['load', m], ['ask', m], ['close', n], ['close', m]] if beside else [['load', n], ['ask', n], ['close', n], ['load', m], ['ask', m], ['close', m]])
        assert (v['mode'] != 'sequential') == beside and log[1][2:6] == log[3 if beside else 4][2:6] and log[2 if beside else 3][2] == (['loaded-' + n] if beside else []); log = log[6:]
        assert [w['load'] >= 4000 for w in v['warmup']] == [True, True] and any('once before the first round' in l and 'does not count' in l and l.count(' s') >= 2 for l in shown(v)['lines'])
        return v, log, shown(v)

    # ---- the same for both: question, limits, turns; first answers apart from following ones
    v, log, page = run(model('Alpha'), model('Beta', speed=50)); asks = [l for l in log if l[0] == 'ask']; question = next(p for p in C['load']('prompts.json')['prompts'] if p['id'] == 'short')
    assert len(asks) == 24 and len({json.dumps(l[2:6]) for l in asks}) == 1 and asks[0][2:6] == [[dict(role='user', content=question['text'])], 1024, 0.0, False]
    a, b = v['records']; assert a['prompt'] == b['prompt'] == dict(id='short', sha256=question['sha256'], tokens=28) and a['settings'] == b['settings'] == dict(context_tokens=8192, answer_limit_tokens=1024, temperature=0, reasoning=False) and v['same'] is True
    assert [l[1] for l in asks][:8] == ['Alpha', 'Beta', 'Alpha', 'Beta', 'Beta', 'Alpha', 'Beta', 'Alpha'] and v['began'] == [0, 1] * 3   # the one that begins changes with every round
    for r in v['records']:
        assert [x['kind'] for x in r['runs']] == ['warm', 'kept'] * 6 and {s['kind']: s['runs'] for s in r['summary']} == dict(warm=6, kept=6) and all(x['read_before'] and not x['why'] for x in r['runs'])
        assert all(x['ms']['load'] >= 4000 and x['ms']['first_text'] >= 5000 for x in r['runs'][::2]) and all(x['ms']['load'] == 0 and 1000 <= x['ms']['first_text'] < 1500 for x in r['runs'][1::2])
        assert r['verdict']['why'] == ['incomplete', 'changed_app'] and r['model']['files'][0]['sha256'] and r['runtime'] == dict(name='llama.cpp', version='llama.cpp 1.2.0 (b13368)', backend='metal', layers_on_gpu='all')
    assert abs(a['summary'][1]['write_tokens_per_s']['median'] - 100) < 3 and abs(b['summary'][1]['write_tokens_per_s']['median'] - 50) < 2
    assert v['comparable'] == dict(ok=True, why=[]) and v['memory'] == [dict(process=2 * 10**9, file=45), dict(process=2 * 10**9, file=36)]   # the engine's own memory and the model file it maps
    print('ok   both get the same question and limits, take turns in beginning, and the first answer after loading is counted apart')

    # ---- together in memory, or one after the other; the result says which and why
    loads = [l[1:] for l in log if l[0] == 'load']; assert v['mode'] == 'together' and loads[0] == ['Alpha', []] and loads[1] == ['Beta', ['loaded-Alpha']] and 'together' in ' '.join(page['lines'])
    for need, room, free, said in ((20 * GB, 38 * GB, 60 * GB, 'they need about 40.0 GB together, and DENBOX plans with 38.0 GB'), (10 * GB, 38 * GB, 15 * GB, 'they need about 20.0 GB together, and 15.0 GB are free now'), (None, 38 * GB, 60 * GB, 'is not known')):
        v, log, page = run(model('Alpha', need), model('Beta', need), rounds=2, room=room, free=free); assert v['mode'] == 'sequential' and all(not l[2] for l in log if l[0] == 'load') and said in v['mode_why'] and any('One after the other' in l and said in l for l in page['lines']), page['lines']
        assert [l[1] for l in log if l[0] == 'ask'] == ['Alpha', 'Alpha', 'Beta', 'Beta', 'Beta', 'Beta', 'Alpha', 'Alpha']
    # The part of macOS is kept from both together, not from each: two of 6 GB fit where macOS keeps its part besides them, and not where only one does
    M = runpy.run_path(str(here / 'models.py')); size = [0]; M['room'].__globals__['memory_gb'] = lambda: size[0]; six = [model('Alpha', 6 * GB), model('Beta', 6 * GB)]
    for total, both in ((14, False), (16, True), (24, True), (48, True)): size[0] = total; assert (B['together'](six, M['room'](), 99 * GB) == '') == both and (12 * GB <= M['room']()) == both, total
    size[0] = 14; assert 'they need about 12.0 GB together, and DENBOX plans with 10.0 GB' == B['together'](six, M['room'](1 << 30), 99 * GB)   # a raised limit still leaves macOS 4 GB
    # Not known counts as large (25 GB), alone too, and is never loaded beside another one, however much there is
    odd = dict(model('Alpha', 25 * GB), known=False, who='How much memory Alpha takes is not known, so it counts as a large model and'); assert 'Alpha needs is not known' in B['together']([odd, model('Beta')], 100 * GB, 100 * GB)
    for lost in (odd, model('Alpha', None)):
        try: B['together']([lost, model('Beta')], 19 * GB, 99 * GB); raise SystemExit('an unknown need was let through')
        except B['BenchError'] as e: assert '25.0 GB' in str(e)
    # The safety limit before an answer is asked before every load, for the second model too while the first is in memory
    asked = []
    def admit(who, gb): asked.append((who, gb, sorted(p.name for p in P('.').glob('loaded-*'))))
    run(model('Alpha', 3 * GB), model('Beta', 4 * GB), rounds=2, admit=admit); assert asked == [('Alpha', 3.0, []), ('Beta', 4.0, ['loaded-Alpha'])] * 2 + [('Beta', 4.0, []), ('Alpha', 3.0, ['loaded-Beta'])], asked
    def short(who, gb):
        if list(P('.').glob('loaded-*')): raise RuntimeError(who + ' needs about 5.0 GB of free memory, and 2.0 GB is free now.')
    v = run(model('Alpha'), model('Beta'), rounds=2, admit=short)[0]; assert v['mode'] == 'sequential' and 'could not be loaded beside' in v['mode_why']
    def never(who, gb): raise RuntimeError(who + ' needs about 5.0 GB of memory, and macOS reports that memory is short now.' + ' More.' * 40)
    P('engine.log').unlink(missing_ok=True)
    try: B['measure']([model('Alpha'), model('Beta')], MAC, rounds=1, room=38 * GB, free=30 * GB, sample=lambda: CALM, tell=lambda t: None, python=sys.executable, pause=0, settle=0, patience=0, admit=never); raise SystemExit('loaded under pressure')
    except B['BenchError'] as e: assert str(e).startswith('Alpha needs about') and 'memory is short' in str(e) and not P('engine.log').exists()
    late = []
    def later(who, gb):
        late.append(who)
        if len(late) == 4: raise RuntimeError(who + ' needs more. ' * 30)
    v = run(model('Alpha'), model('Beta'), rounds=2, admit=later)[0]; assert v['mode'] == 'changed' and v['records'][1]['runs'][0]['why'] == ['failed'] and len(v['records'][1]['runs'][0]['error']) == 200
    v, log, page = run(model('Alpha'), model('Beta', alone=1), rounds=2); assert v['mode'] == 'sequential' and 'could not be loaded beside' in v['mode_why'] and not any(r['why'] for x in v['records'] for r in x['runs']) and any('One after the other' in l for l in page['lines'])
    v, log, page = run(model('Alpha'), model('Beta', alone=2), rounds=2); assert v['mode'] == 'changed' and 'could not be loaded beside' in v['mode_why'] and [r['error'] for r in v['records'][1]['runs']].count(None) == 4 and v['records'][1]['runs'][0]['why'] == ['failed'] and not v['records'][0]['runs'][0]['why']
    v, log, page = run(model('Alpha'), model('Beta'), {4: dict(pressure='raised')}, rounds=3); assert v['mode'] == 'changed' and 'memory became short' in v['mode_why'] and [bool(l[2]) for l in log if l[0] == 'load'] == [False, True, False, False, False, False]
    print('ok   if both do not fit together they are measured one after the other, and the result says so and why')

    # ---- a disturbed run is marked and left out of the middle values, never smoothed or repeated in silence
    for n, reading, word, says in ((1, dict(cpu=45), 'other_load', 'another program'), (2, dict(gpu=60), 'other_load', 'another program'), (1, dict(pressure='critical'), 'memory', 'memory'), (2, dict(swap=100.0), 'memory', 'memory'), (2, dict(heat=2), 'heat', 'hot'), (2, dict(plugged=False), 'power', 'power'), (1, dict(cpu=None), 'unmeasured', 'could not be read')):
        v, _, page = run(model('Alpha'), model('Beta'), {n: reading}, rounds=6); r = v['records'][0]; assert r['runs'][0]['why'] == [word] and len(r['runs']) == 12 and r['summary'][0]['runs'] == 5, (word, r['runs'][0])
        assert any('1 of 24' in l for l in page['lines']) and says in page['runs'][0]['marks'].lower(), (page['lines'], page['runs'][0])
    v, _, page = run(model('Alpha', warns=True), model('Beta')); assert v['comparable'] == dict(ok=True, why=[]) and len(page['table']) == 10, page   # a warning of the library is no answer
    v, _, page = run(model('Alpha'), model('Beta'), {i: dict(plugged=False) for i in range(1, 99)}); assert v['comparable'] == dict(ok=False, why=['saving_power']) and not page['table'] and 'battery' in page['verdict']
    v, _, page = run(model('Alpha'), model('Beta'), rounds=2); assert v['comparable'] == dict(ok=False, why=['too_few']) and not page['table'] and 'too few' in page['verdict'] and len(page['runs']) == 8   # a quick look shows its runs and compares nothing
    v, log, page = run(model('Alpha', crash=2), model('Beta'), rounds=2); assert [r['why'] for r in v['records'][0]['runs']] == [[], ['failed']] * 2 and not any(r['why'] for r in v['records'][1]['runs']) and 'stopped' in page['runs'][2]['marks']
    v, _, _ = run(model('Alpha', words=40), model('Beta'), rounds=1); assert v['records'][0]['runs'][0]['why'] == ['short']
    v, _, _ = run(model('Alpha', thinks=50), model('Beta'), rounds=1); x = v['records'][0]['runs'][1]; assert x['tokens'] == dict(reasoning=50, answer=300) and x['ms']['first_text'] - x['ms']['first_token'] >= 480
    print('ok   disturbed, failed and short runs stay in the record with their reason and do not count')

    # ---- what would make the two unequal ends the measurement
    def ends(a, b, says, **more):
        try: run(a, b, rounds=1, **more)
        except B['BenchError'] as e: assert says in str(e), e; assert not list(P('.').glob('loaded-*')); return
        raise AssertionError('went on: ' + says)
    ends(model('Alpha', gets=4096), model('Beta'), 'same limits'); v = run(model('Alpha', context=4096), model('Beta'), rounds=1)[0]; assert [r['settings']['context_tokens'] for r in v['records']] == [4096, 4096]   # the smaller one for both
    ends(model('Alpha', cached=27), model('Beta'), 'kept what it had read'); ends(model('Alpha', broken=True), model('Beta'), 'Alpha: It cannot be loaded.'); ends(model('Alpha', layers=None), model('Beta'), 'did not say'); ends(model('Alpha', 60 * GB), model('Beta'), 'Alpha needs about 60.0 GB')
    stop = threading.Event(); threading.Timer(1.5, stop.set).start(); s = time.time()
    try: B['measure']([model('Alpha', hang=True), model('Beta')], MAC, rounds=2, room=38 * GB, free=30 * GB, sample=lambda: CALM, tell=lambda t: None, python=sys.executable, pause=0, settle=0, patience=0, stop=stop); raise SystemExit('not stopped')
    except B['BenchError'] as e: assert 'Stopped' in str(e) and time.time() - s < 10
    for p in P('.').glob('loaded-*'): p.unlink()
    print('ok   unequal limits, a remembered question and Stop end it; nothing keeps running')

    # ---- a model of the registry in the words of the measurement; only engines that belong to DENBOX AI
    g = dict(runtime='llama', repo='a/Down-GGUF', commit='c' * 40, variant='Q4_K_M', path='x', file='d.gguf', size=7, context=4096, state='READY', kind='text'); m = B['chosen']('k', g, 5.0, 'llama.cpp 1', [P('x/d.gguf')], {})
    assert (m['name'], m['format'], m['quantization'], m['repository'], m['revision'], m['need'], m['runtime'], m['entry']['context']) == ('Down-GGUF · Q4_K_M', 'gguf', 'Q4_K_M', 'a/Down-GGUF', 'c' * 40, 5.0, 'llama.cpp', 4096)
    m = B['chosen']('k', dict(g, repo='local/Qwen3-0.6B-Q8_0', commit=None, variant=None, imported=True, file='Qwen3-0.6B-Q8_0.gguf'), None, None, [], {}); assert (m['quantization'], m['repository'], m['revision'], m['need']) == ('Q8_0', None, None, None)
    m = B['chosen']('k', dict(runtime='bundled', repo='a/b', commit='d' * 40, path='x', kind='text', state='READY'), None, 'mlx 1', [], dict(quantization=dict(bits=4, group_size=64), max_position_embeddings=2048)); assert (m['format'], m['quantization'], m['runtime'], m['entry']['context'], m['need']) == ('mlx', '4-bit', 'MLX', 2048, None)
    assert B['chosen']('k', dict(runtime='bundled', repo='a/b', path='x', state='READY'), None, None, [], dict(torch_dtype='bfloat16'))['quantization'] == 'bfloat16'
    for wrong in (dict(g, runtime='omlx'), dict(g, runtime='cloud'), dict(g, runtime='ollama'), dict(g, state='FAILED'), None):
        try: B['chosen']('k', wrong, None, None, [], {}); raise SystemExit('taken: %s' % wrong)
        except B['BenchError'] as e: assert 'ready' in str(e)
    print('ok   only ready models that DENBOX AI runs itself are measured')

    # ---- the page: what was measured, where and when; no ranking
    v, _, page = run(model('Alpha'), model('Beta', speed=50)); text = ' '.join(page['lines'] + [page['verdict']] + [c for r in page['table'] for c in r])
    for w in ('Chip', '48 GB', 'macOS 27.3', 'llama.cpp 1.2.0 (b13368)', v['at'][:10], '1,024', '8,192', question['text'], '6 rounds', 'says nothing about how good', '28 and 28 tokens'): assert w in text, (w, text)
    assert not any(w in text.lower() for w in ('faster', 'slower', 'better', 'winner', 'best', 'recommend')) and any('6 of 6 runs' in c for r in page['table'] for c in r)
    same = run(model('Alpha'), dict(model('Alpha'), key='other'), rounds=1)[2]; assert same['names'] == ['Alpha (A)', 'Alpha (B)']
    B['keep'](v); B['keep'](v); assert len(B['results']()) == 2 and B['results']()[0]['records'] == v['records']; damaged = copy.deepcopy(v); damaged['records'][0]['runs'].pop(0); B['keep'](damaged); assert len(B['results']()) == 2   # a record that breaks the rules is not shown
    # a result from before a rule was changed: it is judged by the rule of now and not lost
    old = copy.deepcopy(v); old['at'] = '2026-01-01T00:00:00Z'; old['comparable'] = dict(ok=False, why=['unsteady'])
    for r in old['records']: r['verdict'] = dict(r['verdict'], valid=False, why=r['verdict']['why'] + ['unsteady'])
    B['keep'](old); back = B['results']()[0]; assert back['at'] == old['at'] and back['comparable'] == dict(ok=True, why=[]) and B['view'](back)['table'], back['comparable']
    for _ in range(25): B['keep'](v)
    assert len(B['results']()) == 20; P('models/measured.json').write_text('{'); assert B['results']() == []
    P('shared/perf/check.py').rename('kept.py'); fresh = runpy.run_path('bench.py')
    try: fresh['rules'](); raise SystemExit('no rules, no word')
    except fresh['BenchError'] as e: assert 'missing' in str(e) and fresh['results']() == []
    P('kept.py').rename('shared/perf/check.py')
    assert '/Users/' not in json.dumps(v) and t not in json.dumps(v)
    os.chdir(here)
print('PASS bench')
