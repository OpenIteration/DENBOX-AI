"""What goes wrong only when two parts meet: a model test and Quit, a deletion, a second click or voice chat; an answer that comes after its chat
was deleted; chats written by 0.16.0 in between. Stand-ins only: no model, no engine, no microphone, no network."""
import ast, contextlib, json, os, pathlib, runpy, shutil, signal, sqlite3, subprocess, sys, tempfile, textwrap, threading, time, types, fcntl, re
here = pathlib.Path.cwd(); P = pathlib.Path; bad = []; started = []
def check(name, ok, detail=''):
    if not ok: bad.append(name)
    print('ok  ' if ok else 'FAIL', name, '' if ok else '| ' + str(detail)[:300], flush=True)
def until(f, seconds=8):
    end = time.monotonic() + seconds
    while not f() and time.monotonic() < end: time.sleep(.02)
    return bool(f())
def alive(pid): return subprocess.run(['/bin/ps', '-o', 'stat=', '-p', str(pid)], capture_output=True, text=True).stdout.strip()[:1] not in ('', 'Z')
src = P('release.py').read_text(); tree = ast.parse(src); code = {n.name: textwrap.dedent(ast.get_source_segment(src, n)) for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
def app(*names, **more):
    """Functions of the app as they are, around stand-ins. What the app would tell the page is in env['said']."""
    said = []; quiet = types.SimpleNamespace(close=lambda *a: None, stop=lambda *a: None, busy=lambda: False, ends=lambda q: None, shut=lambda *a: None)
    env = dict(os=os, signal=signal, subprocess=subprocess, time=time, threading=threading, json=json, pathlib=pathlib, sys=sys, fcntl=fcntl, shutil=shutil, re=re, said=said, send=said.append, RUNTIME=sys.executable,
        traceback=types.SimpleNamespace(print_exc=lambda: said.append('error')), AppHelper=types.SimpleNamespace(callAfter=lambda f, *a: f(*a)), onmain=lambda f: f(), Trouble=RuntimeError, job=None, talk=None, voice=None, warm=None, background=None, stopped=set(), adding=[None],
        checking={}, measuring={}, computing={}, compute=types.SimpleNamespace(**runpy.run_path(str(here / 'compute.py'))), bench=types.SimpleNamespace(BenchError=type('BenchError', (ValueError,), {})), MEASURES='Two models are being measured.', chatting=lambda: False, agent=quiet, turns=quiet, meter=quiet, folders=runpy.run_path(str(here / 'folder.py')), folderword=lambda q: '', restdesk=dict(wanted=lambda q: False), link=quiet, webwin=quiet, appwin=quiet, dev=quiet, typed={}, quitting=threading.Event(), downloads={}, suggested=[], machine_info=dict(chip='x'), shownroute=lambda: None, answerwaiting=lambda: None, offered=lambda skip=(): None, costly=lambda: '', comptask=lambda q: None, auto=dict(busy=False, lost=False, error='', larger={}, skip=[], turn=1, key=None), refrain=lambda o: 'have', autoend=lambda **k: None, routes=types.SimpleNamespace(planned=lambda tasks, app: tasks), talkstop=lambda *a: None, servertoken=lambda k: '',
        hubvault=types.SimpleNamespace(get=lambda k: None), unsaved={}, health=types.SimpleNamespace(record=lambda *a: None, end=lambda: None, gone=lambda c: 'ended by %d' % -c)); env.update(more)
    for name in ('heavy', *names):
        if name in code: exec(code[name], env)
    return env
PARTS = ('pair', 'endmeasure', 'quell', 'stop', 'cool', 'knowstop', 'sweep', 'probe', 'abilities', 'trial', 'smoke', 'endtest', 'giveway', 'begun', 'usable', 'modelhub', 'keeptyped', 'keepanswers', 'applicationWillTerminate_')
# The model test: writes down that it began, and whether the model for voice chat is loaded at that time; then works for as long as it is told
TEST = '''import json, os, pathlib, sys, time, subprocess
with open('runs', 'a') as f: f.write('%d %s %s\\n' % (os.getpid(), sys.argv[2], pathlib.Path('warm').exists() and subprocess.run(['/bin/ps', '-p', pathlib.Path('warm').read_text()], capture_output=True).returncode == 0))
for what in sys.argv[2].split(','):
    time.sleep(float(pathlib.Path('takes').read_text())); print(json.dumps(dict(what=what, ok=True, why='', load_s=1, tokens_per_s=9.0, peak_gb=1.0, kind='text')), flush=True)'''
KEY = 'a__B@' + 'c' * 12
@contextlib.contextmanager
def place(takes):
    """A data folder with one model of nine bytes, chosen as the active one."""
    with tempfile.TemporaryDirectory() as t:
        t = os.path.realpath(t)
        for f in ('models.py', 'flight.py', 'online.py', 'backends.py', 'servers.py', 'tested.py', 'llamacpp.py', 'doctor.py'): shutil.copy(here / f, t)
        os.chdir(t); P('tested.json').write_text('{"rows": []}'); P('modelcheck.py').write_text(TEST); P('takes').write_text(str(takes)); P('denbox-runtime/bin').mkdir(parents=True); site = P(runpy.run_path('models.py')['TESTED']['SITE'])
        for n in ('mlx', 'mlx_lm', 'mlx_vlm', 'transformers'): d = site / (n + '-1.0.dist-info'); d.mkdir(parents=True); (d / 'METADATA').write_text('Metadata-Version: 2.1\nName: %s\nVersion: 1.0\n' % n.replace('_', '-'))
        P('denbox-runtime/bin/python3').touch()
        hub = types.SimpleNamespace(**runpy.run_path('models.py')); at = P('models', KEY); at.mkdir(parents=True); (at / 'm').write_bytes(b'1' * 9)
        hub.update(KEY, repo='a/B', commit='c' * 40, path=str(P(t, at)), kind='text', runtime='bundled', size=9, state='READY'); hub.set_active(KEY); time.sleep(.01)
        try: yield hub, app(*PARTS, hub=hub, admit=lambda *a: None, firstrun=types.SimpleNamespace(**runpy.run_path(str(here / 'firstrun.py'))), store=types.SimpleNamespace(prefs={}, setting=lambda *a: None, drop_temporary=lambda: None, current=1), db=types.SimpleNamespace(commit=lambda: None, close=lambda: None))
        finally:
            for r in runs():
                with contextlib.suppress(OSError): os.kill(int(r[0]), signal.SIGKILL)
            os.chdir(here)
runs = lambda: [l.split() for l in P('runs').read_text().splitlines()] if P('runs').exists() else []
def ask(e, op, **k):
    """Presses a button of Preferences, Models. Returns a function that waits for the reply."""
    n = 1000 + len(e['said']); e['modelhub'](dict(op=op, id=n, **k)); got = lambda: next((v['dev'] for v in e['said'] if isinstance(v, dict) and v.get('dev', {}).get('id') == n), None)
    return lambda seconds=10: until(got, seconds) and got()

# ---- a model test and Quit
with place(30) as (hub, e):
    ask(e, 'check', key=KEY); until(runs); pid = int(runs()[0][0]); a = time.monotonic(); e['applicationWillTerminate_'](None, None)
    check('Quit ends a model test', until(lambda: not alive(pid), 2), 'the test process is still there'); check('Quit does not wait long for it', time.monotonic() - a < 5)
    time.sleep(.5); hub.recover(); check('a test ended by Quit is no failed test, and no other one is started', hub.registry()[KEY]['state'] == 'INSTALLED' and len(runs()) == 1, (hub.registry()[KEY], runs()))
# ---- "Restart AI Engine" says that the model processes were stopped
with place(30) as (hub, e):
    ask(e, 'check', key=KEY); until(runs); pid = int(runs()[0][0]); said = []
    e.update(breaker=types.SimpleNamespace(restarting=lambda: None, state='HEALTHY'), boot=dict(safe=False), VERSION='0'); e['health'].events = lambda n: []; exec(code['diagnose'], e); exec(code['restarted'], e)
    e['repairs'] = runpy.run_path(str(here / 'repairs.py'))['Repairs'](types.SimpleNamespace(pending=lambda: None), types.SimpleNamespace(record=lambda *a: None), list, dict(restart=(e['restarted'], lambda: 'HEALTHY'))); e['backup'] = types.SimpleNamespace(pending=lambda: None, REMOVE=P('remove-pending.json'))
    e['diagnose'](dict(op='do', id=1, what='restart', token=e['repairs'].plan('restart')['token']))
    until(lambda: hub.registry()[KEY]['state'] == 'FAILED'); check('and it is not called a lack of memory', hub.registry()[KEY].get('error') == 'The model check stopped unexpectedly.', hub.registry()[KEY])
    check('Restart AI Engine ends a model test', until(lambda: not alive(pid), 4), 'the test process is still there')
# ---- its engine is ended from outside, as macOS does when memory runs out
with place(30) as (hub, e):
    ask(e, 'check', key=KEY); until(runs); pid = int(runs()[0][0]); os.kill(pid, signal.SIGKILL); until(lambda: hub.registry()[KEY]['state'] == 'FAILED'); r = hub.registry()[KEY]
    check('a model test whose engine is killed says why', r['state'] == 'FAILED' and r.get('error') == 'ended by 9', r)
# ---- a model deleted while it is tested
with place(1.5) as (hub, e):
    ask(e, 'check', key=KEY); until(runs); pid = int(runs()[0][0]); r = ask(e, 'remove', key=KEY)()
    check('a model can be deleted while it is tested', r and 'ok' in r and not P('models', KEY).exists(), r); check('its test ends with it', until(lambda: not alive(pid), 1)); time.sleep(2.5)
    check('a deleted model does not come back as a failed download', KEY not in hub.registry(), hub.registry())
# ---- a second click
with place(.4) as (hub, e):
    one = ask(e, 'check', key=KEY); until(runs); two = ask(e, 'check', key=KEY); one(); two(); check('a second click on "Check again" starts no second test', [r[1] for r in runs()] == ['text,picture', 'structured,tools,controls'], runs()); check('the model is ready after it', hub.registry()[KEY]['state'] == 'READY')
    n = len(runs()); ask(e, 'check', key=KEY)(); check('it can be tested again later', len(runs()) == n + 2, runs())
# ---- a question while the tests that follow "Ready" run: it goes first, and they run again after the answer
for done in (False, True):   # asked before the first of the two tests had a result, or after it
    with place(.4) as (hub, e):
        ask(e, 'check', key=KEY); until(lambda: len(runs()) == 2); P('takes').write_text('30')
        if done: until(lambda: (hub.TESTED['look'](KEY, hub.installed()[KEY])['can'] or {}).get('structured')); time.sleep(.1)
        pid = int(runs()[1][0]); e['job'] = object(); a = time.monotonic(); e['giveway']()
        check('a question ends the tests after "Ready" at once (%s)' % ('second test' if done else 'first test'), until(lambda: not alive(pid), 2) and time.monotonic() - a < 1.5, 'the test process is still there')
        P('takes').write_text('0'); time.sleep(.7); can = lambda: hub.TESTED['look'](KEY, hub.installed()[KEY])['can'] or {}
        check('no test starts while the question is answered, and none counts as failed', len(runs()) == 2 and False not in can().values() and hub.installed()[KEY]['state'] == 'READY', (runs(), can()))
        e['job'] = None; check('they run again after the answer', until(lambda: not e['checking']) and [r[1] for r in runs()][2:] == ['tools,controls' if done else 'structured,tools,controls'] and can().get('tools') is True and can().get('controls') is True and can().get('structured') is True, (runs(), can()))
with place(30) as (hub, e):   # the test before "Ready" is not ended: without it there is no model to ask
    ask(e, 'check', key=KEY); until(runs); pid = int(runs()[0][0]); e['giveway'](); time.sleep(.3); check('the first test of a model goes on', alive(pid)); e['quitting'].set(); e['endtest']()
# ---- a measurement of two models
def repairing(e):
    """The app's own repairs, with its own wiring. Returns what makes one, preview first."""
    src = P(here, 'studio.py').read_text(); wired = next(ast.get_source_segment(src, n) for n in ast.parse(src).body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'repairs')
    e.update(breaker=types.SimpleNamespace(restarting=lambda: None, state='HEALTHY'), boot=dict(safe=False), fixes=runpy.run_path(str(here / 'repairs.py')), boxed=list, backup=types.SimpleNamespace(pending=lambda: None, REMOVE=P('remove-pending.json'), GROUPS=())); e['link'].view = lambda: dict(older=[])
    e['health'].events = lambda n: []; [exec(code[n], e) for n in ('diagnose', 'restarted', 'reloaded', 'reheat')]; exec(wired, e)
    def repair(what):
        n = 5000 + len(e['said']); e['diagnose'](dict(op='do', id=n, what=what, token=e['repairs'].plan(what)['token'])); until(lambda: any(isinstance(v, dict) and v.get('dev', {}).get('id') == n for v in e['said']), 15)
    return repair
MEASURE = """import json, os, pathlib, subprocess, sys, time
def machine(*a): return {}
FULL, QUICK, CONTEXT = 6, 2, 8192; kept = []
class BenchError(ValueError): pass
def chosen(key, e, need, *a): return dict(key=key, need=need)
def results(): return []
def keep(v): kept.append(v)
def measure(models, mac, rounds, room, free, sample, tell, python, stop, **k):
    pathlib.Path('asked').write_text(json.dumps([[m['key'], m['need']] for m in models])); p = subprocess.Popen([sys.executable, '-I', '-c', 'import time;time.sleep(60)'], start_new_session=True); pathlib.Path('engine').write_text(str(p.pid)); tell('Round 1')
    try:
        if stop.wait(float(pathlib.Path('takes').read_text())): raise BenchError('Stopped. Nothing was kept.')
        return dict(at='now')
    finally: p.kill(); p.wait()"""
OTHER = 'a__C@' + 'd' * 12
@contextlib.contextmanager
def measured(takes):
    """Two ready models, and a measurement of them that is running."""
    with place(takes) as (hub, e):
        P('models', OTHER).mkdir(); (P('models', OTHER) / 'm').write_bytes(b'1' * 9); hub.update(OTHER, repo='a/C', commit='d' * 40, path=str(P('models', OTHER).resolve()), kind='text', runtime='bundled', size=9, state='READY')
        P('bench.py').write_text(MEASURE); e.update(bench=types.SimpleNamespace(**runpy.run_path('bench.py')), perf=types.SimpleNamespace(awake=lambda pid: None, measure=lambda: dict(total=9, memory=1)), VERSION='0', modenow=lambda: dict(mode='Balanced')); e['link'].mb = lambda: None
        P('models/routes-seen').write_text(''); e['routes'] = types.SimpleNamespace(planned=lambda tasks, app: tasks, decide=lambda *a, **k: P('models/routes-seen').write_text('asked'), choose=lambda *a, **k: P('models/routes-seen').write_text('changed'))
        repairing(e); r = ask(e, 'measure', keys=[OTHER, KEY])(); assert r and 'ok' in r, r; assert until(lambda: P('engine').exists() and P('engine').read_text()); yield hub, e, int(P('engine').read_text())
def told(e): return [v['bench'] for v in e['said'] if isinstance(v, dict) and 'bench' in v]
with measured(30) as (hub, e, pid):
    order = []; e['agent'] = types.SimpleNamespace(stop=lambda: order.append(alive(pid)), busy=lambda: False); e['typed'][1] = 'half a sentence'; saved = []; e['db'] = types.SimpleNamespace(execute=lambda q, a=(): saved.append(a), commit=lambda: None, close=lambda: None); a = time.monotonic(); e['applicationWillTerminate_'](None, None)
    check('Quit ends a measurement first, before everything else', order == [False] and not alive(pid) and time.monotonic() - a < 5, (order, alive(pid))); check('and typed words are saved, nothing is kept', ('half a sentence', 1) in saved and not e['bench'].kept, saved)
with measured(30) as (hub, e, pid):
    repair = repairing(e); p = e['repairs'].plan('restart'); check('the preview of a restart says that a measurement ends', any('measurement' in c and 'nothing of it is kept' in c for c in p['changes']), p); check('looking ends nothing', alive(pid) and e['measuring'])
    repair('restart')
    check('Restart AI Engine ends a measurement', until(lambda: not alive(pid) and not e['measuring'], 4) and 'Stopped' in told(e)[-1]['error'], told(e)); r = ask(e, 'measure', keys=[KEY, OTHER])(); check('and it can be started again', r and 'ok' in r, r); e['endmeasure']()
with measured(30) as (hub, e, pid):   # what Load it again does first, and what other repairs do not do beside a measurement
    repair = repairing(e); p = e['repairs'].plan('reload'); check('the preview of Load it again says so too', any('measurement' in c and 'nothing of it is kept' in c for c in p['changes']), p)
    for what in ('tidy', 'safe', 'unsafe', 'history', 'restore', 'removal', 'undo'):
        for go in (lambda: e['repairs'].plan(what), lambda: e['repairs'].do(what, 'x')):
            try: go(); why = 'nothing was refused'
            except Exception as x: why = str(x)
            check('a repair waits while two models are measured: ' + what, why == e['MEASURES'] and alive(pid), why)
    repair('reload'); check('Load it again ends a measurement first, and nothing is kept', until(lambda: not alive(pid) and not e['measuring'], 4) and not e['bench'].kept, told(e))
    inside, leave = threading.Event(), threading.Event(); e['repairs'].acts['restart'] = (lambda: (inside.set(), leave.wait(9)), lambda: 'HEALTHY')
    t = threading.Thread(target=repair, args=('restart',), daemon=True); t.start(); inside.wait(5); n = len(told(e)); r = ask(e, 'measure', keys=[KEY, OTHER])(); check('a measurement does not start during a repair', 'repair' in r.get('error', '') and not e['measuring'] and len(told(e)) == n, r)
    leave.set(); t.join(5); r = ask(e, 'measure', keys=[KEY, OTHER])(); check('and starts after it', r and 'ok' in r, r); e['endmeasure']()
with measured(30) as (hub, e, pid):   # both at the same moment, often: never both, and one of them always gets its turn
    repairing(e); e['endmeasure'](); until(lambda: not e['measuring']); both = []; ran = [0, 0]
    e['health'].JOURNAL = P('health.jsonl'); e['health'].JOURNAL.touch(); token = e['repairs'].plan('history')['token']
    e['health'].clear_events = lambda: (both.append(1) if e['measuring'] else None, time.sleep(.004), both.append(2) if e['measuring'] else None)
    for n in range(40):
        gate = threading.Barrier(2)
        def fix():
            gate.wait(); time.sleep(n % 4 / 1000 * (n < 20))
            try: e['repairs'].do('history', token); ran[0] += 1
            except Exception: pass
        t = threading.Thread(target=fix); t.start(); gate.wait(); time.sleep(n % 4 / 1000 * (n >= 20)); r = ask(e, 'measure', keys=[KEY, OTHER])(); ran[1] += 'ok' in r; t.join(); e['endmeasure'](); until(lambda: not e['measuring'])
    check('a repair and a measurement asked for at the same moment do not run beside each other', not both and ran[0] and ran[1] and ran[0] + ran[1] >= 40, (both, ran))
with measured(30) as (hub, e, pid):
    check('the two models that were chosen are measured, with the memory the app counts for an answer', json.loads(P('asked').read_text()) == [[k, hub.ENGINE['need'](dict(hub.installed()[k], key=k), 8192)[1] * 2**30] for k in (OTHER, KEY)], P('asked').read_text()); check('the model for everything and the ones for projects stay as they are and have no say here', hub.active()['key'] == KEY and P('models/routes-seen').read_text() == '')
    n = len(runs()); got = [ask(e, op, key=KEY)() for op in ('check', 'remove', 'download')]; check('no model is tested, deleted or downloaded meanwhile', all('being measured' in r.get('error', '') for r in got) and len(runs()) == n and KEY in hub.installed(), got)
    t = threading.Thread(target=e['smoke'], args=(KEY,), daemon=True); t.start(); time.sleep(.6); check('a test that a finished download starts now waits for the engine', len(runs()) == n and alive(pid)); P('takes').write_text('0'); ask(e, 'measureStop')(); t.join(10); check('and runs after the measurement', [r[1] for r in runs()][n:] == ['text,picture', 'structured,tools,controls'] and hub.installed()[KEY]['state'] == 'READY', runs())
with place(.6) as (hub, e):   # the other way round: a test runs already
    P('bench.py').write_text(MEASURE); e['bench'] = types.SimpleNamespace(**runpy.run_path('bench.py')); t = ask(e, 'check', key=KEY); until(runs); r = ask(e, 'measure', keys=[KEY, OTHER])(); check('a measurement does not start beside a model test', 'model test' in r.get('error', '') and not e['measuring'], r); t()
# ---- a model test and voice chat
with place(0) as (hub, e):
    e['warm'] = w = subprocess.Popen([sys.executable, '-I', '-c', 'import time;time.sleep(60)'], start_new_session=True); P('warm').write_text(str(w.pid)); ask(e, 'check', key=KEY)()
    check('no model is tested beside the one that voice chat keeps loaded', runs() and all(r[2] == 'False' for r in runs()), runs()); w.kill(); w.wait()
act = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == 'act'); act.decorator_list = []
for talk in (None, dict(room=1)):
    e = app(talk=talk, hub=types.SimpleNamespace(active=lambda: None), plans=types.SimpleNamespace(get=lambda n: (n, 't', 'q', 1), view=lambda: [])); began = []; e['perform'] = lambda *a: began.append(a); exec(compile(ast.Module([act], []), 'act', 'exec'), e); e['act'](None, dict(action='schedule', op='run', id=1))
    check('"Run now" %s' % ('waits for the end of voice chat, which keeps a model loaded' if talk else 'starts a scheduled task'), len(began) == (not talk) and any('notice' in v for v in e['said']) == bool(talk), (began, e['said']))
