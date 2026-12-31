"""Forms on web pages (webforms.py) through the real DENBOX Browser and the real gate, on made-up pages (formtown.py). The person and the AI model are played by this file.
Nothing leaves this Mac.    build/runtime/bin/python3 -I tests/test_webforms.py"""
import contextlib, datetime, json, os, pathlib, runpy, sys, tempfile, threading, types
HERE = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(HERE / 'tests')); import formtown
W = types.SimpleNamespace(**runpy.run_path(str(HERE / 'webforms.py'))); E = runpy.run_path(str(HERE / 'evidence.py')); T = runpy.run_path(str(HERE / 'turn.py')); NOW = datetime.datetime(2026, 12, 30, 16, 30)   # a Wednesday
def q(label, kind='text field', type='text', **k): return dict(dict(ref=1, kind=kind, label=label, type=type, auto='', group='', required=False, secret=False, value='', hint='', wrong='', max=0, low='', high='', long=False, rich=False), **k)

# ---- what a question asks for
for label, k, want in (('Your name *', {}, 'name'), ('First name', {}, 'first'), ('E-mail address', {}, 'email'), ('x', dict(auto='section-a billing postal-code'), 'postcode'), ('Name', dict(auto='shipping name'), ''), ('Emergency contact name', {}, ''), ('Name', dict(group='Gift recipient'), ''), ("Partner's email", dict(type='email'), ''), ('Name of the boat', {}, ''), ('PLZ', {}, 'postcode'), ('Username', {}, '')):
    assert W.detail(q(label, **k)) == want, (label, W.detail(q(label, **k)))
for label, k, want in (('Password', dict(secret=True), 'secret'), ('Card number', {}, 'secret'), ('I accept the terms', dict(kind='tick box'), 'consent'), ('Signature', {}, 'consent'), ('Date of birth', {}, 'identity'), ('Paper', dict(kind='file picker'), 'file'), ('Town', {}, '')): assert W.role(q(label, **k)) == want, label
day = lambda t: (lambda d, w: d.isoformat() if d else w)(*W.day(t, NOW))
for t, want in (('tomorrow', '2026-12-31'), ('Saturday', '2027-01-02'), ('on Wednesday', '2027-01-06'), ('9 January', '2027-01-09'), ('January 9th, 2028', '2028-01-09'), ('2027-02-03', '2027-02-03'), ('24.12.', '2027-12-24'), ('13/1/2027', '2027-01-13'), ('1/13/2027', '2027-01-13'), ('5/6/2027', 'Which of the two numbers is the month?'), ('next Friday', 'Which date is “next friday”?'), ('30 February', 'There is no such day.'), ('soon', 'This is no date.')): assert day(t) == want, (t, day(t))
fit = lambda x, v: W.fit(x, v, NOW, E['clocks'])
SIZE = q('Size', 'list', options=['Choose', 'Small', 'Large', 'Extra large (+$2)'], empty='Choose')
for x, v, want in ((SIZE, 'small', ('Small', '')), (SIZE, 'extra large', ('Extra large (+$2)', '')), (SIZE, 'large', ('Large', '')), (SIZE, 'huge', ('', 'Choose one of these.')), (SIZE, 'Choose', ('', 'Choose one of these.')), (q('n', type='number', high='4'), '5', ('', 'The page takes at most 4.')), (q('n', type='number'), 'two', ('', 'Only a number fits here.')), (q('t', type='time'), 'at 6 pm', ('18:00', '')),
                   (q('e', type='email'), 'ada@example', ('', 'This is no complete email address.')), (q('d', type='date', low='2027-01-02'), 'tomorrow', ('', 'The page takes no day before 2027-01-02.')), (q('x', max=3), 'abcde', ('', 'This is 2 characters longer than the page takes.')), (q('x', required=True), ' ', ('', 'This is needed.'))): assert fit(x, v) == want, (x['label'], v, fit(x, v))
