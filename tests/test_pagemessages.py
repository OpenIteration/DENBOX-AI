"""What the page says and keeps: a result that matters stays until OK, and a picked skill goes with the message it was picked for. The real page in WebKit without
a window (pagerig.py) and the real store.py; the app is made up here. Nothing is contacted."""
import json, os, pathlib, re, runpy, sys, tempfile, time
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []; SRC = (HERE / 'studio.py').read_text()
T = tempfile.TemporaryDirectory(); os.chdir(T.name); STORE = runpy.run_path(str(HERE / 'store.py'))['Store'](); STATE = json.loads(json.dumps(STORE.packet()))
STORE.db.execute('insert into turns(room,question) values(?,?)', (STORE.current, 'made up')); STORE.db.commit(); BUSY = json.loads(json.dumps(STORE.packet())); os.chdir(HERE); assert BUSY['rows'][-1][2] is None
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
SEEN = "notice.hidden?'':notice.innerText"
p = Page(None, STATE)

# ---- the result of a backup or a restore: minutes later, when somebody looks elsewhere
long = 'The backup could not be written (No space left on device). Free some space or choose another place, and try again. No file was written.'
p.say(dict(backupBusy=1)); p.turn(3.5); check('while a backup is written, the page goes on saying so', 'Working on the backup' in p.js(SEEN), p.js(SEEN))
p.say(dict(backupBusy=0, notice=long, stay='backup')); p.turn(3.5); s = p.js(SEEN); check('its result takes that place and stays until OK', long in s and 'Working on' not in s and 'OK' in s, s)
p.js("message('Copied')"); p.turn(3); check('also after another message', long in p.js(SEEN), p.js(SEEN)); p.js("[...notice.querySelectorAll('button')].find(b=>b.textContent==='OK').click()"); check('OK takes it away', not p.js(SEEN))
made = dict(created='2026-12-01T10:00:00', chats=3, messages=9, kept='before-restore-1')
for name, v, word in (('restored', dict(restored=made), 'before-restore-1'), ('a restore that could not be finished', dict(restored=dict(error='The restore could not be finished. Choose the backup again.')), 'Choose the backup again'),
                      ('data moved to the Trash', dict(removed=dict(groups=['Chats'], bytes=1e6, failed=['drafts'])), 'Could not move: drafts')):
    p.say(v); p.turn(8 if 'removed' in v else 3.5); s = p.js(SEEN); check(name + ': stays until OK', word in s and 'OK' in s, s); p.js("noticeKept.clear();noticeRest();1")
for lost in ('', 'The legal cases are not in it.'):
    p.say(dict(restoreCheck=dict(created='2026-12-01T10:00:00', version='0.17.0', chats=3, messages=9, files=1, bytes=10, without=lost))); p.turn(.3); s = p.js('modal.textContent'); check('before a restore: ' + ('it says what is missing in the backup' if lost else 'nothing of missing parts when all is there'), ('This backup is not complete. ' + lost in s) == bool(lost) and ('not complete' in s) == bool(lost), s); p.js('modal.close()'); p.turn(.3)
p.say(dict(backupBusy=1)); p.say(dict(backupBusy=0, restoreCheck=dict(created='2026-12-01T10:00:00', version='0.16.4', chats=3, messages=9, files=1, bytes=10))); p.turn(.3); p.js('modal.close()'); p.turn(.3); check('a checked backup: nothing says that work goes on', 'Working on' not in p.js(SEEN), p.js(SEEN)); p.js("noticeKept.clear();noticeRest();1")
told = [l for l in SRC.splitlines() if "'backupBusy':0" in l and 'notice' in l]; check('the app marks every result of a backup or restore as one that stays', len(told) == 5 and all("'stay':'backup'" in l for l in told), [l[:80] for l in told])
check('and what was switched off after a restore with an earlier version', re.search(r"if quieted or store\.cleaned:send\(.*'stay':", SRC))
# one rule for all: what is more than a short confirmation stays until it is closed
OK = "[...notice.querySelectorAll('button')].find(b=>b.textContent==='OK').click();1"
for text in ('Not saved. The JSON has a mistake.', 'Messages with attachments are sent when the current answer has finished.'):
    p.say(dict(notice=text)); p.turn(8 if text.startswith('Not') else 3); check('it stays: ' + text, text in p.js(SEEN), p.js(SEEN)); p.js(OK); check('until OK', not p.js(SEEN), p.js(SEEN))
