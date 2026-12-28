"""Synthetic tests for the UPD-04 native launcher candidate.

Run:  python3 -I -B test_launcher.py

What runs: the candidate binary, /bin/zsh on an unchanged copy of package/launcher.zsh, and a
five-line /bin/sh stub that stands in for the bundled Python and only prints what it was given.
DENBOX itself, its real Python runtime and release.py are never started.

Where: fixture app bundles and data folders in a fresh temporary directory. Every launch gets an
explicit environment with HOME, ZDOTDIR, DENBOX_HOME and DENBOX_RUNTIME pointing into that
directory and DENBOX_HEADLESS set, so the real profile, the real data folder, the real Harbor
runtime and any dialog are out of reach. The harness refuses to launch otherwise.

Each scenario is run twice, once with the script as the main program (how 0.10.0 is built, the
reference) and once with the native candidate, and the two outcomes must be identical.
"""
import hashlib, os, pathlib, plistlib, shutil, stat, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
SCRIPT_SOURCE = PROJECT / 'package' / 'launcher.zsh'            # read only
PLIST_SOURCE = PROJECT / 'package' / 'Info.plist'               # read only
BINARY = PROJECT / 'build' / 'launcher-test' / 'DENBOX AI'
BUILD = ['/usr/bin/clang', '-arch', 'arm64', '-mmacosx-version-min=14.0', '-std=c11', '-O2', '-Wall', '-Wextra',
         '-Wpedantic', '-Werror', '-fstack-protector-strong', '-o', str(BINARY), str(PROJECT / 'package' / 'launcher.c')]
NAME = 'DENBOX AI'
STUB = '''#!/bin/sh
# Harmless stand-in for Contents/Resources/runtime/bin/python3. Prints what it was given and stops.
echo "stub-runtime args=[$*] count=$#"
echo "stub-runtime cwd=$(pwd)"
echo "stub-runtime mark=$DENBOX_SYNTH_MARK"
exit %d
'''
results = []


def case(name, fn):
    try:
        fn()
        results.append((True, name, ''))
    except AssertionError as e:
        results.append((False, name, str(e) or 'assertion failed'))
    except Exception as e:
        results.append((False, name, '%s: %s' % (type(e).__name__, e)))


