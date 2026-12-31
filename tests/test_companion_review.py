"""A second look at the link to PerfLimiter by somebody who did not write it. Only made-up plctl programs: the real places are never looked at.
First what must hold over the whole life of a connection: which programs start, what is written, who is ended. Then one test for each finding."""
import ast, json, os, pathlib, re, runpy, signal, subprocess, sys, tempfile, threading, time, types
here = pathlib.Path.cwd(); C = runpy.run_path(str(here / 'companion_perf.py')); G = C['read'].__globals__; Link, read, trust = C['Link'], C['read'], C['trust']
G['PLACES'] = (); read.__defaults__ = ((), *read.__defaults__[1:])      # nothing below can reach the real program, whatever it does
GB48, bad = 49152, []
def check(name, ok, detail=''):
    if not ok: bad.append(name); print('FAIL ' + name + ' | ' + str(detail)[:300])
def plctl(folder, body, name='com.perflimiter.plctl'):
    f = folder / 'plctl'; f.unlink(missing_ok=True); f.write_text('#!/bin/sh\nprintf "%s|" "$@" >> "${0%/*}/asked"; echo >> "${0%/*}/asked"\n' + body + '\n'); f.chmod(0o755)
    subprocess.run(['/usr/bin/codesign', '-s', '-', '-i', name, str(f)], check=True, capture_output=True); return str(f)
def until(f, seconds=8):
    end = time.time() + seconds
    while not f() and time.time() < end: time.sleep(.01)
    return f()
def alive(pid):
    try: os.kill(pid, 0); return True
    except ProcessLookupError: return False

seen, watching = [], False
def hook(event, args):
    if watching and event in ('subprocess.Popen', 'os.kill', 'os.killpg', 'os.system', 'os.exec', 'os.posix_spawn', 'os.remove', 'os.rename', 'os.mkdir', 'os.rmdir', 'os.chmod', 'os.chown', 'os.link', 'os.symlink', 'os.truncate', 'os.utime', 'os.putenv', 'socket.connect', 'signal.pthread_kill') \
       or watching and event == 'open' and (isinstance(args[1], str) and set(args[1]) & set('wax+') or isinstance(args[2], int) and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT) and args[0] != '/dev/null'): seen.append((event, args))
sys.addaudithook(hook)

