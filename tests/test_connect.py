"""Connections: which version is spoken, a cancelled call really ends, and a password reaches only its own connection.
Against the made-up server tests/fakemcp.py on this Mac. The Keychain is never used: passwords are in a dictionary."""
import base64, ctypes, json, os, pathlib, runpy, shutil, signal, sqlite3, subprocess, sys, tempfile, threading, time
os.environ['DENBOX_NO_KEYCHAIN'] = '1'
M = runpy.run_path('extend.py'); P = pathlib.Path; here = P.cwd(); PY = os.path.realpath(sys.executable); bad = 0; Trouble = M['Trouble']


class Vault(dict):
    put = dict.__setitem__
    def __bool__(self): return True
    def drop(self, k): self.pop(k, None)
    def find(self, k): return (k in self, None)


def check(name, test):
    global bad
    try: got = test(); ok = got is True
    except Exception as e: got, ok = '%s: %s' % (type(e).__name__, e), False
    bad += not ok; print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' | ' + str(got)[:500]), flush=True)


def refuses(f, words):
    try: r = f()
    except Trouble as e: return words in str(e) or str(e)
    return 'went through: %r' % (r,)


def soon(f, seconds=4):
    end = time.time() + seconds
    while not (r := f()) and time.time() < end: time.sleep(.05)
    return r


