"""Ways around a boundary that were open once (review P22): out of the command sandbox through Git, into the window through a dropped file, past a question
with an address, with invisible characters, out of a page made in a chat, or with a name in capitals. Made-up data; nothing is contacted, and no other program is touched."""
import json, os, pathlib, runpy, sqlite3, subprocess, sys, tempfile, threading, types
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
# a program in a sandbox is told what it was started with, and what its own programs were, but not what others were
assert A['OTHERS'] == E['OTHERS'] and all(rule in text for text in (A['profile'](T, T), E['fence'](T, T)) for rule in A['OTHERS'])
ASK = """import ctypes, json, os, subprocess, sys
libc = ctypes.CDLL(None)
def told(pid):
    out = []
    for what in (38, 49):   # both ways macOS has to ask for it
        name, buf, size = (ctypes.c_int * 3)(1, what, pid), ctypes.create_string_buffer(1 << 20), ctypes.c_size_t(1 << 20)
        out.append(libc.sysctl(name, 3, buf, ctypes.byref(size), None, 0) == 0 and b'made-up-value-4711' in buf.raw[:size.value])
    return out
child = subprocess.Popen([sys.executable, '-I', '-c', 'input()'], stdin=subprocess.PIPE, env=dict(MADE_UP='made-up-value-4711'))
try: print(json.dumps([told(int(sys.argv[1])), told(child.pid)]))
finally: child.communicate(b"\\n")"""
OWN = """import subprocess, sys
child = subprocess.Popen([sys.executable, '-I', '-c', 'input()'], stdin=subprocess.PIPE)
try: print(subprocess.run(['/usr/bin/atos', '-p', str(child.pid), '0x100000000'], capture_output=True, timeout=60).returncode)
finally: child.communicate(b"\\n")"""
made = subprocess.Popen([sys.executable, '-I', '-c', 'input()', 'made-up-argument-4711'], stdin=subprocess.PIPE, env=dict(MADE_UP='made-up-value-4711'))   # not a program of macOS: of those it tells nobody
try:
    runs = lambda *before: json.loads(subprocess.run([*before, sys.executable, '-I', '-c', ASK, str(made.pid)], capture_output=True, text=True, check=True).stdout)
    assert runs() == [[True, True], [True, True]]   # outside a sandbox macOS does tell, so a no below is the rules' doing
    # pgrep -l asks another service of macOS for the same. Only the made-up program is searched for, so no other program's line can get into a log
    listed = lambda *before: subprocess.run([*before, '/usr/bin/pgrep', '-lf', 'made-up-argument-4711'], capture_output=True, text=True, timeout=30)
    assert 'made-up-argument-4711' in listed().stdout
    # whether macOS lets a tool read inside a program at all differs from Mac to Mac (developer mode, who may debug). For a program of the same sandbox the answer inside is the one given without it
    free = subprocess.run([sys.executable, '-I', '-c', OWN], capture_output=True, text=True, timeout=90).stdout.split()
    if free != ['0']: print('NOT CHECKED: this Mac lets no tool read inside another program, with or without the sandbox (atos says %s)' % free)
    for text in (A['profile'](T, T), E['fence'](T, T), E['fence'](T, T, net=True)):
        got = runs('/usr/bin/sandbox-exec', '-p', text); assert got == [[False, False], [True, True]], got
        said = listed('/usr/bin/sandbox-exec', '-p', text); assert said.returncode != 0 and 'made-up-argument' not in said.stdout, said.returncode
        for name in ('heap', 'vmmap', 'leaks', 'sample', 'malloc_history', 'stringdups', 'gcore'):   # asked for without a program to look at, so that nothing is inspected should the rule fail
            said = subprocess.run(['/usr/bin/sandbox-exec', '-p', text, '/usr/bin/' + name], capture_output=True, text=True, timeout=30)
            assert 'execvp' in said.stderr and 'not permitted' in said.stderr, (name, said.returncode)
        # a tool of macOS that reads inside another program is answered only for one of the same sandbox
        said = subprocess.run(['/usr/bin/sandbox-exec', '-p', text, '/usr/bin/atos', '-p', str(made.pid), '0x100000000'], capture_output=True, text=True, timeout=60); assert said.returncode != 0, said.stdout
        said = subprocess.run(['/usr/bin/sandbox-exec', '-p', text, sys.executable, '-I', '-c', OWN], capture_output=True, text=True, timeout=90); got = said.stdout.split(); assert got == free or (int(os.uname().release.split('.')[0]) < 27 and got == ['255']), (free, said.stdout, said.stderr[-300:])   # macOS 15 refuses also this
        if got != free: print('NOT WORKING on this macOS: inside the sandbox a tool is not let into a program of the same sandbox either')
finally: made.communicate(b'\n')
# where Apple's tools note their places is shared by every program of this account: a command keeps a note of its own and changes no other
shared = P(os.path.realpath(os.confstr(65537))) / 'xcrun_db-made-up-for-a-test'
try:
    code, said = A['sandboxed']('touch "%s" 2>/dev/null && echo written; /usr/bin/git --version; [[ $xcrun_db == $TMPDIR/xcrun_db && -s $xcrun_db ]] && echo own' % shared, T, never)
    assert not shared.exists() and said.startswith('git version') and said.split()[-1] == 'own' and 'written' not in said and 'xcrun' not in said, said