with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t).resolve(); top = str(t); d = t / 'bin'; d.mkdir(mode=0o755); asked = d / 'asked'
    calls = lambda: asked.read_text().splitlines() if asked.exists() else []
    # ---- Another app holds a session: a process of its own, in its own group, and the file that says so. Nothing may change either.
    session = t / 'session.json'; session.write_text('{"owner": "another app", "limit": 70}'); other = subprocess.Popen(['/bin/sleep', '120'], start_new_session=True)
    def life(link):
        """connect, read, fail in every way, disconnect, connect again, quit during a question"""
        for body in ('echo 38338', 'echo 38338; echo more', 'echo 1 MB', 'exit 7', 'kill -9 $$', 'exec sleep 61'): f = plctl(d, body); link.switch(True); link.refresh(); link.born('answer', other); link.view(); link.older(); link.switch(False); link.refresh()
        plctl(d, 'echo 38338', name='com.example.plctl'); link.switch(True); link.refresh(); (d / 'plctl').unlink(); link.refresh()
    try:
        stat = lambda: (session.read_bytes(), session.stat().st_mtime_ns, session.stat().st_ctime_ns, session.stat().st_ino)
        before, place = stat(), str(d / 'plctl'); link = Link(False, lambda: read([place], top, .5, GB48))
        watching = True; life(link); watching = False
        for th in threading.enumerate():
            if th is not threading.current_thread(): th.join(5)
        ran = [[str(a) for a in args[1]] for e, args in seen if e == 'subprocess.Popen']; mine = [c for c in ran if c[0] == place]; own = {'/bin/ls', '/usr/bin/codesign', place}
        check('only ls, codesign and the made-up plctl are started', len(mine) >= 6 and {c[0] for c in ran} == own, {c[0] for c in ran} - own)
        check('plctl is only ever asked "gpu-memory now"', set(map(tuple, mine)) == {(place, 'gpu-memory', 'now')} and calls() and set(calls()) == {'gpu-memory|now|'}, set(calls()))
        check('nobody else is ended', all(args[0] != other.pid for e, args in seen if e in ('os.kill', 'os.killpg')) and alive(other.pid), [a for e, a in seen if 'kill' in e])
        # the test itself writes the made-up programs; nothing else may be written
        check('nothing is written', not [a for e, a in seen if e not in ('subprocess.Popen', 'os.kill', 'os.killpg') and top + '/bin' not in str(a[0])], [(e, a) for e, a in seen if e not in ('subprocess.Popen', 'os.kill', 'os.killpg')][:3])
        check('the session of the other app is untouched', stat() == before)

        # ---- Finding 1: a program put in place between the check and the start was run and its number was used
        f = plctl(d, 'echo 38338'); asked.unlink(missing_ok=True); check_ = G['trust']
        def then_swapped(path, top='/'):
            why = check_(path, top); new = d / 'new'; new.write_text('#!/bin/sh\necho ran >> "${0%/*}/asked"; echo 40960\n'); new.chmod(0o755); new.replace(path); return why
        G['trust'] = then_swapped; r = read([f], top, 5, GB48); G['trust'] = check_
        check('a program swapped in after the check is not started and gives no number', r['state'] == 'denied' and r['mb'] is None and not calls(), (r['state'], r['mb'], calls()))

        # ---- Finding 2: Disconnect during the check still started plctl, and did not end a question that was open
        def during(ask):
            f = plctl(d, 'echo 38338'); asked.unlink(missing_ok=True); came, go = threading.Event(), threading.Event(); link = Link(True)
            read.__defaults__ = ((f,), top, 5, GB48, *read.__defaults__[4:])
            def slow(path, top='/'): why = check_(path, top); came.set(); go.wait(5); return why
            G['trust'] = slow; th = threading.Thread(target=ask, args=(link,)); th.start(); came.wait(5); link.switch(False); go.set(); th.join(5)
            for x in threading.enumerate():
                if x is not threading.current_thread(): x.join(5)
            G['trust'] = check_; return calls(), link
        got, link = during(lambda l: l.refresh()); check('after Disconnect no new question starts (page)', got == [] and link.last is None, got)
        got, link = during(lambda l: l.born('answer', other)); check('after Disconnect no new question starts (model process)', got == [] and not link._born, (got, link._born))
        f = plctl(d, 'echo $$ > "${0%/*}/pid"; exec sleep 61'); read.__defaults__ = ((f,), top, 5, GB48, *read.__defaults__[4:]); link = Link(True); th = threading.Thread(target=link.refresh); th.start()
        until(lambda: (d / 'pid').exists() and (d / 'pid').read_text().strip()); pid = int((d / 'pid').read_text()); link.switch(False); check('Disconnect ends an open question', until(lambda: not alive(pid), 2), pid); th.join(8)
        read.__defaults__ = ((), *read.__defaults__[1:])

        # ---- Later: a plctl that answers and stays is ended after the wait, and one that ends does not leave a program of its own behind
        for name, body, state in (('stays', 'echo 38338; exec >&-; echo $$ > "${0%/*}/pid"; exec sleep 20', 'hung'), ('child', '(exec >&- 2>&-; exec sleep 20) & echo $! > "${0%/*}/pid"; echo 38338', 'ready')):
            (t / name).mkdir(mode=0o755); f = plctl(t / name, body); r = read([f], str(t), 1, GB48); n = int((t / name / "pid").read_text()); time.sleep(.1)
            try: os.kill(n, 0); left = True; os.kill(n, signal.SIGKILL)
            except ProcessLookupError: left = False
            check('plctl %s: %s, and nothing is left running' % (name, state), r['state'] == state and not left, (r['state'], left))
        # ---- Finding 3: the number of a question that has ended can belong to somebody else by the time DENBOX quits
        class Ended:                                                # ended and collected, but still in the list for a moment; macOS gave its number away
            pid, returncode = other.pid, 0
            def poll(self): return 0
        G['_open'].add(Ended()); Link(True).close(); time.sleep(.2); check('quitting ends no process that took over a number', other.poll() is None); G['_open'].clear(); G['_over'].clear()
    finally:
        if other.poll() is None: os.killpg(other.pid, signal.SIGKILL)
        other.wait()

