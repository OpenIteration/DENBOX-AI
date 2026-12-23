"""What an answer would give to a cloud model or another program, and why it may not (docs/DATA_PATHS.md).

A cloud answer, and one from Ollama or LM Studio at an address that is not on this Mac, goes out only after the owner has seen the
text and said yes to it, each time. For an address on this Mac the connection the owner made is enough. The words of the message are put
together here for both sides: the app shows them (preview), the worker sends them (worker4.py), and `mark` stands for exactly
that text, those files and that model. If anything differs when the worker starts, nothing is sent.

Some chats never go to either, not even on this Mac, because another program can keep a conversation or pass it on: legal cases, answers from Knowledge, what the agent read, and spoken words. store.py marks such a chat
for good (rooms.local), because later answers in it can repeat what was private, also after the first message was deleted.
"""
import hashlib, json, pathlib, runpy, sqlite3

_of = lambda name: runpy.run_path(str(pathlib.Path(__file__).resolve().with_name(name)))
secrets = _of('redact.py')['secrets']; SERVERS = _of('servers.py'); own = _of('backends.py')['own']
NO_WORDS = 'I attached these files without writing a message. Say briefly what each one contains, then ask what I would like to do with them.'
INSTEAD = ' Choose a model on this Mac in Preferences, Models, or start a new chat.'
OTHER = ' %s could keep it or pass it on. Choose a model that DENBOX AI runs itself in Preferences, Models, or start a new chat.'
LOCAL = {   # why a chat stays here (rooms.local)
    'case': 'This chat is or was part of a legal case, and legal cases stay on this Mac.',
    'knowledge': 'This chat holds answers from your Knowledge documents, and they stay on this Mac.',
    'agent': 'This chat holds what the agent did and read in apps or on the web, and that stays on this Mac.',
    'voice': 'This chat holds spoken words, and they stay on this Mac.',
}


class Refused(ValueError):
    """Nothing was sent. The text is for the owner."""


# ---------- where to
def target(entry):
    """Where an answer goes. The app and the worker have to mean the same one."""
    return [entry.get('runtime'), entry.get('address') or '', entry.get('model')]


def program(entry):
    """The name of the other program that would answer, or '' (a cloud model, or an engine of DENBOX)."""
    return SERVERS['KINDS'].get(entry.get('runtime'), {}).get('name', '')


def asks(entry):
    """Whether each answer needs a yes: a cloud model always, another program unless its address is surely on this Mac."""
    if not program(entry): return entry.get('runtime') == 'cloud'
    try: return not SERVERS['address'](entry.get('address'), 1)[1]
    except ValueError: return True


# ---------- the words, for the app and for the worker
def history(past):
    """The earlier messages as a model gets them, shortened."""
    out = []
    for a, b, files in past:
        out += [dict(role='user', content=a[:8000] if '\nAttached file text' in a else a[:1200]),
                dict(role='assistant', content=(b or '')[:12000 if a.startswith('Read ') else 3000] + ('\nFiles: ' + files if files != '[]' else ''))]
    return out


def extras(instructions='', notes=(), style='', skill='', rule=''):
    """What the owner's settings add to DENBOX's own instructions for the model."""
    s = '\nUser preferences: ' + (instructions or '')[:6000]
    if notes: s += '\nNotes the owner saved for you. Use them when they matter, without reciting them:\n- ' + '\n- '.join(n.replace('\n', ' ') for n in notes)
    if style: s += '\nFor this answer: ' + style[:200]
    if rule: s += '\n' + rule[:1200]
    if skill: s += '\nThe owner chose this skill for the answer. Follow it:\n' + skill[:12000]
    return s


def last(q, block=''):
    return q + ('\n\n' + block if block else '')


def stays(n):
    """What the owner is told when earlier messages were left out (Store.past_away), or ''."""
    return n and '%d earlier message%s of this chat. An older version of DENBOX AI wrote in it, so this model gets only what it or another such model was asked itself, and not the instructions of the chat.' % (n, '' if n == 1 else 's') or ''


def mark(entry, q, past, block='', **told):
    return hashlib.sha256(json.dumps([target(entry), history([list(p) for p in past]), extras(**told), last(q, block)]).encode()).hexdigest()


# ---------- for the app
def preview(entry, q, past, block='', files=(), **own):
    """What the page shows before the yes. Nothing is sent by this."""
    q = q or NO_WORDS; told, more, whole = history(past), extras(**own), last(q, block); found = {}
    for where, text in (('your message', q), ('your files', whole), ('your instructions, notes or skill', more), *(('an earlier message', m['content']) for m in told)):
        for s in secrets(text): found.setdefault(s['id'], dict(s, where=where))
    parts = [('Your message', q), ('Text read from your files: ' + ', '.join(f['name'] for f in files), block),
             ('Earlier messages in this chat (%d)' % len(told), '\n\n'.join(('You: ' if m['role'] == 'user' else 'Answer: ') + m['content'] for m in told)),
             ('Instructions for the assistant, character or chat', (own.get('instructions') or '')[:6000]), ('Your notes from Memory', '\n'.join('- ' + n for n in own.get('notes') or ())),
             ('The skill you chose', (own.get('skill') or '')[:12000]), ('How to answer', (own.get('style') or '')[:200])]
    other = program(entry); name, _, chosen = (entry['model'], '', '') if other else entry['model'].partition(':')
    left = ['DENBOX AI’s own instructions for the model go with it. They hold nothing of yours.']
    if any(f.get('kind') in ('image', 'sound') for f in files): left.append('Pictures, sound and video themselves are not sent, only the text read from them on this Mac.')
    if other:
        left.append('%s decides what it keeps or passes on.' % other + (' ' + SERVERS['KINDS'][entry['runtime']]['about'] if entry['runtime'] == 'lmstudio' else ''))
        if entry['address'].startswith('http:'): left.append('The connection is not encrypted, so others in the same network could read the text.')
    return dict(mark=mark(entry, q, past, block, **own), model=name, program=other, provider='%s at %s, which is not this Mac' % (other, entry['address'].split('://')[1]) if other else 'Hugging Face Inference Providers, ' + ('which passes it to ' + chosen if chosen else 'which passes it to a company that runs this model'),
                parts=[dict(title=t, text=text) for t, text in parts if text], left=left, secrets=list(found.values()))