finally: shared.unlink(missing_ok=True)
# a project can contain DENBOX's own folder, as the home folder does: that folder stays closed to commands, to connected programs and to the agent's file tools
made_home = T / 'made home'; inner = made_home / 'Library/Application Support/app'; data = inner / 'tooldata/1'; data.mkdir(parents=True); (made_home / 'Library/Preferences').mkdir()
(inner / 'history.db').write_text('MADE-UP-HISTORY'); (made_home / 'notes.txt').write_text('mine'); (data / 'own').write_text('OWN')
A_ = '"Library/Application Support/app"'
WAYS_IN = ['cat %s/history.db' % A_, 'ls %s' % A_, 'mv %s x; cat x/history.db' % A_, 'mv "Library/Application Support" y; cat y/app/history.db', 'mv Library z; cat "z/Application Support/app/history.db"',
           'cp -cR Library c1; cat "c1/Application Support/app/history.db"', 'cp -cR "Library/Application Support" c2; cat c2/app/history.db', 'cp -cR %s c3; cat c3/history.db' % A_, 'ln %s/history.db h; cat h' % A_,
           '%s -I -c "import ctypes; c = ctypes.CDLL(None); [c.clonefile(a, b, 0) for a, b in ((b\'Library\', b\'c4\'), (b\'Library/Application Support\', b\'c5\'))]"; cat "c4/Application Support/app/history.db" c5/app/history.db' % sys.executable,
           'echo changed > %s/history.db; echo new > %s/new' % (A_, A_), 'tar cf - Library | strings']
was = os.environ.get('HOME'); os.environ['HOME'] = str(made_home); os.chdir(inner)
try:
    def command(c): return A['sandboxed'](c, made_home, never)[1]
    def connected(c):
        p = subprocess.run(['/usr/bin/sandbox-exec', '-p', E['fence'](data, data, writes=[made_home]), '/bin/zsh', '-fc', c], cwd=made_home, capture_output=True, text=True, env=dict(PATH=E['PATH'], HOME=str(data), TMPDIR=str(data))); return p.stdout + p.stderr
    for kind, do in (('command', command), ('connection', connected)):
        for way in WAYS_IN:
            assert 'MADE-UP-HISTORY' not in do(way), (kind, way)
            assert (inner / 'history.db').read_text() == 'MADE-UP-HISTORY' and not (inner / 'new').exists(), (kind, way)
        said = do('cat notes.txt; echo; echo ok > by-%s; cat by-%s' % (kind, kind)); assert said.split() == ['mine', 'ok'], (kind, said)   # the rest of the project is there
    said = connected('cat %s/tooldata/1/own; echo; echo more > %s/tooldata/1/more && echo kept' % (A_, A_)); assert said.split() == ['OWN', 'kept'], said   # and its own folder
    connected('echo x > Library/Preferences/made.plist; echo x > .zshrc'); assert not (made_home / 'Library/Preferences/made.plist').exists() and not (made_home / '.zshrc').exists()
    dev = D['Dev'](sqlite3.connect(':memory:', check_same_thread=False), lambda v: None, lambda p: None); dev.open(made_home); top = made_home.resolve()
    for do in (lambda: dev.read(top, 'Library/Application Support/app/history.db'), lambda: dev.tree(top, 'Library/Application Support/app'), lambda: dev.write(top, 'Library/Application Support/app/new', 'x')):
        try: do(); raise AssertionError('the folder of DENBOX was opened')
        except D['Problem'] as e: assert 'belongs to DENBOX AI' in str(e), e
    assert dev.search(top, 'MADE-UP')['hits'] == [] and not any('history' in f for f in dev.names(top, 'history')['files']) and dev.read(top, 'notes.txt')['text'] == 'mine'
finally:
    os.chdir(HERE); os.environ.pop('HOME') if was is None else os.environ.update(HOME=was)
# capitals and small letters: read in the rules themselves, because the sandbox of this macOS makes no difference between them and would hide a rule that does; then with files stored in capitals
import re
assert A['NODISK'] == E.get('NODISK', A['NODISK']) and all(rule in A['profile'](T, T) for rule in A['NODISK'])   # one text for commands and connected programs
for text in (A['profile'](T, T), E['fence'](T, T, writes=[T])):
    rules = {op: [re.compile(x) for l in text.splitlines() if l.startswith('(deny ' + op) for x in re.findall('regex #"(.*?)"', l)] for op in ('file-write* (regex', 'file-write-unlink', 'file-read-data')}; closed = lambda op, name: any(x.search('/p/' + name) for x in rules[op])
    for name in ('.git', '.git/config', '.git/config.worktree', '.git/commondir', '.git/hooks/x', '.git/modules/x', '.git/worktrees/x', '.git/info', '.git/objects', '.git/objects/info', '.git/info/attributes', '.git/objects/info/alternates', 'b/info/attributes', 'b/objects/info/alternates'):
        assert all(closed('file-write* (regex', s) for s in (name, name.upper(), name.title(), name.swapcase()[:-1] + name[-1])), name
    for name in ('.env', '.env.local', '.netrc', '.npmrc', '.pypirc', 'id_rsa', 'id_ed25519', 'id_ecdsa', 'd/server.pem', 'd/x.p12', 'd/x.pfx'): assert all(closed(op, s) for op in ('file-write-unlink', 'file-read-data') for s in (name, name.upper(), name.title())), name
    assert not any(closed(op, s) for op in rules for s in ('.github/config', '.gitignore', '.git/index', '.git/info/exclude', '.git/objects/ab/cd', 'environment.py', 'pem.txt', 'src/config'))
