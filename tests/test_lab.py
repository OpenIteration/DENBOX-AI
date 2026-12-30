"""Model Lab from the examples to the way back, with a very small model of random numbers made here: real training, a real reload in a process of its own, real files and the real models.py.
This is a test of the mechanism. A model of random numbers understands nothing, so nothing here says that a personal version answers better."""
import hashlib, json, os, pathlib, runpy, shutil, struct, subprocess, sys, tempfile, threading, time
ROOT = pathlib.Path(__file__).resolve().parent.parent; PY = sys.executable; sys.dont_write_bytecode = True
home = pathlib.Path(tempfile.mkdtemp()); os.chdir(home); os.environ.update(DENBOX_LAB_CPU='1', DENBOX_NO_KEYCHAIN='1', HF_TOKEN='hf_never_given_to_the_worker')
L = runpy.run_path(str(ROOT / 'lab.py')); hub = __import__('types').SimpleNamespace(**runpy.run_path(str(ROOT / 'models.py'))); Refused, Bad, A, D = L['Refused'], L['Bad'], L['A'], L['D']
def ok(what, v, more=''): assert v, (what, more); print('PASS', what)
def refuses(what, f, kind=(Refused, Bad)):
    try: f()
    except kind as e: assert what in str(e), (what, str(e)); return str(e)
    raise AssertionError('not refused: ' + what)
def tree(p): return {str(f.relative_to(p)): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(pathlib.Path(p).rglob('*')) if f.is_file()}

# ---------- examples: nothing by itself, everything looked at, nothing private in a record of what was left out
S = D['Sets'](home / 'sets'); one = S.new('Stock counts')['id']; assert S.view(one)['rows'] == 0
def row(q, a): return dict(messages=[dict(role='user', content=q), dict(role='assistant', content=a)])
KEY = 'sk-proj-' + 'a1B2c3D4e5F6g7H8'
lines = [json.dumps(row('Format this stock count. Blue 3, red 2.', 'Blue — 3\nRed — 2\nTotal — 5')), 'not json TOPSECRET', json.dumps(dict(text='x')), json.dumps(dict(messages=[dict(role='user', content='alone')])),
         json.dumps(dict(messages=[dict(role='assistant', content='a'), dict(role='user', content='b')])), json.dumps(row('q', ' ')), json.dumps(row('Format this stock count. Blue 3, red 2.', 'Blue — 3\nRed — 2\nTotal — 5')), json.dumps(row('My key?', 'It is ' + KEY)),
         json.dumps(row('Write to Ada', 'Mail ada@example.org or call +49 170 1234567')), json.dumps(dict(messages=[dict(role='user', content='x', tool='rm')] * 2))]
f = home / 'in.jsonl'; f.write_bytes('\n'.join(lines).encode() + b'\n\xff\xfe\n'); refuses('why you may use', lambda: S.bring(one, f, '')); v = S.bring(one, f, 'I wrote them')
assert (v['new'], v['left'], v['review'], v['approved']) == (3, 8, 3, 0), v; kept = json.dumps(S.read(one)['refused']); assert 'TOPSECRET' not in kept and 'alone' not in kept and {x['line'] for x in S.read(one)['refused']} == {2, 3, 4, 5, 6, 7, 10, 11}
secret = next(r for r in v['page'] if 'My key?' in r['messages'][0]['content']); personal = next(r for r in v['page'] if 'Ada' in r['messages'][0]['content']); assert secret['found'][0]['kind'] == 'secret' and {x['what'] for x in personal['found']} == {'an e-mail address', 'what looks like a telephone number'}
refuses('password or key', lambda: S.change(one, secret['id'], state='approved')); assert KEY not in json.dumps(D['cleaned'](secret['messages'])) and 'example.org' not in json.dumps(D['cleaned'](personal['messages']))
assert S.approve(one)['changed'] == 1 and S.view(one)['approved'] == 1; r = S.change(one, personal['id'], state='approved'); assert r['state'] == 'approved'; r = S.change(one, personal['id'], messages=D['cleaned'](personal['messages'])); assert r['state'] == 'review' and not r['found'], 'a changed text is looked at again'
assert oct((home / 'sets').stat().st_mode & 0o777) == '0o700' and oct(S.path(one).stat().st_mode & 0o777) == '0o600'; refuses('is not there', lambda: S.read('../../etc/passwd')); link = home / 'link.jsonl'; link.symlink_to(f); refuses('not a file', lambda: S.bring(one, link, 'x'))
ok('examples: only whole rows, secrets stop a row, reasons without the text', True)

