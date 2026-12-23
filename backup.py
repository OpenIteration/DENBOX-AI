"""Back up and restore the owner's data: chats, notes and settings, files made in chats, files waiting in the message box,
the owner's own skills, legal cases, knowledge documents.

A backup is one .zip file. Its manifest.json lists every file with its size and SHA-256, and the counts of chats and
messages. AI models are not included (they are large and can be downloaded again); passwords and tokens stay in the
macOS Keychain and are never written to a backup.

Restoring never deletes anything. A chosen backup is checked completely and unpacked into restore-pending/. Only after the owner confirms, at the next
start, before the chat database is opened, the data in use is moved to Backups/before-restore-<time>/ and the backup's
files take its place. The plan of that exchange is written down first, so a start after a crash or power cut finishes it.
Opening the restored history afterwards runs the normal upgrade, so older backups work.
All paths are relative to the app's data folder (the working directory)."""
import datetime, hashlib, json, os, pathlib, re, shutil, sqlite3, stat, struct, time, zipfile, zlib

FORMAT = 1
FULL = 2                                           # the format of a backup that also has EXTRA folders: 0.16.0 refuses it instead of dropping them
FILES = ('history.db', 'session.json')            # single files at the top of the data folder
EXTRA = ('drafts', 'skills')                       # only exchanged when the backup has them: older backups do not say anything about them
DIRS = ('artifacts', 'cases', 'knowledge') + EXTRA  # folders copied whole
DATABASES = ('history.db', 'cases/cases.db', 'knowledge/knowledge.db')   # copied with SQLite's backup, never as raw files
SIDE = ('-wal', '-shm', '-journal')                # SQLite side files: never copied, moved along with their database
PENDING = pathlib.Path('restore-pending')
DONE = pathlib.Path('restore-done')                # a restore that is finished and only has to be cleared away
KEPT = pathlib.Path('Backups')
BROKEN = (zipfile.BadZipFile, zlib.error, struct.error, EOFError, NotImplementedError, RuntimeError, ValueError)   # what a damaged .zip can raise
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
    return len(parts) > 1 and parts[0] in DIRS and not name.endswith(SIDE)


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
    except sqlite3.Error as e:
        raise BackupError('The chat database in this backup cannot be read (%s). Nothing was changed.' % str(e)[:80])


def _copy_db(src, dst, live=None):
    """A consistent copy of a database that may be in use."""
    s = live or sqlite3.connect(pathlib.Path(src).resolve().as_uri() + '?mode=ro', uri=True)
    d = sqlite3.connect(dst)
    try:
        s.backup(d)
    finally:
        d.close()
        if live is None: s.close()


def contents():
    """The files a backup takes from the data folder: (name in the backup, path on disk). Links are never followed."""
    out = []
    for f in FILES:
        p = pathlib.Path(f)
        if p.is_file() and not p.is_symlink(): out.append((f, p))
    for d in DIRS:
        root = pathlib.Path(d)
        if not root.is_dir() or root.is_symlink(): continue
        for folder, subdirs, files in os.walk(root):
            subdirs[:] = sorted(s for s in subdirs if not (pathlib.Path(folder) / s).is_symlink())
            for f in sorted(files):
                p = pathlib.Path(folder) / f
                name = p.as_posix()
                if p.is_symlink() or not p.is_file() or name.endswith(SIDE) or not _safe_name(name): continue
                out.append((name, p))
    return out


def make(dest, version, history=None, progress=None):
    """Writes a backup to dest (a .zip path). `history(path)` writes a consistent copy of the open chat database there;
    without it the file is copied with SQLite's backup. Returns the summary stored in the manifest."""
    dest = pathlib.Path(dest)
    work = pathlib.Path('.backup-work')
    partial = dest.with_name(dest.name + '.partial')
    try:
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir()
        (work / 'partial').write_text(partial.name)
        items = contents()
        snap = {}
        for name in DATABASES:
            if not any(n == name for n, _ in items): continue
            copy = work / name.replace('/', '__')
            if name == 'history.db' and history: history(str(copy))
            else: _copy_db(name, copy)
            snap[name] = copy
        if 'history.db' not in snap: raise BackupError('There is no chat history to back up yet.')
        summary = dict(format=FULL if any(n.split('/')[0] in EXTRA for n, _ in items) else FORMAT, app='DENBOX AI', version=version, created=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), **_counts(snap['history.db']))
        files = []
        with zipfile.ZipFile(partial, 'w', allowZip64=True) as z:
            for i, (name, path) in enumerate(items):
                src = snap.get(name, path)
                method = zipfile.ZIP_STORED if path.suffix.lower() in STORED else zipfile.ZIP_DEFLATED
                # Counted and hashed while it is copied: the file may change right after, and the list must fit the copy.
                h, n = hashlib.sha256(), 0
                try: f = open(src, 'rb')
                except FileNotFoundError: continue        # deleted by the owner since the folders were listed
                with f:
                    info = zipfile.ZipInfo.from_file(src, name, strict_timestamps=False)
                    info.compress_type = method
                    with z.open(info, 'w', force_zip64=info.file_size > 1 << 30) as out:
                        for block in iter(lambda: f.read(1 << 20), b''): h.update(block); n += len(block); out.write(block)
                files.append(dict(name=name, size=n, sha256=h.hexdigest()))
                if progress and i % 50 == 0: progress(i, len(items))
            summary.update(files=files, bytes=sum(f['size'] for f in files))
            z.writestr('manifest.json', json.dumps(summary, indent=1))
        os.replace(partial, dest)
        return summary
    except (OSError, sqlite3.Error) as e:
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
        if m.get('format') not in (FORMAT, FULL):
            raise BackupError('This backup was made by a newer version of DENBOX AI (format %s). Update the app first. Nothing was changed.' % m.get('format'))
        listed = {}
        for f in m['files']:
            if not (isinstance(f, dict) and isinstance(f.get('name'), str) and isinstance(f.get('size'), int) and re.fullmatch(r'[0-9a-f]{64}', str(f.get('sha256')))):
                raise BackupError('The backup list is damaged. Nothing was changed.')
            if not _safe_name(f['name']) or f['name'] in listed:
                raise BackupError('The backup contains a file name that is not allowed (%s). Nothing was changed.' % f['name'][:80])
            listed[f['name']] = f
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
        return dict({k: m.get(k) for k in ('version', 'created', 'chats', 'messages')}, files=len(listed), bytes=total)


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
                if n != f['size'] or h.hexdigest() != f['sha256']:
                    raise BackupError('A file in the backup is damaged: its checksum does not match (%s). Nothing was changed.' % name[:80])
        for folder, _, _ in os.walk(incoming): os.chmod(folder, 0o700)
        found = _counts(incoming / 'history.db')
        for name in DATABASES[1:]:
            if (incoming / name).exists():
                c = sqlite3.connect((incoming / name).resolve().as_uri() + '?mode=ro&immutable=1', uri=True)
                try:
                    if c.execute('pragma quick_check').fetchone()[0] != 'ok': raise BackupError('A database in this backup is damaged (%s). Nothing was changed.' % name)
                except sqlite3.Error:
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


