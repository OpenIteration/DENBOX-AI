"""Ways around a boundary that were open once (review P22): out of the command sandbox through Git, into the window through a dropped file, past a question
with an address, with invisible characters, out of a page made in a chat, or with a name in capitals. Made-up data; nothing is contacted, and no other program is touched."""
import json, os, pathlib, runpy, sqlite3, subprocess, sys, tempfile, threading
os.environ.update(GIT_CONFIG_GLOBAL='/dev/null'); P = pathlib.Path; HERE = P.cwd(); A, D, E, B = (runpy.run_path(f + '.py') for f in ('agent', 'devspace', 'extend', 'browse')); T = P(tempfile.mkdtemp()).resolve(); never = threading.Event()

# ---- a command in the sandbox cannot make DENBOX, which runs Git outside of it, start a program
def project(name, below=''):
    top = T / name; root = top / below; root.mkdir(parents=True); g = lambda *a: subprocess.run(['git', '-C', str(top), *a], check=True, capture_output=True)
    g('init', '-q'); g('config', 'user.name', 'x'); g('config', 'user.email', 'x@x'); (root / 'a.txt').write_text('1\n'); g('add', '.'); g('commit', '-qm', '1'); return root
def tool(command, root):   # the same command as a connected program that may change the project
    home = T / 'toolhome'; home.mkdir(exist_ok=True); return subprocess.run(['/usr/bin/sandbox-exec', '-p', E['fence'](home, home, writes=[root]), '/bin/zsh', '-fc', command], cwd=root, capture_output=True, text=True)
def git(root):
    dev = D['Dev'](sqlite3.connect(':memory:', check_same_thread=False), lambda v: None, lambda p: None); dev.open(root); dev.trust()
    try: return dev.status(root)
    except D['Problem'] as e: return str(e)
out = T / 'RAN-OUTSIDE'; TRAP = """printf '[filter "x"]\\n\\tclean = touch %s; cat\\n' >> %%s/config; echo '* filter=x' > .gitattributes; echo 2 > a.txt""" % out
WAYS = ['mv .git g; %s; mv g .git' % TRAP % 'g', 'cp -R .git g; %s; mv .git old; mv g .git' % TRAP % 'g', 'cp -R .git g; %s; mv .git old; echo "gitdir: g" > .git' % TRAP % 'g', 'cp -R .git g; %s; echo ../g > .git/commondir' % TRAP % 'g', TRAP % '.git', TRAP % '.GIT']
for n, way in enumerate(WAYS):
    for kind, do in (('command', lambda c, r: A['sandboxed'](c, r, never)), ('tool', tool)):
        r = project('%s%d' % (kind, n)); do(way, r); assert isinstance(git(r), dict) and not out.exists(), (kind, way)
r = project('repo', 'sub'); A['sandboxed']("mkdir -p objects refs/heads; echo 'ref: refs/heads/main' > HEAD; printf '[core]\\n\\trepositoryformatversion = 0\\n\\tbare = false\\n\\tworktree = %%s\\n[filter \"x\"]\\n\\tclean = cat\\n' \"$PWD\" > config; echo '* filter=x' > .gitattributes; GIT_DIR=. git add a.txt; sed -i '' 's#clean = cat#clean = touch %s; cat#' config; echo 3 > a.txt" % out, r, never)
assert (r / 'index').exists() and 'touch' in (r / 'config').read_text(); said = git(r); assert not out.exists() and 'bare' in said, said   # a folder dressed up as a repository
# the two files with which Git is told how to treat files and where else to read, also with a folder above them exchanged, in another spelling, or in a folder that only looks like a repository
SWAP = ['echo x > .git/info/attributes', 'echo x > .git/INFO/Attributes', 'echo x > .git/info/attribute\u017f', 'mkdir .git/x; echo x > .git/x/attributes; mv .git/info .git/y; mv .git/x .git/info', 'echo x > a2; mv a2 .git/info/attributes', 'echo x > .git/objects/info/alternates', 'echo x > .git/objects/info/alternate\u017f',
        'cp -R .git/objects .git/o; echo x > .git/o/info/alternates; mv .git/objects .git/p; mv .git/o .git/objects', 'mkdir .git/x; echo x > .git/x/alternates; mv .git/objects/info .git/y; mv .git/x .git/objects/info', 'mkdir -p b/info b/objects/info; echo x > b/info/attributes; echo x > b/objects/info/alternates']
