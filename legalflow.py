"""Coordinator-side entry for legal case chats (chats whose project is "Case: <name>").

Called by coordinator.py while it holds the GPU lock. Returns a result dict for the
conversation, or None when the request is not case work and the normal worker should run.
"""
import json, re, runpy, signal, subprocess, types

cs = types.SimpleNamespace(**runpy.run_path('casestore.py'))
QUOTED = re.compile(r'[“"]([^”"\n]{25,600})[”"]')


def warning(case):
    """Paragraphs naming the originals of the case that are missing or were changed, and scans that could not be read completely; '' when there are none."""
    db = cs.connect()
    try:
        cid = cs.case_id(db, case, create=False)
        gone, part = (cs.lost(db, cid), cs.partly(db, cid)) if cid else ({}, [])
    finally:
        db.close()
    return (('⚠️ **Originals that can no longer be checked.** What is cited from them rests only on the text stored earlier. '
            'Import the same file again to put it back.\n\n' +
            '\n'.join(f'- {label} ({name}): its original is {what}' for label, name, what in gone.values()) + '\n\n') if gone else '') + (
            '⚠️ **Scans that could not be read completely.** Something may be missing in what is said about them. Look at the pages themselves.\n\n' +
            '\n'.join('- ' + line for line in part) + '\n\n' if part else '')


def careful(case, answer, every=False):
    """The answer with the note about text read from pictures: the cited pages, or with `every` all such documents of the case."""
    db = cs.connect()
    try:
        cid = cs.case_id(db, case, create=False)
        note = cs.careful(cs.scans(db, cid, None if every else answer)) if cid else ''
    finally:
        db.close()
    return answer + ('\n\n' + note if note else '')


def verify_quotes(case, question, past):
    """Deterministic check: does each quoted passage appear word-for-word in the case documents?"""
    db = cs.connect()
    try:
        cid = cs.case_id(db, case, create=False)
        if cid is None or not cs.documents(db, cid):
            return 'This case has no documents to check quotations against yet.'
        target = re.search(r'\bD(\d+)\b', question)
        exclude = None
        if target:
            doc = db.execute('select * from documents where case_id=? and label=?', (cid, 'D' + target.group(1))).fetchone()
            if not doc:
                return f'There is no document D{target.group(1)} in this case.'
            text = '\n'.join(p['text'] for p in cs.passages(db, doc['id']))
            exclude, subject = doc['id'], f'{doc["label"]} ({doc["filename"]})'
        else:
            text = next((b for a, b, _ in reversed(past) if b and not a.startswith('Read ')), '')
            subject = 'the previous answer in this conversation'
        quotes = list(dict.fromkeys(QUOTED.findall(text)))
        if not quotes:
            return f'No quotation of 25 characters or more was found in {subject}.'
        lines, found = [], 0
        gone = {label: what for label, _, what in cs.lost(db, cid).values()}
        for quote in quotes[:80]:
            every = cs.find_quote(db, cid, quote, exclude)
            hits = [h for h in every if h.split()[0] not in gone]
            found += bool(hits)
            if every and not hits:
                lines.append('- ⚠️ **Not confirmed:** “' + quote[:140] + ('…' if len(quote) > 140 else '') + '” — only in ' +
                             ', '.join(f'{h} (its original is {gone[h.split()[0]]})' for h in every[:4]))
                continue
            lines.append(('- ✅ ' if hits else '- ⚠️ **Not found in any other case document:** ') + '“' + quote[:140] +
                         ('…' if len(quote) > 140 else '') + '”' + (' — ' + ', '.join(hits[:4]) if hits else ''))
        return (f'**Quotation check · {subject}**\n\n{found} of {len(quotes[:80])} quotation(s) match a case document word for word '
                '(ignoring spacing and quote-mark style).\n\n' + '\n'.join(lines) +
                '\n\n*This checks wording only. It does not check paraphrases, legal citations, or whether the source is authentic.*')
    finally:
        db.close()


def run(turn_id, request, question, past, case, resources):
    result = _run(turn_id, request, question, past, case, resources)
    if result and result.get('answer'):
        result['answer'] = warning(case) + result['answer']
    return result


def _run(turn_id, request, question, past, case, resources):
    signal.alarm(3600)  # case indexing is long but resumable; the worker's own alarm fires first
    db = cs.connect()
    try:
        online = runpy.run_path('authority.py')['handle'](db, cs.case_id(db, case), question)
    finally:
        db.close()
    if online is not None:
        return dict(answer=online)
    if re.search(r'\b(verify|check|audit)\b.{0,40}\b(quotes?|quotations?|quoted)\b', question, re.I):
        return dict(answer=careful(case, verify_quotes(case, question, past)))
    engines = runpy.run_path('backends.py')
    if not engines['own'](engines['chosen']().get('runtime')):
        return dict(answer='Legal cases stay on this Mac, so nothing was sent to the cloud model or the other program. Choose a model that DENBOX AI runs itself in Preferences, Models.')
    try:
        resources['admit'](*engines['need'](engines['chosen']()))
    except RuntimeError as error:
        return dict(answer=str(error))
    legal = answer = None
    with subprocess.Popen(['./q4run', 'legalworker.py'], stdin=-1, stdout=-1, text=True) as worker:
        worker.stdin.write(request + '\n')
        worker.stdin.close()
        for line in worker.stdout:
            try:
                value = json.loads(line)
            except ValueError:
                continue
            if 'legal' in value:
                legal = value['legal']
            elif 'answer' in value:
                answer = value
            else:
                print(line.strip(), flush=True)
    if worker.returncode == 3:
        return None
    if answer:
        return answer if str(answer['answer']).startswith('Could not finish') else dict(answer, answer=careful(case, answer['answer']))
    if legal and worker.returncode == 0:
        print(json.dumps(dict(status='Rendering case files')), flush=True)
        try:
            text, files = runpy.run_path('legalrender.py')['render'](turn_id, legal['kind'], case)
            return dict(answer=careful(case, text, every=True), files=files)
        except Exception as error:
            return dict(answer='The analysis finished and is saved in the case, but the files could not be rendered: ' +
                               type(error).__name__ + ': ' + str(error)[:160])
    return dict(answer='The case analysis did not finish. Indexing completed so far is saved; send the request again to continue.')
