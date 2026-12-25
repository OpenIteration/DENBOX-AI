"""App control: which apps are off limits, what must be asked, and what is refused. Uses the real helper on a made-up app.
The helper runs here as a child of the program that starts the test, so it has that program's macOS permissions, not its own."""
import contextlib, fcntl, json, os, pathlib, plistlib, re, runpy, subprocess, tempfile, threading, time
C = runpy.run_path('control.py'); Trouble, Declined = C['Trouble'], C['Declined']; P = pathlib.Path; no_go = C['refusal']
for b, n in (('com.apple.Terminal', 'Terminal'), ('com.googlecode.iterm2', 'iTerm2'), ('com.apple.systempreferences', 'System Settings'), ('com.apple.Passwords', 'Passwords'), ('com.apple.keychainaccess', 'Keychain Access'), ('com.1password.1password', '1Password'), ('local.harbor.app', 'Harbor'), ('org.python.python', 'DENBOX AI'), ('com.anthropic.claudefordesktop', 'Claude'), ('com.apple.Safari', 'Safari'), ('com.google.Chrome', 'Google Chrome'), ('com.microsoft.VSCode', 'Code'), ('com.apple.ScriptEditor2', 'Script Editor'), ('com.apple.shortcuts', 'Shortcuts'), ('com.apple.stocks', 'Stocks'), ('', 'Thing'), ('me.proton.pass.electron', 'Proton Pass'), ('com.nordpass.macos.NordPass', 'NordPass'), ('com.keepersecurity.passwordmanager', 'Keeper Password Manager'), ('com.siber.roboform', 'RoboForm'), ('com.hicknhacksoftware.MacPass', 'MacPass'), ('app.elpass.Elpass', 'Elpass'), ('com.termius-dmg.mac', 'Termius'), ('com.raphaelamorim.rio', 'Rio'), ('com.lemonmojo.RoyalTSX.App', 'Royal TSX'), ('dev.commandline.waveterm', 'Wave'), ('com.electron.ollama', 'Ollama'), ('app.msty.app', 'Msty'), ('com.quora.poe.electron', 'Poe'), ('jan.ai.app', 'Jan'), ('app.zen-browser.zen', 'Zen'), ('org.mozilla.librewolf', 'LibreWolf'), ('net.waterfox.waterfox', 'Waterfox'), ('net.mullvad.mullvadbrowser', 'Mullvad Browser'), ('com.meta.endo', 'Muse'), ('com.apple.campo', 'Siri AI'), ('com.apple.siri.launcher', 'Siri'), ('com.lmstudio.app', 'LM Studio'), *(('com.example.app', n) for n in ('Gemini', 'cmux', 'SecureCRT', 'zoc8', 'Prompt 3', 'Windsurf', 'Antigravity', 'Trae', 'RStudio', 'JupyterLab', 'Docker', 'Docker Desktop', 'BBEdit', 'Secrets', 'VirtualBox', 'Jump Desktop', 'NoMachine'))): assert no_go(b, n), n
for b, n in (('com.apple.Notes', 'Notes'), ('com.apple.TextEdit', 'TextEdit'), ('com.apple.iCal', 'Calendar'), ('com.apple.calculator', 'Calculator'), ('com.apple.finder', 'Finder'), ('com.microsoft.Word', 'Microsoft Word'), ('com.example.timekeeper', 'Timekeeper'), ('com.example.january', 'January'), ('com.example.zen', 'Zen Garden'), ('com.example.heatwave', 'Heatwave'), ('com.example.poetry', 'Poetry'), ('net.mullvad.vpn', 'Mullvad VPN'), ('com.meta.messenger', 'Messenger'), ('com.example.prompter', 'Prompter'), ('com.example.dock', 'Dockside'), ('com.example.diary', 'Secret Diary'), ('com.example.museum', 'Museum')): assert not no_go(b, n), n
with tempfile.TemporaryDirectory() as t:   # a browser and a finance app are known by what they say about themselves, whatever they are called
    for n, (web, page, kind, says) in enumerate((('HTTPS', 'public.html', '', 'Browse'), ('https', 'htm', '', 'Browse'), ('https', 'public.plain-text', '', ''), ('garden', 'public.html', '', ''), ('garden', 'garden', 'public.app-category.finance', 'Finance'), ('garden', 'garden', '', ''))):
        app = P(t) / ('Garden %d.app' % n); (app / 'Contents').mkdir(parents=True); (app / 'Contents/Info.plist').write_bytes(plistlib.dumps(dict(CFBundleURLTypes=[dict(CFBundleURLSchemes=['garden', web])], CFBundleDocumentTypes=[dict(LSItemContentTypes=[page])], LSApplicationCategoryType=kind)))
        why = no_go('com.example.garden', 'Garden', str(app)); assert (says in why) if says else not why, (n, why)
    (app / 'Contents/Info.plist').write_text('no list'); assert not no_go('com.example.garden', 'Garden', str(app))