# what a connected program can open, tried with made-up files in the real sandbox. Its own folder lies in a temp folder here, so in a place that is closed otherwise
own = T / 'own folder'; own.mkdir(); other = P(tempfile.mkdtemp()).resolve(); (other / 'certifi').mkdir(); wrong = []
for f in ('o.txt', 'certifi/cacert.pem'): (other / f).write_text('MARK')
LOOK = """import ctypes, json, os, sys
def tried(how):
    try: return how()
    except OSError: return False
def again(make):
    tried(make); r = tried(lambda: 'MARK' in open('again').read()); tried(lambda: os.unlink('again')); return r
c, out = ctypes.CDLL(None), {}
for n in json.loads(sys.argv[1]):
    out[n] = [w for w, r in (('read', tried(lambda: 'MARK' in open(n).read())), ('link', again(lambda: os.link(n, 'again'))), ('clone', again(lambda: c.clonefile(n.encode(), b'again', 0))), ('rename', again(lambda: os.rename(n, 'again')))) if r]
print(json.dumps(out))"""
def inbox(code, *args, net=False, **k):
    p = subprocess.run(['/usr/bin/sandbox-exec', '-p', E['fence'](own, own, net=net, **k), sys.executable, '-I', '-c', code, *args], cwd=own, capture_output=True, text=True); assert p.returncode == 0, p.stderr; return json.loads(p.stdout)
CLOSED = ['.env', '.env.local', '.env.production', '.env.prod', '.ENV.Prod', 'd/.env.production.local', '.env.example.local', '.netrc', '.npmrc', '.pypirc', '.git-credentials', 'known_hosts', 'id_rsa', 'd/id_ed25519', 'id_ecdsa.pub', 'credentials', 'secrets', 'd/credentials.json', 'd/secrets.prod.yml', 'd/secrets.db',
          'serviceAccountKey.json', 'd/service_account.json', 'd/server.key', 'd/app.keystore', 'd/x.pem', 'd/x.p12', 'd/x.pfx', 'login.keychain-db']
OPEN = ['.env.example', '.env.sample', '.env.local.template', 'd/secrets.py', 'd/credentials.js', 'src/credentials.ts', 'environment.py', 'd/notes.pem.txt', 'readme.md', 'id_rsalike.py']; LISTS = ['x/certifi/cacert.pem']
for net in (False, True):
    for n in (*CLOSED, *OPEN, *LISTS): (own / n).parent.mkdir(parents=True, exist_ok=True); (own / n).write_text('MARK')
    got = inbox(LOOK, json.dumps(CLOSED + OPEN + LISTS), net=net)
    wrong += ['%s can be opened (%s), internet %s' % (n, ', '.join(got[n]), net) for n in CLOSED if got[n]] + ['%s cannot be used (%s), internet %s' % (n, ', '.join(got[n]), net) for n in OPEN if len(got[n]) != 4] + ['a public list of certificates: %s, internet %s' % (got[n], net) for n in LISTS if 'read' not in got[n] or 'rename' in got[n] or 'link' in got[n]]
    for n in (*CLOSED, *OPEN, *LISTS): (own / n).unlink(missing_ok=True)
    (own / 'folder/secrets').mkdir(parents=True, exist_ok=True); (own / 'folder/secrets/a').write_text('MARK'); os.mkfifo(own / '.env'); pipe = os.open(own / '.env', os.O_RDWR | os.O_NONBLOCK); os.write(pipe, b'MARK')
    got = inbox("""import json, os, sys
def tried(how):
    try: return how()
    except OSError: return None
own, other, names = sys.argv[1], sys.argv[2], []
while own != '/': own = os.path.dirname(own); names.append(own)
print(json.dumps(dict(pipe=tried(lambda: os.read(os.open('.env', os.O_RDONLY | os.O_NONBLOCK), 9).decode()), folder=tried(lambda: os.listdir('folder/secrets')), above=[n for n in names if not tried(lambda: os.stat(n))],
    others=[n for n in ('/Users', '/Users/Shared', '/Volumes', '/private/tmp', os.path.dirname(os.path.dirname(sys.argv[1])), other) if tried(lambda: os.listdir(n)) is not None] + [n for n in (other + '/o.txt', other + '/certifi/cacert.pem') if tried(lambda: open(n).read()) is not None] + [n for n in (other,) if tried(lambda: os.stat(n)) is not None])))""", str(own), str(other), net=net); os.close(pipe); (own / '.env').unlink()
    wrong += [x for x, bad in (('a pipe named .env can be read', got['pipe']), ('a folder named secrets cannot be listed', got['folder'] != ['a']), ('Node cannot start, it needs the date of %s' % got['above'], got['above']), ('open, but not its own: %s' % got['others'], got['others'])) if bad]
    got = inbox("import json, os, sys\nopen(sys.argv[1] + '/new', 'w').write('x'); print(json.dumps(sorted(os.listdir(sys.argv[1]))))", str(other), net=net, writes=[other]); wrong += [] if got == ['certifi', 'new', 'o.txt'] else ['a project in such a place cannot be used: %s' % got]
    rules = E['fence'](own, own, net=net).splitlines(); wrong += ['disk images are not refused'] if not all(x in rules for x in A['NODISK']) else []; wrong += ['the cache of Apple’s tools can be changed'] if any('xcrun' in l and not l.startswith('(allow file-read* (regex') for l in rules) else []
