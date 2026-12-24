"""A file of a chat that is being edited in the side panel: nothing leaves it without a question, and Quit knows of it. The real page in WebKit without a window
(pagerig.py), the real leave() of studio.py; the app is made up here."""
import ast, json, os, pathlib, runpy, sys, tempfile, types
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []; SRC = (HERE / 'studio.py').read_text()
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); os.chdir(HERE)
S.db.execute("insert into turns(id,room,slot,question,response,files) values(1,?,1,'Write it','Here','[\"Harbor-1.txt\"]')", (S.current,)); S.db.execute("insert into rooms(id,title,project,updated) values(9,'Another','',1)"); S.db.execute("insert into turns(id,room,slot,question,response,files) values(2,9,2,'More','Here','[\"Harbor-2.txt\"]')"); S.db.commit(); STATE = json.loads(json.dumps(S.packet()))
def app(page, x):
    if x['action'] == 'editText': page.say(dict(edit=dict(name=x['name'], text='Old text')))
    elif x['action'] in ('new', 'select', 'trash'): page.say(dict(S.manage(x) or S.packet(), route=None))
p = Page(app, STATE); MODAL = "modal.open?modal.innerText:''"; BOX = "document.querySelector('.fileedit')?.value"
def edit(text=' and mine'):
    p.js("modal.open&&modal.close();if(editingFile)editingFile.box.value=editingFile.text;1"); p.js("editingFile=null;post('select',{id:%d});1" % STATE['current']); p.turn(.3); p.js("loadFile('Harbor-1.txt');editFile({name:'Harbor-1.txt',text:'Old text'});1"); p.js("{let b=document.querySelector('.fileedit');b.value+=%s;b.dispatchEvent(new Event('input'))}1" % json.dumps(text)); p.turn(.1); p.heard.clear()
def press(label): p.js("[...modal.querySelectorAll('button')].find(b=>b.innerText.trim()===%s).click();1" % json.dumps(label)); p.turn(.3)
sent = lambda: [x['action'] for x in p.heard if x['action'] in ('new', 'select', 'trash')]
last = lambda: ([x['n'] for x in p.heard if x['action'] == 'edited'] or [None])[-1]
for name, how, action in (('New chat', 'newChat()', 'new'), ('another chat', "[...side.querySelectorAll('.room button')].find(b=>b.innerText.includes('Another')).click()", 'select'), ('the chat into the Trash', 'trash([current])', 'trash')):
    edit(); p.js('void %s;1' % how); p.turn(.3); check(name + ': asks first', 'Discard your changes?' in p.js(MODAL) and not sent() and p.js(BOX) == 'Old text and mine', (p.js(MODAL), sent(), p.js(BOX)))
    if 'Discard' not in p.js(MODAL): continue
    press('Cancel'); check(name + ': Cancel leaves everything as it was', not sent() and p.js(BOX) == 'Old text and mine', (sent(), p.js(BOX)))
    p.js('void %s;1' % how); p.turn(.3); press('Discard'); check(name + ': Discard goes on', sent() == [action] and p.js(BOX) is None and last() == 0, (sent(), p.js(BOX), last()))
edit(''); p.js('newChat();1'); p.turn(.3); check('nothing changed: no question', sent() == ['new'] and not p.js(MODAL), (sent(), p.js(MODAL)))
edit(); p.heard.clear(); p.js("{let b=document.querySelector('.fileedit');b.value='Old text';b.dispatchEvent(new Event('input'))}1"); p.turn(.1); check('the app hears that nothing is unsaved any more', last() == 0, last()); p.js("{let b=document.querySelector('.fileedit');b.value='New';b.dispatchEvent(new Event('input'))}1"); p.turn(.1); check('and that something is', last() == 1, last())
p.js("post('saveEdit',{name:'Harbor-1.txt',text:'New'});receive({savedEdit:'Harbor-1.txt'});1"); p.turn(.2); check('saved: nothing is unsaved', last() == 0, last())

# ---- Quit
said = []; dev = types.SimpleNamespace(terms={}, unsaved=0)
class Alert:
    alloc = init = classmethod(lambda c: c); setMessageText_ = addButtonWithTitle_ = classmethod(lambda c, s: None); setInformativeText_ = classmethod(lambda c, s: said.append(s)); runModal = classmethod(lambda c: 0)
env = dict(A=types.SimpleNamespace(NSAlert=Alert, NSAlertSecondButtonReturn=1), dev=dev, agent=types.SimpleNamespace(busy=lambda: False), leaving=False, unsaved={}, copying=set(), keeptyped=lambda: '', keepanswers=lambda again=True: None)
for n in ast.parse(SRC).body:
    if isinstance(n, ast.FunctionDef) and n.name == 'leave': exec(ast.get_source_segment(SRC, n), env)
check('Quit asks nothing when nothing is open', env['leave']() is True and not said); dev.edited = 1; check('Quit asks when a file is being edited in the side panel', env['leave']() is False and said and '1 file(s) have unsaved changes' in said[-1], said)
T.cleanup(); print('PASS a file that is being edited' if not wrong else '%d FAILED' % len(wrong)); sys.exit(bool(wrong))
