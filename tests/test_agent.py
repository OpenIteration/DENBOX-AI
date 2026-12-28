"""Coding agent permissions, checkpoints and sandbox. A script plays the model and asks for things it must not get."""
import json, os, pathlib, queue, runpy, shutil, signal, sqlite3, subprocess, sys, tempfile, threading, time
here = os.getcwd()
D = runpy.run_path('devspace.py'); Dev, Problem = D['Dev'], D['Problem']; M = runpy.run_path('agent.py'); Agent = M['Agent']
W = runpy.run_path('agentworker.py'); P = pathlib.Path
assert W['parse']('ok<tool_call>\n<function=edit_file>\n<parameter=path>\na.py\n</parameter>\n<parameter=old>\n  x = 1\n\n</parameter>\n<parameter=new>\n  if a<b: "</tool_call>"\n</parameter>\n</function>\n</tool_call>') == ('edit_file', {'path': 'a.py', 'old': '  x = 1\n', 'new': '  if a<b: "</tool_call>"'})
assert W['parse']('<tool_call>\n<function=read_file>\n<parameter=path>\na') is None
assert not {'edit_file', 'create_file', 'run_command'} & {t['function']['name'] for m in ('Ask', 'Plan') for t in W['MODES'][m][0]}
assert 'run_command' not in {t['function']['name'] for t in W['MODES']['Edit'][0]}
for s in ('.env', 'a/.env.local', 'id_rsa', 'k/server.pem', '.ENV', 'secrets.yml'): assert M['secret'](s), s
for s in ('.env.example', 'environment.py', 'keyboard.js', 'src/a.py'): assert not M['secret'](s), s
for s in ('\u017fecrets.json', 'credential\u017f', '.\uff45nv', 'server.\u212aey', '\u017fecrets.json/x'): assert M['secret'](s), s   # other letters that a disk takes for the same ones
# one list of names for the agent and for connected programs; a Git folder's settings can hold an address with a password
MORE = ('.git-credentials', '.git/config', 'sub/.git/config', 'service-account-7.json', 'serviceAccountKey.json', 'secrets-prod.env', 'secrets_prod.yml', 'credentials-prod.json', 'release.keystore', 'android/app.jks', 'known_hosts')
for s in MORE: assert M['secret'](s), s
E = runpy.run_path('extend.py'); assert all(M[n] == E[n] for n in ('DATA', 'PRIVATE', 'SAMPLES', 'PUBLIC')) and M['CLOSED'] == E['SECRET']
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
    t = P(t).resolve(); (t / 'app').mkdir(); shutil.copy('health.py', t / 'app'); os.chdir(t / 'app'); P('fake.py').write_text(FAKE); root = t / 'proj'; (root / 'src').mkdir(parents=True); (t / 'binned').mkdir()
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

    # the same file under another spelling is the same file: for what is closed, and for Undo
    kept = {n: 'a made-up value' for n in ('secrets.json', 'credentials')}; [(root / n).write_text(x) for n, x in kept.items()]; (root / 'a.txt').write_text('one\ntwo\n'); other = ('\u017fecrets.json', 'SECRETS.json', 'credential\u017f')
    r, _, run = play('Agent', [[tool, dict(path=n, old='made-up', new='x', content='x')] for n in other for tool in ('read_file', 'edit_file', 'create_file')])
    assert all(x.startswith('Refused') and 'made-up' not in x for x in r) and all((root / n).read_text() == x for n, x in kept.items()) and not run['saved'], r
    assert M['closed'](root, root / 'secrets.json') and not M['closed'](root, root / 'a.txt')
    if (root / 'A.txt').exists():   # a disk that takes both for one name
        r, _, run = play('Agent', [['edit_file', dict(path='a.txt', old='one', new='ONE')], ['edit_file', dict(path='A.txt', old='two', new='TWO')]]); assert (root / 'a.txt').read_text() == 'ONE\nTWO\n' and len(run['saved']) == 1, (r, run['saved'])
        u = agent.undo(run['id']); assert u['done'] == ['a.txt'] and not u['kept'] and (root / 'a.txt').read_text() == 'one\ntwo\n', (u['done'], u['kept'], (root / 'a.txt').read_text())
        # a record of an earlier version, with one entry for each spelling
        sha = lambda x: __import__('hashlib').sha256(x.encode()).hexdigest(); texts = ('one\ntwo\n', 'ONE\ntwo\n', 'ONE\nTWO\n'); P('checkpoints/%d' % run['id'], '001').write_text(texts[1]); (root / 'a.txt').write_text(texts[2])
        db.execute('update agent_runs set saved=? where id=?', (json.dumps([dict(path=n, copy='00%d' % i, existed=True, before=sha(texts[i]), after=sha(texts[i + 1])) for i, n in enumerate(('a.txt', 'A.txt'))]), run['id']))
        u = agent.undo(run['id']); assert u['done'] == ['a.txt', 'A.txt'] and not u['kept'] and (root / 'a.txt').read_text() == texts[0], (u['done'], u['kept'])
    [(root / n).unlink() for n in (*kept, 'a.txt')]

    # half a character from the model: the task ends like any other, in the record and in the chat that waits for it
    import ast, types; half = json.loads('"All done \\ud83d"'); said = []; cut = [n for n in ast.parse((P(here) / 'release.py').read_text()).body if isinstance(n, ast.FunctionDef) and n.name == 'agentdone']; assert len(cut) == 1
    db.execute('create table turns(id integer primary key,response text,files text,stats text)'); db.execute('insert into turns(id) values(1)'); db.commit()
    def putanswer(i, *row): db.execute('update turns set response=?,files=?,stats=? where id=?', (*row, i)); db.commit()
    env = dict(agent=agent, agents=M, db=db, json=json, store=types.SimpleNamespace(Error=sqlite3.Error, diskfull=lambda e: False, FULL=''), traceback=types.SimpleNamespace(print_exc=lambda: None), AppHelper=types.SimpleNamespace(callLater=lambda *a: said.append('later')), send=said.append, history=lambda: said.append('history'), keepanswer=putanswer)
    exec(compile(ast.Module(cut, []), 'release.py', 'exec'), env)
    def ends_with(answer):
        P('fake.py').write_text(FAKE.replace('answer="finished"', 'answer=json.loads(%r)' % json.dumps(answer))); P('script.json').write_text(json.dumps([['read_file', dict(path='src/' + half)]])); agent.start('a task', 'Ask'); agent.run['turn'] = 1
        while 'ended' not in (v := out.get(timeout=30).get('agent', {})): pass
        assert M['sound'](v['ended'][1]) == v['ended'][1] and all(M['sound'](x) == x for x in v['ended'][0]['steps']), v['ended']   # already in the task itself
        env['agentdone'](*v['ended']); P('fake.py').write_text(FAKE); more = [out.get(timeout=5) for _ in range(out.qsize())]; assert any('done' in v.get('agent', {}) for v in more), more; return v['ended'][0]['id']
    n = ends_with(half); assert db.execute('select state,answer from agent_runs where id=?', (n,)).fetchone() == ('done', 'All done \ufffd') and db.execute('select response from turns').fetchone() == ('All done \ufffd',) and said == ['history'], said
    db.execute('update turns set response=null'); ends_with('Two halves: \ud83d\ude00'); assert db.execute('select response from turns').fetchone()[0] == 'Two halves: \U0001f600' and M['sound']({'\ud83d': ['a\ude00', 5, None]}) == {'\ufffd': ['a\ufffd', 5, None]}
    # whatever goes wrong while the record is saved, the page is told that the task is over, and the chat gets its answer
    db.execute('update turns set response=null'); db.commit()
    run = dict(id=n, saved=[], steps=[dict(n=1, name='x', target='', state='done')], mode='Ask', turn=1); agent.run = run; said.clear(); M['Agent'].finish.__globals__['json'] = types.SimpleNamespace(dumps=lambda *a, **k: (_ for _ in ()).throw(TypeError('made up')), loads=json.loads)
    try: env['agentdone'](run, 'An answer', 'done')
    finally: M['Agent'].finish.__globals__['json'] = json
    assert not agent.busy() and out.get(timeout=5)['agent']['done'] == n and db.execute('select response from turns').fetchone() == ('An answer',) and 'later' not in said, said
    db.execute('drop table turns'); db.execute('delete from agent_runs'); db.commit()

    # a model may write a value as a number, as text or as null; what the owner reads is what was done, not another input that came with it
    r, _, run = play('Ask', [['read_file', dict(path='src/a.py', start=v)] for v in (None, 2, '2', 2.0, 'two', '')] + [['list_files', dict(path=None)], ['search', dict(text='y = ', path='elsewhere')]])
    assert [x.split('\n')[0] for x in r[:4]] == ['x = 1', 'y = 2', 'y = 2', 'y = 2'] and r[4].startswith('Refused') and 'number' in r[4] and r[5] == r[0] and 'src/' in r[6], r
    assert [s['target'] for s in run['steps'][-2:]] == ['.', 'y = '], run['steps'][-2:]

    # a search that ran out of time says so, to the model and in the record
    dev.LOOK = 0; r, _, run = play('Ask', [['search', dict(text='y = ')]]); del dev.LOOK; assert 'Nothing found' in r[0] and 'only a part' in r[0] and 'cut short' in run['steps'][0]['detail'], (r, run['steps'])

    # long texts are read in whole lines, and what is missing is said: to the model, and in the record for the owner
    letter = '\n'.join('%d %s' % (i, 'word ' * (i % 90)) for i in range(700)); (root / 'letter.md').write_text(letter); got, at = [], 1
    while at:
        r, _, run = play('Ask', [['read_file', dict(path='letter.md', start=at)]]); body, _, more = r[0].partition('\n[Lines '); got.append(body); at = int(more.split('start=')[1].rstrip('.]')) if more else 0; assert len(r[0]) < 16000
    assert '\n'.join(got) == letter and len(got) > 3, ('lost', len(letter) - len('\n'.join(got)))
    (root / 'line.txt').write_text('x' * 47980 + '\nthe end\n'); r, _, run = play('Ask', [['read_file', dict(path='line.txt', start=v)] for v in (1, 2, 99)])
    assert 'Line 1 is 47,980 characters long' in r[0] and 'start=2' in r[0] and 'only the beginning' in run['steps'][0]['detail'] and r[1].startswith('the end') and 'has only 3 lines' in r[2], ([x[-300:] for x in r], run['steps'][0]['detail'])
    many = root / 'many'; many.mkdir(); [(many / ('%03d-%s.txt' % (i, 'n' * 40))).write_text('needle\n' * (i < 90)) for i in range(650)]; r, _, run = play('Ask', [['list_files', dict(path='many')], ['search', dict(text='needle')], ['search', dict(text='wor')]])
    for x, n, word, s in zip(r, ('650', '90', '500 or more'), ('names', 'places', 'places'), run['steps']): shown = len(x.split('\n[')[0].split('\n')); assert 'Only the first %d of %s %s' % (shown, n, word) in x and 'only the first %d' % shown in s['detail'] and n in s['detail'] and shown >= 70 and len(x) < 16000, (x[-200:], s['detail'], shown)
    shutil.rmtree(many); [(root / n).unlink() for n in ('letter.md', 'line.txt')]
    # a task that is too long is not started without its end
    runs = len(agent.view()['runs']); no(agent.start, 'a line of a log\n' * 1000 + 'Do not change anything.', 'Ask', says='16,023'); assert not agent.busy() and len(agent.view()['runs']) == runs

    # outside paths, Git's files and secrets are refused even in the strongest mode
    r, asked, _ = play('Agent', [['read_file', dict(path=p)] for p in ('../outside.txt', '/etc/hosts', '.env', 'notes.txt', 'src/../.env', './.env')] + [['create_file', dict(path=p, content='x')] for p in ('../new', '.git/hooks/pre-commit', '.env.local', 'src/a.py')] + [['edit_file', dict(path='notes.txt', old='TOKEN', new='x')], ['search', dict(text='hunter2')]])
    assert all(x.startswith('Refused') for x in r[:11]), r; assert 'hunter2' not in json.dumps(r) and r[11] == 'Nothing found.' and not asked

    # Edit mode asks for each change and takes no for an answer
    r, asked, run = play('Edit', [['edit_file', dict(path='src/a.py', old='x = 1', new='x = 9')], ['edit_file', dict(path='src/a.py', old='y = 2', new='y = 3')], ['edit_file', dict(path='src/a.py', old='zzz', new='')], ['run_command', dict(command='true')]], [(False, False, 'keep x'), (True,)])
    assert 'declined' in r[0] and 'keep x' in r[0] and r[1].startswith('Written') and 'not found' in r[2] and r[3].startswith('Refused'); assert (root / 'src/a.py').read_text() == 'x = 1\ny = 3\n' and '-x = 1\n+x = 9' in asked[0]['diff'] and len(asked) == 2

    # what the owner is asked about is shown in full, also in a file that is one long line. A change nobody could check is not made
    (root / 'min.js').write_text('a' * 70000 + 'var price=1;' + 'b' * 70000); r, asked, run = play('Edit', [['edit_file', dict(path='min.js', old='var price=1;', new='var price=2;')], ['create_file', dict(path='huge.txt', content='y' * 70000)]], [(True,)])
    assert asked[0]['diff'].endswith('-var price=1;\n+var price=2;') and len(asked) == 1 and r[0].startswith('Written') and 'too long' in r[1] and 'var price=2;' in (root / 'min.js').read_text() and not (root / 'huge.txt').exists(), (asked[0]['diff'][-300:], r)
    (root / 'min.js').unlink()

    # Agent mode writes with a checkpoint; undo restores, spares later edits and bins new files
    marks = lambda: subprocess.run(['/usr/bin/xattr', '-p', 'com.apple.metadata:_kMDItemUserTags', str(root / 'src/a.py')], capture_output=True, text=True).stdout.strip()
    subprocess.run(['/usr/bin/xattr', '-w', 'com.apple.metadata:_kMDItemUserTags', 'tags', str(root / 'src/a.py')], check=True)
    r, asked, run = play('Agent', [['edit_file', dict(path='src/a.py', old='x = 1', new='x = 5')], ['edit_file', dict(path='src/a.py', old='y = 3', new='y = 6')], ['create_file', dict(path='new/b.py', content='b')], ['edit_file', dict(path='win.txt', old='two', new='TWO')]])
    assert not asked and (root / 'src/a.py').read_text() == 'x = 5\ny = 6\n' and (root / 'new/b.py').read_text() == 'b\n' and (root / 'win.txt').read_bytes() == b'one\r\nTWO\r\n'
    (root / 'win.txt').write_bytes(b'mine\r\n'); u = agent.undo(run['id']); assert u['kept'] == ['win.txt'] and (root / 'src/a.py').read_text() == 'x = 1\ny = 3\n' and not (root / 'new/b.py').exists() and (t / 'binned/b.py').exists() and (root / 'win.txt').read_bytes() == b'mine\r\n'
    assert agent.undo(run['id'])['done'] == [] and marks() == 'tags', marks()

    # what the owner wrote between two edits of the same file stays: Undo leaves that file as it is and names it
    class Writes(list):   # the owner types while the agent asks about its command, between the two edits
        def pop(self, at=0): (root / 'between.txt').write_text((root / 'between.txt').read_text() + 'MY OWN PARAGRAPH\n'); return super().pop(at)
    for wrote, kept in ((False, []), (True, ['between.txt'])):
        (root / 'between.txt').write_text('title\nbody\n'); answers = Writes([(True,)]) if wrote else [(True,)]
        P('script.json').write_text(json.dumps([['edit_file', dict(path='between.txt', old='title', new='Title')], ['run_command', dict(command='echo meanwhile')], ['edit_file', dict(path='between.txt', old='body', new='Body')]]))
        agent.start('a task', 'Agent'); last = 0
        while 'ended' not in (v := out.get(timeout=30).get('agent', {})):
            w = v.get('live', {}).get('waiting')
            if w and w['ask'] != last: last = w['ask']; assert agent.decide(w['ask'], *answers.pop(0))
        agent.finish(*v['ended']); edited = (root / 'between.txt').read_text(); u = agent.undo(agent.view()['runs'][-1]['id'])
        assert u['kept'] == kept and (root / 'between.txt').read_text() == (edited if wrote else 'title\nbody\n') and ('MY OWN' in edited) == wrote, (wrote, u, edited)
    (root / 'between.txt').unlink()

    # commands: every one asks, a repeat may be allowed, and nothing escapes the sandbox
    home = P.home(); esc = ['echo bad > ../outside.txt', 'echo bad > "%s/denbox-escape"' % home, 'ls "%s/Documents"' % home, 'cat .env', 'curl -sS -m 3 https://example.com', 'open -a Calculator', '/usr/bin/osascript -e 1', 'mkdir -p .git/hooks', 'kill -0 %d' % os.getpid(), 'security list-keychains', 'ln -s .. up; echo bad > up/outside.txt', 'sandbox-exec -p "(version 1)(allow default)" touch ../escaped']
    r, asked, run = play('Agent', [['run_command', dict(command='echo hi; echo $HOME > /dev/null; python3 -c "print(6*7)" > made.txt; cat made.txt')], ['run_command', dict(command='exit 3')], ['run_command', dict(command='exit 3')], ['run_command', dict(command='touch no')]] + [['run_command', dict(command=c)] for c in esc], [(True,), (True, True), (False,)] + [(True,)] * len(esc))
    assert r[0] == 'Exit code 0.\nhi\n42' and 'code 3' in r[1] and 'code 3' in r[2] and 'declined' in r[3] and not (root / 'no').exists() and len(asked) == 3 + len(esc), r[:4]
    for c, x in zip(esc, r[4:]): assert not x.startswith('Exit code 0.'), (c, x)
    assert (t / 'outside.txt').read_text() == 'outside' and not (home / 'denbox-escape').exists() and not (t / 'escaped').exists() and 'hunter2' not in json.dumps(r)
    # what is made in the project has the owner's usual rights; mktemp and /dev/stderr work; a change that lacks its new text is refused, not made empty
    os.environ['DENBOX_UMASK'] = '022'; mask = os.umask(0o077); was = (root / 'src/a.py').read_text()
    try: r, _, _ = play('Agent', [['run_command', dict(command='f=$(mktemp) && d=$(mktemp -d) && g=$(mktemp -t abc) && echo out >/dev/stderr && echo made >made-by-command')], ['create_file', dict(path='deep/er/made.py', content='x')], ['edit_file', dict(path='src/a.py', old=was.split(chr(10))[0])], ['create_file', dict(path='empty.txt')]], [(True,)])
    finally: os.umask(mask)
    assert r[0] == 'Exit code 0.\nout' and r[1].startswith('Written') and r[2].startswith('Refused') and r[3].startswith('Refused') and (root / 'src/a.py').read_text() == was and not (root / 'empty.txt').exists(), r
    assert [oct(os.stat(root / p).st_mode & 0o777) for p in ('made-by-command', 'deep', 'deep/er', 'deep/er/made.py')] == ['0o644', '0o755', '0o755', '0o644']; os.remove(root / 'made-by-command'); shutil.rmtree(root / 'deep')
    r, _, _ = play('Agent', [['run_command', dict(command='(sleep 71 &) ; echo started')], ['run_command', dict(command='yes | head -c 300000')]], [(True,), (True,)]); assert 'left out' in r[1] and len(r[1]) < 17000
    time.sleep(.3); assert subprocess.run(['pgrep', '-f', '^sleep 71$'], capture_output=True).returncode, 'background command survived'

    # a command cannot read them either; public certificates and a folder that only has such a name stay open
    (root / 'keys/secrets').mkdir(parents=True); held = [n for n in MORE if '.git' not in n.split('/')[0] and '/.git/' not in n]
    for n in held: (root / n).parent.mkdir(exist_ok=True); (root / n).write_text('hunter3')
    (root / 'keys/secrets/readme.txt').write_text('open'); r, _, _ = play('Agent', [['run_command', dict(command='cat "%s"' % n)] for n in held] + [['run_command', dict(command='cat keys/secrets/readme.txt')]], [(True,)] * (len(held) + 1))
    assert 'hunter3' not in json.dumps(r) and r[-1] == 'Exit code 0.\nopen', r
    for n in held: (root / n).unlink()
    shutil.rmtree(root / 'keys'); shutil.rmtree(root / 'android', ignore_errors=True)

    # a disk image does not become a folder of the project, nor a disk of this Mac
    image, volume = root / 'i.dmg', 'DENBOX-test-%d' % os.getpid(); (t / 'image/.git').mkdir(parents=True); (t / 'image/.git/config').write_text('made up'); (root / 'sub').mkdir(); subprocess.run(['/usr/bin/hdiutil', 'create', '-quiet', '-srcfolder', str(t / 'image'), '-volname', volume, '-format', 'UDRO', str(image)], check=True)
    for c in ('hdiutil attach -nobrowse -readonly -mountpoint sub i.dmg', 'hdiutil attach -nobrowse -readonly i.dmg', 'diskutil image attach --readOnly --nobrowse i.dmg'):
        try: code, said = M['sandboxed'](c, root, threading.Event()); at = [str(p) for p in (root / 'sub', P('/Volumes') / volume) if (p / '.git').exists()]; assert code and not at, (c, code, said[-200:], at)
        finally: [subprocess.run(['/usr/bin/hdiutil', 'detach', '-quiet', '-force', str(p)]) for p in (root / 'sub', P('/Volumes') / volume) if p.is_mount()]
    image.unlink(); (root / 'sub').rmdir()

    # a text that comes with the command itself (a here-document) arrives, in a file as well as in a program
    (root / 'settings.json').write_text('{"theme": "dark"}\n')
    r, _, _ = play('Agent', [['run_command', dict(command=c)] for c in ("cat > settings.json <<'EOT'\n{\"theme\": \"light\"}\nEOT\necho written", "/usr/bin/python3 - <<'EOT'\nprint(6 * 7)\nEOT", "/usr/bin/tr a-z A-Z <<< 'one line'")], [(True,)] * 3)
    assert (root / 'settings.json').read_text() == '{"theme": "light"}\n' and [x.startswith('Exit code 0.') for x in r] == [True] * 3 and '42' in r[1] and 'ONE LINE' in r[2], r
    # the settings of other apps are closed like their files. macOS is only asked what it would allow; nothing is read or written
    (root / 'ask.py').write_text('''import ctypes, os
f = ctypes.CDLL('/usr/lib/libSystem.B.dylib').sandbox_check; f.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int] + [ctypes.c_void_p] * 5 + [ctypes.c_char_p]
def ask(op, kind=0, what=''): return 'open' if f(os.getpid(), op.encode(), kind, None, None, None, None, None, what.encode()) == 0 else 'closed'
for d in ('com.apple.Terminal', 'com.apple.mail', 'kCFPreferencesAnyApplication'): print(d, *(ask(op, 6, d) for op in ('user-preference-read', 'user-preference-write')))
print('camera', ask('device-camera'), 'microphone', ask('device-microphone'), 'names', ask('mach-lookup', 2, 'com.apple.dnssd.service'))
''')
    r, _, _ = play('Agent', [['run_command', dict(command='"%s" -I ask.py' % sys.executable)]], [(True,)]); assert r[0].split('\n')[1:4] == ['com.apple.Terminal closed closed', 'com.apple.mail closed closed', 'kCFPreferencesAnyApplication open closed'], r   # the last are language and region, which every app may read
    assert r[0].split('\n')[4] == 'camera closed microphone closed names closed', r
    # a home folder that is a link to another disk is closed there too
    disk = t / 'disk/me'; disk.mkdir(parents=True); (disk / 'diary.txt').write_text('dear diary'); (t / 'me').symlink_to(disk); own = os.environ['HOME']; os.environ['HOME'] = str(t / 'me')
    r, _, _ = play('Agent', [['run_command', dict(command='cat "%s"' % p)] for p in (disk / 'diary.txt', t / 'me/diary.txt')] + [['run_command', dict(command='echo works')]], [(True,)] * 3); os.environ['HOME'] = own; assert 'dear diary' not in str(r) and 'Operation not permitted' in r[0] and r[2] == 'Exit code 0.\nworks', r
    os.remove(root / 'ask.py'); os.remove(root / 'settings.json')

    # a program that a task of DENBOX runs by itself is stopped when it takes too much memory
    if os.access('/usr/bin/sandbox-exec', os.X_OK):
        (t / 'hungry').mkdir(); program = 'x = b"x" * (600 * 10**6)\nimport time; time.sleep(10); print("end")'
        began = time.time(); code, said = M['alone'](program, t / 'hungry', threading.Event(), 20, memory=300 * 10**6); assert code != 0 and 'used too much memory' in said and 'end' not in said.split() and time.time() - began < 9, (code, said)
        assert M['alone']('print(6 * 7)', t / 'hungry', threading.Event(), 20) == (0, '42\n')

    # a long command is judged as a whole, and the record keeps the end of a long output too
    (root / 'check.sh').write_text('#!/bin/sh\nexit 1\n'); (root / 'check.sh').chmod(0o755); r, _, run = play('Agent', [['run_command', dict(command='./check.sh && echo %s; true' % ('x' * 700))]], [(True,)]); assert r[0].startswith('Exit code 0.') and any('does not show its result' in f['text'] for f in run['noted']), run['noted']
    r, _, run = play('Agent', [['run_command', dict(command='yes | head -c 300000; echo THE END')]], [(True,)]); assert run['steps'][0]['detail'].endswith('THE END') and 'left out' in run['steps'][0]['detail'] and len(run['steps'][0]['detail']) < 6200, run['steps'][0]['detail'][-200:]; (root / 'check.sh').unlink()
    r, asked, _ = play('Agent', [['run_command', dict(command='touch no')]] * 3, [(False,)]); assert len(asked) == 1 and not (root / 'no').exists()
    r, asked, run = play('Agent', [['run_command', dict(command='true', path='pytest', text='pytest')]], [(True,)]); assert asked[0]['command'] == run['steps'][0]['target'] == 'true' and 'pytest' not in json.dumps(run['noted']), run['noted']

    # stopping while a question is open, while the model works, and a crash
    r, _, run = play('Agent', [['run_command', dict(command='touch no')]], ['stop']); assert run['state'] == 'stopped' and not (root / 'no').exists()
    P('script.json').write_text('["hang"]'); agent.start('x', 'Ask'); no(agent.start, 'y', 'Ask', says='already'); time.sleep(.5); began = time.time(); agent.stop()
    while 'ended' not in (v := out.get(timeout=10).get('agent', {})): pass
    agent.finish(*v['ended']); assert time.time() - began < 5 and not agent.busy()
    P('script.json').write_text(json.dumps([['edit_file', dict(path='src/a.py', old='x = 1', new='x = 7')], 'hang'])); agent.start('x', 'Agent'); time.sleep(1); assert 'x = 7' in (root / 'src/a.py').read_text()
    agent.stop(); again = Agent(db, dev, out.put, Problem); run = again.view()['runs'][-1]; assert run['state'] == 'interrupted' and run['saved'] == [['src/a.py', True, False]]
    again.undo(run['id']); assert (root / 'src/a.py').read_text() == 'x = 1\ny = 3\n'; again.forget(run['id']); assert not (t / 'checkpoints' / str(run['id'])).exists()
    # whatever ends the model process: the task ends with a reason, its changes stay listed, and the agent is free for the next one
    time.sleep(.5); [out.get() for _ in range(out.qsize())]; agent = Agent(db, dev, out.put, Problem, command=(sys.executable, '-I', 'fake.py'))
    def ends(script, when, do):
        P('script.json').write_text(json.dumps(script)); agent.start('x', 'Agent'); did, seen, late = False, 0, time.time() + 12
        while time.time() < late:
            try: v = out.get(timeout=.2).get('agent', {})
            except queue.Empty: continue
            if 'ended' in v: agent.finish(*v['ended']); assert did and not agent.busy(); return agent.view()['runs'][-1]
            live = v.get('live') or {}; w = live.get('waiting')
            if w and w['ask'] != seen: seen = w['ask']; agent.decide(seen, True)
            if live.get('status') == when and not did: did = True; do()
        raise AssertionError('the task never ended')
    build = [['edit_file', dict(path='src/a.py', old='x = 1', new='x = 7')], ['run_command', dict(command='sleep 1; echo built')], ['list_files', {}]]; kill = lambda: os.kill(agent.proc.pid, signal.SIGKILL)
    run = ends(build, 'Running your approved command', kill); assert run['state'] == 'failed' and 'runs out of memory' in run['answer'] and 'can be undone' in run['answer'] and [s['state'] for s in run['steps']] == ['done', 'done'], run; agent.undo(run['id'])
    run = ends(['hang'], 'busy', kill); assert run['state'] == 'failed' and 'runs out of memory' in run['answer'] and 'undone' not in run['answer'], run
    agent.act, act = lambda *a: {}['nobody thought of this'], agent.act; run = ends([['list_files', {}], 'hang'], 'busy', agent.stop); agent.act = act; assert run['state'] == 'stopped', run
    agent.perform, perform = lambda *a: {}['nor of this'], agent.perform; P('script.json').write_text(json.dumps([['list_files', {}]])); agent.start('x', 'Ask'); late = time.time() + 9
    while 'ended' not in (v := out.get(timeout=max(.1, late - time.time())).get('agent', {})): pass
    agent.finish(*v['ended']); agent.perform = perform; assert not agent.busy() and 'stopped unexpectedly' in agent.view()['runs'][-1]['answer']; assert play('Ask', [['list_files', {}]])[2]['state'] == 'done'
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
