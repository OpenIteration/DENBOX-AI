"""Stop, many times, at random moments of each kind of step. REAL helper (DENBOX Control), REAL Agent.stop() of the tree it runs in, REAL time, on the
MADE-UP app Garden Notes. No model. The app notes by itself what reaches it and when, on the clock that all programs of this Mac share.
An event that was on its way when Stop came cannot be taken back: up to 15 ms after Stop it is counted apart. A mouse release that belongs to a press before
Stop is counted apart too. Everything else after Stop is a new action. With banner and key the helper stops itself: Stop is then the moment its report
arrives, and what reached the app between the press and that report is given as well. The key is sent through the system, not by a finger.
Usage: stopstress.py TREE STOPS HOW KIND ...   TREE: folder with control.py and agent.py; HOW: button, quit, banner or key; KIND: slider scroll typing press menu click"""
import contextlib, json, os, pathlib, queue, random, re, runpy, sqlite3, statistics, subprocess, sys, tempfile, threading, time, types
HERE = pathlib.Path(__file__).resolve().parents[2]; os.chdir(sys.argv[1]); P = pathlib.Path; C, A = runpy.run_path('control.py'), runpy.run_path('agent.py'); G = C['SHARED']['GATE']; Trouble = C['Trouble']
N, HOW, KINDS = int(sys.argv[2]), sys.argv[3], sys.argv[4:]; WAY = .015; rng = random.Random(45); kids = []; pids = []; rows = {}
def ax():
    import objc; from Foundation import NSBundle; d = {}
    objc.loadBundleFunctions(NSBundle.bundleWithPath_('/System/Library/Frameworks/ApplicationServices.framework'), d, [('AXUIElementCreateApplication', b'@i'), ('AXUIElementCopyAttributeValue', b'i@@o^@'), ('AXUIElementSetAttributeValue', b'i@@@'), ('AXUIElementPerformAction', b'i@@')]); return types.SimpleNamespace(**d)
def children(X, e, role): return [k for k in (X.AXUIElementCopyAttributeValue(e, 'AXChildren', None)[1] or []) for k in ([k] if X.AXUIElementCopyAttributeValue(k, 'AXRole', None)[1] == role else children(X, k, role))]
def banner(pid):
    """Presses "Stop Agent" on the banner of our own helper, as VoiceOver would."""
    X = ax(); app = X.AXUIElementCreateApplication(pid)
    b = [k for w in X.AXUIElementCopyAttributeValue(app, 'AXWindows', None)[1] or [] for k in children(X, w, 'AXButton')] or children(X, app, 'AXButton'); assert b, 'no banner'; return lambda: X.AXUIElementPerformAction(b[0], 'AXPress')
