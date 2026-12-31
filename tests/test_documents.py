"""From a document to a citation, with documents made here: the right page, slide or sheet is named, a missing or
replaced file is reported instead of cited, and text that was cut off is announced. No model is loaded."""
import csv, hashlib, io, json, os, pathlib, re, runpy, shutil, subprocess, sys, tempfile, types, zipfile
from PIL import Image, ImageDraw, ImageFont
source = pathlib.Path.cwd(); P = pathlib.Path; bad = 0
FONT = '/System/Library/Fonts/Supplemental/Arial Unicode.ttf'


REAL = runpy.run_path(str(pathlib.Path.cwd() / 'tests/real_vision.py'))


def check(name, test):
    global bad
    try: got = test(); ok = got is True
    except Exception as e: got, ok = '%s: %s' % (type(e).__name__, e), False
    if REAL['refused'](): REAL['stop'](bad)
    bad += not ok; print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' | ' + str(got)[:500]))


def picture(lines, size=(1240, 900)):
    im = Image.new('RGB', size, 'white'); d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT, 42)
    for k, line in enumerate(lines): d.text((80, 100 + k * 80), line, fill='black', font=f)
    return im


def pdf(path, pages):
    """Each page is (text lines, picture lines or None, degrees the page is turned)."""
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    pdfmetrics.registerFont(TTFont('Test', FONT)); c = canvas.Canvas(str(path), pagesize=(595, 842))
    for text, scan, turn in pages:
        c.setFont('Test', 12)
        if scan: c.drawImage(ImageReader(picture(scan)), 0, 300, 595, 432)
        for k, line in enumerate(text): c.drawString(60, 780 - 18 * k, line)
        c.showPage()
    c.save()
    from pypdf import PdfReader, PdfWriter
    w = PdfWriter(clone_from=PdfReader(path)); [page.rotate(turn) for page, (_, _, turn) in zip(w.pages, pages)]; w.write(path)


PAGES = [(['The boat shed was painted by Ansel Virtanen in 1987.'], None, 0),
         ([], ['The winch was repaired by Odile Marchetti', 'and cost 4,310 euros.'], 0),
         ([], None, 0),
         (['The lighthouse stairs have 212 steps and one landing.'], None, 90),
         (['Der Schlüssel für die Räucherkammer hängt über dem Türrahmen.', 'Ключ от маяка хранится у смотрителя.'], None, 0),
         ([], ['The ferry licence expires on 9 May 2031.'], 90),
         (['EX-0007'], ['The anchor chain weighs 640 kilograms.'], 0)]
FACTS = [('Virtanen', 1), ('Marchetti', 2), ('212 steps', 4), ('Räucherkammer', 5), ('смотрителя', 5), ('9 May 2031', 6), ('640 kilograms', 7)]


def word(path):
    import docx
    from docx.oxml import OxmlElement
    d = docx.Document(); p = d.add_paragraph('The Gran'); p.add_run('ite quay').bold = True; p.add_run(' closes at nine.')
    p = d.add_paragraph('The toll is 12 euros.'); gone = OxmlElement('w:del'); r = OxmlElement('w:r'); t = OxmlElement('w:delText'); t.text = 'The toll is 99 euros.'
    r.append(t); gone.append(r); p._p.append(gone)
    t = d.add_table(2, 2)
    for cell, text in zip([c for r in t.rows for c in r.cells], ('Berth', 'Depth', 'North', '7.4 m')): cell.text = text
    d.save(path)


def sheets(path):
    import openpyxl
    w = openpyxl.Workbook(); w.active.title = 'Rates'
    for row in (('Berth', 'Euros'), ('North', 61), ('South', 47)): w.active.append(row)
    w.create_sheet('Empty'); s = w.create_sheet('Staff')
    for row in (('Name', 'Shift'), ('Ilse Brandt', 'night')): s.append(row)
    b = io.BytesIO(); w.save(b)
    with zipfile.ZipFile(b) as z, zipfile.ZipFile(path, 'w') as o:   # some programs write a wrong size of the sheet
        for i in z.infolist(): o.writestr(i, re.sub(rb'<dimension ref="[^"]*"', b'<dimension ref="A1"', z.read(i)))


def slides(path):
    """Twelve slides. The third has no text, and the one made last is shown second."""
    from pptx import Presentation
    p = Presentation()
    for n in range(1, 13):
        s = p.slides.add_slide(p.slide_layouts[5 if n != 4 else 6])
        if n != 4:
            r = s.shapes.title.text_frame.paragraphs[0]
            for part in ('Slide made as num', 'ber %d about harbour topic %s' % (n, 'ABCDEFGHIJKL'[n - 1])): r.add_run().text = part
    order = p.slides._sldIdLst; last = order[-1]; order.remove(last); order.insert(1, last); p.save(path)


SHOWN = {1: 1, 2: 12, 3: 2, 4: 3, 6: 5, 11: 10, 12: 11}   # place in the presentation: number the slide was made as

