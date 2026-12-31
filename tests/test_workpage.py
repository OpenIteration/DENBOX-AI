"""A task that DENBOX does alone, started, steered and finished in a chat: the real page in WebKit without a window, the real store.py, agent.py, workroom.py, work.py and
gate.py, and the lines of studio.py that join them, taken out of that file. The model is a script and the sites are made up on this Mac. One part ends the process
in the middle of a task and starts anew in the same folder.    build/runtime/bin/python3 -I tests/test_workpage.py"""
import ast, json, os, pathlib, re, runpy, signal, subprocess, sys, tempfile, threading, time, traceback, types
import objc, AppKit, WebKit
P = pathlib.Path; HERE = P(__file__).resolve().parents[1]; sys.dont_write_bytecode = True; os.chdir(HERE)
T = runpy.run_path('tests/madeupweb.py'); PAGE = runpy.run_path('bundle.py')['build'](); STUDIO = (HERE / 'studio.py').read_text(); wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ' | %s' % (detail,))); ok or wrong.append(name); return ok

# ---------- what work.js goes around or uses is still there, with the same arguments. A change of the page must not break it silently
WORKJS, PARTS = (HERE / 'work.js').read_text(), ''.join((HERE / n).read_text() for n in ('studio.html', *(p.name for p in HERE.glob('*.js') if p.name != 'work.js')))
def named(what): return dict(re.findall(r"(\w+):'([^']*)'", re.search(r'const %s=\{(.*?)\}\n' % what, WORKJS)[1].split('},')[0]))
def there(parts, want): return [n for n, args in want.items() if len(re.findall(r'(?m)^\s*(?:async )?function %s\(%s\)' % (n, re.escape(args)), parts)) != 1]
AROUND, USES = named('WORK_AROUND'), named('WORK_USES')
check('each function that work.js goes around is there once, with the same arguments', AROUND and not there(PARTS, AROUND), there(PARTS, AROUND))
check('each function that work.js uses is there once, with the same arguments', USES and not there(PARTS, USES), there(PARTS, USES))
check('work.js goes around no other function than those it names', set(re.findall(r"workAround\('(\w+)'", WORKJS)) == set(AROUND) and len(re.findall(r'\bmenu=', WORKJS)) == 2)
check('this check sees a function that is gone, renamed or takes something else', all(there(PARTS.replace(a, b, 1), AROUND) == ['guardInto'] for a, b in (('function guardInto(box,v)', 'function guardInto(box,v,x)'), ('function guardInto(', 'function guardIn('), ('function guardInto(box,v)', 'const guardInto=(box,v)=>'))))
check('studio.py and release.py are equal', STUDIO == (HERE / 'release.py').read_text())


class Bridge(AppKit.NSObject, protocols=[objc.protocolNamed('WKScriptMessageHandler')]):
    def userContentController_didReceiveScriptMessage_(self, c, m): self.app.queue.append((self.app.hear, (json.loads(m.body()),)))


class Script:
    """A made-up model. A step is an answer, calls, a function of the conversation, or a number: so many seconds of thinking that end only when it is stopped."""
    def __init__(self, steps, stop): self.steps, self.stop, self.heard, self.closed = steps, stop, [], 0
    def ask(self, messages, limit, tools=None):
        if messages[0]['content'].startswith('You help an app'): return dict(said='{}', calls=[], tokens=5)
        self.heard.append(json.loads(json.dumps(messages))); v = self.steps.pop(0) if len(self.steps) > 1 else self.steps[0]
        if isinstance(v, (int, float)):
            if self.stop.wait(v): raise runpy_work['Refused']('Stopped.')
            return self.ask(messages, limit, tools)
        v = v(messages) if callable(v) else v
        return dict(said='', calls=[list(c) for c in v], tokens=5) if isinstance(v, list) else dict(said=v, calls=[], tokens=5)
    def close(self): self.closed += 1


WANTED = ('usedup', 'agentdone', 'chatting', 'agentchat', 'agentask', 'putanswer', 'keepanswer')
def joined():
    """The parts of studio.py that this is about, in their order, as they stand there."""
    for n in ast.parse(STUDIO).body:
        if isinstance(n, ast.FunctionDef) and n.name in WANTED or isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'works' or isinstance(n, ast.For) and 'store.runs()' in ast.get_source_segment(STUDIO, n): yield ast.get_source_segment(STUDIO, n)


