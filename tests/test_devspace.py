"""Code workspace engine, with made-up files in a temporary folder. No model."""
import os, pathlib, queue, runpy, shutil, sqlite3, subprocess, tempfile, time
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

    # search
    (root / 'node_modules').mkdir(); (root / 'node_modules/x.js').write_text('needle'); (root / 'src/b.py').write_text('one\n  NEEDLE here\n')
    s = d.search(R, 'needle'); assert s['hits'] == [['src/b.py', 2, 2, 'NEEDLE here']], s; assert d.search(R, 'needle', case=True)['hits'] == []
    assert d.names(R, 'b.py')['files'] == ['src/b.py']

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
    d.open(str(root)); os.environ['HARBOR_CASE'] = 'private'
    n = d.terminal(91, 33)['term']; key = lambda s: d.handle(dict(op='keys', term=n, data=s))
    key('stty size; pwd; tty; echo "case=[$HARBOR_CASE]" ok$((40+2))\r'); got = until('ok42', n); assert '33 91' in got and str(root) in got and '/dev/ttys' in got and 'case=[]' in got, got
    d.handle(dict(op='size', term=n, cols=70, rows=20)); key('stty size; echo re$((1+1))\r'); got = until('re2', n); assert '20 70' in got, got
    time.sleep(.5); assert not d.terms[n].running(); key('sleep 30\r'); time.sleep(1); assert d.terms[n].running(); key('\x03'); time.sleep(.5); assert not d.terms[n].running()
    key('yes flood\r'); time.sleep(2); size = 0
    while not out.empty(): size += len(out.get().get('tty', {}).get('data', ''))
    assert size < 900_000, size  # paused because nobody acknowledged
    d.handle(dict(op='ack', term=n, n=10**9)); key('\x03'); time.sleep(.5)
    while not out.empty(): d.handle(dict(op='ack', term=n, n=len(out.get().get('tty', {}).get('data', ''))))
    key('sleep 77 & sleep 78\r'); time.sleep(1); pid = d.terms[n].proc.pid; d.handle(dict(op='endterm', term=n)); time.sleep(1)
    assert subprocess.run(['pgrep', '-g', str(pid)], capture_output=True).returncode and subprocess.run(['pgrep', '-f', '^sleep 78$'], capture_output=True).returncode
    n = d.terminal()['term']; key('exit\r'); until('<exit>', n)
    for _ in range(7): d.terminal()
    refused(d.terminal, says='Eight'); d.shut(); time.sleep(1)
print('PASS code workspace paths, save conflicts, line endings, trash, search, Git and terminals')
