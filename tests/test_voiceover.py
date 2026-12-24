"""What VoiceOver is told: names and states that are otherwise only seen. The real page in WebKit without a window (pagerig.py); no model, the texts are made up here."""
import json, os, pathlib, runpy, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); S.db.execute("insert into turns(id,room,slot,question,response,files) values(1,?,1,'Why is there a tide?','The moon.','[]')", (S.current,)); S.db.execute("update rooms set title='Tides', fav=1 where id=?", (S.current,)); S.db.commit(); STATE = json.loads(json.dumps(S.packet())); os.chdir(HERE)
def app(page, x):
    if x['action'] == 'health' and x['op'] == 'status': page.say(dict(dev=dict(id=x['id'], ok=dict(version='1', engine='ready', busy=False, safe=False, nextsafe=True, last=0, waiting={}, events=[], checks=[], done=[], undo=None))))
    if x['action'] == 'dev' and 'id' in x: page.say(dict(dev=dict(id=x['id'], ok=dict(log=[['abc1234', 'Add the price list', 'Ada', '2 days ago']]) if x['op'] == 'log' else {})))
p = Page(app, STATE); p.until("!!document.querySelector('#t1 .assistant')", 'the chat')
attr = lambda where, name: p.js("document.querySelector(%s)?.getAttribute(%s)" % (json.dumps(where), json.dumps(name)))
check('who speaks in a turn', [attr('#t1 .bubble', 'aria-label'), attr('#t1 .assistant', 'aria-label'), attr('#t1 .bubble', 'role'), attr('#t1 .assistant', 'role')] == ['You', 'Answer', 'group', 'group'], p.js("document.querySelector('#t1').outerHTML.slice(0,400)"))
check('the open chat is the current one', attr('.room.active button', 'aria-current') == 'page', p.js("document.querySelector('.room.active')?.outerHTML.slice(0,300)"))
check('and a favourite says so', attr('.room.active button', 'aria-label') == 'Tides, favourite', attr('.room.active button', 'aria-label'))
MENU = "JSON.stringify([...document.querySelectorAll('#menu button')].map(b=>[b.getAttribute('role'),b.getAttribute('aria-checked'),b.innerText.trim()]))"
p.js("sortMenu({preventDefault(){},stopPropagation(){},clientX:50,clientY:50});1"); m = json.loads(p.js(MENU)); on = [x[2] for x in m if x[1] == 'true']
check('a menu of choices says which is chosen', on == ['Recent activity', 'All chats'] and all(x[0] == 'menuitemradio' and x[1] in ('true', 'false') for x in m), m); p.js('closeMenu();1')
p.js("reasoning();1"); got = json.loads(p.js("JSON.stringify([...modal.querySelectorAll('button[aria-pressed]')].map(b=>[b.innerText.trim(),b.getAttribute('aria-pressed')]))"))
check('a list of choices in a dialog too', got == [['Auto', 'true'], ['Quick', 'false'], ['Deep', 'false']], got); p.js('modal.close();1')
def pressed(): return json.loads(p.js("JSON.stringify(['agentbutton','chatbutton','termbutton'].map(i=>document.getElementById(i).getAttribute('aria-pressed')))"))
p.js("dev.on=true;dev.chat=true;dev.showTerm=false;agentUI.on=false;layout();1"); check('the buttons that switch a pane say whether it is shown', pressed() == ['false', 'true', 'false'], pressed())
p.js("dev.folder={name:'shop',path:'/made/up',shown:'shop',trusted:true};dev.list='files';dev.cache=new Map([['',{entries:[['a.txt',false,false]]}]]);dev.tabs=[{kind:'file',path:'a.txt',name:'a.txt',text:'1',saved:'1',box:document.createElement('div')}];dev.active=dev.tabs[0];drawTabs();drawSide();1")
check('the open file is the current one in the list and in the tabs', [attr('#devlist .leaf button', 'aria-current'), attr('#devtabs .tab button', 'aria-current')] == ['true', 'true'], p.js("document.getElementById('devlist').innerHTML.slice(0,300)+document.getElementById('devtabs').innerHTML.slice(0,300)"))
p.js("dev.tabs[0].text='2';changed(dev.tabs[0]);1"); check('a tab with changes that are not saved says so', attr('#devtabs .tab button', 'aria-label') == 'a.txt, unsaved changes', attr('#devtabs .tab button', 'aria-label'))
p.js("dev.list='git';dev.status={trusted:true,repo:true,branch:'main',upstream:'origin/main',ahead:2,behind:1,staged:[],changed:[],conflicts:[],inner:[]};drawSide();1")
p.until("!!document.querySelector('#devlist .leaf[data-commit]')", 'the history'); names = json.loads(p.js("JSON.stringify([...document.querySelectorAll('#devlist button')].map(b=>b.getAttribute('aria-label')))"))
for want in ('Branch main, switch branch', 'Pull, 1 commit', 'Push, 2 commits', 'Add the price list, abc1234, Ada, 2 days ago'): check('Git says ' + want, want in names, names)
# new words on a button are its new name
p.js("settings('Diagnostics');1"); SAFE = "[...modal.querySelectorAll('button')].find(b=>/safe mode$/i.test(b.innerText.trim()))"
p.until("%s?.innerText.trim()==='Leave safe mode'" % SAFE, 'the status')
check('the safe mode button is read as what it does now', p.js("%s.getAttribute('aria-label')" % SAFE) == 'Leave safe mode', p.js("%s.outerHTML.slice(-200)" % SAFE))
p.js("modal.close();let b=btn(document.body,'copy','Copy address',()=>{});b.id='copyAddress';receive({copied:1});1"); p.turn(.2)
check('so is a button that says it has copied', p.js("copyAddress.getAttribute('aria-label')") == 'Copied ✓', p.js("copyAddress.getAttribute('aria-label')")); check('and it is said aloud', 'Copied' in p.js('announce.textContent'), p.js('announce.textContent'))
T.cleanup()
if wrong: sys.exit('%d failed' % len(wrong))
print('PASS VoiceOver')
