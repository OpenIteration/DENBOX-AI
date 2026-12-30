"""Preferences, Local API, on the real page in WebKit without a window: started, given a key, used by another program over http, looked at, and stopped. The lines of studio.py that belong to
it, the service itself, its keys and its record are the real ones, with a very small model of random numbers.    build/runtime/bin/python3 -I tests/test_servepage.py [folder for pictures]"""
import http.client, json, os, pathlib, runpy, socket, subprocess, sys, tempfile, textwrap, threading, time
HERE = pathlib.Path(__file__).resolve().parents[1]; SHOTS = pathlib.Path(sys.argv[1]).resolve() if sys.argv[1:] else None; PY = sys.executable; os.environ['DENBOX_NO_KEYCHAIN'] = '1'
R = runpy.run_path(str(HERE / 'tests/pagerig.py')); AppKit = R['AppKit']; bad = 0; room = tempfile.TemporaryDirectory(); home = pathlib.Path(room.name).resolve() / 'data'; home.mkdir()
def check(name, ok, d=''):
    global bad; print('PASS ' if ok else 'FAIL ', name, '' if ok else '| ' + str(d)[:900], flush=True); bad += not ok
for f in HERE.glob('*.py'): (home / f.name).symlink_to(f)
(home / 'denbox-runtime').symlink_to(sys.prefix); (home / 'q4run').symlink_to(HERE / 'q4run')
subprocess.run([PY, '-I', str(HERE / 'tests/tinymodel.py'), str(home / 'models/tiny'), 'qwen3', '73'], check=True, capture_output=True); KEY = 'made-here/Tiny-Model@' + 'a' * 12
row = dict(repo='made-here/Tiny-Model', commit='a' * 40, path=str(home / 'models/tiny'), runtime='bundled', kind='text', state='READY', installed=time.time(), license='mit', size=sum(p.stat().st_size for p in (home / 'models/tiny').iterdir()))
(home / 'models/registry.json').write_text(json.dumps({KEY: row})); (home / 'active-model.json').write_text(json.dumps(dict(key=KEY, repo=row['repo'], commit=row['commit'], path=row['path'], runtime='bundled', kind='text'))); os.environ['DENBOX_HOME'] = str(home); os.chdir(home)
src = (HERE / 'studio.py').read_text(); block = src[src.index("   elif op=='serving':"):]; block = block[:block.index("   elif op=='help':")]; block = textwrap.dedent(block).replace("elif op=='serving':", 'def handle(x,reply,fail):', 1)
store = runpy.run_path(str(HERE / 'store.py'))['Store'](); store.setting('setup.done', '1'); g = dict(serving=runpy.run_path(str(HERE / 'serve.py')), store=store, onmain=None, outlive=lambda p: free.append(p.pid)); free = []; exec(compile(block, 'studio.py', 'exec'), g); copied, box, later = [], [], []
def onmain(f):
    done, got = threading.Event(), []; later.append(lambda: (got.append(f()), done.set())); assert done.wait(20); return got[0]
g['onmain'] = onmain
def app(page, x):
    if x['action'] == 'copy': copied.append(x['text'])
    if x['action'] != 'health' or x['op'] != 'serving': return
    def work():
        try: g['handle'](x, lambda v: box.append(dict(dev=dict(id=x['id'], ok=v))), lambda t: box.append(dict(dev=dict(id=x['id'], error=str(t)))))
        except Exception as e: box.append(dict(dev=dict(id=x['id'], error=str(e))))
    threading.Thread(target=work, daemon=True).start()
p = R['Page'](app, store.packet(), (1180, 900)); turn = p.turn
def also(s=.01):
    while later: later.pop(0)()
    while box: p.say(box.pop(0))
    turn(s)
p.turn = also; js = p.js; until = lambda c, w='', s=25: p.until(c, w or c, s); text = lambda: js('pane.innerText'); has = lambda s: 'pane.innerText.includes(%s)' % json.dumps(s)
def press(t): ok = js("(()=>{let b=[...pane.querySelectorAll('button')].find(b=>!b.disabled&&!b.hidden&&b.offsetParent&&(b.innerText.trim()===%s||b.getAttribute('aria-label')===%s));b?.click();return !!b})()" % ((json.dumps(t),) * 2)); assert ok, ('no button', t, text())
def shot(name, dark=False, size=None):
    if not SHOTS: return
    SHOTS.mkdir(parents=True, exist_ok=True); p.view.setFrame_(AppKit.NSMakeRect(0, 0, *(size or (1180, 900)))); p.view.setAppearance_(AppKit.NSAppearance.appearanceNamed_('NSAppearanceNameDarkAqua' if dark else 'NSAppearanceNameAqua')); p.turn(.5)
    rep = AppKit.NSBitmapImageRep.imageRepWithData_(p.picture()); (SHOTS / (name + '.png')).write_bytes(bytes(rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, {})))
