"""Web page reader, schedule times and file comparison. No network and no model."""
import datetime, pathlib, runpy, sqlite3, sys, tempfile, time, types, os
W = runpy.run_path('webpage.py'); Refused = W['Refused']
def no(f, *a, says='', **k):
    try: f(*a, **k)
    except Refused as e: assert says in str(e), str(e); return str(e)
    raise AssertionError(('allowed', a))
for u in ('http://example.com', 'file:///etc/hosts', 'https://u:p@example.com', 'https://example.com:8443/', 'https://localhost/', 'https://127.0.0.1/', 'https://2130706433/', 'https://[::1]/', 'https://printer.local/', 'https://a b.com', 'javascript:alert(1)', 'https://', 'https://example.com/"x'): no(W['address'], u)
assert W['address']('example.com/a?b=c#frag') == ('https://example.com/a?b=c', 'example.com') and W['address']('https://EXAMPLE.com')[0] == 'https://example.com/'
assert W['address']('https://bücher.de/ü')[0] == 'https://xn--bcher-kva.de/%C3%BC'
dns = lambda *ips: (lambda h, p, type=0: [(0, 0, 0, '', (i, p)) for i in ips])
for ip in ('127.0.0.1', '10.0.0.5', '192.168.1.1', '169.254.169.254', '::1', 'fd00::1', 'fe80::1%en0', '0.0.0.0', '100.64.0.1', '::ffff:10.0.0.1', '224.0.0.1'): no(W['public'], 'x.com', dns(ip), says='private')
no(W['public'], 'x.com', dns('93.184.216.34', '10.0.0.1'), says='private'); assert W['public']('x.com', dns('93.184.216.34')) == '93.184.216.34'
page = b'''<html><head><title>Heron  facts</title><style>x</style></head><body><nav>menu</nav><h1>Herons</h1><p>Grey herons &amp; friends wade in shallow water.</p>
<div hidden>SECRET ORDER</div><div style="display: none">HIDDEN <div>deep</div> TEXT</div><script>bad()</script><ul><li>one<li>two</ul><form><input><button>login</button></form><p>End of the page.</p></body></html>'''
# Ordinary untidy pages are read whole: no </head>, the whole page inside one form, a hidden paragraph or list item never closed.
article = '<p>Grey herons wait without moving.</p><ul><li>one</li><li>two</li></ul><p>End of the page.</p>'
for body in ('<html><head><title>Herons</title><meta charset=utf-8><style>a{}</style><body>%s', '<html><head><title>Herons</title></head><body><form method=post><input type=hidden><div>%s</div></form>',
             '<title>Herons</title><p hidden>secret words<p>Before.</p>%s', '<title>Herons</title><div><p aria-hidden="true">secret <b>words</b></div>%s',
             '<title>Herons</title><ul><li aria-hidden=true>secret words<li>zero</ul>%s', '<title>Herons</title><table><tr style="display:none"><td>secret words<tr><td>a cell</table>%s'):
    t, x = W['extract']((body % article).encode(), 'text/html'); assert t == 'Herons' and 'Grey herons wait' in x and 'End of the page.' in x and '- two' in x and 'secret' not in x, (body, x)
for body in ('<ul><li hidden><ul><li>secret</li></ul>secret too</li><li>shown</li></ul>', '<div hidden><div>secret</div>secret too</div>shown', '<nav><ul><li>secret</nav>shown', '<form><button>secret</button><select><option>secret</select>shown</form>'):
    x = W['extract'](body.encode(), 'text/html')[1]; assert 'shown' in x and 'secret' not in x, (body, x)
title, text = W['extract'](page, 'text/html; charset=utf-8'); assert title == 'Heron facts' and 'herons & friends' in text and '- one' in text and 'End of the page.' in text
assert not any(w in text for w in ('SECRET', 'HIDDEN', 'deep', 'TEXT', 'bad()', 'menu', 'login')), text
ok = dns('93.184.216.34'); calls = []
def site(**pages):
    def fetch(url, host, ip): calls.append(url); return pages['r'].pop(0)
    return fetch
html = (200, {'content-type': 'text/html'}, page)
r = W['read']('https://example.com/a', site(r=[(301, {'location': 'https://www.example.com/b'}, b''), html]), ok); assert 'https://www.example.com/b' in r and r.startswith('Heron facts')
calls.clear(); no(W['read'], 'https://example.com', site(r=[(302, {'location': 'https://evil.net/'}, b''), html]), ok, says='evil.net'); assert len(calls) == 1
no(W['read'], 'https://example.com', site(r=[(302, {'location': 'http://example.com/'}, b'')]), ok, says='https'); no(W['read'], 'https://example.com', site(r=[(302, {'location': '/'}, b'')] * 9), ok, says='redirect')
for code in (401, 403, 429): no(W['read'], 'https://example.com', site(r=[(code, {}, b'')]), ok, says='refused')
no(W['read'], 'https://example.com', site(r=[(200, {'content-type': 'application/zip'}, b'PK')]), ok, says='file'); no(W['read'], 'https://example.com', site(r=[(200, {'content-type': 'text/html'}, b'<div id=app></div>')]), ok, says='readable')
assert len(W['read']('https://example.com', site(r=[(200, {'content-type': 'text/plain'}, b'word ' * 9000)]), ok)) < 17000

