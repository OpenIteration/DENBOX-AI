"""The documents of a legal case, from the button below the message box to the store: say what a document is, and take one out. The real page in WebKit without a
window (pagerig.py), the real functions of the app and the real stores; only the Trash is made up. Made-up papers, no network, no model."""
import ast, json, os, pathlib, runpy, sys, tempfile, types
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; SRC = (HERE / 'studio.py').read_text(); wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name)
for f in HERE.glob('*.py'): pathlib.Path(f.name).symlink_to(f)
store = runpy.run_path('store.py')['Store'](); sys.path.insert(0, T.name); cases = types.SimpleNamespace(**runpy.run_path('casestore.py')); ingest = runpy.run_path('caseingest.py')['ingest']; trashed, sent = [], []
class Problem(Exception): pass
def trash(path):
    if path.is_dir(): trashed.append((path.name, sorted(f.name for f in path.rglob('*') if f.is_file()))); path.rename('trashed-' + path.name); return
    trashed.append((path.name, path.read_text())); path.unlink()
env = dict(db=store.db, store=store, job=None, os=os, runpy=runpy, Problem=Problem, trash=trash, send=lambda v: page.say(dict(json.loads(json.dumps(v)), route=None)), know=types.SimpleNamespace(Refused=Problem))
for n in ast.parse(SRC).body:
    if isinstance(n, ast.FunctionDef) and n.name in ('caseenv', 'casedocs', 'wholecase', 'knowledge'): exec(ast.get_source_segment(SRC, n), env)

usual = store.current; store.manage(dict(action='new', project='Case: Kestrel')); room = store.current; assert room != usual
def turn(q, a): store.db.execute("insert into turns(question,response,files,room,slot,active) values(?,?,'[]',?,(select coalesce(max(slot),0)+1 from turns),1)", (q, a, room)); store.db.commit()
def add(name, text): pathlib.Path(name).write_text(text); turn('Read ' + name, ingest('Kestrel', name, name) + '\n\nLocal extract · %s\n%s' % (name, text))
add('Mira.txt', 'DECLARATION OF MIRA KESTREL\n\nThree men attacked me on 14 March 2023.\n'); add('Pastor.txt', 'Dear officer, says Jorvan Quillfeather, I know her.\n'); turn('Who writes?', 'The pastor, Jorvan Quillfeather [D2 p.1 ¶1].')
def kinds():
    db = cases.connect()
    try: return {d['label']: d['category'] for d in cases.documents(db, cases.case_id(db, 'Kestrel'))}
    finally: db.close()

def app(p, x):
    if x['action'] == 'knowledge':
        try: r = dict(ok=env['knowledge'](x))
        except Problem as e: r = dict(error=str(e))
        p.say(dict(dev=dict(json.loads(json.dumps(r)), id=x['id'])))
    elif x['action'] in ('select', 'new', 'pref', 'draft') and (r := store.manage(x)): p.say(dict(json.loads(json.dumps(r)), route=None))
page = Page(app, json.loads(json.dumps(store.packet())))
BOX, CLICK = "modal.open?modal.innerText:''", "[...modal.querySelectorAll('button')].find(b=>b.textContent==='%s'%s).click();1"
assert set(kinds().values()).isdisjoint({'Applicant declaration'}), kinds()
page.until("!knowButton.hidden", 'the button'); check('in a case the button below the message box is called Documents, and is no switch', page.js("knowButton.innerText.trim()+'|'+knowButton.hasAttribute('aria-pressed')") == 'Documents|false', page.js('knowButton.outerHTML'))
page.js('knowButton.click();1'); page.until("modal.open&&/Documents of this case/.test(modal.innerText)", 'the list'); s = page.js(BOX)
check('the list shows every document with its number and name, and says that the kind is a guess', 'D1 · Mira.txt' in s and 'D2 · Pastor.txt' in s and 'only guessed' in s, s)
check('the present kind is chosen, and each field has a name for VoiceOver', page.js("[...modal.querySelectorAll('select')].map(s=>s.getAttribute('aria-label')+': '+s.value).join('|')") == '|'.join('What %s is: %s' % v for v in kinds().items()), kinds())
page.js("(s=>{s.value='Applicant declaration';s.dispatchEvent(new Event('change'))})(modal.querySelector('select'));1"); page.until("/Changed\\./.test(modal.innerText)", 'the change'); check('a chosen kind is stored', kinds()['D1'] == 'Applicant declaration', kinds())
check('and the list shows it', page.js("modal.querySelector('select').value") == 'Applicant declaration')

