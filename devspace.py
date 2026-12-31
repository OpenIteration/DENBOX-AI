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
import base64, codecs, contextlib, ctypes, fcntl, hashlib, json, os, pathlib, pwd, queue, re, runpy, shutil, signal, struct, subprocess, sys, tempfile, termios, threading, time, urllib.parse

P = pathlib.Path
FLIGHT = runpy.run_path(str(P(__file__).with_name('flight.py')))['shared']()
ONLINE = __import__('runpy').run_path(str(__import__('pathlib').Path(__file__).with_name('online.py')))   # what to say when there is no internet
MAX_TEXT, MAX_IMAGE = 2_000_000, 12_000_000
IMAGES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp'}
SKIP = {'.git', 'node_modules', '.venv', 'venv', '__pycache__', '.build', 'DerivedData', 'dist', 'build', '.next', 'target', '.DS_Store'}
WINDOW = 400_000  # characters the page may be behind before a terminal is paused


# Settings that can name a program (git help -c, Git 2.54), as patterns for whole names in small letters.
IDLE = re.compile(r'core\.(hookspath|fsmonitor|editor|pager)|(sequence|pager|diff|difftool|mergetool|guitool|man|browser|web|help|instaweb|sendemail|alias|trailer|advice|interactive)\..*', re.S)   # harmless: call() below overrides them, or nothing here uses them
NET = re.compile(r'core\.(sshcommand|gitproxy|askpass|alternaterefscommand)|credential\..*|remote\..*\.(uploadpack|receivepack|vcs|proxy)|http\..*proxy.*|protocol\..*|url\..*', re.S)   # matter only when Git talks to another copy
CALLS = re.compile(r'http\.(?!(.*\.)?(postbuffer|version|lowspeedlimit|lowspeedtime|useragent)$).*', re.S)   # how Git reaches the other side and whom it takes for it
RUNS = re.compile(r'(filter|hook|lfs\.customtransfer|lfs\.extension)\..*|.*(command|cmd|program|helper|hook|askpass|driver)', re.S)


def own_mask():
    """The owner's umask, for what is made in their projects. The app itself runs with 077 (launcher.zsh)."""
    try:
        return int(os.environ.get('DENBOX_UMASK', '022'), 8) & 0o777
    except ValueError:
        return 0o022


class Problem(Exception):
    """A refusal or failure worded for the owner."""


