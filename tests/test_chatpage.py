"""What the page does with files, waiting messages and saved passwords: a legal case takes one file at a time and names the rest, an editor belongs to its chat,
a waiting message for a cloud model leaves the message box when it is sent, a file in the Trash is marked on its message, and the form of a connection says when a
password has to be entered again. The real page in WebKit without a window (pagerig.py); the app is made up here."""
import json, os, pathlib, runpy, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); os.chdir(HERE); first = S.current
card = lambda n, name: dict(file=n, name=name, kind='text', label='Text', size=1, sha256='0' * 64)
S.db.execute("insert into turns(id,room,slot,question,response,files,attached) values(1,?,1,'Write it','Here','[\"Harbor-1.txt\",\"Harbor-8.txt\"]',?)", (first, json.dumps([card('Harbor-8.txt', 'kept.txt'), card('Harbor-9.txt', 'binned.txt')])))
S.db.execute("insert into rooms(id,title,project,updated) values(9,'Another','',1)"); S.db.execute("insert into turns(id,room,slot,question,response,files) values(2,9,2,'More','Here','[\"Harbor-2.txt\"]')")
S.db.execute("insert into rooms(id,title,project,updated) values(12,'Alder','Case: Alder',1)"); S.db.commit()
def packet(room): S.current = room; return dict(json.loads(json.dumps(S.packet())), route=None)
STATE = packet(first)
def app(page, x):
    if x['action'] == 'editText': page.say(dict(edit=dict(name=x['name'], text='Old text')))
p = Page(app, STATE); NOTICE = 'notice.innerText'
def go(room): p.say(packet(room)); p.turn(.3)
posted = lambda *a: [x for x in p.heard if x['action'] in a]
def clear(): p.heard.clear(); p.js('noticeKept.clear();noticeRest();1')

# ---- a file in the Trash
chips = p.js("[...thread.querySelectorAll('.sent button')].map(b=>b.title+' / '+b.querySelector('small').textContent).join(' ; ')")
check('a card whose file is in the Trash says so', chips == 'Open kept.txt / Text ; binned.txt, moved to the Trash / Moved to the Trash', chips)
clear(); p.js("[...thread.querySelectorAll('.sent button')][1].click();1"); p.turn(.2); check('pressing it says where the file is, and asks for no preview', 'moved to the Trash' in p.js(NOTICE) and not posted('preview'), (p.js(NOTICE), posted('preview')))

# ---- an editor and its chat
def edit(more=''):
    p.js("modal.open&&modal.close();editingFile=null;loadFile('Harbor-1.txt');editFile({name:'Harbor-1.txt',text:'Old text'});1")
    if more: p.js("{let b=document.querySelector('.fileedit');b.value+=%s;b.dispatchEvent(new Event('input'))}1" % json.dumps(more))
    p.turn(.1)
BOX = "document.querySelector('.fileedit')?.value??'closed'"
edit(); go(9); check('an unchanged editor closes when another chat is shown', p.js(BOX) == 'closed', p.js(BOX))
go(first); edit(' and mine'); go(9); check('a changed one is not thrown away', p.js(BOX) == 'Old text and mine', p.js(BOX))
p.js('editingFile=null;fileTold();previewNone();1'); go(first)

# ---- a legal case takes one file at a time
FILES = "addFiles([1,2,3].map(n=>new File(['x'],'e'+n+'.pdf')));1"
go(12); clear(); p.js(FILES); p.turn(.5)
check('of three files, one is read and the other two are named', [x['name'] for x in posted('drop')] == ['e1.pdf'] and 'Not added: e2.pdf, e3.pdf' in p.js(NOTICE), (posted('drop'), p.js(NOTICE)))
clear(); p.js('busy=true;' + FILES); p.turn(.5); p.js('busy=false;1')
check('while a file is being read, it is said that none was added', not posted('drop') and 'Nothing was added' in p.js(NOTICE) and 'e1.pdf, e2.pdf, e3.pdf' in p.js(NOTICE), (posted('drop'), p.js(NOTICE)))
go(first)

