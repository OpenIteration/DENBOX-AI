"""Ordinary messages that need something current, sent in the ordinary message box: the real page in WebKit without a window, the real store.py, agent.py, turnroom.py, turn.py, gate.py and the
real DENBOX Browser on a made-up town of shops (chattown.py), with the lines of studio.py that join them. The model is played by test_turn.py's Player. Nothing leaves this Mac.
    build/runtime/bin/python3 -I tests/test_turnpage.py [folder for pictures]"""
import ast, datetime, json, os, pathlib, re, runpy, sys, tempfile, threading, time, traceback, types
P = pathlib.Path; HERE = P(__file__).resolve().parents[1]; sys.dont_write_bytecode = True; os.chdir(HERE); sys.path.insert(0, str(HERE / 'tests'))
import chattown, pagerig
BEGAN = time.monotonic(); STUDIO = (HERE / 'studio.py').read_text(); wrong = []; shots = P(sys.argv[1]).resolve() if sys.argv[1:] else None
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ' | %s' % (detail,)), flush=True); ok or wrong.append(name); return ok
source = (HERE / 'tests/test_turn.py').read_text(); part = next(n for n in ast.parse(source).body if isinstance(n, ast.ClassDef) and n.name == 'Player'); play = dict(json=json); exec(ast.get_source_segment(source, part), play); Player = play['Player']
refs = lambda *words: lambda d: dict(kind='open', refs=[r['ref'] for w in words for r in d.get('can_open', []) if w in r['title']])
WANTED = ('agentdone', 'putanswer', 'keepanswer', 'finish', 'lookup')


class Model:
    """In the place of the process that holds the model: the same way in (work.py, Model.ask)."""
    def __init__(self, player, stop, wait=0): self.player, self.stop, self.wait, self.closed = player, stop, wait, 0
    def ask(self, messages, limit, tools=None, heat=0, form=None, images=()):
        if self.wait and self.stop.wait(self.wait): raise runpy_work['Refused']('Stopped.')
        return dict(said=self.player(messages, limit, form, images), calls=[], tokens=5, cut=False)
    def close(self): self.closed += 1