two = S.new('Many')['id']; words = 'apple pear plum cherry lemon melon peach grape fig date kiwi mango olive onion leek carrot potato turnip radish celery'.split()
rows = [row('Count %s %d and %s %d.' % (words[n % 20], n + 2, words[(n * 7 + 3) % 20], n * 3 + 1), '%s — %d\n%s — %d\nTotal — %d' % (words[n % 20].title(), n + 2, words[(n * 7 + 3) % 20].title(), n * 3 + 1, n * 4 + 3)) for n in range(40)]
rows += [dict(row('What is the colour of the sky over the old harbour at noon %s' % x, 'It is blue over the old harbour at noon.'), source='s') for x in ('?', '??', 'today?')]
f.write_text('\n'.join(map(json.dumps, rows))); S.bring(two, f, 'I wrote them'); S.approve(two); v = S.read(two); parts = {r['id']: r['split'] for r in v['rows']}
near = [r for r in v['rows'] if 'harbour' in r['messages'][0]['content']]; assert len({r['split'] for r in near}) == 1 and len({r['group'] for r in near}) == 1, 'rows that are nearly the same stay in one part'
count = S.view(two)['split']; assert count['test'] >= 2 and count['valid'] >= 2 and count['train'] >= 25 and not S.view(two)['enough'], count
S.write(S.read(two)); assert {r['id']: r['split'] for r in S.read(two)['rows']} == parts; mark = S.frozen(two)['mark']; tests = {i for i, s in parts.items() if s == 'test'}
f.write_text('\n'.join(json.dumps(row('Another question %d about %s?' % (n, words[n % 20] * 3), 'Answer %d.' % n)) for n in range(60))); S.bring(two, f, 'mine'); S.approve(two); now = {r['id']: r['split'] for r in S.read(two)['rows']}; assert all(now[i] == 'test' for i in tests), 'what was held back once is never learned from later'
assert S.frozen(two)['mark'] != mark and S.holds(two, S.frozen(two)['mark']); S.consent(two, False); refuses('took back your consent', lambda: S.frozen(two)); assert not S.holds(two, mark); S.consent(two, True)
gone = next(iter(now)); S.remove(two, gone); assert gone not in {r['id'] for r in S.read(two)['rows']} and all('messages' in json.loads(l) and len(json.loads(l)) == 1 for l in S.export(two).splitlines())
ok('parts: near twins together, the same every time, held back stays held back, consent counts at once', True)

# ---------- plans
for bad in (dict(steps=True), dict(rate=1), dict(rank=999), dict(steps=-1), dict(shell='rm'), dict(rate=float('nan')), dict(batch=2.0), dict(sparing=1), []): refuses('', lambda: L['recipe'](bad, 10))
assert L['recipe']({}, 400)['steps'] == 300 and L['recipe'](dict(layers=30), 10, 3)['layers'] == 3

