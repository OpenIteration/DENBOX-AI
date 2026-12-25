"""What a legal case may call retrieved, stated, checked, compared or found. The real case code runs, from the question to the Word, PDF and Excel files;
only the model is a stand-in (the clerk below), the papers are made up, and nothing is sent anywhere."""
import contextlib, io, json, os, pathlib, re, runpy, shutil, sys, tempfile, types
source = pathlib.Path.cwd()
CLERK = r'''
"""Stand-in for the model. It works honestly; play.py can put another answer in the place of one of them."""
import json, re, types, importlib
def load4(): return None, None
def predict(m, t, messages, limit, think=False, temperature=0.0):
    import play
    system, user = messages[0]['content'], messages[1]['content']
    text = play.play(system, user, limit)
    if text is None: text = honest(system, user)
    with open('asked.jsonl', 'a') as f: f.write(json.dumps([system, user, text]) + '\n')
    yield types.SimpleNamespace(text=text)
DATE = r'\d{1,2} (?:January|February|March|April|May|June|July|August|September|October|November|December) \d{4}'
def ids(user): return [int(i) for i in re.findall(r'^F(\d+) \|', user, re.M)]
def honest(system, user):
    if system.startswith('A user is working'):
        q = user.lower()
        return json.dumps(dict(action=next((a for w, a in (('memorandum', 'memo'), ('declaration', 'declaration'), ('matrix', 'matrix'), ('nexus', 'nexus'), ('adversarial', 'adversarial'), ('contradiction', 'contradictions')) if w in q), 'question')))
    if system.startswith('You index evidence'):   # every sentence is one statement, with its date if one stands in it
        out = []
        for pid, text in re.findall(r'<<P(\d+)>> (.*)', user):
            for s in re.split(r'(?<=[.!?])\s+', text):
                if len(s) > 14: out.append(dict(p=int(pid), quote=s[:250], type='incident' if re.search('attack|stopped|beat|stone', s) else 'other', date=(re.findall(DATE, s) or [''])[0], place='', actor='', summary=s[:250]))
        return json.dumps(out)
    if system.startswith('You are reviewing'):   # sees a planted difference if both papers lie before it
        a = re.search(r'^F(\d+) \| (D\d+) .*attack.*14 March 2023', user, re.M); b = re.search(r'^F(\d+) \| (D\d+) .*21 March 2023.*attack', user, re.M)
        return json.dumps([dict(a=int(a[1]), b=int(b[1]), issue='dates', difference='One says 14 March 2023, the other 21 March 2023.', assessment='unresolved_conflict', question='Which date is right?')] if a and b and a[2] != b[2] else [])
    if system.startswith('Below are indexed'): return json.dumps([dict(label='Attack', facts=ids(user)[:4])])
    if system.startswith('You assist with asylum'):
        return json.dumps(dict({k: dict(text='Not established by the indexed evidence.', facts=[]) for k in ('occurred', 'perpetrator', 'identification', 'knowledge', 'communicated', 'causal_link', 'contrary')},
                               grounds=['political opinion'], inference_level='circumstantial inference', unproven=['Identity of the men'], additional_evidence=['Clinic record']))
    if system.startswith('You are stress-testing'): return json.dumps(dict(concerns=[dict(issue='nexus', text='The motive is not documented.', facts=ids(user)[:1])], responses=[]))
    if system.startswith(('You help an asylum', 'You write the statement')): return '[]'
    return 'The documents do not show it.'
'''
HONEST = 'def play(system, user, limit): return None\n'
CAPTION = 'IMMIGRATION COURT\nNEWARK, NEW JERSEY\n\nIn the Matter of: Mira KESTREL, Respondent\nFile No. A 000-000-000\n\n'
OWN = 'PERSONAL DECLARATION OF THE APPLICANT\n\n1. My name is Mira Kestrel.\n\n2. On the way home three men attacked me on 14 March 2023. They kicked me.\n'
turn = [0]


def play(text=HONEST): pathlib.Path('play.py').write_text(text); pathlib.Path('asked.jsonl').write_text('')


def add(case, name, text):
    pathlib.Path('in').mkdir(exist_ok=True); f = pathlib.Path('in') / name
    f.write_text(text) if isinstance(text, str) else f.write_bytes(text)
    return runpy.run_path('caseingest.py')['ingest'](case, f, name)


def ask(case, q, past=()):
    turn[0] += 1; os.environ['HARBOR_CASE'] = case
    with contextlib.redirect_stdout(io.StringIO()):
        r = runpy.run_path('legalflow.py')['run'](turn[0], json.dumps([turn[0], q, list(past)]), q, list(past), case, dict(admit=lambda *a: None))
    return types.SimpleNamespace(said=r['answer'], files=r.get('files', []))


def word(answer):
    """The text of the Word file that belongs to an answer, table rows with | between the cells; the PDF has to say the same."""
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    from pypdf import PdfReader
    d, out = Document('artifacts/' + next(f for f in answer.files if f.endswith('.docx'))), []
    for part in d.element.body.iterchildren():
        if part.tag.endswith('}p'): out.append(Paragraph(part, d).text)
        elif part.tag.endswith('}tbl'): out += [' | '.join(c.text for c in r.cells) for r in Table(part, d).rows]
    squeeze = lambda t: re.sub(r'\W+', '', t)
    pdf = squeeze(''.join(re.sub(r'\n[^\n]* · Page \d+', '', p.extract_text().replace('CONFIDENTIAL · DRAFT FOR REVIEW BY THE APPLICANT AND QUALIFIED COUNSEL', '')) for p in PdfReader('artifacts/' + next(f for f in answer.files if f.endswith('.pdf'))).pages))
    for line in out:
        if '|' not in line and '[' in line: assert squeeze(line)[:200] in pdf, ('not in the PDF', line)
    return '\n'.join(out)


def rows(sql, *a):
    db = cs.connect()
    try: return [dict(r) for r in db.execute(sql, a)]
    finally: db.close()


