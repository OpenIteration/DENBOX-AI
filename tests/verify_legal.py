"""End-to-end legal workspace test through the real interface bridge with the installed Qwen4.
Uses only the fictional documents in fixtures/. Start it with ./stage.command legal."""
import base64, json, sqlite3, stat, subprocess, sys, time
from pathlib import Path
if Path('history.db').exists() or not Path('fixtures/Declaration-Mira-Kestrel.txt').is_file():
    raise SystemExit('Use ./stage.command legal to create a fresh test folder')

def task(q):
    page = Path('legal.html').read_text()
    if q.startswith('upload:'):
        page = page.replace('B64_TEST', base64.b64encode((Path('fixtures') / q[7:]).read_bytes()).decode())
    Path('legaltask.html').write_text(page)
    start = time.time()
    out = subprocess.run([sys.executable, '-I', 'stageapp.py', 'legaltask.html', q], timeout=960, stdout=-1, text=True).stdout
    result = json.loads(out.strip().splitlines()[-1])
    print(f'[{time.time() - start:5.1f}s] {q[:60]} -> {json.dumps(result)[:330]}', flush=True)
    if result == ['timeout']:
        raise RuntimeError('timeout: ' + q)
    return result

def turn(i):
    with sqlite3.connect('file:history.db?mode=ro', uri=True) as db:
        return db.execute('select response,files from turns where id=?', (i,)).fetchone()

task('project:Case: Valdoria Test')
for n, name in enumerate(('Declaration-Mira-Kestrel.txt', 'Witness-Tomas-Reller.docx', 'Medical-Saint-Orla-Clinic.pdf'), 1):
    r = task('upload:' + name)
    assert f'as D{n}' in turn(r[0])[0] and 'Case workspace' in r[3], r
assert 'Already in case' in turn(task('upload:Declaration-Mira-Kestrel.txt')[0])[0]
cases = sqlite3.connect('file:cases/cases.db?mode=ro', uri=True); cases.row_factory = sqlite3.Row
docs = cases.execute('select * from documents order by id').fetchall()
assert len(docs) == 3 and all(not Path(d['stored']).stat().st_mode & stat.S_IWUSR for d in docs)

r = task('Compare all documents in this case and list contradictions.')
response, files = turn(r[0])
assert sorted(json.loads(files)) == [f'Harbor-{r[0]}.docx', f'Harbor-{r[0]}.pdf'], files
facts = cases.execute('select f.*,p.text from facts f join passages p on p.id=f.passage_id').fetchall()
squash = lambda s: ' '.join(s.split())
assert facts and all(f['quote'] in squash(f['text'].replace('“', '"').replace('”', '"').replace('’', "'")) or f['quote'] in squash(f['text']) for f in facts), 'a stored quote is not in its passage'
contra = json.loads(cases.execute("select result from analyses where kind='contradictions' order by id desc").fetchone()[0])
quote = {f['id']: f['quote'] for f in facts}
pairs = [(quote[c['a']] + ' || ' + quote[c['b']]) for c in contra['items']]
print('FACTS', len(facts), '| DISCREPANCIES', len(pairs)); [print('  -', c['issue'], '|', c['difference'][:150], '|', c['assessment']) for c in contra['items']]
found = dict(date=any('14 March' in p and '21 March' in p for p in pairs), number=any('three men' in p and 'two men' in p for p in pairs),
             arm=any('left arm' in p.lower() and 'right forearm' in p.lower() for p in pairs))
print('PLANTED CONTRADICTIONS FOUND', found)
assert sum(found.values()) >= 2, found

r = task('Run a nexus analysis of each incident in this case.')
nexus = json.loads(cases.execute("select result from analyses where kind='nexus' order by id desc").fetchone()[0])
for inc in nexus['incidents']:
    a = inc['analysis']; print('  INCIDENT', inc['label'], '|', a['grounds'], '|', a['inference_level'], '| unproven:', a['unproven'][:2], '| contrary:', a['contrary']['text'][:120])
