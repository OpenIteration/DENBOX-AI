"""Work in apps from an ordinary message: the real page in WebKit without a window, the real store.py and the lines of studio.py that make a sentence into a task (compturn, compcard, compgo, restturn, restover, comptask).
The task itself, the model and the helper are played here; their rules are tested in tests/test_compcontrol.py and tests/test_skydive.py.    build/runtime/bin/python3 -I tests/test_comppage.py [folder for pictures]"""
import ast, json, os, pathlib, runpy, sys, tempfile, threading, time, traceback, types
HERE = pathlib.Path(__file__).resolve().parents[1]; SHOTS = pathlib.Path(sys.argv[1]).resolve() if sys.argv[1:] else None; os.environ['DENBOX_NO_KEYCHAIN'] = '1'; os.chdir(HERE); sys.path.insert(0, str(HERE / 'tests')); import pagerig
SOURCE = (HERE / 'studio.py').read_text(); bad = 0; ns = types.SimpleNamespace
def check(name, ok, d=''):
    global bad; print('PASS ' if ok else 'FAIL ', name, '' if ok else '| ' + str(d)[:900], flush=True); bad += not ok
OPEN = [dict(name='Notes', bundle='com.apple.Notes', path='/System/Applications/Notes.app', pid=11), dict(name='Calculator', bundle='com.apple.calculator', path='/System/Applications/Calculator.app', pid=12), dict(name='Safari', bundle='com.apple.Safari', path='/Applications/Safari.app', pid=13)]
class Problem(Exception): pass
class Desk:
    """What the app has around the lines that are tested."""
    def __init__(self, home):
        self.access, self.why, self.route, self.asked, self.later_, self.no, self.sent, self.ended = True, '', '', [], [], '', [], []; os.chdir(home)
        store = self.store = runpy.run_path(str(HERE / 'store.py'))['Store'](); store.setting('setup.done', '1'); os.chdir(HERE); me = self
        comps, control = runpy.run_path('compcontrol.py'), runpy.run_path('control.py'); comps['choices'].__globals__['installed'] = lambda *a: []
        class Agent:
            run = None
            def busy(self): return bool(self.run)
            def start(self, task, mode, app=None, commands=False): self.run = dict(id=7, task=task, mode=mode, app=app, guided=True, who='Qwen3-VL-4B', steps=[], saved=[]); me.asked.append(('start', task, app['bundle']))
            def link(self, i): self.run['turn'] = i; me.later_.append((lambda: me.later_.append((me.push, ())), ()))   # agent.py tells the page as soon as it works
            def view(self): return dict(runs=[], live=me.live() if self.run else None, repeats=[], keep=None)
            def stop(self): me.asked.append(('stop',))
        agent = self.agent = Agent(); self.waiting = None; self.paused = False
        def later(f, *a): self.later_.append((f, a))
        def send(v): self.sent.append(v); self.page.say(v)
        g = self.g = dict(json=json, os=os, threading=threading, traceback=traceback, store=store, db=store.db, agent=agent, comps=comps, control=control, boot=dict(safe=False), caseenv=lambda: {}, job=None, measuring={}, quitting=None, typed={}, Problem=Problem, AppHelper=ns(callAfter=later), send=send,
            openapps=lambda: [dict(a) for a in OPEN], frontfirst=lambda apps: apps, appwin=ns(ask=lambda op, stop, **k: dict(access=self.access, screen=True), close=lambda: None), history=lambda: self.page.say(dict(store.packet(), route=None)), keepanswer=lambda i, *row: self.put(i, row),
            routes=ns(tried=set(), env=lambda r: {}, decide=lambda *a, **k: dict(key='small', name='Qwen3-VL-4B', source='app', about='the model of this app', why=self.route, fit='', model=dict(key='small', runtime='bundled'))), hub=ns(active=lambda: {}, trouble=lambda: 'No AI model can answer yet.', ENGINE=dict(own=lambda r: True), TESTED=dict(look=lambda k, m: dict(can=dict(commands=True)))),
            agents=dict(guided=lambda m, can: self.why), rests=ns(busy=None, outcome=lambda: '8 copies are in the folder “receipts, renamed”.'), restdesk=runpy.run_path('restdesk.py'), TURN=None)
        for n in ast.parse(SOURCE).body:
            if isinstance(n, ast.FunctionDef) and n.name in ('comptask', 'compno', 'compable', 'comproute', 'compstart', 'compcard', 'compturn', 'compgo', 'restturn', 'restover', 'agentchat', 'screenapps'): exec(compile(ast.get_source_segment(SOURCE, n), 'studio.py', 'exec'), g)
        self.page = pagerig.Page(self.hear, store.packet(), (1180, 900)); self.page.js("addEventListener('error',e=>(window.errs=window.errs||[]).push(e.message));addEventListener('unhandledrejection',e=>(window.errs=window.errs||[]).push(String(e.reason)));1")
    def put(self, i, row): self.store.db.execute('update turns set response=?,stats=? where id=?', (row[0], row[2], i)); self.store.db.commit()
    def live(self): r = self.agent.run; return dict(id=7, folder='', task=r['task'], status='Planning', stream='', steps=r['steps'], waiting=self.waiting, saved=[], mode='Computer', turn=r.get('turn'), app=r['app']['name'], guided=True, model=r['who'], paused=self.paused, byhand=False, guard=None)
    def push(self): self.page.say(dict(agent=dict(live=self.live()))); self.turn()
    def end(self, answer, state='done', met='yes'):
        r, self.agent.run, self.waiting, self.paused = self.agent.run, None, None, False; self.put(r['turn'], (answer, None, json.dumps(dict(run=7, mode='Computer', state=state, steps=2, guided=1, noted=[], model='Qwen3-VL-4B')))); self.g['history'](); self.page.say(dict(agent=dict(done=7, met=met))); self.turn(.2)
    def hear(self, page, x):
        a, ok = x.get('action'), lambda v: page.say(dict(dev=dict(id=x['id'], ok=v)))
        if a == 'ask': self.ask(x)
        elif a == 'hands': self.asked.append(('hands', x['op'])); self.access = self.access or x['op'] == 'ask'; ok(dict(access=self.access, screen=True))
        elif a == 'models' and x.get('op') == 'controls': self.asked.append(('test', (x.get('args') or x).get('key'))); self.why = ''; ok(dict(installed=[], downloads=[], notice='Passed. This model can do tasks.'))
        elif a == 'rest': ok(dict(id='', state='', items=[], learned=[], earlier=[], dictate=True, no='', apps=[]))
        elif a == 'agent':
            op, args = x['op'], x.get('args') or {}; self.asked.append((op, args))
            try:
                if op in ('compgo', 'restover'): ok(self.g[op](args))
                elif op == 'decide': self.waiting = None; ok(True); self.later_.append((self.push, ()))
                elif op in ('pause', 'takeover'): self.paused = op == 'takeover' or bool(args.get('on')); ok(self.agent.view()); self.later_.append((self.push, ()))
                elif op == 'run': ok(dict(id=7, mode='Computer', state='done', steps=[dict(n=1, name='plan', title='The plan: 5 steps in Calculator', target='', said='', state='done', detail='1. Press “2”')], answer='168', noted=[]))
                else: ok(self.agent.view())
            except Problem as e: page.say(dict(dev=dict(id=x['id'], error=str(e))))
    def ask(self, x):
        """The lines of studio.py for a message that names a task, in short."""
        if not x.get('plain') and (task := self.g['comptask'](x['q'])): return self.g['compturn'](task)
        if not x.get('plain') and self.g['restdesk']['wanted'](x['q']): return self.g['restturn'](x['q'])
        self.asked.append(('message', x['q'], x.get('replace'))); i, _ = self.store.submit(x['q'], x.get('replace'), [], [], None); self.put(i, ('A plain answer.', None, '')); self.g['history']()
    def turn(self, s=.06):
        end = time.monotonic() + s
        while True:
            self.page.turn(.01)
            while self.later_: f, a = self.later_.pop(0); f(*a)
            if time.monotonic() >= end: return
    def until(self, code, s=8):
        end = time.monotonic() + s
        while not self.page.js('!!(' + code + ')'):
            if time.monotonic() > end: print('     waited in vain for', code, '|', self.text()[-500:]); return False
            self.turn(.02)
        return True
    def text(self): return self.page.js("document.querySelector('#thread>section:last-of-type')?.innerText||''")
    def say(self, text): self.page.js('q.value=%s;q.oninput();go.click();1' % json.dumps(text)); self.turn(.3)
    def press(self, label): got = self.page.js("(()=>{let b=[...document.querySelectorAll('#thread>section:last-of-type button,#chatguard button,#menu button')].filter(b=>(b.innerText.trim()||b.title)===%s&&!b.disabled).at(-1);b?.click();return !!b})()" % json.dumps(label)); self.turn(.3); return got
    def count(self): return self.page.js("document.querySelectorAll('#thread>section').length")
    def shot(self, name):
        if SHOTS: SHOTS.mkdir(parents=True, exist_ok=True); self.turn(.3); rep = pagerig.AppKit.NSBitmapImageRep.imageRepWithData_(self.page.picture()); (SHOTS / (name + '.png')).write_bytes(bytes(rep.representationUsingType_properties_(pagerig.AppKit.NSBitmapImageFileTypePNG, {})))