KEY = 'zebra-quartz-90210'
with tempfile.TemporaryDirectory() as t:
    t = P(t).resolve(); shutil.copy('webpage.py', t); mcp = str(shutil.copy('tests/fakemcp.py', t / 'server.py')); os.chdir(t)
    db = sqlite3.connect('h.db', check_same_thread=False); vault = Vault(); x = M['Extend'](db, None, vault); n = [0]; go = threading.Event(); servers = []
    if x.vault is not vault: sys.exit('FAIL the test passwords were replaced by the Keychain')
    def link(kind, target, **k): n[0] += 1; return x.save(dict(name='Link %d' % n[0], kind=kind, target=target, **k))
    def program(mode, **k): return link('program', [PY, '-I', mcp, mode], **k)
    def serve(mode, **env):
        told = t / ('told%d' % len(servers)); told.touch()
        p = subprocess.Popen([sys.executable, '-I', mcp, '--http', '0'], stdout=-1, text=True, env=dict(os.environ, MODE=mode, TOLD=str(told), **env)); servers.append(p)
        return 'http://127.0.0.1:%s' % p.stdout.readline().strip(), told
    def web(url, token='sesame-123'): return link('web', url, values=dict(TOKEN=token))
    def use(i, f, stop=go):
        c = M['connect'](x.ready(i), stop)
        try: return f(c)
        finally: c.way.close()
    names = lambda c: [q['name'] for q in c.tools()]
    stock = lambda c: c.call('stock', dict(product='fern', shelf=2))
    said = lambda f: [json.loads(l) for l in P(f).read_text().splitlines()] if P(f).exists() else []
    own = lambda i: P('tooldata') / str(i) / 'told'
    def cancel(i, after=.6):
        """Starts a call that never answers, stops it, and returns (what was said, seconds until everything was closed)."""
        stop, out = threading.Event(), []
        c = M['connect'](x.ready(i), stop)
        def run():
            try: out.append(repr(stock(c)))
            except Trouble as e: out.append(str(e))
            c.way.close(); out.append(time.time())
        w = threading.Thread(target=run); w.start(); time.sleep(after); began = time.time(); stop.set(); w.join(20)
        return (out[0], out[1] - began) if len(out) == 2 else (out, 99)
    # by the whole command, so that nothing else on this Mac is counted
    alive = lambda *words: [l for l in subprocess.run(['/bin/ps', '-axo', 'pid=,command='], capture_output=True, text=True).stdout.splitlines() if any(l.split(None, 1)[1] == w or l.endswith(str(t / w)) for w in words)]
    try:
        # ---- versions
        check('program of 2026-07-28 that names its version: tools and a call', lambda: use(program('modern'), lambda c: [names(c), stock(c)[0].split('.')[0], c.modern, c.server]) == [['stock', 'order'], 'fern: 14 in stock on shelf 2', True, 'New garden shop'])
        check('program of 2026-07-28 that only says "unknown method" to the greeting', lambda: use(program('modern-quiet'), names) == ['stock', 'order'])
        check('version mismatch: only a later version is refused by name', lambda: refuses(lambda: use(program('modern-later'), names), '(2027-01-01)'))
        check('version mismatch: an unknown old version is refused', lambda: refuses(lambda: use(program('old'), names), 'does not know'))
        i = program('good'); use(i, names)
        check('a program of an earlier version gets the greeting first and nothing new', lambda: [m['method'] for m in said(own(i)) if 'method' in m][:3] == ['initialize', 'notifications/initialized', 'tools/list'] and '_meta' not in P(own(i)).read_text())
        def any_script():
            made = lambda nm: x.save(dict(name=nm, kind='program', target=[PY, '-I', mcp, 'good'], secrets=[]))
            a, b = made('Магазин'), made('商店'); dup = refuses(lambda: made('магазин'), 'already'); none = refuses(lambda: made(' ·· '), 'letters or digits')
            got = {r['name'] for r in x.links() if r['id'] in (a, b)}; x.remove(a); x.remove(b)
            return got == {'Магазин', '商店'} and dup is True and none is True
        check('a connection may be named in any script; a case-equal name, or one with no letters, is refused', any_script)
        url, told = serve('modern')
        check('web server of 2026-07-28: headers, tools and a call', lambda: use(web(url + '/mcp'), lambda c: [names(c), stock(c)[0][:4]]) == [['stock', 'order'], 'fern'])
        check('a server that wants more input during a call: said plainly', lambda: refuses(lambda: use(program('modern-asks'), stock), 'not supported'))
        url, told = serve('modern-headers')
        def mirrored():
            i = web(url + '/mcp'); got = use(i, lambda c: [names(c), list(c.left), c.call('stock', dict(product='grün', shelf=2))[0][:4]])
            h = next(m['headers'] for m in said(told) if m.get('method') == 'tools/call')
            return got == [['stock', 'order'], ['wrong'], 'grün'] and h['mcp-param-shelf'] == '2' and base64.b64decode(h['mcp-param-product'][9:-2]).decode() == 'grün' and h['mcp-name'] == 'stock' or (got, h)
        check('inputs a server wants repeated in headers are, safely written; a tool with a wrong rule is left out', mirrored)
        def leftout():
            i = program('odd'); x.learned(i, use(i, lambda c: c.tools())); r = x.view()['links']
            return next(l['left'] for l in r if l['id'] == i) == ['has space', 'huge'] or r
        check('tools that cannot be used are named', leftout)

        # ---- a call that went out and was not answered is told apart from one that never left
        def lost():
            url, told = serve('drops'); c = M['connect'](x.ready(web(url + '/mcp')), go)
            try: stock(c); return 'no trouble'
            except Trouble as e: a = e.sent
            finally: c.way.close()
            c = M['connect'](x.ready(program('die')), go)
            try: stock(c); return 'no trouble'
            except Trouble as e: b = e.sent
            finally: c.way.close()
            url, told = serve('good'); c = M['connect'](x.ready(web(url + '/mcp')), go); servers[-1].kill(); servers[-1].wait()
            try: stock(c); return 'no trouble'
            except Trouble as e: d = e.sent
            finally: c.way.close()
            return (a, b, d) == (True, True, False) or (a, b, d)
        check('no answer after the request went out: the doubt is known; no connection at all: nothing was sent', lost)

        # ---- a cancelled call really ends
        def told_(mode):
            i = program(mode); says, took = cancel(i); m = said(own(i)); call = next(q['id'] for q in m if q.get('method') == 'tools/call')
            return says == 'Stopped.' and took < 3 and [q['params']['requestId'] for q in m if q.get('method') == 'notifications/cancelled'] == [call] and not alive('server.py ' + mode) or (says, took, m, alive('server.py ' + mode))
        check('cancel, program: it is told, and ends', lambda: told_('wait'))
        check('cancel, program of 2026-07-28: it is told, and ends', lambda: told_('modern-wait'))
        def stubborn():
            dur = '47.%06d' % (os.getpid() % 1000000)   # this run's own helper length, so another run's helper on the Mac is not counted
            i = x.save(dict(name='Stubborn', kind='program', target=[PY, '-I', mcp, 'stubborn', dur], secrets=[]))
            c = M['connect'](x.ready(i), go); helper = bool(soon(lambda: alive('sleep ' + dur))); c.way.close(); r = cancel(i)
            return helper and r[0] == 'Stopped.' and r[1] < 4 and not alive('server.py stubborn ' + dur, 'sleep ' + dur) or (helper, r, alive('server.py stubborn ' + dur, 'sleep ' + dur))
        check('cancel, a program that ignores every request to end, with a helper in a session of its own: nothing is left', stubborn)
        def deaf():
            i, stop, out = program('deaf'), threading.Event(), []
            c = M['connect'](x.ready(i), stop)
            def run():
                try: c.call('order', dict(items=['x' * 300000]))
                except Trouble as e: out.append(str(e))
                c.way.close(); out.append('closed')
            w = threading.Thread(target=run, daemon=True); w.start(); time.sleep(.5); stop.set(); w.join(6)
            return out == ['Stopped.', 'closed'] and not alive('server.py deaf') or out
        check('cancel, a program that no longer reads: the call ends all the same', deaf)
        def bystander():
            i, j = program('wait'), program('good'); c = M['connect'](x.ready(j), go)
            try: cancel(i); return names(c) == ['stock', 'order']
            finally: c.way.close()
        check('cancel: the program of another connection goes on', bystander)
        url, told = serve('slow')
        def site(url, told, wanted):
            i = web(url + '/mcp'); says, took = cancel(i); soon(lambda: any('gone' in m for m in said(told))); m = said(told); call = next(q['id'] for q in m if q.get('method') == 'tools/call')
            return says == 'Stopped.' and took < 4 and any(q.get('gone') == call for q in m) and [q['params']['requestId'] for q in m if q.get('method') == 'notifications/cancelled'] == [call] * wanted or (says, took, m[-3:])
        check('cancel, web server: it is told, the connection is closed', lambda: site(url, told, 1))
        check('the session is closed at the end', lambda: [m for m in said(told) if 'verb' in m] == [dict(verb='DELETE', session='s1', auth='Bearer sesame-123')])
        url, told = serve('modern-slow')
        check('cancel, web server of 2026-07-28: closing the answer is the message', lambda: site(url, told, 0))
        def late():
            i = program('wait'); c = M['connect'](x.ready(i), go); real = c.way.ask
            c.way.ask = lambda m, seconds, stop: real(m, 1, stop)
            try: return refuses(lambda: stock(c), 'did not answer within 1 second') is True and bool(soon(lambda: any(q.get('method') == 'notifications/cancelled' for q in said(own(i)))))
            finally: c.way.close()
        check('a call that takes too long is cancelled in the same way', late)
        url, told = serve('forget')
        check('a web server that forgot the connection: said, and the next connection works', lambda: refuses(lambda: use(web(url + '/mcp'), stock), 'no longer knows this connection') is True and use(web(url + '/mcp'), names) == ['stock', 'order'])

        # ---- passwords
        flag = t / 'revoked'; url, told = serve('good', REVOKED=str(flag))
        def revoked():
            i = web(url + '/mcp'); c = M['connect'](x.ready(i), go); first = stock(c)[0][:4]; flag.touch(); before = len(said(told))
            try: r = refuses(lambda: stock(c), 'expired or been withdrawn'); sent = [m for m in said(told)[before:] if m.get('method') == 'tools/call']
            finally: c.way.close(); flag.unlink()
            return first == 'fern' and r is True and len(sent) == 1 or (first, r, len(sent))
        check('a token withdrawn between two calls: refused with the reason, not tried again', revoked)
        def separate():
            a, told_a = serve('good'); b, told_b = serve('good'); c, told_c = serve('modern')
            i, j = web(a + '/mcp'), web(b + '/mcp', 'other-token-55'); k = web(c + '/mcp'); p = program('good', secrets=['API_KEY'], values=dict(API_KEY=KEY)); q = program('good')
            use(i, stock); use(k, stock); refuses(lambda: use(j, names), '401'); use(p, names); none = use(q, stock)[0]
            A, B = told_a.read_text(), told_b.read_text()
            return 'sesame-123' in A and 'other-token-55' not in A and 'other-token-55' in B and 'sesame-123' not in B and all(KEY not in f.read_text() for f in t.glob('told*')) and 'Key ends none' in none
        check('each server sees its own token only', separate)
        def named_header():
            u, f = serve('good'); h = M['heads']({'X-Key': 'Key ${SHOP_KEY}', 'X-Version': '2'}); i = web(u + '/key'); db.execute('update links set env=? where id=?', (json.dumps(h), i)); db.commit()
            got = use(i, names); sent = said(f)[0]['headers']; return got == ['stock', 'order'] and sent['x-key'] == 'Key sesame-123' and sent['x-version'] == '2' and 'authorization' not in sent or (got, sent)
        check('a service that wants its token under another name gets it there and nowhere else', named_header)
        check('headers that would change the message or need two passwords are refused', lambda: all(isinstance(M['heads'](h), str) for h in ({'Host': 'x'}, {'Mcp-Name': 'x'}, {'A': '${B}', 'C': '${D}'}, {'A b': 'x'}, {'A': 'x\r\nB: y'})))
        def moved():
            u, f = serve('good'); i = web(url + '/mcp'); x.save(dict(id=i, name='Elsewhere', kind='web', target=u + '/mcp')); r = refuses(lambda: use(i, names), '401')
            return r is True and 'sesame' not in f.read_text()
        check('another address: the token of the old one is not sent', moved)
        def swapped():   # the list says another address than the one the token was entered for, as after restoring an older backup
            u, f = serve('good'); i = web(url + '/mcp'); db.execute('update links set target=? where id=?', (json.dumps(u + '/mcp'), i)); db.commit(); r = refuses(lambda: use(i, names), 'Enter it again'); sent = f.read_text()
            x.save(dict(id=i, name='Swapped', kind='web', target=u + '/mcp', values=dict(TOKEN='sesame-123')))
            return r is True and not sent and use(i, names) == ['stock', 'order'] or (r, sent)
        check('a list that was exchanged: the token is not sent until it is entered again', swapped)
        def older():
            i = web(url + '/mcp'); vault.pop('connection %d for' % i, None); return use(i, names) == ['stock', 'order'] and 'connection %d for' % i in vault
        check('a password saved before this version keeps working', older)
        def traces(mode):
            i = program(mode, secrets=['API_KEY'], values=dict(API_KEY=KEY)); r = x.ready(i); texts = []
            c = M['connect'](r, go); folder = P(c.way.temp.name)
            try: f = c.tools(); x.learned(i, f); texts.append(json.dumps(f))
            except Trouble as e: texts.append(str(e))
            try: texts.append(stock(c)[0])
            except Trouble as e: texts.append(str(e))
            texts += [q.read_text('utf-8', 'replace') for q in folder.rglob('*') if q.is_file()]; c.way.close()
            texts += [json.dumps(x.view()), P('h.db').read_bytes().decode('latin1'), subprocess.run(['/bin/ps', '-axo', 'command='], capture_output=True, text=True).stdout]
            forms = [KEY[:9], KEY[-9:], base64.b64encode(KEY.encode()).decode()[:12]]
            return [(n, w) for n, s in enumerate(texts) for w in forms if w in s] or True
        check('no trace of a password: tool descriptions, errors cut in the middle, the database, the list of processes', lambda: traces('leak'))
        check('no trace of a password: last words of a program that ended', lambda: traces('die-long'))
        def shows_reason():   # a Node program that stops at the start prints its reason, then a long stack; the reason must survive
            i = program('stack'); c = None
            try: c = M['connect'](x.ready(i), go); names(c); msg = 'it did not end'
            except Trouble as e: msg = str(e)
            finally:
                if c: c.way.close()
            return ('It said:' in msg and 'SHOP_API_KEY is not set' in msg and 'Get a key' in msg and 'at run' not in msg) or msg
        check('a program that ends with a stack trace: the reason is shown, not the stack', shows_reason)
        check('a token with a line break is refused, not sent or shown', lambda: refuses(lambda: web(url + '/mcp', 'abc\rdef-secret'), 'token') is True and refuses(lambda: web(url + '/mcp', 'abc\rdef-secret'), 'def-secret') is not True)
        def gone():
            i = web(url + '/mcp'); x.remove(i); return not [k for k in vault if k.startswith('connection %d ' % i)]
        check('a removed connection leaves no password behind', gone)
        check('the Keychain of this Mac is refused in tests', lambda: all(refuses(f, 'the Keychain is not used') is True for f in (lambda: M['Vault']().get('x'), lambda: M['Vault']().put('x', 'y'), lambda: M['Vault']().drop('x'), lambda: M['Vault']().find('x'))))
    finally:
        for s in servers: s.terminate(); s.wait(); s.stdout.close()
        db.close(); os.chdir(here)
