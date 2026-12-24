"""Cancel, and what a person can do then: the real page in WebKit without a window, and an app that answers late on purpose. After Cancel there must be, at
every moment, either the button that begins again or a word why there is none. Made-up data; nothing is contacted.

    build/runtime/bin/python3 -I tests/test_cancelpage.py [-v]      -v: how long each thing stood there"""
import json, os, pathlib, runpy, sys, tempfile, time
import objc, AppKit, WebKit
P = pathlib.Path; HERE = P(__file__).resolve().parents[1]; LOUD = '-v' in sys.argv; sys.dont_write_bytecode = True; os.chdir(HERE)
F = runpy.run_path('firstrun.py'); KEY = 'made__up@' + 'd' * 12; REPO = 'mlx-community/Qwen3-1.7B-4bit'
PAGE = (HERE / 'built.html').read_text(); T = tempfile.TemporaryDirectory(); os.chdir(T.name); STORE = runpy.run_path(str(HERE / 'store.py'))['Store'](); STORE.wait('Why is there a tide?', [], '', 1); STATE = STORE.packet(); os.chdir(HERE); assert STATE['waits']
EASY = dict(repo=REPO, say='Qwen3 1.7B', licence='Apache 2.0', about=1e9, doubt='', short=0, smaller=False, auto=True, because='chosen', careful='')
ROW = dict(key=KEY, repo=REPO, state='DOWNLOADING', size=10**9, because='chosen', first=True)
SEEN = """(()=>{let b=document.getElementById('setupBar'),r=b&&!b.hidden?b.getBoundingClientRect():{height:0},s=r.height?[...b.querySelectorAll('button')].filter(x=>!x.disabled).map(x=>x.innerText.trim()):[]
 return JSON.stringify({line:r.height?b.querySelector('span').textContent:'',buttons:s,wait:document.getElementById('waittext')?.textContent||''})})()"""


class Bridge(AppKit.NSObject, protocols=[objc.protocolNamed('WKScriptMessageHandler')]):
    def userContentController_didReceiveScriptMessage_(self, c, m): self.app.hear(json.loads(m.body()))


class App:
    """What the app does with the few messages that matter here. late: seconds until an answer to 'list'. stops: until a canceled download has stopped."""
    def __init__(self, first, late=.0, stops=.0):
        self.first, self.late, self.stops, self.due, self.ops, self.why, self.busy, self.lost, self.press = first, late, stops, [], [], '', False, False, 'begin'
        config = WebKit.WKWebViewConfiguration.new(); b = Bridge.alloc().init(); b.app = self; config.userContentController().addScriptMessageHandler_name_(b, 'bridge')
        self.view = WebKit.WKWebView.alloc().initWithFrame_configuration_(AppKit.NSMakeRect(0, 0, 1100, 760), config); self.view.loadHTMLString_baseURL_(PAGE, None)
        self.until(lambda s: s['buttons'], 'the line', 20)
    def say(self, data): self.view.evaluateJavaScript_completionHandler_('receive(' + json.dumps(data) + ')', None)
    def after(self, s, f): self.due.append((time.monotonic() + s, f))
    def listing(self):
        return dict(chip='made up', architecture='arm64', installed=[], active=None, trouble='', route=None, downloads=[], memory=16, free=100, first=self.first, easy=None if self.first else EASY, bare=True, short={}, dear='',
                    auto=dict(why=self.why, lost=self.lost, busy=self.busy, error=''), servers=[], recommended=[], paused=[])
    def progress(self, state, **k): self.say(dict(modelProgress=dict(dict(key=KEY, state=state, done=5 * 10**8, total=10**9), **k)))
    def hear(self, x):
        if x['action'] == 'load': self.say(dict(STATE, route=None))
        if x['action'] != 'models': return
        op = x['op']; self.ops.append(op); ok = lambda v: self.say(dict(dev=dict(id=x['id'], ok=v)))
        if op == 'list': return self.after(self.late, lambda: ok(self.listing()))
        if op == 'cancel':
            def ended(): self.first = None; self.progress('CANCELED', message='Canceled.')
            self.why = 'off'; self.after(self.stops, ended); return ok(self.listing())
        if op == 'autooff': self.why, self.lost, self.busy = 'off', False, False; return self.after(self.late, lambda: ok(self.listing()))
        if op == 'download':
            self.first = dict(ROW); ok(dict(key=KEY, size=10**9))
            return self.after(.05, lambda: self.progress('BUSY', message='Another download is running. Wait for it to finish.') if self.press == 'busy' else self.progress('DOWNLOADING'))
        self.say(dict(dev=dict(id=x['id'], error='not made up here')))
    def turn(self, s=.01):
        AppKit.NSRunLoop.currentRunLoop().runUntilDate_(AppKit.NSDate.dateWithTimeIntervalSinceNow_(s)); now = time.monotonic()
        for d in [d for d in self.due if d[0] <= now]: self.due.remove(d); d[1]()
    def js(self, code):
        got = []; self.view.evaluateJavaScript_completionHandler_(code, lambda v, e: got.append((v, e))); end = time.monotonic() + 10
        while not got and time.monotonic() < end: self.turn(.002)
        assert got and got[0][1] is None, got; return got[0][0]
    def look(self): return json.loads(self.js("typeof setupBar==='function'?%s:JSON.stringify({line:'',buttons:[],wait:''})" % SEEN))
    def until(self, good, what, limit=8):
        end = time.monotonic() + limit; s = None
        while time.monotonic() < end:
            s = self.look()
            if good(s): return s
            self.turn()
        raise AssertionError('timeout: %s, %s' % (what, s))
    def click(self, name): assert self.js("(()=>{let b=[...document.querySelectorAll('#setupBar button')].find(b=>!b.disabled&&b.innerText.trim().startsWith(%s));b?.click();return !!b})()" % json.dumps(name)), name
    def watch(self, seconds):
        """[(from, to, line, buttons)] of what stood there after a press, the empty moments as well."""
        out = []; start = time.monotonic()
        while (now := time.monotonic() - start) < seconds:
            s = self.look(); v = (s['line'], s['buttons'])
            if out and out[-1][2:] == v: out[-1] = (out[-1][0], now, *v)
            else: out.append((now, now, *v))
            self.turn(.01)
        for a, b, line, buttons in out if LOUD else []: print('     %5.2f to %5.2f s  %-90s %s' % (a, b, line[:90] or '(nothing)', buttons))
        return out


