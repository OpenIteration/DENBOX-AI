"""The Compute panel in the real page (WebKit, no window): keyboard, focus, late and failed replies, both looks and three sizes. The model is made up; compute.py says what it offers.
build/runtime/bin/python3 -I tests/test_computepage.py [folder for pictures]"""
import json, os, pathlib, runpy, subprocess, sys, tempfile
HERE = pathlib.Path(__file__).resolve().parents[1]; sys.dont_write_bytecode = True; SHOTS = pathlib.Path(sys.argv[1]).resolve() if sys.argv[1:] else None; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; C = runpy.run_path('compute.py'); wrong = []
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); os.chdir(HERE)
def check(name, ok, more=''): print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ' | %s' % (more,))); ok or wrong.append(name)
steps = [dict(tokens=4096, gb=4.0, state='fits'), dict(tokens=8192, gb=5.0, state='fits'), dict(tokens=16384, gb=7.1, state='short'), dict(tokens=0, gb=9.4, state='over')]; saved = dict(chat={}, model={}); held, asked, way = [], [], dict(hold=False, fail='')
def app(p, x):
    if x['action'] == 'health' and x.get('op') in ('budget', 'compute'):
        asked.append(x)
        if way['fail']: return p.say(dict(dev=dict(id=x['id'], error=way['fail'])))
        if x.get('do') == 'set': saved[x['scope']] = x['values']
        v = dict(model='Gamma-8B', own=True, known=True, steps=steps, at=3, room=38 * 2**30, linked=False, now=dict(memory=20 * 2**30, spare=22 * 2**30, total=48 * 2**30, pressure=1, at=0), loaded=False, smaller=None, key=x.get('key'), edition='1', engine='llama', offers=C['offers'](dict(runtime='llama', path='x', file='x'), steps, known=frozenset(C['FLAGS'].values()), most=16, count=33), app='', mode='Balanced', why='', chat=saved['chat'], usual=saved['model'])
        if way['hold']: return held.append((x['id'], v))
        p.say(dict(dev=dict(id=x['id'], ok=v)))
