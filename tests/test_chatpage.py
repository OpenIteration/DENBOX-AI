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

# ---- the form of a connection
def hints(r, field, value):
    return p.js("""(()=>{linkForm(%s);let c=[...modal.querySelectorAll('input')].find(i=>i.value===%s),b=[...modal.querySelectorAll('input[type=password]')][0],was=b.placeholder
c.value=%s;c.dispatchEvent(new Event('input'));let now=b.placeholder;c.value=%s;c.dispatchEvent(new Event('input'));let again=b.placeholder;modal.close();return [was,now,again]})()""" % (json.dumps(r), json.dumps(field), json.dumps(value), json.dumps(field)))
for kind, field, value, secrets, word in (('web', 'https://one.example/mcp', 'https://two.example/mcp', ['TOKEN'], 'address'), ('program', '/bin/cat -u', '/bin/cat -u -v', ['API_KEY'], 'command')):
    was, now, again = hints(dict(id=1, name='n', kind=kind, command=field, secrets=secrets, saved=secrets, net=False, folder='No', sets='', plugin=''), field, value)
    check('%s: the form says that the password is kept only while the %s stays' % (kind, word), 'Leave empty to keep it' in was and word + ' changed' in now and 'enter' in now and again == was, (was, now, again))

T.cleanup()
print('%s files, waiting messages and passwords on the page: %d failed' % ('FAIL' if wrong else 'PASS', len(wrong))); sys.exit(bool(wrong))