# ---- a waiting message and a cloud model
def question(**more): p.say(dict(cloudAsk=dict(mark='m', model='made-up', provider='Made up', parts=[], left=[], secrets=[]), **more)); p.turn(.4)
def yes(): p.js("[...modal.querySelectorAll('button')].find(b=>b.innerText.trim()==='Send to the cloud').click();1"); p.turn(.9)
p.js("setQueue({room:current,text:'hello',send:{}});1"); clear(); go(first); sent = posted('ask')
check('a waiting message is sent with the name of its chat', [(x['q'], x.get('room')) for x in sent] == [('hello', first)], sent)
question(keep='hello', retryRoom=first); check('at the question its text is back in the box', p.js('q.value') == 'hello', p.js('q.value'))
clear(); yes(); check('after the yes the box is empty', p.js('q.value') == '' and posted('cloudYes'), (p.js('q.value'), p.heard))
p.js("q.value='typed while waiting';q.oninput();1"); p.turn(.9); clear(); question(keep='hello', retryRoom=first); yes()
order = [(x['action'], x.get('text')) for x in posted('cloudYes', 'draft')]
check('other text that stands in the box stays, and is saved again after the yes', p.js('q.value') == 'typed while waiting' and order and order[0][0] == 'cloudYes' and order[-1] == ('draft', 'typed while waiting'), (p.js('q.value'), order))
p.js("q.value='';q.oninput();1")

# ---- a waiting message whose draft was emptied, and another chat
p.js("post('draft',{id:%d,text:''});all.find(r=>r[0]===%d)[10]='';setQueue({room:%d,text:'My waiting message',send:{}});1" % (first, first, first)); S.db.execute("update rooms set draft='' where id=?", (first,)); S.db.commit(); clear(); go(9)
kept = [(x['id'], x['text']) for x in posted('draft')]; check('a waiting message is kept in its chat, also when the box there was emptied', (first, 'My waiting message') in kept and 'was kept in its chat' in p.js(NOTICE) and p.js("all.find(r=>r[0]===%d)[10]" % first) == 'My waiting message' and not posted('ask'), (kept, p.js(NOTICE)))
S.db.execute("update rooms set draft='And more' where id=?", (first,)); S.db.commit(); go(9); p.js("setQueue({room:%d,text:'My waiting message',send:{}});1" % first); clear(); go(9)
check('what was typed there since stays below it', [(x['id'], x['text']) for x in posted('draft')] == [(first, 'My waiting message\n\nAnd more')], posted('draft')); S.db.execute("update rooms set draft='' where id=?", (first,)); S.db.commit(); go(first)

# ---- an answer that the disk had no room for: the row is the one that the app itself makes of it (history in release.py)
sys.path.insert(0, str(HERE / '.engineering/tests/stream')); import fakeworker, sqlite3
with tempfile.TemporaryDirectory() as t:
    os.chdir(t); b = fakeworker.Backend(HERE / 'release.py')
    def full(*a): raise sqlite3.OperationalError('database or disk is full')
    b.ns['putanswer'] = full; b.ask('Write a text file', fakeworker.FakeWorker([{'answer': 'Here', 'files': ['Harbor-1.txt']}])); b.work(); page = next(m for m in reversed(b.sent) if 'rows' in m); b.close(); os.chdir(HERE)
p.js("setQueue({room:%d,text:'Next one',send:{}});1" % page['current']); clear(); p.say(dict(page, route=None)); p.turn(.4)
got = p.js("[thread.querySelectorAll('.files .file').length,thread.querySelectorAll('.tools button').length>5,list.children.length,composerState(),queued===null].join()")
check('an answer that cannot be saved yet is shown whole, and the waiting message goes out', got == '1,true,1,EMPTY,true' and [x['q'] for x in posted('ask')] == ['Next one'], (got, posted('ask')))
p.js('setQueue(null);1')

