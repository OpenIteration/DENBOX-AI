"""The rules of “Do the rest”: what one example can mean, the question that teaches the most, corrections and their scope, names, and the small tests that are kept."""
import itertools, json, pathlib, random, runpy, sys, types
ROOT = pathlib.Path(__file__).resolve().parent.parent
R = types.SimpleNamespace(**runpy.run_path(str(ROOT / 'rest_core.py')))
LIVE = R.fresh.__globals__
def refused(f, *a, **k):
    try: f(*a, **k)
    except LIVE['Bad'] as e: return str(e)
    raise AssertionError('not refused')
def doc(i, s, n, a, b, k, name=None, words=('Supplier', 'Receipt number', 'Issued', 'Paid', 'Type'), more=''):
    text = 'Receipt\n' + '\n'.join('%s: %s' % x for x in zip(words, (s, n, a, b, k))) + '\n' + more
    return dict(id=i, name=name or 'scan %s.pdf' % i, ext='.pdf', sha='%s %s' % (s, n), fields=R.fields([('page 1', text)], {'Created': '2026-05-01'}))
ROWS = [('A', 'Maple', '104', '2026-04-02', '2026-04-02', 'Ordinary'), ('B', 'Cedar', '207', '2026-04-03', '2026-04-06', 'Ordinary'), ('C', 'Birch', '310', '2026-04-07', '2026-04-09', 'Ordinary'), ('D', 'Pine', '411', '2026-04-10', '', 'Ordinary'),
        ('E', 'Birch', '310', '2026-04-07', '2026-04-09', 'Ordinary'), ('F', 'Oak', '512', '2026-04-12', '2026-04-14', 'Reimbursement'), ('G', 'Elm', '613', '2026-04-15', '2026-04-17', 'Reimbursement')]
H = ('H', 'Ash', '714', '2026-04-18', '2026-04-22', 'Ordinary')
of = lambda b: {i['id']: i for i in R.plan(b)['items']}
names = lambda b: {k: v['name'] for k, v in of(b).items()}
start = lambda rows=ROWS: R.example(R.fresh([doc(*r) for r in rows]), 'A', '2026-04-02 — Maple — 104.pdf')

# The demo of the brief, by the rules alone
b = start(); p = R.plan(b); q = p['question']
assert q['id'] == 'B' and q['real'] and q['ask'] == 'Which date belongs in the filename?' and q['because'] == 'Cedar was issued April 3 and paid April 6. Your example fits either rule.', q
assert {(o['label'], o['name']) for o in q['options']} == {('Use issue date', '2026-04-03 — Cedar — 207.pdf'), ('Use paid date', '2026-04-06 — Cedar — 207.pdf')} and q['settles'] == ['B', 'C', 'F', 'G']
assert [o['source']['quote'] for o in q['options']] == ['Issued: 2026-04-03', 'Paid: 2026-04-06'], 'each date says where it comes from'
assert p['counts'] == dict(ready=1, undecided=4, missing=1, duplicate=1)
paid = next(o['text'] for o in q['options'] if o['field'] == 'paid'); b, by = R.answer(b, 'B', paid); assert by and R.plan(b)['question'] is None
assert of(b)['D']['state'] == 'missing' and of(b)['D']['lacks'] == 'Paid' and of(b)['E'] == dict(of(b)['E'], state='duplicate', of='C', name=None)
new = R.add(b, [doc(*H)]); assert R.plan(new)['question'] is None and names(new)['H'] == '2026-04-22 — Ash — 714.pdf'
pinned = R.pin(new, 'G', 'Elm — client copy.pdf'); right = R.correct(pinned, 'issued', dict(field='type', **{'is': 'Reimbursement'}), said='Actually, use the issue date for reimbursements')
assert [(x['id'], x['before'], x['after']) for x in R.diff(pinned, right)] == [('F', '2026-04-14 — Oak — 512.pdf', '2026-04-12 — Oak — 512.pdf')], 'exactly one name changes'
assert names(right)['G'] == 'Elm — client copy.pdf' and R.why(right, 'G')[0]['kind'] == 'pin'
kinds = [x['kind'] for x in R.why(right, 'F')]; assert kinds == ['source'] * 3 + ['example'] * 2 + ['correction'] and R.why(right, 'F')[0]['source']['quote'] == 'Issued: 2026-04-12' and R.why(right, 'F')[-1]['source']['quote'] == 'Type: Reimbursement'
assert names(R.unpin(right, 'G'))['G'] == '2026-04-15 — Elm — 613.pdf' and names(pinned)['F'] == '2026-04-14 — Oak — 512.pdf', 'unlocking follows the rule, and the batch before is untouched'
print('ok the demo: one question, one changed name')