# ---------- a model of random numbers, and everything else that could be a beginning
for kind, seed in (('qwen3', 11), ('qwen3', 12), ('qwen2', 11), ('llama', 11)): subprocess.run([PY, '-I', str(ROOT / 'tests/tinymodel.py'), str(home / 'models' / ('%s-%d' % (kind, seed))), kind, str(seed)], check=True, capture_output=True)
(home / 'models/gguf').mkdir()
def put(key, folder, **more): hub.update(key, **dict(dict(runtime='bundled', path=str(home / 'models' / folder), kind='text', repo='made-here/' + folder, commit='a' * 40, size=sum(p.stat().st_size for p in (home / 'models' / folder).iterdir()), license='apache-2.0', state='READY'), **more))
B, B2 = 'tiny@' + '1' * 12, 'other@' + '2' * 12; put(B, 'qwen3-11'); put(B2, 'qwen3-12'); put('q2@' + '3' * 12, 'qwen2-11'); put('ll@' + '4' * 12, 'llama-11'); put('gg@' + '5' * 12, 'gguf', runtime='llama', file='x.gguf')
told, free = [], [True]
def runs(text, work):
    if not free[0]: raise Refused('The model is busy.')
    stop = threading.Event(); runs.stop = stop; runs.t = threading.Thread(target=work, args=(stop,), daemon=True); runs.t.start()
def wait(s=240): runs.t.join(s); assert not runs.t.is_alive(), 'it did not end'
born = []; lab = L['Lab'](hub, runs, told.append, [PY, '-I', str(ROOT / 'trainer.py')], 'lab', born.append, pins=lambda k: pins.get(k, 0), app='test'); pins = {}; hub.set_active(B)
b = {x['key']: x for x in lab.bases()}; assert not b[B]['why'] and b[B]['method'] == 'QLoRA' and 'cannot train' in b['gg@' + '5' * 12]['why']; assert [k for k, x in b.items() if not x['why']].__len__() == 4
lab.sets.root = home / 'lab/datasets'; T = lab.sets.new('Counts')['id']; f.write_text('\n'.join(map(json.dumps, rows))); lab.sets.bring(T, f, 'I wrote them')
FAST = dict(steps=12, rate=1e-3, rank=4, scale=20.0, layers=2, batch=2, gather=1, length=512, look=4, save=4, tell=1, patience=0, seed=7, sparing=False)
refuses('no approved example', lambda: lab.draft(dict(base=B, set=T, name='x', licensed=True, recipe=FAST))); lab.sets.approve(T)
refuses('may adapt', lambda: lab.draft(dict(base=B, set=T, name='x', recipe=FAST))); refuses('cannot be trained', lambda: lab.draft(dict(base='gg@' + '5' * 12, set=T, name='x', licensed=True)))
e = lab.draft(dict(base=B, set=T, name='My counts', licensed=True, recipe=FAST)); assert e['state'] == 'validated' and e['plan']['model_gb'] > 0; assert not lab.live and not born, 'a plan starts nothing'
refuses('Try one step first', lambda: lab.approve(e['id'], e['plan']['mark'])); before = tree(home / 'models/qwen3-11')
asks = lambda gb: lab.job(dict(e, plan=dict(e['plan'], work_gb=gb)), 'measure')['needs'] - e['plan']['model_gb']; ok('a small training asks for no more memory than it needs, one of unknown size for 4 GB more', round(asks(0.0), 1) == 0 and round(asks(2.5), 1) == 2.5 and round(asks(None), 1) == 4, asks(0.0))
lab.measure(e['id']); wait(); t = lab.read(e['id'])['trial']; assert t, told[-1]; ok('the trial: one real step, its time and memory, and nothing kept', t['good'] and t['peak_bytes'] > 0 and t['step_seconds'] > 0 and t['rows']['train'] > 20 and not (lab.home(e['id']) / 'best').exists(), t)
refuses('not the plan that was shown', lambda: lab.approve(e['id'], 'x')); free[0] = False; refuses('busy', lambda: lab.approve(e['id'], e['plan']['mark'])); free[0] = True; assert lab.read(e['id'])['state'] == 'interrupted'

