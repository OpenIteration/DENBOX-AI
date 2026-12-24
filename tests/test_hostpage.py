"""The window keeps its page: after Reload of macOS's own menu, and when the process that draws it ends. The app's own rules from studio.py with the real page in
WebKit without a window (pagerig.py). Only the page process of this test is ended."""
import ast, json, os, pathlib, runpy, signal, sys, tempfile, textwrap, time
import AppKit, WebKit, objc
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []; SRC = (HERE / 'studio.py').read_text()
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); STORE = runpy.run_path(str(HERE / 'store.py'))['Store'](); STORE.db.execute("update rooms set draft='Half a letter' where id=?", (STORE.current,)); STORE.db.commit(); STATE = json.loads(json.dumps(STORE.packet())); os.chdir(HERE)
NAMES = ('webView_decidePolicyForNavigationAction_decisionHandler_', 'webViewWebContentProcessDidTerminate_', 'showpage'); space = dict(A=AppKit, W=WebKit, time=time, pageends=[], shown=[(HERE / 'built.html').read_text()], dev=type('Dev', (), dict(unsaved=2, shut=staticmethod(lambda: shut.append(1)))), keeptyped=lambda: kept.append(1)); kept = []; shut = []
for n in ast.parse(SRC).body:
    if isinstance(n, ast.FunctionDef) and n.name in NAMES: exec(ast.get_source_segment(SRC, n), space)
parts = [ast.get_source_segment(SRC, f) for n in ast.parse(SRC).body if isinstance(n, ast.ClassDef) and n.name == 'Controller' for f in n.body if isinstance(f, ast.FunctionDef) and f.name in NAMES]
exec('class HostRules(A.NSObject):\n' + '\n'.join(' ' + s for s in parts), space); rules = space['HostRules'].alloc().init()
p = Page(None, STATE); p.view.setNavigationDelegate_(rules); there = lambda: p.js("document.title+'|'+(typeof receive)+'|'+(document.querySelector('#q')||{}).value")
WHOLE = 'DENBOX AI|function|Half a letter'; check('the page is there', there() == WHOLE, there())
p.type(' to the bank'); p.view.reload(); p.turn(1.5); check('Reload leaves the page and the typed text as they are', there() == WHOLE + ' to the bank', there())
def end():
    pid = p.view._webProcessIdentifier(); assert pid > 0 and pid != os.getpid(); p.heard.clear(); os.kill(pid, signal.SIGKILL)
def back(seconds=10):
    stop = time.monotonic() + seconds
    while time.monotonic() < stop and not any(x['action'] == 'load' for x in p.heard): p.turn(.05)
    p.turn(.5); return any(x['action'] == 'load' for x in p.heard)
if not parts[1:]: p = Page(None, STATE); p.view.setNavigationDelegate_(rules)   # an app that knows nothing of the second case: with a whole page again
end(); check('its process ends: the page comes back by itself', back()); check('with the text that was saved', p.view.title() == 'DENBOX AI' and there() == WHOLE, p.view.title()); check('files that were open there no longer count as unsaved', space['dev'].unsaved == 0, space['dev'].unsaved); check('words typed a moment ago are saved first', kept); check('terminals of the page that ended are closed', shut)
end(); check('also a second time', back() and there() == WHOLE)
end(); p.turn(3); s = p.js('document.body.innerText'); check('it ends again and again: a sentence instead of an endless loop', not any(x['action'] == 'load' for x in p.heard) and 'quit DENBOX AI and open it again' in s and 'saved' in s, s)
space['pageends'].clear(); space['shown'][0] = '<title>no protection</title>no protection'; p = Page(None, STATE); p.view.setNavigationDelegate_(rules); end(); p.turn(3)   # the page that ended can still be heard: what it sent before is delivered late on a busy machine. The app's page would say 'load' first
got = (p.view.title(), p.js("typeof receive+' '+document.scripts.length"), [x['action'] for x in p.heard]); check('without its block rule the page does not come by this way either', got[:2] == ('no protection', 'undefined 0') and 'load' not in got[2], got)
at = SRC.index('def policyReady'); check('the app takes the page only when the rule is in place', SRC.count("open('built.html')") == 1 and SRC.index('addContentRuleList_(rules)', at) < SRC.index("shown[0]=open('built.html')", at) < SRC.index('view.loadHTMLString', at))
T.cleanup(); print('PASS the window keeps its page' if not wrong else '%d FAILED' % len(wrong)); sys.exit(bool(wrong))
