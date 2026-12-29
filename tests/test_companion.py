"""The optional link to PerfLimiter, with made-up plctl programs. Nothing here runs the real one or changes a setting."""
import ast, json, os, pathlib, re, runpy, subprocess, tempfile, threading, time, types
here = pathlib.Path.cwd(); C = runpy.run_path(str(here / 'companion_perf.py')); trust, read, number = C['trust'], C['read'], C['number']; G = read.__globals__
GB48 = 49152                                                                     # a 48 GB Mac in MiB
assert C['ASK'] == ('gpu-memory', 'now') and all(p.startswith('/') for p in C['PLACES'])
assert C['total_mb']() * 2**20 == int(subprocess.check_output(['/usr/sbin/sysctl', '-n', 'hw.memsize']))
# Units: MiB only. 38338 MiB is what macOS allows on a 48 GB Mac: 37.4 GiB, 39258112 KiB, 40200306688 bytes.
assert number(b'38338\n', GB48) == 38338 == number(b'38338', GB48) and round(38338 / 1024, 1) == 37.4
for bad in (b'', b'\n', b'0\n', b'37\n', b'1023\n', b'49153\n', b'39258112\n', b'40200306688\n', b'37.4\n', b'38338 MB\n', b'38,338\n', b'-38338\n', b'+38338\n', b' 38338\n', b'38338\n\n', b'38338\n38338\n',
            b'0x95c2\n', '\u0663\u0668\u0663\u0663\u0668\n'.encode(), b'\xff\xfe', b'nan\n'):
    assert number(bad, GB48) is None, bad
assert number(b'1024\n', GB48) == 1024 and number(b'49152\n', GB48) == 49152

def plctl(folder, body, name='com.perflimiter.plctl', sign=True):
    f = folder / 'plctl'; f.unlink(missing_ok=True); f.write_text('#!/bin/sh\n' + body); f.chmod(0o755)
    if sign: subprocess.run(['/usr/bin/codesign', '-s', '-', '-i', name, str(f)], check=True, capture_output=True)
    return str(f)