def confirm():
    """The owner agreed: the checked backup is applied at the next start. Until this, a crash or quit leaves it unused."""
    os.replace(PENDING / 'checked.json', PENDING / 'ready.json')
    cancel_removal()                                      # a restore and a removal never wait together


def pending():
    """The summary of a confirmed restore waiting for the next start, or None. Without a history to put in place, or a
    written plan that says it already is, there is nothing to restore."""
    try: summary = json.loads((PENDING / 'ready.json').read_text())
    except (OSError, ValueError): return None
    return summary if (PENDING / 'history.db').exists() or (PENDING / 'plan.json').exists() else None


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
    return [n for n in [*FILES, *('history.db' + s for s in SIDE), *DIRS] if os.path.lexists(n)]


def _free(path):
    """`path`, or the first such name with a number that is not taken."""
    n, out = 1, path
    while os.path.lexists(out): n += 1; out = path.with_name('%s (%d)' % (path.name, n))
    return out


def _plan(summary):
    """What moves where. Written before the first move, and read again by a start that finds the exchange half done."""
    try: return json.loads((PENDING / 'plan.json').read_text())
    except FileNotFoundError: pass
    place = [n for n in (*FILES, *DIRS) if (PENDING / n).exists()]
    kept = _free(KEPT / ('before-restore-' + datetime.datetime.now().strftime('%Y-%m-%d %H%M%S')))
    kept.mkdir(parents=True)
    (kept / 'README.txt').write_text('Your DENBOX AI data as it was before restoring the backup made %s.\n'
                                     'To go back: quit DENBOX AI, move the restored files out of the data folder and move these back.\n' % summary.get('created', '?'))
    plan = dict(kept=str(kept), move=[n for n in _in_use() if n not in EXTRA or n in place], place=place)
    (PENDING / 'plan.tmp').write_text(json.dumps(plan))
    os.replace(PENDING / 'plan.tmp', PENDING / 'plan.json')
    return plan


def apply_pending():
    """Runs at start-up, before any database is opened. Moves the data in use aside and puts the staged backup in its
    place. Every step can be repeated: ended at any point, the next start goes on where this one stopped.
    Returns None when nothing was waiting, else a dict with the summary and where the previous data is kept,
    or with 'error' when the swap could not be done (then everything is put back as it was)."""
    summary = pending()
    if summary is None:
        discard()                                         # checked but never confirmed, or finished: not applied
        return None
    plan = dict(kept='', move=[], place=[])
    try:
        plan = _plan(summary)
        kept = pathlib.Path(plan['kept'])
        for n in plan['move']:                            # what is kept already was moved before; what lies here now is newer
            if os.path.lexists(n) and not os.path.lexists(kept / n): os.replace(n, kept / n)
        for n in plan['place']:
            if not os.path.lexists(PENDING / n): continue
            for old in (n, *(n + s for s in SIDE)):       # only after a failed exchange that could not be undone either
                if os.path.lexists(old): os.replace(old, _free(kept / old))
            os.replace(PENDING / n, n)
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
        try: (kept / 'README.txt').unlink(missing_ok=True); kept.rmdir()
        except OSError: pass
    return 'The backup could not be put in place (%s). Your data was left as it was; the backup is still waiting.' % why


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
      'artifacts', 'drafts', 'imports', 'cases', 'knowledge', 'agent-journal', 'checkpoints', 'skills', 'plugins', 'tooldata', 'servers.json',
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