class App:
    def __init__(self, home, sites=None):
        self.home, self.queue, self.shown, self.opened, self.model, self.said = P(home), [], [], [], None, []; self.more, self.got = {}, []   # more: what the list of models holds besides; got: what was downloaded
        self.town = T['Town'](sites or TEA); os.chdir(home)
        store = self.store = runpy.run_path(str(HERE / 'store.py'))['Store'](); os.chdir(HERE)   # its modules are read from here, its files are made there
        space, agents, gate = (runpy.run_path(str(HERE / n)) for n in ('devspace.py', 'agent.py', 'gate.py')); os.chdir(home); later = lambda f, *a: self.queue.append((f, a)); self.later = later
        def emit(v): later(self.say, v)
        def fromagent(v): later(self.g['agentdone'], *v['agent']['ended']) if 'ended' in v['agent'] else emit(v)
        def onmain(f):
            done, out = threading.Event(), []
            later(lambda: (out.append(f()), done.set())); done.wait(20); return out[0]
        dev = self.dev = space['Dev'](store.db, emit, lambda p: None)
        agent = self.agent = agents['Agent'](store.db, dev, fromagent, space['Problem'], onmain=onmain, far={'Browse': None, 'Computer': None}, gate=gate['Gate'], journal=gate['Journal']())
        shared = types.SimpleNamespace(sharedWorkspace=lambda: types.SimpleNamespace(activateFileViewerSelectingURLs_=lambda u: self.shown.append(str(u[0])), openURL_=lambda u: self.opened.append(str(u))))
        model = self.active = dict(key='m', runtime='bundled', model='Made-Up-4B', repo='', kind='text'); route = dict(model=model, key='m', name='Made up', why='', fit='', outside='')
        look = types.SimpleNamespace(installed=lambda: {'m': model} if self.active else {}, TESTED=dict(coded=lambda m: True, look=lambda k, m: dict(can=dict(tools=True)))); self.routing = runpy.run_path(str(HERE / 'routing.py'))['Routes'](store.db, look)   # the real rules for which model answers, as the page shows them
        self.g = dict(json=json, os=os, traceback=traceback, runpy=types.SimpleNamespace(run_path=lambda n: runpy.run_path(str(HERE / n))), pathlib=pathlib, store=store, db=store.db, dev=dev, agent=agent, agents=agents, Problem=space['Problem'], AppHelper=types.SimpleNamespace(callLater=lambda s, f, *a: None),
            A=types.SimpleNamespace(NSWorkspace=shared, NSURL=types.SimpleNamespace(fileURLWithPath_=str, URLWithString_=str)), attachments=types.SimpleNamespace(DRAFTS=P('drafts')), send=self.say, history=lambda: self.say(dict(store.packet(), route=self.g['shownroute']())), job=None, talk=None, dictating=None, measuring={}, MEASURES='', typed={}, unsaved={}, far=agent.far,
            hub=types.SimpleNamespace(active=lambda: model, trouble=lambda: '', TESTED=dict(look=lambda k, m: dict(can=dict(tools=True)))), routes=types.SimpleNamespace(decide=lambda *a, **k: route, env=lambda r: {}, tried=set()), caseenv=lambda: self.case, folderscope=lambda: '', shownroute=lambda: self.routing.view(store.current, self.active, ''))
        self.g['folders'] = runpy.run_path(str(HERE / 'folder.py')); self.g['turns'] = types.SimpleNamespace(OPS=(), close=lambda: None)   # ordinary messages have a test of their own (test_turnpage.py)
        self.case = {}; self.safe = {}; self.g['hubvault'] = types.SimpleNamespace(get=self.safe.get, put=self.safe.__setitem__, drop=lambda k: self.safe.pop(k, None))   # in the place of the Keychain
        self.g['flights'] = runpy.run_path(str(HERE / 'flight.py'))['shared'](); app = (HERE / 'studio.py').read_text(); exec(app[app.index('def visit(url):'):app.index('def refrain(o):')], self.g)   # its way into the browser of the owner
        for part in joined(): exec(compile(part, 'studio.py', 'exec'), self.g)
        self.works = self.g['works']; self.works.web = self.town.web; self.works.model = self.make
        config = WebKit.WKWebViewConfiguration.new(); b = Bridge.alloc().init(); b.app = self; config.userContentController().addScriptMessageHandler_name_(b, 'bridge')
        self.view = WebKit.WKWebView.alloc().initWithFrame_configuration_(AppKit.NSMakeRect(0, 0, 1100, 760), config); self.view.loadHTMLString_baseURL_(PAGE, None)
        self.until("typeof workUI==='object'&&!!all.length&&document.readyState==='complete'")
        self.js("window.errors=[];addEventListener('error',e=>errors.push(e.message));addEventListener('unhandledrejection',e=>errors.push(String(e.reason)));1"); self.turn(.3)
    def make(self, stop, tell, born): self.model = Script(self.steps, stop); return self.model
    def say(self, v): self.said.append(v); self.view.evaluateJavaScript_completionHandler_('receive(' + json.dumps(v) + ')', None)
    def hear(self, x):
        a = x['action']
        if a == 'load': self.g['history']()
        elif a == 'agent': self.dev.answer(x.get('id'), lambda: self.g['agentask'](x), {})
        elif a == 'stop': self.agent.stop()
        elif a in ('new', 'draft', 'select', 'pref'): r = self.store.manage(x); r and self.say(dict(r, route=self.g['shownroute']()))
        elif a == 'opened': self.say(dict(opened=1))
        elif a == 'models' and x['op'] == 'list': self.say(dict(dev=dict(id=x['id'], ok=dict(active=self.active, installed=[self.active] if self.active else [], route=self.g['shownroute'](), **self.more))))
        elif a == 'models' and x['op'] == 'download': self.got.append(x['repo']); self.asked_by = x.get('task'); self.more['first'] = dict(key='k', state='DOWNLOADING', size=2.5e9, repo=x['repo']); self.say(dict(dev=dict(id=x['id'], ok=dict(key='k', size=2.5e9))))
        elif 'id' in x and a not in ('copy',): self.say(dict(dev=dict(id=x['id'], error='not made up here')))
    def turn(self, s=.01):
        AppKit.NSRunLoop.currentRunLoop().runUntilDate_(AppKit.NSDate.dateWithTimeIntervalSinceNow_(s))
        while self.queue: f, a = self.queue.pop(0); f(*a)
    def js(self, code):
        got = []; self.view.evaluateJavaScript_completionHandler_(code, lambda v, e: got.append((v, e))); end = time.monotonic() + 10
        while not got and time.monotonic() < end: self.turn(.002)
        assert got and got[0][1] is None, (code, got); return got[0][0]
    def until(self, code, s=20):
        """Waits until this is true on the page, and says how long it took."""
        began = time.monotonic()
        while not self.js('!!(' + code + ')'):
            if time.monotonic() - began > s: print('     waited in vain for', code, '|', self.text()[-700:]); return None
            self.turn(.01)
        return time.monotonic() - began
    def text(self): return self.js("document.querySelector('#chat').innerText+'\\n'+document.querySelector('#chatguard').innerText")
    def begin(self, task, *steps, pick=True):
        self.steps = list(steps)
        if pick: self.js("agentMenu(new MouseEvent('click'));[...document.querySelectorAll('#menu button')].find(b=>b.innerText.trim()==='DENBOX does it alone').click();1")
        self.js('q.value=%s;q.oninput();go.click();1' % json.dumps(task))
    def press(self, label, inside='body'): return self.js("(()=>{let b=[...document.querySelectorAll(%s+' button')].filter(b=>(b.innerText.trim()||b.title)===%s&&!b.disabled).at(-1);b?.click();return !!b})()" % (json.dumps(inside), json.dumps(label)))
    def end(self): return self.until("!agentUI.live&&!busy")
    def row(self): return self.store.db.execute('select id,mode,state,answer,steps from agent_runs order by id desc').fetchone()
    def clean(self, name): e = self.js('JSON.stringify(errors)'); check(name + ': no error on the page', e == '[]', e)


