"""Usage: python3 .engineering/tests/built_flight.py <folder that holds a built DENBOX AI.app>
Flight mode inside a built app, looked at from outside: the command, an answer, the local API and embeddings with a data folder of their own, while lsof lists again and again what the app's programs are connected to.
No window, no Keychain, nothing of the installed app, and nothing is asked of the internet. A look every 0.1 s can miss a very short connection; tests/test_flightways.py covers those."""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile, threading, time, urllib.request
P = pathlib.Path; app = P(sys.argv[1]).resolve() / 'DENBOX AI.app'; R = app / 'Contents/Resources'; here = P(__file__).resolve().parents[2]; PY = R / 'runtime/bin/python3'
room = tempfile.TemporaryDirectory(prefix='DENBOXFlight.'); T = P(room.name).resolve(); D = T / 'data'; (D / 'models').mkdir(parents=True); (T / 'bin').mkdir(); X = T / 'bin/denbox'; X.symlink_to(R / 'bin/denbox')
for f in (R / 'denbox').iterdir(): (D / f.name).symlink_to(f)
(D / 'denbox-runtime').symlink_to(R / 'runtime'); env = dict(PATH='/usr/bin:/bin:/usr/sbin:/sbin', HOME=str(T), DENBOX_HOME=str(D), DENBOX_NO_KEYCHAIN='1', LANG='en_US.UTF-8', TMPDIR=str(T) + '/')
def run(*a, code=0):
    r = subprocess.run([X, *a], env=env, cwd=T, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=110); assert code is None or r.returncode == code, (a, r.returncode, r.stdout[-600:], r.stderr[-600:]); return r
subprocess.run([PY, '-I', here / 'tests/tinymodel.py', D / 'models/tiny', 'qwen3', '73'], check=True, capture_output=True, env=env); p = D / 'models/tiny'; k = 'made-here/Tiny-Model@' + 'a' * 12
(D / 'models/registry.json').write_text(json.dumps({k: dict(repo='made-here/Tiny-Model', commit='a' * 40, path=str(p), runtime='bundled', kind='text', state='READY', installed=time.time(), license='mit', size=sum(f.stat().st_size for f in p.iterdir()))}))

seen, looks, programs, done = set(), [0], set(), threading.Event()
def watch():
    while not done.is_set():
        rows = [l.split(None, 2) for l in subprocess.run(['/bin/ps', '-axo', 'pid=,ppid=,command='], capture_output=True, text=True).stdout.splitlines()]; ours = {r[0] for r in rows if len(r) > 2 and (str(app) in r[2] or str(T) in r[2])}
        while more := {r[0] for r in rows if r[1] in ours} - ours: ours |= more
        ours.discard(str(os.getpid())); programs.update(ours)
        if ours:
            for l in subprocess.run(['/usr/sbin/lsof', '-nP', '-i', '-a', '-p', ','.join(ours)], capture_output=True, text=True).stdout.splitlines()[1:]: seen.add(' '.join(l.split()[8:]))
        looks[0] += 1; done.wait(.1)
eye = threading.Thread(target=watch, daemon=True)
try:
    v = json.loads(run('flight', 'on', '--json').stdout); assert v['on'] and v['left'] == [] and (D / 'flight/state.json').exists(); eye.start()
    for a in (('search', 'anything'), ('pull', 'nobody/nothing', '--yes')): r = run(*a, code=None); assert r.returncode and 'Flight mode is on' in r.stdout + r.stderr, (a, r)
    assert run('run', 'Tiny-Model', 'hello', '--max-tokens', '12', '--quiet').stdout.strip(); run('server', 'start', '--port', '18734'); key = run('keys', 'new', 'test').stdout.strip().split()[-1]
    ask = urllib.request.Request('http://127.0.0.1:18734/v1/chat/completions', json.dumps(dict(model='Tiny-Model', max_tokens=200, messages=[dict(role='user', content='hi')])).encode(), {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
    assert json.load(urllib.request.build_opener(urllib.request.ProxyHandler({})).open(ask, timeout=100))['object'] == 'chat.completion'; assert len(run('embed', 'a text').stdout) > 1000; time.sleep(.5)
finally: run('server', 'stop', code=None); done.set(); eye.join(5)
local = lambda s: all(re.match(r'(127\.0\.0\.1|\[::1\]|localhost):', end) for end in s.split(' ')[0].split('->')); outside = [s for s in seen if not local(s)]
assert not outside, outside; assert any('18734' in s for s in seen) and looks[0] > 5, ('the look saw nothing at all', looks, seen)
v = json.loads(run('flight', 'off', '--json').stdout); assert not v['on']; subprocess.run(['/usr/bin/codesign', '--verify', '--strict', '--deep', app], check=True)
print('PASS flight mode inside the built app: refused %s, answered and served on this Mac; %d looks at %d programs saw only connections inside this Mac (%d different)' % ('search and pull', looks[0], len(programs), len(seen)))