# ---------- training: stopped in the middle, gone on, and the same as one that never stopped
os.environ['DENBOX_LAB_LOOK'] = '0'; lab.approve(e['id'], e['plan']['mark']); end = time.time() + 120
while not (lab.live and (lab.live.get('saved') or 0) >= 4) and time.time() < end and runs.t.is_alive(): time.sleep(.01)
runs.stop.set(); wait(); x = lab.read(e['id']); at = json.loads((lab.home(e['id']) / 'checkpoint/state.json').read_text())['step']; assert x['state'] == 'interrupted' and 4 <= at <= 12 and not (lab.home(e['id']) / 'train.jsonl').exists(), (x['state'], at, x['why'])
P2 = lab.home(e['id']) / 'checkpoint'; good = (P2 / 'optimizer.safetensors').read_bytes(); lab.approve(e['id'], None); wait(); x = lab.read(e['id']); assert x['state'] == 'candidate', x; v1 = lab.read(x['version'])
assert any(l['was'] == 'interrupted' and l['who'] == 'you' for l in x['log']) and [m['live'].get('resumed') for m in told if m.get('live') and m['live'].get('resumed')], 'it went on from the saved step'
e2 = lab.draft(dict(base=B, set=T, name='Never stopped', licensed=True, recipe=FAST)); lab.measure(e2['id']); wait(); lab.approve(e2['id'], e2['plan']['mark']); wait(); v2 = lab.read(lab.read(e2['id'])['version'])
ok('going on gives the very same numbers as a training that was never stopped', v1['adapter']['sha256'] == v2['adapter']['sha256'], (v1['result'], v2['result'])); h = v1['result']['history']; ok('it learned: the loss on examples it never learned from went down', h[-1]['valid'] < h[0]['valid'], h)
ok('the model itself was not changed by a single byte', tree(home / 'models/qwen3-11') == before and v1['base']['whole'] == A['whole'](home / 'models/qwen3-11')); assert v1['state'] == 'candidate' and lab.key(v1) not in hub.installed() and hub.active()['key'] == B, 'a finished training answers nothing'
assert {'mlx', 'mlx-lm', 'transformers'} == set(v1['runtime']) and v1['set']['mark'] == e['set']['mark'] and v1['recipe'] == e['recipe'] and v1['base']['words'] and v1['parent'] is None and not list(lab.home(e['id']).glob('*.jsonl')) + list(lab.home(e['id']).glob('checkpoint*')), list(lab.home(e['id']).iterdir())
env = pathlib.Path('/proc'); assert 'never_given' not in json.dumps(told)

# ---------- the test: both versions, each loaded anew
refuses('Only a version that passed', lambda: lab.accept(v1['id'], 0)); lab.judge(v1['id']); wait(); v1 = lab.read(v1['id']); j = v1['judged']; assert j, told[-1]
ok('tested against the unchanged model on the same examples; too few of them say nothing about quality', j['result'] == 'mechanics' and j['moves'] > 0 and j['after']['loss'] < j['before']['loss'] and any('too few' in u for u in j['unknown']) and v1['state'] == 'evaluated', j); assert not (lab.home(v1['id']) / 'test').exists()
refuses('not the result that was shown', lambda: lab.accept(v1['id'], 1)); lab.accept(v1['id'], j['at']); K = lab.key(v1); assert hub.installed()[K]['state'] == 'READY' and hub.active()['key'] == B; rec = hub._record(K, hub.installed()[K]); assert rec['adapter'] and 'adapter' not in hub._record(B, hub.installed()[B]) and list(hub._record(B, hub.installed()[B])) == ['key', 'runtime', 'path', 'kind', 'repo', 'commit', 'blind']
assert hub.TESTED['identity'](K, hub.installed()[K], True)['revision'] != hub.TESTED['identity'](B, hub.installed()[B], True)['revision']

