"""Before a step its target is looked at again, also after the owner's yes, and "done" is said only of a result that was seen.
A made-up app and a made-up shop move, rename, switch off, cover or swap their controls in the moment between the yes and the press. Real helpers."""
import contextlib, fcntl, json, os, pathlib, re, runpy, subprocess, sys, tempfile, threading, time
P = pathlib.Path; C = runpy.run_path('control.py'); B = runpy.run_path('browse.py'); G = runpy.run_path('gate.py'); YES, EVER = (True, False, ''), (True, True, '')
# ---- finding a control again in a new reading
to = C['moved_to']; T = '## Window: A\nName\n[1 button "Go"]\nPrices\n[2 button "Sell"]\n[3 row "x"]'; new = lambda s: re.sub(r'\[(\d)', lambda m: '[5' + m[1], s)
assert to(T, new(T), 1) == 51 and to(T, new(T).replace('Prices', 'Prices today'), 1) == 51 and to(T, new(T).replace('Name\n', 'Name\nNews\n'), 1) == 51 and to(T, new(T).replace('A\nName', 'A\nTime 9').replace('Prices', 'Time 9'), 1) == 51
for bad in (new(T).replace('Go', 'Erase'), new(T).replace('Window: A', 'Window: B'), new(T) + '\n[59 button "Go"]', '## Window: A\nName\n[52 button "Sell"]\nPrices\n[53 row "x"]\nEnd\n[51 button "Go"]', ''): assert to(T, bad, 1) is None, bad
assert to(T, new(T), 9) is None and to(T + '\n[4 button "Go"]', new(T + '\n[4 button "Go"]'), 4) == 54
W = '## Window: A\n[1 text field "To" = "Mo\nand Al"]\n[2 button "Send"]\n## Window: B\n[3 text field "To" = "x"]'; assert C['typed'](W, 'A') == ['text field "To" = "Mo\nand Al"'] and C['typed'](W, 'B') == C['typed'](new(W), 'B') and C['typed'](W, 'C') == []
# ---- a change alone proves nothing; it only shows that the step is not one without any effect
assert G['changed']('a', 'a') == ('unknown', 'The window looks the same as before.') and G['changed']('a', 'b')[0] == 'unknown' and G['changed']('a', 'b')[2] and G['changed']('', 'b')[0] == 'unknown'
def no(f, says):
    try: r = f()
    except (C['Trouble'], B['Trouble']) as e: assert says.lower() in str(e).lower(), (says, str(e)); return e
    raise AssertionError('allowed: ' + str(r)[:600])
asked, answers, stop = [], [], threading.Event()
def ask(**q): asked.append(q); a = answers.pop(0) if answers else (_ for _ in ()).throw(AssertionError('unexpected question: ' + json.dumps(q)[:500])); return a() if callable(a) else a
def ref(text, label, kind='[a-z ]+'): m = re.search(r'\[(\d+) %s "%s"' % (kind, re.escape(label)), text); assert m, (label, text[:1500]); return m[1]
def kit(c, log):
    def now(word):   # in one piece: the app and the shop look every 0.1 s, and a file that is there but still empty was read as no command
        f = P(log + '.now'); P(log + '.new').write_text(word); os.replace(log + '.new', f); end = time.time() + 6
        while f.exists() and time.time() < end: time.sleep(.03)
        assert not f.exists(), 'nobody did ' + word; time.sleep(.35)
    def do(name, *a, **k): answers[:] = a; r = c.act(name, {x: str(y) for x, y in k.items()})[0]; assert not answers, answers; return r
    return now, do, lambda word: lambda: (now(word), YES)[1], lambda: c.gate.receipt
