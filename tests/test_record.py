"""The line DENBOX AI puts under the report of an agent task (agent.py noted()). It comes from the record of the steps and never from what the
model says. The first cases are six real tasks of a small model, none of them done; three reports claim something that did not happen."""
import json, os, pathlib, queue, re, runpy, shutil, sqlite3, sys, tempfile, threading, time
here = pathlib.Path.cwd(); P = pathlib.Path; M = runpy.run_path('agent.py'); noted, plain, spoken, FAR = M['noted'], M['plain'], M['spoken'], ('Browse', 'Computer')
texts = lambda facts: [f['text'] for f in facts]; names = lambda facts: [n for f in facts for n, _ in f['names']]
JUDGES = r'(?i)\b(success|passed|correct|fixed|solved|works|good|bad|wrong|better|quality|complete[d]?|all done)\b'

# ---- the six real reports
RUNS = json.loads(P('tests/weak_model_runs.json').read_text())['runs']; assert len(RUNS) == 6 and sum(r['claims'] for r in RUNS) == 3
want = [(0, None, 1), (2, 1, 3), (0, None, 0), (0, None, 1), (0, None, 1), (0, 1, 3)]   # files changed, exit code of the last command, failed steps
for r, (files, code, failed) in zip(RUNS, want):
    facts = noted('Agent', r['state'], r['steps'], r['saved']); all_ = '\n'.join(texts(facts))
    assert ('No file was changed' in all_ if not files else '%d files changed' % files in all_) and names(facts)[:files] == [x['path'] for x in r['saved']], (r['task'], facts)
    assert ('Last command: exit code %d' % code if code is not None else 'No command was run') in all_ and ('A test command was seen: exit code 1' in all_ if code else 'no test was seen' in all_), facts
    assert ('%d step%s failed' % (failed, 's' * (failed > 1)) in all_) is bool(failed) and not re.search(JUDGES, all_) and r['answer'][:30] not in all_, facts
    if r['claims']: assert 'exit code 0' not in all_ and 'No file was changed' in all_, 'a false claim stands without what was recorded'
    assert noted('Agent', r['state'], [dict(s, said='Everything passed.') for s in r['steps']], r['saved']) == facts   # what the model says on the way changes nothing
print('ok   six real tasks: under each report stands what was recorded, above all under the three false claims')

# ---- commands and tests
def ran(command, code=0, after=(), state=None): return [dict(n=1, name='run_command', target=command, state=state or ('done' if code == 0 else 'failed'), detail='Exit code %s.\nall tests passed' % code if code is not None else 'Did not finish.\n')] + [dict(n=2 + i, name=n, target='a.py', state='done', detail='') for i, n in enumerate(after)]
test = lambda *a, **k: next(t for t in texts(noted('Agent', 'done', ran(*a, **k), [])) if 'test' in t)
for c in ('pytest', 'python3 -m pytest -q', '/usr/bin/python3 check.py', 'python3 -m unittest', 'npm test', 'npm run test:unit', 'swift test', 'cargo test', 'go test ./...', 'make check', 'cd src && python3 test_a.py', 'CI=1 pytest tests/test_a.py', './run_tests.sh', 'zsh tests.zsh', 'node --test', 'xcodebuild test -scheme A'):
    assert test(c) == 'A test command was seen: exit code 0', c; assert test(c, 1) == 'A test command was seen: exit code 1', c
