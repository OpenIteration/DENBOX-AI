"""Repairs of DENBOX's own data folder and processes, offered on the Diagnostics page.

- plan() says what a repair would change, where, what stays and whether it can be undone. It changes nothing.
- do() makes exactly what was shown, and only that: if anything is different by now, it shows the new plan instead. Then the same check
  runs again and says 'solved', 'still there' or 'not known'.
- A repair is made whole or not at all. Its steps are written to repair-doing.json before the first one; a step that fails takes the
  others back, and after a crash recover() does that at the next start. Renaming the note to repair-undo.json is what makes it count.
- Undo takes the steps of the last such repair back, and never writes over a file.

Nothing here touches macOS, another program or a file outside the data folder, and no text names a file, chat or model of the owner.
All paths are relative to the data folder (the working directory)."""
import contextlib, errno, hashlib, json, os, pathlib, threading, time

P = pathlib.Path
DOING, LAST, HOLD = P('repair-doing.json'), P('repair-undo.json'), P('repair-holding')
FOLDERS = ('artifacts', 'drafts', 'hf-local')   # made again when missing
COPIES = ('drafts', 'imports')                  # hold copies that are needed only while a file waits in a message box or is read
OLD = 86400
SAFE, REMOVAL = 'safe-mode', 'remove-pending.json'
SAFE_TEXT = 'Safe mode: scheduled tasks, connected tools and voice warm-up are off until you leave it.\n'
NAMES = dict(tidy='Repair of the data folder', safe='Safe mode set', unsafe='Safe mode left', restart='AI engine restarted', reload='Model loaded again', history='Diagnostic history cleared',
             restore='Waiting restore given up', removal='Waiting removal given up')
HERE = 'The data folder of DENBOX AI. '
AGAIN = 'Yes: “Undo the last repair” in Diagnostics puts everything back, until you make another repair that can be undone.'
_one = threading.Lock()


class Trouble(Exception):
    """A message for the owner."""


# ---- steps. Each can be made and taken back again and again: one that is in the wanted state already is left alone.
def _own(s):
    """Whether this is a step DENBOX makes, inside its data folder. The note on disk is not simply believed."""
    try:
        first = lambda p: p.split('/')[0] if '..' not in p.split('/') and not P(p).is_absolute() else ''
        if s[0] == 'folder': return first(s[1]) in (*FOLDERS, str(HOLD)) and len(s) == 2
        if s[0] == 'mode': return s[1] == 'history.db' and all(type(m) is int for m in s[2:4]) and len(s) == 4
        if s[0] == 'mark': return s[1:] == [SAFE, SAFE_TEXT]
        return s[0] == 'move' and len(s) == 3 and first(s[1]) in (*COPIES, SAFE, REMOVAL) and first(s[2]) == str(HOLD) and not any(P(first(p)).is_symlink() for p in s[1:])
    except (TypeError, IndexError, AttributeError, KeyError): return False


def _read(note):
    """The note of a repair, or None if there is none or it is not one of ours."""
    try: r = json.loads(note.read_text())
    except (OSError, ValueError): return None
    return r if isinstance(r, dict) and r.get('what') in NAMES and isinstance(r.get('at'), (int, float)) and isinstance(r.get('steps'), list) and r['steps'] and all(isinstance(s, list) and _own(s) for s in r['steps']) else None


def _move(a, b):
    """Moves a to b, never over a file. False if neither this nor an earlier move has put it there."""
    if os.path.lexists(a) and not os.path.lexists(b): os.rename(a, b)
    return os.path.lexists(b) and not os.path.lexists(a)


def _make(s, strict=False):
    op, p = s[0], P(s[1])
    if op == 'folder': p.is_dir() or p.mkdir(mode=0o700)
    elif op == 'move': _move(s[1], s[2]) or strict and _gone()
    elif op == 'mode': p.exists() and _mode(p) != s[3] and os.chmod(p, s[3])
    elif not _is(s):
        tmp = p.with_name(p.name + '.tmp')
        try: tmp.write_text(s[2]); os.replace(tmp, p)
        except OSError: tmp.unlink(missing_ok=True); raise