assert nexus['incidents'] and any('political opinion' in ' '.join(i['analysis']['grounds']) for i in nexus['incidents'])
from docx import Document
text = ' '.join(p.text for p in Document(Path('artifacts') / f'Harbor-{r[0]}.docx').paragraphs)
assert 'Not retrieved' in text and 'not legal advice' in text.lower()
import re
invented = re.findall(r'Matter of [A-Z]|\d+ F\.(?:2d|3d|4th) \d+|\d+ U\.S\. \d+', text)
assert not invented, ('model-recalled case citation leaked', invented)

r = task('Create the corroboration matrix and chronology for this case.')
from openpyxl import load_workbook
book = load_workbook(Path('artifacts') / json.loads(turn(r[0])[1])[0])
print('  MATRIX rows', book['Matrix'].max_row - 1, '| chronology rows', book['Chronology'].max_row - 1, '| contradiction rows', book['Contradictions'].max_row - 1)
assert book['Matrix'].max_row >= 2 and book['Chronology'].max_row >= 4 and r[4] == 'IFRAME'

r = task('What did the police officer tell Mira when she tried to report the attack?')
answer = turn(r[0])[0]; print('  ANSWER', answer[:400].replace('\n', ' '))
assert 'stay out of politics' in answer and re.search(r'\[D1 p\.1 ¶\d+\]', answer)
r = task('Verify the quotations in D1.')
print('  VERIFY', turn(r[0])[0][:300].replace('\n', ' '))
assert 'Quotation check · D1' in turn(r[0])[0] and 'Not found in any other case document' in turn(r[0])[0]
r = task('What is the passport number of Mira Kestrel?')
answer = turn(r[0])[0]; print('  UNANSWERABLE', answer[:300].replace('\n', ' '))
assert not re.search(r'\b[A-Z]?\d{6,}\b', answer.split('*Source check')[0])

# ---- phase 2: consent, authority retrieval, privacy guard, failure path, adversarial review
said = lambda q: turn(task(q)[0])[0]
assert 'is **off**' in said('Show 8 CFR 208.13') and cases.execute('select count(*) from documents').fetchone()[0] == 3
assert 'now **on**' in said('Enable online research')
reg = said('Show 8 CFR 208.13'); print('  REGULATION', reg[:330].replace('\n', ' '))
assert 'Establishing asylum eligibility' in reg and 'The burden of proof is on the applicant' in reg and 'as **D4**' in reg and 'current as of' in reg
d4 = cases.execute("select * from documents where label='D4'").fetchone()
assert d4['category'].startswith('Legal authority') and not Path(d4['stored']).stat().st_mode & stat.S_IWUSR and b'208.13' in Path(d4['stored']).read_bytes()
assert 'already stored' in said('Show 8 CFR 208.13')
missing = said('Show 8 CFR 208.9999'); print('  MISSING SECTION', missing[:160])
assert 'no current section' in missing and cases.execute('select count(*) from documents').fetchone()[0] == 4
refused = said('Find regulations about Mira Kestrel in Valdoria'); print('  PRIVACY GUARD', refused[:200])
assert 'Nothing was sent' in refused
found = said('Find regulations on corroboration of asylum testimony'); print('  SEARCH', found[:500].replace('\n', ' | '))
assert '8 C.F.R. § ' in found and 'federalregister.gov/documents/' in found
assert 'Nothing was sent' in said('Verify 480 U.S. 421') or 'unverified' in said('Verify 480 U.S. 421')
r = task('Run an adversarial review of this case from every perspective.')
response, files = turn(r[0])
assert sorted(json.loads(files)) == [f'Harbor-{r[0]}.docx', f'Harbor-{r[0]}.pdf'], (files, response[:300])
adverse = json.loads(cases.execute("select result from analyses where kind='adversarial' order by id desc").fetchone()[0])
for v in adverse['views']:
    print('  VIEW', v['who'], '|', len(v['concerns']), 'concerns |', '; '.join(c['issue'] + ': ' + c['text'][:110] for c in v['concerns'][:2]))
