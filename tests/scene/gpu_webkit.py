"""The checks of gpu-page.mjs in WebKit, as in the app, without a window: python3 tests/scene/gpu_webkit.py [name]. gpu.mjs serves the files on this machine only; nothing else is contacted."""
import functools, json, pathlib, subprocess, sys, time
import AppKit, Foundation, WebKit
print = functools.partial(print, flush=True)
HERE = pathlib.Path(__file__).resolve().parent
server = subprocess.Popen(['node', str(HERE / 'gpu.mjs'), 'serve'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)


def turn(s=.02): AppKit.NSRunLoop.currentRunLoop().runUntilDate_(AppKit.NSDate.dateWithTimeIntervalSinceNow_(s))
def js(view, code):
    got = []; view.evaluateJavaScript_completionHandler_(code, lambda v, e: got.append((v, e))); end = time.monotonic() + 60
    while not got and time.monotonic() < end: turn()
    assert got and got[0][1] is None, (code, got); return got[0][0]
def wait(view, code, limit):
    js(view, "globalThis.answer_=null;Promise.resolve(" + code + ").then(x=>{answer_=JSON.stringify({x})},e=>{answer_=JSON.stringify({e:String(e&&e.stack||e)})});1"); end = time.monotonic() + limit
    while not (v := js(view, 'answer_')): assert time.monotonic() < end, 'timeout: ' + code; turn(.05)
    v = json.loads(v); assert 'e' not in v, v; return v.get('x')


try:
    url = server.stdout.readline().strip(); config = WebKit.WKWebViewConfiguration.new(); config.setWebsiteDataStore_(WebKit.WKWebsiteDataStore.nonPersistentDataStore())
    view = WebKit.WKWebView.alloc().initWithFrame_configuration_(AppKit.NSMakeRect(0, 0, 1000, 800), config); view.loadRequest_(Foundation.NSURLRequest.requestWithURL_(Foundation.NSURL.URLWithString_(url))); end = time.monotonic() + 30
    while not js(view, '!!globalThis.gpu'): assert time.monotonic() < end, 'the page did not start'; turn(.05)
    print(json.dumps(wait(view, 'gpu.info()', 30))); want = sys.argv[1] if len(sys.argv) > 1 else ''; bad = 0
    out = wait(view, 'gpu.check(%s)' % json.dumps(want), 600)
    for r in out: bad += not r['ok']; print('ok  ' if r['ok'] else 'FAIL', r['name'], r['note'])
    assert out and not bad, '%d failed' % bad
finally: server.stdin.close(); server.wait(10)