# ---- the draft: only words that stand somewhere, and whose they are
said = ['Fill it in for Ada Example, ada@example.org, on 9 January, reason: my old one is lost']; ask = lambda *pairs: lambda rules, data, form: [dict(question=next(x['id'] for x in data['questions'] if x['asks'] == a), words=w) for a, w in pairs if any(x['asks'] == a for x in data['questions'])]
d = W.draft([q('Full name'), q('Email'), q('Day', type='date'), q('Reason'), q('Town'), SIZE, q('Password', secret=True), q('Date of birth')], said, [('Market Street', 'Shop')], {}, ask(('Full name', 'Ada Example'), ('Day', '9 January'), ('Reason', 'my old one is stolen'), ('Town', 'Paris'), ('Size', 'Small')), NOW)
got = {r['q']['label']: (r['value'], r['origin']) for r in d}; assert got == {'Full name': ('Ada Example', 'said'), 'Email': ('ada@example.org', 'said'), 'Day': ('2027-01-09', 'said'), 'Reason': ('', ''), 'Town': ('', ''), 'Size': ('Small', 'guess'), 'Password': ('', ''), 'Date of birth': ('', '')}, got
d = W.draft([q('Name'), q('Name', group='Second person'), q('Email')], ['Do it'], [('Shop Ltd', 'Shop')], dict(name='Ada Example', email='a@b.example'), ask(('Name', 'Shop Ltd')), NOW); assert [r['value'] for r in d] == ['Ada Example', '', 'a@b.example'] and d[1]['why'], d
d = W.draft([q('Email')], ['send it to a@b.example or c@d.example'], [], {}, None, NOW); assert not d[0]['value']; print('ok   a draft holds only words that stand somewhere, never a password, a consent or a guess about a person')
# ---- what the page says afterwards
form = lambda *qs, alerts=(): dict(questions=list(qs), alerts=list(alerts), sends=[dict(ref=9, of=0, label='Continue', to='', off=False, form=True, get=False)] if qs else [], at='x'); was = form(q('Name'))
for text, now, want in (('Thank you. Booking number: HT-4471', form(), ('confirmed', 'HT-4471')), ('Your request was received', form(), ('confirmed', '')), ('Sorry, it was not received', form(), ('unknown', '')), ('Thank you for visiting', was, ('unknown', '')), ('Nothing', form(), ('unknown', '')), ('Old thanks', form(), ('unknown', '')), ('Step two', form(q('Town')), ('next', '')), ('x', form(q('Name', wrong='Too short')), ('refused', '')), ('Order now, reference guide', form(), ('unknown', ''))):
    v = W.outcome('Old thanks', text, now, was, True); assert (v[0], v[2]) == want, (text, v)
print('ok   only what the page newly says counts as sent')

B = runpy.run_path(str(HERE / 'browse.py')); town = formtown.Town(); told = runpy.run_path(str(HERE / 'pages.py'))['told']; room = tempfile.TemporaryDirectory(); windows = []
class Me:
    """The person: answers by a list of functions, one for each question."""
    def __init__(self, *does): self.does, self.asked = list(does), []
    def __call__(self, kind, **shown): self.asked.append((kind, shown)); assert self.does, ('not expected', kind, shown); return self.does.pop(0)(shown)
def put(**v): return lambda s: dict(values={f['id']: v[k] for f in s['fields'] for k in v if f['label'].lower().replace(' ', '_').startswith(k)})
ok, no, yes, change = lambda s: dict(values={}), lambda s: None, lambda s: 'yes', lambda s: 'change'
def run(page, text, me, words=(), details=None, kept=None, before=None):
    town.got.clear(); town.records.clear(); stop = threading.Event(); w = B['Window'](lambda e: None, room.name, quiet=True); windows.append(w); step = lambda **shown: (True, False, '')
    h = B['Browse'](w, stop, step, local=True); t = types.SimpleNamespace(text=text, st=dict(said=[text], remarks=[]), facts=types.SimpleNamespace(now=lambda: {}), clock=lambda: NOW, ask=me, show=lambda *a, **k: before and before(h, *a), sleep=lambda s: stop.wait(s / 4), leave=types.SimpleNamespace(gate=h.gate), rules=lambda *a: '', model=lambda rules, data, form, limit: dict(fill=ask(*words)('', data, form)))
    t.remark = lambda x: t.st['remarks'].append(x); f = W.Fill(t, h, told, lambda: dict(details or {}), (kept.append if kept is not None else lambda v: None), E['clocks'])
    try: says, left = f.go(town.base + page)
    finally: threading.Thread(target=lambda: (h.done(), w.close()), daemon=True).start()
    return ' '.join(says), left, t, h