# ---- going back in a temporary chat: what comes after the message is erased, so it is asked first
S.db.execute("insert into rooms(id,title,project,updated,temp) values(20,'Passing','',1,1)"); S.db.execute("insert into rooms(id,title,project,updated) values(21,'Lasting','',1)")
S.db.executemany("insert into turns(id,room,slot,question,response,files) values(?,?,?,?,'Here','[]')", [(r * 10 + n, r, r * 10 + n, 'Q%d' % n) for r in (20, 21) for n in range(3)]); S.db.commit()
ASKS = "modal.open&&modal.innerText.includes('every message after it is erased')"
def press(label, within='modal'): p.js("[...%s.querySelectorAll('button')].find(b=>(b.innerText.trim()||b.title||'').startsWith(%s)).click();1" % (within, json.dumps(label))); p.turn(.2)
def again(turn, what):
    clear(); p.js('modal.open&&modal.close();1'); row = "document.getElementById('t%d')" % turn
    if what == 'Try again': press('More actions', row); press('Try again: shorter', "document.getElementById('menu')")
    elif what == 'Edit':
        p.js("%s.querySelector('[title=\"Edit prompt\"]').click();1" % row); p.turn(.1); p.js("q.value='Changed';q.oninput();go.click();1"); p.turn(.2)
    else: p.js("%s.querySelector(%s).click();1" % (row, json.dumps('[data-retry]' if what == 'Regenerate' else '[title="Branch here"]'))); p.turn(.2)
for what, action in (('Regenerate', 'ask'), ('Try again', 'ask'), ('Edit', 'ask'), ('Branch here', 'branch')):
    go(20); again(200, what); asked = bool(p.js(ASKS)); first_ = len(posted(action)); bar = p.js("editBar.hidden?'':editBar.innerText")
    if asked: press('Cancel')
    calm = not posted(action); again(200, what) if what != 'Edit' else p.js('go.click();1'); p.turn(.2); press('Erase and continue') if p.js(ASKS) else None; p.turn(.2)
    check('temporary chat, %s on an earlier message: asked first, and done after the yes' % what, asked and not first_ and calm and len(posted(action)) == 1 and (what != 'Edit' or 'are erased' in bar and posted('ask')[0]['replace'] == 200 and posted('ask')[0]['q'] == 'Changed'), (asked, first_, calm, posted(action), bar))
    p.js('submitting=false;setEditing(0);1'); again(202, what); check('... on the newest message: not asked', not p.js(ASKS) and len(posted(action)) == 1, posted(action)); p.js('submitting=false;setEditing(0);1')
    go(21); again(210, what); check('... in an ordinary chat: not asked', not p.js(ASKS) and len(posted(action)) == 1, posted(action)); p.js('submitting=false;setEditing(0);chatComing=null;1')
go(20); p.js("hubRefresh=async()=>({installed:[{key:'m2',state:'READY',runtime:'bundled',repo:'a/Other',size:1}]});answerWith(200,'Q0','x');1"); p.turn(.3); clear(); press('Other'); asked = bool(p.js(ASKS)) and not posted('ask'); press('Erase and continue') if asked else None
check('and with another model', asked and [x['replace'] for x in posted('ask')] == [200], posted('ask')); p.js("modal.open&&modal.close();q.value='';1"); go(first)

# ---- a menu that a double click opened: the second press can take the keyboard out of it
ESC = "(document.activeElement||document.body).dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true,cancelable:true}));1"
MORE = "document.querySelector('#rooms [title^=\"Options for\"]')"
p.js("window.twice=()=>{let b=%s,r=b.getBoundingClientRect();for(let n=0;n<2;n++){b.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}));b.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,detail:n+1,clientX:r.x+5,clientY:r.y+5}))}};1" % MORE)
for name, away in (('with the keyboard in it', ''), ('with the keyboard outside it', 'document.activeElement.blur();')):
    p.js('document.activeElement.blur();twice();%s1' % away); p.turn(.1); had = p.js("document.querySelectorAll('#menu').length"); p.js(ESC); p.turn(.1)
    check('Escape closes a menu opened by a double click, ' + name, had == 1 and p.js("!document.getElementById('menu')") and p.js('document.activeElement===' + MORE), (had, p.js('document.activeElement.outerHTML.slice(0,80)')))
p.js("confirmBox('A title','A text','Yes',()=>{});menu(new MouseEvent('click'),[['file','One',()=>{}]]);document.activeElement.blur();1"); p.js(ESC); p.turn(.1); check('in a dialog, Escape closes the menu and then the dialog', p.js("!document.getElementById('menu')&&modal.open")); p.js('modal.close();1')