p.js("message('No remote to push to.','OK',()=>{})"); p.turn(8); check('it stays when it asks for an OK', 'No remote' in p.js(SEEN), p.js(SEEN)); check('with one OK, not two', p.js("[...notice.querySelectorAll('button')].length") == 1, p.js(SEEN)); p.js(OK); check('and goes with it', not p.js(SEEN))
p.js("window.did=0;message('Moved to the Trash. You can put it back.','Undo',()=>did=1)"); p.turn(8); check('a button of its own stays with it', 'Undo' in p.js(SEEN) and 'OK' in p.js(SEEN), p.js(SEEN)); p.js("[...notice.querySelectorAll('button')].find(b=>b.textContent==='Undo').click();1"); check('and works', p.js('did') == 1 and not p.js(SEEN), p.js(SEEN))
p.js("window.did=0;message('Taken back','Put it into the message box',()=>did=1)"); p.turn(8); check('a short one with a button stays too: the button may be the only way', 'Taken back' in p.js(SEEN) and 'Put it into the message box' in p.js(SEEN), p.js(SEEN))
p.js("message('Copied')"); p.turn(3); check('and another short message does not take it away', 'Put it into the message box' in p.js(SEEN) and 'Copied' not in p.js(SEEN), p.js(SEEN)); p.js("[...notice.querySelectorAll('button')].find(b=>b.textContent==='Put it into the message box')?.click();1"); check('until it is used', p.js('did') == 1 and not p.js(SEEN), p.js(SEEN))
for n in range(5): p.js("message('Number %d could not be saved. Try again.')" % n)
s = p.js(SEEN); check('not more than three at a time, the newest ones', 'Number 1' not in s and all('Number %d' % n in s for n in (2, 3, 4)), s); p.js("message('Number 4 could not be saved. Try again.');1"); check('the same text only once', p.js(SEEN).count('Number 4') == 1, p.js(SEEN)); p.js('noticeKept.clear();noticeRest();1')
for text in ('Copied', 'Pushing…', 'Finish or stop the current task first'): p.js('message(%s);1' % json.dumps(text)); p.turn(.2); s = p.js(SEEN); p.turn(2.6); check('a short one goes by itself: ' + text, text in s and not p.js(SEEN), (s, p.js(SEEN)))

p.js("message('Moved to the Trash.');announceText('Choose a model.');announceText('Choose a model.');1"); p.turn(.3); s = p.js('announce.textContent'); check('VoiceOver gets both of two texts that come together, each once', s.count('Moved to the Trash.') == 1 and s.count('Choose a model.') == 1, s)
p.js("message('Copied')"); p.turn(.3); check('and later only the new one', p.js('announce.textContent') == 'Copied', p.js('announce.textContent'))

# ---- a picked skill goes with the message it was picked for
BAR = "$('skillbar').hidden?'':$('skillbar').innerText"
def fresh(): p.js("busy=false;stopping=false;submitting=false;pickSkill('');if(queued)setQueue(null);q.value='';composer();1"); p.heard.clear()
def asked(): return [(x['q'], x.get('skill', '')) for x in p.heard if x['action'] == 'ask']
def writing(on): p.say(BUSY if on else STATE); p.turn(.1)
fresh(); writing(True); p.js("pickSkill('Short letters')"); p.type('Write to the bank'); p.enter(); p.turn(.2)
check('a waiting message takes its skill along', p.js('queued&&queued.text') == 'Write to the bank' and not p.js(BAR), (p.js('queued'), p.js(BAR)))
writing(False); p.until("!queued", 'the waiting message is sent'); p.turn(.2); p.js('busy=false;submitting=false;composer();1'); p.type('What is 12 by 7?'); p.enter(); p.turn(.2)
check('it is sent with it, and the next one without', asked() == [('Write to the bank', 'Short letters'), ('What is 12 by 7?', '')], asked())
for name, how in (('Cancel', "[...queueBar.querySelectorAll('button')].find(b=>b.textContent==='Cancel').click()"), ('Stop', 'go.click()')):
    fresh(); writing(True); p.js("pickSkill('Short letters')"); p.type('Write to the bank'); p.enter(); p.turn(.1); p.js(how); p.turn(.1); check(name + ' gives back the text and its skill', p.js('q.value') == 'Write to the bank' and 'Short letters' in p.js(BAR), (p.js('q.value'), p.js(BAR)))
