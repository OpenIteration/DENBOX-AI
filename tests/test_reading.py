"""Documents are read whole and as they stand: what is filled into a form, a stamped scan, the columns of a table, numbers
and notes of an Office file, text in other character tables, and what was left out is said. Made-up files; text recognition
is a stand-in, and no model is loaded."""
import io, json, os, pathlib, runpy, sys, tempfile, types, zipfile
here = pathlib.Path.cwd(); P = pathlib.Path
R = runpy.run_path('caseingest.py'); A = runpy.run_path('attachments.py')
asked = []
def recognise(path, index):
    asked.append(index); return 'RECOGNIZED the tenant paid the deposit of 900 in cash, and the landlord signed for it.', ''
for f in (R['pdf_text'], R['read_pages']): f.__globals__['_ocr_pdf_page'] = recognise


def pdf(*pages, annots=(), tounicode=None):
    """A small PDF by hand: each page is a content stream; a 2 by 2 picture is there as /Im0."""
    objects = []
    def add(body): objects.append(body if isinstance(body, bytes) else body.encode('latin-1')); return len(objects)
    def stream(head, data): return ('<<%s /Length %d>>stream\n' % (head, len(data))).encode() + data + b'\nendstream'
    image = add(stream('/Type/XObject/Subtype/Image/Width 2/Height 2/ColorSpace/DeviceGray/BitsPerComponent 8', b'\x00\xff\xff\x00'))
    cmap = add(stream('', tounicode)) if tounicode else 0
    font = add('<</Type/Font/Subtype/Type1/BaseFont/Helvetica%s>>' % ('/ToUnicode %d 0 R' % cmap if cmap else ''))
    notes = [add(a) for a in annots]
    contents = [add(stream('', c.encode('latin-1'))) for c in pages]
    tree = len(objects) + len(pages) + 1
    kids = [add('<</Type/Page/Parent %d 0 R/MediaBox[0 0 612 792]/Contents %d 0 R/Resources<</Font<</F1 %d 0 R>>/XObject<</Im0 %d 0 R>>>>/Annots[%s]>>'
                % (tree, c, font, image, ' '.join('%d 0 R' % n for n in notes) if k == 0 else '')) for k, c in enumerate(contents)]
    add('<</Type/Pages/Kids[%s]/Count %d>>' % (' '.join('%d 0 R' % n for n in kids), len(kids)))
    root = add('<</Type/Catalog/Pages %d 0 R>>' % tree)
    out = bytearray(b'%PDF-1.6\n'); at = []
    for n, body in enumerate(objects, 1): at.append(len(out)); out += b'%d 0 obj\n' % n + body + b'\nendobj\n'
    start = len(out); out += b'xref\n0 %d\n0000000000 65535 f \n' % (len(objects) + 1) + b''.join(b'%010d 00000 n \n' % x for x in at)
    return bytes(out + b'trailer\n<</Size %d/Root %d 0 R>>\nstartxref\n%d\n%%%%EOF' % (len(objects) + 1, root, start))


def text(s, size=12, y=700): return 'BT /F1 %d Tf 40 %d Td (%s) Tj ET\n' % (size, y, s)
def picture(w=612, h=792): return 'q %d 0 0 %d 0 0 cm /Im0 Do Q\n' % (w, h)


def zipped(name, parts):
    with zipfile.ZipFile(name, 'w') as z:
        for n, x in parts.items(): z.writestr(n, x)
    return P(name)