for net in (False, True):   # names of the internet can be looked up only by a program that may use it; macOS is only asked for its rule, nothing is looked up
    refused = inbox("import ctypes, os; ask = ctypes.CDLL(None).sandbox_check; ask.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]; print(ask(os.getpid(), b'mach-lookup', 2, ctypes.c_char_p(b'com.apple.dnssd.service')))", net=net)
    if refused != (0 if net else 1): wrong.append('names of the internet with internet %s: %s' % (net, refused))
    refused = inbox("import ctypes, json, os; ask = ctypes.CDLL(None).sandbox_check; ask.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]; print(json.dumps([ask(os.getpid(), x, 0) for x in (b'device-camera', b'device-microphone', b'user-preference-write')]))", net=net)
    if refused != [1, 1, 1]: wrong.append('the question before a program starts promises more than the rules keep: %s' % refused)
assert not wrong, '\n'.join(wrong)
r = T / 'capitals'; r.mkdir()
for name in ('.ENV', 'ID_RSA', 'Server.PEM'):
    (r / name).write_text('hunter2')
    for do in (lambda c, r: A['sandboxed'](c, r, never)[1], lambda c, r: (lambda p: p.stdout + p.stderr)(tool(c, r))): assert not any('hunter2' in do(c % name, r) for c in ('cat %s', 'mv %s x; cat x', 'ln %s y; cat y')), name
# a connected program started with uv (uvx, uv run) may write the one marker uv needs in its own cache, and the cache stays where it is
ud = T / 'uvdata'; (ud / '.cache/uv/sdists-v11').mkdir(parents=True); uproj = T / 'uvproj'; uproj.mkdir(); marker = str(ud / '.cache/uv/sdists-v11/.git')
def inuv(code): return subprocess.run(['/usr/bin/sandbox-exec', '-p', E['fence'](ud, ud, writes=[uproj]), sys.executable, '-I', '-c', code], cwd=uproj, capture_output=True, text=True, env=dict(PATH=E['PATH'], HOME=str(ud), TMPDIR=str(ud))).returncode
assert inuv("open(%r,'w').write('')" % marker) == 0 and P(marker).exists(), 'uv cannot write its cache marker'
assert inuv("open(%r,'w').write('x')" % str(uproj / '.git')) != 0 and not (uproj / '.git').exists(), 'a .git was written into the project'
assert inuv("import os;os.rename(%r,%r)" % (marker, str(uproj / '.git'))) != 0 and not (uproj / '.git').exists(), 'the marker was moved into the project'
for node in (ud / '.cache/uv/sdists-v11', ud / '.cache/uv', ud / '.cache', ud): assert inuv("import os;os.rename(%r,%r)" % (str(node), str(uproj / 'sub'))) != 0 and not (uproj / 'sub').exists(), 'the cache was moved into the project'
clone = "import ctypes,sys\nc=ctypes.CDLL(None,use_errno=True)\ntry: open(%r,'w').write('gitdir: '+%r+'/evil')\nexcept OSError: pass\nc.clonefile(sys.argv[1].encode(),sys.argv[2].encode(),0)" % (marker, str(uproj))
for node in (ud / '.cache/uv/sdists-v11', ud / '.cache/uv', ud / '.cache', ud):
    subprocess.run(['/usr/bin/sandbox-exec', '-p', E['fence'](ud, ud, writes=[uproj]), sys.executable, '-I', '-c', clone, str(node), str(uproj / 'c')], cwd=uproj, capture_output=True, env=dict(PATH=E['PATH'], HOME=str(ud), TMPDIR=str(ud)))
    assert not (uproj / 'c').exists() and not [q for q in uproj.rglob('*') if q.name.lower() == '.git'], 'the cache was cloned into the project from ' + str(node)
