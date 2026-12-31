"""Back up and restore the owner's data: chats, notes and settings, files made in chats, files waiting in the message box,
the owner's own skills, legal cases, knowledge documents.

A backup is one .zip file. Its manifest.json lists every file with its size and SHA-256, and the counts of chats and
messages. AI models are not included (they are large and can be downloaded again); passwords and tokens stay in the
macOS Keychain and are never written to a backup.

Restoring never deletes anything. A chosen backup is checked completely and unpacked into restore-pending/. Only after the owner confirms, at the next
start, before the chat database is opened, the data in use is moved to Backups/before-restore-<time>/ and the backup's
files take its place. The plan of that exchange is written down first, so a start after a crash or power cut finishes it.
Opening the restored history afterwards runs the normal upgrade, so older backups work.
The parts of its databases are compared with the app's own (own.py), and everything that a person switches on is off afterwards.
All paths are relative to the app's data folder (the working directory)."""
import contextlib, datetime, errno, hashlib, json, os, pathlib, re, runpy, shutil, sqlite3, stat, struct, time, types, zipfile, zlib
own = types.SimpleNamespace(**runpy.run_path(str(pathlib.Path(__file__).with_name('own.py'))))

FORMAT = 1
FULL = 2                                           # the format of a backup that also has EXTRA folders: 0.16.0 refuses it instead of dropping them
NAMED = 3                                          # the format of a backup with a file that ends like one of SIDE and is none: earlier versions refuse such a name, and this makes them say that a newer version made the backup
FILES = ('history.db', 'session.json')            # single files at the top of the data folder
EXTRA = ('drafts', 'skills')                       # only exchanged when the backup has them: older backups do not say anything about them
DIRS = ('artifacts', 'cases', 'knowledge') + EXTRA  # folders copied whole
RECORDS = ('agent-journal', 'checkpoints')         # belong to the tasks in the history by their numbers: not in a backup, and set aside with the history that a restore replaces
DATABASES = ('history.db', 'cases/cases.db', 'knowledge/knowledge.db')   # copied with SQLite's backup, never as raw files
SIDE = ('-wal', '-shm', '-journal')                # SQLite side files: never copied, moved along with their database
PENDING = pathlib.Path('restore-pending')
DONE = pathlib.Path('restore-done')                # a restore that is finished and only has to be cleared away
KEPT = pathlib.Path('Backups')
BROKEN = (zipfile.BadZipFile, zlib.error, struct.error, EOFError, NotImplementedError, RuntimeError, ValueError)   # what a damaged .zip can raise
QUIET = '.switched-off-0.17'                      # in a folder below KEPT: after that restore, everything that a person switches on was off, as this version knows it
EARLIER = '.switched-off'                         # the same from 0.16.4, which did not know skills, waiting questions and kept versions of plugins: looked at once more
STORED = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.heic', '.mp4', '.mov', '.m4a', '.mp3', '.zip', '.gz', '.pdf', '.docx', '.xlsx', '.pptx'}
PART = re.compile(r'^[^/\\\x00]+$')


class BackupError(Exception):
    """A message for the owner: what is wrong and that nothing was changed."""


def _sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''): h.update(block)
    return h.hexdigest()


def _side(name):
    """Whether this is a side file of one of the databases. Any other file may end like that."""
    return any(name.lower() == d + s for d in DATABASES for s in SIDE)


def _safe_name(name):
    """A member name a backup may contain: relative, no '..', inside the known files and folders."""
    parts = name.split('/')
    if not name or name.startswith('/') or any(p in ('', '.', '..') or not PART.match(p) for p in parts): return False
    if name in FILES: return True
    return len(parts) > 1 and parts[0] in DIRS and not _side(name)


def _left(name):
    """A file in a Git folder. The app makes none. One that somebody put among the files stays out of a backup and is not restored."""
    return any(own.git(p) for p in name.split('/'))


def _settle(folder):
    """Looks at the unpacked databases before anything of the app opens them, and switches off what must not come back switched on."""
    for name in DATABASES:
        if not os.path.lexists(folder / name): continue
        try:
            c = sqlite3.connect(folder / name)
            try:
                odd = own.foreign(c, DATABASES.index(name))
                if odd: raise BackupError('This backup was not restored, because parts of it have a form that this version of DENBOX AI does not know (%s). Nothing was changed. '
                                          'If a newer version made it, update DENBOX AI and try again. If you made it yourself and its chats are still in the app, make a new backup now: that one can be restored. '
                                          'If they are only in this file, keep it, and report the names in brackets on the project page, so that a later version can read it; until then, the files of your chats are in its folder “artifacts”. '
                                          'If it is not your own, do not use it.' % _names(r[2] for r in odd))
                own.quiet(c, DATABASES.index(name), strict=True)
                if name == 'history.db': own.textual(c)
            finally:
                c.close()
        except (sqlite3.Error, UnicodeDecodeError) as e:
            raise BackupError('%s in this backup cannot be read (%s). Nothing was changed.' % ('The chat database' if name == 'history.db' else 'A database', str(e)[:80]))


@contextlib.contextmanager
def _open(path):
    """The database, or None if it cannot be read. One that is not there is empty."""
    c = sqlite3.connect(path if os.path.lexists(path) else ':memory:'); c.text_factory = lambda b: b.decode('utf-8', 'replace')
    try:
        try: c.execute('select count(*) from sqlite_master').fetchone()
        except (sqlite3.DatabaseError, UnicodeDecodeError): yield None
        else: yield c
    finally: c.close()


def _room():
    """Whether the disk still takes a megabyte. The free space that macOS reports for a full disk is not zero."""
    p = pathlib.Path('.room-check')
    try:
        with open(p, 'wb') as f: f.write(bytes(1 << 20)); f.flush(); os.fsync(f.fileno())
        return True
    except OSError: return False
    finally:
        with contextlib.suppress(OSError): p.unlink()