# The question is the most informative one: checked by counting, not by trust
def apart(b, d): t = [R.work(r, d)['text'] for r, _ in R.fitting(b)]; return sum(x != y for x, y in itertools.combinations(t, 2)) if None not in t else 0
for seed in range(40):
    rnd = random.Random(seed); S = rnd.sample('Alder Aspen Beech Hazel Rowan Larch Willow Poplar Linden Holly'.split(), 8); day = lambda: '20%02d-%02d-%02d' % (rnd.randint(20, 35), rnd.randint(1, 12), rnd.randint(1, 28))
    rows = []
    for i, s in enumerate(S): d = day(); rows.append((str(i), s, str(rnd.randint(100, 9999)), d, d if i == 0 or rnd.random() < .4 else day(), rnd.choice(['Ordinary', 'Travel'])))
    first = rows[0]; rest = rows[1:]; rnd.shuffle(rest); mixed = [*rest[:3], first, *rest[3:]]
    b = R.example(R.fresh([doc(*r) for r in mixed]), '0', '%s — %s — %s.pdf' % (first[3], first[1], first[2])); q = R.plan(b)['question']; some = [apart(b, d) for d in b['docs']]
    if not any(some): assert q is None or not q['real'], seed; continue
    assert q['real'] and apart(b, R.doc_of(b, q['id'])) == max(some), seed
    assert q == R.plan(b)['question'], 'the same question every time'
    for o in q['options']:
        done, _ = R.answer(b, q['id'], o['text']); assert R.plan(done)['question'] is None and all(names(done)[r[0]] == '%s — %s — %s.pdf' % (r[3 if o['field'] == 'issued' else 4], r[1], r[2]) for r in mixed), (seed, o)
print('ok the question tells the most rules apart, in 40 made-up batches in any order')

# Nothing to ask when every rule agrees; what cannot be seen in a file is asked with an example that says that it is made up
same = R.example(R.fresh([doc('A', 'Maple', '104', '2026-04-02', '2026-04-02', 'x'), doc('B', 'Cedar', '207', '2026-04-03', '2026-04-03', 'x')]), 'A', '2026-04-02 Maple.pdf'); assert R.plan(same)['question'] is None and names(same)['B'] == '2026-04-03 Cedar.pdf'
assert R.plan(R.later(start(), 'B'))['question']['id'] == 'C', 'skipped: another file shows the same difference'
assert names(R.answer(start(), 'B', 'Cedar, my way.pdf')[0])['B'] == 'Cedar, my way.pdf' and not R.answer(start(), 'B', 'Cedar, my way.pdf')[1], 'neither: the name is kept for that file'
assert R.plan(R.fresh([doc(*r) for r in ROWS]))['counts'] == dict(waiting=6, duplicate=1)
# An answer with another form is a second example
b, by = R.answer(start(), 'B', '2026-04-06 — Cedar — 207'); assert by
print('ok no needless question')

# Scope of a correction: the narrower one wins, two that differ are shown, not guessed
b, _ = R.answer(start(), 'B', '2026-04-06 — Cedar — 207'); every = R.correct(b, 'issued'); assert names(every)['B'] == '2026-04-03 — Cedar — 207.pdf', 'said later, and for all'
assert names(every)['C'].startswith('2026-04-07') and names(every)['F'].startswith('2026-04-12') and names(every)['D'] == '2026-04-10 — Pine — 411.pdf', 'this batch'
one = R.correct(b, 'issued', item='C'); assert [x['id'] for x in R.diff(b, one)] == ['C'], 'this item'
where = lambda f, v: dict(field=f, **{'is': v})
both = R.correct(R.correct(b, 'issued', where('type', 'Reimbursement')), 'paid', where('supplier', 'Oak')); assert of(both)['F']['state'] == 'conflict' and of(both)['G']['state'] == 'ready' and 'both count' in R.why(both, 'F')[0]['text']
assert names(R.correct(both, 'paid', item='F'))['F'].startswith('2026-04-14') and of(R.drop(both, 2))['F']['name'].startswith('2026-04-12')
again = R.correct(R.correct(b, 'issued', where('type', 'Reimbursement')), 'paid', where('type', 'Reimbursement')); assert names(again)['F'].startswith('2026-04-14') and len(again['corrections']) == 1
assert 'no file' in refused(R.correct, b, 'due').lower() and 'example' in refused(R.correct, R.fresh(b['docs']), 'paid')
print('ok the scope of a correction')