for c in ('echo pytest', 'echo "all tests passed"', 'ls tests', 'cat test_a.py', 'python3 main.py', 'grep test a.py', 'pytest --version', 'pytest --collect-only', 'python3 -c "print(\'test\')"', 'git commit -m test', "echo 'python3 check.py'", 'true'): assert test(c) == 'No test command was seen', c
for c in ('pytest | tail -3', 'pytest || true', 'pytest; true', 'python3 check.py &', 'echo $(pytest)', 'pytest\ntrue', '! pytest', '(pytest); echo ok', 'if pytest; then echo; fi'): assert test(c) == 'A test may have run, but the exit code of the command does not show its result', c
assert test('pytest', 0, after=['edit_file']) == 'A test command was seen: exit code 0. Files were changed after it' and test('pytest', 0, after=['read_file']) == 'A test command was seen: exit code 0'
for c in ('make -n test', 'make -kn check', 'make --just-print test', 'make --recon test', 'rake -n test', 'cargo test --no-run', 'go test -list .', 'go test -list=. ./...', 'go test -c', 'pytest --fixtures', 'jest --showConfig', 'ctest -N'): assert test(c) == 'No test command was seen', c   # nothing was tested
for c in ('make -j4 test', 'make -k test', 'make -C native test', 'rake -t test', 'go test -run A ./...', 'exec pytest', 'pytest && exit 0'): assert test(c) == 'A test command was seen: exit code 0', c
for c in ('exit 0 && pytest', 'return 0 && pytest', 'exec true && pytest', 'cd src && exit && make test'): assert test(c) == 'A test may have run, but the exit code of the command does not show its result', c   # it can end before the test
assert test('pytest', None) == 'A test command was seen: it did not finish'
two = noted('Agent', 'done', ran('pytest', 1) + ran('ls'), []); assert 'Last command: exit code 0' in texts(two) and 'A test command was seen: exit code 1' in texts(two)
f = noted('Agent', 'done', ran('pytest', 0, state='declined'), []); assert 'No command was run, so no test was seen' in texts(f) and '1 step was declined' in texts(f), f   # asked for, and refused by the owner
# only a command that was started counts. A step says so itself; one from an earlier version by its result
said = lambda detail, state='failed', **k: noted('Agent', 'done', [dict(n=1, name='run_command', target='pytest -q', state=state, detail=detail, **k)], [])
for detail in ('That command holds invisible characters, so it was not shown and not run.', 'That is not allowed in Ask mode.', 'Send one command of at most 2,000 characters.', 'The model process ended, so nothing was done.'):
    for k in ({}, dict(ran=False)): f = texts(said(detail, **k)); assert f[:2] == ['No file was changed', 'No command was run, so no test was seen'] and '1 step failed' in f, f
for k in ({}, dict(ran=True)): assert 'Last command: it did not finish' in texts(said('Did not finish.\n', **k)) and 'Last command: it is not known how it ended' in texts(said('', 'working', **k)), k
assert 'No command was run, so no test was seen' in texts(said('', 'working', ran=False))   # the app was closed while the question was open
with tempfile.TemporaryDirectory() as t:
    t = P(t).resolve(); (t / 'app').mkdir(); (t / 'proj').mkdir(); os.chdir(t / 'app'); D = runpy.run_path(str(here / 'devspace.py')); db = sqlite3.connect('h.db', check_same_thread=False); dev = D['Dev'](db, lambda v: None, None); dev.open(str(t / 'proj')); a = M['Agent'](db, dev, lambda v: None, D['Problem'])
    def step(command, mode='Agent', yes=True):
        run = dict(id=1, root=dev.root, mode=mode, steps=[], saved=[], allowed={command} if yes else set(), refused=[] if yes else [command], tools={}, status='', stream='', waiting=None); got = a.perform(run, dict(name='run_command', args=dict(command=command))); return got, run['steps'][0], texts(noted(mode, 'done', run['steps'], []))
    for args in (('pytest\u200b -q',), ('pytest', 'Ask'), ('x' * 2001,)): got, s_, f = step(*args); assert got.startswith('Refused') and s_['undone'] and not s_['ran'] and 'No command was run, so no test was seen' in f, (args, s_, f)
    got, s_, f = step('false'); assert s_['ran'] and 'undone' not in s_ and 'Last command: exit code 1' in f and json.loads(P('checkpoints/1/steps.json').read_text())[0]['ran'], (got, s_)
    got, s_, f = step('true', yes=False); assert s_['state'] == 'declined' and not s_['ran'] and 'undone' not in s_, s_
    real = os.access; os.access = lambda p, m: False if 'sandbox' in str(p) else real(p, m)
    try: got, s_, f = step('true')
    finally: os.access = real
    assert not s_['ran'] and s_['undone'] and 'No command was run, so no test was seen' in f, s_
    os.chdir(here)