def _hurt(e):
    """Whether an error says that a database cannot be read, and not that another program holds it or that the disk is full."""
    if not isinstance(e, sqlite3.Error): return isinstance(e, UnicodeDecodeError)
    code = getattr(e, 'sqlite_errorcode', 11 if type(e) is sqlite3.DatabaseError else 0) & 255
    return code in (11, 26) or code in (10, 14) and _room()


def _whole(copy):
    """Raises an error if a restore would refuse this database as damaged."""
    c = sqlite3.connect(copy)
    try:
        ok = c.execute('pragma quick_check').fetchone()[0]
        if ok != 'ok': raise sqlite3.DatabaseError(ok[:80])
    finally: c.close()


def _rows(db, table, columns, after=-2 ** 62):
    """Every row that can still be read, with its number. A part that cannot is stepped over, and then read from its other end."""
    low, step, gaps, ask = after, 0, [], 'select rowid,%s from %s where rowid>? and rowid<? order by rowid ' % (','.join(columns), table)
    while step < 2 ** 40:
        try:
            for row in db.execute(ask, (after, 2 ** 62)):
                if step: gaps.append((low, row[0])); step = 0
                low = after = row[0]; yield row
            break
        except sqlite3.Error as e:
            if not _hurt(e): raise
            step = step * 2 or 1; after = max(low, 0) + step
    if step: gaps.append((low, 2 ** 62))
    for gap in gaps:
        try: yield from db.execute(ask + 'desc', gap)
        except sqlite3.Error as e:
            if not _hurt(e): raise


NAMELESS = 'Chat without its name'


def _rescue(old, path):
    """A new history with every row of the damaged one that can still be read. Nobody knows what the lost row of a chat said about it, so its messages stay on this Mac."""
    was, old.text_factory = old.text_factory, lambda b: b.decode('utf-8', 'replace')
    pathlib.Path(path).unlink(missing_ok=True); new = sqlite3.connect(path)
    try:
        for (kind, label), (first, more) in own.PARTS[0].items():
            have = {c[1].lower() for c in old.execute('pragma table_info(%s)' % label)} if kind == 'table' and label != 'sqlite_sequence' else ()
            if not have: continue
            new.execute(first[:-1] + ''.join(', ' + c for c in more if c.split()[0].lower() in have or (label, c.split()[0]) == ('rooms', 'local')) + ')')
            both = [c[1] for c in new.execute('pragma table_info(%s)' % label) if c[1].lower() in have]
            for row in _rows(old, label, both): new.execute('insert or ignore into %s(%s) values(%s)' % (label, ','.join(both), ','.join('?' * len(both))), row[1:])
        has = lambda t: {c[1] for c in new.execute('pragma table_info(%s)' % t)}
        if 'room' in has('turns') and has('rooms'): new.execute("insert into rooms(id,title,local) select distinct room,?,'lost' from turns where room is not null and room not in (select id from rooms)", (NAMELESS,))
        if 'local' in has('rooms'): runpy.run_path(str(pathlib.Path(__file__).with_name('rescue.py')))['projects'](new)
        if has('rooms'): new.execute("update rooms set local=trim('mended '||coalesce(local,'')) where coalesce(local,'') not like 'mended%'")   # a text can stand in the wrong message, or be back after it was deleted: the owner looks first (Store.allow)
        if 'chat' in has('agent_runs') and {'kind', 'stats'} <= has('turns'):   # a task whose message is lost is no longer erased with it
            named = [(own.read(s, dict).get('run'),) for s, in new.execute("select stats from turns where kind='agent'")]
            new.execute('create temp table named(run)'); new.executemany('insert into named values(?)', [n for n in named if type(n[0]) is int]); new.execute('update agent_runs set chat=0 where chat=1 and id not in (select run from named)')
        new.commit()
    finally: new.close(); old.text_factory = was


def copy_history(live, path, rescue=True):
    """A consistent copy of the open history. True if it is damaged, and the copy holds only what could be read. Reading a large one row by row takes long:
    without `rescue` there is no copy then, and make() does that in its own thread."""
    try: _copy_db(None, path, live); return False
    except sqlite3.Error as e:
        if not _hurt(e): raise
    if rescue: _rescue(live, path)
    return True


def _temporary(copy, since=None):
    """A temporary chat is in no backup. Takes every one out of this copy of the history, with everything in its tables that came from one, and returns a function
    that says whether a file has to stay out, too. since: when the copy was made. A file that came later and that no message in the copy names may be from such a chat."""
    c = sqlite3.connect(copy); c.text_factory = lambda b: b.decode('utf-8', 'replace'); has = lambda t: {r[1] for r in c.execute('pragma table_info(%s)' % t)}
    try:
        if 'temp' not in has('rooms') or 'room' not in has('turns'): return lambda name, path: False
        away = 'in (select id from rooms where temp=1)'; also = 'attached' in has('turns')
        def files(which):
            out = set()
            for f, a in c.execute('select files,%s from turns where room %s' % ('attached' if also else "''", which)): out |= {'artifacts/' + n for n in [*own.read(f, list), *(x.get('file') for x in own.read(a, list) if isinstance(x, dict))] if isinstance(n, str)}
            for card, in c.execute('select card from staged where room ' + which) if has('staged') else (): out.add('drafts/' + pathlib.Path(str(own.read(card, dict).get('file') or '-')).name)
            return out
        runs = lambda which: {v for s, in c.execute("select stats from turns where kind='agent' and room " + which) if type(v := own.read(s, dict).get('run')) is int} if {'kind', 'stats'} <= has('turns') else set()
        rest = 'is null or room not ' + away; kept = files(rest); gone = files(away) - kept; tasks = runs(away) - runs('is not null and room not ' + away)
        begins = tuple(['artifacts/Harbor-%d.' % i for i, in c.execute('select id from turns where room ' + away)] + [n.rsplit('.', 1)[0] for n in gone if n.startswith('drafts/m')])   # also files that no message names, such as half an answer
        c.execute('pragma secure_delete=on')
        if has('agent_runs'): c.executemany('delete from agent_runs where id=?', [(i,) for i in tasks])
        if has('staged'): c.execute('delete from staged where room ' + away)
        if has('feedback'): c.execute('delete from feedback where turn in (select id from turns where room %s)' % away)
        if has('schedules'): c.execute('update schedules set room=0 where room ' + away)
        if 'room' in has('scenes'):   # scene_store.py refuses one there, but a history can come from anywhere
            for t in ('scene_revisions', 'scene_assets'):
                if 'scene' in has(t): c.execute('delete from %s where scene in (select id from scenes where room %s)' % (t, away))
            c.execute('delete from scenes where room ' + away)
        if 'parent' in has('rooms'): c.execute('update rooms set parent=null where parent ' + away)
        c.execute('delete from turns where room ' + away); c.execute('delete from rooms where temp=1'); c.commit()
        def out(name, path):
            if name in kept: return False
            if name in gone or name.startswith(begins): return True
            with contextlib.suppress(OSError): return bool(since) and name.startswith(('artifacts/', 'drafts/')) and path.stat().st_mtime > since
            return False
        return out
    finally: c.close()


