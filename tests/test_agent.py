"""Coding agent permissions, checkpoints and sandbox. A script plays the model and asks for things it must not get."""
import json, os, pathlib, queue, runpy, shutil, sqlite3, subprocess, sys, tempfile, threading, time
here = os.getcwd()
D = runpy.run_path('devspace.py'); Dev, Problem = D['Dev'], D['Problem']; M = runpy.run_path('agent.py'); Agent = M['Agent']
W = runpy.run_path('agentworker.py'); P = pathlib.Path
assert W['parse']('ok<tool_call>\n<function=edit_file>\n<parameter=path>\na.py\n</parameter>\n<parameter=old>\n  x = 1\n\n</parameter>\n<parameter=new>\n  if a<b: "</tool_call>"\n</parameter>\n</function>\n</tool_call>') == ('edit_file', {'path': 'a.py', 'old': '  x = 1\n', 'new': '  if a<b: "</tool_call>"'})
assert W['parse']('<tool_call>\n<function=read_file>\n<parameter=path>\na') is None
assert not {'edit_file', 'create_file', 'run_command'} & {t['function']['name'] for m in ('Ask', 'Plan') for t in W['MODES'][m][0]}
assert 'run_command' not in {t['function']['name'] for t in W['MODES']['Edit'][0]}
for s in ('.env', 'a/.env.local', 'id_rsa', 'k/server.pem', '.ENV', 'secrets.yml'): assert M['secret'](s), s
for s in ('.env.example', 'environment.py', 'keyboard.js', 'src/a.py'): assert not M['secret'](s), s
FAKE = '''import json,sys
job=json.loads(sys.stdin.readline());out=[]
for c in json.load(open("script.json")):
    if c=="hang":
        import time;print(json.dumps(dict(status="busy")),flush=True);time.sleep(60)
    print(json.dumps(dict(call=dict(name=c[0],args=c[1]))),flush=True);line=sys.stdin.readline()
    if not line:sys.exit()
    out.append(json.loads(line)["result"]);json.dump(out,open("results.json","w"))
print(json.dumps(dict(answer="finished")),flush=True)
'''
with tempfile.TemporaryDirectory() as t:
    t = P(t).resolve(); os.chdir(t); P('fake.py').write_text(FAKE); root = t / 'proj'; (root / 'src').mkdir(parents=True); (t / 'binned').mkdir()
    (t / 'outside.txt').write_text('outside'); (root / 'src/a.py').write_text('x = 1\ny = 2\n'); (root / '.env').write_text('TOKEN=hunter2\n'); (root / 'notes.txt').symlink_to(root / '.env'); (root / 'win.txt').write_bytes(b'one\r\ntwo\r\n')
    out = queue.Queue(); db = sqlite3.connect('h.db', check_same_thread=False)
    dev = Dev(db, out.put, lambda p: shutil.move(str(p), str(t / 'binned' / p.name))); dev.open(str(root))
    agent = Agent(db, dev, out.put, Problem, command=(sys.executable, '-I', 'fake.py'))
    def play(mode, script, answers=(), **k):
        """Runs a script of requests. `answers` reply to the approval questions in order."""
        P('script.json').write_text(json.dumps(script)); P('results.json').unlink(missing_ok=True); answers = list(answers); asked = []
        agent.start('a task', mode, **k); last = 0
        while True:
            v = out.get(timeout=30).get('agent', {})
            if 'ended' in v: agent.finish(*v['ended']); break
            w = v.get('live', {}).get('waiting')
            if w and w['ask'] != last:
                last = w['ask']; asked.append(w); a = answers.pop(0)
                assert not agent.decide(w['ask'] - 1, True)  # an answer to another question counts for nothing
                if a == 'stop': agent.stop()
                else: assert agent.decide(w['ask'], *a)
        assert not answers, answers
        return json.loads(P('results.json').read_text()) if P('results.json').exists() else [], asked, agent.view()['runs'][-1]
    def no(f, *a, says='', **k):
        try: f(*a, **k)
        except Problem as e: assert says in str(e), str(e); return
        raise AssertionError('allowed')

    # trust and unsaved files come first
    no(agent.start, 'x', 'Edit', says='Trust'); dev.trust(); no(agent.start, 'x', 'Agent', unsaved=1, says='Save'); no(agent.start, 'x', 'Autonomous'); no(agent.start, ' ', 'Ask')

    # reading modes cannot change anything, whatever is asked for
    bad = [['edit_file', dict(path='src/a.py', old='x = 1', new='x = 9')], ['create_file', dict(path='b.py', content='')], ['run_command', dict(command='touch ran')], ['format_disk', {}]]
    for mode in ('Ask', 'Plan'):
        r, asked, run = play(mode, bad + [['list_files', dict(path='.')], ['read_file', dict(path='src/a.py')], ['search', dict(text='y = ')]])
        assert all(x.startswith('Refused') for x in r[:4]) and not asked and 'src/' in r[4] and r[5] == 'x = 1\ny = 2\n' and r[6] == 'src/a.py:2: y = 2', r
        assert run['state'] == 'done' and not run['saved'] and sorted(os.listdir(root)) == ['.env', 'notes.txt', 'src', 'win.txt']

    # outside paths, Git's files and secrets are refused even in the strongest mode
    r, asked, _ = play('Agent', [['read_file', dict(path=p)] for p in ('../outside.txt', '/etc/hosts', '.env', 'notes.txt', 'src/../.env', './.env')] + [['create_file', dict(path=p, content='x')] for p in ('../new', '.git/hooks/pre-commit', '.env.local', 'src/a.py')] + [['edit_file', dict(path='notes.txt', old='TOKEN', new='x')], ['search', dict(text='hunter2')]])
    assert all(x.startswith('Refused') for x in r[:11]), r; assert 'hunter2' not in json.dumps(r) and r[11] == 'Nothing found.' and not asked

    # Edit mode asks for each change and takes no for an answer
    r, asked, run = play('Edit', [['edit_file', dict(path='src/a.py', old='x = 1', new='x = 9')], ['edit_file', dict(path='src/a.py', old='y = 2', new='y = 3')], ['edit_file', dict(path='src/a.py', old='zzz', new='')], ['run_command', dict(command='true')]], [(False, False, 'keep x'), (True,)])
    assert 'declined' in r[0] and 'keep x' in r[0] and r[1].startswith('Written') and 'not found' in r[2] and r[3].startswith('Refused'); assert (root / 'src/a.py').read_text() == 'x = 1\ny = 3\n' and '-x = 1\n+x = 9' in asked[0]['diff'] and len(asked) == 2

    # Agent mode writes with a checkpoint; undo restores, spares later edits and bins new files
    r, asked, run = play('Agent', [['edit_file', dict(path='src/a.py', old='x = 1', new='x = 5')], ['edit_file', dict(path='src/a.py', old='y = 3', new='y = 6')], ['create_file', dict(path='new/b.py', content='b')], ['edit_file', dict(path='win.txt', old='two', new='TWO')]])
    assert not asked and (root / 'src/a.py').read_text() == 'x = 5\ny = 6\n' and (root / 'new/b.py').read_text() == 'b\n' and (root / 'win.txt').read_bytes() == b'one\r\nTWO\r\n'
    (root / 'win.txt').write_bytes(b'mine\r\n'); u = agent.undo(run['id']); assert u['kept'] == ['win.txt'] and (root / 'src/a.py').read_text() == 'x = 1\ny = 3\n' and not (root / 'new/b.py').exists() and (t / 'binned/b.py').exists() and (root / 'win.txt').read_bytes() == b'mine\r\n'
    assert agent.undo(run['id'])['done'] == []

    # commands: every one asks, a repeat may be allowed, and nothing escapes the sandbox
    home = P.home(); esc = ['echo bad > ../outside.txt', 'echo bad > "%s/denbox-escape"' % home, 'ls "%s/Documents"' % home, 'cat .env', 'curl -sS -m 3 https://example.com', 'open -a Calculator', '/usr/bin/osascript -e 1', 'mkdir -p .git/hooks', 'kill -0 %d' % os.getpid(), 'security list-keychains', 'ln -s .. up; echo bad > up/outside.txt', 'sandbox-exec -p "(version 1)(allow default)" touch ../escaped']
    r, asked, run = play('Agent', [['run_command', dict(command='echo hi; echo $HOME > /dev/null; python3 -c "print(6*7)" > made.txt; cat made.txt')], ['run_command', dict(command='exit 3')], ['run_command', dict(command='exit 3')], ['run_command', dict(command='touch no')]] + [['run_command', dict(command=c)] for c in esc], [(True,), (True, True), (False,)] + [(True,)] * len(esc))
    assert r[0] == 'Exit code 0.\nhi\n42' and 'code 3' in r[1] and 'code 3' in r[2] and 'declined' in r[3] and not (root / 'no').exists() and len(asked) == 3 + len(esc), r[:4]
    for c, x in zip(esc, r[4:]): assert not x.startswith('Exit code 0.'), (c, x)
    assert (t / 'outside.txt').read_text() == 'outside' and not (home / 'denbox-escape').exists() and not (t / 'escaped').exists() and 'hunter2' not in json.dumps(r)
    r, _, _ = play('Agent', [['run_command', dict(command='(sleep 71 &) ; echo started')], ['run_command', dict(command='yes | head -c 300000')]], [(True,), (True,)]); assert 'left out' in r[1] and len(r[1]) < 17000
    time.sleep(.3); assert subprocess.run(['pgrep', '-f', '^sleep 71$'], capture_output=True).returncode, 'background command survived'

    r, asked, _ = play('Agent', [['run_command', dict(command='touch no')]] * 3, [(False,)]); assert len(asked) == 1 and not (root / 'no').exists()

    # stopping while a question is open, while the model works, and a crash
    r, _, run = play('Agent', [['run_command', dict(command='touch no')]], ['stop']); assert run['state'] == 'stopped' and not (root / 'no').exists()
    P('script.json').write_text('["hang"]'); agent.start('x', 'Ask'); no(agent.start, 'y', 'Ask', says='already'); time.sleep(.5); began = time.time(); agent.stop()
    while 'ended' not in (v := out.get(timeout=10).get('agent', {})): pass
    agent.finish(*v['ended']); assert time.time() - began < 5 and not agent.busy()
    P('script.json').write_text(json.dumps([['edit_file', dict(path='src/a.py', old='x = 1', new='x = 7')], 'hang'])); agent.start('x', 'Agent'); time.sleep(1); assert 'x = 7' in (root / 'src/a.py').read_text()
    agent.stop(); again = Agent(db, dev, out.put, Problem); run = again.view()['runs'][-1]; assert run['state'] == 'interrupted' and run['saved'] == [['src/a.py', True, False]]
    again.undo(run['id']); assert (root / 'src/a.py').read_text() == 'x = 1\ny = 3\n'; again.forget(run['id']); assert not (t / 'checkpoints' / str(run['id'])).exists()
    # Browse and Computer need no folder, see nothing of the project, and put each question to the owner.
    class Declined(Exception): pass
    class Hand:
        log = []
        def __init__(self, stop, ask): self.ask = ask
        def busy(self, text): self.log.append('busy'); self.words = Hand.words = text
        def done(self): self.log.append('done')
        def act(self, name, args):
            if name not in ('open_page', 'click'): raise type('Trouble', (Exception,), {})('There is no such tool.')
            ok, every, note = self.ask(title='Open it?', sent='x', note='', yes='Allow', always=None)
            if not ok: raise Declined('The owner declined.')
            return 'PAGE [1 link "Next"]', 'Page', {}   # a number counts only if it is in the newest text
    bare = Dev(db, out.put, None); far = Agent(db, bare, out.put, Problem, command=(sys.executable, '-I', 'fake.py'), far={'Browse': Hand})
    try: far.start('x', 'Agent'); raise AssertionError('ran without a folder')
    except Problem: pass
    P('script.json').write_text(json.dumps([['read_file', dict(path='src/a.py')], ['run_command', dict(command='ls')], ['open_page', dict(address='https://a.example')], ['click', dict(number='1')]])); far.start('look', 'Browse'); replies = [(True, False), (False, False)]; seen = []; end = time.time() + 20
    while far.run and time.time() < end:
        w = far.run['waiting']
        if w and w['ask'] not in seen: seen.append(w['ask']); assert w['kind'] == 'step'; far.decide(w['ask'], *replies.pop(0))
        while not out.empty():
            v = out.get()
            if 'agent' in v and 'ended' in v['agent']: far.finish(*v['agent']['ended'])
        time.sleep(.02)
    res = json.loads(P('results.json').read_text()); run = far.view()['runs'][-1]; assert all('no such tool' in r for r in res[:2]) and res[2] == 'PAGE [1 link "Next"]' and 'declined' in res[3], res
    assert [s['state'] for s in run['steps']] == ['failed', 'failed', 'done', 'declined'] and run['mode'] == 'Browse' and Hand.log == ['busy', 'done'], (run, Hand.log)
    # the key on the banner is the one that works there: ⌘. in the browser window, ⌃⌥⌘. everywhere else
    assert '⌘.' in Hand.words and '⌃' not in Hand.words, Hand.words
    script = P('script.json').read_text(); P('script.json').write_text(json.dumps([['use_app', dict(app='Garden Notes')]])); Hand.log.clear(); far.far['Computer'] = Hand; far.start('look', 'Computer')
    while 'ended' not in (v := out.get(timeout=20).get('agent', {})): pass
    P('script.json').write_text(script)
    far.finish(*v['ended']); assert 'Stop: ⌃⌥⌘.' in Hand.words, Hand.words
    # Stop also ends what is under way in the other program, at once and not only when the step returns
    class Long(Hand):
        halted = threading.Event()
        def halt(self): self.halted.set()
        def act(self, name, args): began = time.time(); self.halted.wait(10); self.log.append(time.time() - began); raise type('Trouble', (Exception,), {})('Stopped.')
    Hand.log.clear(); far.far['Browse'] = Long; far.start('look', 'Browse'); time.sleep(.6); began = time.time(); far.stop(); assert Long.halted.is_set() and time.time() - began < 4
    while 'ended' not in (v := out.get(timeout=10).get('agent', {})): pass
    far.finish(*v['ended']); assert far.view()['runs'][-1]['state'] == 'stopped' and Hand.log[1] < 5, Hand.log
    for m in ('Browse', 'Computer'): assert not {t['function']['name'] for t in W['MODES'][m][0]} & {'read_file', 'list_files', 'search', 'edit_file', 'create_file', 'run_command'}
    os.chdir(here)
print('PASS agent modes, approvals, secrets, checkpoints, undo, stop, crash recovery and command sandbox')