class App:
    def __init__(self, home):
        self.town, self.opened, self.later_, self.line, self.wait = chattown.Town(late=250), [], [], [True], 0; os.chdir(home); (P(home) / 'browser').symlink_to(HERE / 'browser')   # as in the folder of the app
        store = self.store = runpy.run_path(str(HERE / 'store.py'))['Store'](); os.chdir(HERE)
        space, agents, gate, browse = (runpy.run_path(str(HERE / n)) for n in ('devspace.py', 'agent.py', 'gate.py', 'browse.py')); os.chdir(home)
        later = self.later = lambda f, *a: self.later_.append((f, a))
        emit = lambda v: later(self.say, v)
        def fromagent(v): later(self.g['agentdone'], *v['agent']['ended']) if 'ended' in v['agent'] else (self.news.append(v['agent']['news']) if v['agent'].get('news') else None, emit(v))
        def onmain(f):
            done, out = threading.Event(), []; later(lambda: (out.append(f()), done.set())); done.wait(20); return out[0]
        self.dev = space['Dev'](store.db, emit, lambda p: None); agent = self.agent = agents['Agent'](store.db, self.dev, fromagent, space['Problem'], onmain=onmain, far={}, gate=gate['Gate'], journal=gate['Journal']())
        global runpy_turn; room = runpy.run_path(str(HERE / 'turnroom.py')); runpy_turn = room['TURN']; self.news = []; panels = tempfile.mkdtemp(prefix='denbox-town-'); W = runpy.run_path(str(HERE / 'publicweb.py'))
        def web(): w = W['Web']([dict(name='Findwell', ask=self.town.find, host='findwell.example', general=True)]); w.clean = lambda a: str(a); return w
        self.turns = room['Turns'](agent, agents, web, lambda: browse['Window'](lambda e: None, test=panels, quiet=True), browse, lambda: store.prefs, lambda k, v: store.setting(k, v), self.opened.append, model=lambda stop, tell, born: Model(self.player, stop, self.wait), local=True, line=lambda: self.line[0], now=lambda: datetime.datetime(2026, 12, 30, 16, 30) + datetime.timedelta(seconds=time.monotonic() - BEGAN))
        nothing = lambda *a, **k: None
        self.g = dict(json=json, re=re, os=os, traceback=traceback, pathlib=pathlib, store=store, db=store.db, agent=agent, agents=agents, turns=self.turns, TURN=runpy.run_path(str(HERE / 'turn.py')), turnfit=room['fit'], Problem=space['Problem'], Trouble=space['Problem'], send=self.say, history=lambda: self.say(dict(store.packet(), route=None)), lookups={}, unsaved={},
                      caseenv=lambda: {}, boot=dict(safe=False), attachments=None, job=None, background=None, sweep=nothing, noteover=nothing, stopped=set(), answered_by={}, computing={}, stayed={}, breaker=types.SimpleNamespace(worked=nothing, failed=nothing), warm=None, talk=None, talkanswer=nothing, companion=nothing, AppHelper=types.SimpleNamespace(callAfter=nothing, callLater=nothing), answerwaiting=nothing, compute=None, cool=nothing, heat=nothing, powermode=lambda: ('', ''), perf=types.SimpleNamespace(remember=nothing))
        for n in ast.parse(STUDIO).body:
            if isinstance(n, ast.FunctionDef) and n.name in WANTED: exec(compile(ast.get_source_segment(STUDIO, n), 'studio.py', 'exec'), self.g)
        self.page = pagerig.Page(self.hear, store.packet()); self.page.js("window.errors=[];addEventListener('error',e=>errors.push(e.message));addEventListener('unhandledrejection',e=>errors.push(String(e.reason)));1")
    def say(self, v): self.page.say(v)
    def hear(self, page, x):
        a = x['action']
        if a == 'agent': self.dev.answer(x.get('id'), lambda: self.turns.do(x['op'], x.get('args') or {}) if x['op'] in self.turns.OPS else self.agent.decide(x['args']['ask'], x['args']['ok'], x['args'].get('always'), x['args'].get('note', '')) if x['op'] == 'decide' else self.agent.view(), {})
        elif a == 'stop': self.agent.stop()
        elif a == 'ask': self.ask(x)
        elif a == 'copy': self.copied = x['text']
    def ask(self, x):
        """What studio.py does with a message up to the worker, and what the worker says about it here: self.needs."""
        i, attached = self.store.submit(x['q'], None, [], [], None); model = dict(runtime='bundled', kind='text')
        offer = self.g['lookup'](x['q'], i, None, model, dict(name='Made up'), {}, attached, [], False); self.offer = offer; self.g['job'] = p = object(); self.g['history']()
        if not offer or not offer['kinds']: return self.later(self.g['finish'], p, i, dict(answer='A plain answer.', stats=None))
        assert self.needs in offer['kinds'], (self.needs, offer); self.later(self.g['finish'], p, i, dict(answer='', handoff=self.needs, _rc=0))
    def turn(self, s=.02):
        end = time.monotonic() + s
        while True:
            self.page.turn(.01)
            while self.later_: f, a = self.later_.pop(0); f(*a)
            if time.monotonic() >= end: return
    def until(self, code, s=25):
        end = time.monotonic() + s
        while not self.page.js('!!(' + code + ')'):
            if time.monotonic() > end: print('     waited in vain for', code, '|', self.text()[-900:]); return False
            self.turn()
        return True
    def text(self): return self.page.js("document.querySelector('#chat').innerText")
    def send(self, text, needs, player, wait=0): self.needs, self.player, self.wait = needs, player, wait; self.page.js('q.value=%s;q.oninput();go.click();1' % json.dumps(text)); self.turn(.1)
    def press(self, label): return self.page.js("(()=>{let b=[...document.querySelectorAll('#chat button')].filter(b=>(b.innerText.trim()||b.title)===%s&&!b.disabled).at(-1);b?.click();return !!b})()" % json.dumps(label))
    def end(self): ok = self.until("!agentUI.live&&!busy&&document.querySelector('#thread>section:last-of-type .assistant')?.innerText.length>12"); self.turn(.2); return ok
    def last(self, what): return self.page.js("[...document.querySelectorAll('#thread>section')].at(-1).querySelector(%s)?.innerText||''" % json.dumps(what))
    def picture(self, name):
        if shots: shots.mkdir(exist_ok=True); self.turn(.3); (shots / (name + '.tiff')).write_bytes(self.page.picture())


