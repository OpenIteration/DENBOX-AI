"""Flight mode itself: the state, the locks, and the end of what is connected, over several real programs. Nothing here goes to the internet: the only address outside is one that belongs to nobody."""
import json, os, pathlib, runpy, signal, socket, subprocess, sys, tempfile, threading, time
here = pathlib.Path.cwd(); PY = sys.executable; ok = lambda t: print('ok  ', t, flush=True); os.environ['DENBOX_NO_KEYCHAIN'] = '1'
room = tempfile.TemporaryDirectory(); os.chdir(room.name); at = pathlib.Path('flight'); load = lambda: runpy.run_path(str(here / 'flight.py'))['shared'](); F = load(); assert load() is F
crashed = []; threading.excepthook = lambda a: crashed.append((a.exc_type.__name__, str(a.exc_value)))   # no thread of it may die
def until(f, s=15, why=''):
    end = time.monotonic() + s
    while not f(): assert time.monotonic() < end, why; time.sleep(.01)
def grounded(f):
    try: f()
    except F.Grounded as e: return e
    raise AssertionError('not refused')
CODE = "import runpy, sys, time, os\nF = runpy.run_path(sys.argv[1])['shared']()\n"
run = lambda text, **k: subprocess.Popen([PY, '-I', '-c', CODE + text, str(here / 'flight.py')], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, **k)

off = dict(on=False, others=False, stopped=[], damaged=False); assert F.state() == off and not at.exists() and F.look() == dict(off, left=[]) and not at.exists(), 'looking changes nothing'
with F.out('D5') as p: assert F.left() == ['D5'] and not p.cut
assert F.left() == [] and F.turn(True) == dict(on=True, others=False, stopped=[], damaged=False, left=[]) and at.stat().st_mode & 0o77 == 0 == (at / 'state.json').stat().st_mode & 0o77
for way in F.WAYS: assert F.WAYS[way] in str(grounded(lambda: F.out(way)))
assert 'another program on this Mac' in str(grounded(lambda: F.out('D30', here=True))); F.turn(True, others=True)
with F.out('D30', here=True): assert F.left() == [], 'allowed, so it is not in the way'
grounded(lambda: F.out('D30')); grounded(lambda: F.out('D1', here=True)); assert F.turn(False)['others'] is True and F.turn(True, others=False)['on']
for wrong in (dict(on=1), dict(on=None), dict(on='false'), dict(on=True, others=1)):
    try: F.turn(**wrong); raise SystemExit('taken: %s' % wrong)
    except ValueError: pass
ok('the state: off without a file, on for every way out, and other programs on this Mac only if the owner allows them')

for g, (name, ways) in F.GROUPS.items():
    v = F.turn(False, others=False, group=(g, False)); assert v['stopped'] == [g] and not v['on']; assert all(name in str(grounded(lambda: F.out(w))) and 'Flight mode is on' not in str(F.Grounded(w)) for w in ways)
    for w in set(F.WAYS) - set(ways): F.out(w).close()
    assert F.turn(True)['stopped'] == [g] and 'Flight mode is on' in str(grounded(lambda: F.out(ways[0]))) and F.turn(False)['stopped'] == [g], 'flight mode counts first and leaves the choice as it was'
    assert F.turn(group=(g, True)) == dict(off, left=[]); F.out(ways[0]).close()
F.turn(group=('connections', False)); F.out('D12', here=True).close(); grounded(lambda: F.out('D12'))   # a service on this Mac is not the internet
with F.out('D1') as p: assert F.turn(group=('git', False))['left'] == [] and not p.cut; assert F.turn(group=('cloud', False), wait=.3)['left'] == ['D1']; until(lambda: p.cut, why='what is connected is ended')
assert F.look()['left'] == [] and F.state()['stopped'] == ['cloud', 'connections', 'git']
for wrong in (dict(), dict(group=('all', False)), dict(group=('git', 0)), dict(group=('git',))):
    try: F.turn(**wrong); raise SystemExit('taken: %s' % wrong)
    except ValueError: pass
for text in ('{"on": false, "others": false, "stopped": "git"}', '{"on": false, "others": false, "stopped": ["unheard of"]}', '{"on": false, "others": false, "stopped": [["git"]]}'): (at / 'state.json').write_text(text); assert F.state()['damaged'] and F.state()['on'], text
(at / 'state.json').write_text('{"on": false, "others": true}'); assert F.state() == dict(off, others=True), 'a file from before these switches'; F.turn(False, others=False)
ok('one switch for each group: only its ways are refused, what is connected is ended, and flight mode does not change the choice')

for bad in ('', '{', '[]', '{"on": 0, "others": false}', '{"on": false}', '\0' * 50, '[' * 100000):
    (at / 'state.json').write_text(bad); assert F.state() == dict(on=True, others=False, stopped=[], damaged=True), bad[:20]; grounded(lambda: F.out('D2'))
(at / 'state.json').unlink(); (at / 'state.json').mkdir(); assert F.state()['on']; (at / 'state.json').rmdir(); (at / 'state.json').write_text('{"on": false, "others": false}'); (at / 'state.json').chmod(0); assert F.state()['on']; (at / 'state.json').unlink()
for n in range(12):   # ended by force in the middle of writing: whole, old or new
    w = run("print(1, flush=True)\nwhile True: F.turn(True, wait=0); F.turn(False, wait=0)"); w.stdout.readline(); time.sleep(.01 + n * .004); w.kill(); w.wait(); assert not F.state()['damaged']