fresh(); writing(True); p.js("pickSkill('Short letters')"); p.type('Write to the bank'); p.enter(); p.turn(.1); p.js("pickSkill('Other')"); p.js("[...queueBar.querySelectorAll('button')].find(b=>b.textContent==='Cancel').click()"); check('Cancel after another skill was picked: the text gets its own again', 'Short letters' in p.js(BAR), p.js(BAR))
fresh(); writing(False); p.js("pickSkill('Short letters')"); p.type('First'); p.enter(); p.turn(.1); p.type('Second'); p.say(dict(notice='Not now.', keep='First', retryRoom=STATE['current'], skill='Short letters')); p.turn(.1)
check('a message that comes back beside a newer text: both stay, with the skill', p.js('q.value') == 'First\n\nSecond' and 'Short letters' in p.js(BAR), (p.js('q.value'), p.js(BAR)))

# ---- the app's side: a refused message comes back with its skill
import ast, textwrap
act = next(n for n in ast.walk(ast.parse(SRC)) if isinstance(n, ast.FunctionDef) and n.name == 'act'); retry = next(n for n in ast.walk(act) if isinstance(n, ast.FunctionDef) and n.name == 'retry')
def refused(x, waited=None):
    sent = []; env = dict(x=x, waited=waited, send=sent.append, job=1, agent=None, measuring=None); exec(textwrap.dedent(ast.get_source_segment(SRC, retry, padded=True)), env); env['retry']('Not now.'); return sent[0]
a = refused(dict(q='Write to the bank', room=1, skill='Short letters')); check('a refused message comes back with its skill', a['keep'] == 'Write to the bank' and a.get('skill') == 'Short letters', a)
a = refused(dict(q='old question', room=1, replace=7, skill='Short letters')); check('Regenerate gives nothing back', 'keep' not in a and 'skill' not in a, a)
a = refused(dict(q='Continue exactly', made=1)); check('nor does a request that the app wrote', 'keep' not in a, a)
line = next(l for l in SRC.splitlines() if "'Could not send. '" in l); check('also when it could not be sent because of an error', "'skill':" in line, line)
check('reading a web page does not erase what is typed', re.search(r"store\.insert\('Read web page '\+url,kind='import',typed=False\)", SRC))

# ---- a chat that is answered behind another one (a scheduled task, a question that waited) can be left
for behind, goes in ((False, False), (True, True)):
    p.say(dict(BUSY, behind=behind)); p.turn(.3); del p.heard[:]; p.js("newChat();1"); p.turn(.3)
    check('while its answer is written, a chat %s be left' % ('can' if goes else 'cannot'), any(x['action'] == 'new' for x in p.heard) == goes, p.heard)

# ---- a choice of the agent is for the chat it was made in, and is not an edit of a message
os.chdir(T.name); DONE = dict(BUSY, rows=[[*BUSY['rows'][-1][:2], 'An answer.', *BUSY['rows'][-1][3:]]]); os.chdir(HERE); here_ = STATE['current']; there = here_ + 1
TWO = dict(DONE, rooms=DONE['rooms'] + [[there, *DONE['rooms'][0][1:]]])
def chosen(): return p.js("JSON.stringify([agentFor,workUI.goOn,!$('agentfor').hidden])")
def sends(): return [(x['action'], x.get('op') or x.get('replace'), (x.get('args') or {}).get('resume')) for x in p.heard if x['action'] == 'ask' or x['action'] == 'agent' and x.get('op') == 'start']
for name, pick in (('a task on the web', "pickAgent('Browse')"), ('going on with a task', 'workPick(41)')):
    p.say(TWO); p.turn(.3); fresh(); p.js(pick + ';1'); check(name + ' is chosen', p.js('!!agentFor'), chosen())
    p.say(dict(TWO, current=there, rows=[])); p.turn(.3); check(name + ': another chat starts with a normal message', chosen() == '["",null,false]', chosen()); p.type('Hello'); p.enter(); p.turn(.2); check(name + ': which is sent as one', sends() == [('ask', None, None)], sends())