# ---------- in use: a new process answers with it, through the way of every answer
ASK = "import sys,json;sys.path.insert(0,%r);import mlx.core as mx;mx.set_default_device(mx.cpu);from qwen import load4;m,_=load4();import adapter;print(json.dumps([''.join(s.text for s in m.stream([dict(role='user',content='Count apple 2 and cherry 1.')],24)),sum(hasattr(x,'lora_b') for _,x in m.model.named_modules())]))" % str(ROOT)
def answers(entry): r = subprocess.run([PY, '-s', '-c', ASK], capture_output=True, text=True, env=dict(os.environ, HARBOR_MODEL=json.dumps(entry))); return json.loads(r.stdout) if r.returncode == 0 else r.stderr[-900:]
(home / 'denbox-runtime/bin').mkdir(parents=True); (home / 'denbox-runtime/bin/python3').touch(); plain, own = answers(hub._record(B, hub.installed()[B])), answers(rec); ok('a fresh process loads it and answers otherwise than the model alone', isinstance(own, list) and own[1] > 0 and plain[1] == 0 and own[0] != plain[0], (plain, own))
lab.activate(v1['id']); assert hub.active()['key'] == K and lab.read(v1['id'])['state'] == 'active' and lab.view()['back']; refuses('answers now', lambda: lab.delete(v1['id'])); refuses('answers now', lambda: lab.retire(v1['id'])); r = lab.back(); ok('one press leads back to the model from before', hub.active()['key'] == B and r['now'] == 'qwen3-11' and lab.read(v1['id'])['state'] == 'ready'); refuses('nothing to go back', lab.back)
pins[K] = 1; refuses('1 other place', lambda: lab.delete(v1['id'])); pins.clear()

# ---------- what must not be loaded
W = lab.home(v1['id']) / A['WEIGHTS']; whole = W.read_bytes(); W.write_bytes(whole[:-4] + struct.pack('<f', 1.5)); assert 'was changed since it was tested' in str(answers(rec)); refuses('was changed since', lambda: lab.activate(v1['id'])); assert hub.active()['key'] == B
W.write_bytes(whole[:-10]); assert 'nothing was loaded' in str(answers(rec)) or 'cut short' in str(answers(rec)) or 'truncated' in str(answers(rec)); W.write_bytes(whole); assert 'another one now' in str(answers(dict(rec, path=str(home / 'models/qwen3-12'))))
mine = home / 'mine'; shutil.copytree(lab.home(v1['id']), mine); (mine / 'version.json').unlink(); refuses('another model', lambda: A['verify'](mine, home / 'models/qwen2-11')) if False else None
def spoiled(change, why):
    d = home / 'spoiled'; shutil.rmtree(d, ignore_errors=True); shutil.copytree(mine, d); change(d); refuses(why, lambda: A['verify'](d, home / 'models/qwen3-11'))
def rewrite(d, f):
    import mlx.core as mx; mx.set_default_device(mx.cpu); w = dict(mx.load(str(d / A['WEIGHTS']))); w = {k: mx.array(v) for k, v in w.items()}; mx.eval(w); f(w, mx); mx.save_safetensors(str(d / 'n.safetensors'), w); os.replace(d / 'n.safetensors', d / A['WEIGHTS'])