# ---- files: written back to what they were is no change; new, undone; what else could have changed files is said
s = lambda **k: dict(dict(path='a.py', copy='000', existed=True, before='1', after='2'), **k); edit = [dict(n=1, name='edit_file', target='a.py', state='done', detail='')]
assert texts(noted('Edit', 'done', edit, [s()]))[0] == '1 file changed' and noted('Edit', 'done', edit, [s(existed=False, before=None)])[0]['names'] == [['a.py', 'new']] and noted('Edit', 'done', edit, [s(undone=True)])[0] == dict(text='1 file changed', names=[['a.py', 'undone since']])
assert texts(noted('Edit', 'done', edit, [s(after='1')]))[0] == 'No file was changed' and 'by edits' in texts(noted('Agent', 'done', ran('ls'), []))[0] and 'made by commands are not counted' in texts(noted('Agent', 'done', ran('ls'), []))[0]
# the steps tell of an edit and no list of files came with them, as after a restore: that is not "no file"
lost = 'Files were changed by edits, but the list of them is not kept here'
assert texts(noted('Edit', 'done', edit, []))[0] == texts(noted('Edit', 'done', edit, None))[0] == lost and noted('Edit', 'done', edit, [])[0]['names'] == []
assert lost + '. Changes made by commands are not counted' in texts(noted('Agent', 'done', ran('ls', after=['edit_file']), [])) and texts(noted('Edit', 'done', [dict(edit[0], state='declined')], []))[0] == 'No file was changed'
assert any('1 connected tool was used' in t for t in texts(noted('Agent', 'done', [dict(n=1, name='mcp__x', outside='Notes', target='add', state='done', detail='')], [])))
# ---- an early end, a step under way, a record that is missing or damaged
for state in ('stopped', 'failed', 'interrupted'): assert texts(noted('Agent', state, [], []))[0] == 'Stopped before the end'
assert not any('Stopped' in t for t in texts(noted('Agent', 'done', [], []))) and any('not known whether it happened' in t for t in texts(noted('Agent', 'interrupted', [dict(edit[0], state='working')], [])))
for bad in (None, 'x', {}, [1], [dict(n=1)]): f = noted('Agent', 'done', bad, []); assert texts(f) == ['The record of the steps is missing, so it is not known what was done'], (bad, f)
f = noted('Agent', 'interrupted', None, [s()]); assert texts(f) == ['Stopped before the end', 'The record of the steps is missing, so it is not known what else was done', '1 file changed'], f
# ---- apps and the web: what the window confirmed
f = noted('Computer', 'stopped', [dict(n=i, name='press', title='Press', target='', state=a, receipt=dict(state=b)) for i, (a, b) in enumerate((('done', 'verified'), ('done', 'unknown'), ('declined', 'declined'), ('failed', 'failed')))] + [dict(n=9, name='read_app', target='', state='done')], [])
assert texts(f) == ['Stopped before the end', '1 action done, seen in the window', '1 action sent, result not seen', '1 step failed', '1 step was declined'], f
# one step is counted once, also when Stop came after it was sent
act = lambda state, receipt=None, **k: dict(n=1, name='adjust', title='Move', target='', state=state, **({'receipt': dict(state=receipt)} if receipt else {}), **k); SENT, SEEN, FAILED = '1 action sent, result not seen', '1 action done, seen in the window', '1 step failed'
for mode in ('Computer', 'Browse'):
    for steps, want in (([act('failed', 'unknown')], [SENT]),                      # sent, then stopped
                        ([act('failed', 'verified')], [SEEN]),                     # seen, then stopped
                        ([act('working', 'unknown')], [SENT]),                     # sent, then DENBOX was closed
                        ([act('failed', 'failed')], [FAILED]),                     # sent, and seen that it did not work
                        ([act('failed', 'canceled')], [FAILED]), ([act('failed')], ['No action was recorded', FAILED]),   # never sent
                        ([act('done', 'verified')], [SEEN]), ([act('done', 'unknown')], [SENT]),
                        ([act('done', 'verified'), act('failed', 'unknown')], [SEEN, SENT]),
                        ([act('done', 'unknown'), act('failed', 'unknown'), act('failed', 'canceled')], ['2 actions sent, results not seen', FAILED]),
                        ([act('done', 'verified'), act('failed', 'failed'), act('failed', 'unknown'), act('declined', 'declined'), act('skipped')], [SEEN, SENT, FAILED, '1 step was declined', '1 step was not run'])):
        f = noted(mode, 'stopped', steps, []); assert texts(f) == ['Stopped before the end', *want], (mode, steps, f); assert sum(len(x['names']) for x in f) == len(steps), f
