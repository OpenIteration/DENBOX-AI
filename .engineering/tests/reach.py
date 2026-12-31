"""Scrolling, sliders, controls without names, text in the picture, marked places, a moved window and the helper's own stop.
REAL helper on the MADE-UP app. No model. The helper has the macOS permissions of the program that starts this test.
Run: build/runtime/bin/python3 -IB .engineering/tests/reach.py [rounds]"""
import contextlib, json, os, pathlib, re, runpy, statistics, subprocess, sys, tempfile, threading, time
os.chdir(pathlib.Path(__file__).resolve().parents[2])
P = pathlib.Path; C = runpy.run_path('control.py'); Trouble, Declined = C['Trouble'], C['Declined']; ROUNDS = int(sys.argv[1]) if len(sys.argv) > 1 else 3
IDLE = C['SHARED']['Person']().ago() if 'Person' in C['SHARED'] else runpy.run_path('browse.py')['Person']().ago()
if IDLE < 120: sys.exit('SKIPPED: somebody used this Mac %d s ago, and this test brings a made-up app to the front for moments' % IDLE)
bad = 0; kids = []; pid = 0; took = {}
def check(name, ok, detail=''):
    global bad; print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' | ' + str(detail)[:900]), flush=True); bad += not ok
with tempfile.TemporaryDirectory() as t:
    made = runpy.run_path('tests/makeapp.py')['make'](t); log = t + '/app.log'
    def launch(path): kids.append(subprocess.Popen(['control/DENBOX Control.app/Contents/MacOS/DENBOX Control', path]))
    stop, asked, events = threading.Event(), [], []; YES, NO = (True, False, ''), (False, False, '')
    say = [lambda q: YES]
    def ask(**q): asked.append(q); return say[0](q)
    w = C['Window'](events.append, launch); new = lambda: C['Control'](w, stop, ask, find=lambda n: dict(made) if n == 'Garden Notes' else None)
    lines = lambda: P(log).read_text().splitlines() if P(log).exists() else []
    def act(c, name, **k):
        began = time.time(); r = c.act(name, {a: str(b) for a, b in k.items()}); took.setdefault(name, []).append(time.time() - began); return r[0]
    def no(f, says, kind=Trouble):
        try: r = f()
        except Trouble as e: return says.lower() in str(e).lower() and isinstance(e, kind) or 'said: ' + str(e)
        return 'allowed: ' + str(r)[:300]
    n_ = lambda text, what: (re.search(r'\[(\d+) %s' % what, text) or [0, '0'])[1]
    try:
        can = w.ask('status', stop); print('INFO permissions of this test: ' + json.dumps({k: can[k] for k in ('access', 'screen', 'hotkey')}), flush=True)
        if not (can['access'] and can['screen']): sys.exit('SKIPPED: this program has no Accessibility or Screen Recording permission')
        c = new(); r = act(c, 'use_app', app='Garden Notes'); pid = c.app['pid']; r = act(c, 'choose_menu', menu='Plants > Open shed')
        check('the scroll area shows its position', re.search(r'\[\d+ scroll area "", 0% down\]', r), r); check('a control without a name is described', 'its maker calls it lamp-switch' in r, r); check('rows below the visible part are not shown yet', '"Tool 1"' in r and '"Tool 60"' not in r, r)
        n = len(asked); r = act(c, 'scroll', number=n_(r, 'scroll area'), direction='down'); check('scrolling shows further rows, is confirmed, and needs no question', '"Tool 8"' in r and '"Tool 1"' not in r and c.gate.receipt['state'] == 'verified' and len(asked) == n, c.gate.receipt)
        seen = set(re.findall(r'"Tool (\d+)"', r)) | {str(i) for i in range(1, 7)}; steps = 1
        while steps < 25:
            x = no(lambda: globals().update(r=act(c, 'scroll', number=n_(r, 'scroll area'), direction='down')), 'already at that end')
            if x is True: break
            seen |= set(re.findall(r'"Tool (\d+)"', r)); steps += 1
        check('page by page no row is skipped, and the end is reported', len(seen) == 60 and x is True, (sorted(set(map(str, range(1, 61))) - seen), x)); r = act(c, 'scroll', number=n_(r, 'scroll area'), direction='top'); check('back to the top', '"Tool 1"' in r, r)
        r = act(c, 'adjust', number=n_(r, 'slider'), direction='up', times=2); check('a slider moves by steps and says where it is', lines()[-1] == 'heat 7' and c.gate.receipt['state'] == 'verified', (lines()[-3:], c.gate.receipt))
        r = act(c, 'press', number=n_(r, 'button "", no name: [^\\]]*lamp')); check('a control without a name can be pressed, and the question says what is known', lines()[-1] == 'lamp' and 'lamp-switch' in asked[-1]['line'] and asked[-1]['always'] is None, (lines()[-2:], asked[-1]))
        P(log + '.ghost').touch(); time.sleep(.6); r = act(c, 'read_app')
        # a panel comes up above the place while the question is open, with another button exactly there
        LAMP = next((y for y in range(10, 95) if (lambda d: d.get('underkind') == 'button' and not d.get('under'))(w.ask('aim', stop, pid=pid, x=.5, y=y / 100, path=t + '/lamp.png').get('thing', {}))), 0) + 1
        r = act(c, 'read_app'); say[0] = lambda q: (P(log + '.panel').touch(), time.sleep(.8), YES)[2]
        c.gate.tried.clear(); c.gate.doubts.clear(); had = len(lines()); x = no(lambda: act(c, 'press_place', across=50, down=LAMP, what='lamp'), 'changed'); check('a button of a panel that came up above the approved place is not pressed', x is True and len(lines()) == had and 'lamp-switch' in r, (x, lines()[had:]))
        say[0] = lambda q: YES; x = no(lambda: act(c, 'press_place', across=50, down=LAMP, what='lamp'), 'covers that place'); check('a place under a panel is refused before the question', x is True and len(lines()) == had, (x, lines()[had:])); P(log + '.panel').unlink(); time.sleep(.6)
        act(c, 'press_place', across=50, down=LAMP, what='lamp'); check('without the panel the same place works', lines()[had:] == ['lamp'], (lines()[had:], LAMP, c.gate.receipt, asked[-1]['title'], w.ask('aim', stop, pid=pid, x=.5, y=LAMP / 100, path=t + '/lamp.png'), w.ask('read', stop, pid=pid)['text'][-700:]))
        P(log + '.ghost').unlink(); time.sleep(.6)
        c.gate.actions = 400
        for i in range(ROUNDS):
            c.gate.tried.clear(); c.gate.doubts.clear()   # the rounds come back to the same states on purpose; the guard against that has its own test
            for f in ('.move', '.home'): P(log + f).unlink(missing_ok=True)
            P(log + ('.move' if i % 2 else '.home')).touch(); time.sleep(.5)
            r = act(c, 'read_picture'); m = n_(r, 'spot "Harvest"'); had = len(lines()); x = act(c, 'press', number=m); check('round %d: drawn text is found and pressed, window at %s' % (i + 1, 'left' if i % 2 else 'right'), lines()[had:] == ['drawn Harvest'] and asked[-1]['picture'].startswith('data:image/png') , (lines()[had:], r[:500], c.gate.receipt))
            if not i: check('a changed picture is noticed and is no proof', c.gate.receipt['state'] == 'unknown' and c.gate.receipt['moved'], c.gate.receipt)
            r = act(c, 'read_picture'); act(c, 'press', number=n_(r, 'spot "Water"'))
        # a place without any text, and a window that moves between the question and the press
        r = act(c, 'read_picture'); at = re.search(r'"Harvest"\] at (\d+)% across, (\d+)% down', r); sx, sy = int(at[1]) + 21, int(at[2])
        def moves(q): P(log + '.home').unlink(missing_ok=True); P(log + '.move').touch(); time.sleep(.7); return YES
        P(log + '.move').unlink(missing_ok=True); P(log + '.home').touch(); time.sleep(.6); say[0] = moves; had = len(lines()); act(c, 'press_place', across=sx, down=sy, what='the sun'); check('a place without a name is pressed, also after the window moved', lines()[had:] == ['drawn sun'] and 'the sun' in json.dumps(asked[-1]['facts']) and 'marked place' in asked[-1]['line'], (lines()[had:], asked[-1], sx, sy))
        # something else is there by the time the owner answers
        def other(q): w.ask('busy', threading.Event(), text='x'); P(log + '.paint').touch(); time.sleep(.7); return YES
        say[0] = other; c.gate.tried.clear(); c.gate.doubts.clear(); had = len(lines()); check('a place that looks different by the time of the press is not pressed', no(lambda: act(c, 'press_place', across=sx, down=sy, what='sun'), 'changed') is True and len(lines()) == had, lines()[had:]); P(log + '.paint').unlink(); time.sleep(.5); say[0] = lambda q: YES
        check('a place outside the window is refused', no(lambda: act(c, 'press_place', across=120, down=5, what='x'), 'outside') is True)
        say[0] = lambda q: NO; had = len(lines()); check('declined', no(lambda: act(c, 'press_place', across=sx, down=sy, what='sun'), 'declined', Declined) is True); check('a refused unnamed place closes all unnamed places in this task', no(lambda: act(c, 'press_place', across=sx, down=sy - 12, what='other'), 'already declined') is True and len(lines()) == had)
        # a button that cannot be pressed and a field that cannot be filled in: with the mouse and the keyboard, and the question says so
        import AppKit; ahead = lambda: AppKit.NSWorkspace.sharedWorkspace().frontmostApplication(); AppKit.NSRunLoop.currentRunLoop().runUntilDate_(AppKit.NSDate.dateWithTimeIntervalSinceNow_(.1)); before = ahead().processIdentifier()
        c = new(); say[0] = lambda q: YES; act(c, 'use_app', app='Garden Notes'); r = act(c, 'choose_menu', menu='Plants > Open booth'); bell, slate = n_(r, 'button "Sort pots"'), n_(r, 'text field "Slate"'); had = len(lines())
        plan, cover = c.outline([(bell, None), (slate, 'Tea at 4, für Ömer 🌷')]); check('a plan says which steps need the mouse and the keyboard', '(by mouse)' in plan[0] and '(by keyboard)' in plan[1] and all(x[4] for x in cover), (plan, cover))
        r = act(c, 'press', number=bell); check('a button without a way to press it is clicked, once, and the question says so', lines()[had:] == ['clicked Sort pots'] and 'mouse' in asked[-1]['note'] and '"Pots sorted"' in r and c.gate.receipt['moved'], (lines()[had:], asked[-1], c.gate.receipt, r))
        r = act(c, 'type_text', number=n_(r, 'text field "Slate"'), text='Tea at 4, für Ömer 🌷'); check('a field that cannot be filled in is typed into, letter for letter', '"Slate" = "Tea at 4, für Ömer 🌷"' in r and 'keyboard' in asked[-1]['note'] and c.gate.receipt['state'] == 'verified', (asked[-1], c.gate.receipt, r))
        time.sleep(.5); AppKit.NSRunLoop.currentRunLoop().runUntilDate_(AppKit.NSDate.dateWithTimeIntervalSinceNow_(.2)); check('afterwards the app that was in front is there again', before == pid or ahead().processIdentifier() == before, (before, pid, ahead().processIdentifier()))
        had = len(lines()); check('a field that holds something is not typed into that way', no(lambda: act(c, 'type_text', number=n_(r, 'text field "Full slate"'), text='new'), 'only for one line') is True and '"Full slate" = "old words"' in act(c, 'read_app') and len(lines()) == had)
        r = act(c, 'choose_menu', menu='Plants > Open booth'); check('nor a text of two lines', no(lambda: act(c, 'type_text', number=n_(r, 'text field "Slate"'), text='one\ntwo'), 'only for one line') is True)
        c.gate.tried.clear(); c.gate.doubts.clear(); r = act(c, 'read_app'); P(log + '.away').touch(); x = no(lambda: act(c, 'type_text', number=n_(r, 'text field "Slate"'), text='abcdefgh'), 'nothing'); check('of two windows in the same place the one in front is meant; when the cursor leaves the field, the typing ends there and it is not called done', '"Slate" = "abc"' in act(c, 'read_app') and c.gate.receipt['state'] == 'unknown' and 'of 8 characters' in str(c.gate.receipt), (x, c.gate.receipt)); P(log + '.away').unlink(); c.done()
        # the helper's own stop, without DENBOX noticing: the real hot key is pressed by the system's event stream
        c = new(); say[0] = lambda q: YES; act(c, 'use_app', app='Garden Notes'); had = len(lines()); events.clear()
        swift = P(t) / 'key.swift'; swift.write_text('import CoreGraphics\nlet f: CGEventFlags = [.maskControl, .maskAlternate, .maskCommand]\nfor d in [true, false] { let e = CGEvent(keyboardEventSource: CGEventSource(stateID: .hidSystemState), virtualKey: 47, keyDown: d)!; e.flags = f; e.post(tap: .cghidEventTap); usleep(40000) }\n')
        subprocess.run(['swiftc', str(swift), '-o', t + '/key'], check=True, capture_output=True); person = c.person; act(c, 'press_key', key='tab'); time.sleep(.1); check('what the helper sends is not taken for the owner', not person.used(pid)); person.forget(); time.sleep(.05); began = time.time(); subprocess.run([t + '/key'], check=True); byhand = person.used(pid)
        while 'stop' not in events and time.time() - began < 3: time.sleep(.002)
        check('the stop key reaches DENBOX (key sent through the system, not by a finger)', 'stop' in events); print('INFO stop key to DENBOX: %d ms, including starting the key program' % ((time.time() - began) * 1000))
        print('INFO a key that a program sends through the system counts as the owner: %s (docs/KNOWN_ISSUES.md). The last real one was %d s ago' % ('yes' if byhand else 'no', person.ago()))
        check('the helper itself refuses every further step', all(w.ask(op, stop, pid=pid, ref=1, expect={}, path=['Plants', 'Water all'], key='tab').get('stopped') for op in ('press', 'key', 'choose', 'fill', 'scroll', 'adjust', 'click', 'open')) and len(lines()) == had)
        check('reading still works after a stop', 'text' in w.ask('read', stop, pid=pid)); c.done()
        c = new(); act(c, 'use_app', app='Garden Notes'); r = act(c, 'read_app'); act(c, 'adjust', number=n_(r, 'slider'), direction='down'); check('the next task works again', lines()[-1].startswith('heat')); c.done()
        for k, v in sorted(took.items()): print('INFO %-13s median %4d ms, worst %4d ms, %d times' % (k, statistics.median(v) * 1000, max(v) * 1000, len(v)))
    finally:
        w.close()
        for k in kids:
            with contextlib.suppress(OSError): k.kill()
        if pid:
            with contextlib.suppress(OSError): os.kill(pid, 15)
print(('PASS' if not bad else 'FAIL') + ' reach: scrolling, sliders, unnamed controls, drawn controls, marked places, stop in the helper'); sys.exit(bool(bad))