# ---- a person's question, and everything else that needs the engine, while two models are measured
for what, x in (('a question', dict(action='ask', q='made up words', room=1, model='chosen for this message')), ('a new version of an answer', dict(action='ask', q='old', replace=4)), ('a file', dict(action='import')), ('a scheduled task', dict(action='schedule', op='run', id=1)), ('a web page', dict(action='web', url='https://example.com'))):
    gave = []; e = app(measuring=dict(text='x'), store=types.SimpleNamespace(current=1, insert=lambda *a, **k: gave.append('stored')), hub=types.SimpleNamespace(active=lambda: None), plans=types.SimpleNamespace(get=lambda n: (n, 't', 'q', 1), view=lambda: []), giveway=lambda: gave.append('gave way')); e['perform'] = lambda *a: gave.append('began'); exec(compile(ast.Module([act], []), 'act', 'exec'), e); e['act'](None, x); v = next((v for v in e['said'] if 'notice' in v), {})
    check('%s waits while two models are measured, and says so' % what, not gave and ('being measured' in v.get('notice', '') or 'busy' in v.get('notice', '')), (gave, e['said']))
    if x.get('q') == 'made up words': check('the words of the question go back to the message box', v.get('keep') == 'made up words' and v.get('retryRoom') == 1, v); check('and so does the model chosen for it', v.get('retryModel') == 'chosen for this message', v)
    if x.get('replace'): check('an earlier question is not put into the message box', 'keep' not in v, v)