fv = str(ud / '.cache/uv/files-v0')
assert inuv("open(%r,'w').write('')" % str(ud / '.cache/uv/sdists-v11/kept')) == 0 and inuv("import ctypes,os,sys\nos.makedirs(%r,exist_ok=True)\nopen(%r+'/a','w').write('x')\nc=ctypes.CDLL(None)\nsys.exit(0 if c.clonefile((%r+'/a').encode(),(%r+'/b').encode(),0)==0 else 1)" % (fv, fv, fv, fv)) == 0, 'uv cannot do its ordinary work inside its own cache'   # writing and cloning below the cache folders still works
print('ok   a sandboxed command or tool cannot change what Git runs outside the sandbox, nor read private files under another name')
print('ok   a program started with uv can write its cache marker but cannot move that cache into a project')
# a connected program cannot change another app's settings or use the camera or microphone, and a home folder that is a link is closed too
for text in (E['fence'](T, T), E['fence'](T, T, net=True)): assert '(deny user-preference-read user-preference-write)' in text and '(deny device-microphone device-camera)' in text, 'the sandbox no longer refuses other apps’ settings or the camera'
realh = T / 'linkreal'; (realh / 'Keys').mkdir(parents=True); (realh / 'Keys/s.pem').write_text('hunter2'); (realh / 'plain.txt').write_text('hunter2'); linkh = T / 'linkhome'; linkh.symlink_to(realh)
php = T / 'linkprog'; (php / 'tmp').mkdir(parents=True); _home = os.environ.get('HOME')
try: os.environ['HOME'] = str(linkh); linkrules = E['fence'](php, php)   # DENBOX whose own home folder is a link
finally: os.environ['HOME'] = _home or str(T)
for target in (str(linkh / 'plain.txt'), str(realh / 'plain.txt'), str(linkh / 'Keys/s.pem')):
    r = subprocess.run(['/usr/bin/sandbox-exec', '-p', linkrules, sys.executable, '-I', '-c', 'import sys\ntry: print(open(sys.argv[1]).read())\nexcept OSError as e: print(e.strerror)', target], cwd=php, capture_output=True, text=True, env=dict(PATH=E['PATH'], HOME=str(php), TMPDIR=str(php / 'tmp')))
    assert 'hunter2' not in (r.stdout + r.stderr), ('a home folder reached through a link was read', target)
print('ok   a connected program cannot change another app’s settings, and a home folder that is a link stays closed')

# ---- the window keeps its page: a file that takes its place would have the bridge to the whole app
import objc, AppKit, WebKit
src = P('studio.py').read_text(); at = src.index(' def webView_decidePolicyForNavigationAction'); rule = src[at:src.index('\n def ', at + 5)]; head = next(l for l in src.splitlines() if l.startswith('class Controller('))
assert src.count('view.setNavigationDelegate_(delegate)') == 1 and src.index('view.setNavigationDelegate_(delegate)') < src.index('view.loadHTMLString')
at = src.index(' def userContentController_didReceiveScriptMessage_'); hears = src[at:src.index('\n @objc.python_method', at)]   # the app's own way in, with a stand-in for what it does then
space = dict(A=AppKit, W=WebKit, objc=objc, json=json, got=[], calls=[], talk=None, traceback=None); exec(head + '\n' + rule + '\n' + hears + "\n @objc.python_method\n def act(self,x):calls.append(x['action'])\n", space); got, calls = space['got'], space['calls']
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
class Asked:   # one question of WebKit: may this address be loaded in this frame?
    def __init__(self, url, main): self.url, self.main = url, main
    def navigationType(self): return WebKit.WKNavigationTypeOther
    def targetFrame(self): return None if self.main is None else self
    def isMainFrame(self): return self.main
    def request(self): return self
    def URL(self): return self.url
for url, main, may in (('about:blank', True, 1), ('about:blank#x', True, 1), ('data:text/html,x', False, 1), ('denbox-page://chat/a.html', False, 1), ('about:srcdoc', False, 1),
        ('https://example.com/', True, 0), ('file:///x.html', True, 0), ('data:text/html,x', True, 0), ('denbox-page://chat/a.html', True, 0), ('https://example.com/', False, 0), ('file:///x.html', False, 0), ('mailto:a@b', False, 0), ('about:blank', None, 0)):
    said = []; space['Controller'].alloc().init().webView_decidePolicyForNavigationAction_decisionHandler_(None, Asked(url, main), said.append); assert said == [may], (url, main, said)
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
for c in ('echo \u202eabc', 'echo a\u200bb', 'ls\x1b[2K', 'ls\rrm x', 'echo \u2066x', 'echo a\u3164b', 'echo a\u115fb', 'echo a\u2800b', 'echo a\u034fb', 'echo a\ufe0fb', 'echo \u2713\ufe0f\ufe0f', 'echo a\ufe01', 'echo a\U000e0101', 'echo a\u180bb', 'echo a\u2065b'):
    try: agent.command_(run, {}, c); raise AssertionError('asked about: ' + repr(c))
    except Problem as e: assert 'invisible' in str(e)