def _own(copy, which):
    """A backup holds the databases as the app makes them, so that every backup can be restored, whatever the data in use has gone through.
    Returns the names of the tables and columns that the app does not know, which are not in it."""
    c = sqlite3.connect(copy); c.text_factory = lambda b: b.decode('utf-8', 'replace')
    shape = lambda: {t.lower(): {r[1].lower() for r in c.execute('pragma table_info("%s")' % t.replace('"', '""'))} for t, in c.execute("select name from sqlite_master where type='table'").fetchall()}
    try:
        c.execute('reindex'); was = now = shape()
        if own.foreign(c, which): own.clean(c, which, copy=True); now = shape()
        left = [r[2] for r in own.foreign(c, which)]
    except (sqlite3.Error, UnicodeDecodeError) as e:
        if _hurt(e) or 'full' in str(e): raise
        left = str(e)[:80]
    finally: c.close()
    if left: raise BackupError('The backup could not be made: a part of the data has a form that DENBOX AI does not know (%s). Your data was not changed.' % (left if isinstance(left, str) else _names(left)))
    return [t for t in was if t not in now] + [t + '.' + n for t in now for n in was.get(t, set()) - now[t]]


def _names(names):
    return ', '.join(sorted({re.sub(r'[^\w.]', '?', str(n), flags=re.A)[:40] for n in names})[:4])


def _counts(db_path):
    """Checks a history database and counts its chats and messages."""
    try:
        c = sqlite3.connect(pathlib.Path(db_path).resolve().as_uri() + '?mode=ro&immutable=1', uri=True)
        try:
            ok = c.execute('pragma quick_check').fetchone()[0]
            if ok != 'ok': raise BackupError('The chat database in this backup is damaged (%s). Nothing was changed.' % ok[:80])
            return dict(chats=c.execute('select count(*) from rooms').fetchone()[0], messages=c.execute('select count(*) from turns').fetchone()[0])
        finally:
            c.close()
    except (sqlite3.Error, UnicodeDecodeError) as e:
        raise BackupError('The chat database in this backup cannot be read (%s). Nothing was changed.' % str(e)[:80])


def _undo_cut_write(path):
    """A write that was cut short by Stop or a forced quit leaves its journal behind, and a database that is opened for reading only cannot undo it. One read with the
    usual rights does. A database that another part of the app holds is left to it."""
    if not os.path.lexists(path + '-journal'): return
    with contextlib.suppress(sqlite3.OperationalError), contextlib.closing(sqlite3.connect(path)) as c: c.execute('select count(*) from sqlite_master').fetchone()


def _copy_db(src, dst, live=None):
    """A consistent copy of a database that may be in use."""
    s = live or sqlite3.connect(pathlib.Path(src).resolve().as_uri() + '?mode=ro', uri=True)
    d = sqlite3.connect(dst)
    try:
        s.backup(d)
    finally:
        d.close()
        if live is None: s.close()


def contents(left=None, unread=None):
    """The files a backup takes from the data folder: (name in the backup, path on disk). Links are never followed. left: a list that gets the Git folders left out; unread: one
    for the folders that cannot be read."""
    out = []
    for f in FILES:
        p = pathlib.Path(f)
        if p.is_file() and not p.is_symlink(): out.append((f, p))
    for d in DIRS:
        root = pathlib.Path(d)
        if not root.is_dir() or root.is_symlink(): continue
        for folder, subdirs, files in os.walk(root, onerror=lambda e: unread is not None and unread.append(pathlib.Path(e.filename).as_posix())):
            subdirs[:] = sorted(s for s in subdirs if not (pathlib.Path(folder) / s).is_symlink())
            if left is not None: left += [pathlib.Path(folder) / n for n in (*subdirs, *files) if own.git(n)]
            subdirs[:] = [s for s in subdirs if not own.git(s)]
            for f in sorted(files):
                p = pathlib.Path(folder) / f
                name = p.as_posix()
                if p.is_symlink() or not p.is_file() or _side(name) or _left(name): continue
                if not _safe_name(name):                  # such as one with a backslash, which other systems take for a folder
                    if unread is not None: unread.append(name)
                    continue
                out.append((name, p))
    return out


# What the owner reads about a part that is not in a backup, when it is made and before it is restored. The list of a backup holds only the words on the left.
LOST = dict(history='The chat history was damaged. All that could still be read is in the backup, but some messages can be missing.',
            nameless='Some chats have lost their name. They are in it as “%s” and stay on this Mac. A temporary chat may be among them.' % NAMELESS,
            cases='The legal cases are not in it, because their database could not be read. Their documents are in it, in the folder “cases/aside” after a restore.',
            knowledge='The list of your documents in Knowledge is not in it, because its database could not be read. The documents themselves are in it. After a restore they are in the folder “knowledge/aside”. Add them again from there.',
            files='Some files could not be read and are not in it.')


