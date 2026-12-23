"""Ways around a boundary that were open once (review P22): out of the command sandbox through Git, into the window through a dropped file, past a question
with an address, with invisible characters, out of a page made in a chat, or with a name in capitals. Made-up data; nothing is contacted, and no other program is touched."""
import json, os, pathlib, runpy, sqlite3, subprocess, sys, tempfile, threading
P = pathlib.Path; HERE = P.cwd(); A, D, E, B = (runpy.run_path(f + '.py') for f in ('agent', 'devspace', 'extend', 'browse')); T = P(tempfile.mkdtemp()).resolve(); never = threading.Event()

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
r = project('bare', ''); A['sandboxed']('mv .git g; mkdir n; mv n .GIT', r, never); assert (r / '.git/HEAD').exists() and not (r / 'g').exists()
code, said = A['sandboxed']('git checkout -qb new && echo 4 > a.txt && git commit -qam 2 && git log --oneline | wc -l', r, never); assert code == 0 and said.split()[-1] == '2', said   # ordinary Git still works in there
for kind, do in (('command', lambda c, r: A['sandboxed'](c, r, never)[1]), ('tool', lambda c, r: (lambda p: p.stdout + p.stderr)(tool(c, r)))):
    r = T / ('private-' + kind); (r / 'd').mkdir(parents=True); (r / '.env').write_text('KEY=hunter2'); (r / 'd/server.pem').write_text('hunter2')
    for c in ('cat .env', 'mv .env e; cat e', 'ln .env f; cat f', 'ln -s .env g; cat g', 'cp .env h; cat h', 'mv d/server.pem d/x; cat d/x', 'mv d dd; cat dd/server.pem'): assert 'hunter2' not in do(c, r), (kind, c)
    do('echo A=1 > .env.local; mkdir -p new; echo x > new/a', r); assert (r / '.env.local').exists() and (r / 'new/a').exists()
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

os.chdir(HERE); import shutil; shutil.rmtree(T); print('PASS boundaries')