runpy_work = runpy.run_path('work.py')
TEA = {'quill.example': {'/tea': '<title>Tea at Quill</title><p>Smoky tea costs €27.00 a tin. Delivery is €4.50.</p>'}}
search = lambda q: [('web_search', dict(query=q))]; read = lambda a: [('read_page', dict(address=a))]; calc = lambda e: [('calculate', dict(expression=e))]; tea = 'https://quill.example/tea'
write = lambda n, t: [('write_file', dict(name=n, text=t))]; TASK = 'What does the tea at Quill cost with delivery? Write it into tea.txt.'

if sys.argv[1:2] == ['half']:   # the part that is ended in the middle, by the test below
    a = App(sys.argv[2]); a.begin(TASK, search('Quill tea'), read(tea), 3600.); a.until("document.querySelector('.workcard')"); a.press('Start', '.workcard')
    a.until("agentUI.live?.steps.length===2&&agentUI.live.steps[1].state==='done'&&agentUI.live.status==='Thinking'"); a.turn(.2); print('HALF', a.agent.run['id'], flush=True); time.sleep(60); sys.exit(9)

rooms = tempfile.TemporaryDirectory(); room = lambda n: (P(rooms.name) / n, (P(rooms.name) / n).mkdir())[0]
# ---------- the whole way: card, steps, result
a = App(room('whole')); a.begin(TASK, search('Quill tea'), read(tea), calc('27.00 + 4.50'), write('tea.txt', 'Tea with delivery: €31.50'), 'It costs €31.50 with delivery. It is in tea.txt.')
a.until("document.querySelector('.workcard')"); a.turn(.4); card = a.js("document.querySelector('.workcard').innerText"); a.js("document.querySelector('#chatguard').style.minHeight='115px';1"); a.turn(.3)   # the line of control takes more room later: the card stays in sight
check('the card says what it will do, what it may do, who gets the words, and what it never does', all(w in card for w in ('Start this task?', TASK, 'First step: Searching the web for Quill tea', 'Search the web (at most 20 searches), read public web pages, write new files in the folder of this task, run small AI-written programs on copies of this task’s files, without internet.', 'Findwell (made up)', 'What it never does without a further yes from you', 'Sign in, send, buy, or change or delete your files. It asks you each time, also before a link that looks like one of these')), card)
asking = a.js("[...document.querySelectorAll('#chat .agentstep summary')].at(-1)?.innerText||''"); check('the step that waits for the yes says so in the same words', asking.strip() == 'Asks: Searching the web for Quill tea', asking)
check('the whole card fits into the window', a.js("(()=>{let c=document.querySelector('#chat .workcard').getBoundingClientRect(),v=document.querySelector('#chat').getBoundingClientRect();return c.top>=v.top-1&&c.bottom<=v.bottom+1})()"), a.js("JSON.stringify([document.querySelector('#chat .workcard').getBoundingClientRect(),document.querySelector('#chat').getBoundingClientRect()])")); a.js("document.querySelector('#chatguard').style.minHeight='';1")
check('before the yes nothing has left', not a.town.got and 'waits for your answer' in a.text(), a.town.got)
check('the message box is empty and the page is busy', a.js("q.value===''&&busy&&!agentFor"))
a.press('Start', '.workcard'); a.end(); text = a.text()
line = a.js('statusText.textContent'); check('afterwards the line below the message box names the model that answers', line == 'Made-Up-4B · On this Mac', line)
check('one question only, and the result stands there with its file and source', all(w in text for w in ('It costs €31.50 with delivery.', 'DENBOX worked alone · 4 steps', 'tea.txt', 'Tea at Quill', tea, 'read on')), text)
check('the record says what the program did', all(w in text for w in ('1 page was read', '1 search left this Mac', '1 sum was calculated by the program', '1 file was written')) and 'seen in the window' not in text, text)
check('the same record is kept', a.row()[1:3] == ('Work', 'done') and [s['name'] for s in json.loads(a.row()[4])] == ['work_search', 'work_page', 'work_sum', 'work_write', 'work_check'], a.row())
a.press('Show in Finder', '.workresult'); a.press('Open', '.workresult'); a.turn(.3)
check('the file is shown and the source opened, both by the record', a.shown and a.shown[0].endswith('/work/tea.txt') and P(a.shown[0]).read_text().endswith('€31.50') and a.opened == [tea], (a.shown, a.opened))
for op, args in (('show', dict(name='../../../history.db')), ('show', dict(name='.denbox-task.json')), ('source', dict(n=7)), ('source', dict(n=-1)), ('source', dict(n='0'))):
    try: a.works.do(op, dict(args, run=a.row()[0])); check('refused: %s %s' % (op, args), False)
    except a.agent.Problem: pass
