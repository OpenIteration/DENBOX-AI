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

dev.edited = 0; env['far'] = dict(Browse=1, Computer=1)
for mode, word in (('Edit', 'coding agent'), ('Work', 'continue it afterwards'), ('Browse', 'on the web')):
    env['agent'] = types.SimpleNamespace(busy=lambda: True, run=dict(mode=mode)); said.clear(); env['leave'](); check('Quit names a task of ' + mode + ' as what it is', word in said[-1] and ('coding agent' in said[-1]) == (mode == 'Edit'), said)

# ---- a save that the disk does not take leaves no message behind that would wait for an answer for ever
import sqlite3, traceback, uuid
branch = next(n for n in ast.walk(ast.parse(SRC)) if isinstance(n, ast.If) and ast.unparse(n.test) == "action == 'saveEdit'")
save = ast.parse('def save(x):\n pass'); save.body[0].body = branch.body; D = tempfile.TemporaryDirectory(); os.chdir(D.name); os.mkdir('artifacts'); pathlib.Path('artifacts/Harbor-1.txt').write_text('Old text')
told = []; count = lambda: (S.db.execute('select count(*) from turns').fetchone()[0], sorted(os.listdir('artifacts')))
class Full:
    def __getattr__(self, n): return getattr(S.db, n)
    def execute(self, sql, *a):
        if sql.startswith('update turns set response'): raise sqlite3.OperationalError('database or disk is full')
        return S.db.execute(sql, *a)
def no_room(path, *a, **k):
    open(path, 'x').close(); raise OSError(28, 'No space left on device')
env = dict(db=S.db, store=S, artifact=lambda n: pathlib.Path('artifacts') / n, idle=lambda: True, send=told.append, history=lambda: None, os=os, json=json, pathlib=pathlib, sqlite3=sqlite3, traceback=traceback, uuid=uuid)
exec(compile(save, 'studio.py', 'exec'), env); was = count()
S.current = 1   # the chat that shows Harbor-1.txt; the pages above have opened others since
for name, broken in (('the file', dict(open=no_room)), ('the history', dict(db=Full()))):
    env.update(broken); told.clear()
    try: env['save'](dict(name='Harbor-1.txt', text='New text'))
    except Exception as e: told.append(dict(crash=repr(e)))
    env.pop('open', None); env['db'] = S.db
    check('a full disk under ' + name + ': said, and nothing is left behind', count() == was and 'Not saved' in str(told), (count(), was, told))
told.clear(); env['save'](dict(name='Harbor-1.txt', text='New text')); check('with room it is saved as before', any('savedEdit' in v for v in told) and count()[0] == was[0] + 1 and len(count()[1]) == 2 and pathlib.Path('artifacts', told[-1]['savedEdit']).read_text() == 'New text', (told, count()))
S.current = 9; told.clear(); was = count(); env['save'](dict(name='Harbor-1.txt', text='Words of chat 1')); check('a file of another chat is not saved into the open one', count() == was and 'another chat' in str(told) and S.db.execute('select count(*) from turns where room=9').fetchone()[0] == 1, (count(), told))
os.chdir(HERE); D.cleanup()

# ---- a send that fails puts back only words that were typed: after "Regenerate" the next send must not replace the old message
hears = next(f for n in ast.parse(SRC).body if isinstance(n, ast.ClassDef) and n.name == 'Controller' for f in n.body if isinstance(f, ast.FunctionDef) and f.name == 'userContentController_didReceiveScriptMessage_')
def fails(x): raise OSError(28, 'No space left on device')
env = dict(json=json, traceback=types.SimpleNamespace(print_exc=lambda: None), db=types.SimpleNamespace(rollback=lambda: None), store=types.SimpleNamespace(diskfull=lambda e: True, damaged=lambda e: False, FULL='The disk is full.', current=1), talk=None, send=told.append)
exec(ast.get_source_segment(SRC, hears), env)
def send_(x):
    told.clear(); env[hears.name](types.SimpleNamespace(act=fails), None, types.SimpleNamespace(frameInfo=lambda: types.SimpleNamespace(isMainFrame=lambda: True), body=lambda: json.dumps(dict(x, action='ask')))); return told[-1]
for name, x, back in (('a typed message', dict(q='Hi'), True), ('an edited message', dict(q='Hi', replace=1, edit=True), True), ('Regenerate', dict(q='Hi', replace=1), False), ('a button', dict(q='Hi', made=True), False)):
    v = send_(x); check('send failed, ' + name, ('keep' in v) == back and ('retryEdit' in v) == back and ('still in the box' in v['notice']) == back, v)
T.cleanup(); print('PASS a file that is being edited' if not wrong else '%d FAILED' % len(wrong)); sys.exit(bool(wrong))