with tempfile.TemporaryDirectory() as folder:
    for name in ('knowledge.py', 'own.py', 'caseingest.py', 'casestore.py', 'attachments.py', 'importfile.py', 'legalflow.py', 'authority.py', 'flight.py', 'online.py', 'store.py', 'agent.py', 'characters.py', 'video.py', 'coordinator.py', 'registry.py', 'resolve.py', 'outgoing.py', 'said.py', 'redact.py', 'servers.py', 'research.py', 'resources.py', 'backends.py', 'models.py', 'tested.py', 'llamacpp.py', 'doctor.py'):
        shutil.copy(source / name, folder)
    REAL['put'](folder, source)
    os.chdir(folder); P('own').mkdir(); own = P('own')
    pdf(own / 'yard.pdf', PAGES); word(own / 'quay.docx'); sheets(own / 'rates.xlsx'); slides(own / 'talk.pptx')
    (own / 'berths.csv').write_text('berth,owner,metres\nNorth,"Quist, Ada",14\nSouth,Ravel,9\n')
    (own / 'utf16.csv').write_bytes('berth;owner\nWest;Żółkiewska\n'.encode('utf-16'))
    (own / 'bom.txt').write_bytes('﻿Tide tables are kept by Oona Falk.'.encode())
    pdf(own / 'scans.pdf', [([], ['Sheet %d names the code Q%d%d.' % (n, n, n)], 0) for n in range(1, 10)])
    load = lambda n: types.SimpleNamespace(**runpy.run_path(n))
    A, R, k, cs = load('attachments.py'), load('caseingest.py'), load('knowledge.py'), load('casestore.py')

    def run(program, request, **env):
        r = subprocess.run([sys.executable, '-I', program], input=json.dumps(request) + '\n', capture_output=True, text=True, timeout=60, env=dict(os.environ, **env))
        return next((json.loads(l)['answer'] for l in reversed(r.stdout.splitlines()) if '"answer"' in l), r.stderr)

    # ---- a file attached to a message
    def part(text, label, n): return re.split(r'(?m)^%s \d+[^:\n]*: ' % label, text)[[int(m) for m in re.findall(r'(?m)^%s (\d+)[^:\n]*: ' % label, text)].index(n) + 1]
    text, cut = A.extracted(own / 'yard.pdf')
    for fact, n in FACTS: check('attached PDF: “%s” is under page %d' % (fact, n), lambda: fact in part(text, 'Page', n) or text)
    check('attached PDF: pages read by text recognition say so', lambda: all('Apple Vision' in part(text, 'Page', n) for n in (2, 6, 7)) and 'Apple Vision' not in part(text, 'Page', 1))
    check('attached PDF: everything was read, so nothing is announced', lambda: cut == '' or cut)
    text9, cut9 = A.extracted(own / 'scans.pdf')
    check('attached scan of nine pages: what was not read is announced', lambda: all('Q%d%d' % (n, n) in text9 or str(n) in cut9 for n in range(1, 10)) or (text9[-200:], cut9))
    A.extracted.__globals__['SCANS'] = 7
    check('attached scan: the pages left out are named', lambda: A.extracted(own / 'scans.pdf')[1] == 'Pages 8, 9 of this document are pictures and were not read.' or A.extracted(own / 'scans.pdf')[1])
    check('attached Word: a word in two styles stays one word, deleted text is not read', lambda: 'Granite quay closes at nine.' in (w := A.extract(own / 'quay.docx')) and '99 euros' not in w and '7.4 m' in w or w)
    x = A.extract(own / 'rates.xlsx')
    check('attached Excel: a value stays beside its label, under its sheet', lambda: 'North | 61' in part(x, 'Sheet', 1) and 'Ilse Brandt | night' in part(x, 'Sheet', 3) or x)
    check('attached Excel: no internal numbers are read as values', lambda: sorted(set(re.findall(r'(?<![\w.])\d+', re.sub(r'(?m)^Sheet \d+', '', x)))) == ['47', '61'] or x)
    y = A.extract(own / 'talk.pptx')
    for n, made in SHOWN.items(): check('attached PowerPoint: slide %d is the one shown %d.' % (n, n), lambda: 'made as number %d about' % made in part(y, 'Slide', n) or y[:400])

    # ---- cut-off text is announced
    def dense(path, lines): picture(lines, (1500, 180 + 80 * len(lines))).save(path); return path
    long = dense(own / 'dense.png', ['Line %d of the made-up harbour ledger lists ropes and timber.' % n for n in range(1, 81)])
    block = lambda **a: A.read_all([dict(dict(name='f', kind='image'), **a)], vision=False)[0]
    check('picture with much text: the model is told where it stops', lambda: 'Line 80 of' in (b := block(path=str(long))) or 'Only the first 4,000 characters' in b or b[-200:])
    store = load('store.py').Store(); turn = store.insert('What is in it?')
    store.db.execute('update turns set response=?,extract=? where id=?', ('A list.', 'START ' + 'x' * 9000 + ' END', turn)); store.db.commit()
    check('a later question: the shortened text of an earlier file says so', lambda: 'START' in (q := store.past()[-1][0]) and ' END' not in q and 'only the first 6,000 characters' in q.lower() or q[-200:])
    store.db.execute('update turns set extract=? where id=?', ('START short END', turn))
    check('a later question: text given whole says nothing of the kind', lambda: 'characters' not in store.past()[-1][0]); store.db.close()
    (own / 'long.txt').write_text('First words. ' + 'filler ' * 4000 + 'Last words.')
    check('imported file: a cut text says so', lambda: 'Only the first 18,000 characters' in (t := run('importfile.py', [1, str(own / 'long.txt'), 'long.txt'])) and 'Last words' not in t or t[-200:])
    kept = lambda: run('importfile.py', [1, str(own / 'long.txt'), 'long.txt'], HARBOR_CASE='Long')
    check('a long file added to a case: not called half read, because the case holds all of it', lambda: 'Added to case' in (t := kept()) and 'Only the beginning is shown here.' in t and 'were read' not in t or t[-300:])
    (own / 'odd.txt').write_bytes(bytes(range(0x81, 0xff)) * 3)
    check('a text file that cannot be told: said, with what to do, and nothing is added', lambda: 'Nothing was added to the case.' in (t := run('importfile.py', [1, str(own / 'odd.txt'), 'odd.txt'], HARBOR_CASE='Long')) and 'Save it as UTF-8' in t or t[-300:])
    code = P('casestore.py').read_text(); P('casestore.py').write_text(code.replace('        shutil.copyfile(source, stored)\n', "        stored.write_text('ha'); raise OSError(28, 'No space left on device')\n"))
    check('a full disk while a file is added to a case: said so, and no half copy stays', lambda: 'Nothing was added to the case. This Mac\'s disk is full.' in (t := run('importfile.py', [1, str(own / 'bom.txt'), 'bom.txt'], HARBOR_CASE='Full')) and not [f for f in P('cases').rglob('*') if f.is_file() and f.read_bytes() == b'ha'] or t[-300:])
    P('casestore.py').write_text(code)
    check('case file: pages left without text recognition are named as such', lambda: 'not read' in (n := R.read_pages.__globals__.update(MAX_OCR_PAGES=2) or R.read_pages(own / 'scans.pdf')[1]) and '7 page' in n or n)
    R.read_pages.__globals__.update(MAX_OCR_PAGES=60)

    # ---- Knowledge: search finds the fact in the right document and place, and the citation names it
    db = k.connect(); files = ('yard.pdf', 'quay.docx', 'rates.xlsx', 'talk.pptx', 'berths.csv', 'utf16.csv', 'bom.txt')
    for n in files: k.add(db, own / n)
    def cites(query, words, where):
        hits = k.search(db, query); n = next((i for i, h in enumerate(hits, 1) if words in h['text']), None)
        if n is None: return 'not found: %s' % [h['text'][:60] for h in hits]
        lines = k.finished('It says so [%d].' % n, hits); return '- [%d] %s\n' % (n, where) in lines + '\n' or lines
    for fact, n in FACTS: check('Knowledge cites “%s” as yard.pdf, page %d' % (fact, n), lambda: cites(fact, fact, 'yard.pdf, page %d' % n))
    for n, made in SHOWN.items(): check('Knowledge cites slide %d of the presentation' % n, lambda: cites('harbour topic %s number %d' % ('ABCDEFGHIJKL'[made - 1], made), 'made as number %d about' % made, 'talk.pptx, slide %d' % n))
    check('Knowledge cites the third sheet', lambda: cites('Ilse Brandt', 'Ilse Brandt | night', 'rates.xlsx, sheet 3'))
    check('Knowledge cites the Word file without a made-up page', lambda: cites('Granite quay', 'Granite quay closes', 'quay.docx, paragraph 1'))
    check('Knowledge keeps the rows of a CSV file apart', lambda: cites('Quist', 'North,"Quist, Ada",14\nSouth,Ravel,9', 'berths.csv, line 1'))
    check('Knowledge reads UTF-16 text', lambda: cites('Żółkiewska', 'West;Żółkiewska', 'utf16.csv, line 1'))
    check('Knowledge reads text that starts with a byte mark', lambda: '﻿' not in db.execute("select text from chunks where text like '%Oona Falk%'").fetchone()[0])

    # ---- quotations: from the passage cited beside them, or it is said where they are
    found = [dict(name='yard.pdf', ext='.pdf', page=1, text="The boat shed's roof was painted by Ansel Virtanen, in 1987."), dict(name='yard.pdf', ext='.pdf', page=4, text='The lighthouse stairs have 212 steps and one landing.'),
             dict(name='quay.docx', ext='.docx', page=1, text='The Granite quay closes at nine.')]
    check('a right quotation with other quote marks is not questioned', lambda: 'heck' not in (c := k.checked('It says “the boat shed’s roof was painted by Ansel Virtanen.” [1]', found)) or c)
    check('a quotation cited to the wrong page is reported with the right one', lambda: '“the lighthouse stairs have 212 steps” is in [2] yard.pdf, page 4, not in [1]' in (c := k.checked('It says “the lighthouse stairs have 212 steps” [1], and the quay closes at nine [2][3].', found)) or c)
    check('a quotation cited to the wrong document is reported', lambda: 'is in [3] quay.docx, not in [2]' in (c := k.checked('The rule is "The Granite quay closes at nine" [2].', found)) or c)
    check('an invented quotation is still reported', lambda: 'Not found in the cited passages: “the quay never closes at all”' in (c := k.checked('“the quay never closes at all” [3]', found)) or c)
    # ---- the number of the page is in the answer, but on no page as text
    deck = found + [dict(name='plan 2027.pptx', ext='.pptx', page=3, text='The date moved to 26 March.')]
    said = lambda t: (re.findall('Not found in the cited passages: ([^.]*)', k.checked(t, deck)) or [''])[0]
    for text, extra in (('Page 4 says the stairs have 212 steps [2].', ''), ('It is on pages 1 and 4: painted in 1987, and 212 steps [1][2].', ''), ('Slide 3 moved it to 26 March [4].', ''),
                        ('“plan 2027.pptx” moved it to 26 March [4].', ''), ('Page 5 says the stairs have 212 steps [2].', '5'), ('Pages 4 and 5 say 212 steps [2].', '5'), ('Page 3 moved it to 26 March [4].', '3'),
                        ('Page 4 names 4 landings [2].', '4'), ('Page 4 is right [1].', '4'), ('The quay is on page 1 [3].', '1'), ('Page 4,000 of 212 [2].', '4,000'), ('Page 4 says 213 steps [2].', '213')):
        check('page in an answer: ' + text, lambda: said(text) == extra or said(text))
    check('a citation at the end of the sentence covers its quotation', lambda: 'not in' not in (c := k.checked('“The Granite quay closes at nine”, while the stairs have 212 steps [2][3].', found)) or c)

    # ---- the kept copy of a document is missing or was replaced
    copy = lambda n: P('knowledge/originals') / db.execute('select stored from docs where name=?', (n,)).fetchone()[0]
    yard, quay = copy('yard.pdf'), copy('quay.docx'); whole = yard.read_bytes()
    names = lambda q, **a: {h['name'] for h in k.search(db, q, **a)}
    os.chmod(yard, 0o600); yard.unlink(); lost = {}
    check('missing: not cited any more, and reported', lambda: 'yard.pdf' not in names('Ansel Virtanen boat shed', lost=lost) and lost == {'yard.pdf': 'missing'} or lost)
    check('missing: the owner is told what to do', lambda: 'yard.pdf' in (m := k.absent(lost)) and 'missing' in m and 'add' in m.lower() or m)
    check('missing: the list of documents shows it', lambda: 'missing' in next(d for d in k.listing(db)['docs'] if d['name'] == 'yard.pdf')['note'])
    def opens(n):
        try: return k.original(db, db.execute('select id from docs where name=?', (n,)).fetchone()[0])
        except k.Refused as e: return str(e)
    check('missing: opening it says so', lambda: 'missing' in str(opens('yard.pdf')))
    check('missing: adding the same file again repairs it', lambda: k.add(db, own / 'yard.pdf')[1] is False and yard.read_bytes() == whole and not yard.stat().st_mode & 0o222 and 'yard.pdf' in names('Ansel Virtanen boat shed'))
    os.chmod(quay, 0o600); quay.write_bytes(whole); lost = {}
    check('replaced: not cited any more, and reported', lambda: 'quay.docx' not in names('Granite quay closes', lost=lost) and lost == {'quay.docx': 'changed'} or lost)
    check('replaced: opening it says so', lambda: 'changed' in str(opens('quay.docx')))
    check('intact documents open', lambda: opens('yard.pdf') == yard or opens('yard.pdf'))
    db.close()

    # ---- the whole way of a question, with a stand-in for the model
    P('q4run').write_text('#!%s\nimport json,sys\nr=json.loads(sys.stdin.readline());open("given.txt","w").write(r[3]);print(json.dumps(dict(answer="Painted in 1987 [1].")))\n' % sys.executable); os.chmod('q4run', 0o755)
    P('resources.py').write_text('def admit(*a):pass\ndef sample(*a):pass\n'); P('active-model.json').write_text('{"runtime":"bundled","kind":"text","path":"made-up"}')
    P('denbox-runtime/bin').mkdir(parents=True); P('denbox-runtime/bin/python3').touch()   # the engine only has to be there: q4run above answers
    ask = lambda q, **env: run('coordinator.py', [1, q, []], HARBOR_KNOWLEDGE='1', **env)
    # With the macOS sentence model other passages are near every question; without it (a Mac that lacks it, such as GitHub's) only passages with its words are found.
    P('knowledge.py').write_text(P('knowledge.py').read_text() + "\n\nif os.environ.get('WORDS_ONLY'): _model.append(None)   # a stand-in for a Mac without the sentence model\nif os.environ.get('NO_SENSE'): _model.append(object()); vector = lambda text: None   # and for one that has it, but makes nothing of this question\n")
    quayid = k.connect().execute("select id from docs where name='quay.docx'").fetchone()[0]; near = k._embedder() is not None
    print('macOS sentence model:', 'available' if near else 'NOT available, both rounds search by words only')
    def asked(q, **env):
        P('given.txt').unlink(missing_ok=True); a = ask(q, **env)
        return a, P('given.txt').read_text() if P('given.txt').exists() else None   # None: no model was started
    told = lambda a: '“quay.docx”, because its copy in DENBOX is changed' in a
    nothing = lambda r: r[1] is None and r[0].startswith('Nothing could be answered from your documents.') and told(r[0])
    unseen = lambda r: r[1] is not None and r[0].startswith('Painted in 1987') and told(r[0]) and 'closes at nine' not in r[1]
    for how, env, others in (('asked', {}, near), ('asked by words only', dict(WORDS_ONLY='1'), False)):
        check(how + ': the answer names the lost document, and the model never saw it', lambda: unseen(r := asked('Who painted the boat shed, and when does the Granite quay close?', **env)) and 'Ansel Virtanen' in r[1] or r)
        check(how + ': a question only the lost document has the words of ' + ('is answered from the others' if others else 'starts no model'), lambda: (unseen if others else nothing)(r := asked('When does the Granite quay close?', **env)) or r)
        check(how + ': with only a lost document there is no answer from it', lambda: nothing(r := asked('When does the Granite quay close?', HARBOR_KNOWLEDGE_DOCS='[%d]' % quayid, **env)) or r)

    # ---- nothing is found: with and without documents, with and without the sentence model, in all of Knowledge and for an assistant
    yardid = k.connect().execute("select id from docs where name='yard.pdf'").fetchone()[0]; odd = 'Zebra xylophone?'; mine = lambda *ids: dict(HARBOR_KNOWLEDGE_DOCS=json.dumps(ids))
    none, gone = 'Knowledge has no documents yet, ', 'This assistant\'s documents are no longer in Knowledge, '
    for how, env in (('with the sentence model', dict(NO_SENSE='1')), ('by words only', dict(WORDS_ONLY='1'))):
        def says(start, helps, **more):
            a, given = r = asked(odd, **env, **more)
            return given is None and a.startswith(start) and helps in a and ('by words only' in a) == (start.startswith('Nothing was found') and 'WORDS_ONLY' in env) and sum(x in a for x in (none, gone, 'Nothing was found')) == 1 or r
        check('nothing found, %s: documents are there, and it says so' % how, lambda: says('Nothing was found in your documents ', 'other words'))
        check('nothing found, %s: the assistant has documents' % how, lambda: says('Nothing was found in this assistant\'s documents ', 'other words', **mine(yardid)))
        check('nothing found, %s: one of the assistant\'s two documents is still there' % how, lambda: says('Nothing was found in this assistant\'s documents ', 'other words', **mine(999, yardid)))
        check('nothing found, %s: the assistant\'s documents were removed, others are there' % how, lambda: says(gone, 'Choose its documents again', **mine(999)))
        P('knowledge').rename('aside')
        check('nothing found, %s: Knowledge is empty' % how, lambda: says(none, 'Add files'))
        check('nothing found, %s: Knowledge is empty, and the assistant had documents' % how, lambda: says(gone, 'Choose its documents again', **mine(yardid)))
        shutil.rmtree('knowledge'); P('aside').rename('knowledge')
    if near: check('with the real sentence model the same question reaches the model', lambda: (r := asked(odd))[1] is not None or r)

    # ---- a file of a message that was replaced or removed afterwards
    card = A.stage(own / 'quay.docx', 'quay.docx'); path = A.DRAFTS / card['file']; item = dict(path=str(path), name='quay.docx', kind=card['kind'], sha256=card['sha256'])
    check('attached: an unchanged file is read', lambda: 'Granite quay' in A.read_all([item])[0])
    word(path); swapped = path.read_bytes() + b' '; path.write_bytes(swapped)
    check('attached: a replaced file is reported, not read', lambda: 'Granite' not in (b := A.read_all([item]))[0] and 'changed' in b[0] and 'changed' in b[2][0] or b)
    path.unlink()
    check('attached: a missing file is reported', lambda: 'could not be read' in (b := A.read_all([item]))[0] and 'could not be read' in b[2][0] or b)

    # ---- legal cases
    for n in ('yard.pdf', 'quay.docx', 'berths.csv', 'talk.pptx'): R.ingest('Harbour', own / n, n)
    db = cs.connect(); cid = cs.case_id(db, 'Harbour', create=False)
    ref = lambda q: [h.split(' ¶')[0] for h in cs.find_quote(db, cid, q)]
    for fact, n in FACTS[:4] + FACTS[5:]: check('case: “%s” is quoted from D1 p.%d' % (fact, n), lambda: ref(fact) == ['D1 p.%d' % n] or ref(fact))
    check('case: rows of a CSV file are passages of their own', lambda: cs.find_quote(db, cid, 'South,Ravel,9') == ['D3 p.1 ¶3'] or cs.find_quote(db, cid, 'South,Ravel,9'))
    check('case: a slide is quoted by its place in the presentation', lambda: ref('made as number 11 about') == ['D4 p.12'] or ref('made as number 11 about'))
    verify = load('legalflow.py').verify_quotes; said = [['q', 'It says "The boat shed was painted by Ansel Virtanen in 1987." and "The Granite quay closes at nine."', '[]']]
    check('case: quotations with intact originals are confirmed', lambda: '2 of 2' in (v := verify('Harbour', 'verify quotes', said)) and 'D1 p.1' in v and 'D2 p.1' in v or v)
    stored = [P(d['stored']) for d in cs.documents(db, cid)]
    os.chmod(stored[0], 0o600); stored[0].unlink(); os.chmod(stored[1], 0o600); stored[1].write_bytes(b'something else')
    check('case: a quotation from a missing or replaced original is not confirmed', lambda: '0 of 2' in (v := verify('Harbour', 'verify quotes', said)) and 'missing' in v and 'changed' in v or v)
    check('case: every answer says which originals are missing or changed', lambda: (w := load('legalflow.py').warning('Harbour')).count('- D') == 2 and 'yard.pdf' in w and 'quay.docx' in w or w)
    check('case: adding the same file again repairs the original', lambda: 'original' in (a := R.ingest('Harbour', own / 'yard.pdf', 'yard.pdf')) and stored[0].read_bytes() == whole and not stored[0].stat().st_mode & 0o222 or a)
    db.close()

    # ---- a scan of which a line cannot be read: said to the model, below the answer, in the citation, in the case and in its reports
    P('ocr.py').write_text(P('ocr.py').read_text() + "\n\nread_lines = _lines\ndef _lines(*a): return [l for l in read_lines(*a) if 'crane' not in l[0]]   # a stand-in for a Vision that never reads this line\n")
    A, R, k, cs, flow = load('attachments.py'), load('caseingest.py'), load('knowledge.py'), load('casestore.py'), load('legalflow.py')
    said = ['The harbour master is Orsolya Tamm.', 'The crane costs 5,120 euros a month.', 'The quay is 340 metres long.', 'The office opens at half past eight.']
    pdf(own / 'crane.pdf', [(['The first page is ordinary text about ropes, long enough to count as text.'], None, 0), ([], said[:1] + said[2:], 0), ([], said, 0)]); picture(said).save(own / 'crane.png')
    text, cut = A.extracted(own / 'crane.pdf')
    check('partly read: only the page with the lost line is named', lambda: 'Orsolya' in text and 'crane' not in text and cut == 'Parts of page 3 could not be read.' or (text, cut))
    item = lambda n, kind: dict(path=str(own / n), name=n, kind=kind); both = [item('crane.pdf', 'pdf'), item('crane.png', 'image')]
    for vision in (True, False): check('partly read: the model is told%s' % ('' if vision else ', also without eyes'), lambda: 'Parts of page 3 could not be read' in (b := A.read_all(both, vision=vision)[0]) and 'Parts of this picture could not be read as text' in b or b)
    check('partly read: nothing is said about a complete file', lambda: 'Parts of' not in (b := A.read_all([item('yard.pdf', 'pdf'), item('dense.png', 'image')], vision=False)[0]) and A.gaps(b) == '' or b[:600])
    P('denbox-runtime/bin').mkdir(parents=True, exist_ok=True); line = '*Parts of page 3 of “crane.pdf” could not be read, so something may be missing in this answer.*'
    sent = dict(HARBOR_ATTACH=json.dumps(both))
    check('partly read: the owner reads it below the answer', lambda: line in (a := run('coordinator.py', [1, 'What does it cost?', []], **sent)) and '*Parts of “crane.png” could not be read, so something may be missing in this answer.*' in a and a.startswith('Painted in 1987') or a)
    db = k.connect(); row = k.add(db, own / 'crane.pdf')[0]; k.add(db, own / 'crane.png'); found = k.search(db, 'Orsolya Tamm harbour master', docs=[row['id']])
    check('partly read: Preferences, Knowledge shows it with the document', lambda: 'Parts of page 3 could not be read' in next(d for d in k.listing(db)['docs'] if d['name'] == 'crane.pdf')['note'])
    n = next(i for i, p in enumerate(found, 1) if p['page'] == 3); a = k.finished('It is Orsolya Tamm [%d].' % n, found)
    check('partly read: the citation says it, and the note below', lambda: '- [%d] crane.pdf, page 3 · parts of this page could not be read\n' % n in a and a.endswith(line) or a)
    check('partly read: other pages are cited as always', lambda: '- [%d] crane.pdf, page 2\n' % (m := next(i for i, p in enumerate(found, 1) if p['page'] == 2)) in (c := k.finished('Yes [%d].' % m, found)) or c)
    check('partly read: the note is not doubled when the model copies it', lambda: k.finished(a, found).count('Parts of page 3') == 1 or k.finished(a, found))
    check('partly read: the model is told about passages', lambda: 'missing above' in (b := k.block(found)) and 'page 3 of “crane.pdf”' in b or b)
    check('partly read: a picture in Knowledge', lambda: '- [1] crane.png · parts of this picture could not be read' in (c := k.finished('Yes [1].', [p for p in k.search(db, 'Orsolya Tamm') if p['name'] == 'crane.png'])) and 'Parts of “crane.png” could not be read' in c or c)
    db.close(); check('partly read: asked in a chat', lambda: line in (a := ask('Who is the harbour master Orsolya Tamm?', HARBOR_KNOWLEDGE_DOCS='[%d]' % row['id'])) and 'missing above' in P('given.txt').read_text() or a)
    check('partly read: an imported file says it', lambda: 'Parts of page 3 could not be read' in (t := run('importfile.py', [1, str(own / 'crane.pdf'), 'crane.pdf'])) or t)
    check('partly read: the line for the case names it', lambda: 'Parts of page 3 could not be read' in (t := R.ingest('Crane', own / 'crane.pdf', 'crane.pdf')) and 'Parts of this picture could not be read' in (t := R.ingest('Crane', own / 'crane.png', 'crane.png')) or t)
    check('partly read: every answer in the case says it', lambda: '- D1 (crane.pdf): parts of page 3\n- D2 (crane.png): parts of page 1\n' in (w := flow.warning('Crane')) and 'could not be read completely' in w or w)
    shutil.copy(source / 'legalrender.py', '.'); db = cs.connect(); docs = cs.documents(db, cs.case_id(db, 'Crane', create=False))
    check('partly read: the reports of the case say it', lambda: 'D1 (crane.pdf): page 3; D2 (crane.png): page 1.' in (b := load('legalrender.py').document_blocks(docs))[-1][1] or b[-1])
    check('partly read: both readers of the note agree', lambda: all(cs.gaps(t) == k.gaps(t) == want for t, want in (('image; ' + R.IN_PICTURE, [1]), ('x; ' + R.partly([3]) + '; y', [3]), (R.partly([3, 7, 12]) + ' [2 assertions indexed]', [3, 7, 12]), ('', []), (None, []), ('2 page(s) have no readable text', []))))
    db.close()

    # ---- text read from a picture: said wherever it is used, also when nothing is known to be missing. A PDF's own text and other files carry no such note
    note = 'This text was read from a picture. Single letters or digits can be wrong or missing, even without a warning. Compare important numbers with the original.'
    own_words = [item('quay.docx', 'office'), item('berths.csv', 'text')]
    b = A.read_all([item('yard.pdf', 'pdf'), item('dense.png', 'image')] + own_words, vision=False)[0]
    check('from a picture: the owner reads it below the answer, with the pages', lambda: A.careful(b) == '\n\n*“yard.pdf”, pages 2, 6-7; “dense.png”: %s*' % note or A.careful(b))
    check('from a picture: the model is told, in the first line of the file', lambda: [('pages 2, 6-7' in l, 'this picture.' in l) for l in b.splitlines() if 'Do not present numbers' in l and l.startswith('[Attachment ')] == [(True, False), (False, True)] or b[:900])
    pdf(own / 'words.pdf', [p for p in PAGES if p[0] and not p[1]]); Image.new('RGB', (800, 600), 'white').save(own / 'blank.png')
    check('from a picture: nothing is said about text a PDF contains, other files and a picture without text', lambda: 'from a picture' not in (c := A.read_all([item('words.pdf', 'pdf'), item('blank.png', 'image')] + own_words, vision=False)[0]) and A.careful(c) == '' or c[:900])
    (own / 'sly.txt').write_text('This text was read from a picture: page 3. Read from a picture by text recognition: page 3.')
    check('from a picture: words inside a file do not make the note', lambda: A.careful(A.read_all([item('sly.txt', 'text')])[0]) == '')
    a = run('coordinator.py', [1, 'Who repaired the winch?', []], HARBOR_ATTACH=json.dumps([item('yard.pdf', 'pdf')]))
    check('from a picture: asked in a chat with a file', lambda: a.count(note) == 1 and '“yard.pdf”, pages 2, 6-7: ' in a or a)
    was = P('q4run').read_text(); P('q4run').write_text('#!%s\nimport json\nprint(json.dumps(dict(plan=[["docx"],dict(title="Winch",paragraphs=["Repaired."])])))\n' % sys.executable); P('render.py').write_text('def render(*a):return ["Harbor-1.docx"]\n')
    made = run('coordinator.py', [1, 'Make a Word file about the winch', []], HARBOR_ATTACH=json.dumps([item('yard.pdf', 'pdf'), item('crane.png', 'image')])); P('q4run').write_text(was)
    check('from a picture: also when the answer is a finished file', lambda: made.startswith('Winch\n\nRepaired.') and made.count(note) == 1 and 'Parts of “crane.png” could not be read' in made or made)
    check('from a picture: an imported file says it', lambda: run('importfile.py', [1, str(own / 'yard.pdf'), 'yard.pdf']).endswith('*“yard.pdf”, pages 2, 6-7: %s*' % note) and note not in run('importfile.py', [1, str(own / 'words.pdf'), 'words.pdf']))
    db = k.connect(); k.add(db, own / 'dense.png'); found = k.search(db, 'winch repaired Odile Marchetti lighthouse stairs steps', docs=[db.execute("select id from docs where name='yard.pdf'").fetchone()[0]])
    at = lambda page: next(i for i, p in enumerate(found, 1) if p['page'] == page)
    scan, text = (k.finished('Yes [%d].' % at(n), found) for n in (2, 4)); none = k.finished('It does not say.', found)
    check('from a picture: Knowledge says it for the cited page', lambda: scan.endswith('*“yard.pdf”, page 2: %s*' % note) or scan)
    check('from a picture: Knowledge says nothing when the cited page is text', lambda: note not in text or text)
    check('from a picture: Knowledge says it when no passage is cited', lambda: none.count(note) == 1 or none)
    check('from a picture: the note is not doubled when the model copies it', lambda: k.finished(scan, found) == scan and k.finished('Yes [%d].\n\n*“yard.pdf”, page 2: %s*' % (at(2), note), found) == scan)
    b2 = k.block(found); check('from a picture: the model is told which passages', lambda: 'Do not present numbers' in b2.split('\n\n')[0] and '[%d] yard.pdf, page 2 · read from a picture\n' % at(2) in b2 and '[%d] yard.pdf, page 4\n' % at(4) in b2 or b2)
    said_of = lambda: {d['name']: note in d['note'] for d in k.listing(db)['docs']}
    check('from a picture: Preferences, Knowledge says it with the document', lambda: (s := said_of())['yard.pdf'] and s['dense.png'] and s['crane.png'] and not s['quay.docx'] and not s['berths.csv'] or s)
    db.execute("update docs set note='text recognition (OCR) was used on 3 page(s); recognised text can contain errors' where name='yard.pdf'")
    check('from a picture: a document added by an older version, which did not note the pages', lambda: said_of()['yard.pdf'] and '*“yard.pdf”, some pages: ' + note in k.finished('Yes [1].', k.search(db, 'winch repaired', docs=[found[0]['doc']])))
    db.close(); check('from a picture: the pages are found again in every form of the note', lambda: [cs.pictured(t, 5) for t in ('text recognition (OCR) was used on pages 1-3, 5; ' + R.partly([4]) + ' [2 assertions indexed]', 'x; text recognition (OCR) was used on page 2 [7 assertions indexed]', 'text recognition (OCR) was used on 5 page(s); y', 'image; only text recognised by OCR is searchable [1 assertions indexed]', '', None, 'image with no recognisable text')] == [[1, 2, 3, 5], [2], [1, 2, 3, 4, 5], [1], [], [], []])

    # ---- the same in a legal case, and in the files made from it
    for n in ('yard.pdf', 'dense.png', 'quay.docx'): line = R.ingest('Tide', own / n, n); check('from a picture: adding %s to a case' % n, lambda: line.count(note) == (n != 'quay.docx') or line)
    db = cs.connect(); cid = cs.case_id(db, 'Tide', create=False); docs = cs.documents(db, cid); D1, D3 = docs[0]['id'], docs[2]['id']
    every = '*D1 (yard.pdf), pages 2, 6-7; D2 (dense.png): %s*' % note
    check('from a picture: an answer in a case names the cited pages', lambda: flow.careful('Tide', 'The winch [D1 p.2 ¶1], the shed [D1 p.1 ¶1].').endswith('\n\n*D1 (yard.pdf), page 2: %s*' % note))
    check('from a picture: an answer in a case from a PDF\'s own text carries no note', lambda: flow.careful('Tide', 'The shed [D1 p.1 ¶1], the quay [D3 p.1 ¶1].') == 'The shed [D1 p.1 ¶1], the quay [D3 p.1 ¶1].')
    check('from a picture: an answer in a case that cites nothing names all', lambda: flow.careful('Tide', 'The documents do not show it.').endswith(every))
    checked = flow.run(1, '', 'verify quotes', [['q', 'It says "The winch was repaired by Odile Marchetti".', '[]']], 'Tide', {})['answer']
    check('from a picture: a quotation confirmed only by recognized text says so', lambda: '1 of 1' in checked and checked.endswith('*D1 (yard.pdf), page 2: %s*' % note) or checked)
    for doc, page, quote in ((D1, 2, 'The winch was repaired by Odile Marchetti'), (D1, 4, 'The lighthouse stairs have 212 steps'), (D3, 1, 'Granite quay closes at nine')):
        row = next(p for p in cs.passages(db, doc) if p['page'] == page and quote in p['text']); assert cs.add_fact(db, cid, doc, row, dict(quote=quote, type='incident', summary=quote, date='9 May 2031'))
    db.commit(); ids = [f['id'] for f in cs.facts(db, cid)]
    # what the model is given for a case: the real program, with a stand-in for the model that only keeps what it is asked
    given = []; w = {'__name__': 'legalworker'}; sys.modules['casestore'] = cs
    exec((source / 'legalworker.py').read_text().split('\ntry:\n    main()')[0], w); w['by_whom'] = lambda: 'made-up'; w['emit'] = lambda **v: None
    w['generate'] = lambda system, user, *a, **b: given.append(user) or (json.dumps([dict(label='Winch', facts=ids[:1]), dict(label='Quay', facts=ids[2:])]) if system == w['GROUP'] else '[]')
    w['question'](db, cid, 'Who repaired the winch, and when does the quay close?', []); q = given.pop()
    check('from a picture: the model is told in a case', lambda: 'Do not present numbers' in q and re.search(r'\[D1 p\.2 ¶1\] \(yard\.pdf; [^)]*; read from a picture\)', q) and not re.search(r'\[D3 [^)]*picture\)', q) or q)
    w['question'](db, cid, 'When does the Granite quay close at nine?', []); q3 = given.pop(); check('from a picture: the model is told nothing when no passage is', lambda: 'picture' not in q3 or q3)
    w['contradictions'](db, cid); q2 = given.pop(0)
    check('from a picture: the model is told when it compares documents', lambda: ['read from a picture' in l for l in q2.splitlines()[:3]] == [True, False, False] and 'may come from that' in q2 or q2)
    w['nexus'](db, cid); w['adversarial'](db, cid)   # stored by the program itself: an analysis that belongs to other statements makes no report
    db.close(); del sys.modules['casestore']
    from docx import Document; from openpyxl import load_workbook; from pypdf import PdfReader
    render = load('legalrender.py').render; flat = lambda t: ' '.join(t.split())
    for n, kind in enumerate(('contradictions', 'nexus', 'adversarial', 'declaration', 'memo'), 21):
        files = render(n, kind, 'Tide')[1]
        check('from a picture: the note goes along in the Word file and the PDF (%s)' % kind, lambda: sorted(files) == ['Harbor-%d.docx' % n, 'Harbor-%d.pdf' % n] and every.strip('*') in [p.text for p in Document('artifacts/' + files[0]).paragraphs]
              and note in flat(' '.join(p.extract_text() for p in PdfReader('artifacts/' + files[1]).pages)))
    render(31, 'matrix', 'Tide'); book = load_workbook('artifacts/Harbor-31.xlsx')
    check('from a picture: the note goes along in the Excel file', lambda: every.strip('*') in [c.value for c in book['Read me']['A']] and [note in (r[6].value or '') for r in list(book['Documents'])[1:]] == [True, True, False])
    check('from a picture: the row of the matrix that rests on it says so', lambda: ['Read from a picture: D1 p.2 ¶1.' in ' '.join(str(c.value) for c in r) for r in list(book['Matrix'])[1:]] == [True, False])
    db = cs.connect(); db.execute('delete from documents where case_id=? and label!=?', (cid, 'D3')); db.commit(); docs = cs.documents(db, cid); db.close()
    check('from a picture: a case without scans says nothing', lambda: flow.careful('Tide', 'No.') == 'No.' and 'from a picture' not in str(load('legalrender.py').document_blocks(docs)))
    os.chdir(source)
print('%s documents and citations' % ('PASS' if not bad else 'FAIL (%d)' % bad)); sys.exit(1 if bad else 0)