GO = lambda s: any(b.startswith('Download and start chatting') for b in s[3]); wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
def told(name, seen):
    nothing = [(round(a, 2), round(b, 2)) for a, b, line, _ in seen if not line]; still = [(round(a, 2), round(b, 2), line) for a, b, line, buttons in seen if line.startswith('Downloading') and b > .15]
    check(name + ': never an empty place', not nothing, nothing); check(name + ': the download is not said to go on', not still, still)
    check(name + ': at the end the button is there', GO(seen[-1]), seen[-1]); check(name + ': before it, a word why not', all(GO(s) or 'Cancel' in s[2] for s in seen if s[1] > .15), [s[2] for s in seen])


for name, late, stops in (('a quick app', 0, 0), ('the download stops late', 0, 1.2), ('the list comes late', .8, 0), ('both', .5, 1.0)):
    a = App(dict(ROW), late, stops); a.progress('DOWNLOADING'); a.until(lambda s: 'Cancel' in s['buttons'], 'Cancel'); LOUD and print('   ' + name); a.click('Cancel'); told(name, a.watch(late + stops + .7)); check(name + ': asked once', a.ops.count('cancel') == 1, a.ops)
    a.late = 0; a.click('Download and start'); s = a.until(lambda s: 'Pause' in s['buttons'], 'the new download'); check(name + ': pressed again, and it downloads', s['line'].startswith('Downloading'), s)
for name, k in (('while huggingface.co is asked', dict(busy=True)), ('without a connection', dict(lost=True))):
    a = App(None); a.busy, a.lost = k.get('busy', False), k.get('lost', False); a.say(dict(autoChanged=1)); a.until(lambda s: 'Cancel' in s['buttons'], 'Cancel'); a.late = .8; LOUD and print('   ' + name); a.click('Cancel'); seen = a.watch(2)
    check(name + ': never an empty place, and the button at the end', all(s[2] for s in seen) and GO(seen[-1]), seen); check(name + ': before it, a word why not', all(GO(s) or 'Cancel' in s[2] for s in seen if s[1] > .15), [s[2] for s in seen])
a = App(None); a.press = 'busy'; a.click('Download and start'); LOUD and print('   another download is running'); seen = a.watch(.8)
check('another download is running: said, with a button', all(s[2] for s in seen) and 'nother download' in seen[-1][2] and seen[-1][3], seen)
T.cleanup(); print('PASS after Cancel there is always the button or a word' if not wrong else '%d FAILED' % len(wrong)); sys.exit(bool(wrong))
