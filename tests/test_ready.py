"""“Ready without internet?” (ready.py): each line with real files, a real Knowledge and made-up models, and then the part of Preferences on the real page in WebKit, without a window.
Nothing outside is contacted.    build/runtime/bin/python3 -I tests/test_ready.py [folder for pictures]"""
import os, pathlib, runpy, sys, tempfile, threading, time, types
HERE = pathlib.Path(__file__).resolve().parents[1]; SHOTS = pathlib.Path(sys.argv[1]).resolve() if sys.argv[1:] else None; os.environ['DENBOX_NO_KEYCHAIN'] = '1'
RIG = runpy.run_path(str(HERE / 'tests/pagerig.py')); AppKit = RIG['AppKit']; room = tempfile.TemporaryDirectory(); os.chdir(room.name); bad = 0; P = pathlib.Path
for f in HERE.glob('*.py'): P(f.name).symlink_to(f)   # the app's own files, which open each other by name
def check(name, ok, d=''):
    global bad; print('PASS ' if ok else 'FAIL ', name, '' if ok else '| ' + str(d)[:900], flush=True); bad += not ok
R = runpy.run_path(str(HERE / 'ready.py')); real = lambda n: runpy.run_path(str(HERE / n)); NOW = time.time(); S = types.SimpleNamespace
chosen, others, engine, files, wrong = None, {}, True, 'OK', ''
hub = S(active=lambda: chosen, trouble=lambda: wrong, installed=lambda: others, ENGINE=dict(own=lambda r: r in ('bundled', 'llama', 'omlx'), present=lambda r: engine)); health = S(model_quick=lambda: dict(status=files))
look = lambda last=None, voices=lambda again: [['Anna', 'de_DE']]: {r['key']: r for r in R['look'](hub, health, voices, last, NOW, load=real)}
says = lambda key, **k: (lambda r: (r['state'], (r['fix'] or {}).get('do')))(look(**k)[key])

mine = dict(runtime='bundled', state='READY', repo='secret/name')
check('no model at all: the catalogue, which needs the internet', says('model') == ('no', 'catalogue') and look()['model']['fix']['online'])
others = {'a': mine}; check('none chosen but one is here: choose it, without the internet', says('model') == ('no', 'models') and not look()['model']['fix']['online'])
chosen = dict(runtime='cloud'); check('a cloud model is not ready', says('model') == ('no', 'models'))
chosen = dict(runtime='ollama'); check('a model of another program: not known, never yes', says('model')[0] == 'unknown')
chosen = mine; check('whole and tested: yes', says('model') == ('yes', None) and 'secret' not in str(look()))
files = 'FAIL'; check('files missing: no', says('model') == ('no', 'help:model-damaged')); files = 'OK'
engine = False; check('its engine is missing: no', says('model') == ('no', 'help:engine-missing')); engine = True
chosen = dict(mine, state='INSTALLED'); check('never tested: not known', says('model') == ('unknown', 'models')); chosen = dict(mine, state='FAILED'); check('the test failed: no', says('model') == ('no', 'models')); chosen = mine

check('voice: no engine that listens; a voice that speaks', says('listen') == ('no', 'help:voice') and says('speak') == ('yes', None) and says('speak', voices=lambda again: [])[0] == 'no')
P('speech/bin').mkdir(parents=True); P('speech/bin/python').touch(); check('half of the listening engine is not enough', says('listen')[0] == 'no'); P('whisper').mkdir(); check('the listening engine is here', says('listen') == ('yes', None))
for f in ('image/bin/mflux-generate-flux2', 'flux'): (P(f).parent.mkdir(parents=True, exist_ok=True), P(f).touch())
r = look()['make']; check('pictures are here, videos are not: both are said', r['state'] == 'no' and 'Here: pictures' in r['text'] and 'videos' in r['text'].split('Not in')[1], r)

check('Knowledge that was never used: not known, and looking leaves nothing behind', says('knowledge') == ('unknown', 'knowledge') and not P('knowledge').exists())
K = real('knowledge.py'); db = K['connect'](); P('secret paper.txt').write_text('The lighthouse keeper repairs the lantern every Thursday evening before supper.\n'); K['add'](db, P('secret paper.txt')); db.close()
r = look()['knowledge']; check('a search is really tried', r['state'] == 'yes' and 'One document' in r['text'] and 'secret' not in r['text'], r)
db = K['connect'](); db.execute('delete from chunk_index'); db.execute('delete from sentences'); db.commit(); db.close(); check('an index that finds nothing: no', says('knowledge') == ('no', 'knowledge'), look()['knowledge'])
P('knowledge/knowledge.db').write_bytes(b'no database ' * 500); [P('knowledge/knowledge.db' + s).unlink(missing_ok=True) for s in ('-wal', '-shm')]; check('a damaged file: that line is not known, the others are still said', says('knowledge') == ('unknown', 'diagnostics') and says('model')[0] == 'yes', look()['knowledge'])