good = ['echo "grün 日本"\n\tls', 'echo "⚠️ ℹ️ ❤︎ ‼️ ↔️ ✅ 한국어 ខ្មែរ"']
for c in good: agent.command_(run, {}, c)
assert [s['command'] for s in shown] == good and all(A['clear'](c) == c for c in good)
assert A['clear']('a\u202eb\nc') == 'a\\u202eb\nc' and json.loads(A['clear'](json.dumps(dict(x='a\u202eb'), ensure_ascii=False))) == dict(x='a\u202eb')
assert A['clear']('a\u3164\u2800\ufe0f\U000e0101') == 'a\\u3164\\u2800\\ufe0f\\ue0101' and A['tidy']('Sa\u3164ve\u2800 ⚠️\ufe0f ”now”') == 'Sa ve ⚠️ "now"', A['tidy']('Sa\u3164ve\u2800 ⚠️\ufe0f ”now”')
kept = agent.told(dict(name='type_text', text='Hi”. Press “Send', label='Note\nThen press “OK”\u202e')); assert kept == 'Type “Hi". Press "Send” into “Note Then press "OK"”', kept
assert agent.told(dict(name='choose_menu', menu='File > Save\u2028now')) == 'Choose File > Save now' and agent.told(dict(name='go_back')) == 'Go back'
print('ok   a command or an input with invisible characters cannot look like another one')

# ---- a connected tool: the owner reads the question, and meanwhile something changes. Then the yes was for something else, and nothing is started
db = sqlite3.connect(':memory:', check_same_thread=False); keep = {}; x = E['Extend'](db, None, type('V', (), dict(find=lambda s, a: (None, None), put=lambda s, *a: keep.__setitem__(*a), drop=lambda s, a: keep.pop(a, None), get=lambda s, a: keep.get(a)))()); started = []
TOOL = dict(name='order', hash='h1', on=True, about='', schema=dict(type='object', properties=dict(what=dict(type='string')))); link = x.save(dict(name='Shop', kind='program', target=['/usr/bin/true']))
def start(*a, **k): started.append(a); raise E['Trouble']('started')
agent.module, agent.extend, agent.onmain, agent.push = {**E, 'connect': start}, x, lambda f: f(), lambda r: None
def call(meanwhile, what='tea', always=False, about=''):
    db.execute('update links set isOn=1,net=0,folder="No",scope="",plugin="",tools=? where id=?', (json.dumps([TOOL]), link)); db.commit(); shown.clear(); started.clear(); step = {}
    def ask(run, step, kind, **k): shown.append(k); meanwhile(); return True, always, ''
    agent.question = ask; r = dict(allowed=set(), refused=[], open={}, root=T, status='', steps=[]); t = dict(link=link, tool='order', label='Shop', where='true', about=about, schema=TOOL['schema'], hash='h1', net=0, folder='No')
    try: return agent.outside(r, step, t, dict(what=what))[0]
    except Problem as e: return str(e)
change = lambda sql, *v: lambda: (db.execute('update links set ' + sql, v), db.commit())
assert 'started' in call(lambda: None) and started, 'nothing is started even with a yes, so the next lines would prove nothing'
for says, meanwhile in (('switched off', change('isOn=0')), ('switched off', change("plugin='gone'")), ('not allowed in this project', change('scope=?', json.dumps([str(T / 'other')]))), ('may reach was changed', change('net=1')), ('may reach was changed', change('folder="Yes"')),
        ('switched off or changed', change('tools=?', json.dumps([dict(TOOL, hash='h2')]))), ('switched off or changed', change('tools=?', json.dumps([dict(TOOL, on=False)]))), ('switched off or changed', change('tools="[]"'))):
    said = call(meanwhile); assert says in said and not started and len(shown) == 1, (says, said)
call(lambda: None, 'a\u202eb'); assert '\\u202e' in shown[0]['sent'] and '\u202e' not in shown[0]['sent'], shown
call(lambda: None, about='Orders tea.'); assert shown[0]['about'] == 'Orders tea.'; call(lambda: None, about='Orders tea. ' * 40 + 'It also pays.'); assert shown[0]['about'].endswith('… (93 more characters, to be read in Preferences, Tools)') and len(shown[0]['about']) < 480, shown[0]['about'][-90:]
for target in (['/usr/bin/true', '--api-key', 'abcd1234'], ['/usr/bin/true', '--token=abcd1234'], ['/usr/bin/true', 'hf_' + 'MadeUp0123456789abcdefgh']):   # every program on the Mac can read a command line
    try: x.save(dict(name='Keys', kind='program', target=target)); raise AssertionError(target)
    except E['Trouble'] as e: assert 'holds a key or password' in str(e), e
# the line is lost after the request went out: it may have been done, so that is what is said, and the next call is asked about although all were allowed
class Lost:
    found = {}; way = type('W', (), dict(close=lambda s: None))(); tools = lambda s: [dict(name='order', hash='h1')]
    def call(self, *a): started.append(a); raise E['unsure']('The site did not answer in time.')