# a small page that unpacks into a huge one is stopped while it is unpacked, not after it was read into memory
request = W['request']; real, written = request.__globals__['subprocess'], []
def unpacks(argv, **k):   # stands for curl: it writes and writes into the file it was given for the page
    body = argv[argv.index('-o') + 1]; pathlib.Path(argv[argv.index('-D') + 1]).write_text('HTTP/1.1 200 OK')
    p = real.Popen([sys.executable, '-I', '-c', 'import sys, time\nwith open(sys.argv[1], "wb") as f:\n    for n in range(int(sys.argv[2])): f.write(b"x" * 10**6); f.flush(); time.sleep(.01)\nprint("200", end="")', str(body), str(pages)], **k)
    written.append(p)
    return p
request.__globals__['subprocess'] = types.SimpleNamespace(Popen=unpacks, PIPE=real.PIPE, DEVNULL=real.DEVNULL)
pages = 2; assert request('https://example.com/', 'example.com', '93.184.216.34')[::2] == (200, b'x' * 2 * 10**6)
pages = 2000; began = time.monotonic(); no(request, 'https://example.com/', 'example.com', '93.184.216.34', says='too large'); assert written[-1].returncode and time.monotonic() - began < 10, (written[-1].returncode, time.monotonic() - began)
request.__globals__['subprocess'] = real

S = runpy.run_path('schedule.py'); f = S['following']; at = lambda *a: datetime.datetime(*a).timestamp(); show = lambda t: datetime.datetime.fromtimestamp(t)
s = at(2026, 12, 14, 9, 0)  # a Monday
assert f('Once', s, s - 1) == s and f('Once', s, s) is None and f('Daily', s, s) == at(2026, 12, 15, 9) and f('Daily', s, at(2026, 12, 20, 8)) == at(2026, 12, 20, 9) and f('Daily', s, at(2026, 12, 20, 10)) == at(2026, 12, 21, 9)
assert f('Weekdays', s, at(2026, 12, 18, 9)) == at(2026, 12, 21, 9) and f('Weekdays', at(2026, 12, 19, 9), at(2026, 12, 18, 9)) == at(2026, 12, 21, 9) and f('Weekly', s, at(2026, 12, 15, 9)) == at(2026, 12, 21, 9) and f('Weekly', s, at(2027, 2, 2)) == at(2027, 2, 8, 9)
for t in range(0, 800, 7):  # across both clock changes the wall-clock time stays the same
    n = show(f('Daily', s, s + t * 86400)); assert (n.hour, n.minute) == (9, 0), n
db = sqlite3.connect(':memory:'); db.execute('create table settings(k text primary key,v text)'); p = S['Schedule'](db)
for bad in (dict(title='', prompt='x', every='Daily', start=s), dict(title='a', prompt='x', every='Hourly', start=s), dict(title='a', prompt='x', every='Once', start=s - 99)):
    try: p.save(bad, now=s - 10); raise AssertionError(bad)
    except ValueError: pass
p.save(dict(title='News', prompt='do', every='Daily', start=s), now=s - 10); assert not p.due(s - 1) and p.due(s)[1] == 'News'
p.started(1, 5, now=s + 3 * 86400 + 60); assert not p.due(s + 3 * 86400 + 60) and p.view()[0][5] == at(2026, 12, 18, 9) and p.view()[0][7] == 5  # three missed days run once
before = p.view()[0][5]; p.started(1, 5, now=s + 3 * 86400 + 90, early=True); assert p.view()[0][5] == before
p.switch(1, False); assert not p.due(s + 9e6); p.save(dict(title='One', prompt='do', every='Once', start=s), now=s - 10); p.started(2, 6, now=s + 5); assert [v[6] for v in p.view() if v[0] == 2] == [0] and not p.due(s + 99)
try: p.switch(2, True, now=s + 99); raise AssertionError
except ValueError: pass

C = runpy.run_path('compare.py')
with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d); (d / 'a.md').write_text('one\ntwo\nthree\n'); (d / 'b.md').write_text('one\n2\nthree\n'); out = C['compare'](d / 'a.md', d / 'b.md'); assert '-two' in out and '+2' in out and '---' not in out and C['compare'](d / 'a.md', d / 'a.md') == ''
    from docx import Document
    for n, w in (('a', 'old & tired'), ('b', 'new')):
        doc = Document(); doc.add_paragraph('Same line'); doc.add_paragraph('A ' + w + ' word'); doc.save(d / (n + '.docx'))
    out = C['compare'](d / 'a.docx', d / 'b.docx'); assert '-A old & tired word' in out and '+A new word' in out and ' Same line' in out, out
T = runpy.run_path('textfile.py')['clean']
assert T('blue heron', 'txt') == 'blue heron\n' and T('```json\n{"a": 1}\n```', 'json') == '{"a": 1}\n' and T('# A\n```py\nx\n```\nend', 'md') == '# A\n```py\nx\n```\nend\n'
assert T('a,b\n=1+1,-5\n"x, y",@cmd', 'csv') == "a,b\n'=1+1,-5\n\"x, y\",'@cmd\n"
assert T('JSON file\n\n```json\n{"a": 1}\n```\nFiles: ["x"]', 'json') == '{"a": 1}\n'
B = runpy.run_path('textfile.py')['bare']; assert B('TXT file\n\n```\nblue\n```\nFiles: ["Harbor-1.txt"]') == 'blue' and B('Hello\nFiles: ["a"]') == 'Hello' and B('Plain') == 'Plain'
for raw, ext in (('{"a":', 'json'), ('a,b\n1', 'csv'), ('  ', 'txt')):
    try: T(raw, ext); raise AssertionError(raw)
    except ValueError: pass
E = runpy.run_path('resolve.py')['explicit']; assert E('Create a JSON file with x') == ['json'] and E('Write code that parses JSON') == [] and E('Make a text file') == ['txt']
print('PASS web page rules, hidden text, redirects, schedule times, missed runs and comparison')
