"""Flight mode on the real page in WebKit without a window: the button at the message box, Preferences, Privacy, the Commands list, and a change that comes from a terminal. The lines of studio.py that
belong to it and flight.py are the real ones.    build/runtime/bin/python3 -I tests/test_flightpage.py [folder for pictures]"""
import json, os, pathlib, runpy, subprocess, sys, tempfile, textwrap, threading, time, types
HERE = pathlib.Path(__file__).resolve().parents[1]; SHOTS = pathlib.Path(sys.argv[1]).resolve() if sys.argv[1:] else None; PY = sys.executable; os.environ['DENBOX_NO_KEYCHAIN'] = '1'
R = runpy.run_path(str(HERE / 'tests/pagerig.py')); AppKit = R['AppKit']; bad = 0; room = tempfile.TemporaryDirectory(); home = pathlib.Path(room.name).resolve(); os.chdir(home)
def check(name, ok, d=''):
    global bad; print('PASS ' if ok else 'FAIL ', name, '' if ok else '| ' + str(d)[:900], flush=True); bad += not ok
src = (HERE / 'studio.py').read_text(); cut = lambda a, b: src[src.index(a):src.index(b, src.index(a))]
op = textwrap.dedent(cut("   elif op=='flight':", "   elif op=='ready':")).replace("elif op=='flight':", 'def handle(x,reply):', 1); F = runpy.run_path(str(HERE / 'flight.py'))['shared'](); later, box, items = [], [], []
def onmain(f):
    done, got = threading.Event(), []; later.append(lambda: (got.append(f()), done.set())); assert done.wait(20); return got[0]
terms = []; shut = lambda: [t.close() for t in terms] and terms.clear()
g = dict(flights=F, threading=threading, A=AppKit, AppHelper=types.SimpleNamespace(callAfter=lambda f, *a: later.append(lambda: f(*a))), send=lambda v: box.append(v), onmain=onmain, dev=types.SimpleNamespace(shut=shut)); exec(compile(cut('def flying():', 'def visit(url):') + op, 'studio.py', 'exec'), g)
def app(page, x):
    if x['action'] != 'health' or x['op'] != 'flight': return
    def work():
        try: g['handle'](x, lambda v: box.append(dict(dev=dict(id=x['id'], ok=v))))
        except Exception as e: box.append(dict(dev=dict(id=x['id'], error=str(e))))
    threading.Thread(target=work, daemon=True).start()
class Item:
    state = None
    def setState_(self, v): self.state = v
item = Item(); g['flightitem'].append(item); F.tell(g['flightnews'])
store = runpy.run_path(str(HERE / 'store.py'))['Store'](); store.setting('setup.done', '1'); p = R['Page'](app, store.packet(), (1180, 900)); turn = p.turn
def also(s=.01):
    while later: later.pop(0)()
    while box: p.say(box.pop(0))
    turn(s)
p.turn = also; js = p.js; until = lambda c, w='', s=25: p.until(c, w or c, s); B = "document.getElementById('flightButton')"; said = lambda: js(B + '.innerText.trim()'); pressed = lambda: js(B + ".getAttribute('aria-pressed')")
def shot(name, dark=False, size=None):
    if not SHOTS: return
    js("document.body.classList.add('reduce');document.getAnimations().forEach(a=>{try{a.finish()}catch{}})")   # a page without a window does not run its fades
    SHOTS.mkdir(parents=True, exist_ok=True); p.view.setFrame_(AppKit.NSMakeRect(0, 0, *(size or (1180, 900)))); p.view.setAppearance_(AppKit.NSAppearance.appearanceNamed_('NSAppearanceNameDarkAqua' if dark else 'NSAppearanceNameAqua')); p.turn(.5); js("document.getAnimations().forEach(a=>{try{a.finish()}catch{}})"); p.turn(.2)
    rep = AppKit.NSBitmapImageRep.imageRepWithData_(p.picture()); (SHOTS / (name + '.png')).write_bytes(bytes(rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, {})))
    p.view.setFrame_(AppKit.NSMakeRect(0, 0, 1180, 900)); p.view.setAppearance_(AppKit.NSAppearance.appearanceNamed_('NSAppearanceNameAqua')); p.turn(.2)