# ---- one way into the 3D workspace on the start screen
S.db.execute("insert into rooms(id,title,project,updated) values(30,'Empty','',1)"); S.db.commit(); go(30)
DOORS = "JSON.stringify([...document.querySelectorAll('main button')].filter(b=>/3D workspace/.test(b.innerText)&&b.checkVisibility()).map(b=>{let r=b.getBoundingClientRect(),on=y=>b.contains(document.elementFromPoint(r.x+r.width/2,y));return on(r.top+3)&&on(r.bottom-3)&&b.scrollWidth<=b.clientWidth&&r.right<=innerWidth}))"
staged = [dict(id='a', name='brief.txt', kind='text', label='Text', file='x.txt'), dict(id='b', name='costs.csv', kind='table', label='Table', file='y.csv')]
for size in ((1100, 760), (900, 600), (760, 540)):
    p.view.setFrameSize_(size); go(30); p.turn(.3); check('an empty chat has one, whole, at %d' % size[0], json.loads(p.js(DOORS)) == [True], p.js(DOORS))
    p.say(dict(packet(30), staged=staged)); p.turn(.4); check('and with files too', json.loads(p.js(DOORS)) == [True], p.js(DOORS))
p.view.setFrameSize_((1100, 760)); go(30)

# ---- the chat under the open 3D workspace
p.js('sceneUI.open();1'); p.until("!scene.hidden&&!!document.querySelector('.sc-root')", 'the 3D workspace', 20); p.turn(.3); OUT = "document.querySelector('main').inert&&side.inert&&right.inert&&codepane.inert"
for size in ((720, 540), (1300, 800), (1100, 760)): p.view.setFrameSize_(size); p.turn(.3); check('it stays out of reach when the window becomes %d wide' % size[0], p.js(OUT), p.js("[document.querySelector('main').inert,side.inert,right.inert,codepane.inert].join()"))
clear(); LEFT = "[side.hidden,prefs.left,drawer].join()"; was = p.js(LEFT)
for where in ("scene.querySelector('.sc-root button')", 'document.body'):
    for key in 'nNfb':   # not taken, the key would go on to the menu bar
        taken = p.js("!%s.dispatchEvent(new KeyboardEvent('keydown',{key:%s,metaKey:true,shiftKey:%s,bubbles:true,cancelable:true}))" % (where, json.dumps(key), 'true' if key == 'N' else 'false')); p.turn(.1)
        check('Command %s does nothing, from %s' % (key, 'the workspace' if 'scene' in where else 'the page'), taken and not posted('new', 'find') and not p.js('modal.open') and p.js(LEFT) == was and p.js('!scene.hidden'), (taken, p.heard, p.js(LEFT)))
p.js("right.hidden=false;document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true,cancelable:true}));1"); p.turn(.1); check('Escape leaves the chat as it is', p.js('!right.hidden&&!scene.hidden')); p.js('right.hidden=true;1')
p.js("scene.querySelector('[aria-label=\"Close the 3D workspace\"],[title=\"Close the 3D workspace\"]').click();1"); p.until('scene.hidden', 'the chat again'); p.turn(.6)
check('after it is closed the chat is free and has its keys', p.js("!document.querySelector('main').inert") and p.js("!document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'n',metaKey:true,bubbles:true,cancelable:true}))") and (p.turn(.2) or posted('new')), p.heard); go(first)

# ---- the form of a connection
def hints(r, field, value):
    return p.js("""(()=>{linkForm(%s);let c=[...modal.querySelectorAll('input')].find(i=>i.value===%s),b=[...modal.querySelectorAll('input[type=password]')][0],was=b.placeholder
c.value=%s;c.dispatchEvent(new Event('input'));let now=b.placeholder;c.value=%s;c.dispatchEvent(new Event('input'));let again=b.placeholder;modal.close();return [was,now,again]})()""" % (json.dumps(r), json.dumps(field), json.dumps(value), json.dumps(field)))
for kind, field, value, secrets, word in (('web', 'https://one.example/mcp', 'https://two.example/mcp', ['TOKEN'], 'address'), ('program', '/bin/cat -u', '/bin/cat -u -v', ['API_KEY'], 'command')):
    was, now, again = hints(dict(id=1, name='n', kind=kind, command=field, secrets=secrets, saved=secrets, net=False, folder='No', sets='', plugin=''), field, value)
    check('%s: the form says that the password is kept only while the %s stays' % (kind, word), 'Leave empty to keep it' in was and word + ' changed' in now and 'enter' in now and again == was, (was, now, again))

T.cleanup()
print('%s files, waiting messages and passwords on the page: %d failed' % ('FAIL' if wrong else 'PASS', len(wrong))); sys.exit(bool(wrong))
