"""What happens when the engine is ended from outside, or the disk is full at the worst moment. Uses the stand-ins of fakeworker.py, small programs in
place of the engine, and a disk image of 6 MB of its own. Memory is never really short: a program is ended with the signal macOS uses for that."""
import json, os, pathlib, runpy, shutil, signal, sqlite3, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.dont_write_bytecode = True
import fakeworker                                                     # noqa: E402
from fakeworker import FakeWorker, PROJECT                            # noqa: E402

P = pathlib.Path; bad = []; NOTE = '\n\n*Stopped before this answer was finished.*'
FULL = 'The tide comes in twice a day, pulled by the moon.'; QUESTION = 'Why does the tide come in?'
HELP = ('memory', 'saved', 'smaller model', 'try again')              # what the owner has to be told
helps = lambda t: all(w in t for w in HELP)
clean = lambda: {k: v for k, v in os.environ.items() if not k.startswith('HARBOR')}


def check(name, f):
    try: got = f()
    except Exception as e: got = '%s: %s' % (type(e).__name__, e)
    if got is not True: bad.append(name)
    print('PASS ' if got is True else 'FAIL ', name, '' if got is True else '\n      ' + str(got)[:500], flush=True)


def backend():
    os.chdir(tempfile.mkdtemp(prefix='profile-', dir=str(base)))
    return fakeworker.Backend(PROJECT / 'release.py')


def said(worker, stop=False, late=False):
    """The stored answer after this worker, the count of failures, and whether the chat is free."""
    b = backend(); script = worker.script
    if stop: script.append(b.press_stop)
    if late: script[-2] = lambda: b.ns['stopped'].add(worker)   # Stop was pressed, but the last line had already been written
    i = b.ask(QUESTION, worker); b.work(); got = b.turn(i)['response']; out = got, b.breaker['failed'], b.job is None and not b.waiting() and not b.faults(); b.close(); return out