assert C['installed']('textedit')['bundle'] == 'com.apple.TextEdit' and C['installed']('no such app') is None
for w in ('Delete all', 'Move to Trash', 'Send', "Don't Save", 'Replace', 'OK', 'Quit'): assert C['GRAVE'].search(w), w
for w in ('Show details', 'Next', 'Bold'): assert not C['GRAVE'].search(w), w
# macOS sometimes says for a moment that an open app has quit: asked again while its process lives, and not one time more when it is gone.
class Says:
    def __init__(self, *v): self.v, self.n = list(v), 0
    def ask(self, op, stop, **k): self.n += 1; return self.v.pop(0) if len(self.v) > 1 else self.v[0]
gone = subprocess.Popen(['/usr/bin/true']); gone.wait(); Q = dict(quit=True)
for pid, answers, asks, says in ((os.getpid(), (Q, Q, dict(text='here')), 3, ''), (os.getpid(), (Q,), 5, 'though it is running'), (gone.pid, (Q,), 1, 'no longer running'), (os.getpid(), (Q, dict(stopped=True)), 2, 'stopped')):
    w = Says(*answers); c = C['Control'](w, threading.Event(), None); c.app = dict(name='A', pid=pid)
    try: got = c.on('read')['text']
    except Trouble as e: got = str(e)
    assert (says.lower() in got.lower() if says else got == 'here') and w.n == asks, (pid, answers, got, w.n)
