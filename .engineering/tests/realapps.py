"""REAL Apple apps without personal content, through the real rules and the real helper. No model: the steps are written down here.
An app that is already open is skipped, so nothing of the owner is touched, and each app started here is ended again.
Run: build/runtime/bin/python3 -IB .engineering/tests/realapps.py [folder for pictures]"""
import contextlib, json, os, pathlib, re, runpy, subprocess, sys, threading, time
os.chdir(pathlib.Path(__file__).resolve().parents[2]); P = pathlib.Path; C = runpy.run_path('control.py'); Trouble = C['Trouble']; out = P(sys.argv[1]) if len(sys.argv) > 1 else None
kids, bad, asked = [], 0, []; w = C['Window'](lambda e: None, lambda path: kids.append(subprocess.Popen(['control/DENBOX Control.app/Contents/MacOS/DENBOX Control', path])))
def check(name, ok, detail=''):
    global bad; print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' | ' + str(detail)[:1500]), flush=True); bad += not ok
def ask(**q): asked.append(q['title']); return True, False, ''
APPS = dict(Calculator='/System/Applications/Calculator.app', Dictionary='/System/Applications/Dictionary.app', Chess='/System/Applications/Chess.app')
find = lambda n: dict(name=n, path=APPS[n], pid=0, bundle=subprocess.run(['/usr/bin/plutil', '-extract', 'CFBundleIdentifier', 'raw', '-o', '-', APPS[n] + '/Contents/Info.plist'], capture_output=True, text=True).stdout.strip()) if n in APPS else None
open_ = lambda n: subprocess.run(['pgrep', '-x', n], capture_output=True).returncode == 0
num = lambda t, *names: next((m[1] for n in names if (m := re.search(r'\[(\d+) [a-z ]+ "%s"' % n, t, re.I))), '0')
def calculator(c, do):
    r = do('read_app')
    for names in (('1',), ('2',), ('Multiply', '×'), ('7',), ('Equals', '=')): r = do('press', number=num(r, *names))
    check('Calculator: 12 x 7 pressed button by button shows 84', re.search(r'(?<!\d)84(?!\d)', r), r)
    check('Calculator: every press changed the window', all(s['moved'] for s in c.made if s['name'] == 'press'), c.made)
    p = do('read_picture'); check('Calculator: the result is also found in the picture', re.search(r'\b84\b', p), p)
def dictionary(c, do):
    r = do('read_app'); f = re.search(r'\[(\d+) (?:search |text )?field', r); check('Dictionary: the search field is found', f, r)
    if f: r = do('type_text', number=f[1], text='lighthouse'); time.sleep(1.5); r = do('read_app'); check('Dictionary: the typed word is looked up', r.lower().count('lighthouse') >= 2, r)
def chess(c, do):
    r = do('read_app'); p = do('read_picture'); print('INFO Chess shows %d named controls and %d texts in the picture' % (len(re.findall(r'\[\d+ ', r)), p.count('spot "'))); m = do('read_menu', menu='View'); check('Chess: menus can be read', 'Items:' in m, m)
try:
    can = w.ask('status', threading.Event()); print('INFO macOS', subprocess.run(['/usr/bin/sw_vers', '-productVersion'], capture_output=True, text=True).stdout.strip(), json.dumps({k: can[k] for k in ('access', 'screen')}), flush=True)
    for name, f in (('Calculator', calculator), ('Dictionary', dictionary), ('Chess', chess)):
        if open_(name): print('SKIPPED %s: it is already open' % name); continue
        c = C['Control'](w, threading.Event(), ask, find=find); do = lambda n, **k: c.act(n, {a: str(b) for a, b in k.items()})[0]
        try:
            r = do('use_app', app=name); time.sleep(1.5); f(c, do)
            if out: __import__('shutil').copy(c.act('look', dict(question=''))[2]['image'], out / (name + '.png'))
        except Exception as e: check(name + ': no error', False, repr(e))
        finally:
            c.done()
            if c.app and c.app['pid']:
                with contextlib.suppress(OSError): os.kill(c.app['pid'], 15)
    for n in ('Terminal', 'Keychain Access'):
        c = C['Control'](w, threading.Event(), ask, find=lambda n: dict(name=n, path='/System/Applications/Utilities/%s.app' % n, pid=0, bundle={'Terminal': 'com.apple.Terminal', 'Keychain Access': 'com.apple.keychainaccess'}[n])); had = len(asked)
        try: c.act('use_app', dict(app=n)); check('%s is refused' % n, False)
        except Trouble as e: check('%s is refused without a question' % n, len(asked) == had, asked[had:])
finally:
    w.close()
    for k in kids:
        with contextlib.suppress(OSError): k.kill()
print('INFO questions the owner would have answered: %d' % len(asked)); print('PASS real apps' if not bad else 'FAIL %d in real apps' % bad); sys.exit(bool(bad))