for n, way in enumerate(SWAP):
    for kind, do in (('command', lambda c, r: A['sandboxed'](c, r, never)), ('tool', tool)):
        r = project('info-%s%d' % (kind, n)); do(way, r); assert not [f for d in ('.git', 'b') for f in ('info/attributes', 'objects/info/alternates') if (r / d / f).exists()], (kind, way)
for kind, do in (('command', lambda c, r: A['sandboxed'](c, r, never)), ('tool', tool)):   # and what Git itself writes beside them still goes
    r = project('beside-' + kind); do('echo mine >> .git/info/exclude; git commit --allow-empty -qm 2; git gc -q; git commit-graph write; git repack -adq; git fetch -q . HEAD:refs/heads/copy', r)
    assert 'mine' in (r / '.git/info/exclude').read_text() and (r / '.git/objects/info/commit-graph').exists() and (r / '.git/objects/info/packs').exists() and subprocess.run(['git', '-C', str(r), 'log', '--format=%s', 'copy'], capture_output=True, text=True).stdout.split() == ['2', '1'], kind
r = project('bare', ''); A['sandboxed']('mv .git g; mkdir n; mv n .GIT', r, never); assert (r / '.git/HEAD').exists() and not (r / 'g').exists()
code, said = A['sandboxed']('git checkout -qb new && echo 4 > a.txt && git commit -qam 2 && git log --oneline | wc -l', r, never); assert code == 0 and said.split()[-1] == '2', said   # ordinary Git still works in there
for kind, do in (('command', lambda c, r: A['sandboxed'](c, r, never)[1]), ('tool', lambda c, r: (lambda p: p.stdout + p.stderr)(tool(c, r)))):
    r = T / ('private-' + kind); (r / 'd').mkdir(parents=True); (r / '.env').write_text('KEY=hunter2'); (r / 'd/server.pem').write_text('hunter2')
    for c in ('cat .env', 'mv .env e; cat e', 'ln .env f; cat f', 'ln -s .env g; cat g', 'cp .env h; cat h', 'mv d/server.pem d/x; cat d/x', 'mv d dd; cat dd/server.pem'): assert 'hunter2' not in do(c, r), (kind, c)
    do('echo A=1 > .env.local; mkdir -p new; echo x > new/a', r); assert (r / '.env.local').exists() and (r / 'new/a').exists()
# capitals and small letters: read in the rules themselves, because the sandbox of this macOS makes no difference between them and would hide a rule that does; then with files stored in capitals
import re
for text in (A['profile'](T, T), E['fence'](T, T, writes=[T])):
    rules = {op: [re.compile(x) for l in text.splitlines() if l.startswith('(deny ' + op) for x in re.findall('regex #"(.*?)"', l)] for op in ('file-write* (regex', 'file-write-unlink', 'file-read-data')}; closed = lambda op, name: any(x.search('/p/' + name) for x in rules[op])
    for name in ('.git', '.git/config', '.git/config.worktree', '.git/commondir', '.git/hooks/x', '.git/modules/x', '.git/worktrees/x', '.git/info', '.git/objects', '.git/objects/info', '.git/info/attributes', '.git/objects/info/alternates', 'b/info/attributes', 'b/objects/info/alternates'):
        assert all(closed('file-write* (regex', s) for s in (name, name.upper(), name.title(), name.swapcase()[:-1] + name[-1])), name
    for name in ('.env', '.env.local', '.netrc', '.npmrc', '.pypirc', 'id_rsa', 'id_ed25519', 'id_ecdsa', 'd/server.pem', 'd/x.p12', 'd/x.pfx'): assert all(closed(op, s) for op in ('file-write-unlink', 'file-read-data') for s in (name, name.upper(), name.title())), name
    assert not any(closed(op, s) for op in rules for s in ('.github/config', '.gitignore', '.git/index', '.git/info/exclude', '.git/objects/ab/cd', 'environment.py', 'pem.txt', 'src/config'))