until('flight&&!%s.hidden' % B, 'the button'); check('off: a quiet button that says what it does', said() == '' and pressed() == 'false' and js(B + ".getAttribute('aria-label')") == 'Flight mode' and 'turn flight mode on' in js(B + '.title') and js(B + '.offsetWidth') >= 24 and js(B + '.offsetHeight') >= 24, js(B + '.outerHTML')); shot('off')
js(B + '.click()'); check('while it is being turned on nobody says that it is on', said() == 'Turning on…', said()); until("%s.innerText.trim()==='Flight mode'" % B); check('on: written down, shown, and ticked in the menu', F.state()['on'] and pressed() == 'true' and item.state == AppKit.NSControlStateValueOn, (F.state(), item.state)); shot('on'); shot('on-dark', True); shot('on-small', size=(760, 540))
js(B + '.click()'); until("%s.getAttribute('aria-pressed')==='false'&&!flight.on" % B); p.turn(.3); check('off again', not F.state()['on'] and said() == '' and item.state == AppKit.NSControlStateValueOff, (said(), item.state))

terms.append(F.out('D14')); js(B + '.click()'); until("!flight.turning", s=20); check('an open terminal: called incomplete, never on', said() == 'Flight mode: not complete' and 'an open terminal' in js(B + '.title') and item.state == AppKit.NSControlStateValueMixed, (said(), item.state)); shot('incomplete')
js("settings('Privacy')"); until("!!$('flightOn')"); p.turn(.3); check('Preferences, Privacy: the same words, and what is still connected can be closed', js("$('flightOn').checked") and 'still connected: an open terminal' in js("$('flightSay').innerText") and 'not for this Mac' in js('pane.innerText'), js("$('flightSay').innerText")); shot('privacy')
js("[...pane.querySelectorAll('button')].find(b=>b.innerText.trim()==='Close the open terminals').click()"); until("%s.innerText.trim()==='Flight mode'" % B, 'complete'); check('closed: now it is on', 'makes no internet connections' in js("$('flightSay').innerText") and not js("[...pane.querySelectorAll('button')].some(b=>b.innerText.includes('Close the open terminals')&&b.offsetParent)"), js("$('flightSay').innerText")); shot('privacy-on'); shot('privacy-dark', True)
js("pane.querySelector('.checkline input').click()"); until('flight.others'); check('other programs on this Mac: only with this tick, and it says so', F.state()['others'] and F.state()['on'] and 'may still go online' in js("$('flightSay').innerText"), F.state()); js("pane.querySelector('.checkline input').click()"); until('!flight.others')
js("$('flightOn').click()"); until('!flight.on&&!flight.turning'); js("pane.querySelector('.flightgroups').open=true;[...pane.querySelectorAll('.flightgroups label')].find(l=>l.innerText.trim()==='Web search and pages').querySelector('input').click()"); until("flight.stopped.join()==='web'"); check('one group switched off by itself: named, and nothing else', F.state()['stopped'] == ['web'] and not F.state()['on'] and 'Switched off: Web search and pages.' in js("$('flightSay').innerText") and '(1 off)' in js("pane.querySelector('.flightgroups summary').innerText") and js("pane.querySelectorAll('.flightgroups input').length") == len(F.GROUPS) and said() == '', js("$('flightSay').innerText")); shot('groups')
js("[...pane.querySelectorAll('.flightgroups label')].find(l=>l.innerText.trim()==='Web search and pages').querySelector('input').click()"); until("!flight.stopped.length"); check('and on again', F.state()['stopped'] == [])
check('the switch in Preferences turns it off', not F.state()['on'] and pressed() == 'false'); js('modal.close()')

code = "import runpy,sys;print(runpy.run_path(sys.argv[1])['turn'](True)['on'])"; subprocess.run([PY, '-I', '-c', code, str(HERE / 'flight.py')], check=True, capture_output=True); until("%s.innerText.trim()==='Flight mode'" % B, 'turned in a terminal'); check('turned in a terminal: the page and the menu know at once', item.state == AppKit.NSControlStateValueOn)
js('palette()'); p.turn(.2); check('Commands has it by its present name', js("[...modal.querySelectorAll('button')].some(b=>b.innerText.trim()==='Turn flight mode off')")); js('modal.close()')
pathlib.Path('flight/new').write_text('{'); os.replace('flight/new', 'flight/state.json'); until('flight.damaged'); js("settings('Privacy')"); until("!!$('flightOn')"); check('a damaged file: stays on, and says why', pressed() == 'true' and 'cannot be read' in js("$('flightSay').innerText")); js('modal.close()'); js(B + '.click()'); until('!flight.on'); check('and one press repairs it', F.state() == dict(on=False, others=False, stopped=[], damaged=False), F.state())
errors = js('window.pageErrors||[]'); check('no error on the page', not errors, errors); print('PASS' if not bad else 'FAIL (%d)' % bad, 'flight mode on the page'); sys.stdout.flush(); os._exit(bool(bad))