p.say(TWO); p.turn(.3); fresh(); p.js("pickAgent('Browse');1"); p.say(TWO); p.turn(.2); check('the same chat drawn again keeps the choice', p.js('agentFor') == 'Browse', chosen())
p.js("document.querySelector('#thread button[title=\"Edit prompt\"]').click();1"); p.turn(.2); turn = DONE['rows'][-1][0]; check('editing a message ends the choice of the agent', chosen() == '["",null,false]' and p.js('editing') == turn, (chosen(), p.js('editing')))
p.enter(); p.turn(.2); check('so Send sends the edited message and ends the edit', sends() == [('ask', turn, None)] and p.js('editing') == 0, (sends(), p.js('editing')))

# ---- a text that speaks of danger to life and is not sent yet: the page says where help is
ROLE = "[...notice.children].filter(n=>n.getAttribute('role')==='alert').map(n=>n.innerText).join()"; p.js('noticeKept.clear();noticeRest();1')
fresh(); p.say(dict(notice='One question is waiting in this chat already. This one stays in the message box.', keep='made up', retryRoom=here_, help=True)); p.turn(.3); s = p.js(ROLE)
check('the help line comes with the notice, as an alert', 'emergency number' in s and 'crisis line' in s and 'waiting in this chat' in p.js(SEEN) and p.js('q.value') == 'made up', (s, p.js(SEEN)))
p.turn(8); check('and it stays until OK', 'crisis line' in p.js(SEEN), p.js(SEEN)); p.js('noticeKept.clear();noticeRest();1')
p.say(dict(cloudAsk=dict(mark='m', model='big', provider='Cloud', parts=[dict(title='Your message', text='made up')], left=[], secrets=[]), keep='made up', retryRoom=here_, help=True)); p.turn(.3); check('also in the window of a question, where it can be seen', p.js('modal.open') and 'crisis line' in p.js("modal.querySelector('#notice')?.innerText||''"), p.js('modal.innerText')); p.js('modal.close();noticeKept.clear();noticeRest();1'); p.turn(.2)
fresh(); writing(True); p.type('A made-up second thought'); p.enter(); p.turn(.2); check('a text that waits in the page is shown to the app', [x['text'] for x in p.heard if x['action'] == 'unsent'] == ['A made-up second thought'], p.heard)
p.type('And one more'); p.enter(); p.turn(.2); check('also one that cannot wait there', [x['text'] for x in p.heard if x['action'] == 'unsent'][-1] == 'And one more', p.heard); p.js("setQueue(null);q.value='';1")

# ---- a link is drawn without its address only for the hosts that open
for href, opens in (('https://en.wikipedia.org/wiki/Tide', True), ('https://doi.org/10.1000/1', True), ('https://en-wikipedia.org/x', False), ('https://enxwikipedia.org/x', False), ('https://en.wikipedia-org/x', False), ('https://doixorg/x', False)):
    got = json.loads(p.js("(()=>{let d=document.createElement('div');renderText(d,%s);let a=d.querySelector('a');return JSON.stringify([a.getAttribute('href'),d.textContent.trim()])})()" % json.dumps('[Tides](%s)' % href)))
    check('%s: %s' % (href, 'a link' if opens else 'its address is shown'), got == ([href, 'Tides'] if opens else [None, 'Tides (%s)' % href]), got)

T.cleanup(); print('PASS what the page says and keeps' if not wrong else '%d FAILED' % len(wrong)); sys.exit(bool(wrong))
