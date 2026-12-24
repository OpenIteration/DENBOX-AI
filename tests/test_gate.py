"""The door every step goes through: permissions, limits, pausing, stopping, the record, and refusals that cannot be walked around.
No window is opened. The app, the web page, the clock and the model are made up; the rules are the real ones."""
import json, os, pathlib, queue, runpy, signal, sqlite3, statistics, subprocess, sys, tempfile, threading, time
P = pathlib.Path; here = os.getcwd(); G = runpy.run_path('gate.py'); C = runpy.run_path('control.py'); B = runpy.run_path('browse.py')
Gate, Journal, Refused = G['Gate'], G['Journal'], G['Refused']
def no(f, says, kind=Exception):
    try: r = f()
    except Exception as e: assert says.lower() in str(e).lower() and isinstance(e, kind), (type(e), str(e)); return e
    raise AssertionError('allowed: ' + str(r)[:300])
# no step that does something is sent around the gate
import re
for f in ('browse.py', 'control.py'): assert not re.findall(r"(?:send|on|ask)\('(?:open|back|click|enter|fill|press|key|choose)'", P(f).read_text()), f
now = [1000.0]; clock = lambda: now[0]
with tempfile.TemporaryDirectory() as t:
    j = Journal(t + '/j'); sent = []
    def gate(**k): return Gate(threading.Event(), j, k.pop('run', 1), clock=clock, engine='made up', **k)
    ok = lambda: sent.append(1) or {'ok': True}; seen = lambda v: ('verified', 'seen')
    # a permission is for one exact step, once, for a minute
    g = gate(); no(lambda: g.effect('press', dict(ref=1), ok), 'no permission', Refused)
    g.permit('press', 'Press A', 'App', ref=1); no(lambda: g.effect('press', dict(ref=2), ok), 'no permission'); no(lambda: g.effect('press', dict(ref=1), ok), 'no permission')
    g.permit('press', 'Press A', 'App', ref=1); no(lambda: g.effect('fill', dict(ref=1), ok), 'no permission')
    g.permit('fill', 'Type', 'App', ref=1, value='one'); no(lambda: g.effect('fill', dict(ref=1, value='two'), ok), 'no permission')
    g.permit('press', 'Press A', 'App', ref=1); now[0] += 61; no(lambda: g.effect('press', dict(ref=1), ok), 'too old'); assert not sent and not j.steps(1)
    g.permit('press', 'Press A', 'App', ref=1); g.effect('press', dict(ref=1), ok, 'x', seen); assert g.receipt['state'] == 'verified'; no(lambda: g.effect('press', dict(ref=1), ok), 'no permission'); assert len(sent) == 1 and not g.receipt
    # the intention is on disk before the step is sent; no typed text is
    def look(): assert j.open_end(2)['title'] == 'Type into “Name”'; return {'ok': True}
    g = gate(run=2); g.permit('fill', 'Type into “Name”', 'App', value='my secret words'); g.effect('fill', dict(value='my secret words'), look, 'x', seen); assert j.open_end(2) is None and 'secret words' not in j.file(2).read_text()
    assert oct(j.file(2).stat().st_mode)[-3:] == '600' and oct((P(t) / 'j').stat().st_mode)[-3:] == '700'
    # if the intention cannot be written, nothing is sent
    had = len(sent); P(t, 'full').write_text('a file where the folder should be'); bad = Gate(threading.Event(), Journal(t + '/full'), 1, clock=clock); bad.permit('press', 'A', 'App'); no(lambda: bad.effect('press', {}, ok), ''); assert len(sent) == had
    # no answer: unknown, and the owner hears about it before it is asked again
    def lost(): raise B['Trouble']('The page did not respond.')
    g = gate(run=3); g.permit('press', 'Send', 'App'); no(lambda: g.effect('press', {}, lost), 'respond'); assert j.steps(3)[0]['state'] == 'unknown' and g.doubtful('Send', 'App') and not g.doubtful('Send', 'Other')
    def unsent(): raise B['untouched']('changed')
    g = gate(run=4); g.permit('press', 'Send', 'App'); no(lambda: g.effect('press', {}, unsent), 'changed'); assert j.steps(4)[0]['state'] == 'canceled' and not g.used and not g.doubtful('Send', 'App')
    # limits: number, working time (not the owner's), and going round in circles
    g = gate(run=5, actions=3)
    for n in range(3): g.permit('press', 'Next', 'App'); g.effect('press', {}, ok, 'page %d' % n, seen)
    g.permit('press', 'Next', 'App'); no(lambda: g.effect('press', {}, ok, 'page 9'), 'all its 3 steps')
    g = gate(run=6, seconds=100)
    with g.owner(): now[0] += 5000
    g.permit('press', 'Next', 'App'); g.effect('press', {}, ok); now[0] += 101; g.permit('press', 'Next', 'App'); no(lambda: g.effect('press', {}, ok), 'all its time')
    g = gate(run=7)
    for n in range(2): g.permit('press', 'Go', 'App'); g.effect('press', {}, ok, '[%d button "Go"]' % n)
    g.permit('press', 'Go', 'App'); no(lambda: g.effect('press', {}, ok, '[77 button "Go"]'), 'twice'); g.permit('press', 'Go', 'App'); no(lambda: g.effect('press', {}, ok, 'another page'), 'already sent twice')
    # never confirmed: not a third time, also if the window looks different each time; other steps and harmless ones go on
    d = G['Gate'](threading.Event()); go = lambda op, title, seen, **k: (d.permit(op, title, 'App', 'grave', **k), d.effect(op, k, lambda: {}, seen))
    go('press', 'Press “Send”', 'a', ref=1); go('press', 'Press “Send”', 'b', ref=2); no(lambda: go('click', 'press send', 'c'), 'already sent twice'); go('press', 'Press “Other”', 'c', ref=3)
    for i in range(4): go('scroll', 'Scroll down', str(i)); go('key', 'Press tab', str(i), key='tab')
    go('key', 'Press return', 'a', key='return'); go('key', 'Press return', 'b', key='return'); no(lambda: go('key', 'Press return', 'c', key='return'), 'already sent twice')
    # pausing: the step waits, and is then not done, because the owner may have changed things
    g = gate(run=8); g.hold.set(); g.permit('press', 'Go', 'App'); out = []; had = len(sent)
    def late():
        try: g.effect('press', {}, ok)
        except Refused as e: out.append(str(e))
    th = threading.Thread(target=late); th.start(); time.sleep(.3); assert not out and len(sent) == had; g.hold.clear(); th.join(3); assert 'paused' in out[0] and len(sent) == had; no(lambda: g.effect('press', {}, ok), 'no permission')
    g.hold.set(); th = threading.Thread(target=late); th.start(); time.sleep(.1); g.stop.set(); th.join(3); assert out[1] == 'Stopped.' and len(sent) == had
    # damaged, linked and old records
    with open(j.file(3), 'a') as f: f.write('{"what":"result"\nnot json\n[1]\n')
    assert len(j.steps(3)) == 1; outside = P(t, 'outside'); outside.write_text('mine'); os.symlink(outside, j.file(99)); no(lambda: j.write(99, what='intent', key='x'), ''); assert outside.read_text() == 'mine'; j.file(99).unlink()
    assert [r['run'] for r in j.all()][0] == 7, 'the newest first; run 8 sent nothing'; os.utime(j.file(3), (1, 1)); j.prune(); assert not j.file(3).exists() and j.file(4).exists(); j.clear(); assert not j.all()

    # ---- a made-up app behind the real rules of control.py
    class App:
        """Answers like the helper. `did` is what really reached the app."""
        def __init__(self, stop): self.stop, self.did, self.n, self.value, self.page, self.mode = stop, [], 0, '', 'Inbox', ''
        things = {'Delete all': 'button', 'Show more': 'button', 'Dead': 'button', 'Name': 'text field'}
        def alive(self): return True
        def close(self): pass
        def ask(self, op, stop, **k):
            if stop.is_set(): raise B['untouched']('Stopped.')
            name = list(self.things)[(k.get('ref') or 1) - 1]; d = dict(kind=self.things[name], label=name, secret=False, enabled=True, window='Main', **({'value': self.value} if name == 'Name' else {}))
            if op == 'apps': return dict(apps=[dict(name='Notes', bundle='com.apple.Notes', path='/x', pid=5)])
            if op == 'read': return dict(windows=1, text='## Window: Main\n%s\n' % self.page + '\n'.join('[%d %s "%s"]' % (i + 1, v, n) for i, (n, v) in enumerate(self.things.items())) + self.value)
            if op == 'describe': return dict(thing=d)
            if op == 'focus': return dict(thing=dict(window='Main', focus=dict(kind='text field', label='Name'), button='Send'))
            if op == 'menu': p = k['path']; return dict(found=True, items=[] if len(p) > 1 else ['Delete all', 'Water'])
            if op in ('press', 'fill', 'choose', 'key'):
                self.did.append((op, k.get('value') or k.get('key') or (k.get('path') or [name])[-1]))
                if self.mode == 'silent': raise B['Trouble']('The page did not respond.')
                if self.mode == 'quits': self.mode = 'gone'; return dict(ok=True)
                if op == 'fill' and self.mode != 'deaf': self.value = k['value']
                if op != 'fill' and name != 'Dead': self.page += '.'
                return dict(ok=True)
            return {}
    asked, answers = [], []
    def ask(**q): asked.append(q); return answers.pop(0)
    def hand(*a): stop = threading.Event(); app = App(stop); answers[:] = [(True, False, ''), *a]; asked.clear(); c = C['Control'](app, stop, ask); c.act('use_app', dict(app='Notes')); return c, app
    YES, NO, WHY, EVER = (True, False, ''), (False, False, ''), (False, False, 'use Mo instead'), (True, True, '')
    T = C['Trouble']
    # Return cannot be had by "pressing" a text field, also not after a yes for all ordinary buttons
    c, app = hand(EVER); c.act('press', dict(number='2')); had = list(app.did); no(lambda: c.act('press', dict(number='4')), 'text field'); assert app.did == had
    # the question about a key says where it goes and what Return would press
    c, app = hand(YES); c.act('press_key', dict(key='return')); assert all(x in asked[-1]['facts'] for x in (['Goes to', 'Name'], ['Window', 'Main'], ['Can press', 'Send'])) and 'can press the button' in asked[-1]['note'], asked[-1]
    # a place pressed in an app that then quits is not confirmed; a slider stopped half way is not "nothing done"
    class Place(App):
        kind = 'slider'; end = False
        def ask(self, op, stop, **k):
            if op == 'aim': return dict(thing=dict(under='', label='Go'), look='1')
            if op == 'click': self.end = True; return dict(ok=True, moved=True)
            if op == 'read' and self.end: raise C['untouched']('That app is no longer running.')
            if op == 'describe': return dict(thing=dict(kind=self.kind, label='Heat', value='1' if not self.did else '3', secret=False, enabled=True))
            if op == 'adjust': self.did.append(op); return dict(ok=True, partly=2)
            if op == 'scroll': return dict(ok=True)
            return super().ask(op, stop, **k)
    def at(*a): stop = threading.Event(); app = Place(stop); answers[:] = [YES, *a]; c = C['Control'](app, stop, ask); c.act('use_app', dict(app='Notes')); return c, app
    c, app = at(YES); no(lambda: c.act('press_place', dict(across='5', down='5')), 'no longer running'); assert c.gate.receipt['state'] == 'unknown' and 'could not be read' in c.gate.receipt['evidence'], c.gate.receipt
    c, app = at(YES); c.act('adjust', dict(number='1', direction='up', times='20')); assert c.gate.receipt['state'] == 'unknown' and '2 of 20' in c.gate.receipt['evidence'] and c.gate.used == 1, (c.gate.receipt, c.gate.used)
    # scrolling changes nothing and is not asked about, and README.md says which steps are
    Place.kind = 'scroll area'; c, app = at(); n = len(asked); c.act('scroll', dict(number='1', direction='down')); assert len(asked) == n and c.gate.receipt and 'asks before steps that change something' in (P(here) / 'README.md').read_text()
    # a refusal holds whatever way is tried next
    c, app = hand(NO); no(lambda: c.act('press', dict(number='1')), 'declined'); n = len(asked)
    no(lambda: c.act('press', dict(number='1')), 'already'); no(lambda: c.act('choose_menu', dict(menu='Edit > Delete all…')), 'another way'); assert len(asked) == n and not app.did
    answers[:] = [NO]; no(lambda: c.act('press_key', dict(key='return')), 'declined'); assert ['Declined before', 'delete all'] in asked[-1]['facts'] and 'You declined something before' in asked[-1]['note'] and not app.did
    c, app = hand(NO); no(lambda: c.act('type_text', dict(number='4', text='Al')), 'declined'); no(lambda: c.act('type_text', dict(number='4', text='Al!')), 'already'); assert not app.did
    c, app = hand(WHY, YES); no(lambda: c.act('type_text', dict(number='4', text='Al')), 'use Mo'); no(lambda: c.act('type_text', dict(number='4', text='Al')), 'already'); c.act('type_text', dict(number='4', text='Mo')); assert app.did == [('fill', 'Mo')]
    # what came of it is read from the window
    c, app = hand(YES, YES, YES); r = c.act('press', dict(number='2'))[0]; assert r.startswith('Pressed “Show more”. SENT, RESULT NOT SEEN: The window looks different') and c.gate.receipt['state'] == 'unknown' and c.gate.receipt['moved']   # something changed, which proves nothing
    r = c.act('press', dict(number='3'))[0]; assert 'RESULT NOT SEEN' in r and c.gate.receipt['state'] == 'unknown' and not c.gate.receipt['moved']; c.act('press', dict(number='3')); assert 'may already have worked' in asked[-1]['note']
    answers[:] = [YES]; no(lambda: c.act('press', dict(number='3')), 'twice'); assert len(app.did) == 3
    c, app = hand(YES); app.mode = 'deaf'; assert 'RESULT NOT SEEN' in c.act('type_text', dict(number='4', text='Al'))[0] and c.gate.receipt['state'] == 'failed'
    c, app = hand(YES); app.mode = 'silent'; no(lambda: c.act('press', dict(number='2')), 'respond'); assert c.gate.receipt['state'] == 'unknown' and len(app.did) == 1
    # kept steps are found by name, never guessed
    c, app = hand(); assert c.spot('button', 'Dead', 'Main') == '3'; no(lambda: c.spot('button', 'Dead', 'Other'), 'no button'); c.seen += '\n[9 button "Dead"]'; no(lambda: c.spot('button', 'Dead'), 'more than one')

    # a page that never opens is not called open, and is not tried for ever
    class Dead:
        n = 0
        def alive(self): return True
        def close(self): pass
        def ask(self, op, stop, **k): self.n += op == 'open'; return dict(url='', title='')
    d = Dead(); b = B['Browse'](d, threading.Event(), lambda **q: (True, False, ''), local=True); said = []
    for i in range(6): said.append(str(no(lambda: b.act('open_page', dict(address='http://127.0.0.1:1/')), '')))
    assert d.n == 2 and 'twice' in said[2] and 'could not be loaded' in said[0], (d.n, said)

    # ---- stopping: from the key press in the helper to the first refused step, with the app as busy as it gets
    import socket
    helper = t + '/helper.py'; P(helper).write_text('''import json,socket,sys,threading,time
s=socket.socket(socket.AF_UNIX);s.connect(sys.argv[1]);f=s.makefile('rwb');lock=threading.Lock();open_=[0]
def say(v):
    with lock:f.write(json.dumps(v).encode()+b"\\n");f.flush()
for line in f:
    q=json.loads(line)
    if q['op']=='stopsoon':
        def go(q=q):time.sleep(q['after']);print(time.time(),flush=True);say({'event':'stop'})
        threading.Thread(target=go).start()
    if q['op']=='press':print('press',time.time(),flush=True)
    say({'id':q['id'],'ok':True})
''')
    late, after = [], 0
    for trial in range(40):
        stop, kid = threading.Event(), []
        w = C['Window'](lambda e: stop.set(), lambda path: kid.append(subprocess.Popen([sys.executable, '-I', helper, path], stdout=-1, text=True)))
        g = Gate(stop, j, 100 + trial, actions=10 ** 9); w.ask('stopsoon', stop, after=.02 + trial % 7 / 100)
        try:
            while True: g.permit('press', 'P%d' % g.n, 'App'); g.effect('press', {}, lambda: w.ask('press', stop))
        except Exception as e: end = time.time(); assert 'Stopped' in str(e), e
        no(lambda: w.ask('press', stop), 'Stopped'); w.close(); lines = kid[0].communicate(timeout=5)[0].splitlines(); at = float(next(l for l in lines if not l.startswith('press'))); late.append((end - at) * 1000); after += sum(float(l.split()[1]) > at + .25 for l in lines if l.startswith('press'))
    late.sort(); p95 = late[int(len(late) * .95) - 1]; assert p95 < 250 and not after, (late, after)
    j.clear()

    # ---- the whole task around it, with a made-up model
    A = runpy.run_path('agent.py'); D = runpy.run_path('devspace.py'); import ast; tree = ast.parse(P('tests/test_agent.py').read_text())
    os.chdir(t); P('fake.py').write_text('''import json,sys,time
json.loads(sys.stdin.readline());out=[]
for s in json.load(open("script.json")):
    if s=="die":raise SystemExit(1)
    if s=="hang":time.sleep(60)
    print(json.dumps(dict(call=dict(name=s[0],args=s[1]))),flush=True);out.append(json.loads(sys.stdin.readline())["result"]);json.dump(out,open("results.json","w"))
print(json.dumps(dict(answer="Finished.")),flush=True)
''')
    class Problem(Exception): pass
    class Dev: root = None; trusted = False
    db = sqlite3.connect('agent.db'); out = queue.Queue(); apps = []; jr = Journal()
    def far(stop, ask): apps.append(App(stop)); return C['Control'](apps[-1], stop, ask)
    new = lambda: A['Agent'](db, Dev(), out.put, Problem, command=(sys.executable, '-I', 'fake.py'), far={'Computer': far}, gate=Gate, journal=jr); agent = new()
    def finish(replies, each=lambda w: None, until=None):
        done = set(); end = time.time() + 15
        while agent.run and time.time() < end:
            w = agent.run['waiting']
            if w and w['ask'] not in done: done.add(w['ask']); each(w); agent.decide(w['ask'], *(replies.pop(0) if replies else (True, False)))
            while not out.empty():
                v = out.get()
                if 'ended' in v.get('agent', {}): agent.finish(*v['agent']['ended'])
            if until and until(): return
            time.sleep(.01)
        assert not agent.run, 'the task hangs'; return agent.view()['runs'][-1]
    def play(script, replies=(), start=True, **k): P('script.json').write_text(json.dumps(script)); agent.start('x', 'Computer'); return finish(list(replies), **k)
    job = [['use_app', dict(app='Notes')], ['type_text', dict(number='4', text='Plant in October')], ['press', dict(number='2')]]
    r = play(job); assert r['state'] == 'done' and [s.get('receipt', {}).get('state') for s in r['steps']] == [None, 'verified', 'unknown'] and 'October' not in json.dumps(r['steps']) and 'October' not in jr.file(r['id']).read_text() and len(jr.steps(r['id'])) == 2, r
    # kept steps run without any model, ask the same questions, and stop at the first thing that is not as it was
    v = agent.view(); assert v['keep']['steps'] == ['Use Notes', 'Type “Plant in October” into “Name”', 'Press “Show more”']; no(lambda: agent.keep(r['id'], ' '), 'name'); v = agent.keep(r['id'], 'Note it'); kid = v['repeats'][0]['id']; assert not v['keep']; no(lambda: agent.keep(r['id'], 'x'), 'no longer')
    agent.command = ('/nonexistent',); qs = []; agent.repeat(kid); r = finish([], lambda w: qs.append(w['title'])); assert r['state'] == 'done' and 'All 3 steps were done. The result was seen in the window for 2 of them.' in r['answer'] and len(qs) == 3 and apps[-1].did == [('fill', 'Plant in October'), ('press', 'Show more')] and not agent.view()['keep'], r
    # a press that changed something when it was kept must do so again, also one kept before 0.17.0, where that was called verified
    calm = App.ask
    def still(self, op, stop, **k): page = self.page; v = calm(self, op, stop, **k); self.page = page; return v
    old = json.dumps([dict(name='use_app', app='Notes', state='verified'), dict(name='press', kind='button', label='Show more', window='Main', state='verified'), dict(name='use_app', app='Notes', state='verified')])
    db.execute("insert into agent_kept(name,mode,made,steps) values('Old','Computer',1,?)", (old,)); was = next(k['id'] for k in agent.view()['repeats'] if k['name'] == 'Old')
    agent.repeat(was); r = finish([]); assert r['state'] == 'done' and 'for 2 of them' in r['answer'], r
    App.ask = still
    for i in (was, kid): agent.repeat(i); r = finish([]); assert r['state'] == 'failed' and 'showed an effect when it was kept' in r['answer'], r
    App.ask = calm; agent.drop(was)
    agent.repeat(kid); r = finish([YES, NO]); assert r['state'] == 'failed' and 'step 2 of 3' in r['answer'] and not apps[-1].did
    App.things = {k: v for k, v in App.things.items() if k != 'Show more'}; agent.repeat(kid); r = finish([]); assert r['state'] == 'failed' and 'no button “Show more”' in r['answer'] and [d[0] for d in apps[-1].did] == ['fill'], r; App.things = {'Delete all': 'button', 'Show more': 'button', 'Dead': 'button', 'Name': 'text field'}
    agent.repeat(kid); finish([], until=lambda: agent.run['waiting']); agent.stop(); r = finish([]); assert r['state'] == 'stopped' and not apps[-1].did; assert not agent.drop(kid)['repeats']; no(lambda: agent.repeat(kid), 'no longer')
    # kept steps that begin with a press, with nothing opened before them: they end with a reason, and the agent is free again
    db.execute("insert into agent_kept(name,mode,made,steps) values('Bare','Computer',1,?)", (json.dumps([dict(name='press', kind='button', label='Show more', window='', state='verified')]),)); kid = agent.view()['repeats'][0]['id']
    agent.repeat(kid); r = finish([]); assert r['state'] == 'failed' and 'no button “Show more”' in r['answer'] and not agent.busy(), r; agent.drop(kid)
    # one step that asks twice: two questions with numbers of their own, and an answer to the first is none to the second
    class Twice:
        made = []
        def __init__(self, stop, ask): self.ask = ask
        def busy(self, text): pass
        def where(self): return 'a.example'
        def done(self): pass
        def act(self, name, args): return str([self.ask(title=x, yes='Yes')[0] for x in ('Open the site?', 'Follow “Delete account”?')]), '', {}
    was = agent.far; agent.far = {'Computer': Twice}; agent.command = (sys.executable, '-I', 'fake.py'); P('script.json').write_text(json.dumps([['list_apps', {}]])); agent.start('x', 'Computer'); seen = []
    end = time.time() + 15
    while len(seen) < 2:
        assert time.time() < end, (seen, agent.run)
        w = agent.run['waiting'] if agent.run else None
        if w and w['ask'] not in [s['ask'] for s in seen]:
            seen.append(w)
            if len(seen) == 2: assert not agent.decide(seen[0]['ask'], True) and agent.run['waiting'], 'an answer to the first question counted for the second'
            agent.decide(w['ask'], len(seen) == 1)
        time.sleep(.01)
    finish([]); assert seen[0]['step'] == seen[1]['step'] and json.loads(P('results.json').read_text()) == ['[True, False]'], seen; agent.far = was
    agent.command = (sys.executable, '-I', 'fake.py')
    # pausing while a question is open: agreeing then does nothing until the window was looked at again
    def hold(w):
        if w['title'].startswith('Press'): agent.pause(True); threading.Timer(.3, agent.holding.clear).start()
    r = play(job[:1] + [['press', dict(number='2')]], each=hold); assert r['steps'][1]['state'] == 'failed' and 'paused' in r['steps'][1]['detail'] and not apps[-1].did, r['steps']
    # the model process dies: the task ends, nothing more is done
    r = play([job[0], job[2], 'die']); assert r['state'] == 'failed' and 'model process ended' in r['answer'] and len(apps[-1].did) == 1 and not agent.view()['keep']
    # the app itself dies in the middle of a step: after reopening nothing continues and the doubt is told
    P('script.json').write_text(json.dumps(job[:1] + ['hang'])); agent.start('x', 'Computer'); finish([], until=lambda: agent.run and len(agent.run['steps']) == 1 and agent.run['steps'][0]['state'] == 'done'); i = agent.run['id']; jr.write(i, what='intent', key='%d-8' % i, op='press', title='Press “Archive” in Mail?', where='Mail', risk='grave'); jr.write(i, what='result', key='%d-8' % i, state='canceled', evidence=G['PAUSED'], took=0); jr.write(i, what='intent', key='%d-9' % i, op='press', title='Press “Send” in Mail?', where='Mail', risk='grave'); agent.stop()
    had = len(apps); agent = new(); r = agent.view()['runs'][-1]; assert r['state'] == 'interrupted' and 'was: Press “Send” in Mail. It may or may not have happened' in r['answer'] and not agent.busy() and len(apps) == had, r
    # a step that a pause held back is told to the owner in the owner's words, after such an end and in the record of actions
    said = 'You paused the task, so this was not done.'; assert [s['receipt']['evidence'] for s in r['steps'] if s['receipt']['state'] == 'canceled'] == [said], r['steps']
    assert [s['evidence'] for t in agent.acted() if t['run'] == i for s in t['steps'] if s['state'] == 'canceled'] == [said] and jr.steps(i)[-2]['evidence'] == G['PAUSED']
    agent.forget(i); assert not jr.file(i).exists(); db.close(); os.chdir(here)
print('PASS gate: single-use permissions, limits, pausing, records, refusals, repeating without a model; stop refused new steps after %.2f ms (median), %.2f ms (95%%), %.2f ms (worst of 40)' % (statistics.median(late), p95, late[-1]))
