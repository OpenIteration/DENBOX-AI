"""The agent panel and the file panel with the keyboard and VoiceOver. The real page in WebKit without a window (pagerig.py); no model, the tasks and files are made up here."""
import json, os, pathlib, runpy, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); os.chdir(HERE); FIRST = S.current
PLAN = json.dumps([dict(file='plan.txt', name='plan.txt', kind='text', label='Text', size=4, sha256='0' * 64)])
S.db.execute("insert into turns(id,room,slot,question,response,files) values(1,?,1,'Write it','Here','[\"Harbor-1.txt\"]')", (FIRST,)); S.db.execute("insert into rooms(id,title,project,updated) values(9,'Another','',1)")
S.db.execute("insert into turns(id,room,slot,question,response,files,attached) values(2,9,2,'Read this','Read','[\"plan.txt\"]',?)", (PLAN,)); S.db.commit()
STEP = dict(n=1, name='run_command', target='make', said='', state='done', detail='Exit code 0.\n' + 'a line\n' * 200)
RUNS, LIVE = [], [None]
def run(i, state='done'): return dict(id=i, task='Task %d' % i, mode='Agent', state=state, answer='The report of %d' % i, steps=[STEP], saved=[], noted=[])
def app(page, x):
    if x['action'] == 'agent':
        v = dict(runs=RUNS, live=LIVE[0], repeats=[], keep=None)
        if x['op'] == 'searching': v = SEARCH
        if x['op'] == 'searchdrop': v = dict(SEARCH, kind='', name='')
        page.say(dict(dev=dict(id=x['id'], ok=v)))
    elif x['action'] == 'select': page.say(dict(S.manage(x) or S.packet(), route=None))
p = Page(app, json.loads(json.dumps(S.packet())))
AT = "(a=>a===document.body?'body':a.closest('#agentlog')?'log: '+a.textContent.trim().slice(0,60):a.id||a.textContent.slice(0,40))(document.activeElement)"
p.js("dev.on=true;dev.chat=true;agentUI.on=true;layout();1"); p.turn(.2)
live = lambda **k: dict(dict(mode='Agent', status='Step 2', stream='', paused=False, steps=[STEP], saved=[], waiting=None, guard=None, turn=None), **k)
def push(**k): LIVE[0] = live(**k); p.say(dict(agent=dict(live=LIVE[0])))
ASK = dict(ask=1, step=1, kind='command', command='make')
for state, word in (('done', 'is finished'), ('stopped', 'was stopped'), ('failed', 'has failed')):
    n = len(RUNS) + 1; push(waiting=dict(ASK, ask=n)); p.turn(.2)
    p.js("[...document.querySelectorAll('#agentlive .approval button')].find(b=>b.innerText.trim()==='Run once').focus();1"); push(); p.turn(.1)
    check('an answered question: the keyboard is on the line of status', p.js(AT) == 'log: Step 2…', p.js(AT))
    p.js("window.moves=0;window.line=document.activeElement;document.addEventListener('focusin',()=>moves++);1")
    for k in range(6): push(stream='Now I ' + 'look ' * k, status='Step 2' if k < 4 else 'Step 3')
    p.turn(.2); s = p.js("document.querySelector('#agentlive .liveend').innerText")
    check('new words move neither the keyboard nor VoiceOver', p.js('moves') == 0 and p.js('line===document.activeElement'), (p.js('moves'), p.js(AT))); check('and are shown', 'look look' in s and 'Step 3…' in s, s)
    push(); p.turn(.1); check('a text that is gone is taken away', 'look' not in p.js("document.querySelector('#agentlive .liveend').innerText"))
    RUNS.append(run(n, state)); LIVE[0] = None; p.js("announce.textContent='';1"); p.say(dict(agent=dict(done=n, changed=False))); p.turn(.4)
    check('the task ended (%s): the keyboard is on its report' % state, p.js(AT) == 'log: The report of %d' % n, p.js(AT)); check('and it is said', word in p.js('announce.textContent'), p.js('announce.textContent'))
