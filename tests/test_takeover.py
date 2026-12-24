"""Who has the window: pausing, using it by hand, a program that ends, missing permission. In each case nothing is done, and a yes from before counts no
more. SIMULATED: the model, the app, the helper and the times of mouse and keyboard. The real rules, gate, task loop and record are used."""
import contextlib, json, os, pathlib, queue, runpy, shutil, sqlite3, sys, tempfile, threading, time, types
P = pathlib.Path; here = P.cwd(); A, G, B, C = (runpy.run_path(f + '.py') for f in ('agent', 'gate', 'browse', 'control'))
TREE = '## Window: Garden\n[1 text field "Title"]\n[2 button "Save"]\n[3 button "Details"]'
class Problem(Exception): pass
class Helper:
    """The program that works in the app. `do` are things that happen just before an answer."""
    deny = False
    def __init__(self): self.did, self.life, self.lock, self.up, self.value, self.said, self.no, self.do, self.p = [], 0, threading.RLock(), False, '', [], self.deny, {}, types.SimpleNamespace(pid=4242)
    def alive(self): return self.up
    def open(self):
        if not self.up: self.up = True; self.life += 1
    def die(self): self.up = False
    close = die
    def ask(self, op, stop, **k):
        self.open()
        if f := self.do.pop(op, None): f()
        if op == 'busy': self.said.append(k['text']); return {}
        if self.no: return dict(noaccess=True)
        if op == 'apps': return dict(apps=[dict(name='Garden', bundle='example.garden', path='/Applications/Garden.app', pid=os.getpid())])
        if op == 'read': return dict(windows=1, text=TREE.replace('Garden\n', 'Garden\nDone %d times\n' % len(self.did)))
        if op == 'describe': return dict(thing=dict(kind='text field' if k['ref'] == 1 else 'button', label={1: 'Title', 2: 'Save', 3: 'Details'}[k['ref']], secret=False, value=self.value if k['ref'] == 1 else ''))
        if op in B['ACTS']: self.did.append((op, k.get('ref')))
        return dict(ok=True)