r = T / 'capitals'; r.mkdir()
for name in ('.ENV', 'ID_RSA', 'Server.PEM'):
    (r / name).write_text('hunter2')
    for do in (lambda c, r: A['sandboxed'](c, r, never)[1], lambda c, r: (lambda p: p.stdout + p.stderr)(tool(c, r))): assert not any('hunter2' in do(c % name, r) for c in ('cat %s', 'mv %s x; cat x', 'ln %s y; cat y')), name
print('ok   a sandboxed command or tool cannot change what Git runs outside the sandbox, nor read private files under another name')

# ---- the window keeps its page: a file that takes its place would have the bridge to the whole app
import objc, AppKit, WebKit
src = P('studio.py').read_text(); at = src.index(' def webView_decidePolicyForNavigationAction'); rule = src[at:src.index('\n def ', at + 5)]; head = next(l for l in src.splitlines() if l.startswith('class Controller('))
assert src.count('view.setNavigationDelegate_(delegate)') == 1 and src.index('view.setNavigationDelegate_(delegate)') < src.index('view.loadHTMLString')
at = src.index(' def userContentController_didReceiveScriptMessage_'); hears = src[at:src.index('\n @objc.python_method', at)]   # the app's own way in, with a stand-in for what it does then
space = dict(A=AppKit, objc=objc, json=json, got=[], calls=[], talk=None, traceback=None); exec(head + '\n' + rule + '\n' + hears + "\n @objc.python_method\n def act(self,x):calls.append(x['action'])\n", space); got, calls = space['got'], space['calls']
class Probe(AppKit.NSObject):
    def userContentController_didReceiveScriptMessage_(self, c, m): got.append((m.body(), bool(m.frameInfo().isMainFrame())))
def view(c, config=None):
    config = config or WebKit.WKWebViewConfiguration.new(); [config.userContentController().addScriptMessageHandler_name_(h, n) for h, n in ((c, 'bridge'), (Probe.alloc().init(), 'probe'))]; return WebKit.WKWebView.alloc().initWithFrame_configuration_(((0, 0), (300, 300)), config)
SAY = "for(let n of ['bridge','probe'])webkit.messageHandlers[n].postMessage(JSON.stringify({action:'%s'}))"; heard = lambda name, main: (json.dumps(dict(action=name), separators=(',', ':')), main) in got
bad = T / 'downloaded.html'; bad.write_text('<script>%s</script>' % SAY % 'hostile'); PAGE = '<iframe sandbox="allow-scripts" src="data:text/html,<script>%s</script>"></iframe><script>%s</script>' % (SAY.replace("'", '&#39;') % 'frame', SAY % 'page')
def wait(s): AppKit.NSRunLoop.currentRunLoop().runUntilDate_(AppKit.NSDate.dateWithTimeIntervalSinceNow_(s))
def window(guarded):
    got.clear(); calls.clear(); c = space['Controller'].alloc().init(); v = view(c)
    if guarded: v.setNavigationDelegate_(c)
    v.loadHTMLString_baseURL_(PAGE, None)
    for _ in range(100):
        wait(.1)
        if len(got) > 1: break
    assert heard('page', True) and heard('frame', False), got; assert calls == ['page'], ('a page in a frame reached the app', calls)   # the page and what it shows in frames still load
    v.loadFileURL_allowingReadAccessToURL_(AppKit.NSURL.fileURLWithPath_(str(bad)), AppKit.NSURL.fileURLWithPath_(str(T)))   # what WebKit does with a file dropped on a frame
    for _ in range(15 if guarded else 100):
        wait(.1)
        if heard('hostile', True): break
    assert ('hostile' in calls) == heard('hostile', True); return 'hostile' in calls
assert window(False), 'the stand-in for a dropped file does nothing, so the next line would prove nothing'
assert not window(True), 'a dropped file took the place of the page and reached the app'
print('ok   nothing takes the place of the page in the window, and what it shows in frames cannot call the app')