with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t).resolve(); top = str(t); ask = lambda f, **k: read([f], top, total=GB48, **k)
    d = t / 'bin'; d.mkdir(mode=0o755)
    f = plctl(d, 'echo 38338\n'); assert trust(f, top) == '' and trust(f, top) == ''; r = ask(f)
    assert (r['state'], r['mb'], r['total'], r['why']) == ('ready', 38338, GB48, '') and 0 <= C['clock']() - r['at'] < 5 and abs(time.time() - r['when']) < 5, r
    # Exactly these two words, an almost empty environment, no shell, no input, and not the folder of the chats
    f = plctl(d, 'printf "%s|" "$#" "$@" "$PWD" "$HOME" "$DYLD_INSERT_LIBRARIES" > "${0%/*}/said"; cat >> "${0%/*}/said"; echo 38338\n'); os.environ['DYLD_INSERT_LIBRARIES'] = ''
    assert ask(f)['mb'] == 38338 and (d / 'said').read_text() == '2|gpu-memory|now|/|||'
    # Not trusted: changed after signing, another name, unsigned, a link, writable by others (file, folder, access list), more rights
    with open(f, 'a') as o: o.write('# changed\n')
    assert 'signature' in trust(f, top) and ask(f)['state'] == 'denied' and ask(f)['mb'] is None
    assert 'signature' in trust(plctl(d, 'echo 38338\n', name='com.example.plctl'), top) and 'signature' in trust(plctl(d, 'echo 38338\n', sign=False), top)
    ran = d / 'ran'; f = plctl(d, 'touch "${0%/*}/ran"; echo 38338\n')
    for who, mode, back in ((f, 0o775, 0o755), (f, 0o757, 0o755), (d, 0o775, 0o755), (d, 0o757, 0o755)):
        os.chmod(who, mode); assert 'can change' in trust(f, top), (who, oct(mode)); os.chmod(who, back)
    os.chmod(f, 0o4755); assert 'rights' in trust(f, top); os.chmod(f, 0o644); assert 'may not run' in trust(f, top); os.chmod(f, 0o755)
    subprocess.run(['/bin/chmod', '+a', 'everyone allow write', f], check=True); assert 'right to change' in trust(f, top); subprocess.run(['/bin/chmod', '-N', f], check=True)
    (t / 'link').symlink_to(f); (t / 'folder').symlink_to(d); assert 'link' in trust(str(t / 'link'), top) and 'link' in trust(str(t / 'folder/plctl'), top) and trust(str(d), top)
    real = os.getuid; os.getuid = lambda: 12345; assert 'another user' in trust(f, top); os.getuid = real
    assert not ran.exists() and ask(str(t / 'link'))['state'] == 'denied' and not ran.exists()      # what is not trusted is never started
    assert trust(f, top) == '' and ask(f)['state'] == 'ready' and ran.exists()
    # Every way an answer can be wrong
    for body, state in (('echo 40200306688', 'malformed'), ('echo 37', 'malformed'), ('echo 38338 MB', 'malformed'), ('echo 37.4', 'malformed'), ('true', 'malformed'), ('echo 38338; echo 1', 'old'), ('echo 38338; exit 3', 'malformed'),
                        ('echo "usage: plctl gpu-memory"; exit 1', 'old'), ('echo help; echo more; echo lines', 'old'), ('exit 5', 'old'), ('kill -9 $$', 'malformed'), ('yes 38338', 'malformed'), ('head -c 9000000 /dev/zero', 'malformed')):
        r = ask(plctl(d, body + '\n')); assert r['state'] == state and r['mb'] is None, (body, r)
    # Too slow, also when a child of it keeps the answer open: given up in time, and nothing is left running
    for body in ('echo $$ > "${0%/*}/pid"; exec sleep 60', 'sleep 60 & echo $! > "${0%/*}/pid"; echo 38338'):
        s = time.time(); r = ask(plctl(d, body + '\n'), wait=.6); assert r['state'] == 'hung' and time.time() - s < 5; time.sleep(.2)
        assert subprocess.run(['/bin/kill', '-0', (d / 'pid').read_text().strip()], capture_output=True).returncode, 'left running'
    f = plctl(d, 'touch "${0%/*}/new"; echo 38338\n'); assert ask(f)['state'] == 'ready' == ask(f)['state']   # another file next to it is no reason to refuse; it is only checked again
    # Swapped between the check and the answer
    f = plctl(d, 'chmod 700 "$0"; echo 38338\n'); r = ask(f); assert r['state'] == 'denied' and 'replaced' in r['why'], r
    # The first place that answers is used; nothing installed is not an error
    e = t / 'app'; e.mkdir(mode=0o755); good = plctl(e, 'echo 40960\n'); bad = plctl(d, 'exit 1\n'); assert read([bad, good], top, total=GB48)['mb'] == 40960 and read([str(t / 'none')], top)['state'] == 'missing'
    assert read([plctl(d, 'echo 38338\n', sign=False), good], top, total=GB48)['mb'] == 40960