def _back(s, strict=False):
    op, p = s[0], P(s[1])
    if op == 'folder':
        try: p.rmdir()                       # only while it is empty: what was put there since stays
        except FileNotFoundError: pass
        except OSError as e:
            if e.errno not in (errno.ENOTEMPTY, errno.EEXIST): raise
    elif op == 'move': _move(s[2], s[1]) or strict and _gone()
    elif op == 'mode': p.exists() and _mode(p) == s[3] and os.chmod(p, s[2])
    elif _is(s): p.unlink()


def _gone(): raise OSError(errno.ENOENT, 'a file is no longer where it was')
def _mode(p): return p.stat().st_mode & 0o777


def _is(s, made=True):
    """Whether the step is made, or with made=False: whether it is taken back."""
    op, p = s[0], P(s[1])
    if op == 'folder': return p.is_dir() if made else not p.is_dir() or any(p.iterdir())
    if op == 'move': a, b = (s[1], s[2]) if made else (s[2], s[1]); return os.path.lexists(b) and not os.path.lexists(a)
    if op == 'mode': return p.exists() and _mode(p) == s[3 if made else 2]
    try: there = p.read_text() == s[2]
    except (OSError, ValueError): there = False
    return there if made else not os.path.lexists(p)


def _run(what, steps, undone=False):
    """Makes the steps, or takes them back. All of them, or none."""
    note = dict(what=what, at=round(time.time(), 1), steps=steps, **(dict(undone=1) if undone else {}))
    if os.path.lexists(DOING): recover()
    try:
        with open(DOING, 'x', opener=lambda p, f: os.open(p, f, 0o600)) as f: f.write(json.dumps(note)); f.flush(); os.fsync(f.fileno())
    except FileExistsError: raise Trouble('An earlier repair could not be put back yet. Free some space, quit DENBOX AI and open it again. Nothing was changed.')
    except OSError as e:
        DOING.unlink(missing_ok=True); raise Trouble('It did not work (%s). Everything is as it was before.' % _why(e))
    do, back, order = (_back, _make, steps[::-1]) if undone else (_make, _back, steps); n = 0
    try:
        for s in order: n += 1; do(s, True)
        os.replace(DOING, LAST)              # one step: from here on it counts
    except OSError as e:
        try:
            for s in order[:n][::-1]: back(s)
            DOING.unlink()
        except OSError: raise Trouble('It stopped halfway (%s), and not everything could be put back yet. Nothing is lost. Free some space, quit DENBOX AI and open it again: the rest is put back then.' % _why(e))
        raise Trouble('It did not work (%s). Everything is as it was before.' % _why(e))
    if undone:
        try: LAST.unlink()                   # it says "undone", so it does no harm if it stays
        except OSError: pass


def _why(e): return e.strerror or 'no reason given'


def recover():
    """At start, before anything else is open: a repair or an undo that was cut off is finished if only its last note was missing, else taken
    back. Returns a word for the journal, or ''. What cannot be put back now is tried again at the next start."""
    if not os.path.lexists(DOING): return ''
    r = _read(DOING)
    try:
        P(SAFE + '.tmp').unlink(missing_ok=True)
        if not r: DOING.unlink(); return 'the note was cut short, no step had begun'
        undone = bool(r.get('undone'))
        if all(_is(s, not undone) for s in r['steps']): os.replace(DOING, LAST); return 'finished after an interruption'
        for s in r['steps'] if undone else r['steps'][::-1]: (_make if undone else _back)(s)
        DOING.unlink(); return 'put back after an interruption'
    except OSError: return 'could not be put back yet'


# ---- what is wrong and what a repair would do
def _held(name, taken):
    """A name in this repair's holding folder that no other copy has."""
    p, n = P(name), 1
    while name in taken: n += 1; name = '%s (%d)%s' % (p.stem, n, p.suffix)
    taken.add(name); return name


def _holding(now):
    """The steps that make a new folder for things set aside, and its name."""
    n = stamp = time.strftime('%Y%m%d-%H%M%S', time.localtime(now)); i = 1
    while os.path.lexists(HOLD / n): i += 1; n = '%s-%d' % (stamp, i)
    return ([] if HOLD.is_dir() else [['folder', str(HOLD)]]) + [['folder', str(HOLD / n)]], HOLD / n


def _aside(name): folder, to = _holding(time.time()); return [*folder, ['move', name, str(to / name)]]