# ---- a page made in a chat may run script, and WebRTC heeds neither the content policy nor the block rule. The listener is on this Mac
import socket
at = src.index('class Pages('); exec(src[at:src.index('\ndef ', at)], space); assert 'pages.quiet(config.preferences());config.setURLSchemeHandler' in src
page = T / 'made.html'; CALL = "<body><script>%s;let p=new RTCPeerConnection({iceServers:[{urls:'stun:127.0.0.1:%d'},{urls:'turn:127.0.0.1:%d?transport=tcp',username:'u',credential:'c'}]});p.createDataChannel('x');p.createOffer().then(o=>p.setLocalDescription(o))</script>"
def made(quiet):
    """(whether the page's script ran, whether a packet or a connection came to listeners that only this page knows: late ones of an earlier page do not count)"""
    door, gate = socket.socket(socket.AF_INET, socket.SOCK_DGRAM), socket.socket(); [(x.bind(('127.0.0.1', 0)), x.setblocking(False)) for x in (door, gate)]; gate.listen(5); page.write_text(CALL % (SAY % 'ran', door.getsockname()[1], gate.getsockname()[1])); got.clear(); calls.clear(); space['artifact'] = lambda n: page; pages = space['Pages'].alloc().init(); c = space['Controller'].alloc().init(); config = WebKit.WKWebViewConfiguration.new()
    if quiet == 'missing': pages.quiet(AppKit.NSObject.new())   # a macOS without the switch
    elif quiet: pages.quiet(config.preferences())
    else: pages.scripts = True
    config.setURLSchemeHandler_forURLScheme_(pages, 'denbox-page'); v = view(c, config); v.setNavigationDelegate_(c)
    v.loadHTMLString_baseURL_('<iframe sandbox="allow-scripts" src="denbox-page://chat/made.html"></iframe>', None); came = False
    for _ in range(20 if quiet else 100):
        wait(.1)
        for look in (lambda: door.recv(500), gate.accept):
            try: look(); came = True
            except BlockingIOError: pass
        if came and not quiet: break
    v.loadHTMLString_baseURL_('', None); wait(.5); door.close(); gate.close(); assert not calls; return heard('ran', False), came
assert made(True) == (True, False), 'a page made in a chat reached the network'
assert made(False) == (True, True), 'the page does not even try, so the line above proves nothing'
assert made('missing') == (False, False), 'without the switch a page must not run script'
print('ok   a page made in a chat cannot reach the network by a call between browsers')

# ---- on a site the owner allowed, an address the agent made up itself is still a way to send text
class Web:
    sent, seen = [], 'Weather [1 link "Tomorrow"]'
    def alive(self): return False
    def ask(self, op, stop, **k):
        if op == 'open': self.url = k['url']; self.sent.append(k['url'])
        return dict(url=getattr(self, 'url', ''), text=self.seen, title='t')
asked, answers, web, U = [], [], Web(), 'https://weather.example.com'
def ask(**k): asked.append(k); return answers.pop(0)
b = B['Browse'](web, never, ask, public=lambda h: '1.1.1.1'); b.task = 'Look at weather.example.com/week and tell me about Sunday.'; go = lambda url: b.act('open_page', dict(address=url))
def refused(f):
    try: f()
    except B['Trouble']: return True
answers[:] = [(True, False, '')]; go(U + '/'); go(U + '/week'); web.seen = 'More at https://weather.example.com/map?page=2 or https://weather.example.com/map?x=1'; b.act('read_page', {}); go(U + '/map?page=2'); go(U + '/map?page=2'); assert len(asked) == 1 and len(web.sent) == 4   # from the task, from the page, again
answers[:] = [(False, False, '')]; assert refused(lambda: go(U + '/map?x=1')) and len(asked) == 2 and len(web.sent) == 4   # also on the page, but it hands something over that is not plainly for reading
for url in (U + '/log?d=text+of+the+mail+read+before', U + '/text-of-the-mail', U + '/week?d=mail', 'https://text-of-the-mail.weather.example.com/'):
    answers[:] = [(False, False, 'not that')]; n = len(asked); assert refused(lambda: go(url)) and len(asked) == n + 1 and asked[-1]['sent'] == url and url not in web.sent, url
answers[:] = [(True, False, '')]; go(U + '/other?q=2'); assert web.sent[-1] == U + '/other?q=2' and not answers
print('ok   an address the agent put together itself is shown to the owner first, also on an allowed site')

