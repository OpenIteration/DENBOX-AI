"""Whoever is typing or reading is left alone: the message box, a file that is being edited, the place in a long chat, the keyboard, an open game or sound, and the Return of
a Japanese or Chinese input method. The real page in WebKit without a window (pagerig.py); the app is made up here. No real input method was used."""
import copy, json, os, pathlib, runpy, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); os.chdir(HERE); room = S.current; LONG = '\n\n'.join('Line %d of a long answer, with a few words in it.' % n for n in range(30))
for n in range(1, 7): S.db.execute("insert into turns(id,room,slot,question,response,files) values(?,?,?,?,?,?)", (n, room, n, 'Question %d' % n, LONG, '["Harbor-1.txt","game.html"]' if n == 6 else '[]'))
S.db.execute("insert into rooms(id,title,project,updated) values(9,'Another','',1)"); S.db.commit(); STATE = json.loads(json.dumps(S.packet())); more = 0
URL = {'game.html': 'data:text/html;base64,PHA+Z2FtZTwvcD4=', 'Harbor-1.txt': 'data:text/plain;base64,T2xk'}
def state(answer='', asked='Question 7', rows=None, **k):
    """The chat with one more question; answer None: it is being written."""
    s = copy.deepcopy(STATE); s['rows'] = s['rows'] if rows is None else rows
    if asked: r = list(s['rows'][-1]) if s['rows'] else list(STATE['rows'][-1]); r[0], r[1], r[2], r[3] = 7, asked, answer, '[]'; s['rows'].append(r)
    s.update(k); return s
def app(page, x):
    if x['action'] == 'preview': page.say(dict(url=URL.get(x['name'], URL['Harbor-1.txt']), name=x['name']))
p = Page(app, STATE); BOX = 'q.value'; DRAFT = "all.find(r=>r[0]===current)[10]||''"
def fresh(): p.js("modal.open&&modal.close();editingFile=null;queued&&setQueue(null);setEditing(0);q.value='';q.oninput();noticeKept.clear();noticeRest();1"); p.turn(.6); p.say(state(asked='')); p.turn(.3); p.heard.clear()
sent = lambda: [x.get('q') for x in p.heard if x['action'] == 'ask']; drafts = lambda: [x['text'] for x in p.heard if x['action'] == 'draft']

# ---- the message box
fresh(); p.type('Half a thought'); p.js("document.querySelector('#t3 [title=\"Edit prompt\"]').click();1"); p.turn(.2); check('Edit prompt shows the earlier message', p.js(BOX) == 'Question 3', p.js(BOX))
p.js("[...editBar.querySelectorAll('button')].find(b=>b.innerText.trim()==='Cancel').click();1"); p.turn(.7); check('Cancel gives back what was typed before', p.js(BOX) == 'Half a thought', p.js(BOX)); check('and it is stored', p.js(DRAFT) == 'Half a thought', p.js(DRAFT))
p.js("document.querySelector('#t3 [title=\"Edit prompt\"]').click();document.querySelector('#t4 [title=\"Edit prompt\"]').click();1"); p.turn(.2); check('a second message to edit takes the place of the first', p.js(BOX) == 'Question 4', p.js(BOX)); p.js("go.click();1"); p.turn(.2); check('the edited message is sent', sent() == ['Question 4'], sent()); check('and what was typed before is back', p.js(BOX) == 'Half a thought', p.js(BOX))
fresh(); p.type('Half a thought'); p.js("document.querySelector('#t6 [title=\"Edit prompt\"]').click();1"); p.turn(.2); p.say(state(rows=STATE['rows'][:5], asked='')); p.turn(.3); check('the edited message is gone from the view: the typed text is back', 'Half a thought' in p.js(BOX), p.js(BOX))
fresh(); p.type('Half a thought'); p.js("document.querySelector('#t2 [title=\"More actions\"]').click();[...document.querySelectorAll('#menu button')].find(b=>b.innerText.includes('Reuse as a new message')).click();1"); p.turn(.2); check('Reuse keeps what was typed', 'Half a thought' in p.js(BOX) and 'Question 2' in p.js(BOX), p.js(BOX))
fresh(); p.type('Half a thought'); p.js("{let a=document.querySelector('#t6 .assistant p'),r=document.createRange();a.scrollIntoView();r.selectNodeContents(a);let s=getSelection();s.removeAllRanges();s.addRange(r);document.dispatchEvent(new MouseEvent('mouseup'))}1"); p.turn(.3); p.js("quote.click();1"); p.turn(.2); check('Ask about this keeps what was typed', 'Half a thought' in p.js(BOX) and '> Line 0' in p.js(BOX), p.js(BOX))
fresh(); p.type('Half a thought'); p.js("askAbout('From `a.py`','python','x=1');1"); p.turn(.2); check('so does a question about a file', 'Half a thought' in p.js(BOX) and 'x=1' in p.js(BOX), p.js(BOX))
fresh(); p.say(state(None)); p.turn(.2); p.type('word ' * 4469 + 'Please summarise.'); p.enter(); p.turn(.2); check('a message that is too long is not taken while an answer is written', p.js(BOX).endswith('Please summarise.') and p.js('!queued') and '12,000' in p.js("notice.hidden?'':notice.innerText"), (len(p.js(BOX)), p.js("notice.innerText")))
fresh(); p.say(state(None)); p.turn(.2); p.type('next one'); p.enter(); p.turn(.1); check('one of the right length waits', p.js('queued&&queued.text') == 'next one' and p.js(BOX) == '', p.js(BOX))