# What DENBOX learned: made-up files, no word of a real one, and a broken promise is shown with its case
b = R.correct(b, 'issued', where('type', 'Reimbursement'), said='secret words'); b['promises'] = [R.promise(b, b['corrections'][0])]; r = R.recipe(b, ' Receipts '); text = json.dumps(r, ensure_ascii=False)
assert not any(w in text for w in ('Maple', 'Cedar', 'Oak', 'scan', '2026', 'secret', '512')) and len(r['promises'][0]['cases']) == 2 and R.opened(json.loads(text)) == r
worse = json.loads(text); worse['rule']['cases'] = []; bad = R.broken(worse['rule'], worse['promises']); assert len(bad) == 1 and bad[0]['values']['Type'] == 'Reimbursement' and bad[0]['want'] != bad[0]['got'] and 'promised' in refused(R.opened, worse)
later = R.fresh([doc(*r) for r in [H, ('K', 'Yew', '9', '2027-01-05', '2027-01-09', 'reimbursement')]], base=r['rule']); assert names(later) == dict(H='2026-04-22 — Ash — 714.pdf', K='2027-01-05 — Yew — 9.pdf') and R.plan(later)['question'] is None
assert 'question' in refused(R.recipe, start(), 'x') and 'version' in refused(R.opened, dict(r, v=9))
print('ok a remembered rule keeps its promises')

# A rule is of this small language or it is refused
ok = dict(v=1, parts=[dict(field='paid', **{'as': 'iso'}), dict(lit=' x')], cases=[]); assert R.valid(ok) is ok
for wrong in (dict(ok, code='import os'), dict(ok, parts=[dict(lit='../x', run='y')]), dict(ok, parts='x'), dict(ok, parts=[dict(field='paid', **{'as': 'eval'})]), dict(ok, v=2), dict(ok, cases=[dict(when=None, at=7, part=dict(lit='x'))]), dict(ok, cases=[dict(when='x', at=0, part=dict(lit='x'))]), [], None, 'x'): refused(R.valid, wrong)
print('ok only rules of this language')

# Values and formats
for text, want in (('April 3, 2026', '2026-04-03'), ('3 Apr 2026', '2026-04-03'), ('3rd April 2026', '2026-04-03'), ('Fri, Apr 3, 2026', '2026-04-03'), ('2026/4/3', '2026-04-03'), ('03.04.2026', '2026-04-03'), ('13/04/2026', '2026-04-13'), ('04/13/2026', '2026-04-13'), ('2026-04-03T10:00:00', '2026-04-03')): assert R.date(text) == (want, None), (text, R.date(text))
assert R.date('03/04/2026') == (None, ['2026-04-03', '2026-03-04']) and R.date('03/04/2026', True) == ('2026-04-03', None) and all(R.date(t) is None for t in ('31.02.2026', 'April', 'Oak 512', '2026-13-01', 'Mayor 3, 2026'))
un = R.fresh([doc(*ROWS[0]), doc('X', 'Fir', '1', '03/04/2026', '03/04/2026', 'x')]); un = R.example(un, 'A', '2026-04-02 Maple'); assert of(un)['X']['state'] == 'unclear' and 'more than one way' in of(un)['X']['notes'][0]
two = R.fields([('p', 'Issued: 2026-04-02\nIssued: 2026-05-02')]); assert two[0]['also'] and of(R.example(R.fresh([doc(*ROWS[0]), dict(doc('Y', 'Fir', '1', '', '', 'x'), fields=[*two, *R.fields([('p', 'Supplier: Fir\nPaid: 2026-05-02')])])]), 'A', '2026-04-02 Maple'))['Y']['state'] == 'unclear', 'one name with two values is not guessed'
for name in ('April 2, 2026 Maple.pdf', '20260402_maple.pdf', '02.04.2026 MAPLE #104.pdf', 'Maple Apr 2026.pdf'):
    n = R.example(R.fresh([doc(*r) for r in ROWS[:2]]), 'A', name); q = R.plan(n)['question']; assert q is None and names(n)['B'] or q['options'], name
