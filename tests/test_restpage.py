"""What the real built page does while nothing happens, and again and again: in WebKit without a window (pagerig.py), a Store in a temporary folder, no model.
An icon is drawn once, the button for support comes to rest, and the dialog about memory follows the readings also when it was closed and opened again."""
import json, os, pathlib, re, runpy, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); os.chdir(HERE); STATE = json.loads(json.dumps(S.packet()))
# Reduce Motion is switched on in the Macs of GitHub, so what the page asks about it is answered here
p = Page(None, STATE, first="window.still_=false;{let real=matchMedia.bind(window);window.matchMedia_=q=>real(q).matches;window.matchMedia=q=>/reduced-motion/.test(q)?{matches:still_,media:q,addEventListener(){},removeEventListener(){}}:real(q)}window.active_=true;document.hasFocus=()=>active_;Object.defineProperty(document,'hidden',{get:()=>false})")

# ---- icons
p.js("window.old_=document.querySelector('#side svg');icons();1"); check('an icon that is drawn stays the same when others are drawn', p.js('!!old_&&old_.isConnected'))
check('a new one is drawn', p.js("(()=>{let b=btn(document.body,'plus','x',()=>{});icons();let ok=!!b.querySelector('svg.lucide-plus')&&!b.querySelector('i');b.remove();return ok})()"))
check('none is left out', not p.js("document.querySelectorAll('i[data-lucide]').length"), p.js("[...document.querySelectorAll('i[data-lucide]')].map(i=>i.dataset.lucide).join()"))

# ---- the button for support
# The looks ask for Reduce Motion themselves, and cannot be answered as above: where the Mac has it on, those rules are taken out for the part in which things move
p.js("""{let out=l=>{for(let i=l.cssRules.length-1;i>=0;i--){let r=l.cssRules[i];if(r.media&&/reduced-motion/.test(r.media.mediaText)){if(matchMedia_(r.media.mediaText))l.deleteRule(i)}else if(r.cssRules)out(r)}};for(let s of document.styleSheets)out(s)};1""")
RUNS = "[...document.querySelectorAll('.treat *')].map(e=>getComputedStyle(e)).filter(s=>s.animationName!=='none').map(s=>s.animationName+' '+s.animationIterationCount)"
for n, name in enumerate(('beer', 'cookie', 'coffee')):
    p.js('showTreat(%d);1' % n); runs = list(p.js(RUNS)); check('the %s moves, and comes to rest' % name, runs and not [r for r in runs if 'infinite' in r], runs)
p.js('active_=false;showTreat(0);1'); check('in a window without the keyboard it only changes', list(p.js(RUNS)) == [] and p.js("document.querySelector('.treat .beer').classList.contains('on')"), list(p.js(RUNS)))
timer = next(l for l in (HERE / 'studio.html').read_text().splitlines() if l.startswith('setInterval(') and 'showTreat' in l); body = timer[len('setInterval('):timer.rindex(',12000)')]
p.js('(%s)();1' % body); check('and does not take turns there', p.js('treatAt') == 0, p.js('treatAt')); p.js('active_=true;(%s)();1' % body); check('but does with it', p.js('treatAt') == 1, p.js('treatAt'))
p.js('still_=true;(%s)();1' % body); check('with Reduce Motion the first one stands still', p.js('treatAt') == 0 and list(p.js(RUNS)) == [], (p.js('treatAt'), list(p.js(RUNS)))); p.js('still_=false;1')

# ---- Memory for answers
NOW = "{model:'Made up',own:true,known:true,at:0,room:26e9,loaded:false,linked:false,smaller:null,steps:[{tokens:4096,gb:4,state:'fits'},{tokens:null,gb:6,state:'fits'}],now:{memory:%d,total:32*2**30,spare:8e9,at:Date.now()/1000}}"
def reading(gb): p.js('memNow=%s;memDraw();1' % (NOW % (gb * 2**30)))
WIDE = "[...modal.querySelectorAll('.membody *')].map(e=>parseFloat(e.style.width)).find(w=>w>0)"
p.js('memNow=%s;1' % (NOW % (8 * 2**30)))
for wait, name in ((0, 'opened once'), (1.6, 'opened again later'), (.3, 'opened again at once')):
    if wait: p.js('modal.close();1'); p.turn(wait)
    reading(8); p.js('memOpen();1'); p.turn(1.5); before = p.js(WIDE); reading(24); check('the memory dialog follows new readings: ' + name, before == 25 and p.js(WIDE) == 75, (before, p.js(WIDE)))
p.js('modal.close();1'); p.turn(1.2); check('closed, nothing is drawn for it any more', p.js("String(memDraw)") == '()=>{}', p.js("String(memDraw)")[:60])
S.db.close()
if wrong: sys.exit('%d FAILED: %s' % (len(wrong), wrong))
print('PASS the page at rest')
