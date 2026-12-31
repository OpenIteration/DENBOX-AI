"""“Ready without internet?”: whether DENBOX AI can be used when there is no connection. Looked at when the owner presses Check now (Preferences, Privacy).

It reads and tries, and changes nothing. Each line is yes, no, or not known, and never more than was looked at: a model counts only
with whole files and a passed test answer, Knowledge only when a search in it finds something. Names of documents and models are not passed on."""
import pathlib, re, runpy, sqlite3, time

P = pathlib.Path
OLD = 30   # days after which a backup is called old


def row(key, name, state, text, do=None, label=None, online=False):
    """do: what the button does (flight.js knows them), label: what it says, online: the fix needs the internet."""
    return dict(key=key, name=name, state=state, text=text, fix=dict(do=do, label=label, online=online) if do else None)


def model(hub, health):
    a, own = hub.active(), hub.ENGINE['own']; here = [e for e in hub.installed().values() if e.get('state') == 'READY' and own(e.get('runtime'))]
    get = ('models', 'Choose a model of this Mac') if here else ('catalogue', 'Browse AI models', True); name = 'A model that answers'
    if not a: return row('model', name, 'no', 'The chosen model cannot be used now.' if hub.trouble() else 'No model is chosen.', *get)
    if a['runtime'] == 'cloud': return row('model', name, 'no', 'The chosen model is in the cloud.', *get)
    if not own(a['runtime']): return row('model', name, 'unknown', 'The chosen model belongs to another program. DENBOX cannot see whether that program needs the internet.', *get)
    if not hub.ENGINE['present'](a['runtime']): return row('model', name, 'no', 'The engine of the chosen model is missing.', 'help:engine-missing', 'What to do')
    if health.model_quick()['status'] != 'OK': return row('model', name, 'no', 'Files of the chosen model are missing or have the wrong size.', 'help:model-damaged', 'What to do')
    if a.get('state') == 'FAILED': return row('model', name, 'no', 'The chosen model did not pass its test answer.', 'models', 'Open Models')
    if a.get('state') != 'READY': return row('model', name, 'unknown', 'The chosen model has not given a test answer yet.', 'models', 'Open Models')
    return row('model', name, 'yes', 'It is on this Mac, its files have the right size, and it passed its test answer.')


def listens():
    if P('speech/bin/python').exists() and P('whisper').exists(): return row('listen', 'Voice: listening', 'yes', 'The engine that turns speech into text is here.')
    return row('listen', 'Voice: listening', 'no', 'This copy of DENBOX has no engine that turns speech into text. Typing works.', 'help:voice', 'About voice')


def speaks(voices):
    n = len(voices(True)); return row('speak', 'Voice: speaking', 'yes', 'macOS has %s on this Mac.' % ('one voice' if n == 1 else '%d voices' % n)) if n else row('speak', 'Voice: speaking', 'no', 'macOS named no voice.', 'help:voice', 'About voice')


def makes(missing):
    names = dict(png='pictures', mp4='videos'); have, lack = ([names[k] for k in names if (k in missing) is no] for no in (False, True)); say = ' and '.join
    if not lack: return row('make', 'Pictures and videos', 'yes', 'The engines for both are here.')
    return row('make', 'Pictures and videos', 'no', ('Here: %s. ' % say(have) if have else '') + 'Not in this copy of DENBOX: %s. That is optional.' % say(lack), 'help:make-something', 'What DENBOX can make')


def knowledge(load):
    name, add = 'Knowledge', ('knowledge', 'Open Knowledge')
    if not P('knowledge/knowledge.db').exists(): return row('knowledge', name, 'unknown', 'Nothing is in it yet, so there is nothing to search.', *add)
    k = load('knowledge.py'); db = k['connect']()
    try:
        n = db.execute('select count(*) from docs').fetchone()[0]
        if not n: return row('knowledge', name, 'unknown', 'Nothing is in it yet, so there is nothing to search.', *add)
        for (text,) in db.execute('select max(text) from chunks group by doc limit 20').fetchall():   # one of them is enough: a single lost document is told in Knowledge itself
            words = re.findall(r'\w{3,}', text)[:8]
            if words and k['search'](db, ' '.join(words), limit=1): return row('knowledge', name, 'yes', 'A search was tried and found something. %s.' % ('One document is in it' if n == 1 else '%d documents are in it' % n) + ('' if k['_embedder']() else ' It searches by words only, because this Mac has no language model for meaning.'))
        return row('knowledge', name, 'no', 'A search was tried and found nothing, although something is in it.', *add)
    finally: db.close()


def backed(last, now):
    name, fix = 'Last backup', ('backup', 'Back up chats, files and cases…')
    try: last = float(last)
    except (TypeError, ValueError): last = 0
    if not 0 < last <= now + 60: return row('backup', name, 'no', 'None is known. Backups made before this version are not counted.', *fix)
    days = int((now - last) // 86400); text = time.strftime('%Y-%m-%d', time.localtime(last)) + '. DENBOX does not know whether the file is still there.'
    return row('backup', name, 'yes', text) if days <= OLD else row('backup', name, 'no', 'More than %d days ago: %s' % (OLD, text), *fix)


def look(hub, health, voices, last, now=None, load=runpy.run_path):
    """All lines. A look that fails says so, and the others go on."""
    out = []
    for key, name, f in (('model', 'A model that answers', lambda: model(hub, health)), ('listen', 'Voice: listening', listens), ('speak', 'Voice: speaking', lambda: speaks(voices)),
                         ('make', 'Pictures and videos', lambda: makes(load('registry.py')['missing'])), ('knowledge', 'Knowledge', lambda: knowledge(load)), ('backup', 'Last backup', lambda: backed(last, now or time.time()))):
        try: out.append(f())
        except Exception: out.append(row(key, name, 'unknown', 'It could not be looked at.', 'diagnostics', 'Open Diagnostics'))
    return out