# The connection: off until the owner connects, and off starts nothing
Link = C['Link']; now = [1000.0]; asked = []; answer = [dict(state='ready', mb=38338)]; keep = G['clock']; G['clock'] = lambda: now[0]
def fake(): asked.append(1); return dict(dict(why='', total=GB48, at=now[0], when=0, mb=None), **answer[0])
l = Link(False, fake); assert l.refresh()['state'] == 'off' and l.mb() is None and not asked
l.switch(True); v = l.view(); assert v['on'] and v['state'] == 'asking' and v['mb'] is None and v['age'] is None
v = l.refresh(); assert (v['state'], v['mb'], v['total'], v['age'], v['used']) == ('ready', 38338, GB48, 0, True) and l.mb() == 38338
now[0] += 3; l.refresh(5); assert len(asked) == 1 and l.view()['age'] == 3; now[0] += 3; l.refresh(5); assert len(asked) == 2        # an open page asks about every 5 seconds
now[0] += C['FRESH']; assert l.mb() == 38338; now[0] += 1; v = l.view(); assert l.mb() is None and v['mb'] == 38338 and v['age'] == 61 and not v['used']   # old: shown with its age, not used
now[0] -= 100; assert l.mb() is None; now[0] += 100                                       # a clock that went back
l.refresh()
for state in ('missing', 'old', 'denied', 'hung', 'malformed'):
    answer[0] = dict(state=state, why='x'); now[0] += 5; v = l.refresh(); assert v['state'] == state and v['mb'] == 38338 and not v['used'] and l.mb() is None, v   # the last good reading keeps its own age and is not used
    n = len(asked); now[0] += 10; l.refresh(5); assert len(asked) == n; l.refresh(); assert len(asked) == n + 1; now[0] += C['RETRY']; l.refresh(5); assert len(asked) == n + 2   # an open page waits, the button does not
answer[0] = dict(state='ready', mb=40960); assert l.refresh()['mb'] == 40960 and l.mb() == 40960
l.switch(False); v = l.view(); assert v['state'] == 'off' and v['mb'] is None and l.mb() is None
# An answer that arrives after Disconnect, or after connecting anew, is dropped
go, came = threading.Event(), threading.Event()
def slow(): came.set(); go.wait(5); return dict(state='ready', mb=38338, why='', total=GB48, at=now[0], when=0)
l = Link(True, slow); t1 = threading.Thread(target=l.refresh); t1.start(); came.wait(5); l.switch(False); go.set(); t1.join(); assert l.last is None and l.mb() is None
go.clear(); came.clear(); l.switch(True); t1 = threading.Thread(target=l.refresh); t1.start(); came.wait(5); l.switch(False); l.switch(True); go.set(); t1.join(); assert l.last is None and l.view()['state'] == 'asking'

# A model process keeps the limit from its start: the ones that began under another limit are named, and only those
class Proc:                                                                       # stands for a model process
    def __init__(self): self.code = None
    def poll(self): return self.code
def settle():
    for t in threading.enumerate():
        if t is not threading.current_thread(): t.join(5)
answer[0] = dict(state='ready', mb=38338); l = Link(False, fake); p = Proc(); l.born('voice', p); settle(); assert not l._born                        # not connected: nothing is asked
l.switch(True); l.refresh(); now[0] += 1; l.born('voice', p); settle(); assert l.older() == [] == l.view()['older']
now[0] += 1; l.refresh(); assert l.older() == []                                          # same limit
answer[0]['mb'] = 40960; now[0] += 1; l.refresh(); assert l.view()['older'] == [('voice', 38338)] and l.mb() == 40960
a = Proc(); now[0] += 1; l.born('answer', a); settle(); assert l.older() == [('voice', 38338)]                                                          # the answer already has the new one
answer[0]['mb'] = 36864; now[0] += 1; l.refresh(); assert sorted(l.older()) == [('answer', 40960), ('voice', 38338)]; a.code = 0; assert l.older() == [('voice', 38338)]
answer[0]['mb'] = 40960; now[0] += 1; b = Proc(); l.born('answer', b); settle(); assert l.older() == [('voice', 38338)]                                 # read later than the last known limit: not called old
now[0] += 1; l.refresh(); assert l.older() == [('voice', 38338)]; now[0] += 100; assert l.older() == []                                                 # limit not known now: nothing is claimed
answer[0] = dict(state='hung'); l.refresh(); assert l.older() == []; c = Proc(); l.born('agent', c); settle(); assert 'agent' not in l._born
answer[0] = dict(state='ready', mb=38338); now[0] += 1; l.refresh(); assert l.older() == [('answer', 40960)]                                            # set back: the voice model is right again
G['clock'] = keep

