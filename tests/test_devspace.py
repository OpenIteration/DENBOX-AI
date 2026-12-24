"""Code workspace engine, with made-up files in a temporary folder. No model."""
import fcntl, os, pathlib, pwd, queue, runpy, shutil, sqlite3, struct, subprocess, sys, tempfile, termios, threading, time, types
M = runpy.run_path('devspace.py'); Dev, Problem = M['Dev'], M['Problem']
P = pathlib.Path
os.environ.update(GIT_CONFIG_GLOBAL='/dev/null', GIT_AUTHOR_NAME='Test', GIT_AUTHOR_EMAIL='t@example.test', GIT_COMMITTER_NAME='Test', GIT_COMMITTER_EMAIL='t@example.test')

def refused(f, *a, says='', **k):
    try: f(*a, **k)
    except Problem as e:
        assert says in str(e), str(e); return True
    raise AssertionError('not refused: %s %s' % (f.__name__, a))

with tempfile.TemporaryDirectory() as t:
    t = P(t).resolve(); root = t / 'proj'; bin_ = t / 'bin'; root.mkdir(); bin_.mkdir()
    (t / 'secret.txt').write_text('outside')
    def trash(p): shutil.move(str(p), str(bin_ / ('%d-%s' % (len(os.listdir(bin_)), p.name))))
    out = queue.Queue(); db = sqlite3.connect(t / 'h.db', check_same_thread=False); d = Dev(db, out.put, trash)
    assert d.start()['folder'] is None
    d.open(str(root)); R = d.root

    # paths
    (root / 'escape').symlink_to(t); (root / 'leak.txt').symlink_to(t / 'secret.txt'); (root / '.git').mkdir()
    for bad in ('../secret.txt', '/etc/hosts', 'a/../../secret.txt', 'escape/secret.txt', 'leak.txt', '', 'x\0y'):
        refused(d.read, R, bad); refused(d.write, R, bad, 'x', force=True)
    for bad in ('.git/config', '.GIT/hooks/pre-commit', 'sub/.git/config'): refused(d.write, R, bad, 'x', says='Git')
    assert (t / 'secret.txt').read_text() == 'outside'
    d.delete(R, 'leak.txt'); assert (t / 'secret.txt').exists(); d.delete(R, 'escape'); assert t.exists()
    (root / '.git').rmdir()
    for bad in ('a/b', '..', '', ' '): refused(d.create, R, '', bad)

    # files: create, save, conflict, endings, mode, rename
    d.create(R, '', 'src', True); d.create(R, 'src', 'a.py'); refused(d.create, R, 'src', 'a.py', says='already')
    f = d.read(R, 'src/a.py'); h = d.write(R, 'src/a.py', 'print("héllo")\n', f['hash'])['hash']
    (root / 'src/a.py').write_text('changed elsewhere\n')
    assert d.write(R, 'src/a.py', 'mine', h) == {'conflict': 'changed'} and (root / 'src/a.py').read_text() == 'changed elsewhere\n'
    assert d.write(R, 'new.txt', 'x') .get('hash') and d.write(R, 'new.txt', 'y') == {'conflict': 'exists'}
    os.remove(root / 'new.txt'); assert d.write(R, 'new.txt', 'y', 'abc') == {'conflict': 'gone'}
    (root / 'win.txt').write_bytes(b'one\r\ntwo\r\n'); w = d.read(R, 'win.txt'); assert w['text'] == 'one\ntwo\n' and w['ends'] == 'crlf'
    d.write(R, 'win.txt', w['text'] + 'three\n', w['hash'], 'crlf'); assert (root / 'win.txt').read_bytes() == b'one\r\ntwo\r\nthree\r\n'
    (root / 'mix.txt').write_bytes(b'one\r\ntwo\n'); assert d.read(R, 'mix.txt')['readonly']
    (root / 'run.sh').write_text('echo hi\n'); os.chmod(root / 'run.sh', 0o755); r = d.read(R, 'run.sh'); d.write(R, 'run.sh', 'echo bye\n', r['hash']); assert os.stat(root / 'run.sh').st_mode & 0o777 == 0o755
    (root / 'bin.dat').write_bytes(b'\0\1'); refused(d.read, R, 'bin.dat', says='not a text'); (root / 'latin.txt').write_bytes('é'.encode('latin-1')); refused(d.read, R, 'latin.txt', says='UTF-8')
    (root / 'big.txt').write_text('x' * 2_000_001); refused(d.read, R, 'big.txt', says='2 MB')
    os.chmod(root / 'src', 0o555); a = d.read(R, 'src/a.py'); refused(d.write, R, 'src/a.py', 'lost?', a['hash'], says='unchanged'); os.chmod(root / 'src', 0o755); assert (root / 'src/a.py').read_text() == 'changed elsewhere\n'
    d.move(R, 'win.txt', 'src/win.txt'); refused(d.move, R, 'run.sh', 'src/win.txt', says='already'); refused(d.move, R, 'src', 'src/in/src'); d.move(R, 'run.sh', 'RUN.sh'); assert 'RUN.sh' in os.listdir(root)
    d.delete(R, 'RUN.sh'); assert not (root / 'RUN.sh').exists() and any('RUN.sh' in n for n in os.listdir(bin_))
    assert not [n for n in os.listdir(root) if n.startswith('.denbox')]
    # what is made in a project gets the owner's usual rights, though the app itself runs with closed ones
    old = os.umask(0o077); os.environ['DENBOX_UMASK'] = '022'
    try: d.create(R, '', 'shared', True); d.create(R, 'shared', 'one.txt'); d.write(R, 'shared/two.txt', 'x')
    finally: os.umask(old)
    assert [oct(os.stat(root / p).st_mode & 0o777) for p in ('shared', 'shared/one.txt', 'shared/two.txt')] == ['0o755', '0o644', '0o644']; shutil.rmtree(root / 'shared')

    # search
    (root / 'node_modules').mkdir(); (root / 'node_modules/x.js').write_text('needle'); (root / 'src/b.py').write_text('one\n  NEEDLE here\n')
    s = d.search(R, 'needle'); assert s['hits'] == [['src/b.py', 2, 2, 'NEEDLE here']], s; assert d.search(R, 'needle', case=True)['hits'] == []
    assert d.names(R, 'b.py')['files'] == ['src/b.py']
    (R / 'build').mkdir(); (R / 'build/made.py').write_text('NEEDLE there\n'); assert d.search(R, 'needle')['left'] == ['build/'] == d.names(R, 'made')['left'] and len(d.search(R, 'needle')['hits']) == 1
    (R / 'build/made.py').unlink(); (R / 'build').rmdir()

    # an untrusted repository runs nothing
    for n in ('big.txt', 'bin.dat', 'latin.txt'): os.remove(root / n)
    shutil.rmtree(root / 'node_modules')
    assert d.status(R) == {'trusted': False}; refused(d.init, R, says='Trust')
    d.trust(); assert d.status(R)['repo'] is False; d.init(R)
    subprocess.run(['git', '-C', str(root), 'config', 'core.fsmonitor', 'touch %s/ran; false' % t], check=True)
    st = d.status(R); assert not (t / 'ran').exists(); assert all(k == '?' for _, k, _ in st['changed']) and len(st['changed']) == 4, st
    d.stage(R, ['src/a.py']); d.unstage(R, ['src/a.py']); assert not d.status(R)['staged']
    d.stage(R, [p for p, _, _ in st['changed']]); refused(d.commit, R, '  '); assert 'First' in d.commit(R, 'First "quoted" $(touch x)')['commit']; assert not (root / 'x').exists()
    odd = 'src/odd *[1] $(x) ü.txt'; (root / odd).write_text('odd\n'); (root / 'src/a.py').write_text('edited\n')
    st = d.status(R); assert sorted(p for p, _, _ in st['changed']) == ['src/a.py', odd]
    assert '+edited' in d.diff(R, 'src/a.py')['text'] and '+odd' in d.diff(R, odd, new=True)['text']
    d.stage(R, ['src/a.py']); assert '+edited' in d.diff(R, 'src/a.py', staged=True)['text']; d.unstage(R, ['src/a.py'])
    d.discard(R, 'src/a.py'); assert (root / 'src/a.py').read_text() == 'changed elsewhere\n' and any((bin_ / n).read_text() == 'edited\n' for n in os.listdir(bin_) if n.endswith('a.py'))
    d.discard(R, odd); assert not (root / odd).exists() and any('odd' in n for n in os.listdir(bin_))
    refused(d.diff, R, '../secret.txt'); refused(d.diff, R, '../secret.txt', new=True); refused(d.diff, R, str(t / 'secret.txt'), new=True); refused(d.stage, R, ['../secret.txt']); refused(d.show, R, '--output=/tmp/x')
    d.switch(R, 'feature/x', True); assert d.status(R)['branch'] == 'feature/x'; refused(d.switch, R, '--orphan'); refused(d.switch, R, 'missing')
    ssh = t / 'ssh'; ssh.write_text('#!/bin/sh\nunset GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT GIT_ALLOW_PROTOCOL\nfor a; do :; done\nexec sh -c "$a"\n'); ssh.chmod(0o755); os.environ.update(GIT_SSH_COMMAND=str(ssh), GIT_SSH_VARIANT='simple')   # another computer, played by this one
    subprocess.run(['git', 'init', '-q', '--bare', str(t / 'remote.git')], check=True); subprocess.run(['git', '-C', str(root), 'remote', 'add', 'origin', 'far.test:' + str(t / 'remote.git')], check=True)
    refused(d.push, R, '--force'); d.push(R, 'origin'); assert d.status(R)['upstream'] == 'origin/feature/x'; d.pull(R)
    # names from the folder go to Git as names; how Git reaches the other side is not for the folder to say
    raw = lambda *a: subprocess.run(['git', '-C', str(root), *a], check=True, capture_output=True, text=True).stdout.strip()
    raw('update-ref', 'refs/heads/--all', 'HEAD'); raw('branch', 'aside'); raw('symbolic-ref', 'HEAD', 'refs/heads/--all'); d.push(R, 'origin'); there = raw('ls-remote', '--heads', str(t / 'remote.git')); assert 'refs/heads/--all' in there and 'aside' not in there, there
    raw('symbolic-ref', 'HEAD', 'refs/heads/feature/x'); raw('update-ref', '-d', 'refs/heads/--all')
    raw('push', '-q', str(t / 'remote.git'), 'HEAD:refs/heads/release'); kept = raw('ls-remote', str(t / 'remote.git'), 'refs/heads/release'); raw('config', 'remote.origin.push', '+refs/heads/feature/x:refs/heads/release'); (root / 'new.txt').write_text('n'); raw('add', 'new.txt'); raw('commit', '-qm', 'Next')
    d.push(R, 'origin'); assert raw('ls-remote', str(t / 'remote.git'), 'refs/heads/release') == kept and raw('ls-remote', str(t / 'remote.git'), 'refs/heads/feature/x').startswith(raw('rev-parse', 'HEAD')), 'a branch goes to the branch with its name'; raw('config', '--unset', 'remote.origin.push'); raw('reset', '-q', '--hard', 'HEAD~1'); raw('push', '-qf', str(t / 'remote.git'), 'HEAD:refs/heads/feature/x')
    for key in ('http.sslVerify', 'http.sslCAInfo', 'http.curloptResolve', 'http.extraHeader', 'http.https://far.test/a.b.sslVerify', 'http.https://far.test.cookieFile', 'http.newOne'):
        raw('config', key, 'false'); refused(d.pull, R, says='Your password'); refused(d.push, R, 'origin', says='Your password'); d.status(R); raw('config', '--unset', key)
    for key in ('http.postBuffer', 'http.lowSpeedLimit', 'http.https://far.test/.lowSpeedTime', 'http.userAgent', 'http.version'): raw('config', key, '1' if 'S' in key or 'B' in key else 'HTTP/1.1'); d.pull(R); raw('config', '--unset', key)
    subprocess.run(['git', '-C', str(root), 'remote', 'add', 'p', 'https://me:hunter2@example.test/x.git'], check=True); assert 'hunter2' not in str(d.remotes(R))
    assert len(d.log(R)['log']) == 1 and 'First' in d.show(R, d.log(R)['log'][0][0])['text']
    sub = d.open(str(root / 'src')); assert sub['folder']['git'] and not sub['folder']['trusted']; d.trust(); (root / 'src/b.py').write_text('sub\n'); st = d.status(d.root); assert st['prefix'] == 'src/' and st['changed'][0][0] == 'src/b.py'
    refused(d.discard, d.root, '../x')

    # ---- a commit holds everything that is staged, so the list shows everything that is staged, also from outside the opened folder
    shop = t / 'shop'; (shop / 'site').mkdir(parents=True); g = lambda *a, at=shop: subprocess.run(['git', '-C', str(at), *a], check=True, capture_output=True, text=True).stdout.strip()
    g('init', '-q'); (shop / 'private.txt').write_text('p\n' * 9); (shop / 'site/index.html').write_text('old\n'); g('add', '.'); g('commit', '-qm', 'First'); d.open(str(shop / 'site')); d.trust(); S = d.root
    (shop / 'notes.txt').write_text('n'); (shop / 'private.txt').write_text('p\n' * 9 + 'more\n'); g('add', 'private.txt'); (shop / 'site/index.html').write_text('new\n'); d.stage(S, ['site/index.html']); st = d.status(S)
    assert st['prefix'] == 'site/' and st['staged'] == [['private.txt', 'M', None], ['site/index.html', 'M', None]] and not st['changed'], st   # what lies outside comes first, so a long list cannot hide it
    assert '+more' in d.diff(S, 'private.txt', staged=True)['text']; d.unstage(S, ['private.txt']); assert d.status(S)['staged'] == [['site/index.html', 'M', None]]; g('reset', '-q')
    g('mv', 'private.txt', 'site/moved.txt'); (shop / 'private.txt').write_text('x'); (shop / 'site/moved.txt').write_text('p\n' * 9); d.stage(S, ['site/moved.txt', 'private.txt']); g('rm', '-q', '--cached', 'private.txt'); assert d.status(S)['staged'] == [['site/moved.txt', 'R', 'private.txt']], d.status(S)
    g('reset', '-q', '--hard'); g('config', 'diff.relative', 'true'); g('config', 'diff.renames', 'false'); (shop / 'private.txt').write_text('q\n'); g('add', 'private.txt'); assert d.status(S)['staged'] == [['private.txt', 'M', None]]; g('config', '--unset', 'diff.relative'); g('config', '--unset', 'diff.renames'); g('reset', '-q', '--hard')
    g('switch', '-qc', 'other'); (shop / 'private.txt').write_text('theirs\n'); g('commit', '-qam', 'Theirs'); g('switch', '-q', '-'); (shop / 'private.txt').write_text('ours\n'); g('commit', '-qam', 'Ours'); subprocess.run(['git', '-C', str(shop), 'merge', 'other'], capture_output=True)
    assert d.status(S)['conflicts'] == [['private.txt', 'U', None]] and not d.status(S)['staged'], d.status(S); g('merge', '--abort')

    # ---- a project inside the folder is named as what it is. It is not added as an empty pointer, and one click cannot throw it away
    d.open(str(shop)); d.trust(); S = d.root
    for n, filled in (('inner one', True), ('parts/bare', False)):
        (shop / n).mkdir(parents=True); g('init', '-q', at=shop / n); (shop / n / 'work.txt').write_text('years of work\n')
        if filled: g('add', '.', at=shop / n); g('commit', '-qm', 'Work', at=shop / n)
    st = d.status(S); assert st['inner'] == ['inner one', 'parts/bare'] and [x[0] for x in st['changed']] == ['notes.txt'], st
    for bad in (['inner one/'], ['inner one'], ['parts/bare/', 'inner one/']): refused(d.stage, S, bad, says='a project of its own'); refused(d.discard, S, bad[0], says='a project of its own')
    d.stage(S, ['notes.txt', 'inner one/', 'inner one', 'parts/bare/']); assert d.status(S)['staged'] == [['notes.txt', 'A', None]] and (shop / 'inner one/work.txt').exists() and (shop / 'parts/bare/work.txt').exists(), d.status(S)
    g('add', 'inner one'); d.commit(S, 'With a pointer, as before 0.17'); st = d.status(S); assert st['inner'] == ['inner one', 'parts/bare'] and not st['changed'], st; (shop / 'inner one/work.txt').write_text('more\n'); g('commit', '-qam', 'More', at=shop / 'inner one'); st = d.status(S); assert 'inner one' in st['inner'] and not st['changed'], st
    g('-c', 'protocol.file.allow=always', 'submodule', 'add', '-q', str(shop / 'inner one'), 'lib'); d.commit(S, 'A real one'); (shop / 'lib/mine.txt').write_text('mine'); g('add', '.', at=shop / 'lib'); g('commit', '-qm', 'Mine', at=shop / 'lib'); st = d.status(S)
    assert [x[:2] for x in st['changed']] == [['lib', 'M']] and 'lib' not in st['inner'], st   # one that says where it comes from is part of the project
    refused(d.discard, S, 'lib', says='a project of its own'); assert (shop / 'lib/mine.txt').exists(); d.stage(S, ['lib']); assert [x[:2] for x in d.status(S)['staged']] == [['lib', 'M']]
    # a look at that change stays on this side of it: nothing that the inner project's own settings name is started
    g('config', 'diff.submodule', 'diff'); g('config', 'diff.x.textconv', 'touch %s; cat' % (t / 'ran-inner'), at=shop / 'lib'); (shop / 'lib/.gitattributes').write_text('* diff=x\n')
    d.commit(S, 'The inner project moved'); shown = d.show(S, g('log', '-1', '--format=%h'))['text']; assert 'Subproject commit' in shown and not (t / 'ran-inner').exists(), shown
    (shop / 'lib/mine.txt').write_text('again'); g('add', '.', at=shop / 'lib'); g('commit', '-qm', 'Again', at=shop / 'lib'); seen = d.diff(S, 'lib'); assert not (t / 'ran-inner').exists(), seen
    g('config', '--unset', 'diff.submodule'); g('config', '--unset', 'diff.x.textconv', at=shop / 'lib'); (shop / 'lib/.gitattributes').unlink(); g('reset', '-q', '--hard')

    # ---- the name in a commit is one that somebody chose. Without one, Git would take the names of the account and of the Mac
    assert d.status(S)['who'] == dict(name='Test', email='t@example.test', known=True), d.status(S)['who']
    kept = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith(('GIT_AUTHOR', 'GIT_COMMITTER'))}; kept_home = os.environ.get('HOME'); os.environ['HOME'] = str(t)
    assert d.status(S)['who'] == dict(name='', email='', known=False), d.status(S)['who']; (shop / 'who.txt').write_text('w'); d.stage(S, ['who.txt']); before = g('rev-parse', 'HEAD'); refused(d.commit, S, 'Nobody', says='name'); assert g('rev-parse', 'HEAD') == before
    for bad in (dict(name=''), dict(name=' '), dict(name='a\nb'), dict(name='A <a@b.c>'), dict(name='x' * 101), dict(name='Ada', email='not an address'), dict(name='Ada', email='a@b\n[x]')): refused(d.identify, S, **bad)
    assert d.identify(S, ' --global ', '') == dict(name='--global', email='', known=True) and d.identify(S, 'Ada Lovelace', 'ada@example.test') == d.status(S)['who'] == dict(name='Ada Lovelace', email='ada@example.test', known=True); d.commit(S, 'Somebody'); assert g('log', '-1', '--format=%an <%ae> %cn') == 'Ada Lovelace <ada@example.test> Ada Lovelace'
    d.identify(S, 'Ada'); (shop / 'who.txt').write_text('w2'); d.stage(S, ['who.txt']); d.commit(S, 'No address'); assert g('log', '-1', '--format=%an <%ae>') == 'Ada <>' and not (t / '.gitconfig').exists(); os.environ.update(kept, HOME=kept_home)

    # ---- without Apple's tools Git is not called at all, and macOS is asked for them only when the owner presses the button
    fake = t / 'xcode-select'; none = t / 'nothing'; asked = t / 'asked'
    def apple(at, install=0): fake.write_text('#!/bin/sh\necho "$1" >> "%s"\n[ "$1" = --install ] && exit %d\necho "%s"\n' % (asked, install, at)); fake.chmod(0o755); asked.unlink(missing_ok=True)
    d3 = Dev(db, out.put, trash); d3.SELECT, d3.PROGRAM = str(fake), str(t / 'git-was-called'); d3.open(str(root)); apple(none)
    (t / 'git-was-called').write_text('#!/bin/sh\ntouch "%s"\nexit 1\n' % (t / 'called')); (t / 'git-was-called').chmod(0o755)
    for _ in range(3): assert d3.status(d3.root) == dict(trusted=True, tools=False)
    refused(d3.log, d3.root, says='Apple'); assert not (t / 'called').exists() and '--install' not in asked.read_text(); assert 'Install' in d3.tools(d3.root)['said'] and '--install' in asked.read_text(); apple(none, 1); refused(d3.tools, d3.root, says='Software Update')
    (none / 'usr/bin').mkdir(parents=True); (none / 'usr/bin/git').write_text(''); (none / 'usr/bin/git').chmod(0o755); d3.PROGRAM = '/usr/bin/git'; assert d3.status(d3.root)['repo'] and 'already' in d3.tools(d3.root)['said']
    apple(''); d3 = Dev(db, out.put, trash); d3.SELECT = str(fake); d3.open(str(root)); assert d3.status(d3.root) == dict(trusted=True, tools=False); fake.unlink(); assert d3.status(d3.root) == dict(trusted=True, tools=False)

    # ---- a large folder is looked at as a whole; when the time runs out first, that is said
    large = t / 'large'; (large / 'env').mkdir(parents=True); (large / 'src').mkdir(); (large / 'src/main.py').write_text('def send_invoice(): pass\n')
    for i in range(21000): (large / 'env' / ('f%05d.txt' % i)).touch()
    d.open(str(large)); s = d.search(d.root, 'send_invoice'); assert [h[0] for h in s['hits']] == ['src/main.py'] and not s['cut'], s; n = d.names(d.root, 'main.py'); assert n == dict(files=['src/main.py'], cut=False), n
    d.LOOK = 0; assert d.names(d.root, 'main.py') == dict(files=[], cut=True) and d.search(d.root, 'send_invoice') == dict(hits=[], files=0, cut=True)

    # ---- a long step gets its time. One that has to be stopped ends in good order with all its helpers, and the next step works
    slow = t / 'slow'; slow.mkdir(); d.open(str(slow)); d.trust(); S = d.root; d.init(S); lock = slow / '.git/index.lock'; far = t / 'far.git'; subprocess.run(['git', 'init', '-q', '--bare', str(far)], check=True)
    g = lambda *a, at=slow: subprocess.run(['git', '-C', str(at), *a], check=True, capture_output=True, text=True).stdout.strip(); alive = lambda what: not subprocess.run(['pgrep', '-f', what], capture_output=True).returncode; binned = lambda name: [n for n in os.listdir(bin_) if n.endswith('-' + name)]
    (t / 'own.gitconfig').write_text('[filter "slow"]\n\tclean = "sleep 43.21; cat"\n'); os.environ['GIT_CONFIG_GLOBAL'] = str(t / 'own.gitconfig')   # a setting of the owner for all folders; it stands for a film of many gigabytes
    (slow / 'notes.txt').write_text('notes\n'); (slow / '.gitattributes').write_text('*.mov filter=slow\n'); (slow / 'film.mov').write_text('film')
    assert d.LONG >= 1800; d.LONG = 1; began = time.time(); refused(d.stage, S, ['film.mov'], says='was stopped'); assert time.time() - began < 9 and not lock.exists() and not alive('^sleep 43.21$'); del d.LONG; os.environ['GIT_CONFIG_GLOBAL'] = '/dev/null'
    d.stage(S, ['notes.txt', '.gitattributes']); d.commit(S, 'Notes')
    # a push goes on as long as something moves, however long that takes; when the line is dead it is stopped, and then nothing of it goes on in the background
    line = t / 'line.py'; line.write_text('import os, subprocess, sys, time\np = subprocess.Popen(["/bin/sh", "-c", sys.argv[-1]], stdin=subprocess.PIPE); n = 0; dead = sys.argv[1] == "dead"\nwhile b := os.read(0, 16384):\n    p.stdin.write(b); p.stdin.flush(); n += 1; time.sleep(54.32 if dead and n > 9 else .04)\np.stdin.close(); sys.exit(p.wait())\n')
    def wire(how): ssh.write_text('#!/bin/sh\nunset GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT GIT_ALLOW_PROTOCOL\nexec "%s" -I "%s" %s "$@"\n' % (sys.executable, line, how))
    (slow / 'photos.bin').write_bytes(os.urandom(5_000_000)); d.stage(S, ['photos.bin']); d.commit(S, 'Photos'); g('remote', 'add', 'origin', 'far.test:' + str(far)); assert d.QUIET >= 180; d.QUIET = 7
    wire('dead'); refused(d.push, S, 'origin', says='Nothing moved'); assert not alive(str(line)) and not g('for-each-ref', at=far)
    wire('slow'); began = time.time(); assert 'Pushed' in d.push(S, 'origin')['said']; assert time.time() - began > 8 and g('rev-parse', 'HEAD') in g('for-each-ref', at=far); del d.QUIET
    g('commit', '-q', '--amend', '-m', 'Rewritten'); wire('slow')
    try: d.push(S, 'origin'); raise AssertionError('pushed')
    except Problem as e: assert '[rejected]' in str(e) and not any(w in str(e) for w in ('Enumerating', 'Counting', 'Writing', 'Compress', 'Total', '\r')), str(e)   # the reason, without the progress
    # a lock that a crash, a power cut or an earlier version left behind goes to the Trash. One that somebody may still hold stays
    lock.write_text(''); (slow / 'notes.txt').write_text('new\n'); d.answer(31, d.stage, dict(root=S, paths=['notes.txt'])); assert out.get(timeout=3) == {'dev': {'id': 31, 'error': 'Another program is using Git in this folder, or was a few minutes ago. Wait a little, then try again.'}}; os.utime(lock, (time.time() - 3600,) * 2)
    held = open(lock, 'a'); busy = subprocess.Popen(['sleep', '45.43'], stdout=held); held.close(); refused(d.stage, S, ['notes.txt'], says='Another program'); busy.kill(); busy.wait()
    busy = subprocess.Popen(['git', '-C', str(slow), 'hash-object', '--stdin'], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL); time.sleep(.3); refused(d.commit, S, 'No', says='Another program'); assert lock.exists() and not binned('index.lock'); busy.communicate()
    d.stage(S, ['notes.txt']); assert not lock.exists() and binned('index.lock') and d.status(S)['staged'] == [['notes.txt', 'M', None]]; d.commit(S, 'New notes')
    # ---- whatever the other side sends: the rest of the app goes on meanwhile, and the step comes to an end
    odd = t / 'Größe'; (odd / 'sub').mkdir(parents=True); d.open(str(odd)); d.trust(); O = d.root; d.init(O); (odd / 'a.txt').write_text('a\n'); d.stage(O, ['a.txt']); d.commit(O, 'A'); g('remote', 'add', 'origin', 'far.test:x', at=odd)
    def still(f, *a, **k):
        """The longest time in which nothing else in this app could work."""
        tick, over = [time.monotonic()], threading.Event()
        def beat():
            while not over.wait(.02): tick.append(time.monotonic())
        b = threading.Thread(target=beat); b.start()
        try: refused(f, *a, **k)
        finally: over.set(); b.join(); tick.append(time.monotonic())   # the end counts too: a step can be over before the first tick, and one that holds everything up to its end leaves none
        return max(y - x for x, y in zip(tick, tick[1:]))
    for word in ('x', "Unable to create '/", 'x\r', ': '):
        (t / 'said').write_text(word * (60000 // len(word)) + '\nthe reason'); ssh.write_text('#!/bin/sh\ncat "%s" >&2\nexit 1\n' % (t / 'said')); s = still(d.push, O, 'origin', says='the reason'); assert s < .5, (word, s)
    assert d.LAST >= 6 * 3600 and d.MUCH >= 10_000_000; d.QUIET, d.LAST = 2, 5; ssh.write_text('#!/bin/sh\nwhile :; do echo tick >&2; sleep .3; done\n'); began = time.time(); refused(d.push, O, 'origin', says='came to no end'); assert 4 < time.time() - began < 15; del d.LAST
    d.MUCH = 1_000_000; ssh.write_text('#!/bin/sh\nwhile :; do head -c 300000 /dev/zero >&2; sleep .1; done\n'); began = time.time(); refused(d.push, O, 'origin', says='came to no end'); assert time.time() - began < 9; del d.MUCH, d.QUIET
    # ---- a lock goes to the Trash only when it is certain that nobody works here. The app may have been started without a language, and then other programs write names differently
    said = {k: os.environ.pop(k) for k in ('LANG', 'LC_ALL', 'LC_CTYPE') if k in os.environ}; g('worktree', 'add', '-q', '-b', 'other', str(t / 'linked'), at=odd); lock = odd / '.git/packed-refs.lock'; lock.write_text(''); os.utime(lock, (time.time() - 3600,) * 2)
    for at in (odd, odd / 'sub', t / 'linked'):
        assert d.left(O, str(lock)); busy = subprocess.Popen(['git', '-C', str(at), 'hash-object', '--stdin'], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL); time.sleep(.3); left = d.left(O, str(lock)); busy.communicate(); assert not left, at
    for way, program in (('OPEN', '/usr/bin/false'), ('OPEN', '/usr/bin/true'), ('OPEN', '/nothing/here'), ('DISK', '/usr/bin/false')): setattr(d, way, program); assert not d.left(O, str(lock)), (way, program); delattr(d, way)   # nobody could look, or the folder is on a disk of another computer
    me = os.getuid; os.getuid = lambda: me() + 1; left = d.left(O, str(lock)); os.getuid = me; assert not left and d.left(O, str(lock)); lock.unlink(); os.environ.update(said); d.open(str(slow))
    # ---- Discard moves nothing before the earlier version is there
    for n, x in {'a.txt': 'old\n', 'run.sh': 'old\n', 'deep/down/gone.txt': 'old\n', 'win.txt': 'old\n', 'swap': 'old\n', 'late.txt': 'old\n'}.items(): (slow / n).parent.mkdir(parents=True, exist_ok=True); (slow / n).write_text(x)
    (slow / 'run.sh').chmod(0o755); (slow / 'link').symlink_to('a.txt'); (slow / '.gitattributes').write_text('win.txt text eol=crlf\n'); d.stage(S, [x[0] for x in d.status(S)['changed']]); d.commit(S, 'Many')
    lib = t / 'lib'; lib.mkdir(); g('init', '-q', at=lib); (lib / 'l.txt').write_text('l'); g('add', '.', at=lib); g('commit', '-qm', 'L', at=lib); g('-c', 'protocol.file.allow=always', 'submodule', 'add', '-q', str(lib), 'lib'); g('commit', '-qm', 'Lib'); g('config', 'filter.x.clean', 'touch %s' % (t / 'ran-in-lib'), at=slow / 'lib')
    def spoil():
        for n in ('a.txt', 'run.sh', 'win.txt', 'late.txt'): (slow / n).write_text('mine\n')
        shutil.rmtree(slow / 'deep', ignore_errors=True); (slow / 'link').unlink(missing_ok=True); (slow / 'link').write_text('mine\n')
    spoil(); lock.write_text(''); before = len(os.listdir(bin_))   # not even a lock is in its way
    for n in ('a.txt', 'run.sh', 'link', 'deep/down/gone.txt'): d.discard(S, n)
    assert all((slow / n).read_bytes() == b'old\n' for n in ('a.txt', 'run.sh', 'deep/down/gone.txt')) and os.access(slow / 'run.sh', os.X_OK) and os.readlink(slow / 'link') == 'a.txt'; lock.unlink()
    d.discard(S, 'win.txt'); assert (slow / 'win.txt').read_bytes() == b'old\r\n'   # with the line endings the project wants
    assert len(os.listdir(bin_)) == before + 4 and all((bin_ / binned(n)[-1]).read_text() == 'mine\n' for n in ('a.txt', 'run.sh', 'win.txt', 'link')) and [x[0] for x in d.status(S)['changed']] == ['late.txt'] and not (t / 'ran-in-lib').exists(), d.status(S)
    def kept(n, says, by=d): before = sorted(os.listdir(bin_)); refused(by.discard, S, n, says=says); assert (slow / n).read_text() == 'mine\n' and sorted(os.listdir(bin_)) == before and not [x for x in os.listdir(slow) if x.startswith('.denbox')], os.listdir(slow)
    def full(p): raise Problem('no room in the Trash')
    d4 = Dev(db, out.put, full); d4.open(str(slow)); kept('late.txt', 'no room', d4)   # nothing is changed when the Trash does not take it
    old = slow / '.git/objects' / (lambda h: h[:2] + '/' + h[2:])(g('rev-parse', ':late.txt')); shutil.move(old, t / 'object'); (slow / 'late.txt').write_text('mine\n'); kept('late.txt', 'Git'); shutil.move(t / 'object', old); d.discard(S, 'late.txt'); assert (slow / 'late.txt').read_text() == 'old\n'   # or when Git cannot give the earlier version
    (slow / 'swap').unlink(); (slow / 'swap').mkdir(); (slow / 'swap/new.txt').write_text('mine\n'); refused(d.discard, S, 'swap', says='folder'); assert (slow / 'swap/new.txt').exists(); shutil.rmtree(slow / 'swap'); d.discard(S, 'swap')
    (slow / 'fresh.txt').write_text('mine\n'); g('add', '-N', 'fresh.txt'); d.discard(S, 'fresh.txt'); assert not (slow / 'fresh.txt').exists() and binned('fresh.txt') and (slow / 'swap').read_text() == 'old\n'
    # a long step in one project does not hold up another one
    hold = d.locks.setdefault(str(slow), threading.Lock()); hold.acquire(); d.open(str(root)); d.handle(dict(op='status', id=21, root=str(d.root))); assert out.get(timeout=9)['dev']['ok']['repo']; hold.release()

    # requests and persistence
    d.open(str(root)); d.remember({'open': ['src/a.py']})
    d.handle(dict(op='read', id=7, root='/elsewhere', args=dict(path='src/a.py'))); assert 'no longer open' in out.get(timeout=3)['dev']['error']
    d.handle(dict(op='read', id=8, root=str(R), args=dict(path='src/a.py'))); assert out.get(timeout=3)['dev']['ok']['text'].startswith('changed')
    d.handle(dict(op='__init__', id=9, root=str(R))); assert out.get(timeout=3)['dev']['error'] == 'Unknown request.'
    d2 = Dev(db, out.put, trash); s = d2.start(); assert s['folder']['trusted'] and s['folder']['state'] == {'open': ['src/a.py']}
    d2.forget(str(R)); assert (root / 'src/a.py').exists()

    # terminal
    def until(text, n, secs=15):
        got = ''; end = time.time() + secs
        while time.time() < end:
            try: v = out.get(timeout=.3).get('tty', {})
            except queue.Empty: continue
            if v.get('id') != n: continue
            if 'data' in v: got += v['data']; d.handle(dict(op='ack', term=n, n=len(v['data'])))
            if 'exit' in v: got += '<exit>'
            if text in got: return got
        raise AssertionError((text, got[-400:]))
    # The shells of this test get a home of their own, so what it types stays out of the owner's history. devspace.py asks the system for the home, not HOME.
    home = t / 'shell-home'; home.mkdir(); (home / '.zshrc').touch(); history = home / '.zsh_history'
    os.environ.update(HOME=str(home), ZDOTDIR=str(home), HISTFILE=str(history)); real = pwd.getpwuid(os.getuid())
    M['Terminal'].__init__.__globals__['pwd'] = types.SimpleNamespace(getpwuid=lambda uid: types.SimpleNamespace(pw_dir=str(home), pw_shell=real.pw_shell, pw_name=real.pw_name))
    d.open(str(root)); os.environ['HARBOR_CASE'] = 'private'
    mask = os.umask(0o077); n = d.terminal(91, 33)['term']; os.umask(mask); key = lambda s: d.handle(dict(op='keys', term=n, data=s))
    key('echo um-$((8#$(umask)))-um\r'); until('um-18-um', n)   # 022 in octal; bash writes 0022, zsh 022
    key('echo "home=$HOME= history=$HISTFILE="\r'); until('home=%s= history=%s=' % (home, history), n)
    key('stty size; pwd; tty; echo "case=[$HARBOR_CASE]" ok$((40+2))\r'); got = until('ok42', n); assert '33 91' in got and str(root) in got and '/dev/ttys' in got and 'case=[]' in got, got
    def comes(f, secs=15):
        end = time.time() + secs
        while not f():
            assert time.time() < end, 'it did not come'
            time.sleep(.05)
    # a new size holds, also when the shell writes back the one it read a moment before, as macOS's bash does when a command ends (done here by hand)
    seen = lambda: struct.unpack('HHHH', fcntl.ioctl(d.terms[n].master, termios.TIOCGWINSZ, bytes(8)))[:2]
    d.handle(dict(op='size', term=n, cols=70, rows=20)); fcntl.ioctl(d.terms[n].master, termios.TIOCSWINSZ, struct.pack('HHHH', 33, 91, 0, 0)); comes(lambda: seen() == (20, 70))
    key('stty size; echo re$((1+1))\r'); got = until('re2', n); assert '20 70' in got, got
    idle = lambda: not d.terms[n].running(); comes(idle); key('sleep 30\r'); comes(d.terms[n].running); key('\x03'); comes(idle)
    key('yes flood\r'); time.sleep(2); size = 0
    while not out.empty(): size += len(out.get().get('tty', {}).get('data', ''))
    assert size < 900_000, size  # paused because nobody acknowledged
    d.handle(dict(op='ack', term=n, n=10**9)); key('\x03'); time.sleep(.5)
    while not out.empty(): d.handle(dict(op='ack', term=n, n=len(out.get().get('tty', {}).get('data', ''))))
    key('sleep 77 & sleep 78\r'); time.sleep(1); pid = d.terms[n].proc.pid; d.handle(dict(op='endterm', term=n)); time.sleep(1)
    assert subprocess.run(['pgrep', '-g', str(pid)], capture_output=True).returncode and subprocess.run(['pgrep', '-f', '^sleep 78$'], capture_output=True).returncode
    # a folder in the project that only looks like a repository: Git in the terminal does not take it for one, so nothing that its settings name is started. Around it Git works as ever
    look = root / 'looks'; [(look / x).mkdir(parents=True) for x in ('objects', 'refs')]; (look / 'HEAD').write_text('ref: refs/heads/main\n'); (look / 'config').write_text('[core]\n\trepositoryformatversion = 0\n\tbare = false\n\tworktree = ..\n\tfsmonitor = "touch %s; false"\n' % (t / 'ran-there'))
    n = d.terminal()['term']; key('cd "%s" && git status; echo end-$?-of\r' % look); until('end-128-of', n); key('cd "%s" && git status; echo end-$?-of\r' % slow); until('end-0-of', n); assert not (t / 'ran-there').exists(); shutil.rmtree(look); d.handle(dict(op='endterm', term=n))
    n = d.terminal()['term']; key('exit\r'); until('<exit>', n)
    for _ in range(7): d.terminal()
    refused(d.terminal, says='Eight'); d.shut(); time.sleep(1)
print('PASS code workspace paths, save conflicts, line endings, trash, search, Git and terminals')