runpy_work = runpy.run_path('work.py'); rooms = tempfile.TemporaryDirectory(); a = App(rooms.name); town = a.town
try:
    # a plain message: no question, no page, no other look
    a.send('Explain how search engines work.', 'answer', None); a.end(); check('a plain message is answered as always', a.offer == dict(kinds=[]) and 'A plain answer.' in a.text() and not town.got, a.text())
    # the charger, with the yes for the web in the message itself
    steps = lambda: [dict(kind='search', words='Lark 14 R2 charger San Francisco'), refs('Lark support', 'Market', 'Bay'), refs('Mission', 'Pine')]
    a.send(chattown.Q.replace('this laptop', 'my Lark 14 R2'), 'web', Player(steps()), wait=.25); a.until("document.querySelector('#chat .turnask')"); text = a.text()
    check('it asks once, in the message, with the words that go out and to whom', all(w in text for w in ('Look this up on the web?', 'Lark 14 R2 charger San Francisco', 'Findwell', 'signed in nowhere')) and not town.got, text); a.picture('1-asks')
    check('no panel and no card of a task', a.page.js("!document.querySelector('.workcard')&&!comp.on")); a.press('Look it up'); a.until("document.querySelector('.turnfound li')"); check('what is found stands there before the answer', any(w in a.last('.turnfound') for w in ('65 W', 'Market', 'Bay Outlet')), a.text()); a.picture('2-works'); a.end(); text = a.last('.assistant')
    check('one message, one answer', a.page.js("document.querySelectorAll('#thread>section').length") == 2)
    check('the answer compares the offers', 'Market Street' in text and '$84.72' in text and 'Bay Outlet' in text and '45 W' in text, text)
    check('each sentence with a fact has the number of its source', a.page.js("[...document.querySelectorAll('.turnclause')].filter(c=>/\\$/.test(c.innerText)).every(c=>c.querySelector('.turnmark'))"))
    a.page.js("document.querySelector('.turnmark').click();1"); a.turn(.2); s = a.last('.turnsources'); check('a number opens the words that were read', '“' in s and ('Total $84.72 including tax' in s or '65 W over USB-C' in s) and 'sources · checked at' in s, s); a.picture('3-answer')
    check('nothing of a task report is drawn', 'Report written' not in a.text() and 'In Mac apps' not in a.text() and 'On the web ·' not in a.text(), a.text())
    a.page.js("[...document.querySelectorAll('#thread>section')].at(-1).querySelector('.tools button').click();1"); a.turn(.2); check('a copy has the sources', 'Sources:\n1. ' in a.copied and '(checked at' in a.copied and '**' not in a.copied.split('Sources')[1], a.copied)
    # “What if I already have the cable?”
    n = len(town.got); a.send('What if I already have the cable?', 'earlier', Player()); a.end(); text = a.last('.assistant'); check('the next message goes on with what is known, and asks nothing of the web', 'earlier' in a.offer['kinds'] and len(town.got) == n and '$79.10' in text, text)
    # “Watch this for 15 minutes and tell me if it drops below $80”: which one, until when, a change in the same message, Stop
    WATCH = a.turns.watches; for_real = runpy_turn['LATER']['terms'].__globals__; for_real['OFTEN'] = for_real['SELDOM'] = 1
    a.send('Watch this for 15 minutes and tell me if it drops below $80.', 'watch', Player()); a.until("document.querySelector('.turnask')"); text = a.last('.turnask'); check('it asks which one, the recommended first', 'watch' in a.offer['kinds'] and 'Which one' in text and text.index('Market Street') < text.index('Pine Street'), text)
    a.page.js("[...document.querySelectorAll('.turnask button')].find(b=>/Market Street/.test(b.innerText)).click();1"); a.end(); a.until("document.querySelector('.turnwatch')"); text = a.last('.assistant'); check('it says what it watches, until when, and that it only looks', 'Market Street: $84.72 now' in text and 'below $80.00' in text and 'Watching until 4:45 pm' in text and 'Nothing is ordered or reserved' in text and a.page.js("[...document.querySelectorAll('.turnwatch button')].some(b=>/Stop watching/.test(b.innerText))"), text); a.picture('5-watch')
    n = a.page.js("document.querySelectorAll('#thread>section').length"); town.prices['market'] = '$78.10'; a.until("/78\\.10/.test(document.querySelector('.turnwatch').innerText)"); text = a.last('.turnwatch'); a.turn(1.5); got = len(town.got); a.turn(1.5)
    check('the fall is told in the same message, once, and it stops looking', '$78.10 at' in text and 'no longer watch' in text and a.news == ['Market Street: $78.10 now.'] and len(town.got) == got and not WATCH.on and a.page.js("document.querySelectorAll('#thread>section').length") == n, (text, a.news)); check('nothing was ordered', not town.sent); a.picture('6-fell')
    a.send('Watch the Pine Street price', 'watch', Player()); a.end(); a.until("document.querySelector('#thread>section:last-of-type .turnwatch')"); check('one that is named is not asked about', len(WATCH.on) == 1 and 'Pine Street' in a.last('.assistant'), a.text()[-400:]); a.press('Stop watching'); a.until("/You stopped this/.test(document.querySelector('#thread>section:last-of-type .turnwatch').innerText)"); a.turn(1.2); got = len(town.got); a.turn(1.5); check('Stop watching ends it: nothing goes out any more', not WATCH.on and len(town.got) == got, len(town.got) - got)
    i = a.store.db.execute('select max(id) from turns').fetchone()[0]; info = json.loads(a.store.db.execute('select stats from turns where id=?', (i,)).fetchone()[0]); info['watch'].update(state='on', until=a.turns.now().timestamp() + 60, at=a.turns.now().timestamp() - 600, gaps=[]); a.store.db.execute('update turns set stats=? where id=?', (json.dumps(info), i)); a.store.db.commit(); a.turns.resume(); a.g['history'](); a.until("/Nobody looked between/.test(document.querySelector('#thread>section:last-of-type .turnwatch').innerText)"); check('after the app was opened again it goes on, and the time in between is named', len(WATCH.on) == 1, a.last('.turnwatch'))
    check('“stop watching” as a message ends it', a.turns.ends('Stop watching') == 'I no longer watch Pine Street.' and not WATCH.on and a.turns.ends('Stop watching') == ''); town.prices['market'] = '$84.72'; a.turn(1)
    # no internet: said plainly, goes on by itself
    a.line[0] = False; a.send('Is the Lark 14 R2 support page still there?', 'web', Player([dict(kind='search', words='Lark 14 R2'), refs('Lark support')])); a.until("document.querySelector('.turnask')")
    if 'Look this up' in a.text().split('support page still there?')[-1]: a.press('Look it up'); a.until("/no internet connection/.test(document.querySelector('.turnask')?.innerText)")
    text = a.last('.turnask'); check('without internet it says so and what to do', 'There is no internet connection. Connect this Mac to the internet, and I go on by myself.' in text and 'Answer without the internet' in text, text); a.picture('4-offline')
    a.line[0] = True; ok = a.end(); check('it goes on by itself when the connection is back', ok and '65 W' in a.last('.assistant'), a.text()[-500:])
    # Always, then Stop in the middle
    a.send('What does the newest Lark 14 R2 need?', 'web', Player([dict(kind='search', words='Lark 14 R2'), refs('Lark support')])); a.until("document.querySelector('.turnask')"); a.press('Always look things up for my messages'); a.end(); text = a.last('.assistant'); check('a new question starts anew, without the offers and limits of the one before', '65 W' in text and '$' not in text, text); check('“Always” is kept', a.store.prefs.get('chat.web') == 'Always', a.store.prefs)
    a.send('Is Pine Street open now?', 'web', Player([dict(kind='search', words='charger')] * 9), wait=20); a.until("busy&&agentUI.live"); n = len(town.got); check('with “Always” nothing is asked', not a.page.js("!!document.querySelector('.turnask')")); began = time.monotonic(); a.page.js("post('stop');1"); a.until("!agentUI.live&&!busy&&/Stopped/.test(document.querySelector('#thread>section:last-of-type .assistant').innerText)"); took = time.monotonic() - began
    check('Stop ends it at once (%.1f s)' % took, took < 3 and 'Stopped' in a.last('.assistant') and len(town.got) == n, a.last('.assistant'))
    check('a stopped message can be edited and asked again, like any other', a.page.js("(()=>{let t=[...document.querySelectorAll('#thread>section')].at(-1).querySelector('.tools');return !!t.querySelector('[data-retry]')&&!/Continue this task/.test(t.innerText)})()"))
    check('a message about offline work never offers the web', (a.send("Don't go online. What is the latest Lark?", 'answer', None), a.end(), a.offer)[-1] is None)
    e = a.page.js('JSON.stringify(errors)'); check('no error on the page', e == '[]', e)
finally:
    a.agent.stop(); a.turns.close(); town.close(); os.chdir(HERE); rooms.cleanup()
print('TURNPAGE ' + ('FAIL: ' + '; '.join(wrong) if wrong else 'PASS')); sys.exit(bool(wrong))