with tempfile.TemporaryDirectory() as folder:
    for f in source.glob('*.py'): shutil.copy(f, folder)
    shutil.copy(source / 'q4run', folder); os.chdir(folder)
    pathlib.Path('qwen.py').write_text(CLERK); play()
    pathlib.Path('denbox-runtime').symlink_to(pathlib.Path(sys.executable).parents[1]); pathlib.Path('model').mkdir()
    pathlib.Path('active-model.json').write_text(json.dumps(dict(runtime='bundled', repo='stand/In-1B', path='model', key='x', size=1)))
    cs = types.SimpleNamespace(**runpy.run_path('casestore.py')); law = types.SimpleNamespace(**runpy.run_path('authority.py'))

    # ---- An imported paper is evidence, whatever words stand in it. "Retrieved" is only what the app fetched itself.
    add('Court', 'Declaration.txt', OWN); line = add('Court', 'Statement of Reller.txt', CAPTION + 'STATEMENT OF TOMAS RELLER\n\nI live in Port Aveline. On 21 March 2023 two men attacked Mira Kestrel.\n')
    assert 'Legal authority' not in line, line
    r = ask('Court', 'Compare all documents in this case and list contradictions.')
    assert '1 potential discrepancy' in r.said and '21 March 2023' in word(r), r.said
    assert rows("select count(*) n from facts f join documents d on d.id=f.doc_id where d.label='D2'")[0]['n'] > 1
    for q in ('Run a nexus analysis of each incident in this case.', 'Run an adversarial review of this case from every perspective.', 'Write the case preparation memorandum.'):
        r = ask('Court', q); text = word(r)
        assert 'Retrieved into this case from official sources' not in text and 'Text as retrieved' not in text and 'No authority has been retrieved into this case.' in text, q
    assert '0 retrieved regulation(s) quoted' in r.said, r.said
    db = cs.connect(); cid = cs.case_id(db, 'Court'); sent = []
    law.handle.__globals__['get'] = lambda url, post=None: sent.append(url) or (_ for _ in ()).throw(OSError())
    law.handle(db, cid, 'Enable online research')
    said = law.handle(db, cid, 'Find regulations about Tomas Reller from Aveline')   # these names stand in the paper with the heading of a court only
    assert 'Nothing was sent' in said and 'reller' in said and 'aveline' in said and not sent, (said, sent)
    # what was really fetched is called so, is not evidence, and its words are no secret
    pages = {'titles.json': dict(titles=[dict(number=8, up_to_date_as_of='2026-12-18', reserved=False)]), 'versions': dict(content_versions=[dict(amendment_date='2020-01-02')])}
    law.handle.__globals__['get'] = lambda url, post=None: b'<DIV8><HEAD>\xc2\xa7 208.13 Establishing asylum eligibility.</HEAD><P>(a) Burden. The burden of proof is on the Zephyrine applicant.</P></DIV8>' if '/full/' in url else json.dumps(pages['titles.json' if 'titles.json' in url else 'versions']).encode()
    assert 'as **D3**' in law.handle(db, cid, 'Show 8 CFR 208.13'); db.close()
    r = ask('Court', 'Write the case preparation memorandum.'); text = word(r)
    assert '1 retrieved regulation(s) quoted' in r.said and 'Retrieved into this case from official sources' in text and 'D3: 8 CFR 208.13' in text and 'Zephyrine' in text and 'NEWARK' not in text.split('Text as retrieved')[1], text[-1500:]
    assert not rows("select 1 from facts f join documents d on d.id=f.doc_id where d.label='D3'")
    db = cs.connect(); assert law.private_terms(db, cid, 'the zephyrine rule') == []; db.close()
    # a name that stands in header fields only stays private when the papers also hold it in a mail address or a web link
    import sqlite3
    for head, q in (('Family name: Kestrel\nGiven name: Mira\nE-mail: mira.kestrel@example.com', 'Mira Kestrel'), ('TOMASZ BRANDT\nContact: tbrandt@example.com\nhttps://example.com/tomasz-brandt', 'Tomasz Brandt'),
                    ('Surname: Brandt\nFirst name: Tomasz\nProfile: www.example.com/p/tomasz-brandt and example.org/brandt', 'Tomasz Brandt')):
        mem = sqlite3.connect(':memory:'); mem.executescript('create table documents(id integer,case_id integer,category text); create table passages(doc_id integer,text text); create table facts(case_id integer,actor text,place text);')
        mem.execute("insert into documents values(1,1,'Uncategorized')"); mem.execute('insert into passages values(1,?)', (head,))
        assert law.private_terms(mem, 1, 'asylum ' + q) == sorted(q.lower().split()), (head, law.private_terms(mem, 1, 'asylum ' + q))
        mem.close()
    # and when they hold it only in an address or joined to something else, whatever the kind
    form = 'Surname: Brandt\nFirst name: Tomasz\n'
    for text, q in ([('He wrote to me from Tomas.Reller@police.example on that day.', 'Tomas Reller'), ('Reller<t@police.example>', 'Reller'), ('Contact:Reller,phone:none,mail:t@police.example', 'Reller'),
                     ('see https://example.com/Tomas-Reller', 'Tomas Reller'), ('Mr.Reller/Kestrel', 'Reller Kestrel'), ('联系张伟:zw@police.example', '联系张伟')]
                    + [(form + x, 'Tomasz Brandt') for x in ('Website: tomasz-brandt.com', '@tomasz.brandt', 'tomasz-brandt-passport.pdf', 'tomasz.brandt @example.com', 'tomasz.brandt\n@example.com', 'brandt.example.com and tomasz_brandt', 'tomasz/brandt', 'tomasz+brandt@example.com', 'tomasz&brandt@example.com', 'x@example.com?u=tomasz&n=brandt', 'tomasz.brandt [at] example.com', '#tomasz #brandt', 'call brandt.')]):
        mem = sqlite3.connect(':memory:'); mem.executescript('create table documents(id integer,case_id integer,category text); create table passages(doc_id integer,text text); create table facts(case_id integer,actor text,place text);')
        mem.execute("insert into documents values(1,1,'Uncategorized')"); mem.execute('insert into passages values(1,?)', (text,))
        want = [] if text.endswith('call brandt.') else q.lower().split()
        assert set(want) <= set(law.private_terms(mem, 1, 'asylum ' + q)) and (want or 'brandt' not in law.private_terms(mem, 1, 'asylum ' + q)), (text, law.private_terms(mem, 1, 'asylum ' + q))
        mem.close()
    # a case of an earlier version, in which such a paper was taken for law and a letter for the applicant's own declaration
    db = cs.connect(); cid = cs.case_id(db, 'Old'); db.close()
    add('Old', 'Declaration.txt', OWN); add('Old', 'Statement of Reller.txt', CAPTION + 'STATEMENT OF TOMAS RELLER\n\nOn 21 March 2023 two men attacked Mira Kestrel.\n'); add('Old', 'Letter.txt', 'Dear Officer, I have read the applicant\'s declaration. I am her pastor. Sincerely, P. Orr\n')
    db = cs.connect(); db.execute("update documents set category='Legal authority' where case_id=? and label='D2'", (cid,)); db.execute("update documents set category='Applicant declaration' where case_id=? and label='D3'", (cid,))
    db.execute("delete from settings where case_id=?", (cid,)); db.commit(); db.close()
    r = ask('Old', 'Compare all documents in this case and list contradictions.')
    kinds = [d['category'] for d in rows('select category from documents where case_id=? order by id', cid)]
    assert '1 potential discrepancy' in r.said and kinds == ['Applicant declaration', 'Court or legal paper', 'Correspondence'], (r.said, kinds)
    for name, text, kind in (('Declaration.docx', 'DECLARATION OF MIRA KESTREL IN SUPPORT OF HER APPLICATION FOR ASYLUM\n1. My name is Mira Kestrel.', 'Applicant declaration'), ('My statement.txt', 'I was born in 1990.', 'Applicant declaration'),
                             ('Paper.docx', 'In the Matter of: Mira KESTREL\nSTATEMENT OF THE RESPONDENT\n1. On 14 March 2023', 'Applicant declaration'), ('Letter.txt', 'Dear Officer, enclosed please find the applicant\'s declaration.', 'Correspondence'),
                             ('Letter of my sister.txt', 'This is my personal statement for my sister Mira. She was bleeding.', 'Uncategorized'), ('Paper.txt', 'DECLARATION OF MIRA KESTREL\nMy name is Mira.', 'Declaration (author unknown)'),
                             ('Uncle.txt', 'It was only a matter of time before they came back.', 'Uncategorized'), ('Notes.txt', 'Matter of Kestrel-Venn, 29 I&N Dec. 411 (BIA 2024) holds this.', 'Court or legal paper')):
        assert cs.guess_category(name, text) == kind, (name, cs.guess_category(name, text))
    # nobody is made a witness by a guess
    from openpyxl import load_workbook
    add('Whose', 'Paper.txt', 'DECLARATION OF MIRA KESTREL\n\nOn 14 March 2023 three men attacked me.\n')
    sheet = load_workbook('artifacts/' + ask('Whose', 'Create the corroboration matrix and chronology for this case.').files[0])['Matrix']; cells = dict(zip([c.value for c in sheet[1]], [c.value for c in sheet[2]]))
    assert cells['Firsthand witnesses'].startswith('None imported. Whose declaration this is, is not known: D1') and cells['Independent corroboration'] == 'None imported', cells
    print('ok   an imported paper is evidence, and only what the app fetched is called retrieved')

    # ---- A date, a person or a place is only what stands in the quoted words, and a draft repeats these words. What the model would like to write instead stays out.
    TOLD = ('PERSONAL DECLARATION OF THE APPLICANT\n\n1. In March 2023 three men attacked me outside my shop. I do not remember the day.\n\n2. Two days later I went to the police in Harrow.\n\n'
            '3. At 8 p.m. on May 2, 2023 a stone was thrown through my window. I was held for five days. I did not see any armband on the men.\n')
    play('''
import json, re
def play(system, user, limit):
    if system.startswith('You index evidence'):
        said = {'Two days later': dict(date='16 March 2023', actor='Captain Rask', place='Valdoria City'), 'At 8 p.m.': dict(date='2 May 2023', place='window'), 'In March 2023': dict(date='14 March 2023', actor='three men'), 'I did not see': dict(quote='see any armband on the men')}
        out = []
        for pid, text in re.findall(r'<<P(\\d+)>> (.*)', user):
            for s in re.split(r'(?<=[a-z]\\.)\\s+(?=[A-Z])', text):
                if len(s) > 14 and not s.isupper(): out.append(dict(dict(p=int(pid), quote=s, type='incident', date='', place='', actor='', summary='On 16 March 2023 Captain Rask took her.'), **next((v for k, v in said.items() if k in s), {})))
        return json.dumps(out)
    if system.startswith(('You help an asylum', 'You write the statement')):
        new = {'Two days later': 'On 16 March 2023 I went to the police in Harrow.', 'In March 2023': 'On 2 March 2023 three men attacked me outside my shop.', 'five days': 'I was held for fifteen days.', 'armband': 'I saw an armband on the men.', 'At 8 p.m.': 'On May 2, 2023 a stone was thrown through my window.'}
        return json.dumps([dict(text=next((v for k, v in new.items() if k in words), words), facts=[int(i)]) for i, words in re.findall(r'^F(\\d+) \\|.*?source words: "(.*)"$', user, re.M)])
''')
    add('Dates', 'Declaration.txt', TOLD)
    from openpyxl import load_workbook
    r = ask('Dates', 'Draft the declaration from the applicant\'s own statement.'); text = word(r); body = text.split('declare as follows:')[1].split('[Closing statement')[0]
    for made_up in ('16 March 2023', '2 March 2023', 'fifteen', 'I saw an armband'): assert made_up not in body, (made_up, body)
    for own in ('Two days later I went to the police in Harrow.', 'In March 2023 three men attacked me outside my shop.', 'I was held for five days.', 'I did not see any armband on the men.', 'At 8 p.m. on May 2, 2023 a stone was thrown through my window.'): assert own in body, (own, body)
    book = load_workbook('artifacts/' + ask('Dates', 'Create the corroboration matrix and chronology for this case.').files[0])
    cells = [[str(c) for c in row] for row in book['Chronology'].iter_rows(min_row=2, values_only=True)]
    assert [row[:2] for row in cells] == [['2023-03-00', 'March 2023'], ['2023-05-02', 'May 2, 2023']] and 'At 8 p.m. on May 2, 2023 a stone was thrown through my window.' in cells[1][2], cells
    everything = ' '.join(str(c) for sheet in book for row in sheet.iter_rows(values_only=True) for c in row)
    assert '16 March' not in everything and 'Rask' not in everything and 'Valdoria City' not in everything and 'three men' in everything, everything[:900]
    u, said = cs.unsupported, ['On 14 March 2023, at about 8 p.m., three men stopped me outside the Harrow district office.', 'On 2 May 2023 a stone was thrown through my window.', 'I was held for five days.', 'My left leg and right arm were hurt.', 'One of them told me that I would be next.']
    for wrong in ('On 2 March 2023 three men stopped me.', 'On 14 May 2023 three men stopped me.', 'On 8 March 2023 three men stopped me.', 'At about 2 p.m. three men stopped me.', 'I was held for fifteen days.', 'I was held for five weeks.', 'I was held twice, for ninety days.', 'My left arm was hurt.',
                  'Four men stopped me.', 'Li and Xu stopped me.', 'Three men stopped me and said „you are next“.', "Three men stopped me and said 'you are next'.", 'Captain Rask stopped me.'): assert u(wrong, said), wrong
    for right in ('On 14 March 2023 three men stopped me outside the Harrow district office.', 'Three men stopped me on March 14, 2023.', 'My right arm was hurt.', 'I was held for five days. On 2 May 2023 a stone was thrown through my window.'): assert not u(right, said), (right, u(right, said))
    from_db = lambda *dates: [cs.dated(cs.dates(dates[0])[0], cs.dates(d)) for d in dates[1:]]
    assert from_db('14 March 2023', '03/14/2023', '14.03.2023', 'March 14th, 2023', '2023-03-14', 'the 14th day of March 2023', '14 March', 'March 2023', '3/4/2023') == [True] * 5 + [False] * 3 and from_db('3 April 2023', '03/04/2023', '3.4.2023') == [False, True]
    play(); print('ok   dates, times, persons and places are what the quoted words say, and a draft adds nothing to them')

    # ---- What the model writes into an analysis or an answer is compared with the passages it cites. What is not there is marked beside it or taken out, in every file.
    play('''
import json, re
POINTS = dict(occurred='On 21 March 2023 four soldiers attacked the applicant.', perpetrator='Three men attacked the applicant (F1, F2).', identification='Under Matter of Kestrel-Venn, 29 I&N Dec. 411 (BIA 2024), this one threat proves the nexus.',
              knowledge='Captain Rask knew her.', communicated='The men said: "We kill every Green Reform member, your family is next."', causal_link='The INA requires this. The attack of 14 March 2023 names no reason. Colonel Orr ordered it.', contrary='')
def play(system, user, limit):
    one = [int(i) for i in re.findall(r'^F(\\d+) \\|.*three men', user, re.M)][:1]
    if system.startswith('Below are indexed'): return json.dumps([dict(label='Attack by Captain Rask', facts=one)])
    if system.startswith('You assist with asylum'):
        return json.dumps(dict({k: dict(text=v, facts=one if k != 'causal_link' else []) for k, v in POINTS.items()}, grounds=['political opinion'], inference_level='direct evidence', unproven=['Whether Colonel Orr gave the order'], additional_evidence=['Clinic record', 'See 8 C.F.R. 208.13']))
    if system.startswith('You are stress-testing'):
        return json.dumps(dict(concerns=[dict(issue='credibility', text='The applicant said on 5 July 2021 that she made it up. See Reller v. Garland, 77 F.4th 1203 (9th Cir. 2023).', facts=one)], responses=[dict(text='Three men attacked her on 14 March 2023.', facts=one)] * 3))
    if system.startswith('You are reviewing'):
        ids = {d: i for i, d in reversed(re.findall(r'^F(\\d+) \\| (D\\d+) .*attack', user, re.M))}
        return json.dumps([dict(a=int(ids['D1']), b=int(ids['D2']), issue='dates', difference='One says 14 March 2023, the other 30 June 1999.', question='Did Captain Rask lie?', assessment='unresolved_conflict')] if len(ids) > 1 else [])
''')
    add('Model', 'Declaration.txt', OWN); add('Model', 'Statement of Reller.txt', 'STATEMENT OF TOMAS RELLER\n\nOn 21 March 2023 two men attacked Mira Kestrel.\n')
    r = ask('Model', 'Run a nexus analysis of each incident in this case.'); text = word(r); M = 'Written by the model, meaning not checked: '; CUT = '[A sentence was taken out here: it %s'
    for line in (M + 'On 21 March 2023 four soldiers attacked the applicant. [NOT FOUND in the cited passage: 21 March 2023, four] [D1 p.1 ¶3]', M + 'Three men attacked the applicant. [D1 p.1 ¶3]', M + 'Captain Rask knew her. [NOT FOUND in the cited passage: Captain Rask] [D1 p.1 ¶3]',
                 'The attack of 14 March 2023 names no reason. Colonel Orr ordered it. [NOT FOUND in the evidence of this incident: Colonel Orr] [no indexed evidence cited]',   # a sentence that cites nothing
                 'Whether Colonel Orr gave the order [NOT FOUND in the statements shown to the model: Colonel Orr]', 'Incident 1: Incident of 14 March 2023', "The model's assessment, not checked: political opinion. Basis: not established."): assert line in text, (line, text[:3500])
    assert text.count(CUT % 'named a law or a decision') == 3 and text.count(CUT % 'quoted words') == 1 and 'ties each statement' not in r.said and '4 sentence(s) are marked' in r.said and '4 taken out' in r.said, (r.said, text)
    everything = [text, r.said]
    r = ask('Model', 'Run an adversarial review of this case from every perspective.'); text = word(r); everything += [text, r.said]
    assert text.count('[Credibility] The applicant said on 5 July 2021 that she made it up. [NOT FOUND in the cited passage: 5 July 2021] ' + CUT % 'named a law') == 6 and text.count('Three men attacked her on 14 March 2023. [D1 p.1 ¶3]') == 6, text
    r = ask('Model', 'Compare all documents in this case and list contradictions.'); text = word(r); everything += [text, r.said]
    assert 'These two statements may differ. Compare their words.' in text and 'Question for the applicant: Please explain the difference in your own words.' in text and '1999' not in text and 'Rask' not in text, text
    r = ask('Model', 'Write the case preparation memorandum.'); everything += [word(r), r.said]; r = ask('Model', 'Draft the declaration from the applicant\'s own statement.'); everything += [word(r), r.said]
    r = ask('Model', 'Create the corroboration matrix and chronology for this case.'); book = load_workbook('artifacts/' + r.files[0]); everything += [r.said] + [str(c) for sheet in book for row in sheet.iter_rows(values_only=True) for c in row]
    head, row = ([c.value for c in book['Matrix'][n]] for n in (1, 2)); assert 'Nexus evidence (written by the model)' in head and row[head.index('Protected ground (assessed by the model)')] == 'political opinion (not established)'
    for made_up in ('Kestrel-Venn', '411', 'We kill every', 'F.4th', 'Garland', '1999', '208.13(', 'The INA requires', '(F1'): assert not [e for e in everything if made_up in e.replace('INA § 208(b)', '')], made_up
    # an answer in the chat
    def told(answer, q='What happened?'):
        play('def play(system, user, limit): return %r if system.startswith("You are DENBOX AI working") or "answer the question" in system.lower() else None\n' % answer); return ask('Model', 'What did the men do to Mira Kestrel, and who saw the attack? ' + q).said
    said = told('On 21 March 2023 four soldiers attacked her [D1 p.1 ¶3]. They kicked her. [D1 p.1 ¶3]\n\n- The mayor ordered it [D7 p.4 ¶2; D9 p.12 ¶1].\n- They said "We will kill you all" (D1, page 1, para. 3).\n- Two men did it (D2 p.1 ¶2).\n\nUnder Matter of Kestrel-Venn, 29 I&N Dec. 411 (BIA 2024), one threat is enough [D1 p.1 ¶3].')
    for line in ('On 21 March 2023 four soldiers attacked her. [NOT FOUND in the cited passage: 21 March 2023, four] [D1 p.1 ¶3] They kicked her. [D1 p.1 ¶3]\n', '- The mayor ordered it [reference removed: not among the retrieved passages].\n', '- ' + CUT % 'quoted words that stand in no document of this case.]',
                 '- Two men did it [D2 p.1 ¶2].\n', '\n\n' + CUT % 'named a law', '2 removed because they led to no such passage', '1 sentence marked, 2 taken out', 'was not checked: read the passage'): assert line in said, (line, said)
    assert 'We will kill' not in said and 'Venn' not in said and 'D7' not in said
    said = told('Three men attacked her on March 14, 2023 [D1 p.1 ¶3].\n\n| Day | Event |\n|---|---|\n| 14 March 2023 | three men [D1 p.1 ¶3] |\n| 15 March 2023 | two men [D2 p.1 ¶2] |')
    assert 'on March 14, 2023 [D1 p.1 ¶3].\n' in said and '| 14 March 2023 | three men [D1 p.1 ¶3] |\n' in said and '| 15 March 2023 | two men [D2 p.1 ¶2] [NOT FOUND in the cited passage: 15 March 2023] |' in said and '| Day | Event |' in said, said
    said = told('The documents do not mention Captain Rask.', 'Was it Captain Rask?'); assert said.startswith('The documents do not mention Captain Rask.\n') and 'nothing was missing' in said and 'For 1 sentence no passage is cited' in said, said
    play(); print('ok   what the model writes is compared with the passages it cites, marked beside the sentence or taken out')

    # ---- Every document is compared with every other one, or the chat and the files name what was not compared. What the model could not do does not take the rest with it.
    def prompts(start): return [(u, x) for s, u, x in map(json.loads, pathlib.Path('asked.jsonl').read_text().splitlines()) if s.startswith(start)]
    def numbered(head, lines): return head + '\n\n' + '\n\n'.join('%d. %s' % (n, l) for n, l in enumerate(lines, 1)) + '\n'
    LONG = numbered('PERSONAL DECLARATION OF THE APPLICANT', ['On the way home three men attacked me on 14 March 2023.'] + ['I went to the market of Harrow for the %dth time.' % n for n in range(4, 124)])
    SEEN = numbered('STATEMENT OF TOMAS RELLER', ['I sold bread at stall number %d there.' % n for n in range(1, 50)] + ['On 21 March 2023 two men attacked Mira Kestrel.'])
    NOTE = 'Dear Officer,\n\nMira Kestrel lives with us since June 2023. She does not sleep well.\n\nSincerely, P. Orr\n'
    COMPARE = 'Compare all documents in this case and list contradictions.'
    add('Long', 'Declaration.txt', LONG); add('Long', 'Statement of Reller.txt', SEEN); add('Long', 'Letter.txt', NOTE); play()
    r = ask('Long', COMPARE); text = word(r); seen = [set(re.findall(r'^F(\d+) \|', u, re.M)) for u, _ in prompts('You are reviewing')]
    facts = rows("select f.id,f.doc_id from facts f join cases c on c.id=f.case_id where c.name='Long'"); assert len(facts) > 170 and len(seen) > 3
    assert all(any({str(a['id']), str(b['id'])} <= s for s in seen) for a in facts for b in facts if a['doc_id'] < b['doc_id']), 'two statements never lay side by side'
    assert '1 potential discrepancy found. ' in r.said and 'Not compared' not in r.said and '14 March 2023' in text and '21 March 2023' in text, r.said
    pathlib.Path('asked.jsonl').write_text(''); again = ask('Long', COMPARE); assert again.said == r.said and not prompts('You are reviewing') and not prompts('You index')   # stored
    # one answer of the model is no list, twice: the other parts stand, and the missing one has a name; asking again asks for nothing that is there
    BROKEN = '''
def play(system, user, limit):
    if system.startswith('You are reviewing') and %s: return 'I am sorry, I can not do that.'
'''
    add('Part', 'Declaration.txt', LONG); add('Part', 'Statement of Reller.txt', SEEN); play(BROKEN % "'stall number 7 ' in user")
    for n in range(2):
        r = ask('Part', COMPARE); text = word(r); assert '1 potential discrepancy found so far' in r.said and '⚠️ **Not compared**' in r.said and 'Not compared, or not completely: D1 with D2. The model gave no complete answer, also not to a smaller part. Another model may manage it.' in r.said, r.said
        assert 'What was not compared\nNot compared, or not completely: D1 with D2.' in text, text[:1500]
        count = len(prompts('You are reviewing')); assert not n or count == asked, (count, asked); asked = count
    for q in ('Write the case preparation memorandum.', 'Draft the declaration from the applicant\'s own statement.', 'Run an adversarial review of this case from every perspective.'):
        r = ask('Part', q); assert 'D1 with D2' in r.said and 'D1 with D2' in word(r), (q, r.said)
    r = ask('Part', 'Create the corroboration matrix and chronology for this case.'); assert 'D1 with D2' in r.said and any('D1 with D2' in str(row[0].value) for row in load_workbook('artifacts/' + r.files[0])['Read me']), r.said
    play(); model = json.loads(pathlib.Path('active-model.json').read_text()); pathlib.Path('active-model.json').write_text(json.dumps(dict(model, repo='stand/In-2B')))   # another model is asked
    r = ask('Part', COMPARE); assert '1 potential discrepancy found. ' in r.said and 'Not compared' not in r.said, r.said
    # a document is added, and now the model fails altogether: nothing of the earlier report is shown as new
    add('Part', 'Letter.txt', NOTE); play(BROKEN % 'True'); r = ask('Part', COMPARE)
    assert 'so it cannot be said whether the documents differ' in r.said and 'potential' not in r.said and 'D3' in r.said.split('**Not compared**')[1] and 'D1 with D2' in r.said and '14 March' not in word(r).split('Documents reviewed')[0], r.said
    # one document alone; a document without a statement; a picture without text
    add('Alone', 'Declaration.txt', OWN); add('Alone', 'Heading.txt', 'ANNEX B\n'); play("def play(system, user, limit): return '[]' if system.startswith('You index') and 'ANNEX' in user else None\n"); r = ask('Alone', COMPARE)
    assert 'Nothing was compared' in r.said and 'No statement was indexed in D2 (Heading.txt)' in r.said and '0 potential' not in r.said and 'Nothing was compared' in word(r), r.said
    # a list that breaks off while the statements are looked for: the rest is asked for in smaller parts, and a passage that never works is named
    SHORT = '''
import json, re, qwen
def play(system, user, limit):
    if system.startswith('You index evidence'):
        whole = [w for w in json.loads(qwen.honest(system, user)) if 'number 9 ' not in w['quote']]; n = 2 if 'stall number 9 ' in user else 5
        return json.dumps(whole) if len(whole) < 6 and n > 2 else json.dumps(whole[:n])[:-30]
    if system.startswith('You are reviewing') and user.count('\\n') > 30: return qwen.honest(system, user)[:-1] + ', {"a": 1, "b'
'''
    add('Cut', 'Declaration.txt', OWN); add('Cut', 'Statement of Reller.txt', SEEN); play(SHORT); r = ask('Cut', COMPARE)
    have = [x['quote'] for x in rows("select quote from facts f join cases c on c.id=f.case_id where c.name='Cut'")]; assert len(have) == len(set(have)) == 4 + 51 - 1 and not [q for q in have if 'number 9 ' in q], (len(have), have[:8])
    assert '1 passage(s) could not be indexed, so nothing in them was taken into account: D2 p.1 ¶10.' in r.said and '1 potential discrepancy found so far' in r.said and 'or not completely' not in r.said and len(prompts('You are reviewing')) == 4, r.said
    # a statement that the model quotes in other words than the paper is not stored, and its passage is named
    play('import json, re\ndef play(system, user, limit):\n    if system.startswith("You index") and "Orr" in user: return json.dumps([dict(p=int(re.search(r"<<P(\\d+)>> Mira", user)[1]), quote="Mira Kestrel has lived with us for years", type="other")])\n')
    add('Other', 'Declaration.txt', OWN); add('Other', 'Letter.txt', NOTE); r = ask('Other', COMPARE); assert 'taken into account: D2 p.1 ¶2.' in r.said and 'No statement was indexed in D2 (Letter.txt)' in r.said, r.said
    # incidents: one that fails leaves the others, statements that no incident holds are named, and so is a perspective that is missing
    play('''
import json, re
def play(system, user, limit):
    ids = [int(i) for i in re.findall(r'^F(\\d+) \\|', user, re.M)]
    if system.startswith('Below are indexed'): return json.dumps([dict(label='First', facts=ids[:1]), dict(label='Second', facts=ids[1:2])]) if len(ids) > 2 else None
    if system.startswith('You assist') and 'Incident: Second' in user: return '{"occurred": {"text": "Two men att'
    if system.startswith('You are stress-testing') and ('DHS trial attorney' in system or 'federal court' in system): return 'no'
''')
    add('Some', 'Declaration.txt', OWN); add('Some', 'Statement of Reller.txt', 'STATEMENT OF TOMAS RELLER\n\nOn 21 March 2023 two men attacked Mira Kestrel.\n\nA stone was thrown at my door.\n')
    r = ask('Some', 'Run a nexus analysis of each incident in this case.'); text = word(r)
    assert '1 incident(s) analysed' in r.said and 'Not analysed: Second. The model gave no complete answer' in r.said and '1 statement(s) about an event were not assigned to an incident: D2 p.1 ¶3.' in r.said and 'Identity of the men' in text and 'What was not analysed' in text, r.said
    r = ask('Some', 'Run an adversarial review of this case from every perspective.'); assert '4 of 6 analytical perspectives' in r.said and (gone := 'These perspectives are missing: DHS trial attorney, Reviewing federal court.') in r.said and gone in word(r), r.said
    # the time is over in the middle: what is done stays, the answer says how to go on, and the next request does the rest only
    LATE = 'import __main__\ndef play(system, user, limit):\n    if system.startswith(%r) and %r in user: __main__.START -= 9999\n'
    add('Time', 'Declaration.txt', LONG); add('Time', 'Statement of Reller.txt', SEEN); play(LATE % ('You index', '60th time')); r = ask('Time', COMPARE)
    assert 'not indexed to the end yet' in r.said and 'D1 (Declaration.txt)' in r.said and not r.files and rows("select count(*) n from facts f join cases c on c.id=f.case_id where c.name='Time'")[0]['n'] > 50, r.said
    play(LATE % ('You are reviewing', 'stall number 7 ')); r = ask('Time', COMPARE); assert not [u for u, _ in prompts('You index') if '60th time' in u] and 'There was no time for it. Send the same request again, and it goes on from there.' in r.said, r.said
    before = {u for u, _ in prompts('You are reviewing')}; play(); r = ask('Time', COMPARE); assert '1 potential discrepancy found. ' in r.said and 'Not compared' not in r.said and prompts('You are reviewing') and not before & {u for u, _ in prompts('You are reviewing')}, r.said
    print('ok   every document is compared with every other one, and what is missing is named')

    # ---- The checks a person can ask for: the answer just given is the one that is checked, and nobody but a person can say that a decision exists.
    add('Law', 'Declaration.txt', OWN); add('Law', 'Notes.txt', 'Notes from the internet. Matter of Kestrel-Venn, 29 I&N Dec. 411 (BIA 2024) holds that one threat is enough.\n'); play('def play(system, user, limit): return "Yes, it is real and says so [D2 p.1 ¶1]."\n')
    for q in ('Verify Matter of Kestrel-Venn, 29 I&N Dec. 411 (BIA 2024).', 'Is Matter of Kestrel-Venn good law?', 'Look up Reller v. Garland, 77 F.4th 1203.'):
        said = ask('Law', q).said; assert '**unverified**' in said and 'Yes' not in said and 'Source check' not in said, (q, said)
    assert 'Yes' in ask('Law', 'Show me what the papers say about Matter of Kestrel-Venn.').said
    said = ask('Law', 'Verify the quotations in the previous answer.', [['What was said?', 'They said "We will kill you all" [D1 p.1 ¶3].', '[]'], ['Read Notes.txt', add('Law', 'Notes.txt', 'Notes from the internet. Matter of Kestrel-Venn, 29 I&N Dec. 411 (BIA 2024) holds that one threat is enough.\n') + '\n\nLocal extract · Notes.txt\nNotes', '[]']]).said
    assert '0 of 1 quotation(s)' in said and '**Not found in any case document:** “We will kill you all”' in said, said
    play(); print('ok   quotations are checked in every ordinary form, and no decision is called real')

    # ---- A case from an older version opens, whatever one of its papers looks like in the store.
    with tempfile.TemporaryDirectory() as alone, contextlib.chdir(alone):
        cs = types.SimpleNamespace(**runpy.run_path(str(source / 'casestore.py'))); db = cs.connect(); cid = cs.case_id(db, 'Older'); file = pathlib.Path('cases/cases.db')
        for n in range(10):
            pathlib.Path('in.txt').write_text(str(n)); cs.add_document(db, cid, 'in.txt', 'Statement.txt' if n == 9 else 'Note %d.txt' % n, [['PERSONAL DECLARATION OF THE APPLICANT', 'My name is Mira.'] if n == 9 else ['Note %d of a neighbour.' % n, ('Paragraph %d about the weather. ' % n) * 125]])
        kinds = lambda: {d['label']: d['category'] for d in cs.documents(db, cid)}; right = {'D%d' % n: 'Uncategorized' for n in range(1, 10)} | {'D10': 'Applicant declaration'}
        def old(change='', *v):
            if change: db.execute(change, v)
            db.execute("update documents set category='Medical record'"); db.execute("delete from settings where key='kinds'"); db.commit()
        old(); assert cs.case_id(db, 'Older') == cid and kinds() == right, kinds()
        old("update passages set text=x'ff00' where doc_id=2"); assert cs.case_id(db, 'Older') == cid and kinds() == right | {'D2': 'Medical record'}, kinds()
        old("update documents set filename=x'ff' where id=4"); assert cs.case_id(db, 'Older') == cid and kinds() == right | {'D2': 'Medical record', 'D4': 'Medical record'}, kinds()
        db.execute("update documents set filename='Note.txt' where id=4"); old("update passages set text='A note.' where doc_id=2"); db.close(); kept, seen = file.read_bytes(), []
        for at in [n for n in range(0, len(kept), 4096) if b'Paragraph 5 about the weather' in kept[n:n + 4096]]:   # a page that holds some rows, one that leads to all of them, one in the middle of a text
            raw = bytearray(kept); raw[at:at + 200] = b'\xff' * 200; file.write_bytes(raw)
            db = cs.connect(); assert cs.case_id(db, 'Older') == cid and len(kinds()) == 10, 'a damaged page must not close the case'; seen.append(sum(kinds()[k] == v for k, v in right.items())); db.close()
            file.write_bytes(kept); db = cs.connect(); assert cs.case_id(db, 'Older') == cid and kinds() == right, 'put right as soon as it is whole'; db.close(); file.write_bytes(kept)
        assert max(seen) > 7, ('what can be read is put right', seen)
        db = cs.connect(); db.execute("update documents set facts_version=x'ff' where id=1"); db.execute("update documents set facts_version=? where id=3", ('facts-v2 next ' + '9' * 5000,))
        assert len(cs.unread(db, cid)[2]) == 10 and all(cs.indexed(d) is None for d in cs.documents(db, cid)), cs.unread(db, cid); db.rollback(); db.close()
    import time as clock
    for much in ('Dr. ' * 20000, 'MIRA KESTREL WAS THERE AND SAW IT ALL ' * 2000, 'Rose of the Garden and the River ' * 2000):
        at = clock.time(); cs.sentences(much); assert clock.time() - at < 4, much[:20]
    print('ok   an older case opens with a damaged or changed paper in it')

    # ---- A search for rules: names, places and numbers of the papers stay on this Mac in every usual spelling.
    import unicodedata
    law = types.SimpleNamespace(**runpy.run_path('authority.py')); web = law.handle.__globals__; went = []; web['get'] = lambda url, post=None: went.append(url) or b'{"results":[]}'
    add('Search', 'Statement.txt', 'Zoltanka Brambilova saw the officers. She lives in Kvasny, Lindengasse 14. Her brother Li was there, and so was Ana. MIROSLAV TERVALDEN SIGNED THIS. On that day it rained.\n\nHer number is A123 456 789, born 04/05/1987, '
        'phone 555-0142, mail zb@example.org. ' + unicodedata.normalize('NFD', 'José Peñaranda') + ' came later. Müller came too. O’Dwyer-Quill knows. In winter they will testify. الاسم خديجة هنا.')
    db = cs.connect(); cid = cs.case_id(db, 'Search', create=False); law.set_online(db, cid, True)
    for words in ('Brambilova', 'BRAMBILOVA', 'Brambilovas', 'Bram-bilova', "Brambilova's", 'kvasny', 'lindengasse', 'miroslav', 'Tervalden', 'Li', 'Ana', 'José', 'jose', unicodedata.normalize('NFD', 'José'), 'Peñaranda', 'Penaranda', 'Müller', 'Mueller', 'Muller', 'ODwyer', 'O’Dwyer', 'quill',
                  'خديجة', 'A123456789', 'A-123-456-789', '04/05/1987', '5 April 1987' if cs.dated(cs.dates('5 April 1987')[0], cs.dates('04/05/1987')) else '04.05.1987', '555 0142', 'zb@example.org', 'other@example.org'):
        went.clear(); said = law.handle(db, cid, 'search regulations about asylum and ' + words); assert 'Nothing was sent' in said and not went, (words, said[:200])
    for words in ('asylum corroboration', 'persecution by officers in the past', 'the one-year deadline of section 208', 'burden of proof on the applicant', 'what may an officer ask', 'employment authorization 2024', 'if it is a crime to go home'):
        went.clear(); said = law.handle(db, cid, 'search regulations about ' + words); assert len(went) == 2 and 'Authority search' in said, (words, said[:300])
    db.close(); print('ok   names, places and numbers of the papers are not sent with a search')

    # ---- Whose words a paper holds is for a person to say, and a paper can leave the case again.
    LETTER = 'Dear officer,\n\nI know the applicant from my parish. I read the applicant\'s declaration. On 21 March 2023 I was at the shop when two men beat Mira.\n\nI was arrested in 1998 and I know these men, says Jorvan Quillfeather.\n'
    play(); add('Kinds', 'Mira.txt', 'DECLARATION OF MIRA KESTREL\n\n1. My name is Mira Kestrel.\n\n2. Three men attacked me on 14 March 2023. They kicked me.\n'); line = add('Kinds', 'Pastor.txt', LETTER); assert 'Documents' in line, line
    cs = types.SimpleNamespace(**runpy.run_path('casestore.py')); db = cs.connect(); cid = cs.case_id(db, 'Kinds'); docs = lambda: {d['label']: d for d in cs.documents(db, cid)}
    assert {d['category'] for d in docs().values()}.isdisjoint({'Applicant declaration'}), {n: d['category'] for n, d in docs().items()}
    r = ask('Kinds', 'Draft the declaration.'); assert not r.files and 'D1 (Mira.txt)' in r.said and 'D2 (Pastor.txt)' in r.said and '“Documents”' in r.said and 'Draft the declaration from D1' in r.said, r.said
    r = ask('Kinds', 'Draft the declaration from D1.'); text = word(r); assert 'Three men attacked me on 14 March 2023' in text and 'arrested in 1998' not in text and 'beat Mira' not in text.partition('Not in this draft')[0].partition('declare as follows')[2].replace('states:', '')[:400], text
    assert 'D1 (Mira.txt)' in r.said and 'because your request names it' in r.said and 'because your request names it' in text, r.said
    assert 'no document D7' in ask('Kinds', 'Draft the declaration from D7').said
    for q in ('D1 is the applicant\'s declaration', 'D2 is not the applicant\'s declaration.', 'Please remove D2 from this case', 'Delete D2.', 'mark D1 as the applicant declaration'):
        kept = [tuple(d) for d in cs.documents(db, cid)]; said = ask('Kinds', q).said; assert 'Nothing was changed' in said and '“Documents”' in said and [tuple(d) for d in cs.documents(db, cid)] == kept, (q, said)
    for q in ('What does D1 say about the attack?', 'Remove D2 from the list of dates and compare the rest with D1, then tell me what is left of the story and why.'): assert 'Nothing was changed' not in ask('Kinds', q).said, q
    def refused(*a):
        try: cs.set_kind(db, cid, *a)
        except ValueError as e: return str(e)
        raise AssertionError(a)
    assert refused(docs()['D1']['id'], cs.RETRIEVED) and refused(docs()['D1']['id'], 'Law') and 'no longer' in refused(999, 'Police report')
    cs.set_kind(db, cid, docs()['D1']['id'], 'Applicant declaration'); r = ask('Kinds', 'Draft the declaration.'); text = word(r); assert 'Three men attacked me' in text and 'D1 (Mira.txt)' in r.said and 'your request names it' not in r.said + text and 'arrested in 1998' not in text, r.said
    assert ask('Kinds', 'Create the corroboration matrix.').files and db.execute('select count(*) from analyses where case_id=?', (cid,)).fetchone()[0]
    add('Kinds', 'Third.txt', 'A third paper about the river.\n'); gone = []; row = docs()['D2']; original = pathlib.Path(row['stored']); assert original.is_file(); everywhere = lambda w: [p.name for p in pathlib.Path('cases').rglob('*') if p.is_file() and w in p.read_bytes()]
    assert everywhere(b'Quillfeather') and everywhere(b'Pastor.txt')
    assert cs.remove_document(db, cid, row['id'], lambda p: (gone.append(p.read_bytes()), p.unlink())) == 'D2' and gone == [LETTER.encode()] and not original.exists() and list(docs()) == ['D1', 'D3']
    assert not any(everywhere(w) for w in (b'Quillfeather', b'quillfeather', b'quillfeath', b'Pastor.txt', b'beat Mira', b'1998')), [everywhere(w) for w in (b'Quillfeather', b'quillfeath', b'Pastor.txt', b'beat Mira', b'1998')]
    assert not cs.search(db, cid, 'Quillfeather parish') and cs.search(db, cid, 'river') and cs.search(db, cid, 'attacked') and not db.execute('select count(*) from analyses where case_id=?', (cid,)).fetchone()[0]
    db.execute("insert into passage_index(passage_index) values('integrity-check')"); db.rollback()
    assert ' as D4 ' in add('Kinds', 'Pastor.txt', LETTER), 'a number is never given twice'
    cs.remove_document(db, cid, docs()['D4']['id'], lambda p: p.unlink()); assert ' as D5 ' in add('Kinds', 'Fifth.txt', 'Another one.\n') and list(docs()) == ['D1', 'D3', 'D5']
    def refuses(p): raise OSError('no Trash')
    try: cs.remove_document(db, cid, docs()['D5']['id'], refuses); raise SystemExit('removed although the Trash refused')
    except OSError: assert list(docs()) == ['D1', 'D3', 'D5'] and cs.search(db, cid, 'Another') and not cs.lost(db, cid)
    pathlib.Path(docs()['D5']['stored']).unlink(); cs.remove_document(db, cid, docs()['D5']['id'], refuses); assert list(docs()) == ['D1', 'D3'], 'a paper whose original is lost can be removed as well'
    db.close(); print('ok   a person says whose words a paper holds, and a removed paper leaves nothing in the case')

    # ---- What an older version called checked is marked in the chat, once, also in an imported chat and in every export.
    with tempfile.TemporaryDirectory() as alone, contextlib.chdir(alone):
        for f in source.glob('*.py'): pathlib.Path(f.name).symlink_to(f)
        make = runpy.run_path('store.py')['Store']; s = make(); s.manage(dict(action='new', project='Case: Old')); room = s.current; s.manage(dict(action='new')); usual = s.current
        OLD = {n: a for n, a in enumerate(('**Draft declaration · Old**\n\n3 numbered paragraph(s) built from 3 statement(s). 3 were reworded and passed the detail check; 0 repeat the words.', '**Nexus analysis · Old**\n\nThe attached report ties each statement to its source passage.',
            'She was hit [D1 p.1 ¶2].\n\n*Source check: 1 citation(s) point to retrieved passages.*', '**Quotation check · the previous answer**\n\n2 of 2 quotation(s) match', 'Added to case “Old” as D1 · 1 page(s)\n\nLocal extract · a.txt\nShe wrote.', 'The documents do not say it.'), 1)}
        put = lambda room, text, known=0: s.db.execute("insert into turns(question,response,files,room,slot,active,known) values('q',?,'[]',?,(select coalesce(max(slot),0)+1 from turns),1,?)", (text, room, known)); saying = lambda room: [r[0] for r in s.db.execute('select response from turns where room=? order by id', (room,))]
        for a in OLD.values(): put(room, a)
        put(room, OLD[1], 1); put(usual, OLD[1]); s.db.execute("delete from settings where k='local.seen'"); s.db.commit(); s.db.close()
        for again in (1, 2):
            s = make(); said = saying(room); assert [t.count('cannot be relied on') for t in said] == [1, 1, 1, 1, 0, 0, 0] and all(t.endswith(a) for t, a in zip(said, OLD.values())) and saying(usual) == [OLD[1]], said; s.db.close()
        s = make(); assert 'cannot be relied on' in s.transcript(room) and 'Do not sign or file' in s.transcript(room)
        put(room, OLD[2]); s.db.commit(); s.db.close(); s = make(); assert saying(room)[-1].count('cannot be relied on') == 1, 'written by an older version in the meantime'; s.db.close()
    print('ok   results of an older version say that their checks cannot be relied on')

    # ---- The app calls itself by its present name in everything a person reads. (The names of the files, Harbor-<number>, stay: older chats point to them.)
    for q in ('Draft the declaration.', 'Write the case preparation memorandum.', 'Create the corroboration matrix.', 'Run a nexus analysis.', 'Run an adversarial review.', 'List contradictions.', 'What happened?', 'enable online research'):
        r = ask('Kinds', q); every = r.said
        for name in r.files:
            path = pathlib.Path('artifacts') / name
            if name.endswith('.xlsx'): from openpyxl import load_workbook; every += ' '.join(str(c.value) for s in load_workbook(path) for row in s for c in row)
            else: every += word(types.SimpleNamespace(files=[n for n in r.files])) if name.endswith('.docx') else ''
        assert not re.search(r'\bharbor\b', every, re.I), (q, re.findall(r'.{40}\bharbor\b.{40}', every, re.I)[:3])
    from pypdf import PdfReader
    runpy.run_path('render.py')['render'](901, ['pdf'], dict(title='Notice of termination', paragraphs=['I end the lease on 31 January 2027. ' * 30] * 5)); pages = [p.extract_text() for p in PdfReader('artifacts/Harbor-901.pdf').pages]
    assert len(pages) > 1 and not re.search('harbor|denbox', ' '.join(pages), re.I) and all(str(n) in p.split() for n, p in enumerate(pages, 1)), 'a person\'s own PDF carries nothing but the number of the page'
    print('ok   the app has one name in a case')
    print('PASS what a legal case may call retrieved, stated, checked and compared')