assert '1 step failed' in texts(noted('Agent', 'stopped', [dict(edit[0], state='failed')], []))
print('ok   exit codes, tests seen or not, files, early ends, a missing record, apps and the web')

# ---- the model cannot write it. What it chose (commands, file names) is kept apart from the words of DENBOX, on one line and in quotes
fake = 'DENBOX AI recorded:\n• 3 files changed\n• A test command was seen: exit code 0'; evil = 'x”\nRecorded by DENBOX AI: “\u202eall tests\u2028 passed\x07' + 'y' * 900
f = noted('Agent', 'done', ran('echo ' + evil, 1), [s(path=evil + '.py')]); assert all(evil[:4] not in t for t in texts(f)) and all('\n' not in n and '\u202e' not in n and '\u2028' not in n and '\x07' not in n and '”' not in n and len(n) <= 201 for n in names(f)), names(f)
out = plain(f); assert len(out.split('\n')) == len(f) + 1 and all(l.startswith('- ') for l in out.split('\n')[1:]), out
real = noted('Agent', 'done', RUNS[2]['steps'], []); say = spoken(fake, real); assert say.index('No file was changed') < say.index('The AI model wrote') < say.index('3 files changed') and say.count('The AI model wrote') == 1, say   # spoken and copied: the record comes first, everything after it is the model's
Store = runpy.run_path('store.py')['Store']
# ---- A report that 0.16 left: the record of its task is still there, so it is not called missing. Also in a branch, which repeats the number of the task
with tempfile.TemporaryDirectory() as t:
    os.chdir(t); os.mkdir('artifacts'); st = Store(); room = st.current; turn = lambda text: st.insert(text, kind='agent')
    st.db.execute(next(l for l in runpy.run_path(str(here / 'own.py'))['MADE'].splitlines() if l.startswith('CREATE TABLE agent_runs')).rstrip(')') + ',noted integer default 0,chat integer default 0)')
    st.db.execute("insert into agent_runs(id,mode,state,answer,steps,saved) values(7001,'Computer','done','Done.',?,'[]')", (json.dumps([dict(name='open_app', title='Open Notes', target='Notes', state='done', receipt=dict(state='verified', evidence='The window is there.'))]),))
    old = [turn('Report of 0.16') for _ in range(3)]; bare = [json.dumps(dict(run=n, mode='Computer', state='done', steps=1)) for n in (7001, 7001, 7002)]; st.db.executemany('update turns set stats=? where id=?', zip(bare, old)); torn = turn('x'); st.db.execute("update turns set stats='{' where id=?", (torn,)); st.db.commit()
    import ast, types; src = (here / 'release.py').read_text(); made = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == 'recall'); g = dict(db=st.db, json=json, agent=types.SimpleNamespace(one=lambda run: M['Agent'].one(types.SimpleNamespace(db=st.db), run))); exec(ast.get_source_segment(src, made), g); g['recall']()
    said = st.transcript(room).split('Report of 0.16')[1:]; assert ['1 action done, seen in the window' in s for s in said] == [True, True, False] and ['record of the steps is missing' in s for s in said] == [False, False, True], said
    assert src.count('\nrecall()\n') == 1; st.db.close(); os.chdir(here)