def engine():
    part = [{'status': 'Thinking'}, {'stream': 'The tide'}]
    check('killed before the first word: the reason and what helps', lambda: (lambda v: helps(v[0]) and v[0].startswith('Could not finish: ') and v[1:] == (1, True) or v)(said(FakeWorker([{'died': -9}]))))
    check('killed in the middle: the text so far, the reason, and it can still be continued', lambda: (lambda v: v[0].startswith('The tide\n\n') and helps(v[0]) and v[0].endswith(NOTE) and v[1:] == (1, True) or v)(said(FakeWorker(part + [{'died': -9}]))))
    lost = 'The connection to the other program was lost.'; end = {'answer': 'Could not finish: ' + lost}
    check('the engine gives up in the middle: the text so far, the reason, and it can still be continued', lambda: (lambda v: v == ('The tide\n\n*' + lost + '*' + NOTE, 0, True) or v)(said(FakeWorker(part + [end]))))
    check('it gives up before the first word: the reason alone, nothing to continue', lambda: (lambda v: v == (end['answer'], 0, True) or v)(said(FakeWorker(part[:1] + [end]))))
    check('signs in the reason do not break the line it stands in', lambda: (lambda v: v[0] == 'The tide\n\n*a b c*' + NOTE or v)(said(FakeWorker(part + [{'answer': 'Could not finish: a *b*\nc'}]))))
    check('an answer that ends well replaces the text so far', lambda: (lambda v: v == (FULL, 0, True) or v)(said(FakeWorker(part + [{'answer': FULL}]))))
    check('a breakdown of the engine is counted', lambda: (lambda v: v[0].endswith(NOTE) and v[1:] == (1, True) or v)(said(FakeWorker(part + [dict(end, broke=1)]))))
    check('Stop while it gives up: no reason is given', lambda: (lambda v: v == ('The tide' + NOTE, 0, True) or v)(said(FakeWorker(part + [lambda: None, end]), late=True)))
    check('the whole worker killed', lambda: (lambda v: helps(v[0]) and v[1:] == (1, True) or v)(said(FakeWorker([], rc=-9))))
    check('Stop is not reported as a fault', lambda: (lambda v: v == ('The tide' + NOTE, 0, True) or v)(said(FakeWorker(part, rc=-15), stop=True)))
    check('an engine that ended by itself without an answer is not called killed', lambda: (lambda v: 'memory' not in v[0] or v)(said(FakeWorker([], rc=0))))
    # the real coordinator with an engine that ends as macOS ends one
    d = P(tempfile.mkdtemp(dir=base)); os.chdir(d)
    for f in PROJECT.glob('*.py'): shutil.copy(f, d)
    (d / 'research.py').write_text('def search(q,*a):return None\n'); (d / 'resources.py').write_text('def sample(*a):return dict(free_inactive_bytes=10**12)\ndef admit(*a):pass\n')
    (d / 'backends.py').write_text('def chosen():return dict(runtime="bundled",kind="vision")\ndef need(e,*a):return "a model",1\nLONGEST=32768\ndef tokens(*t):return 1\ndef own(r):return True\n')
    def coordinate(body):
        (d / 'q4run').write_text('#!%s -I\nimport json,os,sys,time\n%s' % (sys.executable, body)); (d / 'q4run').chmod(0o755)
        r = subprocess.run([sys.executable, '-I', 'coordinator.py'], input=json.dumps([7, QUESTION, []]) + '\n', capture_output=True, text=True, timeout=30, env=clean()); return [json.loads(l) for l in r.stdout.splitlines()]
    check('the coordinator reports that the engine was killed', lambda: (lambda v: v[-1] == {'died': -9} or v)(coordinate('print(json.dumps(dict(stream="The tide")),flush=True);os.kill(os.getpid(),9)\n')))
    check('also when it had just finished planning a file, which is then not made', lambda: (lambda v: v[-1] == {'died': -9} or v)(coordinate('print(json.dumps(dict(plan=[["txt"],{}])),flush=True);os.kill(os.getpid(),9)\n')))
    check('and does not after an answer', lambda: (lambda v: v[-1] == {'answer': 'x'} or v)(coordinate('print(json.dumps(dict(answer="x")),flush=True);os.kill(os.getpid(),9)\n')))
    # another task has the model: that is said at once, also for a request that is longer than a pipe holds
    def waits():
        import fcntl, threading
        with open(d / 'gpu.lock', 'w') as held:
            fcntl.flock(held, fcntl.LOCK_EX); (d / 'q4run').write_text('#!%s -I\nimport sys\nsys.stdin.read();print(\'{"answer":"x"}\')\n' % sys.executable); (d / 'q4run').chmod(0o755)
            p = subprocess.Popen([sys.executable, '-I', 'coordinator.py'], stdin=-1, stdout=-1, text=True, env=clean()); heard = []; end = threading.Timer(10, p.kill); end.start()
            try:
                try: p.stdin.write(json.dumps([7, QUESTION, [['Read this', 'x' * 30000, '[]']] * 8]) + '\n'); p.stdin.close()
                except BrokenPipeError: return 'the request was not read while the model was taken'
                heard.append(json.loads(p.stdout.readline())); fcntl.flock(held, fcntl.LOCK_UN); heard += [json.loads(l) for l in p.stdout]; p.wait(10)
            finally: end.cancel(); p.poll() is None and p.kill()
        return heard[0].get('status', '').startswith('Waiting until the model is free') and heard[-1] == {'answer': 'x'} or heard
    check('a long request while another task has the model: the wait is said, and it is answered afterwards', waits)
    # a picture is read: the engine that describes it is killed
    (d / 'artifacts').mkdir(); (d / 'ocr.py').write_text('def reading(p):return "WORDS IN IT",False\n'); from PIL import Image; Image.new('RGB', (40, 40)).save(d / 'a.png')
    (d / 'q4run').write_text('#!/bin/sh\nkill -9 $$\n')
    def picture():
        r = subprocess.run([sys.executable, '-I', 'importfile.py'], input=json.dumps([3, 'a.png', 'a.png']) + '\n', capture_output=True, text=True, timeout=30, env=clean()); v = json.loads(r.stdout.splitlines()[-1])
        return 'WORDS IN IT' in v['answer'] and 'memory' in v['answer'] and v.get('files') == ['Harbor-3.png'] or v
    check('a picture: the engine that describes it is killed: its words are kept, and the reason is said', picture)
    # a comparison of two models
    (d / 'dies').write_text('#!/bin/sh\nread x\nkill -9 $$\n'); (d / 'dies').chmod(0o755)
    def compared():
        e = runpy.run_path('bench.py')['Engine'](dict(entry={}), 'x', 512, str(d / 'dies')); v = e.ask()['error']; e.close(); return 'memory' in v and len(v) <= 170 or v
    check('a comparison: the engine of a model is killed: the reason', compared)
    # the agent
    D = runpy.run_path(str(PROJECT / 'devspace.py')); A = runpy.run_path(str(PROJECT / 'agent.py'))['Agent']; import queue
    root = d.with_name(d.name + '-proj'); root.mkdir(); (root / 'a.txt').write_text('one\n'); root = root.resolve()
    def agent(end):
        out = queue.Queue(); db = sqlite3.connect('agent.db', check_same_thread=False); dev = D['Dev'](db, out.put, lambda p: None); dev.open(str(root)); dev.trust()
        (d / 'fake.py').write_text('import json,os,sys,signal\nsys.stdin.readline();print(json.dumps(dict(call=dict(name="edit_file",args=dict(path="a.txt",old="one",new="two")))),flush=True);sys.stdin.readline();os.kill(os.getpid(),signal.%s)\n' % end)
        a = A(db, dev, out.put, D['Problem'], command=(sys.executable, '-I', 'fake.py')); (root / 'a.txt').write_text('one\n'); a.start('a task', 'Edit')
        while 'ended' not in (v := out.get(timeout=20).get('agent', {})):
            w = v.get('live', {}).get('waiting')
            if w: a.decide(w['ask'], True)
        a.finish(*v['ended']); run = a.view()['runs'][-1]; free = not a.busy(); db.close(); return run, free
    check('the agent: its engine is killed after a change: reason, and the change is listed', lambda: (lambda v: v[1] and v[0]['state'] == 'failed' and 'memory' in v[0]['answer'] and 'can be undone' in v[0]['answer'] and v[0]['saved'] == [['a.txt', True, False]] or v)(agent('SIGKILL')))
    check('the agent: its engine does not answer for minutes: said so', lambda: (lambda v: v[1] and 'did not answer for' in v[0]['answer'] or v)(agent('SIGALRM')))
    return d