def told(parts): return ' '.join(v for k, v in LOST.items() if isinstance(parts, list) and k in parts)


class _Unread(OSError): pass


def _block(f):
    try: return f.read(1 << 20)
    except OSError as e: raise _Unread(e.errno, e.strerror)


def _plain(name): return re.sub(r'[\x00-\x1f\x7f]', '?', name)[-60:]


def make(dest, version, history=None, progress=None, since=None):
    """Writes a backup to dest (a .zip path). `history(path)` writes a consistent copy of the open chat database there;
    without it the file is copied with SQLite's backup; it returns True if the history is damaged and only the readable part is in the copy.
    A damaged part never stands in the way of the rest. What is not in the backup stands in its list and in `without` of the result, in words for the owner. since: see _temporary."""
    dest = pathlib.Path(dest)
    work = pathlib.Path('.backup-work')
    partial = dest.with_name(dest.name + '.partial')
    try:
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir()
        (work / 'partial').write_text(partial.name)
        left, odd, unread, without = [], [], [], []; items = contents(left, unread)
        snap = {}
        for which, name in enumerate(DATABASES):
            if not any(n == name for n, _ in items): continue
            copy = work / name.replace('/', '__')
            if which:
                try:
                    if which == 1: _undo_cut_write(name)
                    _copy_db(name, copy); new = _own(copy, which); _whole(copy)
                except (BackupError, sqlite3.Error, UnicodeDecodeError) as e:
                    if not isinstance(e, BackupError) and not _hurt(e): raise
                    items = [i for i in items if i[0] != name]; without.append(name.split('/')[0]); continue
            else:
                if history: hurt = history(str(copy)) is True
                else:
                    with contextlib.closing(sqlite3.connect(pathlib.Path(name).resolve().as_uri() + '?mode=ro', uri=True)) as c: hurt = copy_history(c, copy)
                try: out = _temporary(copy, since); new = _own(copy, 0); _whole(copy)
                except (sqlite3.Error, UnicodeDecodeError) as e:
                    if not _hurt(e): raise
                    with contextlib.closing(sqlite3.connect(copy)) as c: _rescue(c, work / 'rescued')
                    os.replace(work / 'rescued', copy); hurt = True; out = _temporary(copy, since); new = _own(copy, 0)
                items = [i for i in items if not out(*i)]
                if hurt:
                    without.append('history')
                    with contextlib.closing(sqlite3.connect(copy)) as c: without += ['nameless'] * c.execute('select exists(select 1 from rooms where title=?)', (NAMELESS,)).fetchone()[0]
            snap[name] = copy; odd += new
        if 'history.db' not in snap: raise BackupError('There is no chat history to back up yet.')
        summary = dict(format=NAMED if any(n.lower().endswith(SIDE) for n, _ in items) else FULL if any(n.split('/')[0] in EXTRA for n, _ in items) else FORMAT, app='DENBOX AI', version=version, created=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), **_counts(snap['history.db']))
        files = []
        with zipfile.ZipFile(partial, 'w', allowZip64=True) as z:
            for i, (name, path) in enumerate(items):
                src = snap.get(name, path)
                method = zipfile.ZIP_STORED if path.suffix.lower() in STORED else zipfile.ZIP_DEFLATED
                # Counted and hashed while it is copied: the file may change right after, and the list must fit the copy.
                h, n = hashlib.sha256(), 0
                try: f = open(src, 'rb')
                except OSError as e:
                    if name in snap: raise
                    if not isinstance(e, FileNotFoundError): unread.append(name)   # else deleted by the owner since the folders were listed
                    continue
                with f:
                    info = zipfile.ZipInfo.from_file(src, name, strict_timestamps=False)
                    info.compress_type = method
                    try:
                        with z.open(info, 'w', force_zip64=info.file_size > 1 << 30) as out:
                            while block := _block(f): h.update(block); n += len(block); out.write(block)
                    except _Unread:                       # half of it is in the archive: taken out again
                        if name in snap: raise
                        z.filelist.remove(info); del z.NameToInfo[name]; z.start_dir = info.header_offset; z.fp.seek(z.start_dir); z.fp.truncate()
                        unread.append(name); continue
                files.append(dict(name=name, size=n, sha256=h.hexdigest()))
                if progress and i % 50 == 0: progress(i, len(items))
            if unread: without.append('files')
            summary.update(files=files, bytes=sum(f['size'] for f in files), **(dict(without=without) if without else {}))
            z.writestr('manifest.json', json.dumps(summary, indent=1))
        os.replace(partial, dest)
        names = ' These could not be read: %s%s.' % (', '.join(_plain(n) for n in unread[:3]), ' and %d more' % (len(unread) - 3) if len(unread) > 3 else '') if unread else ''
        return dict(summary, left=len(left), odd=_names(odd), without=told(without) + names + (' What is damaged stays in your data as it is. Keep your older backups.' if without else ''))
    except (OSError, sqlite3.Error, UnicodeDecodeError) as e:
        raise BackupError('The backup could not be written (%s). Check free space and that the folder is writable.' % (getattr(e, 'strerror', None) or e))
    finally:
        partial.unlink(missing_ok=True)
        shutil.rmtree(work, ignore_errors=True)


def unfinished():
    """At start: a backup that was being made when the app was ended by force. Its copies of the chats in the data folder are removed. Returns
    the name of the half file where the owner wanted the backup, or None. That one is only named: opening their folder now could make macOS ask."""
    work = pathlib.Path('.backup-work')
    try: name = (work / 'partial').read_text()
    except (OSError, ValueError): name = None
    shutil.rmtree(work, ignore_errors=True)
    try: pathlib.Path('.backup-history.db').unlink(missing_ok=True)
    except OSError: pass
    return name