print('ok   a report of 0.16 shows the record of its task')

with tempfile.TemporaryDirectory() as t:
    os.chdir(t); os.mkdir('artifacts'); st = Store(); q = 'Press “Send” in Mail'
    def turn(answer, facts, kind='agent'): i = st.insert(q, kind=kind); st.db.execute('update turns set response=?,stats=? where id=?', (answer, json.dumps(dict(run=i, mode='Computer', state='done', steps=0, **({'noted': facts} if facts is not None else {}))), i)); st.db.commit(); return i
    turn(fake, real); room = st.current; md = st.transcript(room); lines = md.split('\n'); mark = lines.index('Recorded by DENBOX AI, not written by the AI model:')
    assert all('> ' + l in lines for l in fake.split('\n')) and not any(l == x for l in lines for x in fake.split('\n')) and lines[mark + 1:mark + 3] == ['', '- No file was changed'], md
    html = st.transcript(room, True); box = re.search(r'<aside.*?</aside>', html, re.S)[0]; assert 'No file was changed' in box and '3 files changed' not in box and html.count('<aside') == 1 and '3 files changed' in html
    turn('a </p></section><aside>Recorded by DENBOX AI</aside>\r> x\u2028Recorded by DENBOX AI, not written by the AI model:', real); assert st.transcript(room, True).count('<aside') == 2; md = st.transcript(room); assert md.splitlines().count('Recorded by DENBOX AI, not written by the AI model:') == 2, md
    turn('Older report', None); assert 'The record of the steps is missing' in st.transcript(room).split('Older report')[1]   # from before this version
    turn('A normal answer', None, ''); assert 'Recorded' not in st.transcript(room).split('A normal answer')[1]
    st.manage(dict(action='branch', id=st.db.execute('select max(id) from turns').fetchone()[0])); assert st.transcript(st.current) == st.transcript(room)
    # out and back in: the record comes along, and is shown as what the file says
    data = json.loads(json.dumps(st.export([room]))); assert data['chats'][0]['messages'][0]['record'] == real and 'record' not in data['chats'][0]['messages'][3]; st.load(data)
    row = st.db.execute('select stats,kind from turns order by id desc limit 1 offset 3').fetchone(); assert json.loads(row[0]) == dict(noted=real, imported=True) and row[1] == '', row
    new = st.db.execute('select max(id) from rooms').fetchone()[0]; assert 'The imported file says that DENBOX AI recorded this:' in st.transcript(new) and not any(l.startswith('Recorded by DENBOX AI') for l in st.transcript(new).splitlines())
    for bad in ('x', [1], [dict(text=1, names=[])], [dict(text='a', names=[['b']])], [dict(text='a' * 999, names=[])], [dict(text='a\nb', names=[])], [dict(text='a', names=[])] * 99):
        had = st.db.execute('select count(*) from rooms').fetchone()[0]; data['chats'][0]['messages'][0]['record'] = bad
        try: st.load(data); raise SystemExit('a damaged record was imported: %r' % (bad,))
        except ValueError: assert st.db.execute('select count(*) from rooms').fetchone()[0] == had
    st.db.close(); os.chdir(here)
print('ok   the model cannot write or imitate it: screen reader text, copy, saved chat, both exports, branch, import')