def _size(n): return '%.1f MB' % (n / 1e6) if n >= 1e5 else 'less than 0.1 MB'
def _count(n, one, many): return one if n == 1 else '%d %s' % (n, many)


def _tidy(waiting):
    changes, blocked, steps, seen, moves, size, taken = [], [], [], [], [], 0, set()
    for d in FOLDERS:
        if P(d).is_dir(): continue
        if os.path.lexists(d): blocked.append('Where the folder “%s” should be there is something else. DENBOX leaves it alone: look at it in the data folder yourself.' % d); continue
        changes.append('Makes the missing folder “%s” again.' % d); steps.append(['folder', d])
    folder, to = _holding(time.time())
    for d in COPIES:
        if P(d).is_symlink() or not P(d).is_dir(): continue
        for f in sorted(P(d).iterdir()):
            if f.is_symlink() or not f.is_file() or f.name in waiting: continue
            s = f.stat()
            if s.st_mtime < time.time() - OLD: moves.append(['move', str(f), str(to / _held(f.name, taken))]); seen.append([str(f), s.st_size, s.st_mtime_ns]); size += s.st_size
    if moves and (HOLD.is_symlink() or os.path.lexists(HOLD) and not HOLD.is_dir()): blocked.append('Leftover copies cannot be set aside: “%s” in the data folder is not a folder of DENBOX.' % HOLD)
    elif moves:
        changes.append('Moves %s of files you once attached or dropped, older than a day (%s), into the folder “%s”.' % (_count(len(moves), 'one leftover copy', 'leftover copies'), _size(size), HOLD)); steps += [*folder, *moves]
    h = P('history.db')
    if h.is_file() and not h.is_symlink() and _mode(h) not in (0o600, 0o644): changes.append('Makes the file with your chats readable only for you again.'); steps.append(['mode', 'history.db', _mode(h), 0o600])
    return changes, blocked, steps, seen