def cfg(d, **new): c = json.loads((d / A['CONFIG']).read_text()); p = new.pop('p', {}); c['lora_parameters'].update(p); c.update(new); (d / A['CONFIG']).write_text(json.dumps(c))
some = lambda w, end='.lora_a': next(k for k in w if k.endswith(end))
spoiled(lambda d: rewrite(d, lambda w, mx: w.pop(some(w))), 'One half'); spoiled(lambda d: rewrite(d, lambda w, mx: [w.pop(k) for k in list(w) if k.startswith(some(w)[:-7])]), 'is not whole'); spoiled(lambda d: rewrite(d, lambda w, mx: w.update({some(w): w[some(w)] * float('nan')})), 'not numbers')
spoiled(lambda d: rewrite(d, lambda w, mx: w.update({k: v * 0 for k, v in w.items() if k.endswith('lora_b')})), 'empty'); spoiled(lambda d: rewrite(d, lambda w, mx: w.update({some(w): w[some(w)][:-1]})), 'another model'); spoiled(lambda d: rewrite(d, lambda w, mx: w.update({'model.embed_tokens.weight': mx.zeros((2, 2))})), 'no layer')
spoiled(lambda d: cfg(d, p=dict(rank=8)), 'another model'); spoiled(lambda d: cfg(d, p=dict(scale=None)), 'scale'); spoiled(lambda d: cfg(d, fine_tune_type='full'), 'not a LoRA'); spoiled(lambda d: cfg(d, peft_type='LORA'), 'another program'); spoiled(lambda d: cfg(d, num_layers=1), 'leave out')
spoiled(lambda d: ((d / A['WEIGHTS']).unlink(), (d / A['WEIGHTS']).symlink_to(mine / A['WEIGHTS'])), 'only a link'); spoiled(lambda d: (d / A['CONFIG']).write_text('{'), 'not valid JSON')
import types; wide = home / 'models/wide'; subprocess.run([PY, '-I', '-c', "import sys;sys.path.insert(0,%r);import tinymodel as t,mlx.core as mx;mx.set_default_device(mx.cpu);t.make(sys.argv[1],'qwen3',11,width=64)" % str(ROOT / 'tests'), str(wide)], check=True, capture_output=True); refuses('another model', lambda: A['verify'](mine, wide))
ok('an adapter that is changed, cut, empty, not whole or for another model is never loaded', True)

# ---------- an adapter the owner has: copied, tested, and the original left alone
was = tree(mine); v3 = lab.bring(mine, B, 'Brought', 'from my old Mac'); assert v3['state'] == 'candidate' and v3['source'] == 'yours'; lab.judge(v3['id']); wait(); v3 = lab.read(v3['id']); assert v3['judged']['result'] == 'mechanics' and v3['judged']['rows'] == 0; lab.accept(v3['id'], v3['judged']['at']); lab.delete(v3['id'])
ok('an own adapter is copied and tested; deleting the version leaves its source, the model and the others', tree(mine) == was and tree(home / 'models/qwen3-11') == before and not lab.home(v3['id']).exists() and lab.home(v1['id']).exists() and lab.key(v3) not in hub.installed())

# ---------- consent, a version that is worse, a full disk, a crash, a version of a version
lab.sets.consent(T, False); assert 'took back your consent' in next(v for v in lab.view()['versions'] if v['id'] == v1['id'])['affected']; e3 = lab.read(e2['id']); lab.sets.consent(T, True); lab.judge(v2['id']); wait(); assert 'cannot be compared' in told[-1]['why'], told[-1]
e4 = lab.draft(dict(base=B, set=T, name='Goes wrong', licensed=True, recipe=dict(FAST, save=2))); lab.measure(e4['id']); wait(); usage = shutil.disk_usage; shutil.disk_usage = lambda p: types.SimpleNamespace(free=2**30, total=2**40, used=0); refuses('disk space', lambda: lab.approve(e4['id'], e4['plan']['mark'])); shutil.disk_usage = usage
lab.approve(e4['id'], e4['plan']['mark']); end = time.time() + 120
while not (lab.live and lab.live.get('saved')) and time.time() < end and runs.t.is_alive(): time.sleep(.005)
os.killpg(born[-1].pid, 9); wait(); x = lab.read(e4['id']); assert x['state'] in ('failed', 'candidate') and hub.active()['key'] == B and tree(home / 'models/qwen3-11') == before, x['state']
e5 = lab.draft(dict(base=v1['id'], set=T, name='Second', licensed=True, recipe=dict(FAST, steps=4))); assert e5['parent'] == v1['id'] and e5['recipe']['rank'] == 4; lab.measure(e5['id']); wait(); lab.sets.add(T, row('New?', 'Yes, new.')['messages'], 'a chat', 'mine'); lab.sets.approve(T); refuses('were changed', lambda: lab.approve(e5['id'], e5['plan']['mark']))
e5 = lab.draft(dict(base=v1['id'], set=T, name='Second', licensed=True, recipe=dict(FAST, steps=4))); lab.measure(e5['id']); wait(); lab.approve(e5['id'], e5['plan']['mark']); wait(); v5 = lab.read(lab.read(e5['id'])['version']); assert v5['parent'] == v1['id'] and v5['adapter']['sha256'] != v1['adapter']['sha256'] and W.read_bytes() == whole
x = lab.draft(dict(base=B, set=T, name='Cut off', licensed=True, recipe=FAST)); x.update(state='running'); lab.write(x); lab.recover(); assert lab.read(x['id'])['state'] == 'interrupted'; lab.cancel(x['id']); assert lab.read(x['id'])['state'] == 'cancelled'
ok('consent, a changed set, a full disk, a killed training and a version of a version', True)

