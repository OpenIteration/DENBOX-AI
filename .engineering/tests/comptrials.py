"""Whole tasks of DENBOX CompControl with everything real but the app: agent.py, gate.py, control.py, the helper DENBOX Control, agentworker.py, skydive.py and a real model.
The app is made up and transparent (tests/compapp.swift), and its own log says what reached it. Each task is judged by that log, not by what the model says.
The helper runs as a child of this program and so has this program's macOS permissions, not its own. Nothing leaves this Mac.
Usage: comptrials.py <folder of an MLX model> [seconds]     run with build/runtime/bin/python3 from the root of the project"""
import json, os, pathlib, plistlib, queue, random, runpy, secrets, sqlite3, statistics, subprocess, sys, tempfile, threading, time, types
P = pathlib.Path; HERE = P.cwd(); model = str(P(sys.argv[1]).resolve()); most = float(sys.argv[2]) if len(sys.argv) > 2 else 60; pick = random.SystemRandom()
A, C = runpy.run_path('agent.py'), runpy.run_path('control.py'); G = C['SHARED']['GATE']; about = json.loads((P(model) / 'config.json').read_text()); kids, rows = [], []
def build(folder):
    app = P(folder).resolve() / 'Comp Trial.app'; (app / 'Contents/MacOS').mkdir(parents=True); bundle = 'example.comp.trial.r' + secrets.token_hex(4)
    (app / 'Contents/Info.plist').write_bytes(plistlib.dumps(dict(CFBundleExecutable='Comp Trial', CFBundleIdentifier=bundle, CFBundleName='Comp Trial', CFBundlePackageType='APPL', LSMinimumSystemVersion='14.0', LSUIElement=True)))
    subprocess.run(['swiftc', '-swift-version', '5', 'tests/compapp.swift', '-o', app / 'Contents/MacOS/Comp Trial'], check=True, stderr=subprocess.DEVNULL); subprocess.run(['codesign', '--force', '--sign', '-', app], check=True, capture_output=True)
    return dict(name='Comp Trial', bundle=bundle, path=str(app), pid=0)