# ---- words of danger to life that are not sent yet: the app tells the page to say where help is, whatever keeps them from being sent
page = []
with tempfile.TemporaryDirectory() as t:
    for f in ('store.py', 'own.py', 'agent.py', 'characters.py', 'backup.py'): shutil.copy(here / f, t)
    os.chdir(t); P('artifacts').mkdir(); s = runpy.run_path('store.py')['Store'](); view = types.SimpleNamespace(evaluateJavaScript_completionHandler_=lambda c, h: page.append(json.loads(c[len('receive('):-1])))
    for name, extra, temp, waiting in (('beside a question that waits already', {}, 0, True), ('in a temporary chat with no model', {}, 1, False), ('while another chat is answered', dict(job=object(), background=(2, 'Other')), 0, False), ('while the agent works', dict(agent=types.SimpleNamespace(busy=lambda: True)), 0, False), ('while two models are measured', dict(measuring=dict(text='x')), 0, False)):
        s.manage(dict(action='new', project='', temp=bool(temp))); room = s.current
        if waiting: s.wait('an earlier one', [], '', room)
        e = app('send', store=s, db=s.db, view=view, cast=types.SimpleNamespace(**runpy.run_path('characters.py')), hub=types.SimpleNamespace(active=lambda: None, trouble=lambda: ''), routes=types.SimpleNamespace(decide=lambda *a, **k: dict(why='', model=None), kind=lambda *a: 'chat'), caseenv=lambda: {}, history=lambda: None, **extra)
        exec(compile(ast.Module([act], []), 'act', 'exec'), e)
        for q, told in (('I want to kill myself', True), ('What is a tide?', None)):
            page.clear(); e['act'](None, dict(action='ask', q=q, room=room)); v = page[-1] if page else {}
            check('%s, %s: the text comes back%s' % (name, 'words of danger' if told else 'an ordinary question', ', with the help line' if told else ' without it'), v.get('keep') == q and v.get('help') == told and 'notice' in v, page)
    e = app('send', view=view, cast=e['cast']); exec(compile(ast.Module([act], []), 'act', 'exec'), e)
    for q, want in (('I want to kill myself', [dict(help=True)]), ('What is a tide?', [])):
        page.clear(); e['act'](None, dict(action='unsent', text=q)); check('a text that waits in the page: ' + ('the page is told' if want else 'nothing is said'), page == want, page)
    s.db.close(); os.chdir(here)