def inspect(path):
    """Checks a backup without unpacking it and returns its summary. Raises BackupError with the reason."""
    try:
        z = zipfile.ZipFile(path)
    except (OSError, *BROKEN):
        raise BackupError('This is not a DENBOX AI backup (it is not a readable .zip file). Nothing was changed.')
    with z:
        try:
            info = z.getinfo('manifest.json')
            if info.file_size > 50_000_000: raise BackupError('The backup list is too large. Nothing was changed.')
            m = json.loads(z.read(info))
        except KeyError:
            raise BackupError('This .zip file is not a DENBOX AI backup (it has no backup list). Nothing was changed.')
        except (OSError, *BROKEN):   # OSError: a damaged archive can point to a place before its own beginning
            raise BackupError('The backup list cannot be read. Nothing was changed.')
        if not isinstance(m, dict) or m.get('app') != 'DENBOX AI' or not isinstance(m.get('files'), list):
            raise BackupError('This .zip file is not a DENBOX AI backup. Nothing was changed.')
        if m.get('format') not in (FORMAT, FULL, NAMED):
            raise BackupError('This backup was made by a newer version of DENBOX AI (format %s). Update the app first. Nothing was changed.' % m.get('format'))
        listed = {}
        for f in m['files']:
            if not (isinstance(f, dict) and isinstance(f.get('name'), str) and isinstance(f.get('size'), int) and re.fullmatch(r'[0-9a-f]{64}', str(f.get('sha256')))):
                raise BackupError('The backup list is damaged. Nothing was changed.')
            if not _safe_name(f['name']) or f['name'] in listed:
                raise BackupError('The backup contains a file name that is not allowed (%s). Nothing was changed.' % f['name'][:80])
            listed[f['name']] = f
        left = [n for n in listed if _left(n)]
        members = {}
        for i in z.infolist():
            if i.filename == 'manifest.json': continue
            if i.is_dir(): continue
            if stat.S_ISLNK(i.external_attr >> 16): raise BackupError('The backup contains a link, which is not allowed. Nothing was changed.')
            members[i.filename] = i
        if set(members) != set(listed):
            extra, missing = set(members) - set(listed), set(listed) - set(members)
            raise BackupError('The backup does not match its list (%s). Nothing was changed.' % ('extra: ' + sorted(extra)[0] if extra else 'missing: ' + sorted(missing)[0])[:120])
        for name, i in members.items():
            if i.file_size != listed[name]['size']: raise BackupError('A file in the backup has the wrong size (%s). Nothing was changed.' % name[:80])
        if 'history.db' not in listed: raise BackupError('The backup has no chat history. Nothing was changed.')
        total = sum(f['size'] for f in listed.values())
        free = shutil.disk_usage('.').free
        if total * 1.1 + 200_000_000 > free:
            raise BackupError('Not enough free disk space to restore this backup: it needs %.1f GB, %.1f GB are free. Nothing was changed.' % (total * 1.1 / 1e9, free / 1e9))
        return dict({k: m.get(k) for k in ('version', 'created', 'chats', 'messages')}, files=len(listed) - len(left), bytes=total, left=len(left), without=told(m.get('without')))


def stage(path):
    """Checks a backup and unpacks it into restore-pending/, ready for the next start. Returns its summary.
    On any problem the half-unpacked copy is removed and the data in use is untouched."""
    summary = inspect(path)
    incoming = PENDING.with_name(PENDING.name + '.incoming')
    shutil.rmtree(incoming, ignore_errors=True)
    try:
        with zipfile.ZipFile(path) as z:
            listed = {f['name']: f for f in json.loads(z.read('manifest.json'))['files']}
            for name, f in listed.items():
                if _left(name): continue
                out = incoming / name
                out.parent.mkdir(parents=True, exist_ok=True)
                h, n = hashlib.sha256(), 0
                with z.open(name) as src, open(out, 'xb') as dst:
                    for block in iter(lambda: src.read(1 << 20), b''):
                        n += len(block)
                        if n > f['size']: raise BackupError('A file in the backup is larger than its list says (%s). Nothing was changed.' % name[:80])
                        h.update(block); dst.write(block)
                # Originals are read-only, as they were; nothing of a backup is open to other users of this Mac.
                os.chmod(out, 0o400 if name.startswith(('cases/', 'knowledge/')) and '/originals/' in name else 0o600)
                with contextlib.suppress(OverflowError, ValueError, OSError): t = datetime.datetime(*z.getinfo(name).date_time).timestamp(); os.utime(out, (t, t))   # Files lists them by date
                if n != f['size'] or h.hexdigest() != f['sha256']:
                    raise BackupError('A file in the backup is damaged: its checksum does not match (%s). Nothing was changed.' % name[:80])
        for name, part in (('cases', ''), ('knowledge', 'originals')):   # documents without the database that lists them: where nothing takes them for its own
            if name + '/%s.db' % name not in listed and (incoming / name / part).is_dir():
                os.replace(incoming / name / part, incoming / 'aside'); (incoming / name).mkdir(exist_ok=True); os.replace(incoming / 'aside', _free(incoming / name / 'aside'))
        for folder, _, _ in os.walk(incoming): os.chmod(folder, 0o700)
        _settle(incoming)
        found = _counts(incoming / 'history.db')
        for name in DATABASES[1:]:
            if (incoming / name).exists():
                c = sqlite3.connect((incoming / name).resolve().as_uri() + '?mode=ro&immutable=1', uri=True)
                try:
                    if c.execute('pragma quick_check').fetchone()[0] != 'ok': raise BackupError('A database in this backup is damaged (%s). Nothing was changed.' % name)
                except (sqlite3.Error, UnicodeDecodeError):
                    raise BackupError('A database in this backup cannot be read (%s). Nothing was changed.' % name)
                finally:
                    c.close()
        summary.update(found)
        (incoming / 'checked.json').write_text(json.dumps(summary))
        _drop(PENDING)                                    # an earlier staged restore that was never applied
        os.replace(incoming, PENDING)
        return summary
    except BROKEN:
        raise BackupError('The backup file is damaged and cannot be unpacked. Nothing was changed.')
    except OSError as e:
        raise BackupError('The backup could not be unpacked (%s). Nothing was changed.' % (e.strerror or e))
    finally:
        shutil.rmtree(incoming, ignore_errors=True)


