"""Back up and restore the owner's data: chats, notes and settings, files made in chats, legal cases, knowledge documents.

A backup is one .zip file. Its manifest.json lists every file with its size and SHA-256, and the counts of chats and
messages. AI models are not included (they are large and can be downloaded again); passwords and tokens stay in the
macOS Keychain and are never written to a backup.

Restoring never deletes anything. A chosen backup is checked completely and unpacked into restore-pending/. Only after the owner confirms, at the next
start, before the chat database is opened, the data in use is moved to Backups/before-restore-<time>/ and the backup's
files take its place. Opening the restored history afterwards runs the normal upgrade, so older backups work.
The parts of its databases are compared with the app's own (own.py), and everything that a person switches on is off afterwards.
All paths are relative to the app's data folder (the working directory)."""
import datetime, hashlib, json, os, pathlib, re, runpy, shutil, sqlite3, stat, time, types, zipfile
own = types.SimpleNamespace(**runpy.run_path('own.py'))

FORMAT = 1
FILES = ('history.db', 'session.json')            # single files at the top of the data folder
DIRS = ('artifacts', 'cases', 'knowledge')         # folders copied whole
DATABASES = ('history.db', 'cases/cases.db', 'knowledge/knowledge.db')   # copied with SQLite's backup, never as raw files
SIDE = ('-wal', '-shm', '-journal')                # SQLite side files: never copied, moved along with their database
PENDING = pathlib.Path('restore-pending')
KEPT = pathlib.Path('Backups')
STEP = PENDING / 'step.json'                      # how far putting a backup in place has come
QUIET = '.switched-off'                           # in a folder below KEPT: after that restore, everything that a person switches on was off
STORED = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.heic', '.mp4', '.mov', '.m4a', '.mp3', '.zip', '.gz', '.pdf', '.docx', '.xlsx', '.pptx'}
PART = re.compile(r'^[^/\\\x00]+$')


class BackupError(Exception):
    """A message for the owner: what is wrong and that nothing was changed."""


def _sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''): h.update(block)
    return h.hexdigest()


def _safe_name(name):
    """A member name a backup may contain: relative, no '..', inside the known files and folders."""
    parts = name.split('/')
    if not name or name.startswith('/') or any(p in ('', '.', '..') or not PART.match(p) for p in parts): return False
    if name in FILES: return True
    return len(parts) > 1 and parts[0] in DIRS and not name.lower().endswith(SIDE)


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
            finally:
                c.close()
        except sqlite3.Error as e:
            raise BackupError('%s in this backup cannot be read (%s). Nothing was changed.' % ('The chat database' if name == 'history.db' else 'A database', str(e)[:80]))


def _own(copy, which):
    """A backup holds the databases as the app makes them, so that every backup can be restored, whatever the data in use has gone through.
    Returns the names of the tables and columns that the app does not know, which are not in it."""
    c = sqlite3.connect(copy); c.text_factory = lambda b: b.decode('utf-8', 'replace')
    shape = lambda: {t.lower(): {r[1].lower() for r in c.execute('pragma table_info("%s")' % t.replace('"', '""'))} for t, in c.execute("select name from sqlite_master where type='table'").fetchall()}
    try:
        c.execute('reindex'); was = now = shape()
        if own.foreign(c, which): own.clean(c, which, copy=True); now = shape()
        left = [r[2] for r in own.foreign(c, which)]
    except sqlite3.Error as e: left = str(e)[:80]
    finally: c.close()
    if left: raise BackupError('The backup could not be made: a part of the data has a form that DENBOX AI does not know (%s). Your data was not changed.' % (left if isinstance(left, str) else _names(left)))
    return [t for t in was if t not in now] + [t + '.' + n for t in now for n in was.get(t, set()) - now[t]]


def _names(names):
    return ', '.join(sorted({re.sub(r'[^\w.]', '?', str(n), flags=re.A)[:40] for n in names})[:4])


def _counts(db_path):
    """Checks a history database and counts its chats and messages."""
    try:
        c = sqlite3.connect('file:%s?mode=ro' % pathlib.Path(db_path).resolve(), uri=True)
        try:
            ok = c.execute('pragma quick_check').fetchone()[0]
            if ok != 'ok': raise BackupError('The chat database in this backup is damaged (%s). Nothing was changed.' % ok[:80])
            return dict(chats=c.execute('select count(*) from rooms').fetchone()[0], messages=c.execute('select count(*) from turns').fetchone()[0])
        finally:
            c.close()
    except sqlite3.Error as e:
        raise BackupError('The chat database in this backup cannot be read (%s). Nothing was changed.' % str(e)[:80])