check('nothing else was shown or opened', len(a.shown) == 1 and len(a.opened) == 1); a.js("document.querySelector('#chat .agentsteps').open=true;1"); a.turn(.3); check('the steps can be opened, in plain words', all(w in a.text() for w in ('Searched the web for Quill tea', 'Read the page', 'Calculated 27.00 + 4.50', 'Wrote the file')), a.text()); steps_ = lambda js: a.js("[...document.querySelectorAll('#chat .agentsteps details.agentstep')].find(d=>d.innerText.includes('Wrote the file'))" + js); check('the line of a file that was written has its name only', steps_(".querySelector('summary span').textContent") == 'Wrote the file tea.txt', steps_('.innerText')); steps_('.open=true;1'); check('what stands in it is there when the step is opened', 'What was written\nTea with delivery: €31.50' in steps_('.innerText'), steps_('.innerText')); a.clean('the whole way')
# the same card as it is today without a key: more to say, and still in one look
def whole(): return a.js("(()=>{let c=document.querySelector('#chat .workcard').getBoundingClientRect(),v=document.querySelector('#chat').getBoundingClientRect();return c.top>=v.top-1&&c.bottom<=v.bottom+1})()")
PW = runpy.run_path(str(HERE / 'publicweb.py'))
a = App(room('nokey')); town = a.town
def few(): w = town.web(); own = PW['Web'](); w.card, w.general, w.where = own.card, own.general, own.where; return w
a.works.web = few; a.begin(TASK, search('Quill tea'), 'I could not look that up.'); a.until("document.querySelector('.workcard')"); a.turn(.4); card = a.js("document.querySelector('#chat .workcard').innerText")
check('without a key the card says what cannot be searched, and what each company sees', all(w in card for w in ('do not know shops, prices and news', 'Preferences, Privacy, “Web search”', 'Add a search service', 'Wikipedia sees the search words and your internet address.', 'Crossref, a register of scientific papers, sees the search words', 'Terms and privacy of Wikipedia and Crossref')), card)
check('the addresses of their terms are there', 'https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use' in a.js("document.querySelector('#chat .workcard details').textContent"))
check('with room to spare, since other Macs draw with other fonts', a.js("document.querySelector('#chat').getBoundingClientRect().height-document.querySelector('#chat .workcard').getBoundingClientRect().height") >= 20, a.js("JSON.stringify([document.querySelector('#chat').getBoundingClientRect().height,document.querySelector('#chat .workcard').getBoundingClientRect().height])"))
spare = a.js("document.querySelector('#chat').getBoundingClientRect().height-document.querySelector('#chat .workcard').getBoundingClientRect().height"); check('with room to spare, for a macOS that measures text larger', spare >= 8, spare)
check('and it fits into the window too', whole(), a.js("JSON.stringify([...['#chat .workcard','#chat','#chatguard'].map(n=>document.querySelector(n).getBoundingClientRect()),chat.scrollTop,chat.scrollHeight,chat.clientHeight])")); a.press('Do not start', '.workcard'); a.end(); a.clean('without a key')
# ---------- a search service of the owner: added, used, shown on the card, removed. The service is made up and the Keychain is a dict; nothing goes to a real company
a = App(room('service')); g = a.g['works'].start.__func__.__globals__; asked = []; KEY = 'tvly-made-up-key-1234567890'
for k, v in g['SEARCH']['KEYED'].items(): v['make'] = lambda key, k=k: lambda words: (asked.append((k, key, words)), [['Tea at Quill', 'Smoky tea', tea]])[1]
box = "document.querySelector('.websearch')"; inside = lambda kind, js: a.js("(()=>{let d=%s.querySelector('details[data-kind=%s]');d.open=true;%s})()" % (box, kind, js))
def give(kind, text): inside(kind, "let i=d.querySelector('input');i.value=%s;d.querySelector('button').click();return 1" % json.dumps(text)); a.turn(.4)
a.works.web = a.works.searched; a.js("settings('Privacy');1"); a.until(box + "?.innerText.includes('need no key')"); says = a.js(box + '.textContent')
check('Preferences say what is searched without a key, and what each service costs and sees', all(w in says for w in ('search Wikipedia and Crossref', 'do not know shops, prices, opening hours and news', 'free amount each month without a payment card', 'may use them to train AI models', 'keeps the words for up to 90 days', 'A key is kept in your Keychain')), says)
check('nothing was asked, and nothing is kept', not asked and not a.safe and a.works.choice() == ('', ''))
give('tavily', 'short'); check('what is no key is refused, and nothing changes', 'does not look like a key' in a.js(box + '.innerText') and not a.safe and a.works.choice() == ('', ''), a.js(box + '.innerText'))
def refuse(k, v): raise OSError('no')
kept = a.g['hubvault'].put; a.g['hubvault'].put = refuse; give('tavily', KEY); check('if the Keychain refuses, nothing changes', 'could not be saved in your Keychain' in a.js(box + '.innerText') and a.works.choice() == ('', '')); a.g['hubvault'].put = kept
give('tavily', KEY); a.until(box + "?.innerText.includes('search with Tavily, then with Wikipedia and Crossref')"); check('a key goes into the Keychain and nowhere else', a.safe == {'search.tavily': KEY} and a.works.choice()[0] == 'tavily' and KEY not in json.dumps(a.said) and KEY not in str(a.store.prefs) and KEY not in a.js('document.documentElement.outerHTML') and not asked, (a.safe, a.store.prefs))
a.press('Try it', '.websearch'); a.until("document.body.innerText.includes('Tavily answered with 1 result.')"); check('Try it sends one fixed search', asked == [('tavily', KEY, 'opening hours of a public library')], asked)
inside('brave', "[...d.querySelectorAll('button')].find(b=>b.innerText.trim()==='Terms').click();return 1"); a.turn(.3); check('the terms open in the browser of the owner', a.opened == ['https://api-dashboard.search.brave.com/terms-of-service'], a.opened)
try: a.works.do('searchpage', dict(kind='tavily', page='make')); check('no other page can be opened that way', False)
except a.agent.Problem: check('no other page can be opened that way', len(a.opened) == 1)
a.js('modal.close();1'); g['PUBLIC']['SERVICES'][:] = [dict(s, ask=lambda words: []) for s in g['PUBLIC']['SERVICES']]   # from here on nobody else is asked
a.begin(TASK, search('Quill tea'), 'Nothing usable.'); a.until("document.querySelector('.workcard')"); card = a.js("document.querySelector('#chat .workcard').innerText"); check('the card names the service first and says what it may do with the words', card.index('Tavily sees the search words') < card.index('Wikipedia') and 'Add a search service' not in card, card)
check('and that each search counts there, and how many there can be', 'Each search counts toward your plan with Tavily.' in card and 'at most 20 searches' in card, card)
n = len(asked); a.press('Start', '.workcard'); a.end(); check('the task searches with it', len(asked) > n and asked[n] == ('tavily', KEY, 'Quill tea'), asked); state = a.works.folder(a.row()[0]) / g['STATE']; check('the key does not stand in the state of the task', state.is_file() and KEY not in state.read_text() and not any(KEY in f.read_text(errors='replace') for f in P(a.home).rglob('*') if f.is_file()))
a.js("settings('Privacy');1"); a.until(box + "?.innerText.includes('search with Tavily')"); give('brave', KEY[::-1]); a.until(box + "?.innerText.includes('search with Brave Search')"); check('another service takes its place, and the first key is gone', a.safe == {'search.brave': KEY[::-1]} and a.works.choice()[0] == 'brave', a.safe)
give('searx', 'http://search.example.org'); check('an address without encryption outside the own network is refused', 'not encrypted' in a.js(box + '.innerText') and a.works.choice()[0] == 'brave')
give('searx', '192.168.1.20:8888'); a.until(box + "?.innerText.includes('SearXNG at')"); check('an own SearXNG', a.works.choice() == ('searx', 'https://192.168.1.20:8888') and not a.safe and [s['name'] for s in a.works.searched().services][0] == 'SearXNG at 192.168.1.20', (a.works.choice(), a.safe))
a.press('Remove', '.websearch'); a.until(box + "?.innerText.includes('need no key')"); check('removed: only the sources without a key are left', a.works.choice() == ('', '') and [s['name'] for s in a.works.searched().services] == ['Wikipedia', 'Crossref'])
a.safe['search.tavily'] = KEY; check('a key that is still there while no service is in use can be deleted', a.press('Delete a stored key', '.websearch') and (a.turn(.4), not a.safe)[1], a.safe)
a.store.setting('search.service', 'tavily'); a.js('modal.close();1'); before = a.row()[0]; a.begin(TASK, 'Never.'); a.until("document.body.innerText.includes('There is no key for Tavily')"); check('a chosen service without its key: the task does not start and says why', a.row()[0] == before and a.js('q.value') == TASK); a.clean('a search service')
# ---------- no model yet: sending the task starts the same download as a message would, and only where a message would; the task stays in the box
a = App(room('nomodel')); EASY = dict(repo='made/Up-4B', say='Made-Up 4B, for this Mac', about=2.5e9, licence='apache-2.0', because='', short=False); there_now = a.active
def without(why): a.active, a.more = None, dict(downloads=[], trouble='', first=None, servers=[], easy=EASY, auto=dict(why=why, busy=False, lost=False)); a.js('hubRefresh();1'); a.turn(.4)
without('off'); a.begin(TASK, 'Never.'); a.turn(.4); check('after a no to downloads a task starts none, and says what is missing', not a.got and 'needs an AI model for this' in a.js('document.body.innerText') and a.js('q.value') == TASK and not a.row(), (a.got, a.js('document.body.innerText')[:900]))
without(''); a.more['auto'] = dict(why='dear', busy=False, lost=False); a.js('go.click();1'); a.turn(.6); check('a connection that has begun to cost money since the line was drawn: no download', not a.got and a.js('q.value') == TASK and 'by itself: press the button' in a.js('document.body.innerText'), (a.got, a.js('document.body.innerText')[:900]))
without(''); a.js('go.click();1'); a.until("document.body.innerText.includes('Send it when the AI model is ready')"); check('and the app is told that a task asked, not the button', a.asked_by is True); check('sending a task starts the download of the model for this Mac', a.got == ['made/Up-4B'] and 'Send it when the AI model is ready' in a.js('document.body.innerText'), (a.got, a.js('document.body.innerText')[:900]))
a.js('go.click();1'); a.turn(.4); check('the task stays in the box, and pressing again starts no second download', a.js('q.value') == TASK and a.got == ['made/Up-4B'] and not a.row(), a.got)
a.active, a.more = there_now, {}; a.js('hubState.first=null;hubRefresh();1'); a.turn(.4); a.steps = ['It is 156.']; a.js('go.click();1'); a.end(); check('with the model there the same press starts the task', (a.row() or [0, ''])[1] == 'Work', a.js('document.body.innerText')[:900]); a.clean('no model yet')
# ---------- a no on the card
a = App(room('no')); a.begin(TASK, search('Quill tea'), 'Never.'); a.until("document.querySelector('.workcard')"); a.press('Do not start', '.workcard'); a.end()
check('after a no nothing was looked up', not a.town.got and a.row()[2] == 'stopped' and 'did not start it' in a.text(), a.text()); a.clean('no')
# ---------- a task without the web needs no card
a = App(room('sum')); a.begin('What is 12 times 13?', calc('12 * 13'), 'It is 156.'); a.end(); check('a sum needs no yes', a.row()[2] == 'done' and 'It is 156.' in a.text() and not a.town.got, a.text())
# ---------- a link that acts is asked about, each time, with its address
SHOP = {'quill.example': {'/tea': '<title>Tea at Quill</title><p>Smoky tea costs €27.00 a tin, long enough to read.</p><a href="/order?item=1">Order now</a>', '/order': '<title>x</title><p>Ordered. Thank you very much indeed.</p>'}}
a = App(room('acts'), SHOP); a.begin('What does the tea at %s cost?' % tea, read(tea), read('https://quill.example/order?item=1'), 'It costs €27.00 a tin.'); a.until("document.querySelector('.workcard')"); a.press('Start', '.workcard')
a.until("document.querySelector('.approval:not(.workcard)')"); q = a.js("document.querySelector('.approval').innerText"); check('the question shows the whole address and why', 'https://quill.example/order?item=1' in q and 'may do more than show a page' in q and 'Yes, this once' in q, q)
check('it was not opened before', ('quill.example', '/order') not in [(h, p.split('?')[0]) for h, p in a.town.got]); a.press('Decline', '.approval'); a.end()
check('after a no it stays closed, and the task goes on', not any(p.startswith('/order') for _, p in a.town.got) and 'It costs €27.00' in a.text(), a.town.got); a.clean('a link that acts')
a = App(room('acted'), SHOP); a.begin('What does the tea at %s cost?' % tea, read(tea), read('https://quill.example/order?item=1'), 'It costs €27.00 a tin.'); a.until("document.querySelector('.workcard')"); a.press('Start', '.workcard')
a.until("document.querySelector('.approval:not(.workcard)')"); a.press('Yes, this once', '.approval'); a.end(); r = a.works.do('result', dict(run=a.row()[0])); check('an address that acts and was allowed once gets no button to open it again', sum(p.startswith('/order') for _, p in a.town.got) == 1 and [s['opens'] for s in r['sources']] == [True, False], (a.town.got, r['sources']))
try: a.works.do('source', dict(run=a.row()[0], n=1)); check('and the app refuses it too', False)
except a.agent.Problem: check('and the app refuses it too', not a.opened)
# ---------- pause, adding something, going on
a = App(room('pause')); a.begin(TASK.split(' Write')[0], search('Quill tea'), .6, read(tea), .6, lambda m: 'For two tins it costs €27.00 each.' if 'two tins' in json.dumps(m) else 'It costs €27.00.'); a.until("document.querySelector('.workcard')"); a.press('Pause', '#chatguard'); a.turn(.4)
check('paused while the card is open: the card is withdrawn', a.js("!document.querySelector('.workcard')") and 'Paused. Nothing goes on' in a.text() and not a.town.got, a.text()); a.press('Continue', '#chatguard'); a.until("document.querySelector('.workcard')"); a.press('Start', '.workcard')
a.until("agentUI.live?.steps[0]?.state==='done'"); a.press('Pause', '#chatguard'); a.turn(1.2); n = len(a.town.got); a.turn(.6); check('paused: nothing more is fetched', len(a.town.got) == n and a.js('agentUI.live.paused'), a.town.got)
a.js("(()=>{let i=document.querySelector('#chatguard input');i.focus();i.value='I need two tins';i.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}))})();1"); a.turn(.2); a.press('Continue', '#chatguard'); a.end()
check('what was added is taken in', 'For two tins' in a.text() and any(m['content'] == 'The person adds: I need two tins' for m in a.model.heard[-1]), a.text()); a.clean('pause')
# ---------- stop, at any point, within a second
def stopped(name, a, ready):
    a.until(ready); a.turn(.1); began = time.monotonic(); a.js('go.click();1'); a.until("!agentUI.live&&!busy"); took = time.monotonic() - began; n = len(a.town.got); a.turn(.5)
    check('stopped %s, after %.2f s' % (name, took), took < 1 and a.row()[2] == 'stopped' and len(a.town.got) == n and not a.agent.busy() and a.model.closed, (took, a.row()[:3])); a.clean('stop ' + name)
