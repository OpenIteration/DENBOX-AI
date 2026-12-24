"""The check of the result, continuing a task, and tasks started by voice. No model and no window."""
import ast, json, os, pathlib, re, runpy, sqlite3, sys, tempfile, types
P = pathlib.Path; W = runpy.run_path('agentworker.py'); A = runpy.run_path('agent.py')['Agent']; G = runpy.run_path('gate.py')
v = W['verdict']
assert v('x {"met": "yes", "missing": "", "evidence": "Saved"}')['met'] == 'yes' and v('<think>{"met":"no"}</think>{"met":"unclear"}')['met'] == 'unclear'
for junk in ('', 'yes', '{"met": "certainly"}', '{broken', '{"met": ["yes"]}', '[]'): assert v(junk)['met'] == 'unclear', junk
step = lambda title, state, receipt=None: dict(n=1, name='press', target='', title=title, state=state, **({'receipt': dict(state=receipt)} if receipt else {}))
line = lambda steps, **k: (lambda run: (A.verdict(run, dict(dict(met='yes', missing='', evidence=''), **k)), run['verdict']))(dict(steps=steps))
assert 'support this result' in line([step('Press “A”', 'done', 'verified')])[0] and 'Sent, result not seen: Press “B”' in line([step('Press “B”', 'done', 'unknown')])[0]
# the record outranks the model: never "done" after a refusal or a last try that failed
for s in (step('Press “Send”', 'declined'), step('Press “Send”', 'failed', 'failed')): assert line([s])[1] == 'unclear' and 'Press “Send”' in line([s])[0], line([s])
assert line([step('Type into “T”', 'failed', 'failed'), step('Type into “T”', 'done', 'verified')])[1] == 'yes'
assert 'not everything was reached. The date' in line([], met='no', missing='The date')[0] and line([], met='unclear')[1] == 'unclear' and line([], met='no', missing='a*b* c')[0].count('*') == 2
# what the checker is given is the record and the window, not the model's words
hand = types.SimpleNamespace(page=lambda: ('## Window: X', 'X')); run = dict(steps=[dict(step('Press “A”', 'done', 'unknown'), said='I DID IT ALL')], hand=hand, mode='Computer')
seen = A.evidence(None, run); assert 'Press “A”: sent, result not seen' in seen and '## Window: X' in seen and 'I DID' not in seen
hand.page = lambda: (_ for _ in ()).throw(ValueError('gone')); assert 'could not be read: gone' in A.evidence(None, run)
# continuing: from the record only, of the same kind of task, and never after one that was finished
with tempfile.TemporaryDirectory() as t:
    j = G['Journal'](t + '/j')
    for k, (title, state) in enumerate((('Type into “Title”', 'verified'), ('Press “Add”', None), ('Press “Send”', 'declined'))):
        j.write(7, what='intent', key='7-%d' % k, op='x', title=title, where='Notes', risk='', engine='')
        if state: j.write(7, what='result', key='7-%d' % k, state=state, evidence='', took=0)
    me = types.SimpleNamespace(journal=j, one=lambda r: dict(id=r, mode='Computer', state='stopped', steps=[], answer='')); text = A.before(me, 7, 'Computer')
    assert '“Title” in Notes: done, seen in the window' in text and '“Add” in Notes: sent, but the result was not seen' in text and 'declined: do not try' in text and not A.before(me, 7, 'Browse')
    me.one = lambda r: dict(mode='Computer', state='done'); assert not A.before(me, 7, 'Computer'); me.one = lambda r: None; assert not A.before(me, 7, 'Computer')
# a task by voice needs the call and a pause after it
rx = re.search(r"^TASK=__import__\('re'\)\.compile\((.*),2\|16\)$", P('studio.py').read_text(), re.M); T = re.compile(ast.literal_eval(rx[1]), 2 | 16)
for said, who in (('Computer, open Notes and write milk.', 'computer'), ('Hey computer. Open the calendar', 'computer'), ('Browser: find the weather in Oslo', 'browser'), (' Okay, agent, press show details', 'agent')): assert T.match(said)[1].lower() == who, said
for said in ('Computer science is interesting.', 'What is a computer, really?', 'Computer.', 'computer, ok', 'My computer, the old one, is slow', 'Web design is hard'): assert not T.match(said), said
print('PASS goal check, continuing a task, and the call that starts a task by voice')