def disk():
    image = base / 'small.dmg'; mount = base / 'small'; mount.mkdir(); quiet = lambda *a: subprocess.run(['/usr/bin/hdiutil', *a], capture_output=True, timeout=60).returncode == 0
    if not (quiet('create', '-size', '6m', '-fs', 'HFS+', '-volname', 'DENBOXFAULTS', '-quiet', str(image)) and quiet('attach', '-nobrowse', '-quiet', '-mountpoint', str(mount), str(image))):
        bad.append('disk image'); return print('FAIL  this Mac made no small disk image')
    def plug():
        with open(mount / 'filler', 'ab', buffering=0) as f:
            try:
                while f.write(bytes(4096)): pass
            except OSError: pass
    free = lambda: (mount / 'filler').unlink()
    try:
        (mount / 'data').mkdir(); os.chdir(mount / 'data'); b = fakeworker.Backend(PROJECT / 'release.py'); long = 'A long answer. ' * 4000
        i = b.ask(QUESTION, FakeWorker([{'stream': 'A long'}, plug, {'stream': 'A long answer'}, {'answer': long, 'stats': {'tokens': 3}}])); b.work(); packet = [m for m in b.sent if 'rows' in m][-1]
        check('full disk when the answer is ready: it is on the page, and the chat is free', lambda: next(r for r in packet['rows'] if r[0] == i)[2] == long and b.job is None or [r[:3] for r in packet['rows']])
        check('and it is said, with what to do', lambda: any('disk is full' in m.get('notice', '') and 'not saved yet' in m['notice'] for m in b.sent) or ([m for m in b.sent if 'notice' in m], b.errors))
        b.ns['keepanswers'](); check('tried again while it is still full: still there', lambda: b.turn(i)['response'] is None and next(r for r in [m for m in b.sent if 'rows' in m][-1]['rows'] if r[0] == i)[2] == long)
        free(); b.ns['keepanswers'](); check('as soon as there is room it is saved', lambda: b.turn(i)['response'] == long and json.loads(b.turn(i)['stats'])['tokens'] == 3 and not b.ns['unsaved'] or b.turn(i))
        j = b.ask('And then?', FakeWorker([{'answer': 'It goes out.'}])); b.work(); check('the next answer is as usual', lambda: b.turn(j)['response'] == 'It goes out.'); b.close()
        # Knowledge
        for f in ('knowledge.py', 'own.py', 'caseingest.py', 'casestore.py', 'store.py', 'health.py', 'attachments.py', 'importfile.py', 'ocr.py'): shutil.copy(PROJECT / f, mount / 'data')
        K = runpy.run_path('knowledge.py'); db = K['connect'](); (base / 'long.txt').write_text('A sentence about the tide. ' * 9000); (base / 'one.txt').write_text('The first document stays.'); K['add'](db, base / 'one.txt'); db.close(); plug()
        r = subprocess.run([sys.executable, '-I', 'knowledge.py', 'add'], input=json.dumps([[str(base / 'long.txt'), 'long.txt']]) + '\n', capture_output=True, text=True, timeout=60)
        check('Knowledge on a full disk: the reason in plain words', lambda: 'free disk space' in r.stdout or r.stdout + r.stderr[-300:])
        free(); db = K['connect'](); v = K['listing'](db); check('the earlier document is whole, and no part of the new one is there', lambda: [x['name'] for x in v['docs']] == ['one.txt'] and len(list(P(K['ROOT']).glob('originals/*'))) == 1 or (v, list(P(K['ROOT']).glob('originals/*')))); db.close()
        # an import: the picture and the answer
        (mount / 'data/artifacts').mkdir(exist_ok=True); P('gpu.lock').touch(); from PIL import Image; Image.effect_noise((900, 900), 90).save(base / 'noise.png'); plug()
        r = subprocess.run([sys.executable, '-I', 'importfile.py'], input=json.dumps([5, str(base / 'noise.png'), 'noise.png']) + '\n', capture_output=True, text=True, timeout=60, env=clean())
        check('a picture on a full disk: the reason, and no half picture', lambda: 'disk' in r.stdout and not list(P('artifacts').glob('*')) or (r.stdout[-300:], r.stderr[-300:], [(f, f.stat().st_size) for f in P('artifacts').glob('*')])); free()
        # the agent changes a file
        D = runpy.run_path(str(PROJECT / 'devspace.py')); A = runpy.run_path(str(PROJECT / 'agent.py'))['Agent']; import queue; root = (mount / 'proj'); root.mkdir(); root = root.resolve(); text = 'one\n' + 'x' * 60000 + '\n'; (root / 'a.txt').write_text(text)
        out = queue.Queue(); db = sqlite3.connect('agent.db', check_same_thread=False); dev = D['Dev'](db, out.put, lambda p: None); dev.open(str(root)); dev.trust()
        P('fake.py').write_text('import json,sys\nsys.stdin.readline();print(json.dumps(dict(call=dict(name="edit_file",args=dict(path="a.txt",old="one",new="two")))),flush=True);r=sys.stdin.readline();print(json.dumps(dict(answer="The tool said: "+json.loads(r)["result"])),flush=True)\n')
        a = A(db, dev, out.put, D['Problem'], command=(sys.executable, '-I', 'fake.py')); a.start('a task', 'Edit'); step = {}
        while 'ended' not in (v := out.get(timeout=20).get('agent', {})):
            live = v.get('live', {}); step = (live.get('steps') or [step])[-1]
            if live.get('waiting'): plug(); a.decide(live['waiting']['ask'], True)
        check('an agent step on a full disk: failed with the reason, the file unchanged, nothing left beside it', lambda: 'disk is full' in step['detail'] and (root / 'a.txt').read_text() == text and [f.name for f in root.iterdir()] == ['a.txt'] or (step, [f.name for f in root.iterdir()]))
        try: a.finish(*v['ended'])
        except sqlite3.Error: pass
        check('and the agent is free again, though its record could not be saved', lambda: not a.busy()); free(); a.db.close()
    finally:
        os.chdir(PROJECT); quiet('detach', '-force', '-quiet', str(mount))


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='faults-') as temp:
        base = P(temp).resolve()
        try: engine(); disk()
        finally: os.chdir(PROJECT)
    print('PASS an engine that is killed, and a full disk' if not bad else '%d FAILED' % len(bad)); sys.exit(bool(bad))