def _forget_removal():
    """A later choice ends the offer to set a removal again that was given up before (repairs.py, “Undo the last repair”)."""
    note = pathlib.Path('repair-undo.json')
    try:
        if json.loads(note.read_text())['what'] == 'removal': note.unlink()
    except (OSError, ValueError, KeyError, TypeError): pass


def confirm():
    """The owner agreed: the checked backup is applied at the next start. Until this, a crash or quit leaves it unused."""
    os.replace(PENDING / 'checked.json', PENDING / 'ready.json')
    cancel_removal()                                      # a restore and a removal never wait together
    _forget_removal()


def pending():
    """The summary of a confirmed restore waiting for the next start, or None. Without a history to put in place, or a
    written plan that says it already is, there is nothing to restore."""
    try: summary = json.loads((PENDING / 'ready.json').read_text())
    except (OSError, ValueError): return None
    return summary if (PENDING / 'history.db').exists() or _begun() else None


def _drop(folder):
    try: (folder / 'ready.json').unlink(missing_ok=True)   # first, so that a half-deleted backup never counts as confirmed
    except OSError: pass
    shutil.rmtree(folder, ignore_errors=True)


def discard():
    for folder in (PENDING, PENDING.with_name(PENDING.name + '.incoming'), DONE): _drop(folder)


def give_up():
    """The owner does not want the waiting restore any more. One step takes it away, so a failure leaves it waiting as it was."""
    _drop(DONE)
    os.replace(PENDING, DONE)
    discard()


def _in_use():
    return [n for n in [*FILES, *('history.db' + s for s in SIDE), *DIRS, *RECORDS] if os.path.lexists(n)]


def _free(path):
    """`path`, or the first such name with a number that is not taken."""
    n, out = 1, path
    while os.path.lexists(out): n += 1; out = path.with_name('%s (%d)' % (path.name, n))
    return out


def _begun():
    """Whether an earlier start was cut short on the way. Then part of the data has moved already. (step.json is what 0.16.4 writes.)"""
    return (PENDING / 'plan.json').exists() or (PENDING / 'step.json').exists()


def _plan():
    """What moves where. Written before the first move, and read again by a start that finds the exchange half done."""
    for name in ('plan.json', 'step.json'):               # step.json: 0.16.4 began, and this version goes on
        try: step = json.loads((PENDING / name).read_text()); step['kept'], step['place' if name == 'plan.json' else 'placing']
        except FileNotFoundError: step = None; continue
        except (ValueError, KeyError, TypeError):         # empty after a power cut: the folders say how far it came
            began = sorted(k for k in KEPT.glob('before-restore-*') if k.is_dir() and not (any((k / m).exists() for m in (QUIET, EARLIER)) and (PENDING / 'history.db').exists()))
            step = dict(kept=str(began[-1]), placing=not (PENDING / 'history.db').exists()) if began else None
        if step and 'place' in step: return step
        break
    place = [n for n in (*FILES, *DIRS) if (PENDING / n).exists()]
    if step:
        kept, had = pathlib.Path(step['kept']), [n for n in (*FILES, *('history.db' + s for s in SIDE), *DIRS, *RECORDS) if n not in EXTRA]
        move = [n for n in had if os.path.lexists(kept / n) or not step['placing'] and os.path.lexists(n)]
        if step['placing']: place = [n for n in (*FILES, *DIRS) if n in place or n in had and os.path.lexists(n)]
    else:
        kept = _free(KEPT / ('before-restore-' + datetime.datetime.now().strftime('%Y-%m-%d %H%M%S')))
        move = [n for n in _in_use() if n not in EXTRA or n in place]
    plan = dict(kept=str(kept), move=move, place=place, again=bool(step))   # again: what 0.16.4 looked at is looked at once more, by settle_earlier
    (PENDING / 'plan.tmp').write_text(json.dumps(plan))
    os.replace(PENDING / 'plan.tmp', PENDING / 'plan.json')
    (PENDING / 'step.json').unlink(missing_ok=True)
    return plan


def _passing(e):
    """Whether it was the disk or the system that could not do it just now, so that the backup itself is not to blame."""
    if isinstance(e, BackupError): e = e.__context__
    if isinstance(e, OSError): return e.errno in (errno.ENOSPC, errno.EDQUOT, errno.EIO, errno.EMFILE, errno.ENFILE)
    return isinstance(e, sqlite3.Error) and any(x in str(e) for x in ('database or disk is full', 'unable to open', 'disk I/O error'))


