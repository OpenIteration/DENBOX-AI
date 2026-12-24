"""Code workspace engine: folders on disk, files, search, Git and terminals.

Rules kept here, not in the page:
- A path must stay inside the opened folder, also after following links. Git's own files are off limits.
- A save names the version it was based on. If the file changed on disk since, nothing is written.
- Delete and discard go through the macOS Trash. Nothing here erases a file.
- Git runs only in folders the owner marked as trusted, because a repository's settings can name programs to run. Also there it runs none of them:
  no hook, filter or other command that comes with the folder. The owner's own Git settings for all folders apply as usual.
- The app's own data folder is never opened here. What lies in it may have come with a backup.
- A terminal receives only what arrives from the terminal panel's keyboard or paste. Model output never reaches it.
"""
import base64, codecs, fcntl, hashlib, json, os, pathlib, pwd, queue, re, shutil, signal, struct, subprocess, sys, tempfile, termios, threading, time, urllib.parse

P = pathlib.Path
MAX_TEXT, MAX_IMAGE = 2_000_000, 12_000_000
IMAGES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp'}
SKIP = {'.git', 'node_modules', '.venv', 'venv', '__pycache__', '.build', 'DerivedData', 'dist', 'build', '.next', 'target', '.DS_Store'}
WINDOW = 400_000  # characters the page may be behind before a terminal is paused


# Settings that can name a program (git help -c, Git 2.54), as patterns for whole names in small letters.
IDLE = re.compile(r'core\.(hookspath|fsmonitor|editor|pager)|(sequence|pager|diff|difftool|mergetool|guitool|man|browser|web|help|instaweb|sendemail|alias|trailer|advice|interactive)\..*', re.S)   # harmless: call() below overrides them, or nothing here uses them
NET = re.compile(r'core\.(sshcommand|gitproxy|askpass|alternaterefscommand)|credential\..*|remote\..*\.(uploadpack|receivepack|vcs|proxy)|http\..*proxy.*|protocol\..*|url\..*', re.S)   # matter only when Git talks to another copy
CALLS = re.compile(r'http\.(?!(.*\.)?(postbuffer|version|lowspeedlimit|lowspeedtime|useragent)$).*', re.S)   # how Git reaches the other side and whom it takes for it
RUNS = re.compile(r'(filter|hook|lfs\.customtransfer|lfs\.extension)\..*|.*(command|cmd|program|helper|hook|askpass|driver)', re.S)