W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
D = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
with tempfile.TemporaryDirectory() as tmp:
    d = P(tmp).resolve(); os.chdir(d)
    for n in ('casestore.py', 'own.py', 'caseingest.py', 'ocr.py', 'attachments.py'): (d / n).write_bytes((here / n).read_bytes())
    # ---- what is typed and ticked on a form, and a box of text laid over a page
    labels = text('Family name:') + text('Date of entry:', y=680) + text('Have you been threatened?', y=660) + text('Please answer every question of this form in full.', y=640)
    (d / 'form.pdf').write_bytes(pdf(labels, annots=['<</Type/Annot/Subtype/Widget/FT/Tx/T(Family name)/V(Kestrelovna)/Rect[200 700 400 715]>>',
        '<</Type/Annot/Subtype/Widget/FT/Tx/T(entry)/TU(Date of entry)/V(14 March 2025)/Rect[200 680 400 695]>>', '<</Type/Annot/Subtype/Widget/FT/Btn/T(threatened)/V/Yes/AS/Yes/Rect[200 660 215 675]>>',
        '<</Type/Annot/Subtype/FreeText/Contents(Added by hand: see page 4)/Rect[40 600 400 620]/DA(/F1 10 Tf)>>']))
    pages, note = R['read_pages'](d / 'form.pdf'); said = ' '.join(pages[0])
    for want in ('Family name: Kestrelovna', 'Date of entry: 14 March 2025', 'threatened: ticked', 'see page 4'): assert want in said, (want, said)
    assert 'Kestrelovna' in A['extracted'](d / 'form.pdf')[0]
    # ---- a scan with a stamp of 60 characters or more is still read from its picture, and both are kept
    stamp = 'Case 2:24-cv-01234-ABC Document 17 Filed 03/04/24 Page 1 of 12 Page ID #:123'
    (d / 'scan.pdf').write_bytes(pdf(picture() + text(stamp, 9, 780)))
    pages, note = R['read_pages'](d / 'scan.pdf'); said = ' '.join(pages[0]); assert asked and 'RECOGNIZED' in said and 'Document 17' in said and 'OCR' in note, (said, note)
    # a letter with a small letterhead picture is not read from its picture
    del asked[:]; (d / 'letter.pdf').write_bytes(pdf(picture(120, 60) + text(stamp, 9, 780))); R['read_pages'](d / 'letter.pdf'); assert not asked
    # a long file of pictures with a little text each: reading them stops at the limit, also when the picture gives nothing more
    R['read_pages'].__globals__['MAX_OCR_PAGES'] = 2; R['pdf_text'].__globals__['_ocr_pdf_page'] = lambda p, i: asked.append(i) or ('', '')
    del asked[:]; (d / 'slides.pdf').write_bytes(pdf(*[picture() + text(stamp, 9, 780)] * 5)); pages, note = R['read_pages'](d / 'slides.pdf')
    assert asked == [0, 1] and '3 page(s) that are pictures were not read' in note and all('Document 17' in p[0] for p in pages), (asked, note)
    R['read_pages'].__globals__['MAX_OCR_PAGES'] = 60; R['pdf_text'].__globals__['_ocr_pdf_page'] = recognise
    # a signed form says that it is signed, not the bytes of the signature
    (d / 'signed.pdf').write_bytes(pdf(labels, annots=['<</Type/Annot/Subtype/Widget/FT/Sig/T(Signature)/V<</Type/Sig/Name(A. Kestrelovna)/Contents<3082000000>>>/Rect[0 0 0 0]>>']))
    said = ' '.join(R['read_pages'](d / 'signed.pdf')[0][0]); assert 'Signature: has an electronic signature in the name of A. Kestrelovna' in said and 'Contents' not in said, said
    # ---- half a character from a broken table does not stop the document
    broken = b'/CIDInit /ProcSet findresource begin 12 dict begin begincmap 1 begincodespacerange <00> <ff> endcodespacerange 1 beginbfchar <41> <D835> endbfchar endcmap end end'
    (d / 'broken.pdf').write_bytes(pdf(text('A letter about the flat on Harbor Street, sent in May to the landlord.'), tounicode=broken))
    said = ' '.join(R['read_pages'](d / 'broken.pdf')[0][0]); said.encode('utf-8'); assert 'flat on Harbor Street' in said, said
    # ---- Word: empty cells keep their place; hyphens that do not break, list numbers, headers and footnotes are read
    cell = lambda t, span=1: '<w:tc>%s<w:p><w:r><w:t>%s</w:t></w:r></w:p></w:tc>' % ('<w:tcPr><w:gridSpan w:val="%d"/></w:tcPr>' % span if span > 1 else '', t)
    item = lambda t, level=0: '<w:p><w:pPr><w:numPr><w:ilvl w:val="%d"/><w:numId w:val="1"/></w:numPr></w:pPr><w:r><w:t>%s</w:t></w:r></w:p>' % (level, t)
    body = ('<w:p><w:r><w:t>Call 555</w:t><w:noBreakHyphen/><w:t>1234 about pages 10</w:t><w:noBreakHyphen/><w:t>12.</w:t><w:footnoteReference w:id="2"/></w:r></w:p>'
            '<w:tbl><w:tr>%s%s%s%s</w:tr><w:tr>%s%s%s%s</w:tr><w:tr>%s%s</w:tr></w:tbl>' % (cell('Item'), cell('2024'), cell('2025'), cell('2026'), cell('Rent'), cell(''), cell('9 000'), cell(''), cell('Both years', 3), cell('x')))
    body += item('First step') + item('Under it', 1) + item('Second step')
    lvl = lambda n, form, say: '<w:lvl w:ilvl="%d"><w:start w:val="1"/><w:numFmt w:val="%s"/><w:lvlText w:val="%s"/></w:lvl>' % (n, form, say)
    docx = zipped(d / 'a.docx', {'word/document.xml': '<w:document %s><w:body>%s</w:body></w:document>' % (W, body),
        'word/numbering.xml': '<w:numbering %s><w:abstractNum w:abstractNumId="0">%s%s</w:abstractNum><w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>' % (W, lvl(0, 'decimal', '%1.'), lvl(1, 'lowerLetter', '(%2)')),
        'word/header1.xml': '<w:hdr %s><w:p><w:r><w:t>Case No. 77-881</w:t></w:r></w:p></w:hdr>' % W,
        'word/footnotes.xml': '<w:footnotes %s><w:footnote w:type="separator" w:id="0"><w:p/></w:footnote><w:footnote w:id="2"><w:p><w:r><w:t>Not after 2024.</w:t></w:r></w:p></w:footnote></w:footnotes>' % W,
        'word/comments.xml': '<w:comments %s/>' % W})
    got = R['word'](docx)
    assert got[0] == 'Call 555-1234 about pages 10-12. [footnote 1]' and 'Item | 2024 | 2025 | 2026' in got and 'Rent |  | 9 000' in got and 'Both years |  |  | x' in got, got
    assert got[got.index('1. First step'):][:3] == ['1. First step', '(a) Under it', '2. Second step'] and 'Header: Case No. 77-881' in got and 'Footnote 1: Not after 2024.' in got, got
    assert 'comments was not read' in R['read_pages'](docx)[1]
    again = lambda num, t: '<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="%d"/></w:numPr></w:pPr><w:r><w:t>%s</w:t></w:r></w:p>' % (num, t)
    docx = zipped(d / 'b.docx', {'word/document.xml': '<w:document %s><w:body>%s</w:body></w:document>' % (W, again(1, 'a') + again(1, 'b') + again(2, 'c') + again(2, 'd')),
        'word/numbering.xml': '<w:numbering %s><w:abstractNum w:abstractNumId="0">%s</w:abstractNum><w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num><w:num w:numId="2"><w:abstractNumId w:val="0"/><w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride></w:num></w:numbering>' % (W, lvl(0, 'decimal', '%1.'))})
    assert R['word'](docx) == ['1. a', '2. b', '1. c', '2. d'], R['word'](docx)
    # ---- PowerPoint: the same for tables, and what the speaker wrote
    tc = lambda t: '<a:tc><a:txBody><a:p><a:r><a:t>%s</a:t></a:r></a:p></a:txBody></a:tc>' % t
    slide = '<p:sld %s><a:tbl><a:tr>%s%s%s</a:tr><a:tr>%s%s%s</a:tr></a:tbl></p:sld>' % (D, tc('Region'), tc('Q1'), tc('Q2'), tc('North'), tc(''), tc('40'))
    shape = lambda kind, t: '<p:sp><p:nvSpPr><p:nvPr><p:ph type="%s"/></p:nvPr></p:nvSpPr><p:txBody><a:p><a:r><a:t>%s</a:t></a:r></a:p></p:txBody></p:sp>' % (kind, t)
    pptx = zipped(d / 'a.pptx', {'ppt/slides/slide1.xml': slide, 'ppt/notesSlides/notesSlide1.xml': '<p:notes %s>%s%s</p:notes>' % (D, shape('body', 'The real figure is 12.'), shape('sldNum', '1')),
        'ppt/slides/_rels/slide1.xml.rels': '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide1.xml"/></Relationships>'})
    got = R['slides'](pptx)[0]; assert got == ['Region | Q1 | Q2', 'North |  | 40', 'Speaker notes: The real figure is 12.'], got
    # ---- Excel: empty cells, percentages and formulas without a saved result
    from openpyxl import Workbook
    book = Workbook(); s = book.active
    for row in (['Name', 'January', 'February', 'March'], ['Bob', None, 500, None], ['Share', 0.075], ['Total', '=SUM(B2:B3)']): s.append(row)
    s['B3'].number_format = '0.0%'; s['XFD1'].style = 'Good'; book.save(d / 'a.xlsx')
    rows = R['sheets'](d / 'a.xlsx')[0][0][1]
    assert rows == ['Name | January | February | March', 'Bob |  | 500', 'Share | 7.5%', 'Total | [formula =SUM(B2:B3), result not saved]'], rows
    assert 'without a result' in R['read_pages'](d / 'a.xlsx')[1]
    book = Workbook(); book.active.append([7.5, 0.5]); book.active['A1'].number_format = '0.0"%"'; book.active['B1'].number_format = '0%'; book.save(d / 'b.xlsx')
    assert R['sheets'](d / 'b.xlsx')[0][0][1] == ['7.5 | 50%'], 'a percent sign that is only shown makes no hundredth'
    # ---- text that is not Unicode
    for table, said in (('cp1252', '€120 — per night “net”, José'), ('mac_roman', '€45 for José, née Müller')):
        (d / 'old.csv').write_bytes(said.encode(table)); pages, note = R['read_pages'](d / 'old.csv'); assert pages[0] == [said] and 'not UTF-8' in note, (table, pages, note)
    LONG = dict(cp1251='Договор аренды квартиры. Арендатор обязуется платить 45 000 рублей.', koi8_r='Договор аренды квартиры. Арендатор обязуется платить вовремя.', cp1253='Συμφωνητικό μίσθωσης κατοικίας. Ο ενοικιαστής πληρώνει κάθε μήνα.', cp932='賃貸借契約書。借主は毎月5日までに家賃を支払うものとします。',
                gb18030='租赁合同。承租人应当在每月五日之前支付房租，共计三千元。', big5='租賃合約。承租人應於每月五日前支付房租，共計三千元。', cp949='임대차 계약서. 임차인은 매월 5일까지 월세를 지급해야 합니다.', cp1250='Najemca zobowiązuje się płacić czynsz każdego miesiąca. Łódź',
                cp1254='İstanbul kira sözleşmesi, ışık ve ağaç', cp1252='Der Mieter zahlt für die Größe 450 € – und João não', mac_roman='Où est la fête? Goût, île, Noël, déjà très')
    for table, said in LONG.items():
        (d / 'old.txt').write_bytes(said.encode(table)); pages, note = R['read_pages'](d / 'old.txt'); assert ' '.join(pages[0]) == said and 'not UTF-8' in note, (table, pages, note)
        card = A['stage'](d / 'old.txt', 'old.txt'); text, cut = A['extracted'](d / 'drafts' / card['file']); assert text.endswith(said) and 'not UTF-8' in text and not cut and (d / 'drafts' / card['file']).read_bytes() == said.encode(table), (table, text)
    # ---- a few damaged bytes do not make a UTF-8 file one of an older table, nor does a last letter that was cut off
    BROKEN = dict(fr='Le café était fermé, même la bibliothèque.\n' * 20, ru='Договор аренды квартиры на один год.\n' * 20, zh='租赁合同。承租人应当在每月五日之前支付房租。\n' * 5, ja='賃貸借契約書。賃借人は毎月五日までに支払う。\n' * 5, hi='किरायेदार हर महीने किराया देता है।\n' * 5, en='He said “the café is closed” and left.\n' * 3)
    for name, said in BROKEN.items():
        raw = said.encode()
        for data in (raw[:raw.index(b'\n')] + b'\xff' + raw[raw.index(b'\n'):], raw + 'é界'[name in ('zh', 'ja')].encode()[:-1]):
            (d / 'bad.txt').write_bytes(data); first = said.split('\n')[0]; pages, note = R['read_pages'](d / 'bad.txt'); text = A['extracted'](d / 'bad.txt')[0]
            assert text.count(first) >= said.count('\n') and text.count('\ufffd') == 2 and 'could not be read' in text.split('\n')[0] and first in ' '.join(pages[0]) and 'damaged' in note, (name, text[:200], note)
            assert A['kind_of'](d / 'bad.txt', '.txt') == 'text'
    # ---- western languages are not taken for a neighbour whose table is nearly the same
    WEST = ('Il locatore può chiedere il canone più le spese. Il pagamento è dovuto ogni lunedì. Firmato: Sofía Martínez', 'El niño comió. Pregunta: ¿dónde vive el señor? ¿cómo se llama?', 'Verbrauch Januar 12 m³pro Monat', 'Verbrauch 12 m³pro Monat und 3 cm³pro Tag', 'Það er gott að þau koma með okkur við þennan stað',
            'Você não põe a mão no pão', 'Où est le père de Sofía Martínez ? Il est naïf', 'Per què vols això? Perquè és així, Martí', 'El pingüino es español. ¿quién lo vio? ¿qué hizo?', 'Les œuvres de Šimon Žižek et de Sofía: un élève très naïf', 'Le rôle du père, bientôt fêté à Málaga')
    EAST = dict(cp1250=('Najemca zobowiązuje się płacić czynsz każdego miesiąca.', 'Nájemce je povinen platit nájemné včas, příště hned v neděli.', 'Nájomca je povinný platiť nájomné včas, ďalej každý týždeň v byte číslo päť, deň vopred.', 'A bérlő köteles fizetni, őszintén és időben, a fűtést is.', 'Łódź, młody człowiek mówił, że pójdzie', 'Nájomca môže platiť nájomné neskôr, ak s tým prenajímateľ súhlasí.', 'Byt je možné prenajať najviac na päť rokov.', 'Zmluva končí ôsmeho mája, kľúče odovzdá nájomca osobne.', 'Ďakujem, prídem v stredu, môžeme sa stretnúť.', 'Všetko je v poriadku. Peniaze pošlem zajtra ráno.', 'Môj účet je prázdny, pošlite výplatu čo najskôr.'), cp1254=('İstanbul kira sözleşmesi, ışık ve ağaç', 'Kiracı her ayın beşinci günü ödeme yapar, güneş doğar'))
    for table, all_ in (('cp1252', WEST), *EAST.items()):
        for said in all_: assert R['older'](said.encode(table))[0] == said, (table, said, R['older'](said.encode(table)))
    # ---- UTF-16 is text, a file that only begins like it is not
    for said in LONG.values():
        for table in ('utf-16', 'utf-16-be'):
            (d / 'wide.txt').write_bytes((b'\xfe\xff' if 'be' in table else b'') + said.encode(table)); card = A['stage'](d / 'wide.txt', 'wide.txt'); assert A['extracted'](d / 'drafts' / card['file'])[0] == said, said
    for data in (b'\xff\xfe' + bytes(2000), b'\xff\xfe' + b'\x00\xd8' * 500, b'abc\x00def'):
        (d / 'wide.txt').write_bytes(data)
        try: A['kind_of'](d / 'wide.txt', '.txt'); raise AssertionError('taken')
        except ValueError as e: assert 'not plain text' in str(e), e
    (d / 'line.txt').write_bytes(b'Total \x97\x97\x97\x97 5 EUR'); assert R['read_pages'](d / 'line.txt')[0] == [['Total ———— 5 EUR']]   # a line of dashes is no foreign writing
    (d / 'odd.txt').write_bytes(bytes(range(0x81, 0xff)) * 3)
    for read in (lambda: R['read_pages'](d / 'odd.txt'), lambda: A['stage'](d / 'odd.txt', 'odd.txt')):   # no gibberish: refused, with what to do
        try: read(); raise AssertionError('read')
        except ValueError as e: assert 'Save it as UTF-8' in str(e), e
    # ---- a transparent picture is laid on white, and a 48 megapixel photo is taken
    from PIL import Image, ImageDraw
    im = Image.new('RGBA', (200, 200), (0, 0, 0, 0)); ImageDraw.Draw(im).rectangle((50, 50, 100, 100), fill=(0, 0, 0, 255)); im.save(d / 'clear.png')
    card = A['stage'](d / 'clear.png', 'clear.png'); colours = dict((c, n) for n, c in Image.open(d / 'drafts' / card['file']).getcolors()); assert set(colours) == {(0, 0, 0), (255, 255, 255)} and colours[255, 255, 255] > colours[0, 0, 0], colours
    Image.new('RGB', (8064, 6048), 'white').save(d / 'phone.jpg'); card = A['stage'](d / 'phone.jpg', 'phone.jpg'); assert Image.open(d / 'drafts' / card['file']).size == (2500, 1875)
    # ---- Knowledge: Chinese and Japanese are found by their words, and what was never read is said under an answer
    K = runpy.run_path(str(here / 'knowledge.py')); K['_model'].append(None)   # words only: no sentence model
    db = K['connect']()
    reader = types.SimpleNamespace(read_pages=lambda p: ([[P(p).read_text()]], ''))
    (d / 'zh.txt').write_text('房屋租赁合同规定，押金为五千元。'); (d / 'ja.txt').write_text('保証金は五万円です。')
    for n in ('zh.txt', 'ja.txt'): K['add'](db, d / n, n, reader)
    for q, name in (('押金', 'zh.txt'), ('押金是多少？', 'zh.txt'), ('保証金はいくらですか', 'ja.txt')):
        hits = K['search'](db, q); assert hits and hits[0]['name'] == name, (q, hits)
    (d / 'long.txt').write_text('The lease of the flat ends in May.')
    said = '5 page(s) that are pictures were not read, because text recognition stops after 60 pages (pages 61-65)'
    K['add'](db, d / 'long.txt', 'long.txt', types.SimpleNamespace(read_pages=lambda p: ([['The lease of the flat ends in May.']], said)))
    hits = K['search'](db, 'When does the lease end?'); assert hits[0]['unseen'] == said, hits
    assert 'were not read completely' in K['block'](hits) and said in K['checked']('The passages do not say.', hits)
    assert K['finished'](K['finished']('No [1].', hits), hits).count('Not all of') == 1   # copied from an earlier answer, it is not said twice
    db.execute('delete from settings where k=?', ('pairs',)); db.execute('delete from chunk_index'); db.executemany('insert into chunk_index(rowid,text) select id,text from chunks where id=?', db.execute('select id from chunks').fetchall()); db.commit(); db.close()
    db = K['connect'](); assert K['search'](db, '押金'), 'documents added earlier are indexed anew'
    CS = runpy.run_path(str(here / 'casestore.py'))
    assert CS['unseen']('only the first 600 of 900 pages were indexed; Parts of page 3 could not be read') == 'only the first 600 of 900 pages were indexed'
    os.chdir(here)
# what was read of a long recording reaches a cloud model whole, and a part that was left out is said under the answer
assert 'only the first part' in A['gaps']('[Attachment 1: talk.m4a] Transcript:\nhello\n[The transcript goes on, but you were not given more.]').lower() and A['gaps']('[Attachment 1: a.txt] Extracted text: hello') == ''
import ast, sqlite3
db = sqlite3.connect(':memory:'); db.execute('create table turns(id integer primary key, extract text)'); db.execute('insert into turns(id) values(1)')
env = dict(db=db, store=types.SimpleNamespace(Error=sqlite3.Error), background=None, job=None)
exec(compile(ast.Module([n for n in ast.parse((here / 'studio.py').read_text()).body if isinstance(n, ast.FunctionDef) and n.name == 'progress'], []), 'studio.py', 'exec'), env)
whole = 'word ' * 7600 + 'END'; env['progress'](dict(extract=whole, turn=1)); assert db.execute('select extract from turns').fetchone()[0] == whole, 'the text is cut without a word'
print('PASS documents are read as they stand')