def apply_pending():
    """Runs at start-up, before any database is opened. Moves the data in use aside and puts the staged backup in its
    place. Every step can be repeated: ended at any point, the next start goes on where this one stopped.
    Returns None when nothing was waiting, else a dict with the summary and where the previous data is kept,
    or with 'error' when the swap could not be done (then everything is put back as it was)."""
    summary = pending()
    if summary is None:
        discard()                                         # checked but never confirmed, or finished: not applied
        return None
    half = _begun()
    try:                                                  # looked at again, because another version may have unpacked it
        for folder, subdirs, files in os.walk(PENDING, topdown=False):
            for n in subdirs + files:
                p = pathlib.Path(folder) / n
                if p.is_symlink() or own.git(n): (p.unlink if p.is_symlink() or p.is_file() else lambda p=p: shutil.rmtree(p))()
        f = PENDING / 'session.json'                      # the backup was made while the app was open. That is no crash. One in another form is of no use
        with contextlib.suppress(OSError, ValueError):    # whatever happens to it: it never stands in the way of a restore or of the start
            try: v = json.loads(f.read_text())
            except RecursionError: v = None
            if not isinstance(v, dict): f.unlink()
            elif v.get('clean') is False: f.write_text(json.dumps(dict(v, clean=True)))
        if not half:
            _settle(PENDING)
            with _open(PENDING / 'history.db') as c, _open('history.db') as mine: own.apart(c, mine)
    except (BackupError, OSError, sqlite3.Error, UnicodeDecodeError) as e:
        if half: return dict(error='The backup could not be put in place (%s). Nothing is lost: your data from before is in the folder Backups. Quit DENBOX AI and open it again: the restore then goes on.' % (getattr(e, 'strerror', None) or e))
        if _passing(e):
            why = getattr(e.__context__ if isinstance(e, BackupError) else e, 'strerror', None) or e.__context__ or e
            return dict(error='The backup could not be put in place now (%s). Nothing was changed, and it is still waiting. Free some space on this Mac, quit DENBOX AI and open it again.' % why)
        discard()
        return dict(error=str(e) if isinstance(e, BackupError) else 'The backup could not be put in place (%s). Nothing was changed.' % (getattr(e, 'strerror', None) or e))
    plan = dict(kept='', move=[], place=[])
    try:
        plan = _plan()
        kept = pathlib.Path(plan['kept'])
        kept.mkdir(parents=True, exist_ok=True)
        (kept / 'README.txt').write_text('Your DENBOX AI data as it was before restoring the backup made %s.\n'
                                         'To go back: quit DENBOX AI, move the restored files out of the data folder and move these back.\n' % summary.get('created', '?'))
        for n in plan['move']:                            # what is kept already was moved before; what lies here now is newer
            if os.path.lexists(n) and not os.path.lexists(kept / n): os.replace(n, kept / n)
        for n in plan['place']:
            if not os.path.lexists(PENDING / n): continue
            for old in (n, *(n + s for s in SIDE)):       # only after a failed exchange that could not be undone either
                if os.path.lexists(old): os.replace(old, _free(kept / old))
            os.replace(PENDING / n, n)
        if not plan.get('again'): (kept / QUIET).touch()
        os.replace(PENDING, DONE)                         # one step: from here on nothing is waiting
    except (OSError, ValueError) as e:
        return dict(error=_undo(plan, getattr(e, 'strerror', None) or e))
    _drop(DONE)
    return dict(summary, kept=str(kept))


def _undo(plan, why):
    """Puts everything back as it was after a move failed. Returns what to tell the owner."""
    kept = pathlib.Path(plan['kept'])
    try:
        for n in plan['place']:
            if os.path.lexists(n) and not os.path.lexists(PENDING / n): os.replace(n, PENDING / n)
        for n in plan['move']:
            if os.path.lexists(kept / n): os.replace(kept / n, n)
        (PENDING / 'plan.json').unlink(missing_ok=True)
    except OSError:
        return ('The backup could not be put in place (%s), and not all of your data could be moved back. Nothing is lost: the rest is in %s. '
                'Free some space, quit DENBOX AI and open it again: the restore then goes on.' % (why, kept))
    if plan['kept']:                                      # holds only the note by now; a folder with anything else in it stays
        try: [(kept / n).unlink(missing_ok=True) for n in (QUIET, 'README.txt')]; kept.rmdir()
        except OSError: pass
    return 'The backup could not be put in place (%s). Your data was left as it was; the backup is still waiting.' % why


def folders():
    """At start, after a removal or a restore: the folders that the launcher had made before, and that either of them can have taken away."""
    for n in ('artifacts', 'hf-local'):
        with contextlib.suppress(OSError):   # a full disk must not keep the app from opening
            if not os.path.lexists(n): os.mkdir(n, 0o700)


def settle_earlier():
    """Runs at start-up after apply_pending. A restore by an earlier version left switches of the backup on: they are switched off, once for each such
    restore. It is seen by the folder with the data from before. True if it was done now; a database for which it could not be done is tried again at the next start."""
    todo = [k for k in KEPT.glob('before-restore-*') if k.is_dir() and not k.is_symlink() and any(k.iterdir()) and not (k / QUIET).exists()] if KEPT.is_dir() else []
    did, held = False, []
    for which, name in enumerate(DATABASES if todo else ()):   # one that is damaged for good is tried at every start, and the others are left alone then
        part = '%s-%d' % (QUIET, which); ask = [k for k in todo if not (k / part).exists()]
        if not ask or not pathlib.Path(name).is_file(): continue
        try:
            c = sqlite3.connect(name)
            try:
                own.clean(c, which); own.quiet(c, which)
                for k in ask if which == 0 else ():
                    with _open(k / name) as before:
                        if before: own.apart(c, before)
            finally: c.close()
            did = True
        except sqlite3.Error as e:
            if 'not a database' not in str(e): held.append(which); continue   # one that is no database at all is set aside or named by the part of the app that opens it
        for k in ask:
            try: (k / part).touch()
            except OSError: pass
    for k in [] if held else todo:
        try: (k / QUIET).touch(); [f.unlink() for f in k.glob(QUIET + '-*')]
        except OSError: pass
    return did and 0 not in held                          # said when the history is done, which holds nearly all of them