p = Page(app, json.loads(json.dumps(S.packet())), (1230, 790)); R = dict(key='gamma', name='org/Gamma-8B', source='app', about='', why='', model=dict(key='gamma', repo='org/Gamma-8B'))
p.js("window.oops=[];addEventListener('error',e=>oops.push(e.message));addEventListener('unhandledrejection',e=>oops.push(String(e.reason)));hubState={active:{key:'gamma',repo:'org/Gamma-8B',runtime:'llama'},installed:[{key:'gamma',repo:'org/Gamma-8B',state:'READY',runtime:'llama'}],downloads:[]};route=%s;routeShow();composer();1" % json.dumps(dict(room=S.current, picks={}, plain='chat', chat=R, documents=R, coding=R))); p.turn(.3)
key = lambda k, on='document.activeElement': p.js("%s.dispatchEvent(new KeyboardEvent('keydown',{key:%s,bubbles:true,cancelable:true}));1" % (on, json.dumps(k)))
def open_(): p.js("$('computeButton').focus();$('computeButton').click();1"); p.until("!!(modal.open&&modal.querySelector('.computerow'))", 'the panel'); p.turn(.1)
open_(); check('the keyboard is in the first setting', p.js("document.activeElement===modal.querySelector('select')")); names = p.js("JSON.stringify([...modal.querySelectorAll('button,select,summary')].filter(n=>!(n.innerText?.trim()||n.title||n.getAttribute('aria-label')||n.labels?.length)).map(n=>n.outerHTML.slice(0,80)))"); check('everything has a name', names == '[]', names)
p.js("modal.querySelector('[role=tab][aria-selected=true]').focus();1"); key('ArrowRight'); check('an arrow goes to the next part and takes the keyboard along', p.js("document.activeElement.innerText.trim()==='This chat'&&document.activeElement.getAttribute('aria-selected')==='true'")); key('ArrowLeft'); key('ArrowLeft'); check('and round at the end', p.js("document.activeElement.innerText.trim()==='Model default'")); key('ArrowRight')
check('only one part is a stop for the Tab key', p.js("modal.querySelectorAll('[role=tab][tabindex=\"0\"]').length") == 1)
p.js("(()=>{let s=modal.querySelector('select[data-field=threads]');s.focus();s.value='4';s.onchange();return 1})()"); check('a choice waits: it says so, nothing is sent, and the keyboard stays', 'Not applied yet' in p.js("modal.querySelector('.computepending').textContent") and p.js("document.activeElement.dataset.field") == 'threads' and p.js("computeOnce.size") == 0 and not any(x.get('do') for x in asked), (p.js("[...modal.querySelectorAll('[role=status]')].map(n=>n.textContent).join('|')"), p.js('document.activeElement.outerHTML.slice(0,90)'), p.js('computeOnce.size'), asked))
p.js("modal.dispatchEvent(new Event('cancel',{cancelable:true}));modal.close();1"); p.turn(.4); check('closed, nothing was kept and the keyboard is back at its button', p.js("computeOnce.size") == 0 and p.js("document.activeElement.id") == 'computeButton', p.js("document.activeElement.outerHTML.slice(0,120)"))
open_(); p.js("(()=>{let s=modal.querySelector('select[data-field=threads]');s.value='4';s.onchange();[...modal.querySelectorAll('button')].find(b=>b.innerText.trim()==='Apply').click();return 1})()"); p.turn(.3); check('applied, the button says one setting waits', p.js("$('computeButton').getAttribute('aria-label')") == 'Compute: 1 setting for the next answer' and not p.js('modal.open')); p.js('computeOnce.clear();computeChip();1')
way['hold'] = True; p.js("$('computeButton').click();1"); p.turn(.2); check('while it reads, it says so', 'Reading' in p.js('modal.innerText')); p.js("modal.close();1"); p.turn(.3); i, v = held.pop(); p.say(dict(dev=dict(id=i, ok=v))); p.turn(.2); check('a late reply opens nothing', not p.js('modal.open')); way['hold'] = False
way['fail'] = 'The model could not be read.'; p.js("$('computeButton').click();1"); p.turn(.3); check('a failure is said in the panel', p.js("modal.querySelector('[role=alert]')?.textContent") == way['fail'] and p.js("!modal.querySelector('.computerow')")); way['fail'] = ''; p.js('modal.close();1'); p.turn(.3)
import AppKit
for dark in (0, 1):
    p.view.setAppearance_(AppKit.NSAppearance.appearanceNamed_('NSAppearanceNameDarkAqua' if dark else 'NSAppearanceNameAqua'))
    for w, h in ((760, 540), (1230, 790), (1600, 1000)):
        p.view.setFrame_(AppKit.NSMakeRect(0, 0, w, h)); p.turn(.2); open_(); p.js("document.getAnimations().forEach(a=>{try{a.finish()}catch{}});1"); p.turn(.1)
        fit = p.js("(()=>{let m=modal.getBoundingClientRect(),g=[...modal.querySelectorAll('button')].find(b=>b.innerText.trim()==='Apply').getBoundingClientRect();return m.left>=0&&m.right<=innerWidth&&m.bottom<=innerHeight&&modal.scrollWidth<=modal.clientWidth+1&&g.bottom<=m.bottom&&g.right<=m.right&&g.top>=m.top})()"); check('it fits and Apply can be reached at %d by %d, %s' % (w, h, 'dark' if dark else 'light'), fit)
        if SHOTS: f = SHOTS / ('compute-%d-%s.png' % (w, 'dark' if dark else 'light')); t = f.with_suffix('.tiff'); t.write_bytes(bytes(p.picture())); subprocess.run(['/usr/bin/sips', '-s', 'format', 'png', str(t), '--out', str(f)], capture_output=True); t.unlink()
        p.js('modal.close();1'); p.turn(.3)
bad = p.js('JSON.stringify(oops)'); check('no error on the page', bad == '[]', bad); print('%d wrong' % len(wrong)); sys.exit(bool(wrong))