check('backup: none known, today, old, a date in the future, nonsense', [says('backup', last=x)[0] for x in (None, str(NOW - 60), str(NOW - 40 * 86400), str(NOW + 1e6), 'x')] == ['no', 'yes', 'no', 'no', 'no'])
src = (HERE / 'studio.py').read_text(); after = src[src.index('r=backup.make(dest'):]; check('the date is written only after a backup was made', after.index("'backup.last'") < after.index('except backup.BackupError') and src.count("'backup.last'") == 2)
articles = {a['id'] for a in __import__('json').loads((HERE / 'help.json').read_text())['articles']}; words = (HERE / 'ready.py').read_text(); helps = set(__import__('re').findall(r"'help:([a-z-]+)'", words)); check('every article a button opens is there', helps and helps <= articles, helps - articles)

# the page
box = []
def app(page, x):
    if x['action'] == 'backupMake': box.append('backup'); return
    if x['action'] != 'health': return
    def work(): box.append(dict(dev=dict(id=x['id'], ok=dict(rows=list(look(last=str(NOW)).values())) if x['op'] == 'ready' else dict(on=flying, others=False, stopped=[], groups=[], damaged=False, left=[]))))
    if x['op'] in ('ready', 'flight'): threading.Thread(target=work, daemon=True).start()
flying = False; chosen = None; others = {}; store = real('store.py')['Store'](); store.setting('setup.done', '1'); p = RIG['Page'](app, store.packet(), (1180, 900)); turn = p.turn
def also(s=.01):
    while box and box[0] != 'backup': p.say(box.pop(0))
    turn(s)
p.turn = also; js = p.js; until = lambda c, w='': p.until(c, w or c, 25); Q = "pane.querySelector('.readybox')"
until('!!flight'); js("settings('Privacy')"); until('!!' + Q); p.turn(.3); check('nothing is looked at before the owner asks', js(Q + ".querySelector('.readylist').hidden"))
press = lambda t: js("[...%s.querySelectorAll('button')].find(b=>b.innerText.trim().startsWith('%s')).click()" % (Q, t)); press('Check now'); until(Q + ".querySelectorAll('li').length===6"); t = js(Q + '.innerText')
check('six lines; yes and no are words, not only colours', [w in t for w in ('Yes', 'No', 'Not known')] == [True] * 3 and '3 of 6 are ready.' in t, t); check('the button says that it needs the internet', 'Browse AI models (needs the internet)' in t, t)
check('every button does something this page knows', js("readyRows.every(r=>!r.fix||r.fix.do.startsWith('help:')&&!!HELP.articles.find(a=>a.id===r.fix.do.slice(5))||typeof READY_DO[r.fix.do]==='function')"))
if SHOTS:
    SHOTS.mkdir(parents=True, exist_ok=True)
    for name, dark, size in (('ready', False, (1180, 900)), ('ready-dark', True, (1180, 900)), ('ready-small', False, (560, 900))):
        p.view.setFrame_(AppKit.NSMakeRect(0, 0, *size)); p.view.setAppearance_(AppKit.NSAppearance.appearanceNamed_('NSAppearanceNameDarkAqua' if dark else 'NSAppearanceNameAqua')); js("document.body.classList.add('reduce');%s.scrollIntoView();document.getAnimations().forEach(a=>{try{a.finish()}catch{}})" % Q); p.turn(.5)
        js("document.getAnimations().forEach(a=>{try{a.finish()}catch{}})"); p.turn(.2); rep = AppKit.NSBitmapImageRep.imageRepWithData_(p.picture()); (SHOTS / (name + '.png')).write_bytes(bytes(rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, {})))
wide = js("(()=>{let b=%s;return b.scrollWidth<=b.clientWidth+1})()" % Q); check('nothing sticks out', wide)
js("Object.defineProperty(navigator,'onLine',{get:()=>window.net,configurable:true});window.net=false;window.said=[];{const s=Set.prototype.add;saying.add=function(x){said.push(x);return s.call(this,x)}};1"); go = lambda e: js("dispatchEvent(new Event('%s'))" % e)
go('offline'); p.turn(.5); check('a moment without a connection is not called a loss', js('said.length') == 0); p.turn(5); check('a loss is said once, and flight mode stays off', js('said.join()') == 'No internet at the moment. Everything on this Mac still works.' and not js('flight.on') and js("$('flightSay').innerText").startswith('No internet at the moment'), js('said'))
go('online'); go('offline'); p.turn(5.5); check('not again and again', js('said.length') == 1); js('netSaid=0;flight.on=true'); go('offline'); p.turn(5.5); check('never while flight mode is on', js('said.length') == 1)
errors = js('window.pageErrors||[]'); check('no error on the page', not errors, errors); print('PASS' if not bad else 'FAIL (%d)' % bad, 'ready without internet'); sys.stdout.flush(); os._exit(bool(bad))