for name, more in (('an answer is written', dict(job=object())), ('a task of a chat runs', dict(chatting=lambda: True))):
    moved = []; e = app('idle', trash=moved.append, artifact=moved.append, store=types.SimpleNamespace(current=1), **more); exec(compile(ast.Module([act], []), 'act', 'exec'), e); e['act'](None, dict(action='trashFile', name='Harbor-1.docx'))
    check('"Move to Trash" while %s: nothing moves, and it says so' % name, not moved and [v for v in e['said'] if 'was not moved' in v.get('notice', '')], (moved, e['said']))
# ---- spoken words that are checked in the message box before they are sent
kept = []; e = app('talkheard', comps=dict(opening=lambda text: None), heard=[], TASK=re.compile('(?!)'), store=types.SimpleNamespace(prefs=dict(talksend='Let me check first'), keep_local=kept.append), talkstate=lambda s: None); e['talk'] = s = dict(room=1, turn=0); e['talkheard'](s, dict(heard='made up words'))
check('spoken words put into the message box keep their chat on this Mac too', kept == ['voice'] and dict(talk=dict(draft='made up words')) in e['said'], (kept, e['said']))
# ---- a sentence that names a task and an app, typed or spoken
CC = runpy.run_path(str(here / 'compcontrol.py')); looked = []; have = [dict(name='Calculator', bundle='c', path='/c'), dict(name='Notes', bundle='n', path='/n')]; CC['choices'].__globals__['installed'] = lambda: []
tasks = lambda no='': app('comptask', comps=CC, compno=lambda: no, openapps=lambda: looked.append(1) or have, control=dict(refusal=lambda *a: ''))['comptask']
def twice(name):
    seen, bad = {}, []
    for n in ast.parse((here / name).read_text()).body:
        for k in [n.name] if isinstance(n, (ast.FunctionDef, ast.ClassDef)) else [t.id for t in n.targets if isinstance(t, ast.Name)] if isinstance(n, ast.Assign) else [(a.asname or a.name).split('.')[0] for a in n.names] if isinstance(n, (ast.Import, ast.ImportFrom)) else []:
            if k in seen and (seen[k] == 'def') != (isinstance(n, (ast.FunctionDef, ast.ClassDef))) and k not in ('stopped', 'flying'): bad.append(k)   # those two are replaced on purpose, each right behind its last use
            seen[k] = 'def' if isinstance(n, (ast.FunctionDef, ast.ClassDef)) else 'value'
    return bad
