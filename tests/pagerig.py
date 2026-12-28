"""The real page (built.html) in WebKit without a window, for tests that need no app: Page(app) loads it, and app(page, message) hears every message of the page.
A message is dealt with after page.late seconds, in the order in which they came, as by a main thread that is busy. Nothing is contacted."""
import json, pathlib, time
import objc, AppKit, WebKit
HERE = pathlib.Path(__file__).resolve().parents[1]


class Bridge(AppKit.NSObject, protocols=[objc.protocolNamed('WKScriptMessageHandler')]):
    def userContentController_didReceiveScriptMessage_(self, c, m): self.page.queue.append((time.monotonic() + self.page.late, json.loads(m.body())))


class Page:
    def __init__(self, app, state, size=(1100, 760), made=None, first=''):
        """state: what the app sends after 'load', usually Store().packet(). made: what serves the pages made in a chat (Pages in studio.py). first: a script that runs before those of the page."""
        self.app, self.state, self.late, self.queue, self.heard = app, state, 0, [], []
        config = WebKit.WKWebViewConfiguration.new(); b = Bridge.alloc().init(); b.page = self; config.userContentController().addScriptMessageHandler_name_(b, 'bridge')
        if made: config.setURLSchemeHandler_forURLScheme_(made, 'denbox-page')
        if first: config.userContentController().addUserScript_(WebKit.WKUserScript.alloc().initWithSource_injectionTime_forMainFrameOnly_(first, WebKit.WKUserScriptInjectionTimeAtDocumentStart, True))
        self.view = WebKit.WKWebView.alloc().initWithFrame_configuration_(AppKit.NSMakeRect(0, 0, *size), config); self.view.loadHTMLString_baseURL_((HERE / 'built.html').read_text(), None)
        self.until("typeof q==='object'&&typeof all==='object'&&all.length>0", 'the page', 20); self.turn(.2)
    def say(self, data): self.view.evaluateJavaScript_completionHandler_('receive(' + json.dumps(data) + ')', None)
    def turn(self, s=.01):
        end = time.monotonic() + s
        while True:
            AppKit.NSRunLoop.currentRunLoop().runUntilDate_(AppKit.NSDate.dateWithTimeIntervalSinceNow_(min(.01, s)))
            while self.queue and self.queue[0][0] <= time.monotonic():
                x = self.queue.pop(0)[1]; self.heard.append(x)
                if x['action'] == 'load': self.say(dict(self.state, route=None))
                elif x['action'] == 'opened': self.say(dict(opened=1))
                elif self.app: self.app(self, x)
            if time.monotonic() >= end: return
    def js(self, code):
        got = []; self.view.evaluateJavaScript_completionHandler_(code, lambda v, e: got.append((v, e))); end = time.monotonic() + 10
        while not got and time.monotonic() < end: self.turn(.002)
        assert got and got[0][1] is None, (code, got); return got[0][0]
    def until(self, code, what, limit=8):
        end = time.monotonic() + limit
        while not (v := self.js(code)): assert time.monotonic() < end, 'timeout: ' + what; self.turn()
        return v
    def picture(self):
        """What the page looks like now, as bytes that can be compared."""
        got = []; self.view.takeSnapshotWithConfiguration_completionHandler_(None, lambda i, e: got.append(i)); end = time.monotonic() + 10
        while not got and time.monotonic() < end: self.turn(.005)
        assert got and got[0], 'no picture'; return bytes(got[0].TIFFRepresentation())
    def type(self, text): self.js("q.value+=%s;q.dispatchEvent(new Event('input'));1" % json.dumps(text))
    def enter(self): self.js("q.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}));1")
