"""The movements of the page (flow.js) and the story of a project in the real built page, in WebKit without a window (pagerig.py), with the real linked.py and a real Store in a temporary folder.
Movements may be broken off at any moment, leave nothing behind, keep the keyboard where it belongs, and with Reduce motion there are none. The story changes nothing."""
import hashlib, json, os, pathlib, runpy, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); os.chdir(HERE); room = S.current
L = runpy.run_path('linked.py'); STATE = json.loads(json.dumps(S.packet()))
read = lambda n: (HERE / 'tests' / 'linked' / 'a' / n).read_text(); CARDS = [dict(id='c%d' % k, name=n, file=n, kind='text', label='Text') for k, n in enumerate(('brief.txt', 'costs.csv'))]
sent = []
def app(page, x):
    if x['action'] != 'linked': return
    sent.append(x); op = x['op']
    if op == 'start':
        request, ids = L['request_of'](x['data']); job = L['begin']([dict(name=c['name'], ext=pathlib.Path(c['name']).suffix, text=read(c['name']), sha256=hashlib.sha256(read(c['name']).encode()).hexdigest()) for c in CARDS if c['id'] in ids], request)
        page.say({'staged': []})
        for v in L['finish'](S.db, room, job, {}): page.say(v)
    elif op != 'stop':
        for v in L['handle'](S.db, room, op, x.get('data'), x.get('base'), x.get('id')): page.say(v)
p = Page(app, STATE)
# A page without a window counts as hidden and gets no frames. unseen_ says which of the two it is here, and the frames come from a channel of messages, since timers of a hidden page run once a second.
p.js("window.unseen_=false;Object.defineProperty(document,'hidden',{get:()=>unseen_});window.asked=0;{let q=new Map,n=0,due=0,on=false,c=new MessageChannel,pump=()=>{if(performance.now()<due)return c.port2.postMessage(0);on=false;let l=[...q.values()];q.clear();for(let f of l)f(performance.now())};c.port1.onmessage=pump;window.requestAnimationFrame=f=>{asked++;q.set(++n,f);if(!on){on=true;due=performance.now()+16;c.port2.postMessage(0)}return n};window.cancelAnimationFrame=i=>q.delete(i)}1")
p.js("window.faults=[];addEventListener('error',e=>faults.push(e.message));addEventListener('unhandledrejection',e=>faults.push(String(e.reason)));1")
def click(sel, wait=.15): p.js("{let b=document.querySelector(%s);b.focus();b.click()}1" % json.dumps(sel)); p.turn(wait)
def press(k, wait=.15): click('#linked [data-k="%s"]' % k, wait)
def key(name): p.js("(document.activeElement||document.body).dispatchEvent(new KeyboardEvent('keydown',{key:%s,bubbles:true,cancelable:true}));1" % json.dumps(name))
def kept(): return '\n'.join(S.db.iterdump())
LEFT = "[...document.body.children].filter(e=>(e.className||'').startsWith?.('fl-')&&e.childElementCount).map(e=>e.id+' '+e.className+' '+e.innerHTML.slice(0,200)).join()"
def state(): return p.js("JSON.stringify([linked.hidden,linked.querySelector('[role=tab][aria-selected=true]')?.innerText,document.activeElement?.dataset.k||document.activeElement?.id,document.querySelector('main').inert,linked.inert,linked.querySelector('.lbody')?.scrollTop])")
def change(role, value):
    v = L['view'](S.db, room, S.db.execute('select id from linked').fetchone()[0]); f = next(x['id'] for x in v['fields'] if x['role'] == role)
    p.js("{let i=document.querySelector('#linked [data-k=\"fact%s\"]');i.value=%s;i.dispatchEvent(new Event('input'))}1" % (f, json.dumps(value))); press('review', .3); press('apply', .3)

# ---- broken off at any moment
p.say({'staged': CARDS}); p.turn(.1); p.type('Make an invitation and a budget'); click('#linkedmake', .05)
p.until('!linked.hidden', 'the project'); check('the keyboard is in the project at once', p.js('linked.contains(document.activeElement)'))
for k in ('tabBudget', 'tabSlides', 'tabInvitation', 'tabBudget'): press(k, .03)
check('tabs pressed one after another end at the last one', p.js("linked.querySelector('.lbody').dataset.tab") == 'Budget' and p.js("linked.querySelectorAll('.lbody:not([inert])').length") == 1, p.js("[...linked.querySelectorAll('.lbody')].map(b=>b.className+b.dataset.tab+b.inert).join()"))
press('close', .02); check('closed while it still moves: the chat can be used at once', p.js("!document.querySelector('main').inert"))
click('#linkedopen', .03); check('and opened again on its way out', p.js("!linked.hidden&&!linked.inert")); p.turn(.7)
check('nothing of a movement is left behind', p.js(LEFT) == '', p.js(LEFT)); check('and the page stays open', p.js("!linked.hidden&&linked.querySelector('.lbody').getBoundingClientRect().width>300"))