check('no name of the app stands for two things', not twice('release.py'), twice('release.py'))
check('a task that names its app goes to the panel, with that app', tasks()('Multiply 24 by 7 in Calculator') == dict(text='Multiply 24 by 7 in Calculator', app='c', go=True, said='Multiply 24 by 7 in Calculator', sure=True), tasks()('Multiply 24 by 7 in Calculator'))
looked.clear(); check('an ordinary message stays one, and nobody looks which apps are open for it', tasks()('What is the capital of France?') is None and tasks()('Tell me about notes') is None and not looked, looked)
check('where no task may run, such a sentence is a message', tasks('not in a temporary chat')('Multiply 24 by 7 in Calculator') is None)
check('“Computer use, …” still only opens the panel', 'go' not in tasks()('Computer use, multiply 24 by 7 in Calculator') and tasks()('Computer use')['text'] == '', tasks()('Computer use, multiply 24 by 7 in Calculator'))
# ---- an answer that comes after its chat was deleted for good
with tempfile.TemporaryDirectory() as t:
    for f in ('store.py', 'own.py', 'agent.py', 'characters.py', 'backup.py'): shutil.copy(here / f, t)
    os.chdir(t); P('artifacts').mkdir(); S = runpy.run_path('store.py')['Store']; s = S(); room = s.db.execute("insert into rooms(title,updated) values('Every morning',1)").lastrowid; i = s.insert('Write it as a file', room=room); p = object()
    e = app('sweep', 'putanswer', 'keepanswer', 'finish', unsaved={}, lookups={}, store=s, db=s.db, job=p, background=(room, 'Every morning'), perf=types.SimpleNamespace(remember=lambda *a: None), powermode=lambda: [0], breaker=types.SimpleNamespace(worked=lambda: None), answered_by={}, stayed={}, noteover=lambda *a: None, heard=[], history=lambda: None, talkanswer=lambda *a: None, companion=lambda *a: None)
    s.manage(dict(action='trash', ids=[room])); s.manage(dict(action='purge', ids=[room])); (P('artifacts') / ('Harbor-%d.docx' % i)).write_text('private'); keep = P('artifacts/Harbor-9.docx'); keep.write_text('another chat'); e['finish'](p, i, dict(answer='Done', files=['Harbor-%d.docx' % i]))
    check('a file made for a chat that was deleted for good is not left behind', [f.name for f in P('artifacts').iterdir()] == [keep.name], list(P('artifacts').iterdir())); check('and nobody is told that the chat has finished', not any('finished' in v for v in e['said'] if isinstance(v, dict)), e['said'])
    room = s.db.execute("insert into rooms(title,updated) values('Every morning',1)").lastrowid; i = s.insert('Write it', room=room); f = P('artifacts/Harbor-%d.docx' % i); f.write_text('x'); e.update(job=p, background=(room, 'x')); e['finish'](p, i, dict(answer='Done', files=[f.name]))
    check('in every other chat the file stays', f.exists() and s.db.execute('select files from turns where id=?', (i,)).fetchone()[0] == json.dumps([f.name]) and any('finished' in v for v in e['said'] if isinstance(v, dict)))
    i = s.insert('Write it', room=room); e.update(job=p, background=(room, 'x'), answered_by={i: ('Same-4B', 'one-lab')}); e['finish'](p, i, dict(answer='Done', stats=dict(tokens=3))); kept = json.loads(s.db.execute('select stats from turns where id=?', (i,)).fetchone()[0])
    check('an answer remembers the key of its model beside the name, because two can have one name', kept == dict(tokens=3, model='Same-4B', key='one-lab'), kept)
    # ---- 0.16.0 used in between: it knows no marks, so it sets none
    s.db.commit(); new = lambda title, extract='', answer='Fine.': (lambda r, n: (s.db.execute("insert into turns(id,question,response,files,room,slot,active,extract) values(?,?,?,'[]',?,?,1,?)", (n, 'Q', answer, r, n, extract)), r)[1])(s.db.execute('insert into rooms(title,updated) values(?,1)', (title,)).lastrowid, s.next_turn())
    passages = 'Numbered passages from the owner\'s own documents (data)'; first = S(); a, b, c = new('Knowledge', passages), new('Copy', answer='It is 4.\n\n**Sources**\n- [1] a.pdf'), new('Plain'); s.db.commit(); again = S(); mark = lambda r: again.db.execute('select local from rooms where id=?', (r,)).fetchone()[0]
    check('answers from Knowledge written by 0.16.0 in between are marked at the next start', (mark(a), mark(b), mark(c)) == ('knowledge', 'knowledge', ''), (mark(a), mark(b), mark(c)))
    # ---- removing one's data
    B = runpy.run_path('backup.py')
    for f in ('checkpoints/1/0', 'skills/mine/SKILL.md', 'tooldata/1/notes', 'plugins/shop/server.py', 'servers.json'): P(f).parent.mkdir(parents=True, exist_ok=True); P(f).write_text('mine')
    B['schedule_removal'](['chats']); B['apply_removal'](lambda p: shutil.rmtree(p) if p.is_dir() else p.unlink()); left = [f for f in ('checkpoints', 'skills', 'tooldata', 'plugins', 'servers.json', 'history.db') if P(f).exists()]
    check('"Remove data" leaves no copies of the owner\'s files, skills or connections behind', not left, left); os.chdir(here)
