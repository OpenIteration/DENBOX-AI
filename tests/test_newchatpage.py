"""What is written right after "New chat", or after another chat was chosen, before the app has answered, belongs to the chat that opens. The real page in WebKit
without a window and the real store.py; only the answers are held back. Words for a temporary chat must never stand in another one: that one is kept on the disk.
Made-up data, no network.    build/runtime/bin/python3 -I tests/test_newchatpage.py"""
import json, os, pathlib, runpy, sys, tempfile, time
import objc, AppKit, WebKit
P = pathlib.Path; HERE = P(__file__).resolve().parents[1]; sys.dont_write_bytecode = True; os.chdir(HERE); PAGE = (HERE / 'built.html').read_text(); wrong = []; keep = []; OLD = 'An old draft. '


class Bridge(AppKit.NSObject, protocols=[objc.protocolNamed('WKScriptMessageHandler')]):
    def userContentController_didReceiveScriptMessage_(self, c, m): self.app.hear(json.loads(m.body()))


class App:
    """In the order in which they come, each message is dealt with after `late` seconds, as by a main thread that is busy."""
    def __init__(self, late=.1, refuses=False):
        t = tempfile.TemporaryDirectory(); keep.append(t); os.chdir(t.name); s = self.store = runpy.run_path(str(HERE / 'store.py'))['Store'](); os.chdir(HERE)
        self.late, self.refuses, self.queue, self.asked, self.first, self.held = 0, refuses, [], [], s.current, False
        s.db.execute("insert into rooms(id,title,project,updated,draft) values(90,'Another','',1,'Its own. ')"); s.db.execute("insert into turns(room,question,response,files) values(?,'Hello','Hi','[]')", (self.first,)); s.db.commit()
        self.helper = s.manage(dict(action='assistantSave', name='Gardener', instructions='Be kind.')) and s.db.execute('select id from assistants').fetchone()[0]; s.manage(dict(action='draft', id=self.first, text=OLD))
        config = WebKit.WKWebViewConfiguration.new(); b = Bridge.alloc().init(); b.app = self; config.userContentController().addScriptMessageHandler_name_(b, 'bridge')
        self.view = WebKit.WKWebView.alloc().initWithFrame_configuration_(AppKit.NSMakeRect(0, 0, 1100, 760), config); self.view.loadHTMLString_baseURL_(PAGE, None)
        end = time.monotonic() + 20
        while self.js("typeof newChat==='function'&&!!all.length&&q.value") != OLD: assert time.monotonic() < end; self.turn()
        self.turn(.2); self.late = late
    def say(self, data): self.view.evaluateJavaScript_completionHandler_('receive(' + json.dumps(data) + ')', None)
    def hear(self, x): self.queue.append((time.monotonic() + self.late, x))
    def do(self, x):
        a = x['action']
        if a == 'load': self.say(dict(self.store.packet(), route=None))
        elif a == 'opened': self.say(dict(opened=1))
        elif a in ('new', 'select') and self.refuses: self.say(dict(notice='This Mac’s disk is full.'))
        elif a in ('new', 'draft', 'select', 'pref'): r = self.store.manage(x); r and self.say(dict(r, route=None))
        elif a == 'ask':
            if x['room'] != self.store.current: self.say(dict(notice='That message belonged to another chat, so it was not sent.', keep=x['q'], retryRoom=x['room']))
            else: self.asked.append((x['room'], x['q'])); self.say(dict(self.store.packet(), route=None))
        elif a == 'models': self.say(dict(dev=dict(id=x['id'], error='not made up here')))
    def turn(self, s=.01):
        AppKit.NSRunLoop.currentRunLoop().runUntilDate_(AppKit.NSDate.dateWithTimeIntervalSinceNow_(s))
        while self.queue and not self.held and self.queue[0][0] <= time.monotonic(): self.do(self.queue.pop(0)[1])
    def answer(self, upto):
        """While held: deals with the messages up to this one, and waits until the page has the answer."""
        self.js('1')
        while True:
            x = self.queue.pop(0)[1]; self.do(x)
            if x['action'] == upto: break
        self.js('1')
    def js(self, code):
        got = []; self.view.evaluateJavaScript_completionHandler_(code, lambda v, e: got.append((v, e))); end = time.monotonic() + 10
        while not got and time.monotonic() < end: self.turn(.002)
        assert got and got[0][1] is None, (code, got); return got[0][0]
    def type(self, text):
        for c in text: self.js("q.value+=%s;q.dispatchEvent(new Event('input'));1" % json.dumps(c))
    def enter(self): self.js("q.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}));1")
    def rest(self, s=.7):
        end = time.monotonic() + s + 3 * self.late   # it opens, the draft waits half a second, and is saved
        while time.monotonic() < end or self.queue: self.turn()
        end = time.monotonic() + 15   # on a busy Mac the clock says nothing: the page itself says when nothing is under way any more
        while self.js('!!(chatComing||draftSave||submitting)') or self.queue: assert time.monotonic() < end, 'the page never came to rest'; self.turn()
        return dict(box=self.js('q.value'), current=self.store.current, drafts=dict(self.store.db.execute('select id,draft from rooms')), asked=self.asked, room=self.store.db.execute('select project,temp,assistant,character from rooms where id=?', (self.store.current,)).fetchone())


