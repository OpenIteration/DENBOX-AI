"""What the app reads, shows, saves and searches stays whole: legal cases, Knowledge, attached files, repairs and Git on the Code page.
Made-up files in a temporary folder. No model."""
import json, os, pathlib, queue, runpy, shutil, sqlite3, subprocess, sys, tempfile, types, zipfile
sys.dont_write_bytecode = True
P = pathlib.Path; source = P.cwd()
load = lambda name: types.SimpleNamespace(**runpy.run_path(name))
os.environ.update(GIT_CONFIG_GLOBAL='/dev/null', GIT_AUTHOR_NAME='Test', GIT_AUTHOR_EMAIL='t@example.test', GIT_COMMITTER_NAME='Test', GIT_COMMITTER_EMAIL='t@example.test')


def refused(f, *a, says=''):
    try: f(*a)
    except Exception as e:
        assert says in str(e), str(e); return True
    raise AssertionError('not refused: %s %s' % (f.__name__, a))


with tempfile.TemporaryDirectory() as temp:
    temp = P(temp).resolve(); app = temp / 'app'; app.mkdir()
    for f in source.glob('*.py'): shutil.copy(f, app)
    shutil.copy(source / 'shared_words.json', app) if (source / 'shared_words.json').exists() else None
    os.chdir(app)

    # ---------------------------------------------------------------- the Code page: Git and saving
    D = load('devspace.py'); trashed = temp / 'trashed'; trashed.mkdir()
    dev = D.Dev(sqlite3.connect(temp / 'h.db', check_same_thread=False), queue.Queue().put, lambda p: shutil.move(str(p), str(trashed / ('%d-%s' % (len(os.listdir(trashed)), p.name)))))
    git = lambda at, *a: subprocess.run(['/usr/bin/git', '-C', str(at), *a], check=True, capture_output=True, text=True).stdout.strip()
    # a project whose settings put its files into another folder: nothing there is read into it or written
    other, project = temp / 'other', temp / 'project'
    for at, words in ((other, 'kept as it is\n'), (project, 'from the project\n')):
        at.mkdir(); git(at, 'init', '-q', '-b', 'main'); (at / 'notes.txt').write_text(words); git(at, 'add', '.'); git(at, 'commit', '-qm', 'First')
    git(project, 'switch', '-qc', 'tidy'); (project / 'notes.txt').write_text('changed\n'); git(project, 'commit', '-qam', 'Second'); git(project, 'switch', '-q', 'main')
    dev.open(str(project)); dev.trust(); R = dev.root
    assert dev.status(R)['branch'] == 'main'
    git(project, 'config', 'core.worktree', str(other))
    for step, args in (('status', ()), ('switch', ('tidy',)), ('pull', ()), ('stage', (['notes.txt'],)), ('discard', ('notes.txt',))):
        refused(getattr(dev, step), R, *args, says='core.worktree')
    assert (other / 'notes.txt').read_text() == 'kept as it is\n'
    git(project, 'config', '--unset', 'core.worktree')
    (project / 'inside').mkdir(); dev.open(str(project / 'inside')); dev.trust(); assert dev.status(dev.root)['prefix'] == 'inside/'
    (project / 'inside/left/.git').mkdir(parents=True); dev.open(str(project / 'inside/left')); dev.trust(); assert dev.status(dev.root)['prefix'] == 'inside/left/'   # an empty .git folder is none
    git(project, 'worktree', 'add', '-q', str(temp / 'linked'), 'tidy'); dev.open(str(temp / 'linked')); dev.trust(); assert dev.status(dev.root)['branch'] == 'tidy'
    print('ok   Git changes only the files of the project that is open')

    # a new project: a staged file that was changed again can be taken out of the next commit, and both versions of nothing are lost
    new = temp / 'new'; new.mkdir(); dev.open(str(new)); dev.trust(); N = dev.root; dev.init(N)
    for n in ('a.txt', 'b.txt'): (new / n).write_text('one\n')
    dev.stage(N, ['a.txt', 'b.txt']); (new / 'a.txt').write_text('two\n'); dev.unstage(N, ['a.txt', 'b.txt'])
    assert not dev.status(N)['staged'] and (new / 'a.txt').read_text() == 'two\n' and (new / 'b.txt').read_text() == 'one\n'
    print('ok   unstage works in a project without commits')

    # saving keeps what macOS holds beside the contents
    kept = {'com.apple.metadata:_kMDItemUserTags': 'tags', 'com.apple.quarantine': '0081;00000000;Test;', 'example.note': 'mine'}
    for name, value in kept.items(): subprocess.run(['/usr/bin/xattr', '-w', name, value, str(new / 'a.txt')], check=True)
    dev.write(N, 'a.txt', 'three\n', dev.read(N, 'a.txt')['hash'])
    there = {name: subprocess.run(['/usr/bin/xattr', '-p', name, str(new / 'a.txt')], capture_output=True, text=True).stdout.rstrip('\n') for name in kept}
    assert there['example.note'] == 'mine' and there['com.apple.metadata:_kMDItemUserTags'] == 'tags' and there['com.apple.quarantine'].startswith('0081;'), there
    assert (new / 'a.txt').read_text() == 'three\n'
    print('ok   a saved file keeps its tags and the mark of a download')

    # ---------------------------------------------------------------- legal cases
    ci = load('caseingest.py'); cs = ci.cs; lr = load('legalrender.py')
    # a long block is cut where a sentence ends, never behind "Mr." or inside a quotation
    block = 'The guard kept a list. ' * 58 + 'It is not true what was written by Mr. Karimi, that I attacked the guard at the gate with a stone. The end.'
    parts = ci.paragraphs(block)
    assert len(parts) == 2 and parts[1].startswith('It is not true what was written by Mr. Karimi'), parts
    quoted = 'The guard kept a list. ' * 50 + 'The report says: \u201cHe did nothing. ' + 'He waited. ' * 30 + 'He left.\u201d That is all.'
    assert all(p.count('\u201c') == p.count('\u201d') for p in ci.paragraphs(quoted)), ci.paragraphs(quoted)
    # a long text without an empty line: each cut looks only at what lies near it
    seen, real = [], cs.quotations
    ci.sentence_end.__globals__['cs'].quotations = lambda t: seen.append(len(t)) or real(t)
    long = ''.join('[12:%02d] José: See you at the gate \U0001f600\n' % (n % 60) for n in range(4000)); parts = ci.paragraphs(long)
    ci.sentence_end.__globals__['cs'].quotations = real
    assert ''.join(''.join(parts).split()) == ''.join(long.split()) and seen and max(seen) <= 2800, max(seen)
    class Text(str):
        def translate(self, table): raise AssertionError('the whole rest was looked through')
    ci.sentence_end(Text('The guard waited. ' * 500), 1400)
    print('ok   long paragraphs are cut at the ends of sentences')

    def case(name, pages, filename='declaration.txt', note=''):
        db = cs.connect(); cid = cs.case_id(db, name); f = temp / filename; f.write_text(name + repr(pages))
        cs.add_document(db, cid, f, filename, pages, note, category='Applicant declaration')
        return db, cid

    def draft(db, cid, quotes):
        doc = cs.documents(db, cid)[0]
        for row in cs.passages(db, doc['id']):
            for q in quotes:
                if q in row['text']: assert cs.add_fact(db, cid, doc['id'], row, dict(quote=q, type='incident'))
        db.commit(); facts = cs.facts(db, cid)
        ctx = dict(contra=dict(labels=['D1'], open=[], items=[]), nexus=None, passages={doc['id']: cs.passages(db, doc['id'])}, unread=cs.unread(db, cid), named=[])
        _, blocks, answer = lr.declaration_draft('x', [doc], {f['id']: f for f in facts}, ctx)
        return blocks, answer, '\n'.join(b[1] for b in blocks if b[0] == 'note')

    # a page that ends in the middle of a sentence: the rest of it is marked, with the words before it
    db, cid = case('broken', [['It is completely false that 1'], ['I attacked the officer with a knife. I ran home. 2']])
    blocks, answer, notes = draft(db, cid, ['I attacked the officer with a knife.'])
    assert 'REVIEW NOTE for paragraph 1' in notes and 'It is completely false that”' in notes and 'only the end of a sentence' in answer, (notes, answer)
    db, cid = case('whole', [['PERSONAL STATEMENT', 'I was born in the north. 1'], ['2', 'I was stopped at the gate.']])
    assert 'only the end' not in draft(db, cid, ['I was born in the north.', 'I was stopped at the gate.'])[2]
    # the number of a paragraph does not hide what stands before it, and an introduction can hold for more than one
    said = ['I attacked the officer with a knife.', 'I burned the national flag.']
    db, cid = case('numbered', [['The police report claims the following:', '1. ' + said[0], '2. ' + said[1]]])
    notes = draft(db, cid, said)[2]; assert 'REVIEW NOTE for paragraph 1' in notes and 'claims the following:' in notes and 'may also introduce the paragraphs that follow' in notes, notes
    db, cid = case('numbered page', [['1. I was born in the north.', 'It is completely false that'], ['2. ' + said[0]]])
    notes = draft(db, cid, said[:1])[2]; assert 'It is completely false that' in notes and 'may also introduce' not in notes, notes
    db, cid = case('numbered whole', [['I, Jane Roe, declare as follows:', '1. I was born in the north.', '2. I was stopped at the gate.']])
    assert 'REVIEW NOTE' not in draft(db, cid, ['I was born in the north.', 'I was stopped at the gate.'])[2]
    print('ok   a sentence that began on the page before is marked in the draft')
    # a title, a heading or the line that opens a declaration does not make the statement below it half a sentence
    said = ['I was born in the north.', 'I was stopped at the gate.', 'They held me for two days.']
    db, cid = case('laid out', [['Declaration of Jane Roe', 'I, Jane Roe, declare as follows:', 'Background', said[0], 'Arrest and detention', said[1], '3. What happened next:', said[2]]])
    blocks, answer, notes = draft(db, cid, said)
    assert 'REVIEW NOTE' not in notes and 'only the end' not in answer and sum(b[0] == 'p' and s in b[1] for b in blocks for s in said) == 3, (notes, answer)
    for name, pages in (('header', [['It is completely false that'], ['Declaration of Jane Roe', 'I attacked the officer with a knife.']]),
                        ('capitals', [['It is completely false that'], ['STATEMENT OF FACTS', 'I attacked the officer with a knife.']]),
                        ('denied', [['I, Jane Roe, say that the following is not true:', 'I attacked the officer with a knife.']]),
                        ('claimed', [['The police report claims the following:', 'I attacked the officer with a knife.']]),
                        ('short', [['The guard claims', 'I attacked the officer with a knife.']])):
        db, cid = case(name, pages)
        blocks, answer, notes = draft(db, cid, ['I attacked the officer with a knife.'])
        assert 'REVIEW NOTE for paragraph 1' in notes and 'only the end of a sentence' in answer, (name, notes)
    print('ok   headings and the opening line of a declaration are told apart from a sentence that breaks off')

    # sentences in every script and in capitals are named when they are not in the draft
    passages = [dict(id=1, text='They came at night. I WAS NEVER A MEMBER OF THE PARTY. They beat me. 12.'), dict(id=2, text='Меня задержали. أنا لم أكن عضوا. मैं घर गया।'), dict(id=3, text='STATEMENT OF FACTS')]
    said = [s for _, s in lr.untold(passages, [])]
    assert 'I WAS NEVER A MEMBER OF THE PARTY.' in said and any('Меня' in s for s in said) and any('أنا' in s for s in said) and any('घर' in s for s in said) and '12.' not in said and 'STATEMENT OF FACTS' not in said, said
    print('ok   the draft names what it leaves out, in any script')

    # questions in Chinese and Japanese find the words that are in the documents
    db, cid = case('cjk', [['2021年5月3日我在市场被警察逮捕。警察打断了我的左臂。', 'わたしは市場で警察に逮捕されました。', 'The market was closed.']])
    for q in ('被警察逮捕', '我在市场被警察逮捕', '左臂怎么了？', '逮捕', '警察に逮捕されたのはいつ'):
        assert cs.search(db, cid, q), q
    assert '左臂' in cs.search(db, cid, '左臂')[0]['text'] and cs.search(db, cid, 'market')[0]['text'] == 'The market was closed.' and not cs.search(db, cid, '银行账户')
    print('ok   a case can be asked in Chinese and Japanese')

    # what holds no text, and pages without any, are named beside answers
    db, cid = case('silent', [[]], 'call.m4a', 'stored as an original only; this file type is not text-indexed yet')
    assert any('call.m4a' in line and 'no text of it can be searched' in line for line in cs.partly(db, cid)), cs.partly(db, cid)
    # a page with a picture in which nothing could be made out is named; an empty page is no reason for a warning
    from PIL import Image
    from pypdf import PdfReader, PdfWriter
    photo = Image.new('RGB', (600, 800), 'gray'); photo.paste('black', (100, 100, 400, 500)); photo.save(temp / 'photo.pdf'); Image.new('RGB', (600, 800), 'white').save(temp / 'white.pdf')
    book = PdfWriter(); book.add_blank_page(600, 800); book.add_page(PdfReader(temp / 'photo.pdf').pages[0]); book.add_blank_page(600, 800); book.add_page(PdfReader(temp / 'white.pdf').pages[0]); book.write(temp / 'scan.pdf')
    kept = ci.read_pages.__globals__['pdf_text']; ci.read_pages.__globals__['pdf_text'] = lambda path, index, page, ocr: ('Some words.' if index == 0 else '', 'looked')   # macOS is not asked here
    try: pages, note = ci.read_pages(temp / 'scan.pdf')
    finally: ci.read_pages.__globals__['pdf_text'] = kept
    assert '3 page(s) have no readable text' in note and cs.unseen(note) == 'no text could be made out in the picture on page 2', note
    db, cid = case('photo', pages, 'scan.pdf', note)
    assert cs.partly(db, cid) == ['D1 (scan.pdf): no text could be made out in the picture on page 2'], cs.partly(db, cid)
    assert any('picture on page 2' in b[1] for b in lr.document_blocks(cs.documents(db, cid)) if b[0] == 'note')
    db, cid = case('empty page', [['Some words.'], []], 'clean.pdf', '1 page(s) have no readable text'); assert not cs.partly(db, cid)
    print('ok   recordings, and pictures without readable text, are named')

    # Word forms: values in content controls, boxes and lists of a form, and pictures
    W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    run = lambda t: '<w:p><w:r><w:t>%s</w:t></w:r></w:p>' % t
    cell = lambda t: '<w:tc>%s</w:tc>' % run(t)
    box = lambda inner: '<w:r><w:fldChar w:fldCharType="begin"><w:ffData><w:checkBox>%s</w:checkBox></w:ffData></w:fldChar></w:r>' % inner
    body = ('<w:tbl><w:tr>%s<w:sdt><w:sdtContent>%s</w:sdtContent></w:sdt></w:tr></w:tbl>' % (cell('Full name'), cell('JANE ROE'))
            + '<w:p>' + box('<w:default w:val="0"/><w:checked/>') + '<w:r><w:t xml:space="preserve"> Yes </w:t></w:r>' + box('<w:default w:val="0"/>') + '<w:r><w:t xml:space="preserve"> No</w:t></w:r></w:p>'
            + '<w:p><w:r><w:sym w:font="Wingdings" w:char="F0FE"/><w:t xml:space="preserve"> Married </w:t><w:sym w:font="Wingdings" w:char="F0A8"/><w:t xml:space="preserve"> Single</w:t></w:r></w:p>'
            + '<w:p><w:r><w:fldChar w:fldCharType="begin"><w:ffData><w:ddList><w:result w:val="1"/><w:listEntry w:val="Citizen"/><w:listEntry w:val="Resident"/></w:ddList></w:ffData></w:fldChar></w:r></w:p>')
    with zipfile.ZipFile(temp / 'form.docx', 'w') as z:
        z.writestr('word/document.xml', '<w:document %s><w:body>%s</w:body></w:document>' % (W, body))
        z.writestr('word/media/image1.png', b'x'); z.writestr('word/media/image2.jpeg', b'x'); z.writestr('word/diagrams/data1.xml', '<a/>')
    pages, note = ci.read_pages(temp / 'form.docx'); text = '\n'.join(pages[0])
    assert 'Full name | JANE ROE' in text and '[ticked] Yes [not ticked] No' in text and '[ticked] Married [not ticked] Single' in text and 'Resident' in text and 'Citizen' not in text, text
    assert '2 picture(s) were not read' in note and '2 picture(s) were not read' in cs.unseen(note), note
    print('ok   Word forms keep their values and boxes, and pictures are named')

    # ---------------------------------------------------------------- attached files
    A = load('attachments.py')
    assert A.left_out(temp / 'form.docx') == 'The text of SmartArt was not read. 2 picture(s) were not read.', A.left_out(temp / 'form.docx')
    block, _, notes = A.read_all([dict(name='form.docx', path=str(temp / 'form.docx'), kind='office')])
    assert 'The text of SmartArt was not read.' in block and 'You have not read the rest' not in block and 'SmartArt' in notes[0] and 'first part' not in notes[0], (block, notes)
    print('ok   a chat says what of an Office file was not read')
    import numpy as np
    from PIL import Image
    grey = np.full((400, 600), 60000, np.uint16); grey[100:300, 100:400] = 8000
    Image.fromarray(grey).save(temp / 'deep.png'); assert Image.open(temp / 'deep.png').mode.startswith('I')
    card = A.stage(temp / 'deep.png', 'deep.png'); made = Image.open(P('drafts') / card['file'])
    assert made.getpixel((200, 200)) == (31, 31, 31) and made.getpixel((10, 10)) == (234, 234, 234), (made.getpixel((200, 200)), made.getpixel((10, 10)))
    Image.fromarray(grey).save(temp / 'clear.png', transparency=8000); made = A.opaque(Image.open(temp / 'clear.png'))
    assert made.getpixel((200, 200)) == (255, 255, 255) and made.getpixel((10, 10)) == (234, 234, 234)
    print('ok   a grey picture with 16 bits keeps its picture')

    # ---------------------------------------------------------------- Knowledge
    k = load('knowledge.py')
    found = [dict(name='lease.txt', ext='.txt', page=1, text='The deposit is 900 euros. Notice is three months.')]
    for answer in ('**Sources**\n\n- Rent [1]\n- Notice [1]', 'Yes. Under **Sources**, three items are listed [1].', 'The budget lists these:\n\n**Sources**\n\n- Rent [1]'):
        assert k.finished(answer, found).startswith(answer), k.finished(answer, found)
    assert k.finished('Rent [1].\n\n**Sources**\n\n- [1] made up', found).count('made up') == 0
    print('ok   an answer that writes the word Sources itself stays whole')
    listed = k.checked('1. Pay the deposit of 900 euros [1]\n**2.** Give notice [1]\n### 3. Ask first [1]\n4) Keep the receipt [1]', found)
    assert 'Not found' not in listed, listed
    assert 'Not found in the cited passages: 500' in k.checked('1. Pay 500 [1]', found)
    print('ok   the numbers of a list are not reported as missing from the sources')
    db = k.connect()
    for folder, words in (('one', 'Invoice for the roof, Q3 2026.'), ('two', 'Invoice for the garden, 2025.'), ('three', '계약은 오 년이고 기간은 정해져 있다.'), ('four', 'The HR office is in the EU.')):
        (temp / folder).mkdir(); f = temp / folder / ('invoice.txt' if folder in ('one', 'two') else folder + '.txt'); f.write_text(words); k.add(db, f)
    assert sorted(d['name'] for d in k.listing(db)['docs'] if d['name'].startswith('invoice')) == ['invoice.txt', 'invoice.txt (2)']
    hits = k.search(db, 'invoice'); assert sorted(h['name'] for h in hits if h['name'].startswith('invoice')) == ['invoice.txt', 'invoice.txt (2)'], hits
    hits = [h for h in hits if h['name'].startswith('invoice')]
    shown = k.checked('Two invoices [1] [2]: invoice.txt (2) and invoice.txt.', hits); assert 'invoice.txt (2)' in shown and 'Not found' not in shown, shown
    print('ok   two documents of one name can be told apart')
    assert k.words('What was revenue in Q3?') == ['revenue', 'q3'] and k.words('HR EU policy') == ['hr', 'eu', 'policy'] and k.words('계약 기간') == ['계약', '기간'], (k.words('What was revenue in Q3?'), k.words('HR EU policy'))
    assert k.words('IS IT IN') == [] and k.words('is it up to us') == []
    assert any(h['name'] == 'three.txt' and h['words'] == 2 for h in k.search(db, '계약 기간')) and any(h['name'] == 'four.txt' and h['words'] == 1 for h in k.search(db, 'HR'))
    print('ok   short names and Korean words are searched for')

    # a question finds its document by its words among others in the same writing, whatever stands against the word
    def ranked(target, others, *asked):
        for d in k.listing(db)['docs']: k.remove(db, d['id'], lambda p: os.remove(p))
        for n, words in enumerate([target, *others]):
            f = temp / ('t%d.txt' % n); f.write_text(words); k.add(db, f)
        for q in asked:
            hits = [h for h in k.search(db, q) if h['name'] == 't0.txt']
            assert hits and hits[0]['words'], (q, k.words(q), hits)
    ranked('임대인 김민수. 보증금 500만원, 매월 말일 지급.', ['회의실 %d번은 오전에 예약할 수 있습니다.' % n for n in range(8)], '보증금은 얼마인가요?', '임대인이 누구입니까?', '보증금')
    ranked('계약은 2024년에 시작하며 iPhone은 회사가 제공한다.', ['회의실 %d번은 오전에 예약할 수 있습니다.' % n for n in range(8)], '2024', 'iPhone', 'iPhone을 누가 주나요?')
    ranked('承租人一次性支付押\n金，数额为三千元。', ['会议室%d号上午可以预订。' % n for n in range(8)], '押金', '押金是多少？')
    ranked('佐々木の内線番号は42です。契約A7781とiPhoneの保証は2023年です。', ['会議室%d号は午前に予約できます。' % n for n in range(8)], '佐々木', 'iPhone', '2023', 'A7781', '佐々木の電話は?')
    ranked('किराया हर महीने की पहली तारीख को दिया जाता है।', ['बैठक कक्ष %d सुबह खुला रहता है।' % n for n in range(8)], 'किराया', 'किराया कब दिया जाता है?')
    ranked('違約金は三百万円とする。', ['会議室の予約は総務部に午前中に連絡してください。番号%d。' % n for n in range(8)], '会議室の予約について総務部に連絡しましたが、午前中は担当者が席を外していて、午後にもう一度電話するようにと言われました。ところで違約金はいくらですか?')
    assert '보증금' in k.words('보증금은') and k.words('나는') == ['나는'] and 'किराया' in k.words('किराया?') and k.words('José') == k.words('José'.lower()), k.words('보증금은')
    # documents that were indexed as before are indexed again once, and a damaged index does not keep Knowledge shut
    with db: db.execute("update settings set v=1 where k='pairs'"); db.execute('delete from chunk_index'); db.execute('insert into chunk_index(rowid,text) select id,text from chunks')
    db.close(); db = k.connect(); assert any(h['name'] == 't0.txt' and h['words'] for h in k.search(db, '違約金'))
    with db: db.execute("update settings set v=1 where k='pairs'"); db.execute('update chunk_index_data set block=zeroblob(length(block)) where id>=10')
    db.close(); db = k.connect(); assert len(k.listing(db)['docs']) == 9; db.close()
    print('ok   Korean, Hindi, Chinese and Japanese questions find their words')

    # ---------------------------------------------------------------- repairs
    os.chdir(temp); (temp / 'data').mkdir(); os.chdir(temp / 'data')
    B = load(str(app / 'backup.py')); Rp = load(str(app / 'repairs.py'))
    repairs = Rp.Repairs(B, types.SimpleNamespace(record=lambda *a: None), lambda: [], {})
    do = lambda what: repairs.do(what, repairs.plan(what)['token'])
    B.schedule_removal(['chats', 'models']); do('removal'); assert repairs.last()['what'] == 'removal'
    label = next(label for g, label, _ in B.GROUPS if g == 'models')
    assert label in repairs.plan('undo')['changes'][0], repairs.plan('undo')
    B.schedule_removal(['logs']); B.apply_removal(lambda p: os.remove(p))
    assert repairs.last() is None and not os.path.exists('remove-pending.json')
    print('ok   a removal that was given up does not come back after a later choice, and the undo names what it would set')
    os.chdir(source)

print('PASS what is read, shown, saved and searched stays whole')