a = App(room('s1')); a.begin(TASK, 30., 'x'); stopped('while the model thinks', a, "agentUI.live?.status==='Thinking'")
a = App(room('s2')); a.begin(TASK, search('Quill tea'), 'x'); stopped('while the card is open', a, "document.querySelector('.workcard')"); check('and nothing had left', not a.town.got)
a = App(room('s3')); a.town.close(); a.town = T['Town'](TEA, slow=8); a.works.web = a.town.web; a.begin(TASK, search('Quill tea'), 'x'); a.until("document.querySelector('.workcard')"); a.press('Start', '.workcard'); stopped('while a website is slow', a, "agentUI.live?.status.startsWith('Asking')")
a = App(room('s4')); a.begin(TASK, 30., 'x'); a.until("agentUI.live?.status==='Thinking'"); a.turn(.2); check('what it is doing stands there once, not below the message box too', a.js("(document.querySelector('#chat').innerText.match(/Thinking…/g)||[]).length") == 1 and a.js('statusText.textContent') == 'Made-Up-4B · On this Mac', [a.js("document.querySelector('%s').innerText" % n) for n in ('#chat', 'footer')]); a.press('Pause', '#chatguard'); stopped('while it is paused', a, 'agentUI.live.paused')
a = App(room('s5')); (P(rooms.name) / 's5' / 'drafts').mkdir(exist_ok=True); (P(rooms.name) / 's5' / 'drafts' / 'd1.pdf').write_bytes(b'%PDF-1.4 made up'); a.store.stage(a.store.current, dict(id='d1', name='Big report.pdf', file='d1.pdf', ext='.pdf', kind='pdf', label='PDF'))
W_ = a.works.start.__globals__['WORK']['Work'].text_of.__globals__; real = W_['_of']; W_['_of'] = lambda n: dict(real(n), extracted=lambda *x: (time.sleep(20), ('', ''))[1]) if n == 'attachments.py' else real(n)
a.g['history'](); a.turn(.3); a.begin('Read Big report.pdf and sum it up.', [('read_file', dict(name='Big report.pdf'))], 'x'); stopped('while a large file is read', a, "agentUI.live?.steps[0]?.state==='working'")
check('the attached file left the message box and lies with the task under its own name', not a.store.staged() and (P('checkpoints') / str(a.row()[0]) / 'work' / 'Big report.pdf').is_file() and not P('drafts/d1.pdf').exists())
W_['_of'] = real; mark = 'endless-%d' % os.getpid(); a = App(room('s6')); a.begin('Count for me with a program.', [('run_python', dict(code='while True: pass  # ' + mark))], 'x'); a.until("document.querySelector('.workcard')"); running = lambda: subprocess.run(['pgrep', '-f', mark], capture_output=True).stdout; check('no program runs before the yes', not running()); check('its code is not in the line of the step', 'endless' not in a.js("document.querySelector('#chat').innerText") and 'First step: Running a small program' in a.js("document.querySelector('#chat .workcard').innerText"), a.text())
if not T['starts'](runpy.run_path(str(HERE / 'work.py'))['own_sandbox']()): stopped('at the card of a task with a program', a, "document.querySelector('.workcard')"); print('PARTIAL: NOT CHECKED: stopping while a program of the model runs, because none starts here')
else: a.press('Start', '.workcard'); a.until("agentUI.live?.steps[0]?.state==='working'&&!document.querySelector('.workcard')"); [a.turn(.1) for _ in range(50) if not running()]; check('the program runs', running()); stopped('while a program runs in the sandbox', a, "agentUI.live?.steps[0]?.state==='working'"); a.turn(.3); check('and the program has ended', not subprocess.run(['pgrep', '-f', mark], capture_output=True).stdout)
# after a stop it can go on
a = App(room('goon')); a.begin(TASK, search('Quill tea'), 30.); a.until("document.querySelector('.workcard')"); a.press('Start', '.workcard'); a.until("agentUI.live?.steps[0]?.state==='done'&&agentUI.live.status==='Thinking'"); a.press('Stop'); a.end(); a.steps = [read(tea), 'It costs €27.00.']
check('a stopped task offers to go on', a.press('Continue this task')); a.until("document.querySelector('.workcard')"); check('going on needs a new yes', 'Go on with this task?' in a.text(), a.text()); a.press('Go on', '.workcard'); a.end()
check('it went on with what it had', 'It costs €27.00.' in a.text() and any('Found by the search' in m['content'] for m in a.model.heard[0]) and [s['name'] for s in json.loads(a.row()[4])][:2] == ['work_search', 'work_page'], a.text())
# the files go with the task: the message before no longer offers them
a = App(room('moved')); a.begin('Write list.txt for me.', write('list.txt', 'one'), 30.); a.until("document.querySelector('.workcard')"); a.press('Start', '.workcard'); a.until("agentUI.live?.steps[0]?.state==='done'&&agentUI.live.status==='Thinking'"); a.press('Stop'); a.end(); a.until("document.querySelectorAll('.workresult details').length===1")
a.steps = ['It is in list.txt.']; a.press('Continue this task'); a.end(); a.until("document.querySelectorAll('.workresult details').length===1&&!document.querySelector('#chat .workresult')?.closest('section')?.nextElementSibling"); check('after going on a file stands only with the newest message', a.js("document.querySelectorAll('.workresult details').length") == 1, a.text()); a.clean('files that go along')
# ---------- a question of the task, answered in the chat
a = App(room('asks')); a.begin('How much tea do I need for the party?', 'For how many people is the party?'); a.end(); check('a question of the task stands there as one', a.row()[2] == 'asks' and 'has a question for you' in a.text(), a.text())
a.steps = [calc('30 * 3'), 'You need 90 g for 30 people.']; a.press('Answer', '.workresult'); a.begin('30 people, 3 g each', *a.steps, pick=False); a.end()
check('the answer goes to the same task', 'You need 90 g' in a.text() and 'How much tea' in a.model.heard[0][1]['content'] and any(m['role'] == 'assistant' and 'how many people' in m['content'] for m in a.model.heard[0]), a.text()); a.clean('a question')
# ---------- a result without backing is not given as one
a = App(room('held')); a.begin('What does the tea cost?', 'It costs €19.90.'); a.end(); check('a made-up figure is held back and said to be so', a.row()[2] == 'partly' and 'I could not' in a.text() and 'not everything is settled' in a.text() and 'The AI model wrote' not in a.text(), a.text())
# ---------- where such a task does not start
a = App(room('not')); a.case = dict(HARBOR_CASE='1'); a.begin(TASK, 'x'); a.turn(.5); check('not in a legal case, and the words stay in the box', not a.agent.busy() and a.js('q.value') == TASK and a.row() is None, a.row())
a.case = {}; a.store.db.execute('update rooms set temp=1 where id=?', (a.store.current,)); a.js('go.click();1'); a.turn(.5); check('not in a temporary chat', not a.agent.busy() and a.row() is None and not P('checkpoints').exists())
a = App(room('weak'))
for can, says in ((dict(tools=False), 'failed the tool test'), ({}, 'has not been tested with tools')):
    a.g['hub'].TESTED = dict(look=lambda k, m: dict(can=can)); a.said.clear(); a.begin(TASK, 'x'); a.turn(.4); check('not with a model that %s, and it says so' % says, not a.agent.busy() and a.row() is None and says in json.dumps([v for v in a.said if v.get('dev', {}).get('error')]) and a.js('q.value') == TASK, a.said[-2:])
