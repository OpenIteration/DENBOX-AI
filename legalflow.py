"""Coordinator-side entry for legal case chats (chats whose project is "Case: <name>").

Called by coordinator.py while it holds the GPU lock. Returns a result dict for the
conversation, or None when the request is not case work and the normal worker should run.
"""
import json, re, runpy, signal, subprocess, types

cs = types.SimpleNamespace(**runpy.run_path('casestore.py'))


CHANGE = re.compile(r'\s*(?:please\s+|(?:can|could|would) you\s+(?:please\s+)?)?(?:(?:remove|delete|discard|drop|throw (?:away|out)|take (?:away|out))\s+(?:the\s+)?(?:document\s+|file\s+|paper\s+)?D\s?\d{1,6}'
                    r'(?:\s+(?:from|out of)\s+(?:this|the|my)\s+(?:case|documents|evidence))?|(?:mark|file|treat|use|set|classify|categori[sz]e|change)\s+(?:document\s+)?D\s?\d{1,6}\s+(?:as|to)\s+[^?.\n]{3,60}'
                    r'|(?:no,?\s+)?D\s?\d{1,6}\s+(?:is|was)(?:\s+not|n[’\']t)?\s+(?:actually\s+|really\s+)?(?:the|my|an?|her|his|their)\b[^?.,;\n]{0,50}\b(?:declaration|statement|affidavit|report|record|letter|form|notice|paper|document))[.!\s]*(?:please|thanks|thank you)?[.!?\s]*', re.I)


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
    """Does each quoted passage stand letter by letter in the documents of the case, and at the place that is cited beside it? A quotation that is not checked is named."""
    db = cs.connect()
    try:
        cid = cs.case_id(db, case, create=False)
        if cid is None or not cs.documents(db, cid):
            return 'This case has no documents to check quotations against yet.'
        target = re.search(r'\bD\s?(\d{1,6})\b', question, re.I)
        exclude = None
        if target:
            doc = db.execute('select * from documents where case_id=? and label=?', (cid, 'D' + target.group(1))).fetchone()
            if not doc:
                return f'There is no document D{target.group(1)} in this case.'
            text = '\n'.join(p['text'] for p in cs.passages(db, doc['id']))
            exclude, subject = doc['id'], f'{doc["label"]} ({doc["filename"]})'
        else:   # the last answer that is neither the text of an added file nor such a check itself
            text = next((b for a, b, _ in reversed(past) if b and not cs.imported(b) and '**Quotation check · ' not in b), '')
            subject = 'the previous answer in this conversation'
        quotes = cs.quotations(text)
        if not quotes:
            return f'No quotation was found in {subject}. Only words in quotation marks are checked.'
        lines, short, found, seen = [], [], 0, set()
        gone = {label: what for label, _, what in cs.lost(db, cid).values()}
        shown = lambda q: '“' + q[:140] + ('…' if len(q) > 140 else '') + '”'
        there = lambda refs: ', '.join(refs[:4]) + (f' and {len(refs) - 4} more' if len(refs) > 4 else '')
        for _, end, quote in quotes:
            cited = [] if target else cs.cited_at(text, end)
            if (cs.norm(quote).lower(), tuple(cited)) in seen:
                continue
            seen.add((cs.norm(quote).lower(), tuple(cited)))
            if len(quote.split()) < 3:
                short.append(shown(quote))
                continue
            every = cs.find_quote(db, cid, quote, exclude)
            hits = [h for h in every if h.split()[0] not in gone]
            placed = [h for h in every for p in cited for label, page, para in cs.cited_at(h, 0) if p[0] == label and p[1] in (None, page) and p[2] in (None, para)]
            if every and not hits:
                lines.append('- ⚠️ **Not confirmed:** ' + shown(quote) + ' — only in ' + ', '.join(f'{h} (its original is {gone[h.split()[0]]})' for h in every[:4]))
            elif hits and cited and not placed:
                lines.append('- ⚠️ **Not at the cited place:** ' + shown(quote) + ' — it stands in ' + there(hits))
            else:
                found += bool(hits)
                lines.append(('- ✅ ' if hits else '- ⚠️ **Not found in any other case document:** ' if target else '- ⚠️ **Not found in any case document:** ') + shown(quote) + (' — ' + there(hits) if hits else ''))
        return (f'**Quotation check · {subject}**\n\n' + (f'{found} of {len(lines)} quotation(s) stand letter by letter in a case document (ignoring spacing and the style of the quotation marks).\n\n' if lines else '') +
                '\n'.join(lines) + ('\n\n' * bool(lines) + f'**Not checked**, because one or two words say too little: {", ".join(short)}.' if short else '') +
                '\n\n*This checks the wording of quotations only. It does not check paraphrases, legal citations, or whether the source is authentic.*')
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
    if CHANGE.fullmatch(question):   # said by hand in the list, never read out of a sentence
        return dict(answer='Nothing was changed. Press “Documents” below the message box: there you say what each document is, and there you can remove one from the case.')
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
            text, files = runpy.run_path('legalrender.py')['render'](turn_id, legal['kind'], case, legal.get('named', ()))
            return dict(answer=careful(case, text, every=True), files=files) if files else dict(answer=text)
        except Exception as error:
            return dict(answer='The analysis is stored in the case, but its files could not be written (' + type(error).__name__ + ': ' + str(error)[:160] +
                               '). Send the same request again to make them; nothing has to be analysed anew.')
    return dict(answer='The case analysis did not finish, so there is no result. What was done so far is stored. Send the same request again, and it goes on from there.')