assert (HERE / 'studio.py').read_text().count("  if action=='opened':return send({'opened':1})") == 1   # without this answer the page would wait for ever, and save no draft
def check(name, ok, detail=''): ok or (print('FAIL ' + name, '| %s' % (detail,)), wrong.append(name)); return ok
WAYS = [('New chat', 'newChat()', '', lambda r: r[1] == 0), ('temporary chat', "newChat('',true)", '', lambda r: r[1] == 1), ('project', "newChat('Garden')", '', lambda r: r[0] == 'Garden'),
        ('legal case', "newChat('Case: Fence')", '', lambda r: r[0] == 'Case: Fence'), ('assistant', 'asstNewChat(HELPER)', '', lambda r: r[2]), ('character', "charNew('mascot')", '', lambda r: r[3] == 'mascot'),
        ('another chat from the list', "post('select',{id:90})", 'Its own. ', lambda r: True)]
for name, call, has, kind in WAYS:
    good = True
    for late in (0, .05, .1, .3):
        a = App(late); call_ = call.replace('HELPER', str(a.helper)) + ';1'; at = '%s, answered after %d ms: ' % (name, late * 1000)
        a.js(call_); a.type('Secret'); r = a.rest(); new = r['current']
        good &= check(at + 'the words stand in the chat that opened, and the other one is as it was', new != a.first and kind(r['room']) and r['box'] == has + 'Secret' == r['drafts'][new] and r['drafts'][a.first] == OLD, r)
        a = App(late); a.held = bool(late); a.js(call_); a.type('Send'); a.enter(); a.held = False; a.type(' more'); r = a.rest(); new = r['current']   # held: Return comes before the answer, also on a slow Mac, where typing takes longer than the delay
        good &= check(at + 'sent that fast, it is asked there, once; its draft and what was typed afterwards stay', (r['asked'], r['box']) in [([(new, 'Send')], has + ' more')] + [([(new, has + 'Send')], ' more')] * (not late) and new != a.first and r['drafts'][a.first] == OLD, r)
    if good: print('ok   ' + name + ', answered after 0, 50, 100 and 300 ms: words, a sent message and the old draft')
# Without a clock: the chat and the word that it is open come at each moment between two keys.
KEYS = [*'Send', 'Enter', *' more']; odd = []
for call, has in (("post('select',{id:90})", 'Its own. '), ('newChat()', '')):
    for i in range(len(KEYS) + 1):
        for j in range(i, len(KEYS) + 1):
            if i > 5 and (i, j) != (len(KEYS),) * 2: continue   # after Enter only the last moment is another case
            a = App(0); a.held = True; a.js(call + ';1')
            for n in range(len(KEYS) + 1):
                if n == i: a.answer('select' if 'select' in call else 'new')
                if n == j: a.answer('opened')
                if n < len(KEYS): a.enter() if KEYS[n] == 'Enter' else a.type(KEYS[n])
            a.held = False; r = a.rest(0); new = r['current']
            if not (r['asked'] in ([(new, 'Send')], [(new, has + 'Send')]) and r['box'].endswith(' more') and r['drafts'][new] == r['box'] and r['drafts'][a.first] == OLD and new != a.first): odd.append((call, i, j, r))
check('whenever the chat opens, a sent message is asked once and nothing is lost', not odd, odd[:3]) and print('ok   the chat opens at each moment between two keys: a sent message is asked once, nothing is lost')
a = App(.3); a.js('newChat();1'); a.type('one '); a.js("newChat('',true);1"); a.type('two'); r = a.rest(1); text = [v for v in r['drafts'].values() if v and v != 'Its own. ']
check('two new chats at once: the words are in the last, nothing in the one between', r['box'] == 'one two' == r['drafts'][r['current']] and sorted(text) == sorted([OLD, 'one two']), r) and print('ok   two new chats at once: the words are in the last one only')
for call in ('newChat()', "newChat('',true)", "post('select',{id:90})"):
    a = App(refuses=True); a.js(call + ';1'); a.type('kept'); r = a.rest(); good = check(call + ' refused: the words stay in the box and are saved', r['current'] == a.first and r['box'] == OLD + 'kept' == r['drafts'][a.first], r)
    a = App(refuses=True); a.held = True; a.js(call + ';1'); a.type('kept'); a.enter(); a.held = False; r = a.rest(); good &= check(call + ' refused: a message that was sent comes back into the box', r['box'] == OLD + 'kept' and not r['asked'], r)
    if good: print('ok   ' + call + ' refused: nothing is lost and nothing is sent')
a = App(.1); a.js("post('select',{id:%d});1" % a.first); a.type('On.'); r = a.rest(); check('the chat that is open already: as always', r['box'] == OLD + 'On.' == r['drafts'][a.first], r)
a = App(.1); a.js("post('select',{id:90});1"); n = len(a.queue); a.rest(); a.js("post('select',{id:%d});1" % a.first); r = a.rest(); check('only looking: no draft is written', r['drafts'][90] == 'Its own. ' and r['drafts'][a.first] == OLD and r['box'] == OLD, r)
a = App(.1); a.js("newChat();1"); a.enter(); r = a.rest(); check('Return with nothing new written sends nothing', not r['asked'] and r['box'] == '' and r['drafts'][a.first] == OLD, r)
print('PASS words written before the chat has opened' if not wrong else '%d FAILED' % len(wrong)); sys.exit(bool(wrong))