# ---- Removing data from this Mac (DNA-34-R06): uninstalling the app is not the same as erasing data ----
# Dragging DENBOX AI to the Trash removes only the app; everything below stays in the data folder until the owner
# removes it here. Only these fixed names at the top of the data folder are ever touched, only when they are real
# files or folders (a link, such as an engine linked from elsewhere on this Mac, is never followed or moved), and
# only into the macOS Trash, from where they can be put back. Keychain items, the app and the safe-mode marker are
# never touched. The removal runs at the next start, before any database is opened.
REMOVE = pathlib.Path('remove-pending.json')
GROUPS = (
    ('chats', 'Chats, files, legal cases, knowledge, the Secure Folder, skills, plugins, connections, Model Lab and settings',
     ('history.db', 'history.db-wal', 'history.db-shm', 'history.db-journal', 'history.before-v2.db', 'session.json',
      'artifacts', 'drafts', 'imports', 'cases', 'knowledge', 'agent-journal', 'checkpoints', 'rest', 'secure', 'skills', 'plugins', 'tooldata', 'servers.json', 'lab',
      'repair-holding', 'repair-undo.json', 'repair-doing.json')),
    ('models', 'Downloaded AI models and the model cache', ('models', 'hf-local')),
    ('logs', 'Logs and diagnostic records',
     ('app.log', 'app.log.1', 'health.jsonl', 'resources.jsonl', 'speed.json')),
    ('backups', 'Data set aside by earlier restores', ('Backups',)),
)
_GROUP = {g: (label, names) for g, label, names in GROUPS}


def _size(path):
    """Bytes under a real file or folder, without following links."""
    if path.is_symlink():
        return 0
    if path.is_file():
        return path.stat().st_size
    total = 0
    for root, dirs, files in os.walk(path, followlinks=False):
        for f in files:
            p = pathlib.Path(root, f)
            if not p.is_symlink():
                try: total += p.stat().st_size
                except OSError: pass
    return total


def _kept(group):
    """What belongs to a group: its names, and with the chats every damaged history that was kept (store.py opened()). The time stands in the name of those."""
    return (*_GROUP[group][1], *(sorted(f.name for f in pathlib.Path('.').glob('history.damaged-*')) if group == 'chats' else ()), *((CHOICE,) if _choice_of() == group else ()))


CHOICE = 'active-model.json'                       # which model answers (ACTIVE in models.py)


def _choice_of():
    """The group that the record of the chosen model goes with: the connections if one of them answers, else the models. None if there is no record,
    or if it can name an engine or a model that is linked from elsewhere on this Mac: those are never removed, so the choice of them stays."""
    if not os.path.lexists(CHOICE): return None
    try: runtime = json.loads(pathlib.Path(CHOICE).read_text()).get('runtime')
    except (OSError, ValueError, AttributeError, RecursionError): runtime = None
    if runtime in ('cloud', 'ollama', 'lmstudio', 'none'): return 'chats'
    return None if runtime == 'omlx' or os.path.islink('models') else 'models'


SHADERS = 'com.denbox.ai.llama'                    # CACHE in llamacpp.py


def shaders():
    """The folder outside the data folder where macOS keeps the compiled Metal code of the GGUF engine, or None. Only a real folder with this one name."""
    try: p = pathlib.Path(os.confstr(65538)).resolve() / SHADERS   # _CS_DARWIN_USER_CACHE_DIR
    except (AttributeError, OSError, TypeError, ValueError): return None
    return p if p.is_dir() and not p.is_symlink() else None


def sweep(removed, cache, trash):
    """After apply_removal(): with the models goes what the GGUF engine compiled for them. Changes and returns what apply_removal() said."""
    if cache and _GROUP['models'][0] in (removed or {}).get('groups', ()):
        size = _size(cache)
        try: trash(cache); removed['moved'].append(cache.name); removed['bytes'] += size
        except Exception: removed['failed'].append(cache.name)
    return removed


def removable(cache=None):
    """What each group holds now: real items only, with their size. Links are listed apart, as never touched. cache: from shaders(), counted with the models."""
    out = []
    for g, label, _ in GROUPS:
        names = _kept(g); real = [n for n in names if os.path.lexists(n) and not pathlib.Path(n).is_symlink()]
        linked = [n for n in names if pathlib.Path(n).is_symlink()]
        out.append(dict(group=g, label=label, items=real, linked=linked,
                        bytes=sum(_size(pathlib.Path(n)) for n in real)))
        if g == 'models' and cache: out[-1]['items'].append(cache.name); out[-1]['bytes'] += _size(cache)
    return out


def schedule_removal(groups):
    """Records the owner's choice for the next start. Cancels a restore that was waiting, so the two never mix."""
    groups = list(dict.fromkeys(groups or []))
    if not groups or any(g not in _GROUP for g in groups):
        raise ValueError('Choose at least one kind of data to remove.')
    discard()
    tmp = REMOVE.with_suffix('.tmp')
    tmp.write_text(json.dumps(dict(format=FORMAT, groups=groups, at=time.time())))
    os.replace(tmp, REMOVE)
    _forget_removal()


def cancel_removal():
    REMOVE.unlink(missing_ok=True)
    REMOVE.with_suffix('.tmp').unlink(missing_ok=True)


def apply_removal(trash):
    """At start, before any database opens: moves the chosen groups' real items with `trash` (the macOS Trash).
    Returns None when nothing was waiting, else what was moved, what was left because it is a link, and what could not
    be moved. The request is used once: a failure is reported, not retried at every start."""
    if not os.path.lexists(REMOVE):
        return None
    try:
        if REMOVE.is_symlink():
            raise ValueError
        asked = json.loads(REMOVE.read_text())
        groups = asked['groups']
        if asked.get('format') != FORMAT or not isinstance(groups, list) or not groups or any(g not in _GROUP for g in groups):
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError):
        cancel_removal()
        return dict(error='The request to remove data was damaged, so nothing was removed.')
    moved, linked, failed, size = [], [], [], 0
    for g in groups:
        for n in _kept(g):
            p = pathlib.Path(n)
            if not os.path.lexists(p):
                continue
            if p.is_symlink():
                linked.append(n); continue
            b = _size(p)
            try:
                trash(p); moved.append(n); size += b
            except Exception:
                failed.append(n)
    cancel_removal()
    return dict(groups=[_GROUP[g][0] for g in groups], moved=moved, linked=linked, failed=failed, bytes=size)