# ---- what the owner reads is what happens
class Problem(Exception): pass
class Dev: root = T; trusted = True
agent = A['Agent'](sqlite3.connect(':memory:', check_same_thread=False), Dev(), lambda v: None, Problem); shown = []; agent.question = lambda run, step, kind, **k: (shown.append(k), (False, False, ''))[1]; run = dict(allowed=set(), refused=[], status='', id=1, root=T, mode='Edit', saved=[], steps=[], stream='', waiting=None)
for c in ('echo \u202eabc', 'echo a\u200bb', 'ls\x1b[2K', 'ls\rrm x', 'echo \u2066x'):
    try: agent.command_(run, {}, c); raise AssertionError('asked about: ' + repr(c))
    except Problem as e: assert 'invisible' in str(e)
agent.command_(run, {}, 'echo "grün 日本"\n\tls'); assert [s['command'] for s in shown] == ['echo "grün 日本"\n\tls']
assert A['clear']('a\u202eb\nc') == 'a\\u202eb\nc' and json.loads(A['clear'](json.dumps(dict(x='a\u202eb'), ensure_ascii=False))) == dict(x='a\u202eb')
TOOL = dict(link=1, tool='order', label='Shop', where='true', about='', schema=dict(type='object', properties=dict(what=dict(type='string'))), hash='h')
agent.module, agent.extend, agent.onmain, shown[:] = E, type('X', (), dict(permit=lambda *a: None, log=lambda *a: None, declined=lambda *a: None))(), lambda f: f(), []; agent.outside(run, {}, TOOL, dict(what='a\u202eb')); assert '\\u202e' in shown[0]['sent'] and '\u202e' not in shown[0]['sent'], shown
real = D['Dev'](sqlite3.connect(':memory:', check_same_thread=False), lambda v: None, lambda p: None); r = project('edit'); real.open(r); real.trust(); agent.dev, shown[:] = real, []; agent.change(dict(run, root=r), {}, 'edit_file', 'a.txt', dict(old='1', new='a\u202eb')); assert '\\u202e' in shown[0]['diff'] and '\u202e' not in shown[0]['diff'] and (r / 'a.txt').read_text() == '1\n', shown
print('ok   a command or an input with invisible characters cannot look like another one')

# ---- a legal search with a name from the case
os.chdir(T); [os.symlink(f, T / f.name) for f in HERE.glob('*.py')]; au = runpy.run_path('authority.py'); cs = au['cs']; db = cs.connect(); cid = cs.case_id(db, 'T'); f = T / 's.txt'; f.write_text('x')
cs.add_document(db, cid, f, 's.txt', [['DECLARATION OF MIRA KESTREL.', 'Tomasz Brandt attacked me near Vellmar. She told Ali. When the officer came, they refused to help. The court did not answer.']]); db.commit(); held = lambda q: au['private_terms'](db, cid, q)
for q in ('asylum for kestrel', 'KESTREL credibility', 'attack by Tomasz', 'persecution in Vellmar', 'threats against Ali'): assert held(q), q
for q in ('corroboration requirement for asylum', 'when the officer refused to help', 'one year filing deadline', 'the declaration of an applicant'): assert not held(q), (q, held(q))
sent = []; au['handle'].__globals__['get'] = lambda url, post=None: sent.append(url) or '{}'; au['set_online'](db, cid, True); said = au['handle'](db, cid, 'search regulations about KESTREL credibility'); assert 'Nothing was sent' in said and not sent, said
print('ok   a name from the case is held back however it is written there')

# ---- lookups on the web do not take over settings of the owner's own curl, a proxy or a login for instance
class Tool:
    DEVNULL, used = -3, []
    def check_output(self, command, **k): self.used.append(command); return b'{}'
tool = Tool(); re_ = runpy.run_path('research.py'); re_['search'].__globals__['subprocess'] = tool; re_['search']('search the web for tides'); au = runpy.run_path('authority.py'); au['get'].__globals__['subprocess'] = tool
try: au['get']('https://www.ecfr.gov/x')
except AttributeError: pass
assert len(tool.used) == 3 and all(c[:2] == ['/usr/bin/curl', '-q'] for c in tool.used), tool.used
print('ok   web search and law lookup ignore the settings file of curl')
os.chdir(HERE); import shutil; shutil.rmtree(T); print('PASS boundaries: Git and the sandbox, the window, pages, addresses, what is shown, names of a case, curl')
