"""Search services that the owner adds (searchers.py), against made-up ones on this computer. No company is asked and no key is real."""
import http.server, json, pathlib, runpy, sys, threading, types, urllib.parse
http.server.socket.getfqdn = str   # no name lookup when it starts
HERE = pathlib.Path(__file__).resolve().parents[1]; sys.dont_write_bytecode = True
S = runpy.run_path(str(HERE / 'searchers.py')); Trouble, KEY = S['Trouble'], 'tvly-made-up-key-1234567890'


def no(f, *a, says='', **k):
    try: r = f(*a, **k)
    except Trouble as e: assert says in str(e) and KEY not in str(e), e; return str(e)
    raise AssertionError('not refused: %r' % (r,))


# a made-up service: what it answers is set by `now`
now, heard = {}, []
class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = self.rfile.read(int(self.headers.get('Content-Length') or 0)); heard.append((self.command, self.path, dict(self.headers), body))
        self.send_response(now.get('code', 200))
        for k, v in now.get('headers', {}).items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(now.get('raw') or json.dumps(now.get('body', {})).encode())
    do_POST = do_GET
    def log_message(self, *a): pass
site = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Site); threading.Thread(target=site.serve_forever, daemon=True).start(); port = site.server_address[1]
def answers(**k): now.clear(); now.update(k); heard.clear()

# ---------- addresses of a SearXNG
A = S['searx_address']
for a, b in (('https://find.example/', 'https://find.example'), ('find.example/search', 'https://find.example'), ('https://find.example/x/search/', 'https://find.example/x'), ('http://localhost:8080', 'http://127.0.0.1:8080'), ('http://192.168.1.5:80/', 'http://192.168.1.5:80'), ('http://[::1]:8080', 'http://[::1]:8080')): assert A(a) == b, A(a)
no(A, 'http://find.example', says='not encrypted')
for a in ('ftp://find.example', 'https://a:b@find.example', 'https://find.example/?q=1', 'https://find.example/#x', 'https://', 'https://2130706433', 'http://0x7f.1', 'http://0.0.0.0', 'https://find.example:99999', 'https://find example', 'file:///etc/passwd', 'https://224.0.0.1'): no(A, a)

# ---------- its answers
def found(n, **k): return [dict(title='Page %d' % i, content='About <b>words</b> %d' % i, url='https://p%d.example/' % i, **k) for i in range(n)]
s = S['searx']('http://127.0.0.1:%d' % port); assert s['general'] and s['keep'] and 'other search engines' in s['told']
answers(body=dict(results=found(12))); got = s['ask']('red kites & more'); assert len(got) == 8 and got[0] == ['Page 0', 'About words 0', 'https://p0.example/']
assert urllib.parse.parse_qs(urllib.parse.urlsplit(heard[0][1]).query) == dict(q=['red kites & more'], format=['json']) and 'Cookie' not in heard[0][2] and heard[0][2]['User-Agent'] == 'DENBOX-AI/1.0'
answers(body=dict(results=['x', None, dict(title=5, url='u'), dict(title='No address'), dict(title='T', url='https://t.example/', content=['list'])])); assert s['ask']('x') == [['T', '', 'https://t.example/']]
for body in ({}, dict(results='many'), dict(results=None)): answers(body=body); assert s['ask']('x') == []
answers(raw=b'<html>Sign in</html>'); no(s['ask'], 'x', says='cannot be read')
answers(raw=b'[1, 2]'); no(s['ask'], 'x', says='cannot be read')
answers(raw=b'[' * 200000); no(s['ask'], 'x', says='cannot be read')
answers(raw=b'{"results": [], "x": "' + b'a' * 1600000 + b'"}'); no(s['ask'], 'x', says='cannot be read')
for code, says in ((403, 'has to allow answers as JSON'), (429, 'no more searches'), (500, 'error (500)')): answers(code=code); no(s['ask'], 'x', says=says)
for code in (301, 302, 307, 308): answers(code=code, headers=dict(Location='http://127.0.0.1:%d/elsewhere' % port)); no(s['ask'], 'x', says='error (%d)' % code); assert len(heard) == 1   # nobody is followed

# ---------- services with a key: the key goes into the header to the one host, and nowhere else. The connection is a stand-in that leads to the made-up site
real, hosts = http.client.HTTPConnection, []
class Stand(real):
    def __init__(self, host, port_=None, **k): hosts.append((host, k.pop('context').check_hostname)); super().__init__('127.0.0.1', port, **k)
S['get'].__globals__['http'] = types.SimpleNamespace(client=types.SimpleNamespace(HTTPSConnection=Stand, HTTPConnection=real, HTTPException=http.client.HTTPException))
for name, head, value, where, answer in (('tavily', 'Authorization', 'Bearer ' + KEY, 'api.tavily.com', dict(results=found(2))), ('brave', 'X-Subscription-Token', KEY, 'api.search.brave.com', dict(web=dict(results=[dict(title='Page 0', description='About', url='https://p0.example/')])))):
    v, = S['chosen'](dict(service=name, only=True), lambda n: KEY); answers(body=answer); hosts.clear()
    assert v['ask']('red kites')[0][2] == 'https://p0.example/' and hosts == [(where, True)] and v['host'] == where
    way, path, headers, body = heard[0]; assert headers[head] == value and KEY not in path and KEY.encode() not in body and 'red' in path + body.decode()
    assert KEY not in json.dumps({k: x for k, x in v.items() if k != 'ask'}) and v['terms'].startswith('https://') and v['privacy'].startswith('https://') and v['told'] and 'setup' not in v
    for code in (401, 403, 429, 432, 433, 302): answers(code=code, headers=dict(Location='http://127.0.0.1:%d/take' % port), body=dict(detail=KEY)); no(v['ask'], 'x', says=v['name']); assert len(heard) == 1 and len({h for h, _ in hosts}) == 1   # refused is refused: no other service, no other host
assert S['KEYED']['brave']['keep'] is False and 'train' in S['KEYED']['tavily']['told'] and list(S['KEYED']) == ['tavily', 'brave'] and not S['KEYLESS']

# ---------- what the owner chose
C = S['chosen']; std = [dict(name='Encyclopedia')]
assert C({}, standard=std) == std and [v['name'] for v in C(dict(searx='https://find.example', service='tavily'), lambda n: KEY, std)] == ['SearXNG at find.example', 'Tavily', 'Encyclopedia']
no(C, dict(service='tavily'), says='no key for Tavily'); no(C, dict(service='bing'), lambda n: KEY, says='does not know'); no(C, dict(service='tavily'), lambda n: KEY + '\r\nHost: x', says='signs that no key has'); no(C, dict(searx='http://find.example'), says='not encrypted')

# ---------- in a task: the record and the state file never hold the key
WEB = runpy.run_path(str(HERE / 'publicweb.py')); answers(body=dict(results=found(2)))
w = WEB['Web'](services=C(dict(service='tavily', only=True), lambda n: KEY)); assert w.general and w.companies == ['Tavily'] and [r['url'] for r in w.search('red kites')] == ['https://p0.example/', 'https://p1.example/'] and KEY not in json.dumps([w.card, w.last, w.where])
answers(code=429)
try: w.search('red kites')
except Exception as e: assert KEY not in str(e) and 'Tavily' in str(e)
else: assert 'no more searches' in str(w.last)
site.shutdown(); print('PASS searchers: addresses, answers with odd forms, no redirects, a key only in the header to its own host, choices of the owner (made-up services, no real one was asked)')