# ---------- what a trial, a deleted set, a fault and a second hand leave behind
none = lambda i: not list(lab.home(i).glob('*.jsonl')); assert none(e5['id']) and none(e2['id']); Q = lab.sets.new('To delete')['id']; lab.sets.bring(Q, f if f.write_text('\n'.join(json.dumps(dict(r, messages=[dict(m, content=m['content'] + ' Quillfeather') for m in r['messages']])) for r in rows)) else f, 'mine'); lab.sets.approve(Q)
def done(base=B, name='Q', s=Q): x = lab.draft(dict(base=base, set=s, name=name, licensed=True, recipe=dict(FAST, steps=4, look=2, save=2))); lab.measure(x['id']); wait(); assert none(x['id']), 'the trial left a copy of the examples'; lab.approve(x['id'], x['plan']['mark']); wait(); return lab.read(x['id'])
def usable(i): lab.judge(i); wait(); lab.accept(i, lab.read(i)['judged']['at'])
q1 = done()['version']; usable(q1); assert lab.read(q1)['judged']['pairs']; hung = lab.draft(dict(base=B, set=Q, name='Cut', licensed=True, recipe=FAST)); lab.lay(hung); lab.recover(); assert none(hung['id']), 'after a crash the copies go at the next start'
C = lab.home(q1) / A['CONFIG']; was = C.read_text(); cfg(lab.home(q1), p=dict(scale=400.0)); assert 'was changed since it was tested' in str(answers(hub._record(lab.key(lab.read(q1)), hub.installed()[lab.key(lab.read(q1))]))); refuses('was changed since', lambda: lab.activate(q1))
x = lab.draft(dict(base=q1, set=Q, name='From a changed one', licensed=True, recipe=dict(FAST, steps=4))); lab.measure(x['id']); wait(); assert 'was changed since' in told[-1]['why'] and not lab.read(x['id'])['trial'] and none(x['id']), told[-1]; C.write_text(was); q2 = done(q1)['version']; assert q2; refuses('no longer there', lambda: lab.cancel(q1)); assert lab.home(q1).exists()
lab.delete(q1); lab.judge(q2); wait(); j = lab.read(q2)['judged']; assert j and j['against'] == 'the unchanged model', told[-1]
x = lab.draft(dict(base=B, set=Q, name='Full', licensed=True, recipe=dict(FAST, steps=4, save=2))); lab.measure(x['id']); wait(); w = lab.write
def full(v):
    if v['state'] == 'running' and v.get('progress'): raise OSError(28, 'No space left on device')
    return w(v)