WORDS = (('Your name *', 'Ada Example'), ('Day *', '9 January'), ('Time', '6:00 pm'), ('Tickets', '2'), ('Name of the second guest *', 'Bo'))
TEXT = 'Fill in this form for Ada Example, ada@example.org, 9 January at 6:00 pm, 2 tickets. Let me check before you send it.'
try:
    # a draft alone tells the site nothing, although it saves each letter by itself
    me = Me(no); says, left, t, h = run('tour', TEXT, me, WORDS); fields = {f['label']: f for f in me.asked[0][1]['fields']}
    assert not town.saved() and not town.records and left and 'has seen none' in says, (says, town.got); assert fields['Your name']['value'] == 'Ada Example' and fields['Day']['value'] == '2027-01-09' and fields['Time']['value'] == '6:00 pm' and fields['Emergency contact name']['value'] == '' and fields['I accept the terms']['value'] in ('', 'off') and fields['I accept the terms']['role'] == 'consent', fields
    print('ok   a draft in the chat: the page that saves every letter has got nothing')
    # through to the end: a question that appears, a day that is refused, and one record
    me = Me(put(**{'i_accept': 'on'}), put(name_of='Bo Example'), yes, put(day='2027-01-10', i_accept='on'), put(name_of='Bo Example'), yes); kept = []
    says, left, t, h = run('tour', TEXT, me, WORDS, kept=kept); kinds = [k for k, _ in me.asked]
    assert town.records and len(town.records) == 1, (says, kinds, t.st['remarks']); r = town.records[0][1]; assert (r['name'], r['email'], r['day'], r['time'], r['n'], r['ok']) == ('Ada Example', 'ada@example.org', '2027-01-10', 'b', '2', 'on') and 'news' not in r and 'other' not in r, r
    assert not left and 'HT-4471' in says and 'the page says' in says.lower(), says; assert me.asked[1][1]['note'].startswith('The page has asked something more') and any('No places left' in str(s) for _, s in me.asked[3:]) and any('No places left' in x for x in t.st['remarks']), me.asked[3]
    review = next(s for k, s in me.asked if k == 'formsend'); assert ['Name of the second guest', 'Bo Example'] in review['fields'] and review['host'] == '127.0.0.1' and review['button'] == 'Book the tour'; print('ok   a question that appears later is asked, a refused day is shown, and the record is there exactly once')
except BaseException: [print('ASKED', k, s.get('note'), [(f['label'][:12], f['value'], f['why']) if type(f) is dict else f for f in s.get('fields', [])]) for k, s in me.asked]; raise
# the page before it, stopping at the last look, and changing something there
me = Me(ok, no); says, left, t, h = run('card', 'Fill this in for Ada Example', me, (('Full name', 'Ada Example'),)); assert not town.records and left and 'was not sent' in says and 'can have seen' in says, says
me = Me(ok, change, put(reason='It is lost'), yes); says, left, t, h = run('card', 'Fill this in for Ada Example', me, (('Full name', 'Ada Example'),)); assert town.records == [('card/sent', dict(name='Ada Example', why='It is lost'))] and not left, (says, town.records)
me = Me(put(your_name='Ada Example', email='a@b.example', day='2027-01-10', i_accept='on'), yes); says, left, t, h = run('home', 'Book a tour there', me); assert len(town.records) == 1 and 'GET /tour' in town.got and not left, says; print('ok   No and Change count, and the one link that leads to the form is found')
# an answer that gets lost, and one that says nothing: said as it is, and never sent twice
for page in ('lost', 'vague'):
    me = Me(ok, yes); says, left, t, h = run(page, 'Fill this in for Ada Example', me, (('Full name', 'Ada Example'),)); assert len(town.records) == 1 and says.startswith(W.UNSURE) and left, (page, says, town.records)