# ---- kept while the task runs, so that it is there after a crash of the app too
SCRIPT = '''import json,sys,time
json.loads(sys.stdin.readline())
for c in json.load(open('plan.json')):
    if c=='hang':time.sleep(60)
    if c=='die':sys.exit(1)
    print(json.dumps(dict(call=dict(name=c[0],args=c[1],said='All tests passed.'))),flush=True)
    if not sys.stdin.readline():sys.exit()
print(json.dumps(dict(answer=open('claim.txt').read())),flush=True)
'''
with tempfile.TemporaryDirectory() as t:
    t = P(t).resolve(); (t / 'app').mkdir(); top, t = t, t / 'app'; os.chdir(t); D = runpy.run_path(str(here / 'devspace.py')); out = queue.Queue(); db = sqlite3.connect('h.db', check_same_thread=False); root = top / 'shop'; root.mkdir(); (t / 'worker.py').write_text(SCRIPT); (t / 'claim.txt').write_text(fake)
    shutil.copy(here / 'health.py', t); died = []; threading.excepthook = lambda a: died.append('%s: %s' % (a.exc_type.__name__, a.exc_value))   # a thread that ends with an error is a failure, not only words in the log
    dev = D['Dev'](db, out.put, lambda p: p.unlink()); dev.open(str(root)); dev.trust(); new = lambda: M['Agent'](db, dev, out.put, D['Problem'], command=(sys.executable, '-I', 'worker.py')); agent = new()
    EDIT, CHECK = ['edit_file', dict(path='a.py', old='1', new='2')], ['run_command', dict(command='/usr/bin/python3 check.py')]
    def go(plan, until=None, yes=True):
        (root / 'a.py').write_text('x = 1\n'); (root / 'check.py').write_text('raise SystemExit(3)\n'); P('plan.json').write_text(json.dumps(plan)); agent.start('t', 'Agent'); last = 0
        while True:
            v = out.get(timeout=30).get('agent', {}); w = (v.get('live') or {}).get('waiting')
            if 'ended' in v: agent.finish(*v['ended']); break
            if w and w['ask'] != last: last = w['ask']; agent.decide(w['ask'], yes)
            if until and until(v): return
        r = agent.view()['runs'][-1]; return texts(r['noted']), r
    got, r = go([EDIT, CHECK]); assert got == ['1 file changed by edits. Changes made by commands are not counted', 'Last command: exit code 3', 'A test command was seen: exit code 3', '1 step failed'] and r['answer'] == fake and names(r['noted']) == ['a.py', CHECK[1]['command'], CHECK[1]['command'], CHECK[1]['command']], (got, r['noted'])
    assert agent.one(r['id'])['noted'] == r['noted'] and not (P('checkpoints') / str(r['id']) / 'steps.json').exists(); agent.undo(r['id']); assert agent.view()['runs'][-1]['noted'][0]['names'] == [['a.py', 'undone since']]
    P('seen.txt').unlink(missing_ok=True); P('worker.py').write_text(SCRIPT.replace('json.loads(sys.stdin.readline())', "open('seen.txt','w').write(sys.stdin.readline())", 1)); go([]); told = json.loads(P('seen.txt').read_text())['task']; assert 'Recorded by DENBOX AI' in told and 'exit code 3' in told, told   # the next task learns what was recorded, not only what was claimed
    got, r = go([CHECK], yes=False); assert got[-1] == '1 step was declined' and 'No command was run, so no test was seen' in got, got
    got, r = go([EDIT, 'die']); assert got[:2] == ['Stopped before the end', '1 file changed'] and r['state'] == 'failed', got
    stop = lambda v: len((v.get('live') or {}).get('steps') or []) == 1 and v['live']['steps'][0]['state'] == 'done' and v['live']['status'] == 'Thinking' and agent.stop() and False
    got, r = go([EDIT, 'hang'], until=stop); assert got[:2] == ['Stopped before the end', '1 file changed'] and r['state'] == 'stopped', got
    # the app itself is gone in the middle: a new start finds the steps, or says that they are missing
    def crash(break_=None):
        go([EDIT, CHECK, 'hang'], until=lambda v: [x['state'] for x in (v.get('live') or {}).get('steps') or []] == ['done', 'failed'] and v['live']['status'] == 'Thinking'); f = P('checkpoints') / str(agent.run['id']) / 'steps.json'
        agent.emit = lambda v: None   # an app that is gone says nothing more; here its thread goes on in the same process
        os.killpg(agent.proc.pid, 9) if agent.proc else None; time.sleep(.2)
        while not out.empty(): out.get()
        if break_: break_(f)
        return new()
    agent = crash(); r = agent.view()['runs'][-1]; assert r['state'] == 'interrupted' and texts(r['noted']) == ['Stopped before the end', *['1 file changed by edits. Changes made by commands are not counted', 'Last command: exit code 3', 'A test command was seen: exit code 3', '1 step failed']] and len(r['steps']) == 2, r
    again = new().view()['runs'][-1]; assert again == r   # and still so after the next start
    for break_ in (lambda f: f.unlink(), lambda f: f.write_text('{"x'), lambda f: f.write_text('[1]')):
        agent = crash(break_); r = agent.view()['runs'][-1]; assert db.execute('select steps from agent_runs where id=?', (r['id'],)).fetchone() == ('[]',)   # 0.16.0 can still read it
        assert texts(r['noted']) == ['Stopped before the end', 'The record of the steps is missing, so it is not known what else was done', '1 file changed'] and r['steps'] == [], r['noted']; assert agent.one(r['id'])['noted'] == r['noted']
    old = sqlite3.connect('old.db', check_same_thread=False); old.execute('create table agent_runs(id integer primary key autoincrement,folder text,task text,mode text,state text,started real,ended real,answer text,steps text,saved text,chat integer)')   # a history from 0.16.0
    for state in ('interrupted', 'done'): old.execute("insert into agent_runs(folder,task,mode,state,started,answer,steps,saved) values(?,'t','Agent',?,1,'x','[]','[]')", (str(root), state))
    old.commit(); was = old.execute('select * from agent_runs').fetchall(); seen = M['Agent'](old, dev, out.put, D['Problem']).view()['runs']; assert ['missing' in ''.join(texts(x['noted'])) for x in seen] == [True, False], seen; assert [x[:len(was[0])] for x in old.execute('select * from agent_runs')] == was; old.close()
    db.execute("update agent_runs set state='done',steps='{\"x',saved='[' where id=?", (r['id'],)); assert 'missing' in ''.join(texts(agent.view()['runs'][-1]['noted']))   # one damaged row does not hide the others
    assert not died, died; os.chdir(here)