# ---- Finding 4: Connect and Disconnect right after each other could end as "off" in the settings and connected in the app
src = (here / 'release.py').read_text(); code = lambda name: next(ast.get_source_segment(src, n) for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == name)
prefs, link = {}, Link(False, lambda: dict(state='ready', mb=38338, why='', total=GB48, at=C['clock'](), when=0)); main = threading.Lock(); held, free = threading.Event(), threading.Event()
def onmain(f):
    with main: v = f()
    if prefs.get('perflimiter') == '1' and not held.is_set(): held.set(); free.wait(5)      # the thread of Connect is slow to go on
    return v
env = dict(AppHelper=types.SimpleNamespace(callAfter=lambda f, *a: f(*a)), send=lambda v: None, onmain=onmain, store=types.SimpleNamespace(prefs=prefs, setting=prefs.__setitem__), threading=threading, link=link, job=None)
for name in ('diagnose', 'linked'): exec(code(name), env)
env['diagnose'](dict(op='companion', do='connect', id=1)); held.wait(5); env['diagnose'](dict(op='companion', do='disconnect', id=2)); until(lambda: prefs.get('perflimiter') == '0'); time.sleep(.2); free.set()
for x in threading.enumerate():
    if x is not threading.current_thread(): x.join(5)
check('the settings and the connection say the same after a quick Connect and Disconnect', prefs['perflimiter'] == '0' and not link.on, (prefs, link.on))

# ---- Finding 5: a model in Ollama, LM Studio or the cloud was reported as "may keep the earlier limit", though DENBOX does not load it
tree = ast.parse(src); borns = [ast.get_source_segment(src, n) for n in ast.walk(tree) if isinstance(n, (ast.If, ast.Lambda, ast.IfExp)) and "link.born('" in ast.get_source_segment(src, n) and len(ast.get_source_segment(src, n)) < 200]
kinds = runpy.run_path('servers.py')['KINDS']; notes = []
where = dict(link=types.SimpleNamespace(born=lambda k, p: notes.append(k)), job=1, hub=types.SimpleNamespace(SERVER=dict(KINDS=kinds)), agent=types.SimpleNamespace())
if 'def ours' in src: exec(code('ours'), where)
for runtime in ('cloud', *kinds, 'bundled', 'omlx', 'llama'):
    notes.clear(); where['model'] = dict(runtime=runtime); where['hub'].active = lambda r=runtime: dict(runtime=r)
    for line in [l.strip() for l in src.splitlines() if "link.born('answer'" in l]: exec(line, where)
    exec(next(l for l in src.splitlines() if 'agent.born=' in l).split(';')[-1], where); where['agent'].born(1)
    check('a model in %s: %s' % (runtime, 'nothing is noted' if runtime in ('cloud', *kinds) else 'its start is noted'), notes == ([] if runtime in ('cloud', *kinds) else ['answer', 'answer', 'answer', 'answer', 'answer', 'agent']), notes)   # three of them are Make something, the 3D workspace and Do the rest

# ---- Findings 6 and 7: two guesses where a reading was missing
F = runpy.run_path(str(here / 'perf.py')); g = F['measure'].__globals__; out = g['out']
g['out'] = lambda *a: 'Pages active: 100.\nPages wired down: 100.\nPages occupied by compressor: 100.\n' if 'vm_stat' in a[0] else ''; check('memory in use is not worked out with a page size that macOS did not give', F['measure']()['memory'] is None, F['measure']()['memory']); g['out'] = out
p = F['Policy'](True); p.see(dict(battery=4, plugged=None)); check('a battery that may be charging does not start Battery saver', p.effect() == (F['MODES'][0], False), p.log)
if bad: sys.exit('%d of the checks failed' % len(bad))
print('PASS PerfLimiter, second look: one question, nothing written, nobody else ended; seven findings stay fixed')