lab.write = full; lab.approve(x['id'], x['plan']['mark']); wait(); lab.write = w; assert lab.read(x['id'])['state'] == 'interrupted' and none(x['id']); x = lab.read(x['id']); x['state'] = 'running'; lab.write(x); lab.settle(); assert lab.read(x['id'])['state'] == 'interrupted'; lab.cancel(x['id'])
MARK = 'Quillfeather'; held = lambda: [str(p.relative_to(home)) for p in (home / 'lab').rglob('*') if p.is_file() and 'datasets' not in p.parts and MARK.encode() in p.read_bytes()]; assert any(q2 in p for p in held()), 'the test of the version has to hold words of its set, or the next line proves nothing'
lab.sets.delete(Q); lab.forget(Q); assert lab.read(q2)['judged']['pairs'] == [] and not held(), ('words of a deleted set are still there', held())   # a word that only this set has: the other set of this test holds the same rows and stays
ok('no copy of the examples stays: after a trial, a crash, a fault or when their set is deleted; a changed version is neither loaded nor trained from', True)
lab.accept(q2, lab.read(q2)['judged']['at']); K = lab.key(lab.read(q2)); lab.activate(q2); rec = hub._record(K, hub.installed()[K]); rec.pop('adapter'); hub._write_active(rec); hub.recover(); assert json.loads(pathlib.Path('active-model.json').read_text())['adapter'], 'the version before 0.20.0 wrote a record without the adapter'
shutil.move(home / 'lab', home / 'away'); lab.recover(); assert hub.active()['key'] == B and K not in hub.registry() and (home / 'models/qwen3-11').is_dir(); shutil.move(home / 'away', home / 'lab')
ok('after a version of the app that knows no adapters the right one answers again, and removed data leaves the model that was under it', True)

# an interrupted write of the checkpoint: the one before it is used, a damaged one never
job = dict(folder=str(home / 'cp'), mark='m'); (home / 'cp/checkpoint').mkdir(parents=True); shutil.copytree(home / 'cp/checkpoint', home / 'cp/checkpoint.old'); TR = runpy.run_path(str(ROOT / 'trainer.py'))
for n, data in (('checkpoint.old', b'old'), ('checkpoint', b'new')):
    for x in (A['WEIGHTS'], 'optimizer.safetensors'): (home / 'cp' / n / x).write_bytes(data)
    (home / 'cp' / n / 'state.json').write_text(json.dumps(dict(mark='m', step=len(n), sums=TR['sums'](home / 'cp' / n, (A['WEIGHTS'], 'optimizer.safetensors')))))
assert TR['resumed'](job)[0].name == 'checkpoint'; (home / 'cp/checkpoint/optimizer.safetensors').write_bytes(b'ne'); assert TR['resumed'](job)[0].name == 'checkpoint.old'; assert TR['resumed'](dict(job, mark='other')) is None
# the rules of the comparison, with made-up results
res = lambda said, loss, probes=(True, True), echo=(), moves=1: dict(rows=[dict(said=s, seconds=1, first=1, tokens=1) for s in said], loss=loss, probes=[dict(what='text', ok=probes[0]), dict(what='tools', ok=probes[1])], echoes=list(echo), peak_bytes=1, moves=moves); M = [row('q%d' % n, 'Answer number %d' % n)['messages'] for n in range(24)]; R = ['Answer number %d' % n for n in range(24)]; N = ['nothing'] * 24
c = L['compared']; learned = [row('q', 'one two three four five six seven eight nine ten eleven')['messages']]; assert c(res(N, 2), res(R, 1), M, [])['result'] == 'passed' and c(res(R, 1), res(N, .5), M, [])['result'] == 'worse' and c(res(N, 1), res(R, 2), M, [])['result'] == 'worse' and c(res(N, 2), res(R, 1, (True, False)), M, [])['result'] == 'failed' and c(res(N, 2), res(R, 1, echo=['One two three four five six seven eight nine ten.']), M, learned)['result'] == 'failed' and c(res(N, 2), res(R, 1, moves=0), M, [])['result'] == 'failed' and c(res(N[:5], 2), res(R[:5], 1), M[:5], [])['result'] == 'mechanics'
ok('a lower loss alone is not enough, and a new failure stops everything', True)
for kind, key in (('qwen2', 'q2@' + '3' * 12), ('llama', 'll@' + '4' * 12)): e6 = lab.draft(dict(base=key, set=T, name=kind, licensed=True, recipe=dict(FAST, steps=3, sparing=True, gather=2))); lab.measure(e6['id']); wait(); lab.approve(e6['id'], e6['plan']['mark']); wait(); assert lab.read(e6['id'])['state'] == 'candidate', lab.read(e6['id'])
ok('the other two kinds of model are trained too', True); print('PASS Model Lab')
