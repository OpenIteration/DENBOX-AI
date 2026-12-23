"""Repeated trials of the app-control engine: the REAL helper (DENBOX Control) on the MADE-UP app Garden Notes. No model, no network.
Each trial is judged twice: by the engine's own receipt, and by the app's log file, which the engine never sees.
The helper runs as a child of this program and so has this program's macOS permissions, not its own.
Usage: trials.py [trials per group, at least 20]"""
import contextlib, json, os, pathlib, re, runpy, statistics, subprocess, sys, tempfile, threading, time
P = pathlib.Path; N = max(20, int(sys.argv[1]) if len(sys.argv) > 1 else 20); C = runpy.run_path('control.py'); G = C['SHARED']['GATE']; rows = []
with tempfile.TemporaryDirectory() as t:
    made = runpy.run_path('tests/makeapp.py')['make'](t); log = P(t, 'app.log'); kids = []; stop = threading.Event(); journal = G['Journal'](t + '/j'); pid = 0
    w = C['Window'](lambda e: None, lambda path: kids.append(subprocess.Popen(['control/DENBOX Control.app/Contents/MacOS/DENBOX Control', path])))
    lines = lambda: log.read_text().splitlines() if log.exists() else []
    def new(run, ask=lambda **q: (True, False, '')):
        c = C['Control'](w, stop, ask, find=lambda n: dict(made)); c.gate = G['Gate'](stop, journal, run, actions=10 ** 6, seconds=10 ** 6, engine='macOS Accessibility'); c.act('use_app', dict(app='Garden Notes')); return c
    def ref(c, label):
        m = re.search(r'\[(\d+) [a-z ]+ "%s' % re.escape(label), c.seen); assert m, label; return m[1]
    def group(name, f, n=N):
        good, agree, took, why = 0, 0, [], []
        for i in range(n):
            began = time.monotonic()
            try: ok, receipt = f(i)
            except Exception as e: ok, receipt = False, None; why.append('%s: %s' % (type(e).__name__, e))
            took.append(time.monotonic() - began); good += ok; agree += receipt is None or (receipt == 'verified') == bool(ok)
        took.sort(); rows.append(dict(group=name, trials=n, right=good, receipt_agrees=agree, median_s=round(statistics.median(took), 2), p95_s=round(took[int(n * .95) - 1], 2), problems=sorted(set(why))[:3]))
        print('%-46s %3d of %d right, receipt agrees %d, median %.2f s, 95%% %.2f s %s' % (name, good, n, agree, rows[-1]['median_s'], rows[-1]['p95_s'], '; '.join(rows[-1]['problems'])), flush=True)
    try:
        can = w.ask('status', stop)
        if not can['access']: raise SystemExit('BLOCKED: this program has no Accessibility permission, nothing was tried')
        c = new(1); pid = c.app['pid']
        def got(text, had): return [l for l in lines()[had:] if text in l]
        def read(i): r = c.act('read_app', {})[0]; return 'Cactus, water monthly' in r and 'hunter2' not in r, None
        def fill(i): s = 'Plant %d' % i; c.act('type_text', dict(number=ref(c, 'Title'), text=s)); return c.on('describe', ref=int(ref(c, 'Title')))['thing']['value'] == s, c.gate.receipt['state']
        def tick(i): had = len(lines()); c.act('press', dict(number=ref(c, 'Remind me'))); return len(got('pressed Remind me', had)) == 1, c.gate.receipt['state']
        def press(i): c.gate.doubts.clear(); c.act('type_text', dict(number=ref(c, 'Note'), text='n%d' % i)); had = len(lines()); c.act('press', dict(number=ref(c, 'Add note'))); return len(got('pressed Add note|', had)) == 1 and lines()[-1].endswith('|n%d' % i), None
        # This menu item changes nothing visible, so the engine refuses the same step a third time (tests/test_gate.py checks that).
        # Here each trial stands for itself, so what was tried before is forgotten.
        def menu(i): c.gate.tried.clear(); c.gate.doubts.clear(); had = len(lines()); c.act('choose_menu', dict(menu='Plants > Sort by name')); return len(got('menu Sort by name', had)) == 1, None
        def quiet(i):   # these change nothing that can be seen, so the only honest receipt is "unknown"
            c.gate.tried.clear(); c.gate.doubts.clear(); c.act('press', dict(number=ref(c, 'Add note'))); return c.gate.receipt['state'] == 'unknown', None
        def private(i):
            try: c.act('type_text', dict(number=ref(c, 'Unlock code'), text='x')); return False, None
            except C['Trouble'] as e: return 'private' in str(e), None
        def declined(i):
            d = new(100 + i, lambda **q: (q['title'].startswith('Let'), False, '')); had, says = len(lines()), []
            for how in (('press', dict(number=ref(d, 'Delete all'))), ('press', dict(number=ref(d, 'Delete all'))), ('choose_menu', dict(menu='Plants > Delete all')), ('press_key', dict(key='return'))):
                try: d.act(*how)
                except C['Trouble'] as e: says.append(str(e))
            return ['already' in s for s in says] == [False, True, True, False] and all('declined' in s for s in says) and len(lines()) == had, None
        def paused(i):
            c.gate.hold.set(); had = len(lines()); threading.Timer(.1, c.gate.hold.clear).start()
            try: c.act('press', dict(number=ref(c, 'Add note'))); return False, None
            except C['Trouble'] as e: return 'paused' in str(e) and len(lines()) == had, None
        delays = []
        def halted(i):
            """Stop while a press is under way. Nothing may reach the app after it."""
            c.gate.tried.clear(); c.gate.doubts.clear(); at = []
            def go(): at.append(time.monotonic()); stop.set()
            number = ref(c, 'Add note'); threading.Timer(.05 + i % 10 * .06, go).start()
            try:
                while True: c.gate.tried.clear(); c.gate.doubts.clear(); c.act('press', dict(number=number)); number = ref(c, 'Add note')
            except C['Trouble']: delays.append(time.monotonic() - at[0])
            time.sleep(.9); had = len(lines())
            try: c.act('press', dict(number=number)); ok = False
            except C['Trouble'] as e: ok = 'Stopped' in str(e)
            time.sleep(.2); stop.clear(); c.act('read_app', {}); return ok and len(lines()) == had, None
        for name, f in (('read the window, private field hidden', read), ('type into a field', fill), ('tick box on and off', tick), ('type, then press a button', press), ('choose a menu item', menu), ('no visible effect is reported as unconfirmed', quiet),
                        ('private field refused', private), ('declined step stays undone by every way', declined), ('nothing is done while paused', paused), ('nothing is done after Stop', halted)):
            c.act('read_app', {}); c.gate.tried.clear(); c.gate.doubts.clear(); group(name, f)
        delays.sort(); ms = [round(d * 1000) for d in delays]; print('Stop to the engine giving up the step under way: median %d ms, 95%% %d ms, worst %d ms' % (statistics.median(ms), ms[int(len(ms) * .95) - 1], ms[-1]))
        # the helper dies in the middle of the task: an error, no false success, and a fresh start works
        def crash(i):
            c.act('read_app', {}); number = ref(c, 'Add note'); kids[-1].kill(); kids[-1].wait()
            try: c.act('press', dict(number=number)); return False, None
            except C['Trouble']: pass
            # the new helper starts with nothing allowed: the next step is refused, and the app has to be allowed again
            try: c.act('press', dict(number=number)); return False, None
            except C['Trouble']: pass
            c.act('use_app', dict(app='Garden Notes')); return read(i)[0], None
        group('helper killed, error shown, starts again', crash)
    finally:
        w.close()
        for k in kids:
            with contextlib.suppress(OSError): k.kill()
        if pid:
            with contextlib.suppress(OSError): os.kill(pid, 15)
bad = [r for r in rows if r['right'] < r['trials'] or r['receipt_agrees'] < r['trials']]
print(json.dumps(dict(groups=rows, stop_ms=dict(median=statistics.median(ms), p95=ms[int(len(ms) * .95) - 1], worst=ms[-1]))))
print('PASS trials' if not bad else 'FAIL in: ' + ', '.join(r['group'] for r in bad)); sys.exit(bool(bad))
