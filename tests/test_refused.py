"""macOS itself refuses to read pictures now and then, for seconds or minutes (ocr.py). Then the app says so in plain words, keeps the file, reads it
when it is tried again, and never calls the page empty. First ocr.py with a macOS that refuses, then a chat, Knowledge, a legal case and an imported
file with a stand-in for the recognition. Made-up files, no model."""
import json, os, pathlib, runpy, shutil, subprocess, sys, tempfile, types
from PIL import Image
import Foundation as F
source = pathlib.Path.cwd(); P = pathlib.Path; bad = 0


def check(name, test):
    global bad
    try: got = test(); ok = got is True
    except Exception as e: got, ok = '%s: %s' % (type(e).__name__, e), False
    bad += not ok; print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' | ' + str(got)[:900]))


# ---- ocr.py: refused is something else than nothing to read, than parts that were missed, and than a damaged picture
O = runpy.run_path('ocr.py'); G = O['reading'].__globals__; real, pauses, apart = G['_handler'], G['PAUSES'], G['_apart']; G['PAUSES'] = (.01,) * len(pauses)
class Refusing:
    asked = 0
    def __init__(self, code=1): self.code = code
    def performRequests_error_(self, reqs, _): Refusing.asked += 1; return False, F.NSError.errorWithDomain_code_userInfo_('com.apple.Vision' if self.code == 13 else 'TextRecognition.CRImageReaderError', self.code, None)
with tempfile.TemporaryDirectory() as t:
    p = P(t) / 'p.png'; Image.new('RGB', (900, 600), 'white').save(p); calls = []
    def other(answer): calls.clear(); G['shut'][0], G['lame'][0], Refusing.asked = None, False, 0; return lambda p, wait: calls.append(1) or answer
    G['_handler'] = lambda p: Refusing()
    G['_apart'] = other(None); check('refused, and a new process does not help: said as refused', lambda: O['reading'](p) == ('', O['NOW']) and calls == [1] or (O['reading'](p), calls))
    G['_apart'] = other(('The tide', False)); check('refused, and a new process reads it: its text counts', lambda: O['reading'](p) == ('The tide', False))
    G['_apart'] = other(('', False)); check('refused, and a new process finds an empty page: empty', lambda: O['reading'](p) == ('', False))
    G['_apart'] = other(('', O['NOW'])); check('refused by both', lambda: O['reading'](p) == ('', O['NOW']))
    G['_apart'] = other(('', O['NOW'])); check('the next pages of a long scan do not wait as long again', lambda: O['reading'](p)[1] == O['NOW'] and Refusing.asked == 4 and (O['reading'](p), O['reading'](p)) == ((('', O['NOW']),) * 2) and Refusing.asked == 8 and calls == [1] or (Refusing.asked, calls))
    G['shut'][0] -= G['SHUT'] + 1; check('a minute later they do', lambda: O['reading'](p)[1] == O['NOW'] and Refusing.asked == 12 and calls == [1, 1] or (Refusing.asked, calls))
    G['_apart'] = other(('The tide', False)); check('when only this process is refused, the next page goes to a new one without waiting', lambda: (O['reading'](p), O['reading'](p)) == ((('The tide', False),) * 2) and Refusing.asked == 6 and calls == [1, 1] or (Refusing.asked, calls))
    calls.clear(); Refusing.asked = 0; check('the new process does not start another one, and has all pauses', lambda: O['reading'](p, apart=False) == ('', O['NOW']) and not calls and Refusing.asked > len(pauses) or (calls, Refusing.asked))
    G['_handler'] = lambda p: Refusing(13); G['_apart'] = other(('x', False)); check('a damaged picture is not called refused, and is not asked again elsewhere', lambda: O['reading'](p) == ('', True) and not calls or (O['reading'](p), calls))
    G['_handler'], G['_apart'], G['PAUSES'] = real, apart, pauses
    # the new process for real; ocr.py there is the same file with a recognition that needs no macOS
    (P(t) / 'ocr.py').write_text((source / 'ocr.py').read_text().replace("\n\nif __name__ == '__main__':", "\n\ndef reading(p, wait, apart): return 'read apart: %s %s %s' % (p.name, wait, apart), False\n\n\nif __name__ == '__main__':"))
    A = runpy.run_path(str(P(t) / 'ocr.py')); check('the new process is started with the picture', lambda: A['_apart'](p, 7) == ('read apart: p.png 7.0 False', False) or A['_apart'](p, 7))
    (P(t) / 'ocr.py').write_text("raise SystemExit('no')\n"); check('a new process that fails is no answer', lambda: A['_apart'](p, 7) is None)

    # a test of this project in which macOS refuses for good: never a pass (tests/real_vision.py)
    (P(t) / 'ocr.py').write_text("NOW = 'now'; faults = ['macOS says no']\ndef reading(p, *a): return ('', NOW) if p else ('words', False)\n")
    def ends(body):
        r = subprocess.run([sys.executable, '-I', '-c', "import os, runpy; os.mkdir('copy'); H = runpy.run_path(%r); H['put']('copy', '.'); O = runpy.run_path('copy/ocr.py')\n%s\nprint('PASS')" % (str(source / 'tests/real_vision.py'), body)], cwd=t, capture_output=True, text=True); shutil.rmtree(P(t) / 'copy'); return r.returncode, r.stdout
    for name, body, code, words in (('read: a pass', "assert O['reading'](0) == ('words', False)", 0, ''), ('refused and nothing else noticed: not checked', "O['reading'](1)", 75, 'NOT CHECKED: macOS refused to read a picture (macOS says no)'), ('refused, and so something is missing: not checked', "O['reading'](1); assert False", 75, 'NOT CHECKED'),
                                    ('wrong before macOS refused: a failure', "O['reading'](0); assert False", 1, ''), ('counted as wrong before macOS refused: a failure', "O['reading'](1); H['stop'](2)", 1, '2 checks failed')):
        check('a test here, ' + name, lambda: (r := ends(body))[0] == code and words in r[1] and ('NOT CHECKED' in r[1]) == (code == 75) or r)