# The proposed report (docs/PERFLIMITER.md): every example is accepted or refused as its name says, and the one in the document is valid
when, files = 1798009800.0, sorted((here / 'fixtures/perflimiter').glob('*.json')); assert len(files) == 19
for f in files:
    try: r = C['report'](f.read_bytes(), when, GB48); good = True
    except ValueError as e: r, good = str(e), False
    assert good == f.name.startswith('ok-'), (f.name, r)
    if f.name == 'ok-limit-raised.json': assert (r['mb'], r['setting'], r['limits']['state']) == (40960, 40960, 'held')
    if f.name == 'ok-no-helper.json': assert r['mb'] == 38338 and r['limits'] is None
    if f.name == 'ok-no-gpu-setting.json': assert r['mb'] is None
shown = (here / 'docs/PERFLIMITER.md').read_text().split('```json')[1].split('```')[0]; assert C['report'](shown.encode(), when, GB48)['mb'] == 38338
for raw in (b'', b'[]', b'null', b'38338', b'x' * 20000):
    try: C['report'](raw, when, GB48); raise SystemExit('accepted %r' % raw[:20])
    except ValueError: pass

# The app's own handler, taken from release.py: what the buttons really do
src = (here / 'release.py').read_text(); code = lambda name: next(ast.get_source_segment(src, n) for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == name)
sent, prefs = [], {}; store = types.SimpleNamespace(prefs=prefs, setting=lambda k, v: prefs.__setitem__(k, v))
class Now(threading.Thread):                                                      # the handler's thread, waited for
    def start(self): super().start(); self.join()
env = dict(AppHelper=types.SimpleNamespace(callAfter=lambda f, *a: f(*a)), send=sent.append, onmain=lambda f: f(), store=store, threading=types.SimpleNamespace(Thread=Now), link=Link(False, lambda: dict(state='ready', mb=38338, why='', total=GB48, at=C['clock'](), when=0)))
env.update(hub=types.SimpleNamespace(active=lambda: dict(runtime='bundled')), job=None, warm=None, boot=dict(safe=False), talk=dict(room=1), caseenv=lambda: {}, powermode=lambda: ('Balanced', ''), os=os, signal=__import__('signal'), time=time, subprocess=types.SimpleNamespace(Popen=lambda *a, **k: started.append(1) or subprocess.Popen(['/bin/cat'], stdin=-1, stdout=-1, text=True, start_new_session=True), TimeoutExpired=subprocess.TimeoutExpired)); started = []
env.update(measuring={}, MEASURES='')
lendroom = tempfile.TemporaryDirectory(); env['lending'] = lending = runpy.run_path(str(here / 'assistantlink.py'))['Permission'](pathlib.Path(lendroom.name) / 'assistant-link.json')
for name in ('diagnose', 'linked', 'quell', 'cool', 'heat', 'reheat', 'endmeasure', 'reloaded'): exec(code(name), env)
def press(**x): sent.clear(); env['diagnose'](dict(x, op='companion', id=7)); assert sent[0]['dev']['id'] == 7; return sent[0]['dev']['ok']
if press(do='look')['assistant'] != dict(state='none', since=None): raise AssertionError('nobody asked yet')
word = lending.give('PerfLimiter'); assert press(do='look')['assistant']['state'] == 'on' and word not in json.dumps(press(do='look'))
assert press(do='refuse')['assistant']['state'] == 'off' and not lending.good(word) and press(do='lend')['assistant']['state'] == 'none' and not lending.good(word)   # allowed again: PerfLimiter has to ask anew
assert press()['state'] == 'off' and not prefs; assert press(do='connect')['mb'] == 38338 and prefs == {'perflimiter': '1'}; assert press(do='read')['used']; assert press(do='disconnect')['state'] == 'off' and prefs == {'perflimiter': '0'}
# Load it again: only the idle model of voice chat, never while an answer is written, never when there is none
acts = next(ast.get_source_segment(src, n) for n in ast.parse(src).body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'repairs')
env.update(fixes=runpy.run_path(str(here / 'repairs.py')), backup=types.SimpleNamespace(pending=lambda: None, REMOVE=pathlib.Path('no-removal')), health=types.SimpleNamespace(record=lambda *a: None, events=lambda n: []), boxed=list, restarted=None, breaker=types.SimpleNamespace(state='HEALTHY'), VERSION='t', pathlib=pathlib); exec(acts, env)
def reload():
    before = env['warm']; sent.clear(); env['diagnose'](dict(op='do', id=7, what='reload', token=env['repairs'].plan('reload')['token'])); assert 'ok' in sent[0]['dev'], sent; v = sent[0]['dev']['ok']; assert v['result'] in ('solved', 'still there')
    return dict(v, done=env['warm'] is not before)