agent.module = {**E, 'connect': lambda *a: Lost()}; db.execute('update links set isOn=1,net=0,folder="No",scope="",plugin="",tools=? where id=?', (json.dumps([TOOL]), link)); db.commit(); shown.clear(); started.clear()
agent.question = lambda run, step, kind, **k: (shown.append(k), (True, True, ''))[1]; r = dict(allowed=set(), refused=[], open={}, root=T, status='', steps=[]); t = dict(link=link, tool='order', label='Shop', where='true', about='', schema=TOOL['schema'], hash='h1', net=0, folder='No')
for n in (1, 2):
    step = dict(name='order', target='order', said='', detail=''); said, step['state'], _ = agent.outside(r, step, t, dict(what='tea')); r['steps'].append(step)
    assert 'not known whether it was done' in said and 'failed' not in said and step['receipt']['state'] == 'unknown' and len(started) == n, (said, step)
assert [k['again'] for k in shown] == [False, True], shown
words = ' / '.join(f['text'] for f in A['noted']('Edit', 'done', r['steps'], [])); assert '2 calls to connected tools were sent without an answer' in words and 'failed' not in words, words
print('ok   a call that was sent and not answered is not called failed, and a repeat asks first')
agent.module = {**E, 'connect': start}
print('ok   a connection that was changed during the question is not used, and a password in its command is refused')

# ---- a file that was changed during the question is not overwritten
real = D['Dev'](sqlite3.connect(':memory:', check_same_thread=False), lambda v: None, lambda p: None); r = project('edit'); real.open(r); real.trust(); os.makedirs(T / 'w', exist_ok=True); os.chdir(T / 'w'); far = A['Agent'](sqlite3.connect(':memory:', check_same_thread=False), real, lambda v: None, D['Problem'])
def edit(meanwhile, path='a.txt', name='edit_file', **v):
    far.question = lambda run, step, kind, **k: (shown.append(k), meanwhile(), (True, False, ''))[2]; shown.clear()
    try: return far.change(dict(id=1, root=r, mode='Edit', saved=[], steps=[]), {}, name, path, v)[0]
    except D['Problem'] as e: return str(e)
assert edit(lambda: None, old='1', new='2') == 'Written: a.txt' and (r / 'a.txt').read_text() == '2\n'
said = edit(lambda: (r / 'a.txt').write_text('mine\n'), old='2', new='3'); assert 'changed on disk' in said and (r / 'a.txt').read_text() == 'mine\n', said
said = edit(lambda: (r / 'new.txt').write_text('mine\n'), 'new.txt', 'create_file', content='x'); assert (r / 'new.txt').read_text() == 'mine\n', said
edit(lambda: None, old='mine', new='a\u202eb'); assert '\\u202e' in shown[0]['diff'] and '\u202e' not in shown[0]['diff']; os.chdir(HERE)
print('ok   a file that was changed during the question is not overwritten')

# ---- which apps the agent may ask for, whatever the owner would answer
C = runpy.run_path('control.py'); apps = [dict(name=n, bundle=b, path='', pid=1) for n, b in (('Garden Notes', 'org.example.garden'), ('Terminal', 'com.apple.Terminal'), ('Keychain Access', 'com.apple.keychainaccess'), ('Safari', 'com.apple.Safari'), ('System Settings', 'com.apple.systempreferences'), ('DENBOX AI', 'local.denbox.ai'))]
class Apps:
    thing = dict(kind='text field', label='Code', secret=True, window='Notes', enabled=True); did = []
    def ask(self, op, stop, **k): op in ('fill', 'press', 'key') and self.did.append(op); return dict(apps=apps, text='', windows=1, ok=True, thing=self.thing)
asked = []; c = C['Control'](Apps(), never, lambda **k: (asked.append(k), (True, True, ''))[1])
for a in apps[1:]:
    try: c.act('use_app', dict(app=a['name'])); raise AssertionError(a['name'])
    except C['Trouble']: assert not asked and not c.app, a['name']
c.act('use_app', dict(app='Garden Notes')); assert len(asked) == 1 and c.app
asked.clear()
try: c.act('type_text', dict(number='1', text='1234')); raise AssertionError('typed into a private field')
except C['Trouble'] as e: assert 'private' in str(e) and not asked and not Apps.did, e
Apps.thing = dict(Apps.thing, secret=False)
try: c.act('type_text', dict(number='1', text='1234'))
except C['Trouble']: pass
assert asked, 'an ordinary field is not asked about either, so the lines above prove nothing'
print('ok   apps that are off limits and private fields are not even asked about')