WORKER = '''import json,os,sys
job=json.loads(sys.stdin.readline());told=[]
for c in json.load(open("script.json")):
    if c=="die":os._exit(9)
    print(json.dumps(dict(call=dict(name=c[0],args=c[1]))),flush=True);line=sys.stdin.readline()
    if not line:sys.exit()
    told.append(json.loads(line)["result"]);json.dump(told,open("told.json","w"))
print(json.dumps(dict(answer="finished")),flush=True)
'''
until = lambda f, what, s=8: next((v for _ in range(int(s / .005)) if (v := f()) or time.sleep(.005)), None) or (_ for _ in ()).throw(AssertionError('timeout: ' + what))
USE, SAVE, WATER = ['use_app', dict(app='Garden')], ['press', dict(number=2)], ['press', dict(number=3)]
with tempfile.TemporaryDirectory(prefix='takeover-') as t:
    [shutil.copy(f, t) for f in ('gate.py', 'health.py')]; os.chdir(t); P('fake.py').write_text(WORKER); db = sqlite3.connect('a.db', check_same_thread=False); out = queue.Queue(); hands = []; journal = G['Journal']()
    last, front = [-1e9], [0]   # when the made-up mouse or keyboard was used, and which program is in front
    def far(kind, make):
        def f(stop, ask): h = Helper(); hand = make(h, stop, ask); hand.person = B['Person'](lambda: time.monotonic() - last[0], lambda: front[0]); hands.append(h); return hand
        return f
    new = lambda: A['Agent'](db, types.SimpleNamespace(root=None, trusted=False), out.put, Problem, command=(sys.executable, '-I', 'fake.py'), far={'Computer': far('Computer', lambda h, s, a: C['Control'](h, s, a))}, gate=G['Gate'], journal=journal)
    agent = new()
    def begin(*steps): last[0], front[0] = -1e9, 0; P('script.json').write_text(json.dumps(steps)); agent.start('Look after the garden.', 'Computer'); return until(lambda: len(hands) > begin.n and hands[-1], 'hands')
    begin.n = 0
    def pump():
        while not out.empty():
            v = out.get().get('agent', {})
            if 'ended' in v: agent.finish(*v['ended']); begin.n = len(hands)
    def asked(title): return until(lambda: (pump(), agent.run and (w := agent.run['waiting']) and (w.get('line') or w['title']).removesuffix('?') + '?' == title and w)[1], title)
    yes = lambda w, **k: agent.decide(w['ask'], True, **k)
    def end():
        try: until(lambda: (pump(), not agent.run)[1], 'end')
        except AssertionError: print(agent.run); raise
        return agent.view()['runs'][-1]
    def quiet(h, s=.3): n = len(h.did); time.sleep(s); pump(); assert len(h.did) == n, 'something was done meanwhile'
    use = lambda: yes(asked('Let the agent use Garden?'))
    told = lambda: json.loads(P('told.json').read_text())

    # a pause withdraws the open question: its yes counts neither during the pause nor afterwards
    h = begin(USE, SAVE, SAVE); use(); w = asked('Press “Save” in Garden?'); agent.pause(True); v = agent.view()['live']; assert v['paused'] and not v['byhand'] and not v['waiting'], v
    assert not yes(w); quiet(h); agent.pause(False); assert not yes(w); w2 = asked('Press “Save” in Garden?'); assert w2['ask'] != w['ask'] and not yes(w) and not h.did; assert yes(w2) and not yes(w2); r = end()
    assert h.did == [('press', 2)] and [s['state'] for s in r['steps']] == ['done', 'failed', 'done'] and r['steps'][1]['undone'] and r['steps'][1]['detail'].startswith('You paused the task') and 'Look at the window again' in told()[1], r
    # so short a pause that the step never saw it, between the yes and the press
    h = begin(USE, SAVE); use(); w = asked('Press “Save” in Garden?'); h.do['focus'] = lambda: (agent.pause(True), agent.pause(False)); yes(w); r = end(); assert not h.did and r['steps'][1]['undone'] and r['steps'][1]['receipt']['state'] == 'canceled', r
    assert r['steps'][1]['receipt']['evidence'] == 'You paused the task, so this was not done.' and 'Look at the window again' in told()[1], r   # the owner's words on the page, the model's to the model
    # "for the rest of the task" ends with a pause too
    h = begin(USE, WATER, WATER, WATER); use(); w = asked('Press “Details” in Garden?'); assert w['always']; yes(w, always=True); end(); assert len(h.did) == 3, 'one question for all three'
    h = begin(USE, WATER, WATER, WATER); use(); w = asked('Press “Details” in Garden?')
    real = h.ask; h.ask = lambda op, stop, **k: (agent.pause(True) if op == 'press' and not h.did else None, real(op, stop, **k))[1]; yes(w, always=True)   # paused while the first press is on its way
    until(lambda: agent.view()['live']['paused'] and h.did, 'paused'); quiet(h); assert len(h.did) == 1; agent.pause(False); w = asked('Press “Details” in Garden?'); assert len(h.did) == 1; yes(w); r = end(); assert len(h.did) == 2 and [s['state'] for s in r['steps']] == ['done', 'done', 'failed', 'done'] and r['steps'][2]['undone'], r

    # somebody uses the app: the task pauses by itself, says so there too, and goes on only with Continue
    h = begin(USE, SAVE, WATER); use(); w = asked('Press “Save” in Garden?'); time.sleep(.05); front[0] = os.getpid(); last[0] = time.monotonic(); until(lambda: agent.view()['live']['paused'], 'pause by hand', 2)
    v = agent.view()['live']; assert v['byhand'] and not v['waiting'] and not yes(w); until(lambda: any('Paused' in s for s in h.said), 'the notice'); quiet(h); agent.pause(False); assert not agent.view()['live']['byhand']; w = asked('Press “Details” in Garden?'); assert not h.did; yes(w); r = end(); assert h.did == [('press', 3)], r
    # in the last moment: the click comes after the yes, before the press
    h = begin(USE, SAVE); use(); w = asked('Press “Save” in Garden?'); h.do['focus'] = lambda: (time.sleep(.02), last.__setitem__(0, time.monotonic()), front.__setitem__(0, os.getpid())); yes(w); until(lambda: agent.view()['live']['paused'], 'pause'); quiet(h); agent.pause(False); r = end(); assert not h.did and r['steps'][1]['undone'], r
    # not taken over: another app in front, or the click that answered the question
    h = begin(USE, SAVE); front[0] = 1; use(); w = asked('Press “Save” in Garden?'); last[0] = time.monotonic(); time.sleep(.1); front[0] = os.getpid(); yes(w); r = end(); assert h.did == [('press', 2)] and r['state'] == 'done', r
    now = [100.]; p = B['Person'](lambda: now[0] - last[0], lambda: front[0], lambda: now[0]); last[0], front[0] = 0, 7
    assert not p.used(7); last[0] = now[0] = 101; assert p.used(7) and not p.used(7); front[0] = 1; last[0] = now[0] = 102; assert not p.used(7); front[0] = 7; now[0] = 102.2; assert p.used(7), 'a click that brings the window to the front'
    front[0] = 1; last[0] = now[0] = 103; assert not p.used(7); front[0] = 7; now[0] = 104; assert not p.used(7), 'used elsewhere, and in front only later'; assert not p.used(8) and not p.used(0)

    # stop while paused, and a yes that comes after the stop or in the next task
    h = begin(USE, SAVE); use(); w = asked('Press “Save” in Garden?'); agent.pause(True); agent.stop(); assert not yes(w); r = end(); assert r['state'] == 'stopped' and not h.did, r
    h = begin(USE, SAVE); w2 = asked('Let the agent use Garden?'); assert not yes(w) and w2['ask'] > w['ask']; agent.stop(); assert not yes(w2); r = end(); assert r['state'] == 'stopped' and not h.did, r

    # the helper ends: the yes was for the window it knew. The app has to be allowed anew
    h = begin(USE, SAVE, SAVE, USE, SAVE); use(); w = asked('Press “Save” in Garden?'); h.die(); yes(w); w = asked('Let the agent use Garden?'); assert not h.did and h.life == 2; yes(w); yes(asked('Press “Save” in Garden?')); r = end()
    assert h.did == [('press', 2)] and [s['state'] for s in r['steps']] == ['done', 'failed', 'failed', 'done', 'done'] and r['steps'][1]['undone'] and 'ended' in r['steps'][1]['detail'], r
    # the model process ends while a question is open
    h = begin(USE, SAVE); use(); w = asked('Press “Save” in Garden?'); agent.proc.kill(); agent.proc.wait(); yes(w); r = end(); assert r['state'] == 'failed' and not h.did and r['steps'][1]['undone'], r

    # macOS has not allowed the helper: said in words for the owner, nothing asked or done
    Helper.deny = True; h = begin(USE, SAVE); Helper.deny = False; r = end(); s = r['steps'][0]; assert not h.did and s['state'] == 'failed' and s['undone'] and 'macOS does not allow DENBOX Control yet. Open Preferences, Computer use.' == s['detail'] and 'tell the owner' in told()[0], r
    h = begin(USE, SAVE); use(); w = asked('Press “Save” in Garden?'); h.no = True; yes(w); r = end(); assert not h.did and r['steps'][1]['undone'] and r['steps'][1]['receipt']['state'] == 'canceled', r   # taken back in the middle
    h = begin(USE, SAVE); use(); agent.decide(asked('Press “Save” in Garden?')['ask'], False); r = end(); assert not h.did and r['steps'][1]['state'] == 'declined' and r['steps'][1]['detail'].startswith('You declined'), r

    # another target behind the same number after the yes
    h = begin(USE, SAVE); use(); w = asked('Press “Save” in Garden?'); real2 = h.ask; h.ask = lambda op, stop, **k: dict(thing=dict(kind='button', label='Delete', secret=False, value='')) if op == 'describe' else real2(op, stop, **k); yes(w); r = end(); assert not h.did and r['steps'][1]['undone'] and 'changed' in r['steps'][1]['detail'], r

    # DENBOX itself ends: what was sent, refused and never sent stays apart
    i = db.execute("insert into agent_runs(folder,task,mode,state,started) values('Computer','x','Computer','running',1)").lastrowid; db.commit()
    for n, state in enumerate(('unknown', 'canceled', 'declined', 'verified'), 1): journal.write(i, what='intent', key=str(n), op='press', title='Step %d?' % n, where='Garden', risk='', engine=''); journal.write(i, what='result', key=str(n), state=state, evidence='E', took=0)
    journal.write(i, what='intent', key='5', op='press', title='Step 5?', where='Garden', risk='', engine=''); agent = new(); r = next(r for r in agent.view()['runs'] if r['id'] == i)
    assert r['state'] == 'interrupted' and [s['state'] for s in r['steps']] == ['done', 'skipped', 'declined', 'done', 'done'] and r['steps'][4]['receipt']['state'] == 'unknown' and r['steps'][4]['receipt']['evidence'] and 'It may or may not have happened' in r['answer'] and '1 step was not run' in A['plain'](r['noted']), r
    assert not agent.run and not agent.decide(1, True)

    # kept steps: a pause drops the step under way, which is then done anew with its question; after a failure the rest is listed as not run
    kept = [dict(name='use_app', app='Garden'), dict(name='press', kind='button', label='Save'), dict(name='press', kind='button', label='Details')]
    def again(steps): db.execute('insert into agent_kept(name,mode,made,steps) values(?,?,?,?)', ('Daily', 'Computer', 1, json.dumps(steps))); db.commit(); last[0], front[0] = -1e9, 0; begin.n = len(hands); agent.repeat(agent.view()['repeats'][-1]['id']); return until(lambda: len(hands) > begin.n and hands[-1], 'hands')
    h = again(kept); use(); w = asked('Press “Save” in Garden?'); agent.pause(True); quiet(h); agent.pause(False); assert not yes(w); yes(asked('Press “Save” in Garden?')); yes(asked('Press “Details” in Garden?')); r = end(); assert h.did == [('press', 2), ('press', 3)] and r['state'] == 'done', r
    h = again(kept); use(); agent.decide(asked('Press “Save” in Garden?')['ask'], False); r = end(); assert not h.did and r['state'] == 'failed' and [s['state'] for s in r['steps']][-2:] == ['declined', 'skipped'] and 'Details' in r['steps'][-1]['title'], r
    os.chdir(here)
print('PASS taking over: pause, use by hand, crash of helper, model process and app, missing permission, changed target: nothing was done, and no earlier yes counted')
