"""What a cloud model is given. The app's own handler for a message, the real coordinator, worker and cloud.py run here; only the last step,
the request to the internet, is replaced by a file. So what is checked is the body that would have left this Mac. Made-up data."""
import json, os, pathlib, runpy, shutil, sqlite3, subprocess, sys, tempfile
here = pathlib.Path.cwd(); sys.path.insert(0, str(here / '.engineering/tests/composer')); import rig
P = pathlib.Path; failed = 0
CLOUD = dict(runtime='cloud', key='cloud:a/b', model='a/b', provider='x'); LOCAL = dict(runtime='bundled', key='mock', repo='local/mock')
RUNNER = '''import json, os, pathlib, runpy, subprocess, sys
sys.path.insert(0, os.getcwd()); import cloud
class R:
    def __enter__(s): return iter([b'data: {"choices":[{"delta":{"content":"CLOUD-ANSWER"}}]}', b'data: [DONE]'])
    def __exit__(s, *a): pass
def leave(req, timeout=0):
    with open('left.jsonl', 'a') as f: f.write(req.data.decode() + '\\n')
    return R()
cloud._open = leave; subprocess.check_output = lambda *a, **k: b'1'; runpy.run_path(sys.argv[1], run_name='__main__')
'''

with tempfile.TemporaryDirectory() as t:
    t = P(t).resolve(); os.chdir(t); [(t / d).mkdir() for d in ('artifacts', 'drafts')]
    for f in here.glob('*.py'): shutil.copy(f, t)
    (t / 'resources.py').write_text('def admit(*a): pass\ndef sample(*a): pass\n'); (t / 'runner.py').write_text(RUNNER); (t / 'q4run').write_text('#!/bin/sh\nexec "%s" -B runner.py "$@"\n' % sys.executable); os.chmod('q4run', 0o755)
    (t / 'active-model.json').write_text(json.dumps(CLOUD)); b = rig.Backend(here / 'release.py'); g, s, db = b.ns, b.store, b.store.db; sent = {}
    g['hub'].active = lambda: CLOUD; g['hubvault'] = type('V', (), dict(get=lambda s, k: 'hf_test'))(); s.setting('cloud.consent', '1'); g['STYLES'] = {'Spoken': 'Spoken.'}
    g['subprocess'].Popen = lambda a, env=None, **k: (sent.update(env=env), b.jobs.append(1), rig.FakeJob())[2]
    tree = rig.ast.parse((here / 'release.py').read_text())   # the end of an answer, and the lists it keeps
    for n in tree.body:
        if isinstance(n, rig.ast.FunctionDef) and n.name in ('finish', 'talkheard') or isinstance(n, rig.ast.Assign) and getattr(n.targets[0], 'id', '') in ('answered_by', 'cloudasked', 'heard', 'TASK'): exec(compile(rig.ast.Module(body=[n], type_ignores=[]), 'release.py', 'exec'), g)
    g.update(stopped=set(), breaker=type('B', (), dict(worked=lambda s: None))(), talkanswer=lambda *a: None, heat=lambda: None, talkstate=lambda *a: None)

    def ask(q, **k):
        """Sends a message as the page does. Returns (everything that left this Mac, the last notice)."""
        P('left.jsonl').unlink(missing_ok=True); n = len(b.jobs); b.sent.clear(); b.handle(dict(action='ask', q=q, room=s.current, **k)); assert not b.errors, b.errors
        notice = next((v['notice'] for v in b.sent if v.get('notice')), '')
        if len(b.jobs) == n: return '', notice
        i, text, past = b.threads.pop().args[2]; b.threads.clear()
        r = subprocess.run([sys.executable, '-I', 'coordinator.py'], input=json.dumps([i, text, past]) + '\n', env=sent['env'], capture_output=True, text=True, timeout=60)
        said = [json.loads(l) for l in r.stdout.splitlines() if l.startswith('{')]; [db.execute('update turns set extract=? where id=?', (v['extract'], v['turn'])) for v in said if 'extract' in v]
        g['finish'](g['job'], i, next(v for v in said[::-1] if 'answer' in v)); return P('left.jsonl').read_text() if P('left.jsonl').exists() else '', notice
    def turn(q, a, **k):   # as version 0.16.0 stored it
        i = s.insert(q, kind=k.pop('kind', '')); db.execute('update turns set response=? where id=?', (a, i)); [db.execute('update turns set %s=? where id=?' % c, (v, i)) for c, v in k.items()]; db.commit(); return i
    def room(project=''): s.manage(dict(action='new', project=project)); return s.current
    def move(project): s.manage(dict(action='update', key='project', value=project))
    last = lambda: db.execute('select response from turns where room=? and active=1 order by slot desc limit 1', (s.current,)).fetchone()[0]
    def check(name, run):
        global failed
        try: r = run()
        except Exception as e: r = '%s: %s' % (type(e).__name__, e)
        g['job'] = None; g['talk'] = None; g['hub'].active = lambda: CLOUD; failed += r is not True; print('ok  ' if r is True else 'FAIL', name, '' if r is True else '| %s' % str(r)[:260])
    clean = lambda *secret: lambda r: (r[0] != '' and 'HELLO' in r[0] and not any(x in r[0] for x in secret)) or r

    # ---- what works as before
    def usual(): room(); a = ask('HELLO one'); c = ask('HELLO two'); return a[0] != '' and 'HELLO one' in c[0] and 'CLOUD-ANSWER' in c[0] and 'Stayed on this Mac' not in last() or (a, c, last())
    check('a chat with a cloud model from its beginning: earlier messages go along, no remark', usual)
    def again(): i = db.execute('select max(id) from turns where room=?', (s.current,)).fetchone()[0]; r = ask('HELLO two', replace=i); return 'HELLO two' in r[0] and 'HELLO one' in r[0] or r
    check('Regenerate there works', again)
    def notes(): room(); s.manage(dict(action='memoryAdd', text='NOTE-1', project='')); return 'NOTE-1' in ask('HELLO')[0]
    check('saved notes go along, as before', notes)

    # ---- private text in the history
    def case():
        room('Case: Miller'); turn('What did he say?', 'SECRET-CASE'); s.manage(dict(action='update', key='instructions', value='SECRET-INSTR')); r = ask('HELLO'); assert r[0] == '' and 'Legal cases stay' in r[1], r
        move(''); r = ask('HELLO'); return clean('SECRET-CASE', 'What did he say', 'SECRET-INSTR')(r) is True and 'Stayed on this Mac' in last() or (r, last())
    check('a legal case, moved out of the case: not sent, and the answer says so', case)
    def copied(): room('Case: Miller'); turn('q', 'SECRET-CASE'); s.manage(dict(action='duplicate', id=s.current)); move('Taxes'); return clean('SECRET-CASE')(ask('HELLO'))
    check('a copy of it in a project', copied)
    def branched(): room('Case: Miller'); i = turn('q', 'SECRET-CASE'); s.manage(dict(action='branch', id=i, project='')); return clean('SECRET-CASE')(ask('HELLO'))
    check('a branch of it outside the case', branched)
    def knowledge(): room(); turn('q', 'SECRET-KNOW', extract='SECRET-PASSAGE'); return clean('SECRET-KNOW', 'SECRET-PASSAGE')(ask('HELLO'))
    check('an answer from Knowledge, then Knowledge switched off', knowledge)
    def agent(): room(); turn('Look into Mail', 'SECRET-AGENT', kind='agent', stats='{"run":"r1"}'); return clean('SECRET-AGENT', 'Look into Mail')(ask('HELLO'))
    check('a report of the agent', agent)
    def spoken(): room(); turn('SECRET-VOICE', 'answer', stats='{"tokens":3}'); return clean('SECRET-VOICE')(ask('HELLO'))
    check('words that were spoken to a model on this Mac', spoken)
    def read(): room(); turn('Read x.pdf', 'SECRET-FILE', kind='import'); turn('q', 'a', attached='[{"name":"SECRET-NAME.pdf","file":"Harbor-1.pdf"}]', extract='SECRET-FILE'); return clean('SECRET-FILE', 'SECRET-NAME')(ask('HELLO'))
    check('files that were read earlier', read)
    def old(): room(); turn('q', 'It says SECRET-CASE', stats='{"model":"b","tokens":2}'); return clean('SECRET-CASE')(ask('HELLO'))
    check('an answer of a cloud model in 0.16.0, which may repeat private text', old)
    def mixed():
        room(); ask('HELLO one'); g['hub'].active = lambda: LOCAL; i = s.insert('SECRET-LOCAL'); db.execute("update turns set response='x',stats='{\"model\":\"mock\"}' where id=?", (i,)); g['hub'].active = lambda: CLOUD
        r = ask('HELLO two'); return clean('SECRET-LOCAL')(r) is True and 'HELLO one' in r[0] and '1 earlier message ' in last() or (r, last())
    check('back and forth between models: only what the cloud model was asked itself goes along', mixed)
    def remark(): room(); turn('q', 'a'); ask('HELLO one'); r = ask('HELLO two'); return 'HELLO one' in r[0] and 'Stayed on this Mac' not in r[0] or r
    check('the remark below an answer is not sent as part of it', remark)

    # ---- asking an earlier message again
    def retried(**k): room('Case: Miller'); i = turn('SECRET-CASE what now', 'a'); move(''); r = ask('SECRET-CASE what now', replace=i, **k); return r[0] == '' and 'new message' in r[1] and db.execute('select count(*) from turns where room=?', (s.current,)).fetchone()[0] == 1 or r
    check('Regenerate of a message from a legal case: refused, nothing changed', retried)
    check('the same with Edit', lambda: retried(edit=1))

    # ---- files and spoken words in the message itself
    def attach():
        room(); P('case.txt').write_text('SECRET-FILE'); c = g['attachments'].stage('case.txt', 'case.txt'); s.stage(s.current, c); r = ask('HELLO', files=[c['id']])
        return r[0] == '' and 'Files stay on this Mac' in r[1] and len(s.staged()) == 1 or r
    check('a file sent with the message: refused, message and file are kept', attach)
    def talking(): room(); g['talk'] = dict(room=s.current); r = ask('SECRET-VOICE', style='Spoken'); return r[0] == '' and 'poken words' in r[1] or r
    check('spoken words, when a cloud model is chosen during voice chat', talking)
    def draft():
        room(); g['talk'] = v = dict(room=s.current, hold=False); g['hub'].active = lambda: LOCAL; s.setting('talksend', 'Let me check first'); g['talkheard'](v, dict(heard='SECRET-VOICE and more words')); g['talk'] = None; g['hub'].active = lambda: CLOUD
        r = ask('Please: SECRET-VOICE and more words'); return r[0] == '' and 'poken words' in r[1] or r
    check('spoken words put into the message box, sent after voice chat ended', draft)
    check('a model on this Mac is still given everything', lambda: (room(), turn('q', 'SECRET-CASE'), any('SECRET-CASE' in p[1] for p in s.past()))[2])
    b.close(); os.chdir(here)
print('PASS nothing private reaches a cloud model' if not failed else '%d FAILED' % failed); sys.exit(bool(failed))
