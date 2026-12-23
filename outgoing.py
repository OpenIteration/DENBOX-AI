"""What a cloud answer would send, and why it may not (docs/DATA_PATHS.md).

A cloud answer goes out only after the owner has seen the text and said yes to it, each time. The words of the message are put
together here for both sides: the app shows them (preview), the worker sends them (worker4.py), and `mark` stands for exactly
that text, those files and that model. If anything differs when the worker starts, cloud.py sends nothing.

Some chats never go out: legal cases, answers from Knowledge, what the agent read, and spoken words. store.py marks such a chat
for good (rooms.local), because later answers in it can repeat what was private, also after the first message was deleted.
"""
import hashlib, json, pathlib, runpy, sqlite3

secrets = runpy.run_path(str(pathlib.Path(__file__).resolve().with_name('redact.py')))['secrets']
NO_WORDS = 'I attached these files without writing a message. Say briefly what each one contains, then ask what I would like to do with them.'
INSTEAD = ' Choose a model on this Mac in Preferences, Models, or start a new chat.'
LOCAL = {   # why a chat stays here (rooms.local)
    'case': 'This chat is or was part of a legal case, and legal cases stay on this Mac.',
    'knowledge': 'This chat holds answers from your Knowledge documents, and they stay on this Mac.',
    'agent': 'This chat holds what the agent did and read in apps or on the web, and that stays on this Mac.',
    'voice': 'This chat holds spoken words, and they stay on this Mac.',
}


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


def mark(model, q, past, block='', **own):
    return hashlib.sha256(json.dumps([model, history([list(p) for p in past]), extras(**own), last(q, block)]).encode()).hexdigest()


# ---------- for the app
def preview(model, q, past, block='', files=(), **own):
    """What the page shows before a cloud answer. Nothing is sent by this."""
    q = q or NO_WORDS; told, more, whole = history(past), extras(**own), last(q, block); found = {}
    for where, text in (('your message', q), ('your files', whole), ('your instructions, notes or skill', more), *(('an earlier message', m['content']) for m in told)):
        for s in secrets(text): found.setdefault(s['id'], dict(s, where=where))
    parts = [('Your message', q), ('Text read from your files: ' + ', '.join(f['name'] for f in files), block),
             ('Earlier messages in this chat (%d)' % len(told), '\n\n'.join(('You: ' if m['role'] == 'user' else 'Answer: ') + m['content'] for m in told)),
             ('Instructions for the assistant, character or chat', (own.get('instructions') or '')[:6000]), ('Your notes from Memory', '\n'.join('- ' + n for n in own.get('notes') or ())),
             ('The skill you chose', (own.get('skill') or '')[:12000]), ('How to answer', (own.get('style') or '')[:200])]
    name, _, chosen = model.partition(':')
    left = ['DENBOX AI’s own instructions for the model go with it. They hold nothing of yours.']
    if any(f.get('kind') in ('image', 'sound') for f in files): left.append('Pictures, sound and video themselves are not sent, only the text read from them on this Mac.')
    return dict(mark=mark(model, q, past, block, **own), model=name, provider='Hugging Face Inference Providers, ' + ('which passes it to ' + chosen if chosen else 'which passes it to a company that runs this model'),
                parts=[dict(title=t, text=text) for t, text in parts if text], left=left, secrets=list(found.values()))


def blocked(db, room, cards=(), spoken=False):
    """Why nothing from this chat may go to a cloud model, or ''. `cards` are the files sent with the message."""
    if spoken: return 'Your spoken words stay on this Mac. Choose a model on this Mac in Preferences, Models.'
    why = (db.execute('select local from rooms where id=?', (room,)).fetchone() or [''])[0]
    if why: return LOCAL.get(why, LOCAL['case']) + INSTEAD
    for (a,) in db.execute("select attached from turns where room=? and attached not in ('[]','')", (room,)):
        try: cards = [*cards, *(c for c in json.loads(a) if isinstance(c, dict))]
        except (ValueError, TypeError): return 'The files of an earlier message in this chat could not be checked, so nothing was sent.' + INSTEAD
    return private(db, cards) if cards else ''


def private(db, cards):
    """Why one of these files stays on this Mac, or ''. Files are compared by their contents, so another name changes nothing."""
    for path, table, says in (('cases/cases.db', 'documents', 'belongs to a legal case'), ('knowledge/knowledge.db', 'docs', 'is in Knowledge')):
        p = pathlib.Path(path).resolve()
        if not p.exists(): continue
        try:
            with sqlite3.connect('%s?mode=ro' % p.as_uri(), uri=True) as other: known = {r[0] for r in other.execute('select sha256 from ' + table)}
            other.close()
        except sqlite3.Error: return 'Your %s could not be checked, so files are not sent to a cloud model.' % ('legal cases' if 'cases' in path else 'Knowledge documents') + INSTEAD
        for c in cards:
            if c.get('sha256') in known: return '“%s” %s, so it stays on this Mac.' % (c.get('name'), says) + INSTEAD
    want = {(c.get('size'), c.get('sha256')): c.get('name') for c in cards}; sizes = {s for s, _ in want}
    for files, why in db.execute("select t.files,r.local from turns t join rooms r on r.id=t.room where r.local<>'' and t.files not in ('[]','')"):
        try: names = [pathlib.Path(n).name for n in json.loads(files)]
        except (ValueError, TypeError): continue
        for f in (pathlib.Path('artifacts') / n for n in names):
            if f.is_file() and f.stat().st_size in sizes:
                name = want.get((f.stat().st_size, hashlib.sha256(f.read_bytes()).hexdigest()))
                if name: return '“%s” comes from a chat that stays on this Mac. %s' % (name, LOCAL.get(why, LOCAL['case'])) + INSTEAD
    return ''