text = ' '.join(p.text for p in Document(Path('artifacts') / f'Harbor-{r[0]}.docx').paragraphs)
assert len(adverse['views']) == 6 and sum(len(v['concerns']) for v in adverse['views']) >= 8
assert any(c['issue'] == 'credibility' and c['facts'] for v in adverse['views'] for c in v['concerns'])
assert not re.findall(r'\d+\s?%|Matter of [A-Z]|\d+ F\.(?:2d|3d|4th) \d+|\d+ U\.S\. \d+', text) and 'D4: 8 CFR 208.13' in text
assert cases.execute("select count(*) from facts f join documents d on d.id=f.doc_id where d.label='D4'").fetchone()[0] == 0
print('PASS consent gate, regulation retrieval, privacy guard, missing-section failure path and adversarial review')
# ---- drafting: declaration from the applicant's own words, and the case memorandum
r = task("Draft the declaration from the applicant's own statement.")
response, files = turn(r[0])
assert sorted(json.loads(files)) == [f'Harbor-{r[0]}.docx', f'Harbor-{r[0]}.pdf'], (files, response[:300])
d1 = [f['quote'] for f in cases.execute("select f.quote from facts f join documents d on d.id=f.doc_id where d.label='D1'")]
paras = [p.text for p in Document(Path('artifacts') / f'Harbor-{r[0]}.docx').paragraphs]
body = ' '.join(p for p in paras if re.match(r'\d+\. ', p))
print('  DECLARATION', len([p for p in paras if re.match(r'\d+\. ', p)]), 'paragraphs from', len(d1), 'statements'); assert d1 and all(q in body for q in d1) and 'Nothing was reworded' in response
assert '14 March 2023' in body and 'left arm' in body and 'stay out of politics' in body
assert '21 March' not in body and 'right forearm' not in body and 'two men' not in body.replace('other two men', ''), 'another document leaked into the applicant\'s statement'
notes = ' '.join(p for p in paras if p.startswith('[REVIEW NOTE'))
assert '21 March 2023' in notes and 'right forearm' in notes and 'DENBOX AI has not changed your statement' in notes
assert not re.search(r'persecut|well-founded|on account of|nexus', body, re.I), 'legal language added to testimony'
r = task('Write the case preparation memorandum.')
response, files = turn(r[0])
assert sorted(json.loads(files)) == [f'Harbor-{r[0]}.docx', f'Harbor-{r[0]}.pdf'], (files, response[:300])
text = ' '.join(p.text for p in Document(Path('artifacts') / f'Harbor-{r[0]}.docx').paragraphs)
facts_part = text.split('3. Points of conflict')[0]
assert '14 March 2023' in facts_part and '21 March 2023' in facts_part and 'The burden of proof is on the applicant' in text
assert not re.findall(r'Matter of [A-Z]|\d+ F\.(?:2d|3d|4th) \d+|\d+ U\.S\. \d+|\d+\s?%', text)
print('PASS declaration draft limited to the applicant\'s own words with review notes, and case memorandum')
report = json.loads(subprocess.run([sys.executable, '-I', 'stageapp.py', 'restore.html', '1'], capture_output=True, text=True, timeout=120).stdout.strip().splitlines()[-1])
print('  REOPEN', report['ok'], [row[:2] for row in report['done']])
assert report['ok'] and len(report['done']) >= 11
task('project:Case: Witness Only')
task('upload:Witness-Tomas-Reller.docx')
refusal = turn(task('Draft the declaration.')[0])[0]; print('  NO APPLICANT STATEMENT', refusal[:150])
assert 'nothing to draft from' in refusal
print('PASS legal case import, immutable originals, contradiction review, nexus analysis, matrix, grounded answers, quotation check and previews after reopening')
