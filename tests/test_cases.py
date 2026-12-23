"""Deterministic tests for the legal case store, ingest, quote checks and rendering. No model needed."""
import json, os, pathlib, runpy, shutil, stat, tempfile, types
source = pathlib.Path.cwd()
with tempfile.TemporaryDirectory() as folder:
    for name in ('casestore.py', 'caseingest.py', 'legalrender.py', 'legalflow.py', 'authority.py'):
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
    cs.save_analysis(db, cid, 'contradictions', 'x', dict(items=[dict(a=ids[0], b=ids[1], issue='dates', difference='The dates differ.', assessment='unresolved_conflict', question='Which date is correct?')], documents=2, facts=2, failed_parts=0, batched=False))
    point = lambda t: dict(text=t, facts=[ids[0]])
    cs.save_analysis(db, cid, 'nexus', 'x', dict(incidents=[dict(label='Attack outside the office', facts=ids, analysis=dict(
        occurred=point('She was attacked.'), perpetrator=point('Three men.'), identification=point('An armband.'), knowledge=point('Not established by the indexed evidence.'),
        communicated=point('A warning.'), causal_link=point('The warning named the party.'), contrary=point('None indexed.'),
        grounds=['political opinion'], inference_level='direct evidence', unproven=['Identity of the men'], additional_evidence=['Clinic record']))], truncated=False, failed=0, grouped=True))
    auth = runpy.run_path('authority.py')
    assert auth['handle'](db, cid, 'How are you?') is None
    assert 'is **off**' in auth['handle'](db, cid, 'Show 8 CFR 208.13') and 'Nothing was sent' in auth['handle'](db, cid, 'Find regulations on corroboration')
    assert 'now **on**' in auth['handle'](db, cid, 'Enable online research')
    blocked = auth['handle'](db, cid, 'Find regulations about Kestrel and the Harrow office')
    assert 'Nothing was sent' in blocked and 'kestrel' in blocked and 'harrow' in blocked, blocked
    assert auth['private_terms'](db, cid, 'corroboration requirement for asylum credibility') == []
    assert 'cannot verify court' in auth['handle'](db, cid, 'Verify 480 U.S. 421') or 'switched off' in auth['handle'](db, cid, 'Verify 480 U.S. 421')
    assert 'now **off**' in auth['handle'](db, cid, 'Disable online research')
    cs.save_analysis(db, cid, 'adversarial', 'x', dict(views=[dict(who='DHS trial attorney', focus='cross-examination', concerns=[dict(issue='credibility', text='The dates differ.', facts=ids[:2])], responses=[dict(text='The clinic record is dated.', facts=ids[:1])])], failed=0, removed_predictions=0, facts_capped=False))
    u = cs.unsupported
    src = ['On 14 March 2023, at about 8 p.m., three men stopped me outside the Harrow district office', 'my left arm was broken']
    assert u('On 14 March 2023 three men stopped me outside the Harrow district office. My left arm was broken.', src) == []
    assert u('On 21 March 2023 three men stopped me.', src) == ['21'] and u('Two men stopped me.', src) == ['Two']
    assert u('My right arm was broken.', src) == ['right'] and u('Soldiers from Valdoria stopped me.', src) == ['Soldiers', 'Valdoria']
    assert u('They said "you will never work here again" to me.', src) == ['never', '"you will never work here again"']
    assert u("The applicant's declaration states that three men stopped her on the 14th.", src, ['applicant', 'declaration']) == []
    cs.save_analysis(db, cid, 'declaration', 'x', dict(paragraphs=[dict(text='On 14 March 2023 three men stopped me outside the Harrow district office.', facts=[ids[0]], verbatim=False)], replaced=1, failed=0, facts=1, written=1))
    cs.save_analysis(db, cid, 'memo', 'x', dict(paragraphs=[dict(text='The applicant declaration states that three men stopped her.', facts=[ids[0]], verbatim=False), dict(text='Witness declaration (D2) states: "two men"', facts=[ids[1]], verbatim=True)], replaced=0, failed=0, facts=2, written=1))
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
    assert 'DHS trial attorney' in text and '[Credibility] The dates differ.' in ' '.join(p.text for p in Document('artifacts/Harbor-4.docx').paragraphs)
    text, files = render(5, 'declaration', 'Test')
    body = ' '.join(p.text for p in Document('artifacts/Harbor-5.docx').paragraphs)
    assert '1. On 14 March 2023 three men stopped me' in body and 'REVIEW NOTE for paragraph 1' in body and '21 March 2023' in body and 'to be confirmed by the applicant' in body
    assert 'rejected for adding or changing a detail' in text and 'does not sign or file' in text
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
    key = runpy.run_path('legalrender.py')['date_key']
    assert [key(x) for x in ('March 14, 2023', '14th March 2023', '2023-03-14', 'May 2023', 'last year')] == ['2023-03-14', '2023-03-14', '2023-03-14', '2023-05-00', '']
    print('PASS case store, immutable originals, quote matching, search, reports, drafts, detail check, matrix and quotation check')