fresh(); p.type('Half a thought'); p.say({'unwaited': {'q': 'Write to the bank', 'files': [], 'skill': 'Short letters', 'why': '', 'edit': True}}); p.turn(.2); check('a waiting question that is edited comes back in front of it, with its skill', p.js(BOX) == 'Write to the bank\n\nHalf a thought' and p.js('chosenSkill') == 'Short letters', (p.js(BOX), p.js('chosenSkill')))
p.js("pickSkill('');1")

# ---- a file that is being edited
def edit(): p.js("loadFile('Harbor-1.txt');1"); p.turn(.2); p.js("editFile({name:'Harbor-1.txt',text:'Old'});{let b=document.querySelector('.fileedit');b.value='Old and mine';b.dispatchEvent(new Event('input'));b.focus()}1"); p.turn(.2)
FILE = "document.querySelector('.fileedit')?.value"
fresh(); edit(); p.js("editFile({name:'Harbor-1.txt',text:'Old'});1"); p.turn(.2); check('the pencil a second time changes nothing', p.js(FILE) == 'Old and mine', p.js(FILE))
fresh(); edit(); none = [r[:3] + ['[]'] + r[4:] for r in copy.deepcopy(STATE['rows'])]; p.say(state(None, rows=copy.deepcopy(none))); p.turn(.2); p.say(state('Done', rows=copy.deepcopy(none))); p.turn(.3); check('the end of an answer in a chat without files leaves the file open', p.js(FILE) == 'Old and mine', p.js(FILE)); check('and the keyboard in it', p.js("document.activeElement.className") == 'fileedit', p.js("document.activeElement.outerHTML.slice(0,80)"))

# ---- the keyboard and an open file
fresh(); p.say(state(None)); p.turn(.2); p.js('find.focus();1'); p.say(state('Done')); p.turn(.3); check('the end of an answer leaves the keyboard in the search', p.js("document.activeElement===find"), p.js("document.activeElement.outerHTML.slice(0,80)"))
p.say(state(None)); p.turn(.2); p.js('document.activeElement.blur();1'); p.say(state('Done')); p.turn(.3); check('the message box gets it if nobody has it', p.js("document.activeElement===q"))
p.say(state(None)); p.turn(.2); p.js('go.focus();1'); p.say(state('Done')); p.turn(.3); check('also after the Send button', p.js("document.activeElement===q"))
p.js("document.querySelector('#t6 .tools button').focus();1"); p.say(state('Done', asked='Question 8')); p.turn(.3); check('also when the button that had it is gone', p.js("document.activeElement===q"), p.js("document.activeElement.outerHTML.slice(0,80)"))
fresh(); p.js("loadFile('game.html');1"); p.turn(.3); p.js("window.g=preview.querySelector('iframe');g.mark=1;1"); p.say(state(None)); p.turn(.3); p.say(state('Done')); p.turn(.5); check('an open game goes on when the next answer has ended', p.js("preview.querySelector('iframe')===window.g"), p.js('preview.innerHTML.slice(0,120)')); check('and is still shown in the chat', p.js("!!document.querySelector('#t6 .inline iframe')"))
URL['game.html'] = 'data:text/html;base64,PHA+bmV3PC9wPg=='; p.say(state('Changed')); p.turn(.5); check('a file that has changed is shown anew', p.js("preview.querySelector('iframe').src") == URL['game.html'], p.js('preview.innerHTML.slice(0,120)'))
p.js("loadFile('Harbor-1.txt');1"); p.turn(.3); p.say(state(None)); p.turn(.2); p.say(state('Done')); p.turn(.4); check('a text file stays too', 'Old' in p.js('preview.innerText'), p.js('preview.innerHTML.slice(0,120)'))