note = ''; turn = open('/tmp/denbox-test-control-%d.lock' % os.getuid(), 'w'); fcntl.flock(turn, fcntl.LOCK_EX)   # one front window, one test: see test_control.py
with tempfile.TemporaryDirectory() as t:
    # ---- the shop
    log = t + '/log'; P(log).touch(); site = subprocess.Popen([sys.executable, '-I', 'tests/fakesite.py', log], stdout=-1, text=True); U = 'http://127.0.0.1:%s' % site.stdout.readline().strip(); w = B['Window'](lambda *a: None, t); b = B['Browse'](w, stop, ask, local=True); now, do, meanwhile, got = kit(b, log)
    pressed = lambda: [json.loads(l)[2] for l in P(log).read_text().splitlines() if '/pressed' in l or '/order' in l]; first = [YES]
    def bench(): r = do('open_page', *first, address=U + '/bench'); first.clear(); b.free.clear(); b.gate.tried.clear(); b.gate.doubts.clear(); return r
    try:
        for word, says in (('rename', 'changed'), ('off', 'changed'), ('trade', 'changed'), ('twin', 'changed'), ('address', 'changed'), ('cover', 'in front of')):
            r = bench(); used = b.gate.used; answers[:] = [meanwhile(word)]; e = no(lambda: b.act('click', dict(number=ref(r, 'Print label'))), says); assert e.nothing and e.stale and not pressed() and got()['state'] == 'canceled' and b.gate.used == used, (word, pressed(), got())
            f = b.fresh(); assert 'Bench' in f and {'rename': 'Erase label', 'off': 'switched off', 'cover': 'Accept our letter?', 'address': '?other'}.get(word, 'Print label') in f, (word, f)
        r = bench(); now('off'); r = do('read_page'); assert 'switched off' in r; no(lambda: b.act('click', dict(number=ref(r, 'Print label'))), 'switched off'); assert not answers and not pressed()
        # the same rule when nothing is asked, because showing, hiding and sorting was allowed
        r = bench(); r = do('click', EVER, number=ref(r, 'Sort by name')); had = len(pressed()); now('cover'); no(lambda: b.act('click', dict(number=ref(r, 'Sort by name'))), 'in front of'); assert len(pressed()) == had == 1
        # something new above the control does not make it another one
        r = bench(); do('click', meanwhile('above'), number=ref(r, 'Print label')); assert len(pressed()) == 2 and got()['state'] == 'unknown' and got()['moved']
        # an unrelated change is not a result, however often; no change at all is one neither
        r = bench(); now('clock'); r = do('read_page'); r = do('click', YES, number=ref(r, 'Print label')); assert got()['state'] == 'unknown' and got()['moved'] and 'SENT, RESULT NOT SEEN' in r and 'nothing shows that this step did it' in got()['evidence'], (got(), r[:300])
        r = bench(); r = do('click', YES, number=ref(r, 'Print label')); assert got()['state'] == 'unknown' and not got()['moved'] and 'the same as before' in got()['evidence'], got()
        # what is seen counts: a ticked box, a filled field, the page a link names, another page after a form
        r = bench(); r = do('click', YES, number=ref(r, 'Watered')); assert got()['state'] == 'verified' and 'now on' in got()['evidence'], got()
        r = bench(); now('stubborn'); do('click', YES, number=ref(r, 'Watered')); assert got()['state'] == 'unknown', got()
        r = bench(); r = do('type_text', YES, number=ref(r, 'Amount'), text='12'); assert got()['state'] == 'verified'; r = bench(); now('eats'); do('type_text', YES, number=ref(r, 'Amount'), text='12'); assert got()['state'] == 'failed', got()
        do('click', number=ref(bench(), 'New things')); assert got()['state'] == 'verified'; do('click', number=ref(bench(), 'Prices list')); assert got()['state'] == 'unknown' and 'than the one the link names' in got()['evidence'], got()
        do('click', YES, number=ref(bench(), 'Order now')); assert got()['state'] == 'verified' and 'Another page' in got()['evidence']; print('ok   the shop: changed, covered and swapped controls are not pressed; only what is seen is a result')
    finally: b.done(); w.close(); site.terminate()
    # ---- the app
    made = runpy.run_path('tests/makeapp.py')['make'](t); log = t + '/app.log'; kids = []; pid = 0
    w = C['Window'](lambda *a: None, lambda p: kids.append(subprocess.Popen(['control/DENBOX Control.app/Contents/MacOS/DENBOX Control', p]))); c = C['Control'](w, stop, ask, find=lambda n: dict(made)); now, do, meanwhile, got = kit(c, log)
    lines = lambda: [l for l in P(log).read_text().splitlines() if l.startswith('bench')] if P(log).exists() else []
    def bench(): now('open'); c.free.clear(); c.gate.tried.clear(); c.gate.doubts.clear(); return do('read_app')
    try:
        if not w.ask('status', stop)['access']: note = ' (PARTIAL: this program has no Accessibility permission, so nothing was pressed in the app)'
        else:
            answers[:] = [YES]
            try: c.act('use_app', dict(app='Garden Notes'))
            except C['Trouble'] as e:
                if 'locked' not in str(e): raise
                note = ' (PARTIAL: the screen is locked, so nothing was pressed in the app)'
            pid = c.app['pid'] if c.app else 0
        if not note:
            for word, says in (('rename', 'changed'), ('off', 'switched off'), ('trade', 'read the app again'), ('around', 'another place'), ('sheet', 'in front'), ('front', 'in front'), ('twin', 'fields of that window')):
                r = bench(); used = c.gate.used; answers[:] = [meanwhile(word)]; e = no(lambda: c.act('press', dict(number=ref(r, 'Print label'))), says); assert e.nothing and e.stale and not lines() and got()['state'] == 'canceled' and c.gate.used == used, (word, str(e), lines(), got())
                assert {'rename': 'Erase label', 'off': 'Print label", switched off', 'sheet': 'Erase the bench?', 'front': 'A new version'}.get(word, 'Print label') in c.fresh(), word
            # the same for text, sliders are test_control's; a menu acts on the window in front
            r = bench(); answers[:] = [meanwhile('sheet')]; no(lambda: c.act('type_text', dict(number=ref(r, 'Amount'), text='7')), 'in front'); bench(); had = P(log).read_text() if P(log).exists() else ''; answers[:] = [meanwhile('front')]; no(lambda: c.act('choose_menu', dict(menu='Plants > Sort by name')), 'in front'); assert (P(log).read_text() if P(log).exists() else '') == had
            # what already stood in front is said in the question, which is then asked although showing, hiding and sorting was allowed
            r = bench(); do('press', EVER, number=ref(r, 'Sort by name')); now('front'); r = do('read_app'); n = len(asked); do('press', YES, number=ref(r, 'Sort by name')); assert ['In front', 'Update'] in asked[n]['facts'] and 'in front of it now' in asked[n]['note'] and not asked[n].get('always'), asked[n:]; assert lines() == ['bench Sort by name'] * 2
            # an unrelated change is not a result; no change is one neither
            r = bench(); now('clock'); r = do('read_app'); r = do('press', YES, number=ref(r, 'Sort by name')); assert got()['state'] == 'unknown' and got()['moved'] and 'SENT, RESULT NOT SEEN' in r, got()
            r = bench(); do('press', YES, number=ref(r, 'Sort by name')); assert got()['state'] == 'unknown' and not got()['moved'], got()
            # a window that closes, a dialog that closes, a ticked box and a filled field are
            r = bench(); do('press', YES, number=ref(r, 'Watered')); assert got()['state'] == 'verified' and 'now on' in got()['evidence'], got()
            r = bench(); now('stubborn'); do('press', YES, number=ref(r, 'Watered')); assert got()['state'] == 'unknown', got()
            r = bench(); do('type_text', YES, number=ref(r, 'Amount'), text='12'); assert got()['state'] == 'verified', got()
            r = bench(); do('press', YES, number=ref(r, 'Close bench')); assert got()['state'] == 'verified' and got()['evidence'] == 'Its window closed.', got()
            bench(); now('sheet'); r = do('read_app'); do('press', YES, number=ref(r, 'Not now')); assert got()['state'] == 'verified' and 'dialog' in got()['evidence'] and lines()[-1] == 'bench Not now', got()
            now('home'); print('ok   the app: the same, with dialogs and windows that come up in front')
    finally:
        c.done(); w.close()
        for k in kids:
            with contextlib.suppress(OSError): k.kill()
        if pid:
            with contextlib.suppress(OSError): os.kill(pid, 15)
print('PASS targets and results: nothing changed, moved, covered or swapped is pressed; done is said only of what was seen' + note)