print('ok   when the answer is lost or says nothing: “I couldn’t confirm”, and nothing is sent again')
me = Me(ok, yes, put(town='Oslo'), yes); says, left, t, h = run('pages', 'Fill this in for Ada Example', me, (('Full name', 'Ada Example'),)); assert town.records == [('card/sent', dict(name='Ada Example', city='Oslo'))] and [k for k, _ in me.asked] == ['form', 'formsend', 'form', 'formsend'] and 'can already send' in me.asked[1][1]['note'], (says, town.records); print('ok   a form of two pages, each one looked at')
# the page changes between the look and the press: it is shown again, and the old yes is worth nothing
def changes(s): w = windows[-1]; v = w.ask('form', threading.Event(), secrets=B['PRIVATE'], allow=['127.0.0.1']); d = w.ask('describe', threading.Event(), ref=v['questions'][0]['ref'], secrets=B['PRIVATE'], allow=['127.0.0.1']); w.ask('fill', threading.Event(), ref=v['questions'][0]['ref'], value='Somebody Else', secrets=B['PRIVATE'], allow=['127.0.0.1'], expect=json.dumps(dict(at=d['at'], near=d['near'], was={k: d[k] for k in ('kind', 'label', 'secret', 'value', 'submit', 'to', 'fields') if k in d}), ensure_ascii=False)); return 'yes'
me = Me(ok, changes, no); says, left, t, h = run('card', 'Fill this in for Ada Example', me, (('Full name', 'Ada Example'),)); assert not town.records and ['Full name', 'Somebody Else'] in me.asked[2][1]['fields'] and 'showed it to you again' in t.st['remarks'][0], (town.records, me.asked[-1]); print('ok   a yes is for exactly what was shown')
# paying, files, and a check for people: the person's own window, and never the button that pays
for page, what in (('pay', 'pay'), ('file', 'choose the file'), ('robot', 'somebody is there')):
    me = Me(ok, lambda s: None); says, left, t, h = run(page, 'Fill this in for Ada Example', me, (('Full name', 'Ada Example'),)); kind, s = me.asked[-1]; assert kind == 'formyours' and what in s['title'] and not town.records and left, (page, me.asked[-1], says)