# Connect, as the button does it (tryout in release.py): no tool is switched on yet, so the program gets no files of the open project, whatever is open and allowed
import ast, types
fn = next(n for n in ast.parse((here / 'release.py').read_text()).body if isinstance(n, ast.FunctionDef) and n.name == 'tryout')
def button(where, scope):
    got, done = [], threading.Event(); way = types.SimpleNamespace(tools=lambda: [], way=types.SimpleNamespace(close=lambda: None))
    app = dict(threading=threading, trying=set(), quitting=threading.Event(), Trouble=Trouble, AppHelper=types.SimpleNamespace(callAfter=lambda f: f()), emit=lambda v: done.set(),
               extend=types.SimpleNamespace(ready=lambda i: dict(where=where, scope=scope, folder='Change'), here=lambda: '/made-up/open', learned=lambda *a: None, view=lambda: {}),
               extends=dict(fits=M['fits'], hide=M['hide'], connect=lambda r, stop, project=None: got.append(project) or way))
    exec(compile(ast.Module(body=[fn], type_ignores=[]), 'release.py', 'exec'), app); app['tryout'](1, 1); done.wait(5); return got
check('Connect gives no files of the open project', lambda: [button('new', []), button('', None), button('x', ['/made-up/open'])] == [[None]] * 3)
print('%s versions, cancelling and passwords of connections' % ('PASS' if not bad else 'FAIL (%d)' % bad)); sys.exit(1 if bad else 0)