class Problem(Exception):
    """A refusal or failure worded for the owner."""


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class Terminal:
    def __init__(self, number, cwd, emit, cols=80, rows=24):
        self.id, self.emit = number, emit
        self.master, slave = os.openpty()
        self.resize(cols, rows)
        user = pwd.getpwuid(os.getuid())
        shell = user.pw_shell if os.access(user.pw_shell or '', os.X_OK) else '/bin/zsh'
        env = {k: v for k, v in os.environ.items() if not k.startswith(('HARBOR_', 'PYTHON', '__PY', 'VIRTUAL_ENV'))}
        env.update(TERM='xterm-256color', TERM_PROGRAM='DENBOX', SHELL=shell, HOME=user.pw_dir, USER=user.pw_name)
        env.setdefault('LANG', 'en_US.UTF-8')
        # A tiny first program takes ownership of the terminal and then becomes the shell.
        # Doing that between fork and exec in this threaded app would not be safe.
        start = 'import fcntl,os,sys,termios;fcntl.ioctl(0,termios.TIOCSCTTY,0);os.execv(sys.argv[1],["-"+os.path.basename(sys.argv[1])])'
        try:
            self.proc = subprocess.Popen([sys.executable, '-I', '-c', start, shell], cwd=cwd, env=env, stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
        except BaseException:
            os.close(self.master)
            raise
        finally:
            os.close(slave)
        self.behind, self.room, self.closed = 0, threading.Condition(), False
        self.keys = queue.Queue()
        threading.Thread(target=self.read, daemon=True).start()
        threading.Thread(target=self.type, daemon=True).start()

    def read(self):
        decoder = codecs.getincrementaldecoder('utf-8')('replace')
        while True:
            with self.room:
                self.room.wait_for(lambda: self.behind < WINDOW or self.closed)
            if self.closed:
                break
            try:
                raw = os.read(self.master, 65536)
            except OSError:
                break
            if not raw:
                break
            text = decoder.decode(raw)
            if text:
                with self.room:
                    self.behind += len(text)
                self.emit({'tty': {'id': self.id, 'data': text}})
        self.keys.put(None)
        try:
            code = self.proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            code = None
        self.emit({'tty': {'id': self.id, 'exit': code}})

    def type(self):
        while (raw := self.keys.get()) is not None:
            try:
                while raw:
                    raw = raw[os.write(self.master, raw):]
            except OSError:
                return

    def ack(self, n):
        with self.room:
            self.behind = max(0, self.behind - n)
            self.room.notify_all()

    def resize(self, cols, rows):
        cols, rows = max(2, min(500, int(cols))), max(2, min(300, int(rows)))
        fcntl.ioctl(self.master, termios.TIOCSWINSZ, struct.pack('HHHH', rows, cols, 0, 0))

    def running(self):
        """True while a command, not just the shell prompt, is in front."""
        try:
            return self.proc.poll() is None and os.tcgetpgrp(self.master) != self.proc.pid
        except OSError:
            return False

    def close(self):
        if self.closed:
            return
        groups = {self.proc.pid}
        try:
            groups.add(os.tcgetpgrp(self.master))
        except OSError:
            pass
        with self.room:
            self.closed = True
            self.room.notify_all()
        for sig in (signal.SIGHUP, signal.SIGKILL):
            for g in groups:
                try:
                    if g > 1:
                        os.killpg(g, sig)
                except (ProcessLookupError, PermissionError):
                    pass
            try:
                self.proc.wait(timeout=1)
                break
            except subprocess.TimeoutExpired:
                pass
        self.keys.put(None)
        # The reader may still be inside os.read on this descriptor; hanging up the shell ends that read.
        threading.Timer(.5, lambda: os.close(self.master)).start()


class Dev:
    def __init__(self, db, emit, trash):
        self.db, self.emit, self.trash = db, emit, trash
        db.execute('create table if not exists folders(path text primary key,opened real default 0,trusted int default 0,state text default "{}")')
        db.commit()
        self.root, self.trusted, self.unsaved = None, False, 0
        self.terms, self.count, self.git_lock = {}, 0, threading.Lock()

    # ---- folders (main thread only: these use the database)
    def recent(self):
        return [[p, P(p).name or p, P(p).is_dir()] for p, in self.db.execute('select path from folders order by opened desc limit 12')]

    def folder(self):
        if not self.root:
            return dict(folder=None, recent=self.recent())
        state = self.db.execute('select state from folders where path=?', (str(self.root),)).fetchone()[0]
        home = str(P.home())
        shown = str(self.root)
        return dict(folder=dict(path=shown, name=self.root.name or shown, shown='~' + shown[len(home):] if shown.startswith(home) else shown, trusted=self.trusted, git=self.repository() is not None, state=json.loads(state)), recent=self.recent())

    def repository(self):
        return next((d for d in (self.root, *self.root.parents) if (d / '.git').exists()), None)

    def open(self, path):
        try:
            if not P(path).is_absolute():
                raise Problem('Choose that folder with Open Folder first.')
            root = P(path).resolve(strict=True)
            if not root.is_dir():
                raise Problem('That is not a folder.')
            if any(os.path.samefile(p, '.') for p in (root, *root.parents)):
                raise Problem('That folder belongs to DENBOX AI itself. Copy what you want to work on to a folder of your own.')
            os.listdir(root)
        except PermissionError:
            raise Problem('macOS does not allow reading that folder. You can allow it in System Settings, Privacy & Security, Files and Folders.')
        except OSError:
            raise Problem('That folder is no longer there.')
        self.db.execute('insert into folders(path,opened) values(?,?) on conflict(path) do update set opened=excluded.opened', (str(root), time.time()))
        self.db.commit()
        self.root = root
        self.trusted = bool(self.db.execute('select trusted from folders where path=?', (str(root),)).fetchone()[0])
        return self.folder()

    def start(self):
        if not self.root:
            last = self.db.execute('select path from folders where opened>0 order by opened desc limit 1').fetchone()
            if last:
                try:
                    return self.open(last[0])
                except Problem:
                    pass
        return self.folder()

    def trust(self):
        self.db.execute('update folders set trusted=1 where path=?', (str(self.root),))
        self.db.commit()
        self.trusted = True
        return self.folder()

    def forget(self, path):
        """Takes a folder off the list. The folder itself is untouched."""
        self.db.execute('delete from folders where path=?', (path,))
        self.db.commit()
        if self.root and str(self.root) == path:
            self.root, self.trusted = None, False
        return self.folder()

    def remember(self, state):
        raw = json.dumps(state)
        if self.root and len(raw) < 50000:
            self.db.execute('update folders set state=? where path=?', (raw, str(self.root)))
            self.db.commit()

    # ---- paths
    def place(self, root, rel, follow=True, change=False):
        """The real location of a path in the folder, or a refusal."""
        rel = str(rel)
        parts = P(rel).parts
        if not parts or P(rel).is_absolute() or '..' in parts or '\0' in rel:
            raise Problem('That path is not inside this folder.')
        if change and any(p.lower() == '.git' for p in parts):
            raise Problem('Git’s own files are not edited here.')
        p = root / rel
        real = p.resolve() if follow else p.parent.resolve() / p.name
        if not real.is_relative_to(root):
            raise Problem('That is a link to somewhere outside this folder.')
        if change and any(p.lower() == '.git' for p in real.relative_to(root).parts):
            raise Problem('Git’s own files are not edited here.')
        return real

    @staticmethod
    def name_ok(name):
        name = str(name).strip()
        if not name or name in ('.', '..') or '/' in name or '\0' in name or len(name.encode()) > 240:
            raise Problem('Use a name without slashes.')
        return name

    # ---- files (worker threads)
    def tree(self, root, rel=''):
        base = self.place(root, rel) if rel else root
        out = []
        try:
            with os.scandir(base) as entries:
                for e in entries:
                    if e.name in ('.git', '.DS_Store'):
                        continue
                    link = e.is_symlink()
                    try:
                        folder = e.is_dir()
                    except OSError:
                        folder = False
                    out.append([e.name, folder, link])
        except OSError:
            raise Problem('That folder cannot be read.')
        out.sort(key=lambda v: (not v[1], v[0].lower()))
        return dict(entries=out[:3000], more=max(0, len(out) - 3000))

    def read(self, root, path):
        p = self.place(root, path)
        try:
            if not p.is_file():
                raise Problem('That file is no longer there.')
            size = p.stat().st_size
            if p.suffix.lower() in IMAGES:
                if size > MAX_IMAGE:
                    raise Problem('That picture is over 12 MB.')
                return dict(path=path, image='data:%s;base64,%s' % (IMAGES[p.suffix.lower()], base64.b64encode(p.read_bytes()).decode()))
            if size > MAX_TEXT:
                raise Problem('That file is over 2 MB, too large for this editor.')
            raw = p.read_bytes()
        except OSError:
            raise Problem('That file cannot be read.')
        if b'\0' in raw:
            raise Problem('That is not a text file.')
        try:
            text = raw.decode('utf-8')
        except UnicodeDecodeError:
            raise Problem('That file is not UTF-8 text. Opening it here could damage it.')
        crlf = text.count('\r\n')
        ends = 'crlf' if crlf and crlf == text.count('\n') == text.count('\r') else 'lf' if '\r' not in text else 'mixed'
        # An editor cannot show mixed line endings faithfully, so saving would alter lines nobody touched.
        return dict(path=path, text=text.replace('\r\n', '\n').replace('\r', '\n'), hash=digest(raw), ends=ends, readonly=ends == 'mixed' or not os.access(p, os.W_OK))

    def write(self, root, path, text, hash=None, ends='lf', force=False):
        p = self.place(root, path, change=True)
        if ends not in ('lf', 'crlf'):
            raise Problem('That file mixes line endings, so it is read-only here.')
        raw = (text.replace('\n', '\r\n') if ends == 'crlf' else text).encode('utf-8', 'surrogatepass')
        now = digest(p.read_bytes()) if p.is_file() else None
        if not force and now != hash:
            return dict(conflict='gone' if now is None else 'changed' if hash else 'exists')
        if not p.parent.is_dir():
            raise Problem('The folder for that file is no longer there.')
        temp = None
        try:
            with tempfile.NamedTemporaryFile(dir=p.parent, prefix='.denbox-', delete=False) as f:
                temp = P(f.name)
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            if p.exists():
                if not os.access(p, os.W_OK):
                    raise Problem('That file is read-only.')
                shutil.copystat(p, temp)
                os.utime(temp)
            else:
                mask = os.umask(0)
                os.umask(mask)
                temp.chmod(0o666 & ~mask)
            os.replace(temp, p)
        except OSError as e:
            raise Problem('Could not save: ' + (e.strerror or 'disk error') + '. The file on disk is unchanged.')
        finally:
            if temp:
                temp.unlink(missing_ok=True)
        return dict(hash=digest(raw))

    def state(self, root, paths):
        """Fingerprints of open files, to notice changes made by other programs."""
        out = {}
        for path in paths[:60]:
            try:
                p = self.place(root, path)
                out[path] = digest(p.read_bytes()) if p.is_file() and p.stat().st_size <= MAX_IMAGE else None
            except (Problem, OSError):
                out[path] = None
        return out

    def create(self, root, folder, name, directory=False):
        rel = str(P(folder) / self.name_ok(name)) if folder else self.name_ok(name)
        p = self.place(root, rel, follow=False, change=True)
        try:
            p.mkdir() if directory else p.open('x').close()
        except FileExistsError:
            raise Problem('Something with that name is already there.')
        except OSError as e:
            raise Problem('Could not create it: ' + (e.strerror or 'disk error'))
        return dict(path=rel)

    def move(self, root, path, to):
        old, new = self.place(root, path, follow=False, change=True), self.place(root, to, follow=False, change=True)
        self.name_ok(new.name)
        if not os.path.lexists(old):
            raise Problem('That item is no longer there.')
        # On a Mac disk "a.txt" and "A.txt" are the same file, so changing only the case is allowed.
        if os.path.lexists(new) and not os.path.samestat(os.lstat(old), os.lstat(new)):
            raise Problem('Something with that name is already there.')
        if old in new.parents:
            raise Problem('A folder cannot go inside itself.')
        try:
            os.rename(old, new)
        except OSError as e:
            raise Problem('Could not move it: ' + (e.strerror or 'disk error'))
        return dict(path=str(P(to)))

    def delete(self, root, path):
        p = self.place(root, path, follow=False, change=True)
        if not os.path.lexists(p):
            raise Problem('That item is no longer there.')
        self.trash(p)
        return dict(path=path)

    def walk(self, root):
        seen = 0
        for here, folders, files in os.walk(root):
            folders[:] = sorted(d for d in folders if d not in SKIP and not os.path.islink(os.path.join(here, d)))
            for f in sorted(files):
                if f in SKIP:
                    continue
                seen += 1
                if seen > 20000:
                    return
                yield P(here) / f

    def names(self, root, term):
        words = term.lower().split()
        found = []
        for p in self.walk(root):
            rel = str(p.relative_to(root))
            if all(w in rel.lower() for w in words):
                found.append(rel)
        found.sort(key=lambda r: (words[0] not in P(r).name.lower() if words else 0, len(r), r))
        return dict(files=found[:80])

    def search(self, root, term, case=False):
        if len(term) < 2:
            return dict(hits=[], files=0, cut=False)
        needle, hits, files, end = term if case else term.lower(), [], 0, time.time() + 8
        for p in self.walk(root):
            if time.time() > end or len(hits) >= 500:
                return dict(hits=hits, files=files, cut=True)
            try:
                if p.is_symlink() or p.stat().st_size > MAX_TEXT:
                    continue
                raw = p.read_bytes()
                if b'\0' in raw[:8000]:
                    continue
                text = raw.decode('utf-8')
            except (OSError, UnicodeDecodeError):
                continue
            if needle not in (text if case else text.lower()):
                continue
            files += 1
            for n, line in enumerate(text.replace('\r\n', '\n').split('\n'), 1):
                at = (line if case else line.lower()).find(needle)
                if at >= 0 and len(hits) < 500:
                    hits.append([str(p.relative_to(root)), n, at, line[max(0, at - 40):at + 120].strip()])
        return dict(hits=hits, files=files, cut=False)

    # ---- Git (worker threads, one at a time)
    CALM = [a for s in ('safe.bareRepository=explicit', 'core.quotepath=false', 'core.fsmonitor=false', 'core.hooksPath=/dev/null', 'submodule.recurse=false', 'fetch.recurseSubmodules=false',
                        'push.recurseSubmodules=no', 'diff.ignoreSubmodules=dirty', 'log.showSignature=false', 'commit.verbose=false') for a in ('-c', s)]

    def programs(self, root, net):
        """Refuses when the folder's own settings name a program that Git would run. Reading the list runs nothing."""
        said = self.call(root, 'config', '--list', '--show-scope', '--name-only', '-z').split('\0')
        own = [k for scope, k in zip(said[::2], said[1::2]) if scope in ('local', 'worktree')]
        net = net or any(k.lower().endswith(('.promisor', '.partialclone')) for k in own)   # such a copy fetches what it lacks at any time
        for key in own:
            k = key.lower()
            if CALLS.fullmatch(k) and net:
                raise Problem('The Git settings of this folder change how the connection to the other side is made or checked (%s). Your password could reach somebody else that way. Take that setting out, or use Git in the terminal here.' % key[:80])
            if NET.fullmatch(k) and net or RUNS.fullmatch(k) and not IDLE.fullmatch(k) and not NET.fullmatch(k):
                raise Problem('The Git settings of this folder name a program, or a way to run one (%s). DENBOX AI does not run programs that come with a folder. Use Git in the terminal here, or take that setting out.' % key[:80])

    def inner(self, root, paths=(), seen=()):
        """The same for projects inside this one: Git looks into them when it adds, commits or changes files."""
        top = P(self.call(root, 'rev-parse', '--show-toplevel').rstrip('\n'))
        for p in {*paths, *(x.split('\t', 1)[1] for x in self.call(top, 'ls-files', '-s', '-z').split('\0') if x.startswith('160000 '))}:
            d = os.path.realpath(top / p)
            if os.path.lexists(os.path.join(d, '.git')) and d not in seen:
                self.programs(d, False)
                seen = (*seen, d, *self.inner(d, seen=(*seen, d)))
        return seen

    def hook(self, root, *names):
        """Refuses a step before which a program of the folder should run. It is not run, and the step is not done without it either."""
        folder = P(root) / self.call(root, 'rev-parse', '--git-path', 'hooks', calm=False).rstrip('\n')
        for n in names:
            if (folder / n).is_file() and os.access(folder / n, os.X_OK):
                raise Problem('A program should run at this step (the hook “%s”). DENBOX AI does not run programs that come with a folder. Do this step in the terminal here.' % n)

    def later(self, root, *names):
        """Names the programs of the folder that would have run after a step. They are not run."""
        folder = P(root) / self.call(root, 'rev-parse', '--git-path', 'hooks', calm=False).rstrip('\n'); left = [n for n in names if (folder / n).is_file() and os.access(folder / n, os.X_OK)]
        return '. Not run: the program that this folder has for afterwards (%s). Start it in the terminal if you need it.' % ', '.join(left) if left else ''

    def git(self, root, *args, text=None, ok=(0,), timeout=30):
        if not self.trusted:
            raise Problem('Trust this folder first to use Git in it.')
        self.programs(root, args[0] in ('pull', 'push'))
        if args[0] in ('add', 'commit', 'switch', 'pull', 'restore', 'reset'):
            self.inner(root)
        return self.call(root, *args, text=text, ok=ok, timeout=timeout)

    def call(self, root, *args, text=None, ok=(0,), timeout=30, calm=True):
        env = {**os.environ, 'GIT_ALLOW_PROTOCOL': 'https:ssh', 'GIT_TERMINAL_PROMPT': '0', 'GIT_EDITOR': 'true', 'GIT_OPTIONAL_LOCKS': '0' if args[0] in ('status', 'diff', 'log', 'for-each-ref') else '1', 'LC_ALL': 'en_US.UTF-8'}
        try:
            r = subprocess.run(['/usr/bin/git', '-C', str(root), *(self.CALM if calm else self.CALM[:4]), *args], input=text.encode() if text is not None else None, stdin=subprocess.DEVNULL if text is None else None, capture_output=True, env=env, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise Problem('Git took too long and was stopped.')
        if r.returncode not in ok:
            said = (r.stderr or r.stdout).decode('utf-8', 'replace').strip()
            raise Problem('Git: ' + re.sub(r'(://)[^/@\s]+@', r'\1', said)[-600:])  # never show a password kept in a remote address
        return r.stdout.decode('utf-8', 'replace')

    @staticmethod
    def spec(paths):
        if not paths:
            raise Problem('Choose a file first.')
        if any(not p or '\0' in p or P(p).is_absolute() or '..' in P(p).parts for p in paths):
            raise Problem('That path is not inside this repository.')
        return ['--', *(':(top,literal)' + p for p in paths)]

    def status(self, root):
        if not self.trusted:
            return dict(trusted=False)
        if not self.repository():
            return dict(trusted=True, repo=False)
        prefix = self.git(root, 'rev-parse', '--show-prefix').rstrip('\n')
        out = dict(trusted=True, repo=True, prefix=prefix, branch='', upstream='', ahead=0, behind=0, staged=[], changed=[], conflicts=[])
        items = iter(self.git(root, 'status', '--porcelain=v2', '--branch', '-z', '--untracked-files=all', '--ignore-submodules=dirty', '--', '.').split('\0'))
        for line in items:
            if line.startswith('# branch.head '):
                out['branch'] = line[14:]
            elif line.startswith('# branch.upstream '):
                out['upstream'] = line[18:]
            elif line.startswith('# branch.ab '):
                a, b = line[12:].split()
                out['ahead'], out['behind'] = int(a[1:]), int(b[1:])
            elif line[:2] in ('1 ', '2 '):
                fields = line.split(' ', 8 if line[0] == '1' else 9)
                path, (x, y) = fields[-1], fields[1]
                old = next(items) if line[0] == '2' else None
                if x != '.':
                    out['staged'].append([path, x, old])
                if y != '.':
                    out['changed'].append([path, y, None])
            elif line.startswith('u '):
                out['conflicts'].append([line.split(' ', 10)[-1], 'U', None])
            elif line.startswith('? '):
                out['changed'].append([line[2:], '?', None])
        for key in ('staged', 'changed'):
            out[key + 'More'] = max(0, len(out[key]) - 500)
            out[key] = out[key][:500]
        return out

    def diff(self, root, path, staged=False, new=False):
        only = self.spec([path])
        args = ['diff', '--no-color', '--no-ext-diff', '--no-textconv', '--ignore-submodules=dirty']
        if new:
            top = self.git(root, 'rev-parse', '--show-toplevel').rstrip('\n')
            p = P(top) / path
            self.place(root, os.path.relpath(p, root), follow=False)
            text = self.git(root, *args, '--no-index', '--', '/dev/null', str(p), ok=(0, 1))
        else:
            text = self.git(root, *args, *(['--cached'] if staged else []), *only)
        return dict(path=path, staged=staged, text=text[:400000], cut=len(text) > 400000)

    def stage(self, root, paths):
        spec = self.spec(paths)
        if self.trusted:
            self.inner(root, paths)   # also those that are new
        self.git(root, 'add', '-A', *spec)

    def unstage(self, root, paths):
        born = self.git(root, 'rev-parse', '--verify', '-q', 'HEAD', ok=(0, 1))
        self.git(root, *(['reset', '-q'] if born else ['rm', '-r', '-q', '--cached']), *self.spec(paths), ok=(0, 1) if born else (0,))

    def discard(self, root, path):
        """Puts the current file in the Trash, then brings back the last staged or committed version."""
        status = self.status(root)
        kind = next((k for p, k, _ in status['changed'] if p == path), None)
        if not kind:
            raise Problem('That file has no unstaged changes.')
        p = P(self.git(root, 'rev-parse', '--show-toplevel').rstrip('\n')) / path
        self.place(root, os.path.relpath(p, root), follow=False, change=True)
        if os.path.lexists(p):
            self.trash(p)
        if kind != '?':
            self.git(root, 'restore', '--worktree', *self.spec([path]))

    def commit(self, root, text):
        if not text.strip():
            raise Problem('Write a short commit message first.')
        self.hook(root, 'pre-commit', 'prepare-commit-msg', 'commit-msg')
        self.git(root, 'commit', '-F', '-', text=text.strip() + '\n', timeout=180)
        return dict(commit=self.git(root, 'log', '-1', '--format=%h %s').strip() + self.later(root, 'post-commit', 'post-index-change', 'reference-transaction'))

    def log(self, root):
        if not self.git(root, 'rev-parse', '--verify', '-q', 'HEAD', ok=(0, 1)):
            return dict(log=[])
        rows = self.git(root, 'log', '-60', '--format=%h%x1f%s%x1f%an%x1f%ar', '--', '.').splitlines()
        return dict(log=[r.split('\x1f') for r in rows])

    def show(self, root, commit):
        if not re.fullmatch('[0-9a-f]{4,64}', commit):
            raise Problem('That commit is not valid.')
        text = self.git(root, 'show', '--no-color', '--no-ext-diff', '--no-textconv', '--format=%h %an, %ad%n%n%B', commit, '--')
        return dict(path=commit, text=text[:400000], cut=len(text) > 400000)

    def branches(self, root):
        return dict(branches=self.git(root, 'for-each-ref', '--sort=-committerdate', '--format=%(refname:short)', 'refs/heads').split('\n')[:-1])

    def switch(self, root, name, create=False):
        self.git(root, 'check-ref-format', '--branch', name)
        self.git(root, 'switch', '-q', *(['--create=' + name] if create else ['--', name]))
        return dict(said=self.later(root, 'post-checkout', 'post-index-change', 'reference-transaction'))

    def init(self, root):
        if self.repository():
            raise Problem('This folder is already in a Git repository.')
        self.git(root, 'init', '-q')

    def remotes(self, root):
        lines = self.git(root, 'remote', '-v').splitlines()
        return dict(remotes=[[l.split('\t')[0], re.sub(r'(://)[^/@\s]+@', r'\1', l.split('\t')[1][:-7])] for l in lines if l.endswith('(push)')])

    @staticmethod
    def far(addresses):
        """Refuses every address but https and ssh. They come from Git itself, which has put its short forms in full."""
        for to in addresses.split('\n')[:-1] or ['']:
            if not re.fullmatch(r'(https|ssh)://\w[^\0]*|(\w[\w.+-]*@)?\w[\w.-]*:(?!//)[^:\0][^\0]*', to, re.A):
                raise Problem('DENBOX AI pulls and pushes only over https or ssh. This remote is something else, for example a folder on this Mac. Use Git in the terminal here for it.')

    def pull(self, root):
        if self.remotes(root)['remotes']:   # without one, Git says itself what is missing
            self.far(self.git(root, 'ls-remote', '--get-url'))
        return dict(said=self.git(root, 'pull', '--ff-only', timeout=180).strip()[-300:].rstrip('.') + self.later(root, 'post-merge', 'post-index-change', 'reference-transaction'))

    def push(self, root, remote):
        head = self.git(root, 'symbolic-ref', 'HEAD').rstrip('\n')   # every name goes to Git in full or behind "--": it comes from the folder and could look like an option
        if not head.startswith('refs/heads/'):
            raise Problem('Switch to a branch first.')
        if remote not in [r[0] for r in self.remotes(root)['remotes']]:
            raise Problem('That remote is not set up.')
        self.hook(root, 'pre-push')
        self.far(self.git(root, 'remote', 'get-url', '--push', '--all', '--', remote))
        self.git(root, 'push', '-u', '--', remote, head + ':' + head, timeout=180)   # both ends, or a rule of the folder names the other one
        return dict(said='Pushed %s to %s' % (head[11:], remote) + self.later(root, 'reference-transaction'))

    # ---- terminals (main thread)
    def terminal(self, cols=80, rows=24):
        if len(self.terms) >= 8:
            raise Problem('Eight terminals are already open. Close one first.')
        self.count += 1
        self.terms[self.count] = Terminal(self.count, str(self.root or P.home()), self.emit, cols, rows)
        return dict(term=self.count)

    def shut(self):
        for t in list(self.terms.values()):
            t.close()
        self.terms.clear()

    # ---- requests from the page
    QUICK = {'start', 'open', 'trust', 'forget', 'terminal'}
    FILES = {'tree', 'read', 'write', 'state', 'create', 'move', 'delete', 'names', 'search'}
    GIT = {'status', 'diff', 'stage', 'unstage', 'discard', 'commit', 'log', 'show', 'branches', 'switch', 'init', 'remotes', 'pull', 'push'}

    def handle(self, x):
        op, number, args = x.get('op'), x.get('id'), x.get('args') or {}
        if op in ('keys', 'ack', 'size', 'endterm'):
            t = self.terms.get(x.get('term'))
            if t and op == 'keys':
                t.keys.put(str(x['data']).encode('utf-8', 'replace'))
            elif t and op == 'ack':
                t.ack(int(x['n']))
            elif t and op == 'size':
                t.resize(x['cols'], x['rows'])
            elif t:
                self.terms.pop(t.id).close()
            return
        if op == 'remember':
            return self.remember(x.get('state'))
        if op == 'unsaved':
            self.unsaved = int(x['n'])
            return
        if op == 'busyterm':
            t = self.terms.get(args.get('term'))
            return self.emit({'dev': {'id': number, 'ok': bool(t and t.running())}})
        if op == 'open' and not self.db.execute('select 1 from folders where path=?', (args.get('path'),)).fetchone():
            # A folder the owner never picked in the macOS panel cannot be opened by the page.
            return self.emit({'dev': {'id': number, 'error': 'Choose that folder with Open Folder first.'}})
        if op in self.QUICK:
            return self.answer(number, getattr(self, op), args)
        if op not in self.FILES | self.GIT:
            return self.emit({'dev': {'id': number, 'error': 'Unknown request.'}})
        root = self.root
        if not root or x.get('root') != str(root):
            return self.emit({'dev': {'id': number, 'error': 'That folder is no longer open.'}})
        if op in self.GIT:
            def work(**a):
                with self.git_lock:
                    return getattr(self, op)(root, **a)
        else:
            def work(**a):
                return getattr(self, op)(root, **a)
        threading.Thread(target=self.answer, args=(number, work, args), daemon=True).start()

    def answer(self, number, work, args):
        try:
            reply = {'id': number, 'ok': work(**args)}
        except Problem as e:
            reply = {'id': number, 'error': str(e)}
        except Exception as e:
            reply = {'id': number, 'error': 'That did not work (%s).' % type(e).__name__}
        self.emit({'dev': reply})