class Repairs:
    """The repairs of one running app. waiting(): names of files in message boxes. acts: restart and reload, each (do, check).
    safe: whether this run is in safe mode. busy(): why no repair can be made now, or ''. Those in `acts` end what is running instead."""
    def __init__(self, backup, health, waiting, acts, safe=False, busy=lambda: ''):
        self.backup, self.health, self.waiting, self.acts, self.safe, self.busy = backup, health, waiting, acts, safe, busy

    @contextlib.contextmanager
    def alone(self):
        """No repair runs, and none begins, inside this. busy() must say so for what goes on afterwards."""
        if not _one.acquire(blocking=False): raise Trouble('Another repair is running. Wait until it is finished.')
        try: yield
        finally: _one.release()

    def last(self):
        """The repair that can be undone now, or None."""
        r = _read(LAST)
        if not r or r.get('undone') or any(not _is(s) for s in r['steps'] if s[0] != 'folder'): return None
        if r['what'] == 'removal' and self.backup.pending() is not None: return None   # a restore and a removal never wait together
        return dict(what=r['what'], name=NAMES[r['what']], at=r['at'])

    def _chosen(self, note):
        """The kinds of data that a removal note names, in the words of the choice."""
        try: return [label for g, label, _ in self.backup.GROUPS if g in json.loads(note.read_text())['groups']]
        except (OSError, ValueError, KeyError, TypeError): return []

    def _named(self, r):
        groups = [label for s in r['steps'] if s[0] == 'move' and s[1] == REMOVAL for label in self._chosen(P(s[2]))]
        return ' Chosen was: %s.' % '; '.join(groups) if groups else ''

    def _look(self, what):
        """What the owner is shown, with the steps. Reads only."""
        if what not in self.acts and (why := self.busy()): raise Trouble(why)
        p = dict(blocked=[], steps=[], seen=[], undo=AGAIN, nothing='')
        if what == 'tidy':
            p['changes'], p['blocked'], p['steps'], p['seen'] = _tidy(set(self.waiting()))
            p.update(title='Repair the data folder?', label='Repair', where=HERE + 'Nothing outside it is touched.', stays='Your chats, settings and models, and files that wait in a message box. Nothing is deleted.')
            if not p['changes']: p['nothing'] = 'Nothing else can be repaired.' if p['blocked'] else 'Nothing needs repair: the folders are there, no old copies lie around, and the file with your chats is private.'
        elif what in ('safe', 'unsafe'):
            on = os.path.lexists(SAFE); aside = HOLD.is_symlink() or os.path.lexists(HOLD) and not HOLD.is_dir()
            p.update(where='The mark “%s” in the data folder of DENBOX AI.' % SAFE, stays='Chats, files, models and settings. What runs now goes on until you quit.')
            if what == 'safe':
                p.update(title='Use safe mode?', label='Use safe mode', steps=[['mark', SAFE, SAFE_TEXT]], changes=['From the next start on, scheduled tasks, connected tools, plugin skills and voice warm-up stay off. Chats, files and the AI model still work.'])
                if on: p['nothing'] = 'Safe mode is already set for the next start.'
            else:
                p.update(title='Leave safe mode?', label='Leave safe mode', changes=['From the next start on, scheduled tasks, connected tools, plugin skills and voice warm-up work again.'])
                if not on: p['nothing'] = 'Safe mode is not set for the next start.'
                elif aside: raise Trouble('The mark cannot be set aside: “%s” in the data folder is not a folder of DENBOX. Nothing was changed.' % HOLD)
                else: p['steps'] = _aside(SAFE)
        elif what == 'restart':
            p.update(title='Restart the AI engine?', label='Restart', changes=['Stops the model processes that DENBOX started. An answer being written now and a model test end.', 'A measurement of two models that is running ends, and nothing of it is kept.', 'Your next message loads the model anew.'],
                     where='Only processes of DENBOX AI. Ollama, LM Studio and other programs are not touched.', stays='Your chats, files and models.', undo='No. An answer that was stopped does not go on, but you can ask again.')
        elif what == 'reload':
            p.update(title='Load the voice model again?', label='Load it again', changes=['Ends the model that is kept ready for voice chat, and starts it anew with the memory limit of now. Voice answers wait until it is loaded.', 'A measurement of two models that is running ends, and nothing of it is kept.'],
                     where='Only this process of DENBOX AI.', stays='Your chats and the model files. An answer being written is not cut off: then nothing is done.', undo='No. The model cannot go back to the earlier limit, but nothing is lost.')
        elif what == 'history':
            p.update(title='Clear the diagnostic history?', label='Clear', changes=['Deletes the list of events and crashes that DENBOX keeps about itself.'], where='The file “health.jsonl” in the data folder of DENBOX AI.', stays='Chats, files, settings and the log file.',
                     undo='No. The list is deleted for good.')
            if not os.path.lexists(self.health.JOURNAL): p['nothing'] = 'The diagnostic history is empty.'
        elif what == 'restore':
            wait, B = self.backup.pending(), self.backup
            if wait is not None and (B.PENDING / 'plan.json').exists(): raise Trouble('This restore is half in place already. Quit DENBOX AI and open it again, so that it can go on. Nothing was changed.')
            p.update(title='Give up the restore?', label='Give up the restore', changes=['The backup you chose is not put in place at the next start. Its unpacked copy is deleted.'], where='The folder “%s” in the data folder of DENBOX AI.' % B.PENDING,
                     stays='Your chats, files and settings of now, and the backup file itself.', undo='No, but you can choose the backup again: Preferences, General, “Restore from a backup…”.')
            if wait is None: p['nothing'] = 'No restore is waiting.'
        elif what == 'removal':
            groups = self._chosen(P(REMOVAL))
            p.update(title='Keep the data?', label='Keep the data', changes=['Nothing is moved to the Trash at the next start.' + (' Chosen was: %s.' % '; '.join(groups) if groups else '')], where='The note “%s” in the data folder of DENBOX AI.' % REMOVAL, stays='All of your data.',
                     undo='Yes: “Undo the last repair” in Diagnostics sets the removal again, until you make another repair that can be undone.')
            if not os.path.lexists(REMOVAL): p['nothing'] = 'No removal is waiting.'
            elif HOLD.is_symlink() or os.path.lexists(HOLD) and not HOLD.is_dir(): raise Trouble('The note cannot be set aside: “%s” in the data folder is not a folder of DENBOX. Nothing was changed.' % HOLD)
            else: p['steps'] = _aside(REMOVAL)
        elif what == 'undo':
            r = _read(LAST)
            if not r or r.get('undone'): raise Trouble('There is nothing to undo.')
            if not self.last(): raise Trouble('The last repair cannot be undone any more, because something it changed was changed again since. Nothing was changed now. What it set aside is in the folder “%s” in the data folder.' % HOLD)
            n, made = sum(s[0] == 'move' for s in r['steps']), [s[1] for s in r['steps'] if s[0] == 'folder' and s[1] in FOLDERS]
            p.update(title='Undo the last repair?', label='Undo', steps=r['steps'], seen=[r['at']], where=HERE + 'Nothing outside it is touched.', stays='Everything else, and anything you made since.', undo='No, but you can make the repair again.', changes={
                'tidy': [t for t, on in (('Moves %s back to where it was.' % _count(n, 'one copy', 'copies'), n), ('Removes again, if still empty: %s.' % ', '.join('“%s”' % d for d in made), made), ('Gives the file with your chats its earlier rights: others may be able to read it.', any(s[0] == 'mode' for s in r['steps']))) if on],
                'safe': ['Safe mode is not used at the next start.'], 'unsafe': ['Safe mode is used at the next start.'], 'removal': ['The removal is set again: at the next start the data you chose is moved to the Trash.' + self._named(r)]}[r['what']])
        else: raise Trouble('This repair is unknown.')
        p['token'] = hashlib.sha256(json.dumps([what, p['changes'], p['blocked'], p['nothing'], p['seen']]).encode()).hexdigest()
        return p

    def plan(self, what):
        """What the owner reads before deciding."""
        return {k: v for k, v in self._look(what).items() if k not in ('steps', 'seen')}

    def do(self, what, token):
        """Makes the repair that was shown under this token, and checks again. If it is no longer the same, returns the new plan and does nothing."""
        with self.alone():
            p = self._look(what); about = what
            if p['token'] != token or p['nothing']: return dict(plan=self.plan(what))
            try:
                if what == 'undo': about = _read(LAST)['what']; _run(about, p['steps'], True)
                elif p['steps']: _run(what, p['steps'])
                elif what == 'history': self.health.clear_events()
                elif what == 'restore': self.backup.give_up()
                else: self.acts[what][0]()
            except Trouble: self.health.record('repair_failed', about); raise
            except OSError as e: self.health.record('repair_failed', about); raise Trouble('It did not work (%s). Everything is as it was before.' % _why(e))
            except Exception: self.health.record('repair_failed', about); raise Trouble('It did not work.')
            if what != 'history': self.health.record('repair', ('undone: ' if what == 'undo' else '') + NAMES[about])
            result, said = self.check(about)
            return dict(result=result, said=said, undone=what == 'undo', name=NAMES[about])

    def check(self, what):
        """The check that offers this repair, made again: 'solved', 'still there' or 'not known', and a sentence."""
        try:
            if what == 'tidy':
                p = self._look('tidy'); left = p['changes'] + p['blocked']
                return ('still there', ' '.join(p['blocked']) or 'The same check still finds something to repair.') if left else ('solved', 'The same check finds nothing to repair any more.')
            if what in ('safe', 'unsafe'):
                if os.path.lexists(SAFE): return 'not known', 'Safe mode begins when you quit DENBOX AI and open it again. Only then can you see whether it helps.'
                return ('still there', 'DENBOX AI stays in safe mode until you quit it and open it again.') if self.safe else ('solved', 'Safe mode is not set.')
            if what == 'restart':
                state = self.acts[what][1]()
                return {'HEALTHY': ('solved', 'The AI engine works.'), 'RECOVERED': ('solved', 'The AI engine works.'), 'DEGRADED': ('still there', 'The AI engine is still marked as failing.')}.get(state, ('not known', 'The processes were stopped. Whether the engine works again shows with your next message.'))
            if what == 'reload': return ('still there', 'The model still has the earlier limit. If an answer is being written, try again after it.') if self.acts[what][1]() else ('solved', 'The model is being loaded with the limit of now.')
            if what == 'history': return ('still there', 'The history is not empty.') if os.path.lexists(self.health.JOURNAL) else ('solved', 'The history is empty.')
            if what == 'restore': return ('still there', 'A restore is still waiting.') if self.backup.pending() is not None else ('solved', 'No restore is waiting.')
            return ('still there', 'A removal is waiting for the next start.') if os.path.lexists(REMOVAL) else ('solved', 'No removal is waiting.')
        except Exception: return 'not known', 'The check could not be made again.'
