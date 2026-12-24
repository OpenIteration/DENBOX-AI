"""Without a mouse and without seeing the page: where the keyboard is after a choice, and what a screen reader is told. The real page in WebKit without a window (pagerig.py);
the app is made up here. What the page hands to VoiceOver is looked at; nobody listened to VoiceOver itself."""
import copy, json, os, pathlib, runpy, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); os.chdir(HERE); room = S.current
S.db.execute("insert into turns(id,room,slot,question,response,files) values(1,?,1,'Hello','Hi','[]')", (room,)); S.db.execute("insert into rooms(id,title,project,updated) values(9,'Letter to the landlord','',1)"); S.db.commit(); STATE = json.loads(json.dumps(S.packet()))
def state(answer='Hi', **k): s = copy.deepcopy(STATE); s['rows'][0][2] = answer; s.update(k); return s
def app(page, x):
    if x['action'] == 'update': s = state(); next(r for r in s['rooms'] if r[0] == x['id'])[3] = int(bool(x['value'])); page.say(s)
p = Page(app, STATE); WHERE = "(a=>a.getAttribute('aria-label')||a.title||a.innerText||a.tagName)(document.activeElement)"; heard = []
p.js("new MutationObserver(()=>{if(announce.textContent)(window.told??=[]).push(announce.textContent)}).observe(announce,{childList:true,subtree:true,characterData:true});1")
def told(): p.turn(.15); t = p.js("JSON.stringify(window.told||[])"); p.js('window.told=[];1'); return json.loads(t)
def key(k): p.js("document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{key:%s,bubbles:true,cancelable:true}));1" % json.dumps(k)); p.turn(.1)

# ---- a notice while a dialog is open
def notices():
    p.js("settings('General');1"); p.turn(.2); p.js("message('Fill in the name, the task and the time');1"); p.turn(.2)
    check('a notice while a dialog is open is above it', p.js("(r=>notice.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2)))(notice.getBoundingClientRect())"), p.js("notice.parentNode.tagName")); check('and is part of the dialog for VoiceOver', p.js("modal.contains(notice)&&modal.contains(announce)")); check('it is told', 'Fill in the name, the task and the time' in told())
    p.js("message('The export failed. No file was written.');1"); p.turn(.2); p.js("settings('Memory');1"); p.turn(.3); check('it stays when the page of the dialog changes', p.js("!notice.hidden&&modal.contains(notice)&&notice.innerText.includes('export failed')"), p.js('notice.outerHTML')); check('and can be closed there', p.js("(b=>{b.click();return notice.hidden})([...notice.querySelectorAll('button')].find(b=>b.textContent==='OK'))"))
    p.js("message('The export failed. No file was written.');modal.close();1"); p.turn(.3); check('after the dialog it is still there, on the page', p.js("!notice.hidden&&notice.parentNode===document.body&&announce.parentNode===document.body")); p.js("settings('General');1"); p.turn(.2); check('an older one does not cover the next dialog', p.js('notice.hidden')); p.js("modal.close();1"); p.turn(.2); check('and is back afterwards', p.js('!notice.hidden')); p.js("noticeKept.clear();noticeRest();1"); told()
notices()

# ---- where the keyboard is
p.js("settings('General');[...modal.querySelectorAll('.pages button')].find(b=>b.innerText.includes('Privacy')).focus();1"); p.js("document.activeElement.click();1"); p.turn(.2); check('a chosen page of Preferences keeps the keyboard', 'Privacy' in p.js(WHERE) and p.js("document.activeElement.closest('.pages')!==null"), p.js(WHERE)); p.js("modal.close();1"); p.turn(.2)
ROW = "[...side.querySelectorAll('.room button')].find(b=>(b.getAttribute('aria-label')||b.title||'').includes('Options for Letter'))"
p.js(ROW + ".focus();1"); p.js(ROW + ".click();1"); p.turn(.1); check('(the menu is open)', p.js("!!document.getElementById('menu')")); p.js("[...document.querySelectorAll('#menu button')].find(b=>b.innerText.trim()==='Pin').click();1"); p.turn(.4); check('after Pin the keyboard is on the options of the same chat', p.js(WHERE) == 'Options for Letter to the landlord', p.js(WHERE))
p.js(ROW + ".click();1"); p.turn(.1); key('Tab'); check('Tab closes a menu and goes back to its button', p.js("!document.getElementById('menu')") and 'Options for Letter' in p.js(WHERE), p.js(WHERE))
p.js("palette();1"); p.turn(.1); p.js("{let i=modal.querySelector('input');i.value='Preferences';i.dispatchEvent(new Event('input'))}1"); p.turn(.1); p.js("[...modal.querySelectorAll('button')].find(b=>b.innerText.trim().startsWith('Preferences')).click();1"); p.turn(.4); check('Preferences opened from Commands has its full width', p.js("modal.open&&modal.classList.contains('wide')"), p.js('modal.className')); p.js("modal.close();1"); p.turn(.2); p.js("confirmBox('Delete permanently?','x','Delete',()=>{});1"); check('a small question is not wide', not p.js("modal.classList.contains('wide')")); check('a dialog has its title as its name', p.js("modal.getAttribute('aria-label')") == 'Delete permanently?', p.js("modal.getAttribute('aria-label')")); p.js("modal.close();1"); p.turn(.2)

# ---- what is told
told(); p.say(state(None)); p.turn(.2); told(); p.say(state('Done')); t = told(); check('the end of an answer is told', any('finished' in x for x in t), t); p.say(state('Done', current=9, rows=[])); p.turn(.1); t = told(); check('not for another chat', not any('finished' in x for x in t), t); p.say(state('Done')); p.turn(.1); told()
p.type('x' * 12001); p.enter(); t = told(); check('Return with a message that is too long says why', any('12,000' in x for x in t) and not any(x['action'] == 'ask' for x in p.heard), t); p.js("q.value='';q.oninput();1")
p.js("preparing.push({token:'d1',name:'secret.pdf',room:current});drawAttach();1"); p.say(dict(prepareFailed=['d1'], error='It needs a password.')); t = told(); check('a file that failed is told, with its name', any('secret.pdf' in x and 'password' in x for x in t), t); p.type('Read it'); p.enter(); t = told(); check('and Return says why nothing is sent', t and not any(x['action'] == 'ask' for x in p.heard), t)
T.cleanup(); print('PASS keyboard and screen reader' if not wrong else '%d FAILED' % len(wrong)); sys.exit(bool(wrong))
