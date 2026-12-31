"""The sign beside the plane: which address DENBOX is connected with and how fast. The real flight.py and netuse.py with a stand-in for nettop that prints known figures, then the real page in WebKit.
Nothing goes online.    build/runtime/bin/python3 -I tests/test_netuse.py [folder for pictures]
    … test_netuse.py --live <https address>   measures one real page with the real nettop: only by hand, it goes online"""
import json, os, pathlib, runpy, subprocess, sys, tempfile, textwrap, threading, time
HERE = pathlib.Path(__file__).resolve().parents[1]; os.environ['DENBOX_NO_KEYCHAIN'] = '1'; bad = 0; room = tempfile.TemporaryDirectory(); home = pathlib.Path(room.name).resolve(); os.chdir(home)
def check(name, ok, d=''):
    global bad; print('PASS ' if ok else 'FAIL ', name, '' if ok else '| ' + str(d)[:900], flush=True); bad += not ok
F = runpy.run_path(str(HERE / 'flight.py'))['shared'](); N = runpy.run_path(str(HERE / 'netuse.py'))
def until(f, s=12):
    end = time.monotonic() + s
    while not (v := f()):
        if time.monotonic() > end: return False
        time.sleep(.02)
    return v
if '--live' in sys.argv:
    told = []; m = N['Meter'](F.AT, told.append).start(); go = F.out('D5', to=sys.argv[-1]); time.sleep(1.3)
    p = subprocess.run(['/usr/bin/curl', '-sS', '--limit-rate', '20k', '--max-time', '20', '-o', '/dev/null', '-w', '%{size_download}', sys.argv[-1]], capture_output=True, text=True); time.sleep(1.2); go.close(); until(lambda: not m.p); m.close()
    print('curl received', p.stdout, 'bytes of content; measured', m.total, 'highest', max(v['down'] or 0 for v in told), 'bit/s'); sys.exit(not 0.9 * int(p.stdout) < m.total[0] < 1.6 * int(p.stdout) + 20000)

# ---- the address as it may be shown
for a, b in (('https://user:secret@shop.example:8443/a/b?q=my+words#x', 'https://shop.example:8443/a/b'), ('https://shop.example/', 'https://shop.example/'), ('http://127.0.0.1:8000/x', ''), ('http://localhost/x', ''), ('file:///Users/me/a', ''), ('', ''), ('https://[bad', '')): assert F.plain(a) == b, (a, F.plain(a))
fake = home / 'nettop'; fake.write_text(textwrap.dedent('''\
    #!%s -IB
    import sys, time
    ours = [%d, 999999]
    print('time,,bytes_in,bytes_out,', flush=True)
    for n in range(400):
        for pid, name, down, up in ((ours[0], 'DENBOX AI, Inc', 5000000 if n == 0 else 125000 if n < 40 else 0, 2500 if n else 0), (ours[1], 'other.app', 7777777, 7777777)): print('20:00:00.1,%%s.%%d,%%d,%%d,' %% (name.replace(',', ''), pid, down, up), flush=True)
        time.sleep(.25); print('time,,bytes_in,bytes_out,', flush=True)
    ''' % (sys.executable, os.getpid()))); fake.chmod(0o700)