# The name on screen can be in another language: what to say instead stands in the answer
c = C['Control'](Says({}), threading.Event(), None, find=lambda name: None); c.running = lambda: []
try: c.act('use_app', dict(app='Rechner')); raise SystemExit('found')
except Trouble as e: assert 'No app' in str(e) and 'English name' in str(e), e
# A Mac has one front window and one keyboard, and this test uses both. It also finds its app by name.
# So a second run on this Mac waits here until the first is over.
turn = open('/tmp/denbox-test-control-%d.lock' % os.getuid(), 'w'); fcntl.flock(turn, fcntl.LOCK_EX)
with tempfile.TemporaryDirectory() as t:
    made = runpy.run_path('tests/makeapp.py')['make'](t); log = t + '/app.log'; kids = []
    def launch(path): kids.append(subprocess.Popen(['control/DENBOX Control.app/Contents/MacOS/DENBOX Control', path]))
    events, stop, asked, answers = [], threading.Event(), [], []
    def ask(**q): asked.append(q); a = answers.pop(0) if answers else (_ for _ in ()).throw(AssertionError('unexpected question: ' + json.dumps(q))); return a() if callable(a) else a
    w = C['Window'](events.append, launch); new = lambda: C['Control'](w, stop, ask, find=lambda n: dict(made) if n == 'Garden Notes' else C['installed'](n)); c = new(); YES, EVER, NO = (True, False, ''), (True, True, ''), (False, False, 'not now')
    def no(f, says, kind=Trouble):
        try: r = f()
        except Trouble as e: assert says.lower() in str(e).lower() and isinstance(e, kind), str(e); return
        raise AssertionError('allowed: ' + str(r)[:300])
    def do(name, *a, **k): answers[:] = a; n = len(asked); r = c.act(name, {x: str(y) for x, y in k.items()}); assert not answers, answers; return r[0], asked[n:]
    def ref(text, label): m = re.search(r'\[(\d+) [a-z ]+ "%s' % re.escape(label), text); assert m, (label, text[:1500]); return m[1]
    lines = lambda: P(log).read_text().splitlines() if P(log).exists() else []; pid = 0; note = ''
    where = lambda: ([str(p) for p in P(t).rglob('*.log')], made, c.app, subprocess.run(['pgrep', '-fl', 'Garden Notes'], capture_output=True, text=True).stdout)   # for a failure: whose window was that?
    try:
        L = runpy.run_path('labels.py'); had = [' '.join(x.split()[i:i + 30]) for x in L['BEYOND'].values() for i in range(0, len(x.split()), 30)] + ['deleteAccount', 'B\u200buy', 'Ｂｕｙ', 'B\u0332uy', 'ΟΔΟΣ', 'İptal', 'STRASSE ẞ', 'e\u0301te\u0301', '', ' ', '⭐ 5', 'a_b-c.d', '4111 1111 1111 1111', 'DE89 3704 0044 0532 0130 00', 'DE89 3704 0044 0532 0130 01', '378282246310005', '4444444444444444']
        for x in had: v = w.ask('words', stop, value=x); assert (v['words'], v['private']) == (L['words'](x), L['looks_private'](x)), (x, v)   # the helper reads names as labels.py does
        can = w.ask('status', stop); no(lambda: c.act('read_app', {}), 'Choose an app'); no(lambda: c.act('use_app', dict(app='Terminal')), 'Terminals'); no(lambda: c.act('use_app', dict(app='Passwords')), 'only for you'); no(lambda: c.act('use_app', dict(app='No Such App')), 'No app'); assert 'Terminal' not in do('list_apps')[0] and not asked
        # another open program with the same name is not taken for the installed one
        other = new(); other.running = lambda: [dict(name='Garden Notes', bundle='example.other', path='/made-up/Garden Notes.app', pid=1)]; answers[:] = [NO]; no(lambda: other.act('use_app', dict(app='Garden Notes')), 'not now', Declined); assert asked.pop()['sent'] == made['path']
        answers[:] = [NO]; no(lambda: c.act('use_app', dict(app='Garden Notes')), 'not now', Declined); no(lambda: c.act('use_app', dict(app='Garden Notes')), 'already'); assert len(asked) == 1 and not subprocess.run(['pgrep', '-f', made['path']], capture_output=True).stdout
        if not can['access']: note = ' (PARTIAL: this program has no Accessibility permission, so nothing was pressed)'
        else:
            c = new(); answers[:] = [YES]
            try: r = c.act('use_app', dict(app='Garden Notes'))[0]
            except Trouble as e:
                if 'locked' not in str(e): raise
                note = ' (PARTIAL: the screen is locked, so nothing was pressed)'
            pid = c.app['pid']
        if not note:
            assert 'holds 3 plants' in r and 'Cactus, water monthly' in r and '## Window: My garden' in r and 'hunter2' not in r and 'private' in r and 'Old text' in r and 'switched off' in r, r
            r, q = do('press', EVER, number=ref(r, 'Show details')); assert 'bought in May' in r and q[0]['always'] and lines() == ['details'], (r, lines(), where()); old = ref(r, 'Show details'); r, _ = do('press', number=old); no(lambda: c.act('press', dict(number=old)), 'no control')
            answers[:] = [NO]; no(lambda: c.act('press', dict(number=ref(r, 'Delete all'))), 'declined', Declined); assert not asked[-1].get('always') and ['Window', 'My garden'] in asked[-1]['facts']
            r, _ = do('read_app'); r, q = do('type_text', YES, number=ref(r, 'Title'), text='Tulips'); assert q[0]['sent'] == 'Tulips' and '= "Tulips"' in r; r, q = do('type_text', YES, number=ref(r, 'Note'), text='Plant in October'); assert 'replaces' in q[0]['note'] and q[0]['always'] is None
            no(lambda: c.act('type_text', dict(number=ref(r, 'Unlock code'), text='x')), 'private'); no(lambda: c.act('press', dict(number='99999')), 'no control')
            r, q = do('press', YES, number=ref(r, 'Add note')); assert not q[0].get('always') and 'does not know' in q[0]['note'], q; assert lines()[-1] == 'pressed Add note|Tulips|Plant in October', lines(); no(lambda: c.act('press', dict(number=ref(r, 'Archive'))), 'switched off')
            c.free.clear(); r, _ = do('read_app'); r, q = do('press', YES, number=ref(r, 'Cactus')); assert q[0]['title'].startswith('Select')
            # a control that changes after the question is not pressed
            n = ref(r, 'Show hint'); c.free.clear(); had = len(lines()); answers[:] = [lambda: (P(log + '.swap').touch(), time.sleep(.8), YES)[2]]; no(lambda: c.act('press', dict(number=n)), 'changed'); assert len(lines()) == had
            # menus are always asked; keys too
            assert 'Plants' in do('read_menu')[0] and 'Sort by name' in do('read_menu', menu='Plants')[0]; no(lambda: c.act('choose_menu', dict(menu='Plants')), 'full path'); r, q = do('choose_menu', YES, menu='Plants > Water all'); assert lines()[-1] == 'menu Water all…' and q[0].get('always') is None
            answers[:] = [YES]; no(lambda: c.act('press_key', dict(key='f5')), 'not available'); r, q = do('press_key', YES, key='tab'); assert q[0]['title'] == 'Press this key?' and ['Key', 'tab'] in q[0]['facts'] and ['Window', 'My garden'] in q[0]['facts'], q
            # typing replaces a whole field: not where there is more than plain text, or more than was read
            do('choose_menu', YES, menu='Plants > Open papers'); time.sleep(.5); r, _ = do('read_app'); assert 'cut here: the field holds 5969 more characters' in r
            for x, why in (('Bold', 'formatted'), ('Picture', 'pictures'), ('Link', 'links'), ('Long', 'more text than')): no(lambda: c.act('type_text', dict(number=ref(r, x), text='x')), why)
            r, q = do('type_text', YES, number=ref(r, 'Plain'), text='Tulips 🌷\n\nпривет'); assert 'replaces all the text' in q[0]['note'] and 'formatting' not in q[0]['note'] and '"Plain" = "Tulips 🌷\n\nпривет"' in r and '"Bold" = "Plant deep"' in r, (q, r)
            # private by the name in any language or by the look; a link says where it leads and is asked about each time
            do('choose_menu', YES, menu='Plants > Open forms'); time.sleep(.5); r, _ = do('read_app'); assert '"Adresse" = "Blumenweg 3"' in r and not any(x in r for x in ('tulipe', '4111', 'DE89')), r
            for x in ('Kartennummer', 'Mot de passe', 'Feld 7', 'Feld 8'): assert '"%s", private: only the owner fills it' % x in r, (x, r); no(lambda: c.act('type_text', dict(number=ref(r, x), text='x')), 'private')
            no(lambda: c.act('press', dict(number=ref(r, 'Copy password'))), 'Only the owner'); no(lambda: c.act('type_text', dict(number=ref(r, 'Adresse'), text='4111 1111 1111 1111')), 'Only the owner'); assert 'opens' not in c.on('describe', ref=int(ref(r, 'Size')))['thing']
            for _ in range(2): r, q = do('press', EVER, number=ref(r, 'View your parcel')); assert q[0]['sent'] == 'https://parcel.example/27' and 'your own browser' in q[0]['note'] and not q[0].get('always') and lines()[-1] == 'link', q
            if can['screen']: x = c.act('look', {})[2]; assert P(x['image']).stat().st_size > 5000
            else: note = ' (no Screen Recording here, so the window picture was not tested)'
            stop.set(); no(lambda: c.act('read_app', {}), 'stopped'); stop.clear(); os.kill(pid, 15); time.sleep(.6); no(lambda: c.act('read_app', {}), 'no longer running'); pid = 0
        kids_ = len(kids); w.ask('status', stop); c.halt(); kids[-1].wait(timeout=1); assert not w.alive() and w.ask('status', stop) and len(kids) == kids_ + 1, 'Stop ends the helper, and the next task starts a new one'
        c.done(); kids[-1].wait(timeout=5); assert not w.alive(); assert w.ask('status', stop)['hotkey'] in (True, False); kids[-1].kill(); time.sleep(.4); assert w.ask('status', stop); w.close(); kids[-1].wait(timeout=5)
    finally:
        w.close()
        for k in kids:
            with contextlib.suppress(OSError): k.kill()
        if pid:
            with contextlib.suppress(OSError): os.kill(pid, 15)
assert subprocess.run(['codesign', '--verify', '--strict', 'control/DENBOX Control.app'], capture_output=True).returncode == 0
print('PASS app control: blocked apps, approvals, private fields, changed controls, menus, keys and stopping' + note)