def blocked(db, room, cards=(), spoken=False, other=''):
    """Why nothing from this chat may go to a cloud model or to the program `other`, or ''. `cards` are the files sent with the message."""
    why = _blocked(db, room, cards, spoken); return why and why + (OTHER % other if other else INSTEAD)


def _blocked(db, room, cards, spoken):
    if spoken: return 'Your spoken words stay on this Mac.'
    why = (db.execute('select local from rooms where id=?', (room,)).fetchone() or [''])[0]
    if why: return LOCAL.get(why, LOCAL['case'])
    for (a,) in db.execute("select attached from turns where room=? and attached not in ('[]','')", (room,)):
        try: cards = [*cards, *(c for c in json.loads(a) if isinstance(c, dict))]
        except (ValueError, TypeError): return 'The files of an earlier message in this chat could not be checked, so nothing was sent.'
    return private(db, cards) if cards else ''


def private(db, cards):
    """Why one of these files stays on this Mac, or ''. Files are compared by their contents, so another name changes nothing."""
    for path, table, says in (('cases/cases.db', 'documents', 'belongs to a legal case'), ('knowledge/knowledge.db', 'docs', 'is in Knowledge')):
        p = pathlib.Path(path).resolve()
        if not p.exists(): continue
        try:
            with sqlite3.connect('%s?mode=ro' % p.as_uri(), uri=True) as other: known = {r[0] for r in other.execute('select sha256 from ' + table)}
            other.close()
        except sqlite3.Error: return 'Your %s could not be checked, so files are not sent.' % ('legal cases' if 'cases' in path else 'Knowledge documents')
        for c in cards:
            if c.get('sha256') in known: return '“%s” %s, so it stays on this Mac.' % (c.get('name'), says)
    want = {(c.get('size'), c.get('sha256')): c.get('name') for c in cards}; sizes = {s for s, _ in want}
    for files, why in db.execute("select t.files,r.local from turns t join rooms r on r.id=t.room where r.local<>'' and t.files not in ('[]','')"):
        try: names = [pathlib.Path(n).name for n in json.loads(files)]
        except (ValueError, TypeError): continue
        for f in (pathlib.Path('artifacts') / n for n in names):
            if f.is_file() and f.stat().st_size in sizes:
                name = want.get((f.stat().st_size, hashlib.sha256(f.read_bytes()).hexdigest()))
                if name: return '“%s” comes from a chat that stays on this Mac. %s' % (name, LOCAL.get(why, LOCAL['case']))
    return ''


# ---------- for the worker
def gate(entry, grant, turn, mark):
    """The same checks once more in the process that sends, against the history itself: whatever started it, and whatever the window
    believed. Raises Refused. `grant` came through the pipe: where to, the key, and for what the owner said yes."""
    if own(entry.get('runtime')): return
    if not isinstance(grant, dict) or target(grant) != target(entry): raise Refused('Nothing was sent. The model that answers changed, or this was not asked from a chat. Send the message again.')
    try:
        with sqlite3.connect(pathlib.Path('history.db').resolve().as_uri() + '?mode=ro', uri=True) as db: room = db.execute('select room from turns where id=?', (turn,)).fetchone(); why = blocked(db, room[0], other=program(entry)) if room else ''
        db.close()
    except sqlite3.Error: raise Refused('Nothing was sent. The chat could not be checked for what has to stay on this Mac.')
    if not room: raise Refused('Nothing was sent. This message is in no chat, so it could not be checked for what has to stay on this Mac.')
    if why: raise Refused('Nothing was sent. ' + why)
    if asks(entry) and grant.get('mark') != mark: raise Refused('Nothing was sent. What would be sent is not what you were shown. Send the message again to see it.' if grant.get('mark') else 'Nothing was sent. This model is not on this Mac, and each of its answers needs your yes in the chat.')


def before(yes, entry, texts):
    """Directly before each request of cloud.py and servers.py; one answer can take several. `yes` is what their allow() was given: the
    check above, made again because the chat may have become private meanwhile, and the secrets the owner decided about."""
    if not yes.get('check') or target(yes) != target(dict(yes, **entry)): raise Refused('Nothing was sent. Only an answer in a chat goes to a model that DENBOX AI does not run itself.')
    yes['check']()
    for s in (s for t in texts for s in secrets(t)) if asks(entry) else ():
        if s['id'] not in yes.get('secrets', ()): raise Refused('Nothing was sent. The text holds something that looks like a %s (%s), and you have not decided about it.' % (s['kind'], s['hint']))