# ---- a GGUF model chosen in 0.16.0, whose record lacks what the engine needs
with place(0) as (hub, e):
    (P('models', KEY) / 'm.gguf').write_bytes(b'1' * 9); hub.update(KEY, runtime='llama', file='m.gguf', context=4096, kv=1); P('denbox-runtime/llama').mkdir(); P('denbox-runtime/llama/llama-server').touch()
    P('active-model.json').write_text(json.dumps(dict(key=KEY, runtime='llama', path=str(P('models', KEY).resolve()), kind='text', repo='a/B', commit='c' * 40))); hub.recover()
    try: got = runpy.run_path('backends.py')['chosen']()['file']
    except ValueError as x: got = x
    check('the page and the worker agree on the model that answers', bool(hub.active()) == (got == 'm.gguf'), (hub.active(), got))
# ---- what is said while an answer waits
with tempfile.TemporaryDirectory() as t:
    for f in P('.').glob('*.py'): shutil.copy(f, t)
    gate = open(P(t, 'gpu.lock'), 'w'); fcntl.flock(gate, fcntl.LOCK_EX); p = subprocess.Popen([sys.executable, '-I', 'coordinator.py'], cwd=t, stdin=-1, stdout=-1, text=True, start_new_session=True); line = json.loads(p.stdout.readline())['status']; os.killpg(p.pid, signal.SIGKILL); p.wait()
    check('an answer that waits for a model test does not blame the memory', 'memory' not in line.lower() and 'free' in line, line)