press(do='connect'); assert not reload()['done'] and not started
env['heat'](); first = env['warm']; assert first.poll() is None and len(started) == 1
env['job'] = first; v = reload(); assert not v['done'] and v['busy'] and env['warm'] is first and first.poll() is None                                 # answering by voice: left alone
env['job'] = Proc(); assert not reload()['done'] and first.poll() is None
env['job'] = None; v = reload(); assert v['done'] and not v['busy'] and first.poll() is not None and env['warm'] is not first and env['warm'].poll() is None and len(started) == 2
settle(); env['cool'](); assert env['warm'] is None and not reload()['done']
assert src.count("link.born('answer',job)") == 4 and src.count("link.born('voice',warm)") == 1 and "agent.born=lambda p:link.born('agent',p)" in src and 'self.born(self.proc)' in (here / 'agent.py').read_text()
assert "Link'](store.prefs.get('perflimiter')=='1')" in src                         # off unless the owner connected it
# In all of the app's code one place knows PerfLimiter, and it can ask one question
app = [f for f in here.glob('*.py') if f.name != 'studio.py']; assert len(app) > 30 and [f.name for f in app if re.search(r'plctl', f.read_text())] == ['companion_perf.py'], [f.name for f in app if 'plctl' in f.read_text()]
own = (here / 'companion_perf.py').read_text(); assert C['ASK'] == ('gpu-memory', 'now') and own.count('Popen(') == 1 and 'Popen([str(path), *ASK]' in own
assert not re.search(r"sudo|osascript|with administrator|launchctl|iogpu|powermetrics|pmset', '-[^g]|sysctl', '-w", ''.join(f.read_text() for f in app if f.name in ('companion_perf.py', 'perf.py', 'release.py', 'models.py')))
# Quitting: a question still open is ended at once with what it started, and no other is asked
with tempfile.TemporaryDirectory() as t:
    slow = pathlib.Path(t).resolve() / 'slow'; slow.write_text('#!/bin/sh\necho $$ >> "%s/pids"\nsleep 47 &\necho $! >> "%s/pids"\nwait\n' % (slow.parent, slow.parent)); slow.chmod(0o755); done = []
    link = Link(True, lambda: C['_run'](slow, 30)); w = threading.Thread(target=lambda: done.append(1) if not isinstance(attempt(link.refresh), dict) else None)
    def attempt(f):
        try: return f()
        except Exception as e: return e
    w.start(); began = time.time()
    while time.time() - began < 10 and len((slow.parent / 'pids').read_text().split() if (slow.parent / 'pids').exists() else ()) < 2: time.sleep(.02)
    pids = [int(n) for n in (slow.parent / 'pids').read_text().split()]; link.close(); w.join(5); assert not w.is_alive() and len(pids) == 2; time.sleep(.3)
    for n in pids:
        try: os.kill(n, 0); raise SystemExit('left running')
        except ProcessLookupError: pass
    assert isinstance(attempt(lambda: C['_run'](slow, 1)), OSError) and len((slow.parent / 'pids').read_text().split()) == 2
assert 'link.close,' in src.split('def applicationWillTerminate_')[1].split('def windowWillClose_')[0]
print('PASS PerfLimiter: trusted program only, one question, one number in MiB, five failures, earlier limits, the proposed report')