def _copy_db(src, dst, live=None):
    """A consistent copy of a database that may be in use."""
    s = live or sqlite3.connect('file:%s?mode=ro' % pathlib.Path(src).resolve(), uri=True)
    d = sqlite3.connect(dst)
    try:
        s.backup(d)
    finally:
        d.close()
        if live is None: s.close()


def contents(left=None):
    """The files a backup takes from the data folder: (name in the backup, path on disk). Links are never followed. left: a list that gets the Git folders left out."""
    out = []
    for f in FILES:
        p = pathlib.Path(f)
        if p.is_file() and not p.is_symlink(): out.append((f, p))
    for d in DIRS:
        root = pathlib.Path(d)
        if not root.is_dir() or root.is_symlink(): continue
        for folder, subdirs, files in os.walk(root):
            subdirs[:] = sorted(s for s in subdirs if not (pathlib.Path(folder) / s).is_symlink())
            if left is not None: left += [pathlib.Path(folder) / n for n in (*subdirs, *files) if own.git(n)]
            subdirs[:] = [s for s in subdirs if not own.git(s)]
            for f in sorted(files):
                p = pathlib.Path(folder) / f
                name = p.as_posix()
                if p.is_symlink() or not p.is_file() or name.endswith(SIDE) or not _safe_name(name) or _left(name): continue
                out.append((name, p))
    return out


def make(dest, version, history=None, progress=None):
    """Writes a backup to dest (a .zip path). `history(path)` writes a consistent copy of the open chat database there;
    without it the file is copied with SQLite's backup. Returns the summary stored in the manifest."""
    dest = pathlib.Path(dest)
    work = pathlib.Path('.backup-work')
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    partial = dest.with_name(dest.name + '.partial')
    try:
        left, odd = [], []; items = contents(left)
        snap = {}
        for name in DATABASES:
            if not any(n == name for n, _ in items): continue
            copy = work / name.replace('/', '__')
            if name == 'history.db' and history: history(str(copy))
            else: _copy_db(name, copy)
            snap[name] = copy; odd += _own(copy, DATABASES.index(name))
        if 'history.db' not in snap: raise BackupError('There is no chat history to back up yet.')
        summary = dict(format=FORMAT, app='DENBOX AI', version=version, created=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), **_counts(snap['history.db']))
        files = []
        with zipfile.ZipFile(partial, 'w', allowZip64=True) as z:
            for i, (name, path) in enumerate(items):
                src = snap.get(name, path)
                method = zipfile.ZIP_STORED if path.suffix.lower() in STORED else zipfile.ZIP_DEFLATED
                z.write(src, name, compress_type=method)
                files.append(dict(name=name, size=src.stat().st_size, sha256=_sha(src)))
                if progress and i % 50 == 0: progress(i, len(items))
            summary.update(files=files, bytes=sum(f['size'] for f in files))
            z.writestr('manifest.json', json.dumps(summary, indent=1))
        os.replace(partial, dest)
        return dict(summary, left=len(left), odd=_names(odd))
    except OSError as e:
        raise BackupError('The backup could not be written (%s). Check free space and that the folder is writable.' % (e.strerror or e))
    finally:
        partial.unlink(missing_ok=True)
        shutil.rmtree(work, ignore_errors=True)