push(); p.turn(.1); p.js("agenttask.focus();1"); RUNS.append(run(4)); LIVE[0] = None; p.say(dict(agent=dict(done=4, changed=False))); p.turn(.4); check('who writes the next task meanwhile stays there', p.js(AT) == 'agenttask', p.js(AT))
push(turn=2); p.turn(.1); p.js("announce.textContent='';1"); RUNS.append(run(5)); LIVE[0] = None; p.say(dict(agent=dict(done=5, changed=False))); p.turn(.4); check('a task of a chat is told there, not twice', 'task' not in p.js('announce.textContent'), p.js('announce.textContent'))
p.js("document.querySelector('.agentrun .agentsteps').open=true;document.querySelector('.agentrun .agentstep').open=true;1"); p.turn(.3)
check('a long output is reached with the keyboard', json.loads(p.js("JSON.stringify((a=>[a.scrollHeight>a.clientHeight,a.tabIndex,a.getAttribute('aria-label')])(document.querySelector('.agentrun .agentstep pre')))")) == [True, 0, 'Text of this step, scrolls'], p.js("document.querySelector('.agentrun .agentstep').outerHTML.slice(0,300)"))
p.js("workShow(document.querySelector('#t1'),{run:1,state:'done'},{files:[{name:'list.txt',size:3000,text:'a line\\n'.repeat(300)},{name:'one.txt',size:3,text:'one'}],sources:[]});dev.on=false;layout();1"); p.js("for(let d of document.querySelectorAll('#t1 .workresult details'))d.open=true;1"); p.turn(.3)
check('so is a long made file, and a short one is no extra stop', json.loads(p.js("JSON.stringify([...document.querySelectorAll('#t1 .workresult pre')].map(a=>[a.tabIndex,a.getAttribute('aria-label')]))")) == [[0, 'Text of list.txt, scrolls'], [-1, None]], p.js("document.querySelector('#t1').innerHTML.slice(-600)"))

# ---- the question about a tool that was sent something and gave no answer
TOOL = dict(ask=50, step=1, kind='tool', tool='order', label='Shop', where='true', about='', sent='{}'); say = "document.querySelector('#agentlive .approval').innerText"
push(waiting=TOOL); p.turn(.1); a = p.js(say); push(waiting=dict(TOOL, ask=51, again=True)); p.turn(.1); b = p.js(say); check('a tool that gave no answer: the next question says so', 'got no answer' not in a and 'got no answer' in b, (a, b)); LIVE[0] = None; p.say(dict(agent=dict(done=0, changed=False))); p.turn(.2)

# ---- the web search service in Preferences
SEARCH = dict(kind='searx', name='SearXNG', standard=['Wikipedia'], most=20, offers=[dict(kind='searx', name='SearXNG', setup='Enter it.', told='It gets the words.', terms=False)])
p.js("settings('Privacy');1"); p.until("!!document.querySelector('.websearch button')", 'the search service'); p.js("(b=>{b.focus();b.click()})([...document.querySelectorAll('.websearch button')].find(b=>b.innerText.trim()==='Remove'));1"); p.turn(.4)
check('a removed search service: the keyboard stays in that part', p.js("!!document.activeElement.closest('.websearch')"), p.js(AT)); p.js('modal.close();1')

# ---- another chat, whose only file was attached
p.js("loadFile('Harbor-1.txt');1"); p.turn(.1); p.say(dict(name='Harbor-1.txt', url='data:text/plain;base64,d29yZHM=', stamp='1')); p.turn(.2); check('the panel shows the file of this chat', 'words' in p.js("right.hidden?'':preview.innerText"))
p.js("post('select',{id:9});1"); p.turn(.4); check('in another chat it does not go on showing it', p.js('current') == 9 and 'words' not in p.js('preview.innerText') and p.js('filetitle.textContent') == 'Workspace', (p.js('current'), p.js('preview.innerText'), p.js('filetitle.textContent')))
p.js("post('select',{id:%d});1" % FIRST); p.turn(.4); p.js("loadFile('Harbor-1.txt');1"); p.turn(.1); check('a file is still loading', p.js('selected') == 'Harbor-1.txt' and not p.js('preview.childElementCount'))
p.js("post('select',{id:9});1"); p.turn(.4); p.say(dict(name='Harbor-1.txt', url='data:text/plain;base64,d29yZHM=', stamp='1')); p.turn(.2)
check('nor when its preview comes late', p.js('right.hidden') and p.js('filetitle.textContent') == 'Workspace' and 'words' not in p.js('preview.innerText'), (p.js('right.hidden'), p.js('filetitle.textContent')))
p.js("post('select',{id:%d});1" % FIRST); p.turn(.4); check('back in the first chat its file opens again', p.js('filetitle.textContent') == 'Harbor-1.txt' and not p.js('right.hidden'), p.js('filetitle.textContent'))

# ---- what "Delete permanently" can promise
p.js('purge([9]);1'); p.turn(.2); s = p.js('modal.innerText'); check('it does not promise that no copy is left', 'erased from this Mac' not in s and 'Backups you made' in s and 'Remove data' in s, s)
T.cleanup()
if wrong: sys.exit('%d failed' % len(wrong))
print('PASS agent panel and file panel')