told = []; stamps = []; m = N['Meter'](F.AT, lambda v: (told.append(v), stamps.append(time.monotonic())), command=[str(fake)]).start(); time.sleep(.2)
check('nothing open: nothing runs, nothing is said', m.p is None and all(not v['on'] for v in told), told)
a = time.monotonic(); go = F.out('D5', to='https://shop.example/kit?words=private'); until(lambda: told and told[-1]['on']); took = stamps[-1] - a
check('an open connection is shown with its address, without what stands behind “?” (%.0f ms)' % (took * 1000), told[-1]['on'] == [dict(way='D5', to='https://shop.example/kit')] and took < 1, told[-1:])
until(lambda: told[-1]['down']); check('only its own bytes count, and not those from before', 1.9e6 < told[-1]['down'] < 4.6e6 and 3e4 < told[-1]['up'] < 1e5 and m.total[0] < 3e6, (told[-1], m.total))   # 125,000 bytes in a quarter of a second
b = F.out('D3', to='https://huggingface.co/m/resolve/main/x'); until(lambda: len(told[-1]['on']) == 2); check('two at the same time, the newest last', [v['way'] for v in told[-1]['on']] == ['D5', 'D3'], told[-1])
go.at('https://other.example/next'); until(lambda: any(v['to'].endswith('/next') for v in told[-1]['on'])); check('the address changes with the page', True if any(v['to'] == 'https://other.example/next' for v in told[-1]['on']) else False, told[-1])
p = m.p; b.close(); go.close(); until(lambda: not told[-1]['on']); check('closed: gone from the sign, kept as “before” until the app is closed', [v['to'] for v in told[-1]['before']][:1] and {'https://shop.example/kit', 'https://other.example/next', 'https://huggingface.co/m/resolve/main/x'} == {v['to'] for v in told[-1]['before']}, told[-1]); check('nothing is measured any more after that', until(lambda: m.p is None and p.poll() is not None and told[-1]['down'] is None), told[-1])
check('no address is left on the disk', not list((F.AT / 'now').iterdir()), list((F.AT / 'now').iterdir()))
q = F.out('D13', to=None); r = F.out('D30', here=True, to='http://127.0.0.1:11434'); time.sleep(.3); check('work inside this Mac is not shown as internet', not told[-1]['on'], told[-1]); q.close(); r.close()
w = subprocess.Popen([sys.executable, '-IBc', 'import runpy,time;F=runpy.run_path(%r)["shared"]();p=F.out("D1",to="https://models.example/v1");print("in",flush=True);time.sleep(60)' % str(HERE / 'flight.py')], stdout=-1, text=True); w.stdout.readline(); until(lambda: told[-1]['on']); check('a connection of another DENBOX program is shown too', told[-1]['on'] == [dict(way='D1', to='https://models.example/v1')], told[-1])
w.kill(); w.wait(); go = F.out('D5', to='https://a.example/'); until(lambda: [v['way'] for v in told[-1]['on']] == ['D5']); check('one that crashed leaves nothing behind', [v['way'] for v in told[-1]['on']] == ['D5'] and len(list((F.AT / 'now').glob('*.json'))) == 1, told[-1])
F.turn(True, wait=.2); check('flight mode still ends what is open', go.cut); go.close(); F.turn(False)
gone = N['Meter'](F.AT, lambda v: None, command=['/nowhere/nettop']); gone.at.mkdir(exist_ok=True); gone.measure(1); check('without nettop the addresses are shown and no speed is made up', gone.p is None and gone.view()['down'] is None); m.close(); time.sleep(.2); check('the app ends: nothing keeps running', m.p is None)
o = N['Ours'](); c = subprocess.Popen(['/bin/sleep', '20']); check('its own programs belong to it, others do not', o(os.getpid()) and o(c.pid) and not o(1) and not o(os.getppid())); c.kill(); c.wait()

# ---- the page
import types; sys.path.insert(0, str(HERE / 'tests')); import pagerig; SHOTS = pathlib.Path(sys.argv[1]).resolve() if sys.argv[1:] else None
view = lambda **k: dict(dict(on=[], down=None, up=None, total=[0, 0], before=[]), **k); state = [view()]; flight = dict(on=False, others=False, stopped=[], damaged=False, left=[], groups=[])
def hear(page, x):
    if x['action'] == 'net': page.say(dict(net=state[0]))
    elif x['action'] == 'health' and x['op'] == 'flight': page.say(dict(dev=dict(id=x['id'], ok=flight)))
store = runpy.run_path(str(HERE / 'store.py'))['Store'](); store.setting('setup.done', '1'); p = pagerig.Page(hear, store.packet(), (1180, 900)); js = p.js; p.say(dict(flight=flight)); p.turn(.3); js("window.errs=[];addEventListener('error',e=>errs.push(e.message));Object.defineProperty(navigator,'onLine',{get:()=>window.line!==false,configurable:true});netShow();1")
b = "document.getElementById('netButton')"; w = "document.getElementById('netWhere')"; said = lambda: js(b + '.innerText.trim()'); label = lambda: js(b + ".getAttribute('aria-label')")
def shot(name):
    if SHOTS: SHOTS.mkdir(parents=True, exist_ok=True); p.turn(.3); r = pagerig.AppKit.NSBitmapImageRep.imageRepWithData_(p.picture()); (SHOTS / (name + '.png')).write_bytes(bytes(r.representationUsingType_properties_(pagerig.AppKit.NSBitmapImageFileTypePNG, {})))