def paid(s): windows[-1].ask('test', threading.Event(), press='button'); return 'yes'
me = Me(ok, paid); says, left, t, h = run('pay', 'Fill this in for Ada Example', me, (('Full name', 'Ada Example'),)); assert len(town.records) == 1 and says.startswith('Done. The page says') and not left, says
me = Me(ok, yes); says, left, t, h = run('pay', 'Fill this in for Ada Example', me, (('Full name', 'Ada Example'),)); assert not town.records and says.startswith(W.UNSURE_PAID) and left, says; print('ok   paying, files and checks for people belong to the person; without a confirmation nothing is claimed')
me = Me(); says, left, t, h = run('none', 'Fill this in', me); assert 'no form' in says and left
kept = []; me = Me(lambda s: dict(values={f['id']: 'Ada Example' for f in s['fields'] if f['label'] == 'Full name'}, keep=True), no); run('card', 'Fill this in', me, kept=kept); assert kept == [dict(name='Ada Example')], kept; me = Me(ok, no); run('card', 'Fill this in', me, details=dict(name='Ada Kept')); assert me.asked[0][1]['fields'][0]['value'] == 'Ada Kept' and me.asked[0][1]['fields'][0]['origin'] == 'saved'; print('ok   details are kept only with a tick, and used the next time')
# pages that are easy to get wrong: a fault of the site, a step that looks like the end, thanks beside the form, a queue, several forms, two people, a page that changes as it is moved
def nth(*pairs): return lambda s: dict(values={s['fields'][i]['id']: v for i, v in pairs})
def go(page, *does, details=None): me = Me(*does); says, left, t, h = run(page, 'Fill this in', me, details=details); return me, says, left, t
me, says, left, t = go('fault', nth((0, 'Ada')), yes); assert len(town.records) == 1 and says.startswith(W.UNSURE) and left, says
me, says, left, t = go('step', nth((0, 'Ada')), yes, no); assert me.asked[2][1]['button'] == 'Confirm' and 'Nothing is booked yet' in me.asked[2][1]['note'] and left and 'Look there before you send it again' in says, says
me, says, left, t = go('inplace', nth((0, 'Ada')), yes); assert len(town.records) == 1 and not left and 'we received your request' in says and not t.st['remarks'], says
me, says, left, t = go('queue', nth((0, 'Ada')), yes); assert len(town.records) == 1 and says.startswith(W.UNSURE), says
print('ok   “sent” is said only when the page says so, and nothing is offered to be sent twice')
me, says, left, t = go('two', nth((0, 'Ada'), (1, 'Hello')), yes, details=dict(email='ada@example.org')); assert town.records == [('two/contact', dict(name='Ada', m='Hello'))] and [x[0] for x in me.asked[1][1]['fields']] == ['Your name', 'Message'], (says, town.records)
pick = lambda s: next(c for c in s['choices'] if 'Repair' in c); me, says, left, t = go('which', pick, nth((0, 'Ada'), (1, 'Lamp')), yes); assert me.asked[0][0] == 'question' and town.records == [('which/repair', dict(n='Ada', what='Lamp'))], (says, town.records)
me, says, left, t = go('people', nth((0, 'Ada')), yes); assert town.records == [('people/sent', dict(n1='Ada'))] and [f['group'] for f in me.asked[0][1]['fields']] == ['Traveller 1', 'Traveller 2'], (town.records, me.asked)
me, says, left, t = go('people', nth((0, 'Ada'), (1, 'Bo')), yes); assert town.records == [('people/sent', dict(n1='Ada', n2='Bo'))], town.records
print('ok   one form of a page at a time, and each answer in its own field')
def later(s): town.moved = True; threading.Event().wait(.3); return 'yes'
town.moved = False; me, says, left, t = go('moves', nth((0, 'Ada')), later, no); assert not town.records and ['Seats', '9'] in me.asked[2][1]['fields'], (says, town.records); town.moved = False
me, says, left, t = go('owes', nth((0, 'Ada')), no); assert me.asked[1][0] == 'formyours' and not town.records, me.asked
for label in ('Kostenpflichtig bestellen', 'Jetzt kostenpflichtig buchen', 'Checkout', 'Rent now', 'Payer', 'Pagar', 'Comprar ahora', 'Acheter', 'Pay now', 'Place order'): assert W.PAYS.search(label), label
assert W.ORDERS.fullmatch('Order') and W.ORDERS.fullmatch('Confirm booking') is None and not W.ORDERS.fullmatch('Send request')
me, says, left, t = go('many', ok, yes); assert len(town.records[0][1]) == 90 == len(me.asked[1][1]['fields'])
me, says, left, t = go('links', nth((0, 'Ada')), yes); assert town.records == [('links/sent', dict(name='Ada'))], (says, town.records)
me, says, left, t = go('card', lambda s: dict(values={s['fields'][1]['id']: 'word ' * 500}), no); assert me.asked[1][0] == 'formsend' and len(me.asked[1][1]['fields'][0][1]) > 2400, me.asked[1:]
kept = []; me = Me(lambda s: dict(values={s['fields'][0]['id']: 'Ada Example', s['fields'][1]['id']: 'Bo Other'}, keep=True), no); run('guests', 'Fill this in', me, kept=kept); assert kept == [dict(name='Ada Example')], kept
print('ok   the last comparison comes right before the button; what costs money, long pages and long answers; whose name is kept')
print('PASS forms on web pages'); sys.stdout.flush(); os._exit(0)