def inspect(path):
    """Checks a backup without unpacking it and returns its summary. Raises BackupError with the reason."""
    try:
        z = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile):
        raise BackupError('This is not a DENBOX AI backup (it is not a readable .zip file). Nothing was changed.')
    with z:
        try:
            info = z.getinfo('manifest.json')
            if info.file_size > 50_000_000: raise BackupError('The backup list is too large. Nothing was changed.')
            m = json.loads(z.read(info))
        except KeyError:
            raise BackupError('This .zip file is not a DENBOX AI backup (it has no backup list). Nothing was changed.')
        except (ValueError, zipfile.BadZipFile):
            raise BackupError('The backup list cannot be read. Nothing was changed.')
        if not isinstance(m, dict) or m.get('app') != 'DENBOX AI' or not isinstance(m.get('files'), list):
            raise BackupError('This .zip file is not a DENBOX AI backup. Nothing was changed.')
        if m.get('format') != FORMAT:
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
        return dict({k: m.get(k) for k in ('version', 'created', 'chats', 'messages')}, files=len(listed) - len(left), bytes=total, left=len(left))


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
                if n != f['size'] or h.hexdigest() != f['sha256']:
                    raise BackupError('A file in the backup is damaged: its checksum does not match (%s). Nothing was changed.' % name[:80])
        _settle(incoming)
        found = _counts(incoming / 'history.db')
        for name in DATABASES[1:]:
            if (incoming / name).exists():
                c = sqlite3.connect('file:%s?mode=ro' % (incoming / name).resolve(), uri=True)
                try:
                    if c.execute('pragma quick_check').fetchone()[0] != 'ok': raise BackupError('A database in this backup is damaged (%s). Nothing was changed.' % name)
                except sqlite3.Error:
                    raise BackupError('A database in this backup cannot be read (%s). Nothing was changed.' % name)
                finally:
                    c.close()
        summary.update(found)
        (incoming / 'checked.json').write_text(json.dumps(summary))
        shutil.rmtree(PENDING, ignore_errors=True)       # an earlier staged restore that was never applied
        os.replace(incoming, PENDING)
        return summary
    except zipfile.BadZipFile:
        raise BackupError('The backup file is damaged and cannot be unpacked. Nothing was changed.')
    except OSError as e:
        raise BackupError('The backup could not be unpacked (%s). Nothing was changed.' % (e.strerror or e))
    finally:
        shutil.rmtree(incoming, ignore_errors=True)


def confirm():
    """The owner agreed: the checked backup is applied at the next start. Until this, a crash or quit leaves it unused."""
    os.replace(PENDING / 'checked.json', PENDING / 'ready.json')
    cancel_removal()                                      # a restore and a removal never wait together


def pending():
    """The summary of a confirmed restore waiting for the next start, or None."""
    try: return json.loads((PENDING / 'ready.json').read_text())
    except (OSError, ValueError): return None


def discard():
    shutil.rmtree(PENDING, ignore_errors=True)


def _in_use():
    names = list(FILES) + [f + s for f in ('history.db',) for s in SIDE] + list(DIRS)
    return [n for n in names if os.path.lexists(n)]


def _aside(n, kept):
    """Moves a file or folder of the data folder to kept, never over something that lies there already."""
    os.replace(n, next(t for t in (kept / (n + ' later' * i) for i in range(1000)) if not os.path.lexists(t)))