# ---- a machine that gives no frames at all: what was closed is closed in its time, and nothing stays half open
p.js("window.kept_=window.requestAnimationFrame;window.requestAnimationFrame=()=>1;1"); press('close', 0); p.until('linked.hidden&&!linked.children.length', 'the end of the way out', 2); check('without a single frame it still closes', p.js("!linked.children.length&&!document.querySelector('main').inert"))
click('#linkedopen', 0); p.until("!linked.className&&!linked.style.clipPath", 'the end of the way in', 3); check('and opens', p.js("!linked.hidden&&!linked.inert")); p.js("window.requestAnimationFrame=kept_;1"); press('tabSlides', .8); press('tabBudget', .8); check('and moves again with the next frames', p.js(LEFT) == '')

# ---- the versions
press('tabInvitation'); change('count', '20'); change('count', '24'); p.turn(.8); rev = kept(); sent.clear()
press('tabHistory', .1); p.until("!!linked.querySelector('.fl-versions')", 'the versions'); names = p.js("linked.querySelector('.fl-versions').innerText")
check('every version is there with its name', all(n in names for n in ('First version', 'Guests 20', 'Guests 24')), names); check('looking at them keeps nothing', kept() == rev and {x['op'] for x in sent} <= {'checkpoints', 'versions'}, sent)

# ---- the story
press('tabBudget'); p.turn(.5); p.js("linked.querySelector('[data-k=story]').focus();1"); before, faults = state(), p.js('faults.join()'); sent.clear()
press('story', .05); check('the story opens and holds the keyboard', p.js("!story.hidden&&story.contains(document.activeElement)&&linked.inert"), state())
p.until("!!story.querySelector('.sc-told')", 'the story', 30); p.until("+story.querySelector('[data-k=storytime]').value>.1", 'time that goes on', 20)
click('#story [data-k=storyplay]', .1); p.until("story.querySelector('[data-k=storyplay]').getAttribute('aria-label')==='Play'", 'Pause'); p.js('asked=0;1'); end = 0
while p.js('asked') and end < 40: end += 1; p.js('asked=0;1'); p.turn(.2)   # it slows down and does not stop with a jerk
p.turn(.5); at = p.js("+story.querySelector('[data-k=storytime]').value"); p.turn(.5); check('Pause holds it', p.js("+story.querySelector('[data-k=storytime]').value") == at)
p.js('asked=0;1'); p.turn(.6); n = p.js('asked'); check('a story that is paused asks for no picture', n == 0, n)
click('#story [data-k=storyplay]', .3); p.js("unseen_=true;document.dispatchEvent(new Event('visibilitychange'));1"); p.turn(.2); p.js('asked=0;1'); p.turn(.5); n = p.js('asked'); check('nor does one that nobody can see', n == 0, n); p.js("unseen_=false;document.dispatchEvent(new Event('visibilitychange'));1"); p.turn(.1)
told = []
for t, words in ((12, 'One value changes'), (6, 'The sheet opens'), (16, 'Earlier versions line up'), (1, 'Two files arrive')):
    p.js("{let r=story.querySelector('[data-k=storytime]');r.value=%s;r.dispatchEvent(new Event('input',{bubbles:true}))}1" % t); p.until("story.querySelector('h2').innerText.trim()===%s" % json.dumps(words), 'the words at %s s: %s' % (t, words), 20); told.append(words)
check('time is dragged both ways, and the words follow', len(told) == 4)
key('Escape'); p.turn(.6); check('Escape leads back to exactly where it was', p.js('story.hidden') and state() == before, (before, state()))
check('the story changed and asked for nothing but the versions', kept() == rev and {x['op'] for x in sent} <= {'versions'}, sent); check('no fault', p.js('faults.join()') == faults, p.js('faults.join()'))
press('story', .02); key('Escape'); p.turn(1.5); check('left while it is still being laid out', p.js('story.hidden&&!story.children.length') and state() == before, state())

# ---- Reduce motion, and Battery saver
p.js("prefs.motion='Reduced';applyPrefs();1"); check('the setting in the app counts', p.js('flow.quiet()')); press('tabSlides', .02); check('then nothing glides', p.js("document.getAnimations().filter(a=>a.playState==='running'&&linked.contains(a.effect.target)&&a.effect.getKeyframes().some(k=>k.transform&&k.transform!=='none')).length") == 0 and p.js(LEFT) == '')
press('story', .1); p.until("!!story.querySelector('.sc-told')", 'the still story', 30); at = p.js("+story.querySelector('[data-k=storytime]').value"); p.turn(.6); check('and the story shows one still picture after another', p.js("+story.querySelector('[data-k=storytime]').value") == at)
click('#story [data-k=storynext]', .1); check('Next is there at once', p.js("+story.querySelector('[data-k=storytime]').value") > at); click('#story [data-k=storyskip]', .3); check('Skip closes it', p.js('story.hidden'))
p.js("prefs.motion='System';prefs.power='Battery saver';applyPrefs();1"); check('Battery saver takes the light movements', p.js("document.body.classList.contains('fl-lite')")); p.js("prefs.power='Balanced';applyPrefs();1"); check('and gives the others back', p.js("!document.body.classList.contains('fl-lite')"))
check('nothing was changed in the end', kept() == rev)
print('%d wrong' % len(wrong) if wrong else 'the movements and the story: all fine'); T.cleanup(); sys.exit(bool(wrong))
