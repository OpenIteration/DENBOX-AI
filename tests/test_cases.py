"""Deterministic tests for the legal case store, ingest, quote checks and rendering. No model needed."""
import json, os, pathlib, runpy, shutil, stat, tempfile, types
source = pathlib.Path.cwd()
with tempfile.TemporaryDirectory() as folder:
    for name in ('own.py', 'casestore.py', 'caseingest.py', 'legalrender.py', 'legalflow.py', 'authority.py', 'flight.py', 'online.py'):
        shutil.copy(source / name, folder)
    runpy.run_path(str(source / 'tests/real_vision.py'))['put'](folder, source)
    shutil.copytree(source / 'fixtures' / 'legal', pathlib.Path(folder) / 'fixtures')
    os.chdir(folder)
    cs = types.SimpleNamespace(**runpy.run_path('casestore.py'))
    ingest = runpy.run_path('caseingest.py')['ingest']
    first = ingest('Test', 'fixtures/Declaration-Mira-Kestrel.txt', 'Declaration-Mira-Kestrel.txt')
    assert 'Added to case' in first and 'D1' in first and 'Applicant declaration' in first, first
    assert 'Already in case' in ingest('Test', 'fixtures/Declaration-Mira-Kestrel.txt', 'copy.txt')
    assert 'D2' in ingest('Test', 'fixtures/Witness-Tomas-Reller.docx', 'Witness-Tomas-Reller.docx')
    assert 'D3' in ingest('Test', 'fixtures/Medical-Saint-Orla-Clinic.pdf', 'Medical-Saint-Orla-Clinic.pdf')
    db = cs.connect(); cid = cs.case_id(db, 'Test', create=False)
    docs = cs.documents(db, cid)
    assert [d['category'] for d in docs] == ['Applicant declaration', 'Witness declaration', 'Medical record'], [d['category'] for d in docs]
    for d in docs:
        stored = pathlib.Path(d['stored'])
        assert cs.sha256_file(stored) == d['sha256'] and not stored.stat().st_mode & stat.S_IWUSR
    assert stat.S_IMODE(os.stat('cases').st_mode) == 0o700
    p1 = cs.passages(db, docs[0]['id'])
    assert len(p1) >= 9, len(p1)   # one passage per numbered paragraph, not one blob
    attack = next(p for p in p1 if '14 March 2023' in p['text'])
    assert cs.add_fact(db, cid, docs[0]['id'], attack, dict(quote='three men stopped me outside the Harrow district office', type='incident', date='14 March 2023', summary='Three men stopped her.'))
    assert not cs.add_fact(db, cid, docs[0]['id'], attack, dict(quote='four soldiers arrested me at the border', type='incident'))  # invented quote is refused
    witness = next(p for p in cs.passages(db, docs[1]['id']) if '21 March 2023' in p['text'])
    assert cs.add_fact(db, cid, docs[1]['id'], witness, dict(quote='On the evening of 21 March 2023 I saw two men attack Mira Kestrel', type='incident', date='21 March 2023', summary='Two men attacked her.'))
    db.commit()
    assert cs.find_quote(db, cid, 'told me to  stay out of politics') and not cs.find_quote(db, cid, 'told me to leave the country forever')
    hits = cs.search(db, cid, 'What did the police officer say?')
    assert hits and any('police' in h['text'] for h in hits)
    ids = [f['id'] for f in cs.facts(db, cid)]
    now = lambda kind: cs.facts_hash(db, cid, cs.VERSIONS[kind])
    cs.save_analysis(db, cid, 'contradictions', now('contradictions'), dict(items=[dict(a=ids[0], b=ids[1], issue='dates', difference='The dates differ.', assessment='unresolved_conflict', question='Which date is correct?')], labels=['D1', 'D2'], facts=2, parts=1, open=[]))
    point = lambda t: dict(text=t, facts=[ids[0]])
    cs.save_analysis(db, cid, 'nexus', now('nexus'), dict(incidents=[dict(label='Attack outside the office', facts=ids, analysis=dict(
        occurred=point('She was attacked.'), perpetrator=point('Three men.'), identification=point('An armband.'), knowledge=point('Not established by the indexed evidence.'),
        communicated=point('A warning.'), causal_link=point('The warning named the party.'), contrary=point('None indexed.'),
        grounds=['political opinion'], inference_level='direct evidence', unproven=['Identity of the men'], additional_evidence=['Clinic record']))], more=[], grouped=True, all_grouped=True, late=False, loose=[], unseen=0, background=[0, 0], marked=0, gone=0))
    auth = runpy.run_path('authority.py')
    assert auth['handle'](db, cid, 'How are you?') is None
    assert 'is **off**' in auth['handle'](db, cid, 'Show 8 CFR 208.13') and 'Nothing was sent' in auth['handle'](db, cid, 'Find regulations on corroboration')
    for q in ('do not enable online research', 'Please do not enable online research.', 'Never turn on online research for this case.', 'Does the officer allow applicants to do online research?', 'I will not allow any online research here', 'Did the officials allow her online research?', 'Why did the police not allow him to do online research?'):
        said = auth['handle'](db, cid, q); assert not auth['online'](db, cid) and 'now **on**' not in str(said), (q, said)
    for q in ('enable online research', 'Please turn on online legal research.', 'turn online research on'):
        assert 'now **on**' in auth['handle'](db, cid, q), q
        assert 'now **off**' in auth['handle'](db, cid, 'please turn online research off') and not auth['online'](db, cid)
    assert 'now **on**' in auth['handle'](db, cid, 'Enable online research')
    blocked = auth['handle'](db, cid, 'Find regulations about Kestrel and the Harrow office')
    assert 'Nothing was sent' in blocked and 'kestrel' in blocked and 'harrow' in blocked, blocked
    assert auth['private_terms'](db, cid, 'corroboration requirement for asylum credibility') == []
    for q in ('Verify 480 U.S. 421', 'Verify Matter of Kestrel-Venn, 29 I&N Dec. 411 (BIA 2024)', 'Is Reller v. Garland a real case?', 'check 512 F. Supp. 2d 1203', 'Look up 8 U.S.C. 1158'):
        said = auth['handle'](db, cid, q); assert said and 'cannot check decisions' in said and '**unverified**' in said and 'nothing was sent' in said and 'token' not in said, (q, said)
    assert all(auth['handle'](db, cid, q) is None for q in ('What did the officer say?', 'Verify the quotations in D1.', 'Check whether D2 names Matter of Kestrel-Venn.', 'Was it only a matter of time?', 'Who is she?'))
    # a question that only names a section or the rules in a paper is for the documents; a lookup is a message that asks for nothing else
    import subprocess
    rules = cs.case_id(db, 'Rules'); auth['set_online'](db, rules, True); asked, web = [], auth['handle'].__globals__; real = web['get']; web['get'] = lambda url, post=None: asked.append(url) or (_ for _ in ()).throw(OSError())
    for q in ('What does D1 say that matters under 8 CFR 208.13?', 'Draft a declaration that addresses 8 CFR 208.13(b).', 'Does my statement meet 8 CFR 208.13?', 'Check whether D1 quotes 8 CFR 208.13 correctly.',
              'Find the rules of the detention centre that my statement mentions', 'Search my statement for rules the officers broke', 'Find in D2 the rules about custody'):
        assert auth['handle'](db, rules, q) is None and not asked, (q, asked)
    for q in ('Show 8 CFR 208.13', '8 C.F.R. § 208.13', 'Please show me the current text of 8 CFR 208.13(b)(1).', 'What does 8 CFR 208.13 say?', 'Verify 8 CFR 208.13', 'look up 8 CFR 208.13 please'):
        asked.clear(); said = auth['handle'](db, rules, q); assert asked and 'could not be reached' in said and 'nothing new is known about 8 CFR 208.13' in said, (q, said)
    for q in ('Please retrieve 8 CFR 208.13 from eCFR', 'Get 8 CFR 208.13 from ecfr.gov', 'Does 8 CFR 208.13 exist?', 'Is 8 CFR 208.13 still valid?', 'Is 8 CFR 208.13 real?', 'Is 8 CFR 208.13 still in force?', 'Verify that 8 CFR 208.13 exists', 'Check whether 8 CFR 208.13 is real', 'Can you check if 8 CFR 208.13 is still in force?', 'Show me 8 CFR 208.13(b) and (c)'):
        asked.clear(); said = auth['handle'](db, rules, q); assert asked and said.count('nothing new is known about 8 CFR 208.13') == 1, (q, said)
    for q, other in (('Retrieve 8 CFR 208.13 and 208.16', '208.16'), ('Show 8 CFR 208.13(b), 208.16(c) and 8 CFR 1208.13', '1208.13'), ('Are 8 CFR 208.13 and 208.16 still in force?', '208.16')): said = auth['handle'](db, rules, q); assert 'about 8 CFR 208.13' in said and 'about 8 CFR %s' % other in said, (q, said)
    asked.clear()
    for q in ('Is 8 CFR 208.13 met in D1?', 'Is 8 CFR 208.13 still in force for Mira Kestrel?', 'Does 8 CFR 208.13 exist in my statement?', 'Check whether 8 CFR 208.13 is quoted in the letter', 'Verify that 8 CFR 208.13 is satisfied by D2', 'Does 8 CFR 208.13 apply?', 'Show 8 CFR 208.13 and the letter of the pastor', 'Show 8 CFR 208.13 and 14 March 2023'):
        assert auth['handle'](db, rules, q) is None and not asked, (q, asked)
    said = auth['handle'](db, rules, 'Show 8 CFR 208.13 and 8 CFR 1208.13'); assert '8 CFR 208.13' in said and '8 CFR 1208.13' in said, said
    # only the answer that there is no such section says something about the section
    titles = json.dumps(dict(titles=[dict(number=8, up_to_date_as_of='2026-12-18', reserved=False)])).encode()
    def cut(code, words):
        def get(url, post=None):
            if 'titles.json' in url: return titles
            raise subprocess.CalledProcessError(code, 'curl', stderr=words)
        return get
    for code, words in ((6, b'curl: (6) Could not resolve host'), (28, b'curl: (28) Operation timed out'), (56, b''), (22, b'curl: (22) The requested URL returned error: 503')):
        web['get'] = cut(code, words); said = auth['handle'](db, rules, 'Show 8 CFR 208.13'); assert 'could not be reached' in said and 'removed' not in said, (code, said)
    web['get'] = cut(22, b'curl: (22) The requested URL returned error: 404'); assert 'no current section 8 CFR 208.13' in auth['handle'](db, rules, 'Show 8 CFR 208.13')
    # a section that was fetched before is shown from the case, with its date
    web['get'] = lambda url, post=None: titles if 'titles.json' in url else b'{}' if 'versions/' in url else b'<HEAD>208.13 Eligibility.</HEAD><P>(a) The burden of proof is on the applicant.</P>'
    assert 'Stored in this case as **D1**' in auth['handle'](db, rules, 'Show 8 CFR 208.13'); web['get'] = cut(6, b'')
    for state in (True, False):
        auth['set_online'](db, rules, state); said = auth['handle'](db, rules, 'Show 8 CFR 208.13'); assert 'stored in this case as D1' in said and 'as of 2026-12-18' in said and 'burden of proof is on the applicant' in said, said
    web['get'] = real
    assert 'now **off**' in auth['handle'](db, cid, 'Disable online research')
    adverse = dict(views=[dict(who='DHS trial attorney', focus='cross-examination', concerns=[dict(issue='credibility', text='The dates differ.', facts=ids[:2])], responses=[dict(text='The clinic record is dated.', facts=ids[:1])])], failed=[], removed_predictions=0, shown=2, facts=2, marked=0, gone=0)
    cs.save_analysis(db, cid, 'adversarial', 'of other statements', adverse)
    u = cs.unsupported
    src = ['On 14 March 2023, at about 8 p.m., three men stopped me outside the Harrow district office', 'my left arm was broken']
    assert u('On 14 March 2023 three men stopped me outside the Harrow district office. My left arm was broken.', src) == []
    assert u('On 21 March 2023 three men stopped me.', src) == ['21 March 2023'] and u('Two men stopped me.', src) == ['Two men']
    assert u('My right arm was broken.', src) == ['right arm'] and u('Soldiers from Valdoria stopped me.', src) == ['Valdoria']
    assert u('They said "you will never work here again" to me.', src) == ['“you will never work here again”']
    assert u("The applicant's declaration states that three men stopped her on the 14th.", src, ['applicant', 'declaration']) == []
    db.close()
    render = runpy.run_path('legalrender.py')['render']
    from docx import Document
    from openpyxl import load_workbook
    from pypdf import PdfReader
    text, files = render(1, 'contradictions', 'Test')
    assert files == ['Harbor-1.docx', 'Harbor-1.pdf'] and '1 potential discrepancy' in text
    body = ' '.join(c.text for t in Document('artifacts/Harbor-1.docx').tables for r in t.rows for c in r.cells)
    assert '21 March 2023' in body and 'three men stopped me' in body
    pdf = ' '.join(p.extract_text() for p in PdfReader('artifacts/Harbor-1.pdf').pages)
    assert 'Question for the applicant' in pdf and 'not legal advice' in pdf.lower()
    text, files = render(2, 'nexus', 'Test')
    assert 'Not retrieved' in ' '.join(p.text for p in Document('artifacts/Harbor-2.docx').paragraphs)
    text, files = render(4, 'adversarial', 'Test')
    assert not files and 'no result for the documents as they are now' in text, text   # an analysis of other statements is not shown as one of these
    db = cs.connect(); cs.save_analysis(db, cid, 'adversarial', now('adversarial'), adverse); db.close()
    text, files = render(4, 'adversarial', 'Test')
    assert 'DHS trial attorney' in text and '[Credibility] The dates differ.' in ' '.join(p.text for p in Document('artifacts/Harbor-4.docx').paragraphs)
    text, files = render(5, 'declaration', 'Test')
    body = ' '.join(p.text for p in Document('artifacts/Harbor-5.docx').paragraphs)
    assert '1. On 14 March 2023, at about 8 p.m., three men stopped me' in body and 'REVIEW NOTE for paragraph 1' in body and '21 March 2023' in body and 'to be confirmed by the applicant' in body
    assert 'word for word from D1 (Declaration-Mira-Kestrel.txt)' in text and 'does not sign or file' in text and 'of these documents are not in the draft' in text and 'I left Valdoria on 19 June 2023. [D1 p.1 ¶' in body.split('Not in this draft')[1], text
    text, files = render(6, 'memo', 'Test')
    body = ' '.join(p.text for p in Document('artifacts/Harbor-6.docx').paragraphs)
    assert '3. Points of conflict in the record (1)' in body and 'The dates differ.' in body and 'no legal argument' in body.lower() and 'Identity of the men' in body
    text, files = render(3, 'matrix', 'Test')
    book = load_workbook('artifacts/Harbor-3.xlsx')
    assert book.sheetnames == ['Matrix', 'Chronology', 'Contradictions', 'Documents', 'Read me']
    assert book['Matrix'].max_column == 22 and book['Matrix'].max_row == 2 and book['Chronology']['A2'].value == '2023-03-14'
    verify = runpy.run_path('legalflow.py')['verify_quotes']
    report = verify('Test', 'verify quotes', [['q', 'She said the officer "told me to stay out of politics" and that "the mayor personally ordered the attack on me".', '[]']])
    assert '1 of 2' in report and 'Not found' in report, report
    said = 'The men said "We will kill you" and "You are dead". The officer "refused to write a report and told me to stay out of politics" [D1 p.1 ¶8]. He said „told me … to stay out of politics“ [D2 p.1 ¶1], \'three men stopped me\' and «the mayor ordered this»; the "nexus" is open.'
    report = verify('Test', 'verify the quotations in the previous answer', [['Read the declaration again and quote every threat.', said, '[]'], ['Read Letter.txt', 'Added to case “Test” as D4 · 1 page(s)\n\nLocal extract · Letter.txt\n"never said by anybody here"', '[]']])
    assert '2 of 6 quotation(s)' in report and all('**Not found in any case document:** “%s”' % q in report for q in ('We will kill you', 'You are dead', 'the mayor ordered this')), report
    assert '- ✅ “refused to write a report and told me to stay out of politics” — D1 p.1 ¶8' in report and '**Not at the cited place:** “told me … to stay out of politics” — it stands in D1 p.1 ¶8' in report and '✅ “three men stopped me” — D1 p.1 ¶5' in report, report
    assert '**Not checked**, because one or two words say too little: “nexus”.' in report and 'never said' not in report, report
    assert 'Quotation check · D1' in verify('Test', 'verify the quotations in d1', [])
    key = runpy.run_path('legalrender.py')['date_key']
    assert [key(x) for x in ('March 14, 2023', '14th March 2023', '2023-03-14', 'May 2023', 'last year')] == ['2023-03-14', '2023-03-14', '2023-03-14', '2023-05-00', '']
    # words of Hindi, Nepali or Tamil are found, also short ones and ones with vowel signs
    db = cs.connect(); hindi = cs.case_id(db, 'Hindi'); pathlib.Path('hi.txt').write_text('x')
    lines = ['किरायेदार हर महीने की पाँच तारीख तक किराया देगा।', 'घर की चाबी मालिक के पास रहेगी।', 'सूचना दो महीने पहले दी जाएगी।', 'வாடகை ஒப்பந்தம் ஒரு வருடம்.']
    cs.add_document(db, hindi, 'hi.txt', 'hi.txt', [lines]); first_ = lambda q: [h['text'] for h in cs.search(db, hindi, q)][:1]
    assert first_('सूचना कब') == [lines[2]] and first_('घर') == [lines[1]] and first_('किराया') == [lines[0]] and first_('வாடகை') == [lines[3]], [first_(q) for q in ('सूचना कब', 'घर', 'किराया', 'வாடகை')]
    # a copy that does not fit leaves nothing behind
    pathlib.Path('big.txt').write_text('A long statement.'); whole = shutil.copyfile
    def breaks(a, b, **k): pathlib.Path(b).write_text('A lo'); raise OSError(28, 'No space left on device')
    before = sorted(pathlib.Path('cases').rglob('*.*')); shutil.copyfile = breaks
    try: cs.add_document(db, hindi, 'big.txt', 'big.txt', [['A long statement.']]); raise AssertionError('added')
    except OSError as e: assert e.errno == 28
    finally: shutil.copyfile = whole
    assert sorted(pathlib.Path('cases').rglob('*.*')) == before and len(cs.documents(db, hindi)) == 1
    # a whole case can be deleted, and before a new one is made it can be asked whether the name is taken
    assert cs.held(db, 'hindi')['name'] == 'Hindi' and cs.held(db, 'Hindi')['docs'] == 1 and cs.held(db, 'Nobody') is None and cs.case_id(db, 'Nobody', create=False) is None
    def refuse(p): raise OSError('no')
    try: cs.delete_case(db, 'Hindi', refuse); raise AssertionError('deleted')
    except OSError: assert cs.held(db, 'Hindi')['docs'] == 1 and first_('घर') == [lines[1]]
    gone = []; others = len(cs.documents(db, cs.case_id(db, 'Test'))); cs.delete_case(db, 'Hindi', lambda p: gone.append(p.name) or (os.chmod(p, 0o700), shutil.rmtree(p)))
    assert gone == [str(hindi)] and cs.held(db, 'Hindi') is None and len(cs.documents(db, cs.case_id(db, 'Test'))) == others and cs.search(db, cs.case_id(db, 'Test'), 'police officer')
    assert not any(db.execute(f'select count(*) from {t} where case_id=?', (hindi,)).fetchone()[0] for t in ('documents', 'facts', 'analyses', 'settings', 'audit')) and 'चाबी'.encode() not in pathlib.Path('cases/cases.db').read_bytes()
    # its chats stay and name its papers: in a new case of this name no other paper gets an old number, and the name itself is not kept
    assert b'Hindi' not in pathlib.Path('cases/cases.db').read_bytes(); forget = lambda p: (os.chmod(p, 0o700), shutil.rmtree(p))
    for n, name in ((2, 'Hindi'), (3, 'Hindi')):
        again_ = cs.case_id(db, name); pathlib.Path('rent.txt').write_text('The rent, %d.' % n); row, new = cs.add_document(db, again_, 'rent.txt', 'rent.txt', [['The rent.']]); assert new and row['label'] == 'D%d' % n, (n, row['label']); cs.delete_case(db, name, forget)
    empty = cs.case_id(db, 'Hindi'); cs.delete_case(db, 'Hindi', forget); assert cs.add_document(db, cs.case_id(db, 'Hindi'), 'rent.txt', 'rent.txt', [['The rent.']])[0]['label'] == 'D4'
    assert cs.add_document(db, cs.case_id(db, 'Urdu'), 'rent.txt', 'rent.txt', [['The rent.']])[0]['label'] == 'D1'; db.close()
    print('PASS case store, immutable originals, quote matching, search, reports, drafts, detail check, matrix and quotation check')