with socket.socket() as s: s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]
def ask(path, key, body=None):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=60); c.request('POST' if body else 'GET', path, body and json.dumps(body), {'Authorization': 'Bearer ' + key}); a = c.getresponse(); v = json.loads(a.read()); c.close(); return a.status, v
shut = lambda: socket.socket().connect_ex(('127.0.0.1', port)) != 0
try:
    js("settings('Local API');1"); until(has('The local API is off')); t = text(); check('it is off, says that it never starts by itself, and nothing listens', 'It never starts by itself' in t and 'No program has a key yet' in t and 'No program has asked yet' in t and shut() and not js("[...pane.querySelectorAll('button')].some(b=>b.innerText.includes('Stop the local API')&&b.offsetParent)"), t); shot('off')
    js("(()=>{let i=pane.querySelector('[aria-label=\"Port of the local API\"]');i.value='80';return 1})()"); press('Start the local API'); until("!pane.querySelector('.toolerror').hidden"); check('a port that cannot be used is refused with the reason', '1024 to 65535' in js("pane.querySelector('.toolerror').innerText") and 'is off' in text(), text())
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0)); s.listen(); js("(()=>{let i=pane.querySelector('[aria-label=\"Port of the local API\"]');i.value='%d';return 1})()" % s.getsockname()[1]); press('Start the local API'); until("pane.querySelector('.toolerror').innerText.includes('already used by another program')"); check('a port that another program has is named, and that program is left alone', True)
    js("(()=>{let i=pane.querySelector('[aria-label=\"Port of the local API\"]');i.value='%d';i.oninput();let s=pane.querySelector('select');s.value='16384';return 1})()" % port); press('Start the local API'); until(has('The local API is on')); t = text(); check('started, it shows its address and settings, and the keyboard stands at Stop', '127.0.0.1:%d' % port in t and '16,384 tokens' in t and not shut() and js("document.activeElement.innerText.trim()") == 'Stop the local API' and store.prefs.get('serve.port') == str(port), (t, js('document.activeElement.outerHTML')))
    js("(()=>{let i=pane.querySelector('[aria-label=\"Name of the program\"]');i.value='My editor';i.form.requestSubmit();return 1})()"); until("!$('newkey').hidden"); key = js("$('newkey').querySelector('code').innerText"); check('a key is shown once, and only its sum is kept', key.startswith('dbx-') and key not in (home / 'serve-keys.json').read_text() and 'My editor' in js("$('servekeys').innerText") and 'not used yet' in js("$('servekeys').innerText"), text()); shot('key'); press('Copy the key'); p.turn(.2); check('Copy gives exactly the key', copied == [key], copied)
    press('Close: the key is not shown again'); check('closed, the key is nowhere on the page', key not in js('document.documentElement.innerHTML'))
    s, v = ask('/v1/chat/completions', key, dict(model='denbox', max_tokens=20, messages=[dict(role='user', content='hello')])); check('another program gets an answer with it', s == 200 and v['choices'][0]['message']['content'], v)
    until("$('serveruns').innerText.includes('My editor')"); t = js("$('serveruns').innerText"); check('the page shows who asked, which model and how much, and no word of it', 'Tiny-Model' in t and '20 tokens' in t and 'done' in t and 'hello' not in t and 'last used' in js("$('servekeys').innerText"), t)
    shot('on'); shot('on-dark', True); shot('on-narrow', False, (640, 900)); check('every row is short and every name can be read, also in a narrow window', js("[...pane.querySelectorAll('.serverows .shortcut,.servemake')].every(r=>r.offsetHeight<76)&&pane.querySelector('.servemake input').offsetWidth>120"), js("[...pane.querySelectorAll('.serverows .shortcut')].map(r=>r.innerText+' '+r.offsetHeight).join('; ')")); check('nothing is wider than the window', js('document.documentElement.scrollWidth<=innerWidth&&pane.scrollWidth<=pane.clientWidth+1'), js('[pane.scrollWidth,pane.clientWidth]+""'))
    until("[...pane.querySelectorAll('button')].some(b=>b.innerText.trim()==='Unload the model'&&b.offsetParent)&&/Tiny-Model · .* GB/.test(pane.innerText)"); check('the model in memory is named', 'Tiny-Model@' not in text() and any('Tiny-Model' in l and 'GB' in l for l in text().split('\n')) , text()); press('Unload the model'); until(has('none, until a program asks')); check('Unload puts it out of memory, and the next question still gets its answer', g['serving']['running']()['loaded'] is None and ask('/v1/chat/completions', key, dict(model='denbox', max_tokens=4, messages=[dict(role='user', content='hi')]))[0] == 200)
    pid = g['serving']['running']()['pid']; press('Restart the local API with these settings'); until("pane.innerText.includes('The local API is on')&&!pane.innerText.includes('Starting')"); p.turn(.3); now = g['serving']['running'](); check('Restart is another process at the same address, and the key still counts', now['pid'] != pid and now['port'] == port and ask('/v1/models', key)[0] == 200, now)
    press('Take back the key of My editor'); until(has('No program has a key yet')); check('taken back, the key counts no more', ask('/v1/models', key)[0] == 401)
    press('Stop the local API'); until(has('The local API is off')); check('stopped, nothing listens any more', shut() and g['serving']['running']() is None)
    n = len(p.heard); js("settings('General');1"); p.turn(3.4); check('with the page closed nothing is asked any more', not [x for x in p.heard[n:] if x.get('op') == 'serving'])
    (home / 'serve-keys.json').write_text('{'); js("settings('Local API');1"); until(has('The list of keys is damaged')); press('Take all keys back'); until(has('No program has a key yet')); check('a damaged list says so and can be made good', json.loads((home / 'serve-keys.json').read_text()) == dict(keys=[]))
finally: g['serving']['end']()
print('PASS the page of the local API' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))
