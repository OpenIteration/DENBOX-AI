"""When DENBOX AI is ended by force, nothing it started goes on (guard.py). A stand-in for the app starts harmless programs of every kind and is killed."""
import json, os, pathlib, re, runpy, shutil, signal, subprocess, sys, tempfile, time
here = pathlib.Path.cwd(); P = pathlib.Path; bad = []; sys.dont_write_bytecode = True
def check(name, ok, detail=''):
    if not ok: bad.append(name)
    print('ok  ' if ok else 'FAIL', name, '' if ok else '| ' + str(detail)[:400], flush=True)
def until(f, seconds=8):
    end = time.monotonic() + seconds
    while not f() and time.monotonic() < end: time.sleep(.02)
    return bool(f())
def alive(pid): return subprocess.run(['/bin/ps', '-o', 'stat=', '-p', str(pid)], capture_output=True, text=True).stdout.strip()[:1] not in ('', 'Z')
APP = '''import json, os, pathlib, runpy, signal, subprocess, sys, time
outlive = runpy.run_path('guard.py')['begin'](); W = dict(start_new_session=True); py = lambda code, **k: subprocess.Popen([sys.executable, '-I', '-c', code], **{'stdout': subprocess.DEVNULL, **k})
stubborn = "import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);print(1,flush=True);time.sleep(60)"
p = dict(polite=py("import time;time.sleep(60)", **W), stubborn=py(stubborn, stdout=-1, **W), speaking=subprocess.Popen(['/bin/sleep', '60'], stdout=subprocess.DEVNULL))
p['stubborn'].stdout.readline()
tree = subprocess.Popen(['/bin/sh', '-c', 'sleep 60 & echo $!; exec sleep 60'], stdout=-1, text=True, **W); p['engine'] = tree; ids = dict(child=int(tree.stdout.readline()))
gone = subprocess.Popen(['/bin/sh', '-c', 'sleep 60 >/dev/null & echo $!'], stdout=-1, text=True, **W); ids['orphan'] = int(gone.stdout.readline()); gone.wait()   # it has ended, what it started has not
p['hung'] = py("import time;time.sleep(60)", **W); time.sleep(.2); os.kill(p['hung'].pid, signal.SIGSTOP)      # as a plctl that never answers
subprocess.run(['/usr/bin/true'])
if sys.argv[1] == 'guard dies':
    kids = subprocess.run(['/bin/ps', '-axo', 'pid=,ppid=,command='], capture_output=True, text=True).stdout.splitlines(); g = [int(l.split()[0]) for l in kids if l.split()[1] == str(os.getpid()) and 'guard.py' in l]
    assert len(g) == 1, g; os.kill(g[0], 9); time.sleep(.2); p['after'] = py("import time;time.sleep(60)", **W)
ids.update({k: v.pid for k, v in p.items()}); free = subprocess.Popen(['/bin/sleep', '20'], stdout=subprocess.DEVNULL, **W); outlive(free); ids['outlives'] = free.pid; print(json.dumps(ids), flush=True)
if sys.argv[1] == 'crash': os.abort()
if sys.argv[1] == 'quit': sys.exit()
time.sleep(60)
'''
with tempfile.TemporaryDirectory() as t:
    shutil.copy(here / 'guard.py', t); P(t, 'app.py').write_text(APP); ours = lambda: [l for l in subprocess.run(['/bin/ps', '-axo', 'pid=,command='], capture_output=True, text=True).stdout.splitlines() if t in l and 'guard.py' in l]
    for how, said in (('kill', 'ended by force'), ('crash', 'crashed'), ('quit', 'quit and left something behind'), ('guard dies', 'ended by force, after the guard was')):
        a = subprocess.Popen([sys.executable, '-I', 'app.py', how], cwd=t, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True); ids = json.loads(a.stdout.readline() or 'null')
        if not ids: check('the app %s: the stand-in worked' % said, False); continue
        keep = ids.pop('outlives')
        if how in ('kill', 'guard dies'): check('while the app runs, everything goes on', all(map(alive, ids.values())) and len(ours()) == 1, (ids, ours())); a.kill()
        a.wait()
        if how == 'guard dies': ids.pop('orphan')   # nobody knows it any more: its program had ended before the new guard began
        check('the app %s: nothing it started is left: asked first, by force after two seconds' % said, until(lambda: not any(map(alive, ids.values())), 6), {k: v for k, v in ids.items() if alive(v)})
        check('the guard ends too, and what has to outlive the app does', until(lambda: not ours()) and alive(keep), ours()); os.kill(keep, 9); a.stdout.close()
        for v in ids.values():
            if alive(v): os.kill(v, 9)
G = runpy.run_path('guard.py'); s = subprocess.Popen(['/bin/sleep', '20'], start_new_session=True); start = G['born'](s.pid)
G['finish']([(s.pid, (start[0] - 100, start[1]), True)], .2); check('a number that belongs to another program by now is left alone', s.poll() is None and start)
G['finish']([(s.pid, None, True)], .2); check('also when ours had ended before its start could be read', s.poll() is None)
G['finish']([(s.pid, start, True)], .2); check('and with the right start it is ended', s.wait(2) == -signal.SIGTERM); check('nobody there: nothing happens', G['born'](s.pid) is None and G['finish']([(s.pid, start, True)], .1) is None)
app = P('studio.py').read_text(); check('the app calls it before it starts anything', app.index("run_path('guard.py')['begin']()") < app.index("run_path('store.py')") and app.count('outlive(') == 1 and any(l.strip().startswith('again=subprocess.Popen(') and "'reopen',str(os.getpid())" in l and l.endswith(';outlive(again)') for l in app.splitlines()))
other = [f.name for f in here.glob('*.py') if re.search(r'from subprocess import|import subprocess as|os\.(fork|posix_spawn|spawn|system|popen)|pty\.(fork|spawn)|NSTask|multiprocessing', f.read_text())]; check('every part of the app starts programs in the one way the guard sees', not other, other)
print('PASS nothing goes on without the app' if not bad else '%d FAILED' % len(bad)); sys.exit(bool(bad))