home = tempfile.TemporaryDirectory(); d = Desk(home.name); js = d.page.js; starts = lambda: [a for a in d.asked if a[0] == 'start']
check('there is no button and no panel for it', js("!document.getElementById('compButton')&&!document.querySelector('footer #comp')&&!/Computer use/.test(composerBox.innerText)"))
# ---- a sentence that names its app
d.say('Multiply 24 by 7 in Calculator'); d.until("agentUI.live?.guided"); check('the sentence is a message, and its task has begun', d.count() == 1 and starts() == [('start', 'Multiply 24 by 7 in Calculator', 'com.apple.calculator')] and 'Multiply 24 by 7' in d.text(), (d.asked, d.text()))
d.waiting = dict(ask=1, kind='step', title='Do these steps?', facts=[['App', 'Calculator']], sent='1. Press “2”\n2. Press “4”\n3. Press “Multiply”\n4. Press “7”\n5. Press “Equals”', yes='Allow these steps', always='Ask me at each step instead', note=''); d.push()
check('the plan is asked about in the message itself', 'Do these steps?' in d.text() and 'Press “Equals”' in d.text() and not [a for a in d.asked if a[0] == 'decide'], d.text()); d.shot('comp-plan')
check('Pause, Take over and Stop are in sight', js("[...chatguard.querySelectorAll('button')].map(b=>b.innerText.trim()).join()") == 'Pause,Take over' and js("composerState()") == 'GENERATING', js('chatguard.innerText'))
check('the yes goes to the app once', d.press('Allow these steps') and len([a for a in d.asked if a[0] == 'decide' and a[1]['ok'] is True]) == 1, d.asked[-3:])
d.press('Take over'); check('Take over pauses it', d.paused and 'Continue' in js('chatguard.innerText') and not js("!!document.getElementById('comptake')"), js('chatguard.innerText'))
d.end('168\n\nChecked: the display shows 168.'); check('the result stands in the same message, and is announced', d.count() == 1 and '168' in d.text() and 'finished' in js('announce.textContent'), (d.text(), js('announce.textContent'))); d.shot('comp-done')
check('its words can be used again, without a mode', d.press('Use these words again') and js('q.value') == 'Multiply 24 by 7 in Calculator' and not js('agentFor'))
# ---- what is missing is asked for in the message, and then it goes on by itself
d.access = False; d.say('Multiply 3 by 5 in Calculator'); d.until("document.querySelector('.compask')"); check('without the permission of macOS it says so, and nothing starts', 'macOS does not allow DENBOX Control yet' in d.text() and len(starts()) == 1 and d.count() == 2, d.text()); d.shot('comp-access')
d.press('Ask macOS'); d.until("agentUI.live?.guided"); check('allowed there, it goes on in the place of that message', len(starts()) == 2 and d.count() == 2 and 'macOS does not allow' not in d.text(), (d.asked[-4:], d.text())); d.end('15')
d.why = 'This model has not been tested for tasks on this Mac.'; d.say('Multiply 4 by 5 in Calculator'); d.until("document.querySelector('.compask')"); check('an untested model says so', 'has not been tested' in d.text() and len(starts()) == 2, d.text())
d.press('Test it now'); d.until("agentUI.live?.guided"); check('it is tested when asked, and then it goes on', ('test', 'small') in d.asked and len(starts()) == 3 and d.count() == 3, d.asked[-4:]); d.end('20')
d.route = 'This model is not on this Mac any more.'; d.say('Multiply 4 by 6 in Calculator'); d.until("document.querySelector('.compask')"); check('no model: it leads to the choice', 'not on this Mac any more' in d.text() and js("/Choose a model/.test(document.querySelector('.compask').innerText)"), d.text()); d.route = ''; d.press('Go on'); d.until("agentUI.live?.guided"); d.end('24')
# ---- no app named: the person chooses it; only apps that are allowed
d.say('Computer use, make the text bigger'); d.until("document.querySelector('.compask')"); t = d.text(); check('without an app it asks which one, the open ones first, never a browser', 'In which app' in t and 'Notes' in t and 'Calculator' in t and 'Safari' not in t and len(starts()) == 4, t); d.shot('comp-which')
i = js("+thread.lastElementChild.id.slice(1)"); d.press('Notes'); d.until("agentUI.live?.guided"); check('the chosen app is the one it works in', starts()[-1] == ('start', 'make the text bigger', 'com.apple.Notes'), starts()); d.end('The text is bigger.')
try: d.g['compgo'](dict(turn=i)); ok = False
except Problem: ok = True
check('a button of a message that is gone starts nothing', ok)
d.say('Computer use, sort the list'); d.until("document.querySelector('.compask')"); i = js("+thread.lastElementChild.id.slice(1)")
try: d.g['compgo'](dict(turn=i, app='com.apple.Safari')); ok = False
except Problem: ok = True
check('an app that is never available cannot be chosen by the page either', ok and len(starts()) == 5)
d.press('Answer as a message'); check('one button makes it a message after all', d.asked[-1][0] == 'message' and 'sort the list' in d.asked[-1][1] and 'A plain answer.' in d.text(), (d.asked[-1], d.text()))
n = d.count(); d.say('How do I multiply numbers?'); check('an ordinary question stays one', 'A plain answer.' in d.text() and len(starts()) == 5 and d.count() == n + 1)
# ---- “Do the rest” opens from its own words
d.say('Do the rest'); d.until("comp.on&&comp.turn&&document.querySelector('#thread>section:last-of-type #comp')"); check('“Do the rest” opens in its message', 'Choose files' in d.text() and js("compEl.closest('section').id==='t'+comp.turn"), d.text()); d.shot('rest-start')
d.g['history'](); d.turn(.2); check('it stays there when the chat is drawn again', js("document.querySelectorAll('#comp').length===1&&!!document.querySelector('#thread>section:last-of-type #comp')"))
d.g['rests'].busy = dict(copying=True); js("document.getElementById('compclose').click();1"); d.turn(.3); check('while copies are made it stays open and says so', 'copies are being made' in d.text() and js('comp.on'), d.text()); d.g['rests'].busy = None; js("document.getElementById('compclose').click();1"); d.turn(.3); check('closed, the message says what came of it', '8 copies are in the folder “receipts, renamed”' in d.text() and not js("!!document.getElementById('comp')"), d.text())
check('every control has a name', js("[...document.querySelectorAll('#thread button')].every(n=>(n.getAttribute('aria-label')||n.innerText||n.title||'').trim())"))
errs = js("(window.errs||[]).join(' | ')"); check('no error on the page', not errs, errs); print(('FAIL' if bad else 'PASS') + ' tasks from ordinary messages' + (': %d wrong' % bad if bad else '')); sys.stdout.flush(); os._exit(bool(bad))