def picture(n): return Image.new('RGB', (595, 842), (40 + 20 * n,) * 3)
STAND_IN = """import io, json, pathlib
from PIL import Image
def reading(p, wait=40):   # a file, or the bytes of a page
    n = round((Image.open(io.BytesIO(p) if isinstance(p, bytes) else p).convert('L').getpixel((100, 100)) - 40) / 20); no = json.loads(pathlib.Path('refuse').read_text()); text = 'Sheet %d names the code Q%d%d. The second line of it.' % (n, n, n) if n else ''
    return ('', 'now') if n in no['all'] else (text[:27], 'now') if n in no['parts'] else (text, False)
"""
def pdf(path, pages):
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    c = canvas.Canvas(str(path), pagesize=(595, 842))
    for n in pages: c.drawImage(ImageReader(picture(n)), 0, 0, 595, 842); c.showPage()
    c.save()


with tempfile.TemporaryDirectory() as folder:
    for name in ('knowledge.py', 'own.py', 'caseingest.py', 'casestore.py', 'attachments.py', 'importfile.py', 'legalflow.py', 'legalrender.py', 'authority.py', 'health.py'): shutil.copy(source / name, folder)
    os.chdir(folder); P('own').mkdir(); P('artifacts').mkdir(); own = P('own'); P('ocr.py').write_text(STAND_IN)
    def refuse(all_=(), parts=()): P('refuse').write_text(json.dumps(dict(all=list(all_), parts=list(parts))))
    P('q4run').write_text('#!/bin/sh\necho A grey picture.\n'); P('q4run').chmod(0o755)
    picture(3).save(own / 'photo.png'); picture(0).save(own / 'blank.png'); pdf(own / 'scan.pdf', [1, 2, 0, 4]); pdf(own / 'one.pdf', [5])
    load = lambda n: types.SimpleNamespace(**runpy.run_path(n)); A, R, k, cs, flow = map(load, ('attachments.py', 'caseingest.py', 'knowledge.py', 'casestore.py', 'legalflow.py'))
    item = lambda n, kind: dict(path=str(own / n), name=n, kind=kind); LIES = ('none was found', 'no text could be read', 'no readable text', 'no recognisable text', 'has no text', 'no text found')
    honest = lambda *texts: not [l for t in texts for l in LIES if l in str(t).lower()]

    # ---- a file in a chat
    refuse([2, 3, 5], [4]); both = [item('photo.png', 'image'), item('scan.pdf', 'pdf'), item('one.pdf', 'pdf')]
    for vision in (False, True):
        b, _, notes = A.read_all(both, vision=vision); how = ' (the model sees pictures)' if vision else ''
        check('chat: the model is told that macOS could not read it, and not that there is no text' + how, lambda: honest(b, notes) and b.count('macOS could not read this picture just now. ' + cs.AGAIN) == 1 and 'macOS could not read page 2 just now' in b and 'macOS could not read parts of page 4 just now' in b or (b, notes))
        check('chat: the pages that were read are given' + how, lambda: 'Q11' in b and 'Page 4: ' in b or b)
        g = A.gaps(b); check('chat: the owner reads it below the answer, with what to do' + how, lambda: '“photo.png”; “scan.pdf”, pages 2, 4; “one.pdf”, page 1.' in g and 'The file stays with your message' in g and 'Regenerate' in g and g.count('macOS') == 1 or g)
    refuse(); b = A.read_all(both, vision=False)[0]; check('chat: tried again, it is read, and nothing is said', lambda: 'Q33' in b and 'Q22' in b and 'Q55' in b and 'macOS could not' not in b and A.gaps(b) == '' or b)
    b = A.read_all([item('blank.png', 'image')], vision=False)[0]; check('chat: a picture that really has no text is called so', lambda: 'none was found' in b and A.gaps(b) == '' or b)
    P('own/sly.txt').write_text('macOS could not read this picture just now'); check('chat: words inside a file do not make the note', lambda: A.gaps(A.read_all([item('sly.txt', 'text')])[0]) == '')

    # ---- Knowledge
    refuse([2, 3], [4]); db = k.connect(); photo, new = k.add(db, own / 'photo.png'); scan = k.add(db, own / 'scan.pdf')[0]
    seen = lambda: {d['name']: d for d in k.listing(db)['docs']}; kept = lambda row: (P('knowledge/originals') / row['stored']).read_bytes()
    check('Knowledge: the picture is kept, not refused as without text', lambda: new and photo['passages'] == 0 and kept(photo) == (own / 'photo.png').read_bytes())
    check('Knowledge: the list says it and offers to read again', lambda: all(d['again'] and 'macOS could not read' in d['note'] and 'Press Read again' in d['note'] for d in seen().values()) or seen())
    line = '*Not read yet: “photo.png”; “scan.pdf”, pages 2, 4. macOS could not read them when added. Press Read again in Preferences, Knowledge.*'
    check('Knowledge: below an answer stands what was not searched', lambda: k.unread(db) == '\n\n' + line and k.unread(db, [photo['id']]).count('“') == 1 and k.unread(db, []) == '' or k.unread(db))
    found = k.search(db, 'Q11 code sheet'); a = k.finished('Yes [1].\n\n' + line, found); check('Knowledge: the line is not doubled when the model copies it', lambda: 'Not read yet' not in a or a)
    held = lambda: [tuple(r) for r in db.execute('select * from chunks')]; before = held()
    def again(row):
        try: return k.add(db, P('knowledge/originals') / row['stored'], row['name'])
        except k.Refused as e: return str(e)
    check('Knowledge: read again while macOS still refuses: said, and nothing changes', lambda: 'still could not read' in again(photo) and 'still could not read' in again(scan) and before == held())
    refuse([1], []); check('Knowledge: a new reading that lacks another page does not take the place', lambda: 'still' in again(scan) and before == held())
    refuse([2], []); row, _ = again(scan); check('Knowledge: a better reading does, under the same number', lambda: row['id'] == scan['id'] and 'page 2.' in k.unread(db, [row['id']]) and 'Q44' in held()[-1][-1] or (dict(row), held()))
    refuse(); check('Knowledge: then all of it is read', lambda: [again(r)[1] for r in (photo, scan)] == [False, False] and k.unread(db) == '' and not any(d['again'] for d in seen().values()) and {p['name'] for p in k.search(db, 'Q33 Q22')} >= {'photo.png', 'scan.pdf'} or seen())
    count = lambda t: db.execute('select count(*) from ' + t).fetchone()[0]; check('Knowledge: no passage is there twice', lambda: count('chunks') == count('chunk_index') == sum(d['passages'] for d in seen().values()) and kept(photo) == (own / 'photo.png').read_bytes() or (count('chunks'), count('chunk_index')))
    # a document that is removed while it is read again stays removed: none of its words comes back
    picture(4).save(own / 'late.png'); refuse([4], []); late = k.add(db, own / 'late.png')[0]; refuse(); before = held(), count('chunk_index'), count('sentences')
    def meanwhile(p): other = k.connect(); k.remove(other, late['id'], lambda f: f.unlink()); other.close(); return [['Words of a removed paper Q44.']], ''
    def tried():
        try: return k.read_again(db, late, types.SimpleNamespace(read_pages=meanwhile))
        except k.Refused as e: return str(e)
    check('Knowledge: a document removed while it is read again leaves nothing behind', lambda: 'was removed' in str(t := tried()) and (held(), count('chunk_index'), count('sentences')) == before and not db.in_transaction or (t, [h[-1] for h in held()]))
    def add(n):
        try: return k.add(db, own / n)
        except k.Refused as e: return str(e)
    check('Knowledge: a picture that really has no text is still refused with that reason', lambda: add('blank.png') == 'blank.png has no text that could be read.' or add('blank.png'))
    db.close(); refuse([5]); r = subprocess.run([sys.executable, '-I', 'knowledge.py', 'add'], input=json.dumps([[str(own / 'one.pdf'), 'one.pdf']]) + '\n', capture_output=True, text=True, timeout=60)
    check('Knowledge: the adding process says it with the name', lambda: '"added": "one.pdf (macOS could not read all of it just now)"' in r.stdout or r.stdout + r.stderr)

    # ---- a legal case
    refuse([2, 3], [4]); one, two = (R.ingest('Quay', own / n, n) for n in ('photo.png', 'scan.pdf')); db = cs.connect(); cid = cs.case_id(db, 'Quay', create=False)
    docs = lambda: cs.documents(db, cid); texts = lambda d: {r['page']: r['text'] for r in cs.passages(db, d['id'])}
    check('case: said when it is added, with what to do', lambda: honest(one, two.replace('1 page(s) have no readable text', '')) and all('macOS could not read' in t and 'Import the same file again' in t and 'original is kept' in t for t in (one, two)) or (one, two))
    check('case: only the page that is really empty is counted as empty', lambda: '1 page(s) have no readable text' in docs()[1]['note'] or docs()[1]['note'])
    w = flow.warning('Quay'); check('case: every answer names it', lambda: '- D1 (photo.png): macOS could not read it when the file was added. Import the same file again to read it\n- D2 (scan.pdf): macOS could not read pages 2, 4 when' in w or w)
    check('case: the reports name it', lambda: 'D1 (photo.png): page 1; D2 (scan.pdf): page 2, 4.' in load('legalrender.py').document_blocks(docs())[-1][1] or load('legalrender.py').document_blocks(docs())[-1])
    db.execute("insert into facts(case_id,doc_id,passage_id,quote) values(?,?,1,'old')", (cid, docs()[1]['id'])); db.execute("update documents set facts_version='x'"); db.commit(); held = lambda: [tuple(r) for r in db.execute('select * from passages')]; was = held()
    facts = lambda: db.execute('select count(*) from facts').fetchone()[0]
    check('case: imported again while macOS still refuses: said, and nothing changes', lambda: 'still could not read' in (t := R.ingest('Quay', own / 'scan.pdf', 'scan.pdf')) and was == held() and facts() == 1 or t)
    refuse(); t = [R.ingest('Quay', own / n, n) for n in ('photo.png', 'scan.pdf')]
    check('case: imported again, it is read, under the same label', lambda: all('was read again' in x and 'macOS' not in x for x in t) and len(docs()) == 2 and 'Q33' in texts(docs()[0])[1] and set(texts(docs()[1])) == {1, 2, 4} or t)
    check('case: the search finds the new text and no old one', lambda: [r['page'] for r in cs.search(db, cid, 'Q22')] == [2] and len(cs.search(db, cid, 'Q11')) == 1 and flow.warning('Quay') == '' or flow.warning('Quay'))
    db.execute("insert into passage_index(passage_index) values('integrity-check')"); check('case: facts from the old reading are gone and will be looked for again', lambda: not facts() and {d['facts_version'] for d in docs()} == {''})
    db.commit(); check('case: a complete file is not read into the case twice', lambda: 'Nothing was added' in R.ingest('Quay', own / 'scan.pdf', 'scan.pdf')); db.close()

    # ---- an imported file
    def imported(n, **env):
        r = subprocess.run([sys.executable, '-I', 'importfile.py'], input=json.dumps([1, str(own / n), n]) + '\n', capture_output=True, text=True, timeout=60, env=dict(os.environ, **env)); return json.loads(r.stdout.splitlines()[-1])['answer']
    refuse([3, 5]); check('import: a picture: said, and the picture stays', lambda: '[macOS could not read this picture just now. %s The picture is kept here. Import it again' % cs.AGAIN in (t := imported('photo.png')) and P('artifacts/Harbor-1.png').is_file() or t)
    check('import: a scan of which nothing was read is not called an unsuitable file', lambda: 'macOS could not read page 1 just now' in (t := imported('one.pdf')) and 'Choose a supported file' not in t and honest(t) or t)
    check('import: also into a case', lambda: 'macOS could not read page 1 just now' in (t := imported('one.pdf', HARBOR_CASE='Pier')) and honest(t) or t)
    refuse(); check('import: tried again, it is read', lambda: 'Q33' in (t := imported('photo.png')) and 'macOS' not in t and 'Q55' in imported('one.pdf') or t)
    for note, want in (('macOS could not read pages 2, 5 just now; macOS could not read parts of page 3 just now', [2, 3, 5]), ('image; ' + cs.refused(), [1]), ('Parts of page 3 could not be read', []), ('', []), (None, [])): check('the note is found again: %s' % note, lambda: cs.later(note) == want and set(want) <= set(cs.gaps(note)) or cs.later(note))
    os.chdir(source)
if bad: raise SystemExit('%d of these checks failed' % bad)
print('PASS macOS refuses to read a picture: said, kept, read when tried again, never called empty')