check('it stands right beside the plane, with the Wi-Fi sign and no words while nothing goes on', js("flightButton.nextElementSibling===netButton&&!netButton.hidden&&!!netButton.querySelector('.lucide-wifi')&&netWhere.hidden") and said() == '' and label() == 'DENBOX is not using the internet now', (said(), label()))
p.say(dict(net=view(on=[dict(way='D8', to='https://www.market.example/kit')], down=1240000, up=40000, total=[155000, 5000]))); check('busy: the speed, and the address in the corner', said() == '↓ 1.2 Mbps' and js(w + '.innerText') == 'market.example/kit' and js(w + '.title') == 'https://www.market.example/kit' and '1.2 Mbps down, 40 kbps up' in label(), (said(), js(w + '.innerText'), label())); shot('net-busy')
box = js("(()=>{let a=netWhere.getBoundingClientRect(),m=document.querySelector('main').getBoundingClientRect(),c=composerBox.getBoundingClientRect(),h=document.querySelector('.hint').getBoundingClientRect();return [m.right-a.right,m.bottom-a.bottom,a.top-c.bottom,a.left-netButton.getBoundingClientRect().right].join()})()"); right, bottom, above, left = map(float, box.split(',')); check('at the bottom right, over nothing else', 0 <= right < 30 and 0 <= bottom < 20 and above >= 0 and left > 0, box)
p.view.setFrame_(pagerig.AppKit.NSMakeRect(0, 0, 720, 800)); p.turn(.3); check('in a narrow window it covers nothing either', js("(()=>{let a=netWhere.getBoundingClientRect(),b=netButton.getBoundingClientRect();return a.width>40&&(a.left>=b.right||a.top>=b.bottom-1)})()"), js('JSON.stringify([netWhere.getBoundingClientRect(),netButton.getBoundingClientRect()])')); shot('net-narrow'); p.view.setFrame_(pagerig.AppKit.NSMakeRect(0, 0, 1180, 900)); p.turn(.3)
for down, up, says in ((0, 0, '↓ 0 kbps'), (856000, 1000, '↓ 856 kbps'), (24600000, 1000, '↓ 25 Mbps'), (3000, 900000, '↑ 900 kbps'), (1.31e9, 0, '↓ 1.3 Gbps'), (None, None, 'Online')): p.say(dict(net=view(on=[dict(way='D3', to='https://huggingface.co/a')], down=down, up=up))); check('speed: ' + says, said() == says, said())
p.say(dict(net=view(on=[dict(way='D14', to='')], down=0, up=0))); check('an open terminal alone is not called busy', said() == '' and js(w + '.hidden')); p.say(dict(net=view(on=[dict(way='D14', to='')], down=52000, up=0))); check('but when bytes move it is, by its name', said() == '↓ 52 kbps' and js(w + '.innerText') == 'Terminal', js(w + '.innerText'))
js("netWhere.hidden||1"); p.say(dict(net=view(on=[dict(way='D8', to='https://market.example/' + 'long/' * 60 + '<img src=x onerror=alert(1)>'), dict(way='D3', to='https://huggingface.co/a/b')], down=900000, up=1000, total=[2.4e6, 81000], before=[dict(to='https://pine.example/kit', way='D8', at=time.time() - 90)])))
js(b + '.focus();netPress();1'); p.turn(.2); card = js("netCard.innerText"); check('it covers neither Send and Stop nor the message box', js("netCard.getBoundingClientRect().bottom<=Math.min(go.getBoundingClientRect().top,composerBox.getBoundingClientRect().top)"), js('JSON.stringify([netCard.getBoundingClientRect(),composerBox.getBoundingClientRect()])')); check('it can be seen', js("(()=>{let r=netCard.getBoundingClientRect(),at=document.elementFromPoint(r.left+r.width/2,r.top+20);return getComputedStyle(netCard).opacity==='1'&&r.height>120&&netCard.contains(at)})()"), js("JSON.stringify([netCard.getBoundingClientRect(),getComputedStyle(netCard).opacity,getComputedStyle(netCard).display,getComputedStyle(netCard).visibility])")); check('a long address is cut short and nothing runs out of it', js("(()=>{let r=netCard.getBoundingClientRect();return netCard.scrollLeft===0&&netCard.scrollWidth<=netCard.clientWidth&&[...netCard.querySelectorAll('*')].every(e=>{let b=e.getBoundingClientRect();return !b.width||b.left>=r.left+8&&b.right<=r.right-8})})()")); check('pressed, it lists with whom, now and before, and how much', all(t in card for t in ('huggingface.co/a/b', 'Model download, now', 'pine.example/kit', '2.4 MB received, 81 KB sent', 'Before')) and js("!netCard.querySelector('img')&&netButton.getAttribute('aria-expanded')==='true'&&netCard.contains(document.activeElement)"), (card, js("document.activeElement?.outerHTML.slice(0,200)+' '+netButton.outerHTML.slice(0,200)"))); shot('net-card')
js("document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));1"); check('Escape closes it and the focus goes back', js("!netCard&&document.activeElement===netButton"))
js("window.line=false;dispatchEvent(new Event('offline'));1"); p.turn(.1); check('no internet: another sign, no figure', js("!!netButton.querySelector('.lucide-wifi-off')&&netWhere.hidden") and said() == '' and label() == 'No internet connection', label()); shot('net-off'); js("window.line=true;dispatchEvent(new Event('online'));1")
p.say(dict(flight=dict(flight, on=True))); p.turn(.1); check('flight mode: said here as well', 'Flight mode is on' in label() and js(w + '.hidden') and js("!!netButton.querySelector('.lucide-wifi-off')"), label()); p.say(dict(flight=flight)); p.say(dict(net=view())); check('all quiet again', said() == '' and js("!!netButton.querySelector('.lucide-wifi')&&netWhere.hidden"))
errs = js('errs.join()'); check('no error on the page', not errs, errs); print(('FAIL' if bad else 'PASS') + ' internet use beside the plane'); sys.stdout.flush(); os._exit(bool(bad))
