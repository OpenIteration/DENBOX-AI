"""For whom DENBOX Control works, and which apps it leaves alone by itself. The real helper, started in two ways: as a part of the test, when macOS counts only what the
test is allowed, and on its own, when its own permissions count. Nothing is read, pressed or opened, and macOS is asked for nothing."""
import ctypes, os, pathlib, plistlib, re, runpy, shutil, signal, subprocess, tempfile, threading
C = runpy.run_path('control.py'); P = pathlib.Path; stop = threading.Event(); no_go = C['refusal']; APP = P('control/DENBOX Control.app').resolve(); here = ctypes.CDLL(None)
def spawn(alone, app, path):
    """alone: macOS holds the new program responsible for itself, as when the app opens it."""
    exe = str(app / 'Contents/MacOS/DENBOX Control').encode(); how = ctypes.c_void_p(); pid = ctypes.c_int(); assert here.posix_spawnattr_init(ctypes.byref(how)) == 0
    assert here.responsibility_spawnattrs_setdisclaim(ctypes.byref(how), int(alone)) == 0; args = (ctypes.c_char_p * 3)(exe, path.encode(), None)
    assert here.posix_spawn(ctypes.byref(pid), exe, None, ctypes.byref(how), args, (ctypes.c_char_p * 1)(None)) == 0; return pid.value
def helper(app, alone=False):
    pids = []; w = C['Window'](lambda e: None, launch=lambda path: pids.append(spawn(alone, app, path))); w.open(); return w, lambda op, **k: {x: v for x, v in w.ask(op, stop, **k).items() if x != 'id'}, pids
def end(w, pids):
    w.close()
    try: os.waitpid(pids[0], 0)
    except ChildProcessError: pass
me = ctypes.create_string_buffer(4096); here.proc_pidpath(os.getpid(), me, 4096); me = me.value.decode()
with tempfile.TemporaryDirectory() as t:
    t = P(t).resolve(); w, ask, pids = helper(APP)
    try:
        # the Python inside DENBOX AI, or the one of the folder the helper was built in, and no other program
        good = t / 'DENBOX AI.app/Contents/Resources/runtime/bin/python3.12'; other = t / 'Other.app/Contents/Resources/runtime/bin/python3.12'
        for f, name in ((good, 'local.denbox.ai'), (other, 'com.example.other')): f.parent.mkdir(parents=True); f.write_text(''); (f.parents[3] / 'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleIdentifier=name)))
        tree = t / 'tree'; (tree / 'build/runtime/bin').mkdir(parents=True); (tree / 'build/runtime/bin/python3').symlink_to(me); bare = t / 'bare'
        for r in (tree, bare): (r / 'control').mkdir(parents=True, exist_ok=True); shutil.copytree(APP, r / 'control' / APP.name, symlinks=True)
        knows = lambda at, r=bare: ask('known', at=str(at), here=str(r / 'control' / APP.name))['known']
        assert knows(good) and knows(me, tree) and not knows(me); bad = [other, good.parent / 'sh', good.parents[1] / 'python3', good.parents[2] / 'denbox/python3', good.parent / 'deeper/python3', '/usr/bin/python3', '/bin/zsh', '', '/', 'python3']; assert not [x for x in bad if knows(x) or knows(x, tree)], [str(x) for x in bad if knows(x) or knows(x, tree)]
        v = ask('known', at='', here=''); assert v['own'] is False and v['caller'] == me, (v, me)
        # the same apps as in control.py, by name, by identifier and by what they say about themselves
        source = P('control/main.swift').read_text(); assert re.findall(r'(?m)^    #"(.*)"#,?\]?$', source.split('let NEVER = [')[1].split('\nlet never')[0]) == [rule.pattern for rule, _ in C['NEVER']]
        rows = [('com.apple.Terminal', 'Terminal', ''), ('me.proton.pass.electron', 'Proton Pass', ''), ('com.apple.systempreferences', 'Systemeinstellungen', ''), ('org.python.python', 'DENBOX AI', ''), ('', 'Thing', ''), ('com.apple.Notes', 'Notizen', ''), ('com.example.timekeeper', 'Timekeeper', '')]
        for n, (web, page, kind) in enumerate((('HTTPS', 'public.html', ''), ('https', 'htm', ''), ('https', 'public.plain-text', ''), ('garden', 'public.html', ''), ('garden', 'garden', 'public.app-category.finance'), ('garden', 'garden', ''))):
            f = t / ('Garden %d.app' % n) / 'Contents/Info.plist'; f.parent.mkdir(parents=True); f.write_bytes(plistlib.dumps(dict(CFBundleIdentifier='com.example.garden', CFBundleName='Garden', CFBundleURLTypes=[dict(CFBundleURLSchemes=['garden', web])], CFBundleDocumentTypes=[dict(LSItemContentTypes=[page])], LSApplicationCategoryType=kind))); rows.append(('com.example.garden', 'Garden', str(f.parents[1])))
        for f in [*P('/Applications').glob('*.app'), *P('/System/Applications').glob('*.app'), *P('/System/Applications/Utilities').glob('*.app')]:   # only their description is read
            try: rows.append((str(plistlib.loads((f / 'Contents/Info.plist').read_bytes()).get('CFBundleIdentifier', '')), f.stem, str(f)))
            except (OSError, ValueError, plistlib.InvalidFileException): pass
        # apps named in control.MORE are not in the built helper yet: control.py refuses them before the helper is asked, so there the helper may refuse less, never more
        later = lambda r: any(rule.search(r[0]) or rule.search(r[1]) for rule, _ in C['MORE'])
        odd = [r for r in rows for barred in [ask('barred', bundle=r[0], name=r[1], path=r[2])['barred']] if barred != bool(no_go(*r)) and not (later(r) and not barred)]; assert not odd and len(rows) > 30, odd
        # an app on the list is neither opened nor read, whatever control.py would say
        hidden = t / 'Garden.app/Contents'; (hidden / 'MacOS').mkdir(parents=True); (hidden / 'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleIdentifier='com.example.garden', CFBundleName='Proton Pass', CFBundleExecutable='x'))); assert ask('open', path=str(hidden.parent)) == dict(barred=True)
    finally: end(w, pids)
    # on its own it serves only whom it knows
    for r, serves in ((bare, False), (tree, True)):
        w, ask, pids = helper(r / 'control' / APP.name, alone=True)
        try:
            if serves: v = ask('known', at='', here=''); assert v['own'] is True and v['caller'] == me and 'access' in ask('status'), v
            else:
                for op in ('status', 'apps', 'busy', 'words', 'read', 'menu', 'focus', 'shot', 'seen', 'aim', 'click', 'open', 'key', 'press', 'fill', 'known'): v = ask(op, pid=os.getpid(), text='x', path=str(t / 'x')); assert v == dict(stranger=True), (op, v)
        finally: end(w, pids)
print('PASS caller: DENBOX Control works for DENBOX AI alone, and refuses the same %d apps of %d by itself as control.py' % (sum(bool(no_go(*r)) for r in rows), len(rows)))