# ---- the place in a long chat
TOP = 'Math.round(chat.scrollTop)'; END = 'Math.round(chat.scrollHeight-chat.clientHeight-chat.scrollTop)'
def write(n): p.say(dict(stream='\n'.join('Piece %d' % k for k in range(n)))); p.turn(.15)
fresh(); p.js("workspace(false);chat.scrollTop-=200;1"); p.type('And now?'); p.js('go.click();1'); check('(sent)', sent() == ['And now?'], sent()); p.say(state(None)); p.turn(.3); write(40); check('an answer is followed to its end', p.js(END) <= 2, p.js(END))
p.js("chat.dispatchEvent(new WheelEvent('wheel',{deltaY:-300}));chat.scrollTo({top:chat.scrollTop-900,behavior:'instant'});1"); p.turn(.2); at = p.js(TOP); write(60); write(80); check('scrolled up: the next pieces leave the view alone', abs(p.js(TOP) - at) <= 2, (at, p.js(TOP)))
p.say(state('Done\n\n' + LONG)); p.turn(.4); check('and so does the end of the answer', abs(p.js(TOP) - at) <= 2, (at, p.js(TOP)))
p.js("jumpEdge(true);1"); p.turn(.2); p.say(state(None, asked='Question 8')); p.turn(.2); write(50); check('back at the end it is followed again', p.js(END) <= 2, p.js(END))
p.js("chat.scrollTo({top:chat.scrollTop-600,behavior:'instant'});1"); p.turn(.2); at = p.js(TOP); write(70); check('the scroll bar and the keys count as well', abs(p.js(TOP) - at) <= 2, (at, p.js(TOP)))
fresh(); p.js("jumpEdge(false);1"); p.turn(.1); p.js("chat.scrollTo({top:document.getElementById('t3').offsetTop+100,behavior:'instant'});1"); p.turn(.2); at = p.js(TOP); changed = copy.deepcopy(STATE['rows']); changed[2][2] = 'Shorter.\n\n' + LONG; p.say(state(rows=changed, asked='')); p.turn(.3); check('another version of an answer keeps the place', abs(p.js(TOP) - at) <= 2, (at, p.js(TOP)))
fresh(); p.say(state(rows=copy.deepcopy(STATE['rows'][3:]), asked='', more=True)); p.turn(.3); p.js("chat.scrollTo({top:300,behavior:'instant'});1"); p.turn(.2); at = p.js("document.getElementById('t4').getBoundingClientRect().top"); p.js("[...thread.querySelectorAll('button')].find(b=>b.innerText.includes('Load earlier')).click();1"); p.say(state(asked='')); p.turn(.4); now = p.js("document.getElementById('t4').getBoundingClientRect().top"); check('earlier messages come in above the place that is being read', abs(now - at) <= 60, (at, now))
p.say(state(asked='', current=9, rows=[])); p.turn(.2); p.say(state(asked='')); p.turn(.3); check('another chat is shown from its end', p.js(END) <= 2, p.js(END))

# ---- the Return that ends a conversion: WebKit sends compositionend first and then keydown with keyCode 229
RETURN = "(n=>{let e=new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true});Object.defineProperty(e,'keyCode',{get:()=>229});n.dispatchEvent(e)})"
fresh(); p.type('にほんご'); p.js(RETURN + '(q);1'); p.turn(.2); check('it does not send the message', not sent() and p.js(BOX) == 'にほんご', sent()); p.enter(); p.turn(.2); check('the next Return does', sent() == ['にほんご'], sent())
fresh(); p.js("form('New project','Name',v=>window.made=v);1"); p.turn(.1); p.js("modal.querySelector('input').value='にほん';%s(modal.querySelector('input'));1" % RETURN); p.turn(.1); check('nor does it close a dialog', p.js('modal.open'), p.js('window.made'))
fresh(); p.js("renaming=current;sidebar();1"); p.turn(.2); p.js("side.querySelector('input.name').value='A new na';1"); p.say(state('Done')); p.turn(.3); check('a title that is being typed stays', p.js("side.querySelector('input.name')?.value") == 'A new na' and p.js("document.activeElement.className") == 'name', p.js("document.activeElement.outerHTML.slice(0,80)")); p.js("side.querySelector('input.name').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));1"); p.turn(.1); check('and is saved with Return', [x['value'] for x in p.heard if x['action'] == 'update'] == ['A new na'] and p.js('renaming') == 0, p.heard[-2:])
T.cleanup(); print('PASS typing and reading are left alone' if not wrong else '%d FAILED' % len(wrong)); sys.exit(bool(wrong))