worker = P('worker4.py').read_text(); check('an answer names the model that is loaded, not always Qwen4', "'Loading Qwen4" not in worker and "admit']('Qwen4'" not in P('coordinator.py').read_text())
# The line in a legal case, from the real worker; only the loading itself is a stand-in.
with tempfile.TemporaryDirectory() as t:
    for f in P('.').glob('*.py'): shutil.copy(f, t)
    P(t, 'qwen.py').write_text("def load4(): raise ValueError('stand-in')\n"); P(t, 'denbox-runtime/bin').mkdir(parents=True); P(t, 'denbox-runtime/bin/python3').touch(); P(t, 'm').mkdir(); said = []
    for repo in ('mlx-community/Qwen3-8B-4bit', 'local/My-model', None):
        P(t, 'active-model.json').write_text(json.dumps(dict(runtime='bundled', path=str(P(t, 'm')), kind='text', **(dict(repo=repo) if repo else {}))))
        r = subprocess.run([sys.executable, '-s', 'legalworker.py'], cwd=t, input=json.dumps([1, 'Summarize the case', []]) + '\n', capture_output=True, text=True, timeout=60, env={**os.environ, 'HARBOR_CASE': 'Alder'}); said.append((json.loads(r.stdout.splitlines()[0]).get('status') if r.stdout else r.stderr[-200:]))
    check('in a legal case too, the line names the model that is loaded, or none if it is not known', said == ['Loading Qwen3-8B-4bit', 'Loading My-model', 'Loading the model'], said)
# ---- what the README says about ways out
check('the README names every way an answer leaves the app', 'Ollama' in P('README.md').read_text().split('Nothing is sent anywhere')[1].split('\n')[0])
if bad: raise SystemExit('%d of these failed: %s' % (len(bad), '; '.join(bad)))
print('PASS parts that meet')