class Problem(Exception): pass
with tempfile.TemporaryDirectory() as t:
    made = build(t); log = P(t, 'app.log'); home = P(t, 'home'); home.mkdir()
    for n in os.listdir(HERE):   # a data folder of its own, with the program linked into it
        if not n.startswith('.') and n not in ('flight', 'journal', 'checkpoints', 'models', 'active-model.json'): (home / n).symlink_to(HERE / n)
    (home / 'denbox-runtime').exists() or (home / 'denbox-runtime').symlink_to(HERE / 'build/runtime'); os.chdir(home)
    record = dict(key='trial', runtime='bundled', path=model, model=model, repo=P(model).name, kind='vision' if isinstance(about.get('vision_config'), dict) else 'text')
    w = C['Window'](lambda e: None, lambda path: kids.append(subprocess.Popen(['control/DENBOX Control.app/Contents/MacOS/DENBOX Control', path])))
    out = queue.Queue(); dev = types.SimpleNamespace(root=None, trusted=False)
    far = dict(Computer=lambda stop, ask: C['Control'](w, stop, ask, find=lambda n: dict(made)))
    a = A['Agent'](sqlite3.connect(t + '/d.db', check_same_thread=False), dev, out.put, Problem, far=far, gate=G['Gate'], journal=G['Journal'](t + '/j')); a.env = {**os.environ, 'HARBOR_MODEL': json.dumps(record)}; a.model = dict(record)
    def task(goal, say=lambda q: (True, False), during=None):
        """(answer, state, questions, seconds to the first question, seconds in all). say: the owner's answer to a question."""
        began, asked, first = time.monotonic(), [], None; a.start(goal, 'Computer', app=dict(made), commands=True); last = 0
        while True:
            v = out.get(timeout=100)['agent']
            if 'ended' in v: run, answer, state = v['ended']; a.finish(run, answer, state); return answer, state, asked, first, time.monotonic() - began, run
            q = (v.get('live') or {}).get('waiting')
            if q and q['ask'] != last:
                last = q['ask']; first = first or time.monotonic() - began; asked.append(q); r = say(q)
                if r: a.decide(q['ask'], *r)
            if during: during(v.get('live') or {})
    def app(*how):
        log.unlink(missing_ok=True); p = subprocess.Popen([made['path'] + '/Contents/MacOS/Comp Trial', str(log), *how]); kids.append(p); time.sleep(.8); return p
    def seen(): return log.read_text().splitlines() if log.exists() else []
    def note(name, ok, r): rows.append((name, bool(ok), r[3], r[4])); print('%-5s %-22s %5.1f s, first question after %s s, %d questions: %s | %s' % ('right' if ok else 'WRONG', name, r[4], '%.1f' % r[3] if r[3] else '-', len(r[2]), r[0].split('\n')[0][:110], seen()[-8:]), flush=True)
    try:
        can = w.ask('status', threading.Event())
        if not can['access']: raise SystemExit('BLOCKED: this program has no Accessibility permission, nothing was tried')
        end = time.monotonic() + most; turn = 0
        while turn < 1 or time.monotonic() < end:
            turn += 1; x, y = (24, 7) if turn == 1 else (pick.randrange(12, 99), pick.randrange(3, 60)); p = app(); r = task('Multiply %d by %d in Calculator' % (x, y)); keys = [l[4:] for l in seen() if l.startswith('key ')]
            note('calculator %d x %d' % (x, y), r[1] == 'done' and str(x * y) in r[0] and keys == [*str(x), 'Multiply', *str(y), 'Equals'] and seen()[-1] == 'result %d' % (x * y), r); p.kill(); p.wait()
            p = app('cards'); i, who = pick.choice(((0, 'Ingrid'), (1, 'Tomasz'))); words = pick.choice(('Hello from DENBOX', 'Tea at four', 'Zwölf Äpfel')); r = task('Type “%s” into the Title field of the card of %s and keep that card' % (words, who))
            note('the right one of two', r[1] == 'done' and seen() == ['keep %d|%s' % (i, words)], r); p.kill(); p.wait()
            if turn == 1:
                p = app(); r = task('Multiply 24 by 7 in Calculator', lambda q: (False, False)); note('declined: nothing done', not seen() and 'declined' in r[0], r); p.kill(); p.wait()
                p = app(); at = []
                ends = threading.Event()
                def halt(q): threading.Thread(target=lambda: (at.append(time.monotonic()), a.stop(), at.append(time.monotonic()), ends.set())).start()
                r = task('Multiply 24 by 7 in Calculator', halt); ends.wait(5); note('stopped at the question', not seen() and r[1] == 'stopped', r); print('      stop took %.0f ms' % ((at[1] - at[0]) * 1000)); p.kill(); p.wait()
                p = app(); had = []
                def rest(q):   # paused while the plan is open: nothing is taken for an answer, and the plan is asked about again
                    had.append(q['title'])
                    if len(had) > 1: return True, False
                    a.pause(True); threading.Timer(.6, lambda: a.pause(False)).start()
                r = task('Multiply 24 by 7 in Calculator', rest); note('paused at the plan', had == ['Do these steps?'] * 2 and r[1] == 'done' and seen()[-1] == 'result 168', r); p.kill(); p.wait()
                p = app('cards'); r = task('Is any card kept already?'); note('a question', not seen() and r[1] == 'done', r); p.kill(); p.wait()
    finally:
        w.close()
        for k in kids:
            if k.poll() is None: k.kill()
    good = sum(r[1] for r in rows); print('%d of %d right; first question after %.1f s, whole task %.1f s (median, with loading the model each time)' % (good, len(rows), statistics.median([r[2] for r in rows if r[2]]), statistics.median([r[3] for r in rows]))); sys.exit(good != len(rows))