F.turn(False); ok('a file that cannot be read means on, and no kill in the middle leaves half a file')

done = []; p = F.out('D1').ends(lambda: (time.sleep(.2), done.append(1), p.close())); v = F.turn(True); assert done == [1] and v['left'] == [] and p.cut; F.turn(False)
q = F.out('D13'); v = F.turn(True, wait=.3); assert v['left'] == ['D13'], 'what cannot be ended is named'; q.close(); assert F.look()['left'] == []; F.turn(False)
late = F.out('D1'); F.turn(True, wait=0); until(lambda: late.cut); late.ends(lambda: done.append(2)); assert done == [1, 2]; late.close(); F.turn(False); ok('turning on ends what is connected, and what does not end is named')

w = run("p = F.out('D3'); p.ends(p.close); print('in', flush=True)\nwhile not p.cut: time.sleep(.01)\nprint('cut', flush=True); sys.stdin.read()"); assert w.stdout.readline() == 'in\n' and F.left() == ['D3']
v = F.turn(True); assert v['left'] == [] and w.stdout.readline() == 'cut\n'; w.stdin.close(); w.wait(); F.turn(False)
w = run("p = F.out('D8'); print('in', flush=True); time.sleep(60)"); w.stdout.readline(); assert F.left() == ['D8']; w.kill(); w.wait(); assert F.left() == []; ok('it reaches over programs, and one that was ended by force holds nothing')

w = run("p = F.out('D11'); import subprocess; c = subprocess.Popen(['/bin/sleep', '60'], pass_fds=(p.fd,)); print(c.pid, flush=True); time.sleep(60)"); child = int(w.stdout.readline()); w.kill(); w.wait()
v = F.turn(True, wait=.2); assert v['left'] == ['D11'], 'the program that was started is still there'; os.kill(child, signal.SIGKILL); until(lambda: not F.left()); F.turn(False); ok('a program that outlives the one that started it still counts')

t = threading.Timer(.5, lambda: F.turn(True)); t.start(); began = time.monotonic(); grounded(lambda: F.output('D4', ['/bin/sleep', '30'])); assert time.monotonic() - began < 5; t.join(); F.turn(False)
assert F.output('D4', ['/bin/echo', 'a']) == b'a\n'
try: F.output('D4', ['/usr/bin/false']); raise SystemExit('no error')
except subprocess.CalledProcessError: pass
ok('a program for one question is ended in the middle, and otherwise works as before')

# Many who connect while two programs press the switch: whenever nothing is left and it is on, nobody gets in
w = run("for i in range(150): F.turn(i % 2 == 0, wait=2)\nF.turn(True)\nprint('done', flush=True)"); go, wrong, n = True, [], [0, 0]
def connect():
    while go:
        try:
            with F.out('D2') as p: n[0] += 1; p.ends(lambda: None)
        except F.Grounded: n[1] += 1
many = [threading.Thread(target=connect) for _ in range(8)]; [x.start() for x in many]
for i in range(60): F.turn(i % 2 == 1, wait=2)
w.wait(60); assert F.turn(True)['left'] == [] and F.left() == []; before = n[0]; time.sleep(.3); assert n[0] == before; go = False; [x.join() for x in many]; assert min(n) > 5, n; ok('presses from two programs while eight connect: one clear state (%d in, %d refused)' % tuple(n))

F.turn(False); import shutil; shutil.rmtree(at); p = F.out('D1'); done = []; p.ends(lambda: (done.append(1), p.close())); assert F.turn(True)['left'] == [] and done == [1]; F.turn(False); ok('the folder may go and come back: the look-out follows')

LOOK = "import socket\nfor f, k, a in ((2, 1, ('192.0.2.1', 80)), (2, 2, ('192.0.2.1', 53)), (30, 1, ('2001:db8::1', 80))):\n s = socket.socket(f, k); s.settimeout(1)\n try: s.connect(a); print('OUT')\n except OSError as e: print(e.errno)\ntry: socket.getaddrinfo('example.invalid', 80); print('OUT')\nexcept OSError: print('name')\ns = socket.socket(1); s.settimeout(1)\ntry: s.connect('/private/var/run/mDNSResponder'); print('OUT')\nexcept OSError as e: print(e.errno)\na = socket.socket(); a.bind(('127.0.0.1', 0)); a.listen(); socket.create_connection(a.getsockname(), 2); print('here')"
look = lambda: subprocess.run(F.fenced([PY, '-I', '-c', LOOK]), capture_output=True, text=True, timeout=60); assert 'OUT' in look().stdout, 'without the fence this test sees the way out'; F.turn(True); said = look(); assert said.stdout.split() == ['1', '1', '1', 'name', '1', 'here'], (said.stdout, said.stderr)
F.turn(False); assert F.fenced(['a']) == ['a']; ok('the fence for programs: no TCP, UDP, IPv6 or name lookup to the outside, and connections inside this Mac')
a = time.perf_counter(); [F.out('D1').close() for _ in range(300)]; print('      one question costs %.2f ms' % ((time.perf_counter() - a) / .3)); assert not crashed, crashed; print('PASS flight mode itself')
