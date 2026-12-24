"""What a person sends by hand in the window of a Browse task: it arrives once, its answer is waited for however long the site takes, and nothing is stopped without a word.
SIMULATED: a made-up shop on this Mac; the press by hand is a script that the test asks the real browser program to run."""
import http.server, os, runpy, sys, tempfile, threading, time
B = runpy.run_path('browse.py'); Trouble = B['Trouble']; got = []
class Shop(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = self.rfile.read(int(self.headers.get('Content-Length') or 0)).decode(); path, port = self.path.partition('?')[0], self.server.server_port; got.append((self.command, path, body)); self.close_connection = True
        if path in ('/charge', '/pay2'): time.sleep(6.5 if path == '/charge' else 0); self.send_response(302); self.send_header('Location', 'http://localhost:%d/bank' % port); self.end_headers(); return
        if path == '/late': time.sleep(2.5); self.send_response(200); self.send_header('Content-Disposition', 'attachment; filename="late.csv"'); self.send_header('Content-Length', '4'); self.end_headers(); self.wfile.write(b'a,b\n'); return
        text = {'/pay': '<title>Pay</title><h1>Pay here</h1><form method=post action=/charge><input name=sum value=12><button id=go>Pay</button></form><form method=post action=/pay2><button id=quick>Pay now</button></form><form method=post action=/order target=_blank><input name=who value=Mo><button id=blank>Order</button></form><button id=open onclick="w=window.open(\'\')">Bank</button><button onclick="setTimeout(()=>location.href=\'/late\',2500)">Late list</button>',
                '/bank': '<title>Bank</title><p>Thank you, paid.</p>', '/order': '<title>Thanks</title><p>Order received.</p>', '/away': '<title>Away</title><p>Going on.</p><script>setTimeout(()=>location.href="http://localhost:%d/bank",700)</script>' % port}.get(path, 'none')
        self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.end_headers(); self.wfile.write(('<!doctype html><meta charset=utf-8>' + text).encode())
    do_POST = do_GET
    def log_message(self, *a): pass
http.server.socket.getfqdn = str   # no name lookup when it starts: GitHub's Macs take 35 s for it
http.server.HTTPServer.server_bind = lambda self: (http.server.socketserver.TCPServer.server_bind(self), setattr(self, 'server_name', 'x'), setattr(self, 'server_port', self.server_address[1]))[0]
with tempfile.TemporaryDirectory() as t:
    site = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Shop); site.daemon_threads = True; threading.Thread(target=site.serve_forever, daemon=True).start(); U = 'http://127.0.0.1:%d' % site.server_port
    stop, asked = threading.Event(), []; w = B['Window'](lambda e: None, t); b = B['Browse'](w, stop, lambda **q: asked.append(q) or (True, False, ''), local=True); b.task = U + '/pay ' + U + '/away'
    times = lambda path: len([g for g in got if g[1] == path]); look = lambda: w.ask('test', stop, look=1); hand = lambda **k: w.ask('test', stop, **k)
    def until(ok, says, s=15):
        end = time.time() + s
        while not ok():
            assert time.time() < end, (says, look(), got[-4:]); time.sleep(.1)
    def go(path): return b.act('open_page', dict(address=U + path))[0]
    try:
        # the task has ended: a payment that takes longer than a moment and goes on to another site
        b.busy('The agent is using this window.'); go('/pay'); assert look()['bar'] == 'The agent is using this window.', 'no notice in the first task'
        b.busy(''); assert look()['bar'] == ''; time.sleep(.3); hand(press='#go'); until(lambda: '/bank' in look()['at'], 'the answer to a payment by hand was dropped'); assert times('/charge') == 1, got
        # paused, sent by hand, and continued at once: the answer still comes, and the agent waits for it
        b.busy('The agent is using this window.'); go('/pay'); b.held(True); hand(press='#go'); time.sleep(.4); b.held(False); r = w.ask('read', stop, allow=[]); assert 'Thank you, paid' in r['text'] and times('/charge') == 2, (r, got)
        # a step after something was stopped is judged by itself, and what is stopped is said in the window
        go('/away'); until(lambda: 'Stopped' in look()['bar'] and 'localhost' in look()['bar'], 'stopped without a word'); r = go('/pay'); assert b.gate.receipt['state'] == 'verified' and 'Pay here' in r, (b.gate.receipt, r)
        # sent by the agent, and then the page wants to go to another site: that is no failure, which would invite a second try
        n = B['re'].search(r'\[(\d+) button "Pay now"', r)[1]; b.act('click', dict(number=n)); assert times('/pay2') == 1 and b.gate.receipt['state'] == 'unknown' and 'It was sent' in b.gate.receipt['evidence'], b.gate.receipt
        # a second, empty window does not take the page away; a form for a second window arrives whole
        go('/pay'); b.busy(''); time.sleep(.3); hand(press='#open'); until(lambda: 'second window' in look()['bar'], 'no word about the second window'); assert '/pay' in look()['at'], look()
        hand(press='#blank'); until(lambda: times('/order'), 'the form did not arrive'); assert got[-1] == ('POST', '/order', 'who=Mo'), got[-1]; until(lambda: '/order' in look()['at'], 'the answer is not shown')
        # loading the answer again asks before the form is sent once more
        time.sleep(.5); hand(reload=1); time.sleep(1.5); assert times('/order') == 1, 'the form was sent twice'; open(t + '/again', 'w').close(); hand(reload=1); until(lambda: times('/order') == 2, 'the owner said yes')
        # what happens between two steps is told with the next one
        b.busy('The agent is using this window.'); r = go('/pay'); n = lambda name: B['re'].search(r'\[(\d+) button "%s"' % name, r)[1]; early = b.act('click', dict(number=n('Late list')))[0]; assert 'Saved' not in early; until(lambda: times('/late'), 'the file was not asked for'); time.sleep(4)
        r = b.act('click', dict(number=n('Bank')))[0]; assert 'Saved the file “late.csv”' in r, r
    finally: w.close(); site.shutdown()
print('PASS by hand: payments and sign-ins arrive once and are waited for, also after Continue; second windows, reloading and late notes')