class Locked(Problem):
    """Git found a lock in its way."""
    def __init__(self, lock):
        super().__init__('Another program is using Git in this folder, or was a few minutes ago. Wait a little, then try again.')
        self.lock = lock


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def keep_marks(old, new):
    """What macOS keeps beside the contents of a file, such as Finder tags and the mark of a download, goes on to its new version.
    A disk that cannot hold these does not stop the save."""
    ctypes.CDLL(None).copyfile(os.fsencode(old), os.fsencode(new), None, 1 << 2)   # COPYFILE_XATTR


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
        # An ordinary folder of a project can be laid out like a repository, and Git would follow its settings. One that really is a bare repository has to be named: git --git-dir=.
        n = env.get('GIT_CONFIG_COUNT', '')
        n = int(n) if n.isdecimal() else 0
        env.update({'GIT_CONFIG_COUNT': str(n + 1), 'GIT_CONFIG_KEY_%d' % n: 'safe.bareRepository', 'GIT_CONFIG_VALUE_%d' % n: 'explicit'})
        # A tiny first program takes ownership of the terminal and then becomes the shell.
        # Doing that between fork and exec in this threaded app would not be safe.
        start = 'import fcntl,os,sys,termios;fcntl.ioctl(0,termios.TIOCSCTTY,0);os.umask(int(sys.argv[2]));os.execv(sys.argv[1],["-"+os.path.basename(sys.argv[1])])'
        try:
            line = [sys.executable, '-I', '-c', start, shell, str(own_mask())]
            try: self.go = FLIGHT.out('D14')   # held by the shell and all it starts
            except FLIGHT.Grounded: self.go, line = None, ['/usr/bin/sandbox-exec', '-p', FLIGHT.FENCE, *line]   # one without internet, for as long as it lives
            self.proc = subprocess.Popen(line, cwd=cwd, env=env, stdin=slave, stdout=slave, stderr=slave, start_new_session=True, pass_fds=(self.go.fd,) if self.go else ())
        except BaseException:
            if getattr(self, 'go', None): self.go.close()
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
        if self.go: self.go.close()   # what still runs of it keeps the lock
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
        self.size = struct.pack('HHHH', rows, cols, 0, 0)
        fcntl.ioctl(self.master, termios.TIOCSWINSZ, self.size)

    def fit(self, cols, rows):
        """A new size from the page, while the shell is running.
        macOS's bash reads the size and writes it back each time it hands the terminal to a program or takes it back. A change that falls
        in between is undone, so the size is looked at again a moment later."""
        self.resize(cols, rows)
        for after in (.05, .5):
            threading.Timer(after, self.keep, (self.size,)).start()

    def keep(self, size):
        with self.room:   # close() marks the terminal under this lock before the descriptor is closed
            if self.closed or size != self.size:
                return
            try:
                if fcntl.ioctl(self.master, termios.TIOCGWINSZ, bytes(8))[:4] != size[:4]:
                    fcntl.ioctl(self.master, termios.TIOCSWINSZ, size)
            except OSError:
                pass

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
    keep_marks = staticmethod(keep_marks)

    def __init__(self, db, emit, trash):
        self.db, self.emit, self.trash = db, emit, trash
        db.execute('create table if not exists folders(path text primary key,opened real default 0,trusted int default 0,state text default "{}")')
        db.commit()
        self.root, self.trusted, self.unsaved = None, False, 0
        self.terms, self.count, self.locks, self.has, self.naming = {}, 0, {}, False, 0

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

    def repository(self, root=None):
        at = P(root or self.root)
        return next((d for d in (at, *at.parents) if (d / '.git').exists()), None)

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
        if any(self.ours(p) for p in (real, *real.parents) if root in p.parents):   # a folder that was opened can contain it, as the home folder does
            raise Problem('That folder belongs to DENBOX AI itself.')
        return real

    @staticmethod
    def ours(path):
        """Whether this is DENBOX's own folder. By the folder itself: its name can be written in several ways."""
        try:
            return os.path.samestat(os.stat(path), os.stat('.'))
        except OSError:
            return False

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
                keep_marks(p, temp)
                shutil.copystat(p, temp)
                os.utime(temp)
            else:
                temp.chmod(0o666 & ~own_mask())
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
            p.chmod((0o777 if directory else 0o666) & ~own_mask())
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

    LOOK = 8   # seconds for going through a folder

    def walk(self, root, end, left=None):
        """The files of a folder, as paths inside it. The last one is None if the time ended before all were seen."""
        cut = len(os.path.join(root, ''))
        for here, folders, files in os.walk(root):
            if left is not None:   # these names can also hold what somebody wrote, so the search says that it did not look there
                left.update(os.path.relpath(os.path.join(here, d), root) + '/' for d in folders if d in ('build', 'dist', 'target'))
            folders[:] = sorted(d for d in folders if d not in SKIP and not os.path.islink(os.path.join(here, d)) and not self.ours(os.path.join(here, d)))
            for f in ['', *sorted(files)]:   # '': a look at the time also in a folder without files
                if time.time() > end:
                    yield None
                    return
                if f and f not in SKIP:
                    yield os.path.join(here, f)[cut:]

    def names(self, root, term):
        self.naming = turn = self.naming + 1
        words, found, whole, left = term.lower().split(), [], True, set()
        for rel in self.walk(root, time.time() + self.LOOK, left):
            if rel is None or self.naming != turn:   # the next letter was typed: nobody waits for this list any more
                whole = False
                break
            if all(w in rel.lower() for w in words):
                found.append(rel)
        found.sort(key=lambda r: (words[0] not in P(r).name.lower() if words else 0, len(r), r))
        return dict(files=found[:80], cut=not whole, **(dict(left=sorted(left)[:6]) if left else {}))

    def search(self, root, term, case=False):
        if len(term) < 2:
            return dict(hits=[], files=0, cut=False)
        needle, hits, files, left = term if case else term.lower(), [], 0, set()
        out = lambda cut: dict(hits=hits, files=files, cut=cut, **(dict(left=sorted(left)[:6]) if left else {}))
        for rel in self.walk(root, time.time() + self.LOOK, left):
            if rel is None or len(hits) >= 500:
                return out(True)
            p = root / rel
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
                    hits.append([rel, n, at, line[max(0, at - 40):at + 120].strip()])
        return out(False)

    # ---- Git (worker threads, one at a time)
    PROGRAM, SELECT, OPEN, DISK = '/usr/bin/git', '/usr/bin/xcode-select', '/usr/sbin/lsof', '/bin/df'
    LONG, QUIET, LAST = 1800, 180, 43200   # seconds: for a step that changes something, for a push or pull in which nothing moves any more, and for one in all. Films and slow Macs need minutes; a step that is stopped halfway helps nobody
    MUCH, TAIL = 50_000_000, 65536   # bytes: what the other side may say in all (hours of progress are less), and how much of the end is read
    CALM = [a for s in ('safe.bareRepository=explicit', 'core.quotepath=false', 'core.fsmonitor=false', 'core.hooksPath=/dev/null', 'submodule.recurse=false', 'fetch.recurseSubmodules=false',
                        'push.recurseSubmodules=no', 'diff.ignoreSubmodules=dirty', 'log.showSignature=false', 'commit.verbose=false',
                        'diff.submodule=short') for a in ('-c', s)]   # the last one: a diff never goes into a project inside this one, by that project's own settings

    def ready(self):
        """Whether this Mac has Git. Without Apple's command line tools the program of that name only makes macOS ask for them, each time. Looking here asks nothing."""
        if not self.has:
            try:
                at = subprocess.run([self.SELECT, '-p'], capture_output=True, text=True, timeout=10).stdout.strip()
            except (OSError, subprocess.SubprocessError):
                at = ''
            self.has = bool(at) and os.access(os.path.join(at, 'usr/bin/git'), os.X_OK)
        return self.has

    def tools(self, root):
        """Has macOS ask the owner about Apple's command line tools. Only for a press of the button."""
        if self.ready():
            return dict(said='Apple’s command line tools are already on this Mac.')
        try:
            FLIGHT.ask('D13')
            if subprocess.run([self.SELECT, '--install'], capture_output=True, timeout=60).returncode == 0:
                return dict(said='macOS asks now whether to install Apple’s command line tools. Choose Install there, and come back here when it has finished.')
        except (OSError, subprocess.SubprocessError):
            pass
        raise Problem('macOS did not start the installation. Look for Command Line Tools in System Settings, General, Software Update.')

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

    def apart(self, root):
        """Projects inside this one of which Git keeps only a pointer that leads nowhere: a copy of this project gets an empty folder in their place. A real submodule says where it comes from."""
        found = [x.split('\t', 1)[1] for x in self.call(root, 'ls-files', '-s', '-z', '--full-name').split('\0') if x.startswith('160000 ')]
        file = P(self.call(root, 'rev-parse', '--show-toplevel').rstrip('\n')) / '.gitmodules' if found else None
        known = self.call(root, 'config', '-z', '-f', str(file), '--get-regexp', r'^submodule\..*\.path$', ok=(0, 1)).split('\0') if file and file.is_file() else []
        return [p for p in found if p not in {x.partition('\n')[2] for x in known}]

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

    def home(self, root):
        """Refuses when Git's settings put the files of this project somewhere else (core.worktree): a step would change files there."""
        here = self.repository(root)
        if not here:
            return
        top = self.call(root, 'rev-parse', '--show-toplevel').rstrip('\n')
        try:
            if os.path.samefile(top, here):
                return
        except OSError:
            pass
        if not self.call(root, 'config', '--get', 'core.worktree', ok=(0, 1)).strip():
            return   # an empty folder named .git, which Git passes over: the project is the one around it
        raise Problem('The Git settings of this folder say that the files of the project are somewhere else (core.worktree). DENBOX AI works only with the files of the project itself. Take that setting out, or use Git in the terminal here.')

    def git(self, root, *args, text=None, ok=(0,)):
        if not self.trusted:
            raise Problem('Trust this folder first to use Git in it.')
        self.programs(root, args[0] in ('pull', 'push'))
        self.home(root)
        if args[0] in ('add', 'commit', 'switch', 'pull', 'restore', 'reset'):
            self.inner(root)
        timeout = self.QUIET if args[0] in ('pull', 'push') else self.LONG if args[0] in ('add', 'commit', 'switch', 'reset', 'rm', 'checkout-index') else 30
        try:
            return self.call(root, *args, text=text, ok=ok, timeout=timeout)
        except Locked as e:
            if not self.left(root, e.lock):
                raise
            self.trash(P(e.lock))
            return self.call(root, *args, text=text, ok=ok, timeout=timeout)

    def left(self, root, lock):
        """Whether it is certain that nobody holds this lock of the repository any more. A crash, a power cut or an earlier version can leave one behind, and with it Git refuses every step for good."""
        def inside(path, folders):   # by the folders themselves: their names can be written in several ways
            real, known = P(os.path.realpath(path)), [os.stat(f) for f in folders]
            return any(os.path.samestat(os.stat(p), k) for p in (real, *real.parents) for k in known)
        def look(*a):
            """Who has what open: (process, program, path). An answer in which this app itself is missing is none."""
            rows, pid, name = [], 0, ''
            for x in subprocess.run([self.OPEN, '-w', '-Fpcn', *a], capture_output=True, timeout=30, env={**os.environ, 'LC_ALL': 'en_US.UTF-8'}).stdout.decode('utf-8', 'surrogateescape').splitlines():
                pid, name = int(x[1:]) if x[0] == 'p' else pid, x[1:] if x[0] == 'c' else name
                if x[0] == 'n':
                    rows.append((pid, name, x[1:]))
            if not any(r[0] == os.getpid() for r in rows):
                raise OSError('nobody could look')
            return rows
        try:
            kept = [self.call(root, 'rev-parse', *a).rstrip('\n') for a in (['--absolute-git-dir'], ['--path-format=absolute', '--git-common-dir'])]
            at = os.lstat(lock)
            if os.path.islink(lock) or not os.path.isfile(lock) or not inside(os.path.dirname(lock), kept) or at.st_uid != os.getuid() or time.time() - at.st_mtime < 600:
                return False
            if subprocess.run([self.DISK, '-l', lock], capture_output=True, timeout=10).returncode:   # on a disk of another computer nobody here can see who works there
                return False
            work = [x[9:] for x in self.call(root, 'worktree', 'list', '--porcelain', '-z').split('\0') if x.startswith('worktree ') and os.path.isdir(x[9:])]   # several folders can share one repository
            with tempfile.NamedTemporaryFile() as mine:
                if any(not os.path.samefile(path, mine.name) for _, _, path in look('--', lock, mine.name)):
                    return False
            return not any(name.startswith('git') and inside(path, kept + work) for _, name, path in look('-d', 'cwd'))
        except (OSError, ValueError, subprocess.SubprocessError, Problem):
            return False

    @staticmethod
    def halt(p):
        """Ends a step of Git with all its helpers. Asked politely first: then Git takes its own locks away. True once nobody of them is left."""
        for sign, wait in ((signal.SIGTERM, 10), (signal.SIGKILL, 5)):
            try:
                os.killpg(p.pid, sign)
                end = time.time() + wait
                while time.time() < end:
                    p.poll()
                    os.killpg(p.pid, 0)
                    time.sleep(.05)
            except (ProcessLookupError, PermissionError):   # macOS says the second for a group in which nobody is alive
                return True
        return False

    def call(self, root, *args, text=None, ok=(0,), timeout=30, calm=True):
        if not self.ready():
            raise Problem('Git needs Apple’s free command line tools, and they are not on this Mac yet.')
        env = {**os.environ, 'GIT_ALLOW_PROTOCOL': 'https:ssh', 'GIT_TERMINAL_PROMPT': '0', 'GIT_EDITOR': 'true', 'GIT_OPTIONAL_LOCKS': '0' if args[0] in ('status', 'diff', 'log', 'for-each-ref') else '1', 'LC_ALL': 'en_US.UTF-8'}
        given, moves = None if text is None else text.encode(), '--progress' in args
        try: go = FLIGHT.out('D13', to='' if moves else None)
        except FLIGHT.Grounded as e:
            if moves: raise Problem(str(e))
            go = None; env.update(GIT_ALLOW_PROTOCOL='none', GIT_NO_LAZY_FETCH='1')   # work on this Mac goes on; a file that a partial clone has left on the server is not fetched
        with go or contextlib.nullcontext(), tempfile.TemporaryFile() as err:   # not a pipe: a step that tells how far it is must not break when DENBOX AI is closed meanwhile
            p = subprocess.Popen([self.PROGRAM, '-C', str(root), *(self.CALM if calm else self.CALM[:4]), *args], stdin=subprocess.DEVNULL if text is None else subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, env=env, start_new_session=True, umask=own_mask())
            began = last = time.monotonic()
            heard = 0
            if go and moves: go.ends(lambda: self.halt(p))   # anything else on this Mac may finish
            try:
                while True:
                    try:
                        out = p.communicate(given, timeout=1 if moves else timeout)[0]
                        break
                    except subprocess.TimeoutExpired:
                        given, now, size = None, time.monotonic(), os.fstat(err.fileno()).st_size
                        if size > heard:
                            last, heard = now, size
                        if not moves or now - last > timeout or now - began > self.LAST or size > self.MUCH:
                            raise
            except BaseException as e:
                gone = self.halt(p)
                for pipe in (p.stdin, p.stdout):
                    if pipe:
                        pipe.close()
                if not isinstance(e, subprocess.TimeoutExpired):
                    raise
                if not gone:
                    raise Problem('Git took too long and cannot be stopped. Restart this Mac before you go on in this folder.')
                if moves and now - last <= timeout:
                    raise Problem('This came to no end, so Git was stopped. Try again. If it happens again, ask the people who run the other side.')
                raise Problem('Nothing moved any more between this Mac and the other side, so Git was stopped. Check the connection, then try again.' if moves else 'Git took too long and was stopped.' + ' Look at the list of changes, then try again.' * (timeout == self.LONG))
            err.seek(max(0, os.fstat(err.fileno()).st_size - self.TAIL))
            said = err.read()
        if go and go.cut and moves and p.returncode:
            raise Problem(str(FLIGHT.Grounded('D13')))
        if p.returncode not in ok:
            # Of a line that was written over again and again, only the last version. All this may come from the other side: whatever it is, reading it must be quick
            said = '\n'.join(x.removesuffix('\r').rsplit('\r', 1)[-1] for x in (said or out[-self.TAIL:]).decode('utf-8', 'replace').split('\n')).strip()
            lock = re.search(r"Unable to create '(/.{1,1100}?\.lock)': File exists", said)
            if lock:
                raise Locked(lock[1])
            said = '\n'.join(x for x in said.split('\n') if not moves or not re.match(r'(remote: )?(Enumerating|Counting|Compressing|Writing|Receiving|Resolving|Unpacking|Updating) [\w ]+: |Delta compression using|Total \d+ \(', x))
            if moves and ONLINE['told'](said) == ONLINE['AGAIN']: raise Problem(ONLINE['AGAIN'])
            raise Problem('Git: ' + re.sub(r'(://)[^/@\s]+@', r'\1', said)[-600:])  # never show a password kept in a remote address
        return out.decode('utf-8', 'replace')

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
        if not self.ready():
            return dict(trusted=True, tools=False)
        if not self.repository():
            return dict(trusted=True, repo=False)
        prefix = self.git(root, 'rev-parse', '--show-prefix').rstrip('\n')
        out = dict(trusted=True, repo=True, prefix=prefix, branch='', upstream='', ahead=0, behind=0, staged=[], changed=[], conflicts=[], inner=[])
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
                if line[0] == '2':
                    next(items)
                if fields[1][1] != '.':
                    out['changed'].append([fields[-1], fields[1][1], None])
            elif line.startswith('? '):
                out['inner' if line.endswith('/') else 'changed'].append(line[2:-1] if line.endswith('/') else [line[2:], '?', None])
        # A commit takes everything that is staged, so this list goes beyond the opened folder. What lies outside comes first: a long list must not hide it.
        items = iter(self.git(root, 'diff', '--cached', '--name-status', '-z', '-M', '--no-relative', '--no-ext-diff', '--no-textconv', '--ignore-submodules=dirty').split('\0')[:-1])
        for kind in items:
            old = next(items) if kind[0] in 'RC' else None
            out['conflicts' if kind == 'U' else 'staged'].append([next(items), kind[0], old])
        out['staged'].sort(key=lambda x: x[0].startswith(prefix))
        out['inner'] = sorted({*out['inner'], *self.apart(root)})
        out['changed'] = [x for x in out['changed'] if x[0] not in out['inner']]
        out['who'] = self.who(root)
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
        self.spec(paths)
        if self.trusted:
            self.inner(root, paths)   # also those that are new
            mine = [p for p in paths if p.rstrip('/') not in self.status(root)['inner']]   # Git would add a project of its own as a pointer, without its files
            if not mine:
                raise Problem(self.OWN % P(paths[0]).name)
            paths = mine
        self.git(root, 'add', '-A', *self.spec(paths))

    def unstage(self, root, paths):
        born = self.git(root, 'rev-parse', '--verify', '-q', 'HEAD', ok=(0, 1))
        self.git(root, *(['reset', '-q'] if born else ['rm', '-r', '-q', '-f', '--cached']), *self.spec(paths), ok=(0, 1) if born else (0,))

    OWN = '“%s” is a project of its own, with its own history, so it is not part of this one. Open that folder to work with it.'

    def discard(self, root, path):
        """Puts the current file in the Trash and the last staged or committed version in its place. Nothing is moved before that version is there."""
        self.spec([path])
        top = P(self.git(root, 'rev-parse', '--show-toplevel').rstrip('\n'))
        p = self.place(root, os.path.relpath(top / path, root), follow=False, change=True)
        if os.path.lexists(p / '.git'):
            raise Problem(self.OWN % p.name)
        kind = next((k for q, k, _ in self.status(root)['changed'] if q == path), None)
        if not kind:
            raise Problem('That file has no unstaged changes.')
        if p.is_dir() and not p.is_symlink():
            raise Problem('A folder with that name is in its place now. Move the folder away first.')
        if kind in '?A':   # new: there is no earlier version
            return self.trash(p)
        with tempfile.TemporaryDirectory(dir=next(d for d in p.parents if d.is_dir()), prefix='.denbox-') as aside:
            self.git(top, 'checkout-index', '--prefix=%s/' % aside, '--', path)
            earlier = P(aside) / path
            if not os.path.lexists(earlier):
                raise Problem('Git has no earlier version of that file.')
            p.parent.mkdir(parents=True, exist_ok=True)
            if os.path.lexists(p):
                self.trash(p)
            os.rename(earlier, p)
        try:   # Git goes by the size it noted for the file, which may be another one where line endings are converted. Without the note it compares the contents
            mode, blob, _ = self.git(top, 'ls-files', '-s', *self.spec([path])).split(' ', 2)
            self.git(top, 'update-index', '--cacheinfo', ','.join((mode, blob, path)))
        except Problem:
            pass

    def who(self, root):
        """The name and address that a commit here carries. known: somebody chose them. If nobody did, Git takes the names of the Mac account and of the Mac."""
        said = [re.match('(.*) <(.*)> [0-9]', self.git(root, '-c', 'user.useConfigOnly=true', 'var', v, ok=(0, 128))) for v in ('GIT_AUTHOR_IDENT', 'GIT_COMMITTER_IDENT')]
        if all(said):
            return dict(name=said[0][1], email=said[0][2], known=True)
        return dict(name=self.call(root, 'config', '--get', 'user.name', ok=(0, 1)).strip(), email=self.call(root, 'config', '--get', 'user.email', ok=(0, 1)).strip(), known=False)

    def identify(self, root, name, email=''):
        """Keeps the name and address for the commits of this project, and only of this one."""
        name, email = str(name).strip(), str(email).strip()
        if not re.search(r'\w', name) or len(name) > 100 or re.search(r'[<>\x00-\x1f\x7f]', name):
            raise Problem('Write a name of up to 100 characters, without < and >.')
        if email and (len(email) > 200 or not re.fullmatch(r'[^\s<>@\x00-\x1f\x7f]+@[^\s<>@\x00-\x1f\x7f]+', email)):
            raise Problem('That is not an email address. You can also leave it empty.')
        self.git(root, 'config', '--local', 'user.name', name)
        self.git(root, 'config', '--local', 'user.email', email)
        return self.who(root)

    def commit(self, root, text):
        if not text.strip():
            raise Problem('Write a short commit message first.')
        if not self.who(root)['known']:
            raise Problem('Say first which name should stand in your commits. Everyone who gets a copy of this project can read it.')
        self.hook(root, 'pre-commit', 'prepare-commit-msg', 'commit-msg')
        self.git(root, 'commit', '-F', '-', text=text.strip() + '\n')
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
        return dict(said=self.git(root, 'pull', '--ff-only', '--progress').strip()[-300:].rstrip('.') + self.later(root, 'post-merge', 'post-index-change', 'reference-transaction'))

    def push(self, root, remote):
        head = self.git(root, 'symbolic-ref', 'HEAD').rstrip('\n')   # every name goes to Git in full or behind "--": it comes from the folder and could look like an option
        if not head.startswith('refs/heads/'):
            raise Problem('Switch to a branch first.')
        if remote not in [r[0] for r in self.remotes(root)['remotes']]:
            raise Problem('That remote is not set up.')
        self.hook(root, 'pre-push')
        self.far(self.git(root, 'remote', 'get-url', '--push', '--all', '--', remote))
        self.git(root, 'push', '--progress', '--no-follow-tags', '-u', '--', remote, head + ':' + head)   # both ends, or a rule of the folder names the other one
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
    GIT = {'tools', 'identify', 'status', 'diff', 'stage', 'unstage', 'discard', 'commit', 'log', 'show', 'branches', 'switch', 'init', 'remotes', 'pull', 'push'}

    def handle(self, x):
        op, number, args = x.get('op'), x.get('id'), x.get('args') or {}
        if op in ('keys', 'ack', 'size', 'endterm'):
            t = self.terms.get(x.get('term'))
            if t and op == 'keys':
                t.keys.put(str(x['data']).encode('utf-8', 'replace'))
            elif t and op == 'ack':
                t.ack(int(x['n']))
            elif t and op == 'size':
                t.fit(x['cols'], x['rows'])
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
            lock = self.locks.setdefault(str(self.repository() or root), threading.Lock())   # one step at a time in a repository; a long push does not hold up another project
            def work(**a):
                with lock:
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