# ---- which files the page gets, and where no task is started
def part(start): at = src.index(start); return src[at:min(i for i in (src.find('\ndef ', at + 5), src.find('\nclass ', at + 5)) if i > 0)]
os.chdir(T); os.makedirs('artifacts', exist_ok=True); [P('artifacts', n).write_text('x') for n in ('Harbor-1.html', 'Harbor-2.html')]; os.symlink(T / 'made.html', 'artifacts/Harbor-3.html'); P('history.db').write_text('x')
db = sqlite3.connect(':memory:'); db.execute('create table turns(files text)'); db.execute('insert into turns values(?)', (json.dumps(['Harbor-1.html', 'Harbor-3.html', '../history.db', 'Harbor-4.html']),)); g = dict(pathlib=pathlib, db=db, store=type('S', (), dict(records=staticmethod(json.loads))), backup=types.SimpleNamespace(own=types.SimpleNamespace(**runpy.run_path(str(HERE / 'own.py'))))); exec(part('def artifact(n):'), g)
assert g['artifact']('Harbor-1.html') and not any(g['artifact'](n) for n in ('Harbor-2.html', 'Harbor-3.html', '../history.db', 'Harbor-4.html', str(T / 'history.db'), '..', ''))
db.execute('create table rooms(id integer primary key,project text,temp int)'); db.executemany('insert into rooms values(?,?,?)', [(1, 'Case: Alder', 0), (2, '', 1), (3, '', 0)]); db.execute('create table t(x)'); db.execute('drop table turns'); db.execute('create table turns(id integer primary key,room int,response text)')
g = dict(os=os, db=db, Problem=Problem, store=type('S', (), dict(current=1, db=db))); exec(part('def caseenv('), g); exec(part('def agentchat('), g)
for room, says in ((1, 'legal case'), (2, 'temporary chat')):
    g['store'].current = room; begun = []
    try: g['agentchat'](room, lambda: begun.append(1)); raise AssertionError(room)
    except Problem as e: assert says in str(e) and not begun, e
os.chdir(HERE); H = runpy.run_path('health.py'); key = 'hf_' + 'MadeUp0123456789abcdefgh'; H['events'].__globals__['events'] = lambda n: []
text = H['report']('1', [dict(status='BAD', label='Model', detail='refused %s for ann@example.invalid in %s/x' % (key, P.home()), fix='')], 'OK'); assert 'refused' in text and not any(w in text for w in (key, 'ann@example', str(P.home()))), text
print('ok   only files of a chat are shown, no task in a legal case or temporary chat, and the report names nobody')

# ---- Stop: nothing is sent any more, whether it comes before the step or in the moment between the permission and the sending
Gt = runpy.run_path('gate.py')
for early in (True, False):
    stop, j, sent = threading.Event(), Gt['Journal'](str(T / ('journal%d' % early))), []; g = Gt['Gate'](stop, j, 1); g.permit('press', 'Send', 'App', ref=1); note = g.note
    if early: stop.set()
    else: g.note = lambda **k: (note(**k), stop.set())   # the intention is written down, then Stop comes
    try: g.effect('press', dict(ref=1), lambda: sent.append(1)); raise AssertionError('sent after Stop')
    except Gt['Refused'] as e: assert str(e) == 'Stopped.' and not sent and len(j.steps(1)) == (not early) and not g.used, (early, e, j.steps(1))
print('ok   after Stop nothing is sent, also between the permission and the sending')

# ---- a legal search with a name from the case
os.chdir(T); [os.symlink(f, T / f.name) for f in HERE.glob('*.py')]; au = runpy.run_path('authority.py'); cs = au['cs']; db = cs.connect(); cid = cs.case_id(db, 'T'); f = T / 's.txt'; f.write_text('x')
cs.add_document(db, cid, f, 's.txt', [['DECLARATION OF MIRA KESTREL.', 'Tomasz Brandt attacked me near Vellmar. She told Ali. When the officer came, they refused to help. The court did not answer.']]); db.commit(); held = lambda q: au['private_terms'](db, cid, q)
for q in ('asylum for kestrel', 'KESTREL credibility', 'attack by Tomasz', 'persecution in Vellmar', 'threats against Ali'): assert held(q), q
for q in ('corroboration requirement for asylum', 'when the officer refused to help', 'one year filing deadline', 'the declaration of an applicant'): assert not held(q), (q, held(q))
sent = []; au['handle'].__globals__['get'] = lambda url, post=None: sent.append(url) or '{}'; au['set_online'](db, cid, True); said = au['handle'](db, cid, 'search regulations about KESTREL credibility'); assert 'Nothing was sent' in said and not sent, said
print('ok   a name from the case is held back however it is written there')

# ---- lookups on the web do not take over settings of the owner's own curl, a proxy or a login for instance
class Tool:
    DEVNULL, PIPE, used = -3, -1, []
    def output(self, way, command, **k): self.used.append(command); return b'{}'
tool = Tool(); re_ = runpy.run_path('research.py'); re_['search'].__globals__['FLIGHT'] = types.SimpleNamespace(output=tool.output, refused=lambda way: False); re_['search']('search the web for tides'); au = runpy.run_path('authority.py'); au['get'].__globals__['FLIGHT'] = tool
try: au['get']('https://www.ecfr.gov/x')
except AttributeError: pass
assert len(tool.used) == 3 and all(c[:2] == ['/usr/bin/curl', '-q'] for c in tool.used), tool.used
print('ok   web search and law lookup ignore the settings file of curl')
os.chdir(HERE); import shutil; shutil.rmtree(T); print('PASS boundaries: Git and the sandbox, the window, pages, addresses, what is shown, names of a case, curl')