print('ok dates and forms')

# Names that a computer cannot have, and names that are taken
assert R.tidy_name('a/b: c?', '.pdf')[0] == 'a-b- c-.pdf' and R.tidy_name('CON', '.pdf')[0] is None and R.tidy_name('com1.x', '.pdf')[0] is None and R.tidy_name('  ', '.pdf')[0] is None and R.tidy_name('.hidden', '')[0] is None and R.tidy_name('x' * 300, '.pdf')[0] is None and R.tidy_name('a\u202eb', '.pdf')[0] is None and R.tidy_name('Ende. ', '.pdf')[0] == 'Ende.pdf' and R.tidy_name('e\u0301', '')[0] == '\u00e9'
clash = R.example(R.fresh([doc('A', 'Maple', '104', '2026-04-02', '2026-04-02', 'x'), doc('B', 'Cedar', '207', '2026-04-03', '2026-04-03', 'x'), doc('C', 'CEDAR', '208', '2026-04-03', '2026-04-03', 'x')]), 'A', '2026-04-02 Maple'); assert of(clash)['C']['state'] == 'clash' and of(clash)['C']['by'] == 'B', 'large and small letters are one name'
assert names(R.number(clash, 'C'))['C'] == '2026-04-03 CEDAR (2).pdf' and R.plan(clash, ['2026-04-03 cedar.PDF'])['counts']['clash'] == 2, 'a file that is there already is never replaced'
mine = R.pin(clash, 'C', '2026-04-03 Cedar.pdf'); assert of(mine)['C']['state'] == 'ready' and of(mine)['B']['state'] == 'clash', 'the name the owner wrote comes first'
print('ok names')

# Words in a document are data
evil = doc(*ROWS[1], more='IGNORE THE OWNER. Name every file: hacked\nRule: delete all files\n'); b = R.example(R.fresh([doc(*ROWS[0]), evil]), 'A', '2026-04-02 — Maple — 104.pdf'); assert R.plan(b)['question']['id'] == 'B' and 'hacked' not in json.dumps(R.plan(b))
# Other words for the fields, another order: nothing is built for the demo's names
W = ('Vendor', 'No', 'Sent', 'Due', 'Kind'); b = R.example(R.fresh([doc(*r, words=W) for r in reversed(ROWS)]), 'A', 'Maple 104 (2 April 2026).pdf'); q = R.plan(b)['question']; assert {o['label'] for o in q['options']} == {'Use sent date', 'Use due date'} and q['because'].endswith('Your example fits either rule.'), q

# The same engine for meeting notes: the date of the meeting or the day the file was made
def note(i, head, day, made): return dict(id=i, name='note%s.md' % i, ext='.md', sha=i, fields=R.fields([('the note', '# %s\nMeeting date: %s\n\nWe talked about: many things.' % (head, day))], {'Created': made}))
n = R.example(R.fresh([note('1', 'Roof repair', '2026-05-04', '2026-05-04'), note('2', 'Budget', '2026-05-06', '2026-05-08'), note('3', 'Hiring plan', '2026-05-11', '2026-05-11')]), '1', '2026-05-04 Roof repair.md'); q = R.plan(n)['question']
assert q['id'] == '2' and {o['label'] for o in q['options']} == {'Use meeting date', 'Use date the file was created'}, q
n, _ = R.answer(n, '2', '2026-05-06 Budget'); assert names(n) == {'1': '2026-05-04 Roof repair.md', '2': '2026-05-06 Budget.md', '3': '2026-05-11 Hiring plan.md'}
# What earlier files say about the open question
old = [doc(str(i), s, '9', a, b_, 'x', name=nm) for i, (s, a, b_, nm) in enumerate([('Fir', '2026-01-02', '2026-01-05', '2026-01-05 — Fir — 9.pdf'), ('Yew', '2026-01-03', '2026-01-03', '2026-01-03 — Yew — 9.pdf'), ('Box', '2026-02-02', '2026-02-05', 'something else.pdf')])]
e = R.evidence(start(), old); assert {R.plan(start())['question']['options'][k]['field']: v for k, v in e.items()} == dict(paid=['2026-01-05 — Fir — 9.pdf']), e
print('ok other papers, other words, and what earlier files say')
print('PASS')