for runtime in ('cloud', 'ollama', 'lmstudio'): check('not with a model of %s' % runtime, 'runs itself' in a.g['agents']['fit'](dict(runtime=runtime), dict(tools=True), 'Work'))
# ---------- the message is erased: so are its files and its state
a = App(room('erase')); a.begin('What is 12 times 13?', calc('12 * 13'), 'It is 156.'); a.end(); run = a.row()[0]; there_ = (P('checkpoints') / str(run) / 'work' / '.denbox-task.json').is_file(); a.agent.sweep({}); check('with the message everything of the task is erased', there_ and not (P('checkpoints') / str(run)).exists() and a.row() is None)
# ---------- the app is ended in the middle, for real, and starts anew in the same folder
home = room('restart'); p = subprocess.Popen([sys.executable, '-I', str(HERE / 'tests/test_workpage.py'), 'half', str(home)], stdout=-1, text=True, cwd=HERE); lines = []
for l in p.stdout:
    lines.append(l)
    if l.startswith('HALF'): break
os.kill(p.pid, signal.SIGKILL); p.wait(); check('the first half ran and was killed', lines and lines[-1].startswith('HALF') and p.returncode == -9, lines)
a = App(home); text = a.text(); check('after the restart the message says where it stopped', 'was closed before this task was finished. 2 steps were done' in text and 'interrupted' in text and not a.agent.busy() and not a.town.got, text)
a.steps = [calc('27.00 + 4.50'), write('tea.txt', '€31.50'), 'It costs €31.50 with delivery.']; check('it offers to go on', a.press('Continue this task')); a.until("document.querySelector('.workcard')"); check('nothing leaves or is written before a new yes', not a.town.got and 'Go on with this task?' in a.text(), a.text()); a.press('Go on', '.workcard'); a.end()
check('it goes on with what it had read, and finishes', 'It costs €31.50 with delivery.' in a.text() and not a.town.got and 'Smoky tea costs' in json.dumps(a.model.heard[0]) and a.row()[2] == 'done' and (P('checkpoints') / str(a.row()[0]) / 'work' / 'tea.txt').is_file(), a.text()); a.clean('restart')
print('PASS a task that DENBOX does alone, in the chat' if not wrong else '%d FAILED' % len(wrong)); os.chdir(HERE); sys.stdout.flush(); os._exit(bool(wrong))
