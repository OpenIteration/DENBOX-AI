"""A made page (a game, a tool) that never stops: the window comes back by itself without it, and a chat can always be opened again. The real page in WebKit without a
window (pagerig.py) with the app's own check from studio.py; only the page process of this test is ended. The store is made up here."""
import ast, copy, json, os, pathlib, runpy, signal, sys, tempfile, time
import AppKit, WebKit, objc
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []; SRC = (HERE / 'studio.py').read_text()
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); os.chdir(HERE); room = S.current
S.db.execute("insert into turns(id,room,slot,question,response,files) values(1,?,1,'A guessing game','Here it is','[\"game-1.html\"]')", (room,)); S.db.execute("insert into rooms(id,title,project,updated) values(9,'Another','',1)"); S.db.execute("insert into turns(id,room,slot,question,response,files) values(2,9,2,'More','Here','[\"note-2.txt\"]')"); S.db.commit()
LOOP = '<script>let n;while(n!==7){n=parseInt(prompt("Guess"))}</script>'; GOOD = '<p>game</p>'; code = {'game-1.html': GOOD, 'game-3.html': GOOD}
def artifact(n): f = pathlib.Path(T.name) / n; f.write_text('<!doctype html><html><body>' + code[n] + '</body></html>'); return f
url = lambda n: 'denbox-page://chat/' + n
def state(here=room, *more, answer='Here it is'):
    S.current = here; s = json.loads(json.dumps(S.packet()))
    for n in more: r = copy.deepcopy(s['rows'][-1]); r[0], r[2], r[3] = n, answer, json.dumps(['game-%d.html' % n]) if answer else '[]'; s['rows'].append(r)
    return s
asked = []
def app(page, x):
    if x['action'] == 'preview': asked.append(x['name']); page.say(dict(name=x['name'], url=url(x['name']) if x['name'] in code else 'data:text/plain;base64,aGk='))
notes = []; space = dict(A=AppKit, W=WebKit, objc=objc, artifact=artifact, os=os, time=time, pageends=[], shown=[(HERE / 'built.html').read_text()], dev=type('Dev', (), dict(unsaved=0, edited=0, shut=staticmethod(lambda: None))), keeptyped=lambda: None, reopen=lambda n: notes.append('reopen'), AppHelper=type('H', (), dict(callLater=staticmethod(lambda s, f: later.append((time.monotonic() + s / 10, f)))))); later = []
found = [n for n in ast.parse(SRC).body if isinstance(n, ast.FunctionDef) and n.name in ('madecheck',) or isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'made']
for n in found: exec(ast.get_source_segment(SRC, n), space)
parts = [ast.get_source_segment(SRC, f) for n in ast.parse(SRC).body if isinstance(n, ast.ClassDef) and n.name == 'Controller' for f in n.body if isinstance(f, ast.FunctionDef) and f.name.startswith('webView')]
exec('class MadeRules(A.NSObject):\n' + '\n'.join(' ' + s for s in parts), space); rules = space['MadeRules'].alloc().init()
exec(next(ast.get_source_segment(SRC, n) for n in ast.parse(SRC).body if isinstance(n, ast.ClassDef) and n.name == 'Pages').replace('class Pages', 'class MadePages'), space); serve = space['MadePages'].alloc().init(); serve.scripts = True
def turn(p, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        p.turn(.02)
        for x in [x for x in later if x[0] <= time.monotonic()]: later.remove(x); x[1]()
def answers(p, seconds=4):
    got = []; p.view.evaluateJavaScript_completionHandler_('1', lambda v, e: got.append(v)); end = time.monotonic() + seconds
    while not got and time.monotonic() < end: p.turn(.02)
    return got == [1]
p = Page(app, state(), made=serve); space['view'] = p.view; p.view.setNavigationDelegate_(rules); p.turn(.3)
check('opening a chat does not start its page by itself', not asked, asked); check('its button is there', p.js("[...thread.querySelectorAll('.file')].some(b=>b.innerText.includes('game-1.html'))")); p.js("[...thread.querySelectorAll('.file')].find(b=>b.innerText.includes('game-1.html')).click();1"); p.turn(.3); check('and starts it', p.js("!!preview.querySelector('iframe')"))
p.say(state(9)); p.turn(.3); check('a text file of another chat is shown as before', 'hi' in p.js('preview.innerText')); p.say(state()); p.turn(.3); check('back in the first chat nothing of the other one is left in the side panel', 'hi' not in p.js("right.hidden?'':preview.innerText"), p.js('preview.innerText'))
asked.clear(); p.say(state(room, 3, answer=None)); p.turn(.2); p.say(state(room, 3)); p.turn(.4); check('a page that has just been made appears by itself', asked == ['game-3.html'] and p.js("!!preview.querySelector('iframe')"), asked)
if found:
    space['madecheck']('game-3.html'); turn(p, 3); check('a page that behaves stays, and the window with it', p.js("!!preview.querySelector('iframe')") and answers(p) and later); p.js('newChat();workspace(false);thread.replaceChildren();preview.replaceChildren();1'); turn(p, 1.2); check('no page open: nobody asks any more', not later, len(later)); space['madecheck']('game-3.html'); space['madecheck']('game-3.html'); check('and never twice at a time', len(later) == 1, len(later)); turn(p, 1.2)
code['game-1.html'] = LOOP; p.say(state()); p.turn(.3); p.type('Half a thought'); p.turn(.1); p.heard.clear(); p.js("setTimeout(()=>loadFile('game-1.html'),50);1"); p.turn(.6); check('(the endless page really stops the window)', not answers(p, 2))
if found:
    space['madecheck']('game-1.html'); turn(p, 6); check('the window comes back by itself', any(x['action'] == 'load' for x in p.heard) and answers(p)); p.turn(.5); check('without the page', not p.js("!!document.querySelector('iframe')")); check('the app says what happened and what to do', 'game-1.html' in space['made']['note'] and 'saved' in space['made']['note'], space['made']['note'])
q = Page(app, state(), made=serve); q.turn(.5); check('opened again: the chat is there and reacts', answers(q) and q.js('rows.length') == 1)
later.clear(); T.cleanup(); print('PASS a made page that never stops' if not wrong else '%d FAILED' % len(wrong)); sys.stdout.flush(); [os.kill(v.view._webProcessIdentifier(), signal.SIGKILL) for v in (p, q) if v.view._webProcessIdentifier() > 0]; sys.exit(bool(wrong))