KEY = 'import CoreGraphics\nlet f: CGEventFlags = [.maskControl, .maskAlternate, .maskCommand]\nwhile readLine() != nil { for d in [true, false] { let e = CGEvent(keyboardEventSource: CGEventSource(stateID: .hidSystemState), virtualKey: 47, keyDown: d)!; e.flags = f; e.post(tap: .cghidEventTap); usleep(20000) } }\n'
with tempfile.TemporaryDirectory(prefix='stop-') as t:
    if HOW == 'key': P(t, 'key.swift').write_text(KEY); subprocess.run(['swiftc', t + '/key.swift', '-o', t + '/key'], check=True, capture_output=True); keys = subprocess.Popen([t + '/key'], stdin=-1, text=True); kids.append(keys)
    make = runpy.run_path(str(HERE / 'tests/makeapp.py'))['make']; made = make(t, str(HERE / 'tests/fakeapp.swift')); log = P(t, 'app.log'); P(t, 'app.log.watch').touch(); seen = P(t, 'app.log.seen'); over = make(t + '/other', str(HERE / 'tests/fakeapp.swift')) if 'click' in KINDS else None
    agent = A['Agent'](sqlite3.connect(':memory:', check_same_thread=False), types.SimpleNamespace(root=None, trusted=False), queue.Queue().put, ValueError); stop = agent.stopping; pressed = []
    def tell(e):   # what studio.py does with it
        if e == 'stop': pressed.append(time.monotonic()); stop.set(); threading.Thread(target=agent.stop).start()
    w = C['Window'](tell, lambda path: kids.append(subprocess.Popen(['control/DENBOX Control.app/Contents/MacOS/DENBOX Control', path])))
    def new(): c = C['Control'](w, stop, lambda **q: (True, False, ''), find=lambda n: dict(made)); c.gate = G['Gate'](stop, None, 1, actions=10 ** 6, seconds=10 ** 6, engine='macOS Accessibility'); c.act('use_app', dict(app='Garden Notes')); return c
    def ref(c, what):   # macOS leaves out a window of an app now and then for a moment
        for _ in range(40):
            if m := re.search(r'\[(\d+) %s' % what, c.seen): return m[1]
            time.sleep(.05); c.act('read_app', {})
        raise SystemExit('not found: %s in\n%s' % (what, c.seen))
    turn = [0]
    def step(kind, c):
        turn[0] += 1; odd = turn[0] % 2; c.gate.tried.clear(); c.gate.doubts.clear()
        if kind == 'slider': v = int(re.search(r'slider "Heat" = (\d+)', c.seen)[1]) if 'slider "Heat"' in c.seen else 30; c.act('adjust', dict(number=ref(c, 'slider'), direction='down' if v >= 30 else 'up', times='20'))
        if kind == 'scroll': down = re.search(r'scroll area "", (\d+)% down', c.seen); c.act('scroll', dict(number=ref(c, 'scroll area'), direction='bottom' if not down or int(down[1]) < 50 else 'top'))
        if kind == 'typing': c.act('type_text', dict(number=ref(c, 'text field "Label"'), text='word %d' % turn[0]))
        if kind == 'press': c.act('press', dict(number=ref(c, 'button "", no name: its')))
        if kind == 'menu': c.act('choose_menu', dict(menu='Plants > Sort by name'))
        if kind == 'click':
            X = ax(); X.AXUIElementSetAttributeValue(X.AXUIElementCreateApplication(pids[1]), 'AXFrontmost', True); time.sleep(.15); c.act('press_place', dict(across=str(AT[0]), down=str(AT[1]), what='Harvest'))
    LONG = dict(slider=1.9, scroll=1.0, typing=1.0, press=1.0, menu=1.1, click=2.6)
    try:
        can = w.ask('status', stop)
        if not (can['access'] and can['screen']): raise SystemExit('BLOCKED: this program has no Accessibility or Screen Recording permission, nothing was tried')
        c = new(); pids.append(c.app['pid']); c.act('choose_menu', dict(menu='Plants > Open shed')); time.sleep(.3)
        if 'click' in KINDS: AT = [int(x) for x in re.search(r'"Harvest"\] at (\d+)% across, (\d+)% down', c.act('read_picture', {})[0]).groups()]; subprocess.run(['/usr/bin/open', '-n', '-g', over['path']], check=True); time.sleep(1.5); pids.append(int(subprocess.run(['pgrep', '-f', over['path']], capture_output=True, text=True).stdout.split()[0]))
        c.done()
        for kind in KINDS:
            gave, back, late, wire, way, ups, stuck, before, refused, between = [], [], [], [], 0, 0, 0, 0, 0, 0
            for i in range(N):
                stop.clear(); pressed.clear(); c = new(); agent.run = dict(hand=c); agent.proc = None; had = len(seen.read_text().splitlines()) if seen.exists() else 0; at = []; go = banner(kids[-1].pid) if HOW == 'banner' else lambda: (keys.stdin.write('x\n'), keys.stdin.flush())
                def halt():
                    at.append(time.monotonic())
                    if HOW in ('banner', 'key'): go()
                    else:
                        agent.stop()
                        if HOW == 'quit': w.close()
                    back.append(time.monotonic() - at[0])
                timer = threading.Timer(rng.uniform(.02, LONG[kind]), halt); timer.start(); began = time.monotonic()
                while time.monotonic() - began < 12:
                    try: step(kind, c)
                    except Trouble as e:
                        if at: gave.append(time.monotonic() - at[0]); break
                        refused += 1; time.sleep(.05)   # not by Stop: macOS did not bring the app to the front, say
                else: raise SystemExit('Stop did not stop')
                timer.join(); c.done(); time.sleep(1.2 if kind != 'click' else 2)
                zero = pressed[0] if HOW in ('banner', 'key') else at[0]; wire.append(zero - at[0]); x = [(n, float(v) - zero) for n, v in (l.split() for l in seen.read_text().splitlines()[had:])]; downs = [v for n, v in x if n == 'down']; rest = [v for n, v in x if n == 'up']; stuck += len(downs) != len(rest)
                between += sum(at[0] - zero < v <= 0 for n, v in x if n != 'up'); before += sum(v <= 0 for n, v in x if n != 'up'); way += sum(0 < v <= WAY for n, v in x if n != 'up'); late += [v for n, v in x if n != 'up' and v > WAY]; ups += sum(u > 0 and d <= 0 for d, u in zip(downs, rest))
            f = lambda a: (lambda s: dict(n=len(s), median=round(statistics.median(s), 1), p95=s[-(-len(s) * 95 // 100) - 1], max=s[-1]))(sorted(round(v * 1000, 1) for v in a)) if a else None
            r = rows[kind] = dict(how=HOW, stops=N, engine_gave_up_ms=f(gave), stop_returned_ms=f(back), before=before, on_the_way=way, releases_of_earlier_presses=ups, left_pressed=stuck, new_after_stop=len(late), late_ms=f(late), refused_before_stop=refused, press_to_report_ms=f(wire), between_press_and_report=between)
            print('%-7s %-7s %3d stops | new after Stop %d%s | on the way %d, releases %d, left pressed %d | engine gave up ms %s | Stop returned ms %s | before %d, refused %d%s' % (kind, HOW, N, len(late), ' (ms %s)' % f(late) if late else '', way, ups, stuck, f(gave), f(back), before, refused, ' | press to report ms %s, reached the app in between %d' % (f(wire), between) if HOW in ('banner', 'key') else ''), flush=True)
    finally:
        with contextlib.suppress(Exception): w.close()
        for k in kids:
            with contextlib.suppress(OSError): k.kill()
        for p in pids:
            with contextlib.suppress(OSError): os.kill(p, 15)
bad = sum(r['new_after_stop'] + r['left_pressed'] for r in rows.values()); print(json.dumps(rows)); print('%s: %d stops, %d new actions after Stop, %d left pressed' % ('PASS' if not bad else 'FAIL', sum(r['stops'] for r in rows.values()), sum(r['new_after_stop'] for r in rows.values()), sum(r['left_pressed'] for r in rows.values()))); sys.exit(bool(bad))