def apply_pending():
    """Runs at start-up, before any database is opened. Moves the data in use aside and puts the staged backup in its
    place. Returns None when nothing was waiting, else a dict with the summary and where the previous data is kept,
    or with 'error' when the swap could not be done (then everything is put back as it was)."""
    summary = pending()
    if summary is None:
        discard()                                         # checked but never confirmed: not applied
        return None
    try: step = json.loads(STEP.read_text())              # an earlier start was cut short: it goes on where that one stopped
    except (OSError, ValueError): step = None
    try:                                                  # looked at again, because another version may have unpacked it
        for folder, subdirs, files in os.walk(PENDING, topdown=False):
            for n in subdirs + files:
                p = pathlib.Path(folder) / n
                if p.is_symlink() or own.git(n): (p.unlink if p.is_symlink() or p.is_file() else lambda p=p: shutil.rmtree(p))()
        if step is None: _settle(PENDING)
    except (BackupError, OSError) as e:
        discard()
        return dict(error=str(e) if isinstance(e, BackupError) else 'The backup could not be put in place (%s). Nothing was changed.' % (e.strerror or e))
    try:
        if step is None:
            step = dict(kept=str(KEPT / ('before-restore-' + datetime.datetime.now().strftime('%Y-%m-%d %H%M%S'))), placing=False); _write(STEP, step)
        kept = pathlib.Path(step['kept'])
        if not step['placing']:                           # everything in the data folder is still the data from before
            kept.mkdir(parents=True, exist_ok=True)
            for n in _in_use(): _aside(n, kept)
            step['placing'] = True; _write(STEP, step)
        for n in FILES + DIRS:                            # from here on, everything there is from the backup
            if (PENDING / n).exists():
                if os.path.lexists(n): _aside(n, kept)    # made since an earlier start was cut short
                os.replace(PENDING / n, n)
        (kept / QUIET).touch()
        (kept / 'README.txt').write_text('Your DENBOX AI data as it was before restoring the backup made %s.\n'
                                         'To go back: quit DENBOX AI, move the restored files out of the data folder and move these back.\n' % summary.get('created', '?'))
        os.unlink(PENDING / 'ready.json')                 # done: what is left of the folder means nothing any more
    except OSError as e:
        try:                                              # put everything back as it was
            if step['placing']:
                for n in FILES + DIRS:
                    if os.path.lexists(n) and not os.path.lexists(PENDING / n): os.replace(n, PENDING / n)
                step['placing'] = False; _write(STEP, step)
            for n in [*FILES, *(f + s for f in ('history.db',) for s in SIDE), *DIRS]:
                if os.path.lexists(kept / n) and not os.path.lexists(n): os.replace(kept / n, n)
            STEP.unlink(); [(kept / n).unlink(missing_ok=True) for n in (QUIET, 'README.txt')]; kept.rmdir()
        except (OSError, TypeError, UnboundLocalError): pass
        left = [n for n in FILES + DIRS if step and os.path.lexists(pathlib.Path(step['kept']) / n)]
        return dict(error='The backup could not be put in place (%s). %s; the backup is still waiting.' % (e.strerror or e, 'Quit DENBOX AI, make room on the disk and open it again. Your data from before is in %s' % step['kept'] if left else 'Your data was left as it was'))
    shutil.rmtree(PENDING, ignore_errors=True)
    return dict(summary, kept=str(kept))


def _write(path, value):
    tmp = path.with_suffix('.tmp'); tmp.write_text(json.dumps(value)); os.replace(tmp, path)


def settle_earlier():
    """Runs at start-up after apply_pending. A restore by a version before 0.16.4 left the switches of the backup on: they are switched off, once for each such
    restore. It is seen by the folder with the data from before. True if it was done; if it could not be done, the next start tries again."""
    todo = [k for k in KEPT.glob('before-restore-*') if k.is_dir() and not k.is_symlink() and any(k.iterdir()) and not (k / QUIET).exists()] if KEPT.is_dir() else []
    if not todo: return False
    for which, name in enumerate(DATABASES):
        if not pathlib.Path(name).is_file(): continue
        try:
            c = sqlite3.connect(name)
            try: own.clean(c, which); own.quiet(c, which)
            finally: c.close()
        except sqlite3.Error as e:
            if 'not a database' not in str(e): return False   # one that is no database at all is set aside or named by the part of the app that opens it
    for k in todo:
        try: (k / QUIET).touch()
        except OSError: pass
    return True


# ---- Removing data from this Mac (DNA-34-R06): uninstalling the app is not the same as erasing data ----
# Dragging DENBOX AI to the Trash removes only the app; everything below stays in the data folder until the owner
# removes it here. Only these fixed names at the top of the data folder are ever touched, only when they are real
# files or folders (a link, such as an engine linked from elsewhere on this Mac, is never followed or moved), and
# only into the macOS Trash, from where they can be put back. Keychain items, the app and the safe-mode marker are
# never touched. The removal runs at the next start, before any database is opened.
REMOVE = pathlib.Path('remove-pending.json')
GROUPS = (
    ('chats', 'Chats, files, legal cases, knowledge, skills, plugins, connections and settings',
     ('history.db', 'history.db-wal', 'history.db-shm', 'history.db-journal', 'history.before-v2.db', 'session.json',
      'artifacts', 'drafts', 'imports', 'cases', 'knowledge', 'agent-journal', 'checkpoints', 'skills', 'plugins', 'tooldata')),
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


def removable():
    """What each group holds now: real items only, with their size. Links are listed apart, as never touched."""
    out = []
    for g, label, names in GROUPS:
        real = [n for n in names if os.path.lexists(n) and not pathlib.Path(n).is_symlink()]
        linked = [n for n in names if pathlib.Path(n).is_symlink()]
        out.append(dict(group=g, label=label, items=real, linked=linked,
                        bytes=sum(_size(pathlib.Path(n)) for n in real)))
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
        for n in _GROUP[g][1]:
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