class World:
    """One fixture: an app bundle, a home, a data folder location and an extras folder, all under one temp root."""

    def __init__(self, base, kind, bundle='Synthetic Fixture.app', stub_exit=0):
        self.kind = kind
        self.root = pathlib.Path(tempfile.mkdtemp(prefix=kind + '-', dir=str(base)))
        self.app = self.root / bundle
        self.home, self.data, self.extras = self.root / 'home', self.root / 'home' / 'data', self.root / 'extras'
        contents = self.app / 'Contents'
        (contents / 'MacOS').mkdir(parents=True)
        (contents / 'Resources' / 'denbox' / 'tests').mkdir(parents=True)
        (contents / 'Resources' / 'runtime' / 'bin').mkdir(parents=True)
        self.home.mkdir()
        self.extras.mkdir()
        info = plistlib.loads(PLIST_SOURCE.read_bytes())
        info.update(CFBundleIdentifier='local.denbox.synthetic-fixture', CFBundleShortVersionString='0.10.0', CFBundleVersion='0.10.0')
        del info['CFBundleIconFile']
        (contents / 'Info.plist').write_bytes(plistlib.dumps(info))
        for name, text in (('release.py', '# synthetic stand-in, never executed\n'), ('store.py', '# synthetic\n'), ('built.html', '<p>synthetic</p>\n')):
            (contents / 'Resources' / 'denbox' / name).write_text(text)
        python = contents / 'Resources' / 'runtime' / 'bin' / 'python3'
        python.write_text(STUB % stub_exit)
        python.chmod(0o755)
        self.program = contents / 'MacOS' / NAME
        if kind == 'reference':                                  # legacy script-only launch
            shutil.copyfile(SCRIPT_SOURCE, self.program)
        else:
            shutil.copyfile(BINARY, self.program)
            shutil.copyfile(SCRIPT_SOURCE, contents / 'Resources' / 'launcher.zsh')
        self.program.chmod(0o755)

    def launch(self, args=(), argv0=None, program=None, cwd=None, env_extra=None):
        env = {'HOME': str(self.home), 'ZDOTDIR': str(self.home), 'DENBOX_HOME': str(self.data), 'DENBOX_RUNTIME': str(self.extras),
               'DENBOX_HEADLESS': '1', 'PATH': '/usr/bin:/bin:/usr/sbin:/sbin', 'DENBOX_SYNTH_MARK': 'kept'}
        env.update(env_extra or {})
        for key in ('HOME', 'ZDOTDIR', 'DENBOX_HOME', 'DENBOX_RUNTIME'):
            assert env[key].startswith(str(self.root) + '/'), 'refusing to launch outside the fixture: %s' % key
        assert env['DENBOX_HEADLESS'], 'refusing to launch with dialogs enabled'
        program = str(program or self.program)
        done = subprocess.run([argv0 or program] + list(args), executable=program, env=env, cwd=str(cwd or self.root),
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
        return done.returncode, self.plain(done.stdout), self.plain(done.stderr)

    def plain(self, text):
        return text.replace(str(self.app), '<APP>').replace(str(self.root), '<ROOT>')

    def log(self):
        path = self.data / 'app.log'
        if not path.exists():
            return None
        lines = self.plain(path.read_text()).split('\n')
        return [line[20:] if ' launcher: ' in line[:32] else line for line in lines]     # drop the timestamp

    def tree(self):
        """Everything in the data folder: kind, permissions, link target or small content. Links are not followed."""
        if not self.data.exists():
            return None
        seen = {'.': 'dir %o' % stat.S_IMODE(self.data.lstat().st_mode)}
        for path in sorted(self.data.rglob('*')):
            info, name = path.lstat(), str(path.relative_to(self.data))
            if stat.S_ISLNK(info.st_mode):
                seen[name] = 'link -> ' + self.plain(os.readlink(path))
            elif stat.S_ISDIR(info.st_mode):
                seen[name] = 'dir %o' % stat.S_IMODE(info.st_mode)
            elif name.startswith('app.log'):
                seen[name] = 'file %o %s' % (stat.S_IMODE(info.st_mode), 'large' if info.st_size > 5000000 else 'small')
            else:
                seen[name] = 'file %o %s' % (stat.S_IMODE(info.st_mode), hashlib.sha256(path.read_bytes()).hexdigest()[:12])
        return seen

    def outcome(self, *launch_args, **launch_kw):
        code, out, err = self.launch(*launch_args, **launch_kw)
        return {'exit': code, 'stdout': out, 'stderr': err, 'log': self.log(), 'tree': self.tree()}


def both(base, prepare=None, act=None, **world_kw):
    """Run one scenario against the reference and the candidate; return the two outcomes."""
    outcomes = []
    for kind in ('reference', 'native'):
        w = World(base, kind, **world_kw)
        if prepare:
            prepare(w)
        outcomes.append((act(w) if act else w.outcome(), w))
    return outcomes


def same(pair):
    (ref, _), (nat, _) = pair
    for key in ref:
        assert ref[key] == nat[key], 'differs in %s:\n       reference %r\n       native    %r' % (key, ref[key], nat[key])
    return nat


def main(base):
    BINARY.parent.mkdir(parents=True,exist_ok=True)
    built = subprocess.run(BUILD, capture_output=True, text=True)
    print('BUILD ' + ' '.join(BUILD[:-2] + ['build/' + NAME, 'launcher.c']))
    print('BUILD exit=%d %s' % (built.returncode, (built.stdout + built.stderr).strip() or 'no warnings'))
    if built.returncode:
        return 1
    for label, cmd in (('file', ['/usr/bin/file', '-b']), ('lipo -archs', ['/usr/bin/lipo', '-archs']), ('otool -L', ['/usr/bin/otool', '-L'])):
        out = subprocess.run(cmd + [str(BINARY)], capture_output=True, text=True).stdout.replace(str(BINARY), 'build/' + NAME)
        print('BINARY %s: %s' % (label, ' | '.join(l.strip() for l in out.strip().split('\n'))))
    print('BINARY sha256: %s  bytes: %d' % (hashlib.sha256(BINARY.read_bytes()).hexdigest(), BINARY.stat().st_size))
    print()

    def t_binary():
        archs = subprocess.run(['/usr/bin/lipo', '-archs', str(BINARY)], capture_output=True, text=True).stdout.split()
        assert archs == ['arm64'], archs
        kind = subprocess.run(['/usr/bin/file', '-b', str(BINARY)], capture_output=True, text=True).stdout
        assert 'Mach-O 64-bit executable arm64' in kind, kind
        libs = [l.split()[0] for l in subprocess.run(['/usr/bin/otool', '-L', str(BINARY)], capture_output=True, text=True).stdout.strip().split('\n')[1:]]
        assert libs == ['/usr/lib/libSystem.B.dylib'], libs
        blob = BINARY.read_bytes()
        assert b'/bin/zsh\x00' in blob and b'/Resources/launcher.zsh\x00' in blob
        for word in (b'system', b'popen', b'/bin/sh', b'getenv', b'DYLD_'):
            assert word not in blob, 'binary mentions %r' % word

    def t_script_unchanged():
        w = World(base, 'native')
        placed = (w.app / 'Contents' / 'Resources' / 'launcher.zsh').read_bytes()
        assert placed == SCRIPT_SOURCE.read_bytes(), 'the script in the fixture is not package/launcher.zsh'
        assert placed, 'empty launcher script'

    def t_first_run():
        n = same(both(base))
        assert n['exit'] == 0 and n['stderr'] == '' and n['stdout'] == '', n
        assert n['log'][:4] == ['launcher: starting from <APP>; extras from <ROOT>/extras where present', 'stub-runtime args=[-I release.py] count=2',
                                'stub-runtime cwd=<ROOT>/home/data', 'stub-runtime mark=kept'], n['log']
        t = n['tree']
        assert t['.'] == 'dir 700' and t['artifacts'] == 'dir 700' and t['hf-local'] == 'dir 700', t
        assert t['release.py'] == 'link -> <APP>/Contents/Resources/denbox/release.py' and t['tests'] == 'link -> <APP>/Contents/Resources/denbox/tests'
        assert t['denbox-runtime'] == 'link -> <APP>/Contents/Resources/runtime' and t['gpu.lock'].startswith('file 600 '), t
        assert 'launcher.zsh' not in t, 'the script itself was linked into the data folder'

    def t_second_run():
        def twice(w):
            w.launch()
            (w.data / 'stale').symlink_to(w.root / 'nowhere')            # a leftover link from an older version
            (w.data / '.venv').symlink_to(w.root / 'old-runtime' / '.venv')
            (w.data / 'chat.db').write_text('synthetic chat data')
            return w.outcome()
        n = same(both(base, act=twice))
        assert n['exit'] == 0 and 'stale' in n['tree'] and '.venv' not in n['tree'] and n['tree']['chat.db'].startswith('file '), n['tree']
        assert n['log'].count('stub-runtime args=[-I release.py] count=2') == 2

    def t_extras():
        def prepare(w):
            (w.extras / 'image').mkdir()
            (w.extras / 'whisper').mkdir()
            (w.extras / 'gpu.lock').write_text('')
            (w.extras / 'not-on-the-list').mkdir()
        n = same(both(base, prepare=prepare))
        t = n['tree']
        assert t['image'] == 'link -> <ROOT>/extras/image' and t['whisper'] == 'link -> <ROOT>/extras/whisper' and t['gpu.lock'] == 'link -> <ROOT>/extras/gpu.lock', t
        assert 'not-on-the-list' not in t and 'video' not in t

    def t_incomplete():
        def prepare(w):
            (w.app / 'Contents' / 'Resources' / 'denbox' / 'release.py').unlink()
        n = same(both(base, prepare=prepare))
        assert n['exit'] == 1 and n['stderr'] == 'This copy of DENBOX AI is incomplete. Download it again.\n', n
        assert n['log'] is None and n['tree'] == {'.': 'dir 700'}, n['tree']

    def t_data_folder():
        def says(n):
            assert n['exit'] == 1 and n['stdout'] == '' and n['log'] is None, n
            said = n['stderr'].split('\n')[-2]                      # the lines before it are those of mkdir or chmod
            assert said.startswith('DENBOX AI cannot prepare its data folder: <ROOT>/home/data.') and 'permissions' in said and 'free space' in said, n

        def closed(w):
            w.home.chmod(0o555)
            try:
                return w.outcome()
            finally:
                w.home.chmod(0o755)
        n = same(both(base, act=closed))
        says(n)
        assert n['tree'] is None, n['tree']

        def fixed(w):                                            # the folder is there, but its permissions cannot be set
            w.data.mkdir()
            os.chflags(w.data, stat.UF_IMMUTABLE)
            try:
                return w.outcome()
            finally:
                os.chflags(w.data, 0)
        n = same(both(base, act=fixed))
        says(n)
        assert list(n['tree']) == ['.'], n['tree']

    def t_runtime_not_executable():
        def prepare(w):
            (w.app / 'Contents' / 'Resources' / 'runtime' / 'bin' / 'python3').chmod(0o644)
        n = same(both(base, prepare=prepare))
        assert n['exit'] == 1 and 'incomplete' in n['stderr'], n

    def t_unexpected_file():
        def prepare(w):
            w.data.mkdir(parents=True)
            (w.data / 'store.py').write_text('the person put a real file here')
        n = same(both(base, prepare=prepare))
        assert n['exit'] == 3 and 'unexpected file in its data folder: store.py' in n['stderr'], n
        assert n['tree']['store.py'] == 'file 644 ' + hashlib.sha256(b'the person put a real file here').hexdigest()[:12], 'the file was touched'
        assert not any(line.startswith('stub-runtime') for line in n['log']), 'the runtime was started anyway'

    def t_log_rotation():
        def prepare(w):
            w.data.mkdir(parents=True)
            with open(w.data / 'app.log', 'wb') as f:
                f.write(b'x' * 5000001)
        n = same(both(base, prepare=prepare))
        assert n['tree']['app.log'].endswith('small') and n['tree']['app.log.1'].endswith('large'), n['tree']

    def t_exit_code():
        n = same(both(base, stub_exit=7))
        assert n['exit'] == 7, n['exit']

    def t_odd_bundle_name():
        n = same(both(base, bundle="DENBOX AI (copy 2) $HOME;`id` 'q' -x.app"))
        assert n['exit'] == 0 and n['log'][1] == 'stub-runtime args=[-I release.py] count=2', n

    def t_arguments():
        def act(w):
            marker = w.root / 'ARGUMENT-WAS-EXECUTED'
            hostile = ['-c', 'touch "%s"' % marker, '-i', '-s', '--version', '-psn_0_12345', '-o', 'xtrace', '/etc/passwd', '']
            out = w.outcome(hostile)
            assert not marker.exists(), 'an argument was executed'
            return out
        n = same(both(base, act=act))
        assert n['exit'] == 0 and n['stdout'] == '' and n['stderr'] == '', n
        assert n['log'][1] == 'stub-runtime args=[-I release.py] count=2', 'arguments reached the runtime: %r' % n['log'][1]

    def t_through_link():
        def act(w):
            (w.root / 'elsewhere').mkdir()
            link = w.root / 'elsewhere' / 'shortcut'
            link.symlink_to(w.program)
            return w.outcome(program=link)
        n = same(both(base, act=act))
        assert n['exit'] == 0 and n['tree']['release.py'] == 'link -> <APP>/Contents/Resources/denbox/release.py', n

    def t_relative_and_cwd():
        def act(w):
            first = w.outcome(program='./' + NAME, cwd=w.app / 'Contents' / 'MacOS')
            second = w.outcome(program='../' + w.app.name + '/Contents/MacOS/' + NAME, cwd=w.home)
            assert first['exit'] == second['exit'] == 0 and first['tree'] == second['tree']
            return second
        same(both(base, act=act))

    def t_spoofed_argv0():
        for fake in ('/bin/sh', '../../../../etc/zshrc', '-c', '', '/Applications/Other.app/Contents/MacOS/Other'):
            w = World(base, 'native')
            n = w.outcome(argv0=fake)
            assert n['exit'] == 0 and n['log'][0].startswith('launcher: starting from <APP>;') and n['log'][1] == 'stub-runtime args=[-I release.py] count=2', (fake, n)

    def t_no_startup():
        w = World(base, 'native')
        (w.home / '.zshenv').write_text('exit 42\n')
        assert w.outcome()['exit'] == 0

    def t_environment_not_used_for_paths():
        w = World(base, 'native')
        decoy = w.root / 'decoy'
        decoy.mkdir()
        (decoy / 'launcher.zsh').write_text('touch "%s"\n' % (w.root / 'DECOY-RAN'))
        n = w.outcome(cwd=decoy, env_extra={'PWD': str(decoy), 'OLDPWD': str(decoy), '_': str(decoy / 'x'), 'CFProcessPath': str(decoy / 'x'),
                                             'SHELL': '/bin/false', 'ZSH_ARGZERO': str(decoy / 'launcher.zsh'), 'BASH_ENV': str(decoy / 'launcher.zsh')})
        assert n['exit'] == 0 and not (w.root / 'DECOY-RAN').exists() and n['log'][0].startswith('launcher: starting from <APP>;'), n

    def refuses(prepare, message, program=None):
        w = World(base, 'native')
        target = prepare(w) or w.program
        n = w.outcome(program=target)
        assert n['exit'] == 1 and n['stderr'] == 'DENBOX AI launcher: %s\n' % message, n
        assert n['stdout'] == '' and n['tree'] is None and n['log'] is None, 'something was created or started: %r' % (n,)

    def t_outside_bundle():
        def loose(w):
            (w.root / 'loose').mkdir()
            shutil.copy(w.program, w.root / 'loose' / NAME)
            (w.root / 'loose' / 'launcher.zsh').write_text('touch "%s"\n' % (w.root / 'RAN'))
            return w.root / 'loose' / NAME
        refuses(loose, 'this program is not inside an app.')

        def wrong_folder(w):
            helpers = w.app / 'Contents' / 'Helpers'
            helpers.mkdir()
            shutil.copy(w.program, helpers / NAME)
            return helpers / NAME
        refuses(wrong_folder, 'this program is not inside an app.')

        def nested(w):
            deeper = w.app / 'Contents' / 'MacOS' / 'deeper'
            deeper.mkdir()
            shutil.copy(w.program, deeper / NAME)
            return deeper / NAME
        refuses(nested, 'this program is not inside an app.')

        def lookalike(w):
            fake = w.root / 'XContents' / 'MacOS'
            fake.mkdir(parents=True)
            shutil.copy(w.program, fake / NAME)
            return fake / NAME
        refuses(lookalike, 'this program is not inside an app.')

    def t_script_problems():
        script = lambda w: w.app / 'Contents' / 'Resources' / 'launcher.zsh'
        incomplete = 'this copy of DENBOX AI is incomplete. Download it again.'
        refuses(lambda w: script(w).unlink(), incomplete)

        def linked(w):
            script(w).unlink()
            (w.root / 'other.zsh').write_text('touch "%s"\n' % (w.root / 'LINKED-SCRIPT-RAN'))
            script(w).symlink_to(w.root / 'other.zsh')
        refuses(linked, incomplete)

        def folder(w):
            script(w).unlink()
            script(w).mkdir()
        refuses(folder, incomplete)

        def no_resources(w):
            shutil.rmtree(w.app / 'Contents' / 'Resources')
        refuses(no_resources, incomplete)

    def deep_launch(w, contents_length):
        """Start the candidate from <root>/dd…/Long.app/Contents/MacOS where the Contents path has the given length."""
        fixed = len(str(w.root)) + len('/Long.app/Contents')
        fill, parts = contents_length - fixed, []
        while fill > 0:
            step = min(fill, 201)                                 # '/' plus up to 200 letters
            if fill - step == 1:
                step -= 1
            parts.append('d' * (step - 1))
            fill -= step
        fd = os.open(str(w.root), os.O_RDONLY)
        for part in parts + ['Long.app', 'Contents', 'MacOS']:
            os.mkdir(part, dir_fd=fd)
            deeper = os.open(part, os.O_RDONLY, dir_fd=fd)
            os.close(fd)
            fd = deeper
        target = os.open(NAME, os.O_WRONLY | os.O_CREAT, 0o755, dir_fd=fd)
        os.write(target, BINARY.read_bytes())
        os.close(target)
        env = {'HOME': str(w.home), 'ZDOTDIR': str(w.home), 'DENBOX_HOME': str(w.data), 'DENBOX_RUNTIME': str(w.extras), 'DENBOX_HEADLESS': '1', 'PATH': '/usr/bin:/bin'}
        try:
            return subprocess.run(['./' + NAME], executable='./' + NAME, env=env, preexec_fn=lambda: os.fchdir(fd),
                                  stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
        finally:
            os.close(fd)

    def t_long_path():
        # PATH_MAX is 1024. With Contents at 1004 characters the program path (1020) fits but the script path (1027) does not.
        w = World(base, 'native')
        done = deep_launch(w, 1004)
        assert done.returncode == 1 and done.stderr == 'DENBOX AI launcher: the path of this app is too long.\n' and done.stdout == '', (done.returncode, done.stderr)
        assert w.tree() is None and w.log() is None, 'something was created or started'
        # Longer still: macOS itself does not start a program from such a path. Either way nothing may run.
        w = World(base, 'native')
        done = deep_launch(w, 1300)
        assert done.returncode in (1, -9) and done.stdout == '' and w.tree() is None and w.log() is None, (done.returncode, done.stderr)

    case('candidate is a thin arm64 Mach-O, links only libSystem, has no shell-string or environment lookups', t_binary)
    case('the script placed in the fixture is byte-identical to the reviewed package/launcher.zsh', t_script_unchanged)
    case('first run: links, folders, permissions, lock, log and the runtime start match the reference', t_first_run)
    case('second run: unrelated dangling link kept, stale runtime removed, matches the reference', t_second_run)
    case('optional extras and the shared GPU lock are linked as in the reference', t_extras)
    case('incomplete copy: same message, exit 1, nothing started', t_incomplete)
    case('data folder cannot be made or its permissions not set: a message names it, exit 1, nothing started', t_data_folder)
    case('runtime not executable: same refusal as the reference', t_runtime_not_executable)
    case('unexpected real file in the data folder: exit 3, file untouched, runtime not started', t_unexpected_file)
    case('log over 5 MB is rotated as in the reference', t_log_rotation)
    case('the runtime exit code is passed through unchanged', t_exit_code)
    case('bundle name with spaces, quotes, $, ; and backticks behaves as in the reference', t_odd_bundle_name)
    case('launch arguments are never executed and never reach the runtime', t_arguments)
    case('started through a link from elsewhere: the real bundle is used', t_through_link)
    case('started by relative path from two working directories', t_relative_and_cwd)
    case('a false argv[0] does not change which bundle is used', t_spoofed_argv0)
    case('launcher ignores fixture shell startup files', t_no_startup)
    case('working directory and environment variables do not change which script runs', t_environment_not_used_for_paths)
    case('refuses outside Contents/MacOS (loose copy, Helpers, nested, look-alike folder); nothing started', t_outside_bundle)
    case('refuses when the script is missing, a link, a folder, or Resources is gone; nothing started', t_script_problems)
    case('a script path beyond the system limit is refused, not truncated; nothing started', t_long_path)

    failed = [r for r in results if not r[0]]
    for ok, name, why in results:
        print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else '\n       ' + why))
    print('\n%d passed, %d failed, %d total' % (len(results) - len(failed), len(failed), len(results)))
    return 1 if failed else 0


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='upd04-') as temp:
        sys.exit(main(pathlib.Path(temp).resolve()))