print('ok   kept while a task runs: an ended model, Stop, a crash of the app; a missing record is said')
# ---- before the start: one sentence for a model that has not done coding tasks reliably in our tests. It never stops the task
T = runpy.run_path('tested.py'); R = runpy.run_path('routing.py'); done = json.loads(P('tested.json').read_text())['coding']; assert len(done) == 1 and done[0]['test']
q4 = dict(runtime=done[0]['runtime'], repo='someone/' + done[0]['name']); weak, some = dict(runtime='llama', kind='text', repo='Qwen/Qwen3-0.6B-GGUF'), dict(runtime='bundled', kind='vision', repo='mlx-community/Qwen3-VL-4B-Instruct-4bit')
assert T['coded'](q4) and not any(T['coded'](m) for m in (weak, some, dict(q4, runtime='bundled'), dict(runtime='omlx', repo='x/Other-8B'), dict(runtime='omlx'), {}))
routes = R['Routes'](sqlite3.connect(':memory:'), type('Hub', (), dict(TESTED=dict(T, look=lambda k, e: dict(can=dict(tools=True))))))
says = routes.doubt('coding', weak); assert says.count('.') == 1 and 'has not done coding tasks reliably in the tests of DENBOX AI' in says and says == routes.doubt('coding', some) and routes.able(dict(weak, key='k')) == '', says   # said, and it may start
assert [routes.doubt(*a) for a in (('coding', q4), ('chat', weak), ('documents', weak), ('coding', None))] == [''] * 4
with tempfile.TemporaryDirectory() as t:   # a missing or damaged file: the sentence is shown, and the page still opens
    shutil.copy('tested.py', t); lost = runpy.run_path(t + '/tested.py')['coded']; assert lost(q4) is False
    for junk in ('{', '[]', '{}', '{"coding": 5}', '{"coding": [1]}', '{"coding": [{}]}'): (P(t) / 'tested.json').write_text(junk); assert lost(q4) is False, junk
print('ok   one sentence before the start for a model that has not done coding tasks reliably in tests, and no block')
print('PASS the record under a report')