env['job'] = 1; page.js("(s=>{s.value='Police report';s.dispatchEvent(new Event('change'))})(modal.querySelectorAll('select')[1]);1"); page.until("!notice.hidden", 'the refusal'); check('nothing changes while an answer is written, and the reason is said', 'Nothing was changed' in page.js('notice.innerText') and kinds()['D2'] != 'Police report', page.js('notice.innerText'))
page.until("modal.open&&modal.querySelectorAll('select')[1]?.value!=='Police report'", 'the stored kind'); check('the list shows again what is stored', page.js("modal.querySelectorAll('select')[1].value") == kinds()['D2']); env['job'] = None
page.js("modal.close();knowButton.click();1"); page.until("modal.open&&/D2/.test(modal.innerText)", 'the list again'); page.js("[...modal.querySelectorAll('button')].filter(b=>b.textContent==='Remove')[1].click();1"); page.until("/Remove “D2/.test(modal.innerText)", 'the question'); s = page.js(BOX)
check('before a removal the page says what goes and what stays', 'Pastor.txt' in s and 'goes to the Trash' in s and 'can still quote it' in s and list(kinds()) == ['D1', 'D2'], s)
page.js(CLICK % ('Remove', '')); page.until("/Removed\\./.test(modal.innerText)", 'the removal'); check('the document is gone from the case, its copy is in the Trash', list(kinds()) == ['D1'] and len(trashed) == 1 and 'Quillfeather' in trashed[0][1], (kinds(), trashed))
check('and the original of the person is untouched', pathlib.Path('Pastor.txt').is_file())
left = [r[0] for r in store.db.execute('select question from turns where room=? order by slot', (room,))]; check('the message that held its text is deleted, and no other', left == ['Read Mira.txt', 'Who writes?'], left)
page.js('modal.close();1'); page.until("!/Read Pastor/.test(thread.innerText)", 'the thread'); s = page.js('thread.innerText'); check('the chat shows that at once', 'Read Mira.txt' in s and 'Who writes?' in s, s[:300])

store.manage(dict(action='select', id=usual)); page.say(dict(json.loads(json.dumps(store.packet())), route=None)); page.until("knowButton.innerText.trim()==='Knowledge'", 'the usual chat'); check('in a usual chat it is the switch for Knowledge again', page.js("knowButton.getAttribute('aria-pressed')") == 'false')
page.js("caseDocs();1"); page.until("/belongs to no legal case/.test(notice.innerText)", 'the refusal'); check('a usual chat has no case documents', not page.js('modal.open'))
page.js("modal.close();newCase();1"); page.until("modal.open", 'the name'); page.js("(i=>{i.value='kestrel';})(modal.querySelector('input'));" + CLICK % ('Save', '')); page.until("/already a case/.test(modal.innerText)", 'the notice'); s = page.js(BOX)
check('a new case with the name of a stored one says so first', 'Kestrel' in s and '1 document' in s and 'Use another name' in s and store.current == usual, s)
page.js(CLICK % ('Open this case', '')); page.until("caseOf(current)==='Kestrel'", 'the case'); check('opening it goes to the stored case', kinds() and list(kinds()) == ['D1'])
page.js("newCase();1"); page.until("modal.open", 'the name'); page.js("(i=>{i.value='Fresh';})(modal.querySelector('input'));" + CLICK % ('Save', '')); page.until("caseOf(current)==='Fresh'", 'a new case'); check('a new name makes a new case at once', not page.js('modal.open'))
store.manage(dict(action='select', id=room)); page.say(dict(json.loads(json.dumps(store.packet())), route=None)); page.until("caseOf(current)==='Kestrel'", 'the case'); page.js('knowButton.click();1'); page.until("/Delete this case/.test(modal.innerText)", 'the button')
page.js(CLICK % ('Delete this case…', '')); page.until("/Delete the case “Kestrel”/.test(modal.innerText)", 'the question'); s = page.js(BOX); check('before a case is deleted the page says what goes and what stays', 'go to the Trash' in s and 'your own files are not touched' in s and list(kinds()) == ['D1'], s)
page.js(CLICK % ('Delete this case', '')); page.until("/was deleted/.test(notice.innerText)", 'the deletion'); check('the case is gone with its originals and the messages that held their text', not kinds() and [q for q, in store.db.execute('select question from turns where room=?', (room,))] == ['Who writes?'] and trashed[-1][1] and pathlib.Path('Mira.txt').is_file(), (kinds(), trashed))
page.js("purge([1]);1"); page.until("/Delete permanently/.test(modal.innerText)", 'the question'); s = page.js(BOX); check('deleting a chat for good names the copies that can still hold it', 'Older copies can still hold it' in s and 'restore set aside' in s, s)
# ---- after a case was deleted its chat stays, so an old reference must not lead to a new paper
add('Rent.txt', 'The rent is due on the fifth.\n'); check('a paper that is added to the chat of a deleted case gets a new number', list(kinds()) == ['D3'], kinds())
# ---- a case whose stored name ends in a space, as an earlier version could make it
LONG = 'Kestrel against the Ministry of Justice '; store.manage(dict(action='new', project='Case: ' + LONG)); pathlib.Path('Note.txt').write_text('A note.\n'); ingest(LONG.strip(), 'Note.txt', 'Note.txt'); page.js('modal.close();1'); page.say(dict(json.loads(json.dumps(store.packet())), route=None))
page.until("caseOf(current).trim()==='%s'" % LONG.strip(), 'the case'); check('its name still ends in a space', page.js('caseOf(current)') == LONG, page.js('caseOf(current)')); page.js('knowButton.click();1'); page.until("/Delete this case/.test(modal.innerText)", 'the button')
page.js("notice.textContent='';" + CLICK % ('Delete this case…', '')); page.until("/Delete the case/.test(modal.innerText)", 'the question'); page.js(CLICK % ('Delete this case', '')); page.until("/deleted/.test(notice.innerText)", 'the answer')
db = cases.connect(); check('it can be deleted', cases.held(db, LONG) is None and 'was deleted' in page.js('notice.innerText'), page.js('notice.innerText')); db.close()
print('PASS the documents of a case' if not wrong else 'FAIL: ' + '; '.join(wrong)); sys.stdout.flush(); os._exit(bool(wrong))
