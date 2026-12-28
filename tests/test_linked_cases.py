"""Linked documents as people use them: against the real Store and linked.handle in a
temporary folder. Every check runs, and all that fail are named at the end. No model, window or network."""
import hashlib, html.parser, io, json, os, pathlib, re, runpy, shutil, sys, tempfile, time, traceback, zipfile
from decimal import Decimal as D
import openpyxl

here = pathlib.Path(__file__).resolve().parent.parent
S, L, X, C = (runpy.run_path(str(here / n)) for n in ('store.py', 'linked.py', 'linked_export.py', 'linked_core.py'))
tmp = tempfile.mkdtemp(); os.environ['HOME'] = os.environ['CFFIXED_USER_HOME'] = tmp; os.chdir(tmp)
s = S['Store'](); ALL = ['a1', 'a2', 'a3']; H = 'item,basis,amount\n'; WHO = 'Supper\nSaturday at 7 PM\n40 guests at $45 each\n'
NE = 'आर्याको पास्नी\nशनिबार, १६ असोज २०८४, बिहान ११ बजे\nटोल सभाघर, कीर्तिपुर\n४५ जना पाहुना, प्रति व्यक्ति रू ६५०\n'
NECOSTS = 'विवरण,एकाइ,रकम\nखाना,प्रति व्यक्ति,रु. ४५०\nसभाघर भाडा,एकमुष्ट,"रु ५,०००"\n'
LATIN = lambda text: re.search(r'[A-Za-z]', text)
checks = []
def check(f): checks.append(f); return f


def file(name, text): return dict(name=name, ext=pathlib.Path(name).suffix, text=text, sha256=hashlib.sha256(text.encode()).hexdigest())
def view(out): assert 'view' in out[0]['linked'] and not out[0]['linked'].get('error'), out; return out[0]['linked']['view']
def made(brief=WHO, costs=H + 'Wine,per person,$10\nVenue,once,$300\n', replies=None):
    s.manage(dict(action='new'))
    return view(L['finish'](s.db, s.current, L['begin']([file('brief.txt', brief), file('costs.csv', costs)], 'make it'), replies or {}))
def raw(v, op, data=None): return L['handle'](s.db, v['room'], op, None if data is None else json.dumps(data), v['rev'], v['project'])
def at(v, op, data=None): return view(raw(v, op, data))
def now(v): return view(raw(v, 'open'))
def refused(v, op, data):
    error = raw(v, op, data)[0]['linked'].get('error'); assert error, (op, data); return error['message']
def do(v, *changes, accept=ALL): return at(v, 'apply', dict(changes=list(changes), accept=accept))
def swap(v, text, key='s2', name='costs.csv'): return view(L['replace_source'](s.db, v['room'], v['project'], v['rev'], key, file(name, text)))
def fact(v, role, label=None): return next(f for f in v['fields'] if f['role'] == role and label in (None, f['label']))
def num(v, role, label=None): x = fact(v, role, label)['value']; return None if x is None else D(x)
def costs(v): return [f for f in v['fields'] if f['role'] == 'cost']
def art(v, kind): return next(a for a in v['artifacts'] if a['kind'] == kind)
def words(v, kind): return [''.join(r['text'] for r in b['runs']) for b in art(v, kind)['blocks']]
def line(v, start, kind='invitation'): return next(b for b in art(v, kind)['blocks'] if ''.join(r['text'] for r in b['runs']).startswith(start))
def stale(v): return {a['kind'] for a in v['artifacts'] if a['outOfDate']}
def used(v, role, label=None):   # as the button of the page does it
    f = fact(v, role, label); return do(v, dict(kind='set', id=f['id'], value=f['offer']['value']))
def state(v): return C.get('upgrade', lambda s: s)(L['S']['load'](s.db, v['project'])[2])
def page(v, name): return X[name + '_html'](state(v)).decode()
def save(v, name): return L['export_bytes'](s.db, v['project'], name)[1]
def why(v): return {f['label']: f['why'] for f in v['form']}


# ---- money ----
@check
def a_second_replacement_is_seen():
    v = used(swap(made(), H + 'Wine,per person,$12\nVenue,once,$300\n'), 'cost', 'Wine'); assert num(v, 'total') == 780
    v = swap(v, H + 'Wine,per person,$20\nVenue,once,$300\n'); wine = fact(v, 'cost', 'Wine')
    assert wine['status'] == 'stale' and wine['offer']['value'] == '20.00', wine
    v = used(v, 'cost', 'Wine'); assert num(v, 'total') == 1100 and not stale(v) and fact(v, 'cost', 'Wine')['status'] == 'ok'

@check
def a_replacement_is_seen_behind_a_value_of_the_owner():
    v = made(); v = do(v, dict(kind='set', id=fact(v, 'cost', 'Wine')['id'], value='11'))
    v = swap(v, H + 'Wine,per person,$20\nVenue,once,$300\n'); wine = fact(v, 'cost', 'Wine')
    assert D(wine['value']) == 11 and wine['status'] == 'stale' and wine['offer']['value'] == '20.00' and len(costs(v)) == 2, wine
    v = do(v, dict(kind='confirm', id=wine['id'])); assert fact(v, 'cost', 'Wine')['status'] == 'ok' and num(v, 'cost', 'Wine') == 11
    v = swap(v, H + 'Wine,per person,$21\nVenue,once,$300\n'); assert fact(v, 'cost', 'Wine')['offer']['value'] == '21.00'

@check
def an_offer_says_how_it_is_paid():
    v = swap(made(costs=H + 'Wine,per person,$10\nVenue,per person,$10\n'), H + 'Wine,per person,$10\nVenue,once,$300\n'); offer = fact(v, 'cost', 'Venue')['offer']
    assert offer['basis'] == 'once' and 'once' in offer['text'], offer
    v = used(v, 'cost', 'Venue'); assert num(v, 'total') == 700, costs(v)

@check
def an_offer_for_the_basis_alone():
    v = swap(made(costs=H + 'Wine,per person,$10\nVenue,per person,$300\n'), H + 'Wine,per person,$10\nVenue,once,$300\n')
    assert fact(v, 'cost', 'Venue')['offer']['basis'] == 'once'
    v = do(v, dict(kind='take', id=fact(v, 'cost', 'Venue')['id'])); assert num(v, 'total') == 700, costs(v)

@check
def a_line_that_no_longer_says_how_it_is_paid_is_asked():
    v = used(swap(made(), H + 'Wine,per person,$10\nVenue,,$400\n'), 'cost', 'Venue')
    assert why(v) == {'Venue': 'basis'} and num(v, 'total') is None, (v['form'], costs(v))

@check
def dollars_do_not_become_rupees():
    v = made(WHO.replace('$', 'Rs '), H + 'Wine,per person,Rs 10\nVenue,once,Rs 300\n')
    out = L['replace_source'](s.db, v['room'], v['project'], v['rev'], 's2', file('c.csv', H + 'Wine,per person,$10\nVenue,once,$400\n'))[0]['linked']
    assert 'currency' in out['error']['message'], out

@check
def unpinning_gives_the_values_back():
    v = made(); b = line(v, '$45')['block']; v = do(v, dict(kind='pin', block=b, pinned=True), accept=[])
    v = do(v, dict(kind='set', id=fact(v, 'price')['id'], value='60')); assert '$45 each' in words(v, 'invitation')
    v = do(v, dict(kind='pin', block=b, pinned=False), accept=[]); assert '$45 each' in words(v, 'invitation') and 'invitation' in stale(v), stale(v)
    v = do(v); assert '$60 each' in words(v, 'invitation') and not stale(v)

@check
def an_amount_to_be_confirmed_is_counted_once():
    v = made(costs=H + 'Wine,per person,$10\nVenue,once,TBC\n'); assert why(v) == {'Venue': 'missing'}
    v = swap(v, H + 'Wine,per person,$10\nVenue,once,$500\n'); v = do(v)
    assert len(costs(v)) == 2 and num(v, 'total') == 900 and not v['form'], (costs(v), v['form'])

@check
def two_prices_on_a_line_are_asked():
    for said in ('$45-60', '$45-$60', '$45 or $60', '$45 for adults, $20 for children', '$1 200', '€12,5'):
        v = made('Supper\nSaturday at 7 PM\n40 guests\nTickets: %s\n' % said, H + 'Wine,per person,10\n')
        assert num(v, 'price') is None and num(v, 'revenue') is None and 'price' in {f['role'] for f in v['form']}, (said, fact(v, 'price'))

@check
def thousands_of_people():
    v = made('Supper\nSaturday at 7 PM\n1.000 guests at $45 each\n'); i = fact(v, 'count')['id']; assert num(v, 'count') == 1000
    for said, n in (('2.000', 2000), ('12.500', 12500), ('2,000', 2000)): v = do(v, dict(kind='set', id=i, value=said)); assert num(v, 'count') == n, said
    refused(v, 'apply', dict(changes=[dict(kind='set', id=i, value='2.5')], accept=[]))

@check
def money_typed_in_words():
    v = made(); i = fact(v, 'price')['id']; v = do(v, dict(kind='set', id=i, value='25 dollars')); assert num(v, 'price') == 25
    assert 'currency' in refused(v, 'apply', dict(changes=[dict(kind='set', id=i, value='25 euros')], accept=[]))
    v = made(NE, NECOSTS); assert num(do(v, dict(kind='set', id=fact(v, 'price')['id'], value='रु ७५०')), 'price') == 750

@check
def every_ticket_loses():
    v = made('Supper\nSaturday at 7 PM\n16 guests at $18 each\n', H + 'Dinner,per person,20\n')
    assert num(v, 'min_tickets') is None and 'loss' in fact(v, 'min_tickets')['reason'], fact(v, 'min_tickets')
    assert 'Projected shortfall: $32' in words(v, 'slides') and not any(w.endswith(': 0') for w in words(v, 'slides')), words(v, 'slides')
    book = openpyxl.load_workbook(io.BytesIO(save(v, 'budget.xlsx')), data_only=True)['Budget']
    assert 'No break-even' in [c.value for row in book.iter_rows() for c in row]

@check
def a_cost_that_is_not_charged_blanks_the_totals():
    f = openpyxl.load_workbook(io.BytesIO(save(made(), 'budget.xlsx'))); rule = f['Inputs'].data_validations.dataValidation[-1]; assert not rule.allowBlank
    sums = [c.value for row in f['Budget'].iter_rows() for c in row if isinstance(c.value, str) and 'SUMIF' in c.value]
    assert len(sums) == 2 and all('ROWS(' in x and '"per person"' in x and '"once"' in x and '">=0"' in x for x in sums), sums

@check
def the_change_of_basis_is_shown():
    v = made(); i = fact(v, 'cost', 'Wine')['id']
    d = raw(v, 'preview', dict(changes=[dict(kind='cost', id=i, basis='once')]))[0]['linked']['preview']
    f = next(f for f in d['fields'] if f['id'] == i); assert f['basisBefore'] == 'per_head' and f['basisAfter'] == 'once' and 'per person' in f['beforeText'] and 'once' in f['afterText'], f


# ---- values that reach every document ----
@check
def the_title_is_one_value():
    v = made(); v = do(v, dict(kind='set', id=fact(v, 'title')['id'], value='Winter Supper'))
    assert words(v, 'invitation')[0] == words(v, 'slides')[0] == v['title'] == 'Winter Supper', (words(v, 'invitation'), words(v, 'slides'))
    b = line(v, 'Winter'); v = at(v, 'apply', dict(changes=[dict(kind='edit_block', block=b['block'], parts=[dict(t='Spring Supper')])], accept=[]))
    assert fact(v, 'title')['value'] == 'Spring Supper' and words(v, 'invitation')[0] == 'Spring Supper' and 'slides' in stale(v)
    v = do(v); assert words(v, 'slides')[0] == 'Spring Supper'
    assert at(v, 'undo')['title'] == 'Spring Supper' and at(now(v), 'undo')['title'] == 'Winter Supper'

@check
def a_time_and_a_place_given_later():
    v = made('Supper\nSaturday\n40 guests at $45 each\n'); assert {'time', 'place'} <= {f['role'] for f in v['fields']} and {h['field'] for h in v['hints']} >= {fact(v, 'time')['id'], fact(v, 'place')['id']} and not v['form']
    v = do(v, dict(kind='set', id=fact(v, 'time')['id'], value='7 PM'), dict(kind='set', id=fact(v, 'place')['id'], value='Town Hall'))
    for kind in ('invitation', 'slides'): assert any('7 PM' in w and 'Town Hall' in w for w in words(v, kind)), words(v, kind)

@check
def a_line_is_added_and_removed():
    v = made(); v = do(v, dict(kind='add_block', artifact='a1', parts=[dict(t='Bring '), {'f': fact(v, 'count')['id'], 'as': 'number'}, dict(t=' cups')])); assert 'Bring 40 cups' in words(v, 'invitation')
    v = do(v, dict(kind='set', id=fact(v, 'count')['id'], value='41')); assert 'Bring 41 cups' in words(v, 'invitation')
    v = do(v, dict(kind='remove_block', block=line(v, 'Bring')['block'])); assert not any('cups' in w for w in words(v, 'invitation'))
    b = line(v, 'Ticket revenue', 'slides'); v = do(v, dict(kind='add_block', artifact='a3', parts=[dict(t='Thank you')], after=b['block'])); assert 'Thank you' in page(v, 'slides')
    refused(v, 'apply', dict(changes=[dict(kind='remove_block', block=art(v, 'invitation')['blocks'][0]['block'])], accept=[]))

@check
def a_cost_is_added():
    v = made(); v = do(v, dict(kind='cost', label='Band', basis='once', value='100')); assert num(v, 'total') == 800
    assert any(w.startswith('Band') for w in words(v, 'budget')) and 'Band' in page(v, 'budget')

@check
def lines_nothing_was_taken_from():
    v = made(WHO + 'Bring a warm coat, the roof is windy.\n'); assert [u['text'] for u in v['unread']] == ['Bring a warm coat, the roof is windy.'], v['unread']

@check
def a_missing_number_of_people():
    v = made('Supper\nSaturday at 7 PM\nTickets: $45\n'); assert not any('needs' in w.casefold() and re.search(r'guests|people people', w) for w in words(v, 'invitation')), words(v, 'invitation')

@check
def branches_are_named_taken_over_and_deleted():
    v = made(); i = fact(v, 'price')['id']; main = v['branch'] if not isinstance(v['branch'], dict) else v['branch']['id']
    v = at(v, 'branch', dict(name='Dearer')); v = do(v, dict(kind='set', id=i, value='60')); other = v['branch'] if not isinstance(v['branch'], dict) else v['branch']['id']
    v = at(v, 'renameBranch', dict(branch=other, name='Sixty')); assert 'Sixty' in [b['name'] for b in v['branches']]
    refused(v, 'deleteBranch', dict(branch=other)); refused(v, 'deleteBranch', dict(branch=main))
    v = at(v, 'switch', dict(branch=main)); assert num(v, 'price') == 45
    v = at(v, 'adopt', dict(branch=other)); assert num(v, 'price') == 60
    v = at(v, 'deleteBranch', dict(branch=other)); assert len(v['branches']) == 1
    assert num(at(v, 'undo'), 'price') == 45


# ---- briefs ----
@check
def a_nepali_brief():
    v = made(NE, NECOSTS); assert [num(v, r) for r in ('count', 'price', 'total')] == [45, 650, 25250] and not v['form'], (v['form'], costs(v))
    assert v['currency']['code'] == 'NPR' and '११ बजे' in fact(v, 'time')['value'] and 'सभाघर' in fact(v, 'place')['value'] and '१६ असोज' in fact(v, 'date')['value']
    for kind in ('invitation', 'budget', 'slides'): assert not any(LATIN(w) for w in words(v, kind)), words(v, kind)
    for name in ('invitation', 'budget', 'slides'):
        body = re.sub(r'<style.*?</style>|<[^>]+>', ' ', '<b' + page(v, name).split('<body', 1)[1], flags=re.S); assert not LATIN(re.sub(r'\(?NPR\)?', '', body)), re.findall(r'[A-Za-z]{2,}', body)

@check
def the_documents_change_language():
    v = made(); v = do(v, dict(kind='language', language='ne')); assert v['language'] == 'ne' and 'जम्मा खर्च: $700' in words(v, 'slides') and any(w.startswith('जम्मा खर्च') for w in words(v, 'budget')), words(v, 'slides')
    v = do(v, dict(kind='language', language='en')); assert 'Total cost: $700' in words(v, 'slides') and 'A table for 40 guests' in words(v, 'invitation'), words(v, 'invitation')

@check
def plain_ways_to_say_it():
    v = made('Supper\nSaturday at 7 PM\nGuests: 40\nTickets: 25 euros\n', H + 'Wine,per person,10\n'); assert (num(v, 'count'), num(v, 'price'), v['currency']['code']) == (40, 25, 'EUR'), v['form']


@check
def a_day_to_reply_by_is_not_the_day():
    v = made('Supper\nSaturday 9 October 2027 at 6:30 PM in the walled garden\n40 guests at $45 each\nPlease tell us about allergies by 1 October.\n')
    assert fact(v, 'date')['value'] == 'Saturday 9 October 2027' and not v['form'], v['form']


# ---- documents ----
def xml(v, name, part): return zipfile.ZipFile(io.BytesIO(save(v, name))).read(part).decode()
def sans(v): return at(v, 'apply', dict(changes=[dict(kind='style', artifact=a, style=dict(face='sans')) for a in ('a1', 'a3')], accept=[]))

@check
def a_poster_title_is_broken_where_it_was_planned():
    for title in ('Pottery Fair on the Hill', 'Dîner d’été à Orléans', 'عشاء الأصدقاء الجميل في الحديقة'):
        t = xml(sans(made(WHO.replace('Supper', title))), 'invitation.docx', 'word/document.xml').split('</w:p>')[0]; assert '<w:br/>' in t, title

@check
def right_to_left():
    v = sans(made('ערב ירח מלא!\nSaturday at 7 PM\n40 guests at $45 each\n'))
    doc = xml(v, 'invitation.docx', 'word/document.xml').split('</w:p>'); assert '<w:bidi/>' in doc[0] and '<w:rtl/>' in doc[0] and '<w:bidi/>' not in doc[1]
    assert 'rtl="1"' in xml(v, 'slides.pptx', 'ppt/slides/slide1.xml') and 'dir="rtl"' in page(v, 'invitation') and 'dir="rtl"' in page(v, 'slides')

@check
def a_slide_that_is_too_long_is_refused_by_name():
    v = made(); b = line(v, '40 guests at', 'slides')['block']
    edit = lambda n: dict(kind='edit_block', block=b, parts=[dict(t='\n'.join('Point number %d' % k for k in range(n)))])
    v = do(v, edit(12)); assert 'Point number 11' in page(v, 'slides')
    v = do(v, edit(100))
    try: page(v, 'slides')
    except ValueError as e: assert 'Slide 2' in str(e), e
    else: raise AssertionError('the end of the slide was cut off without a word')
    assert 'Point number 99' in xml(v, 'slides.pptx', 'ppt/slides/slide2.xml')

@check
def day_or_night_in_nepali():
    for said, night in (('बिहान ११', False), ('दिउँसो २', False), ('साँझ ६', True), ('राति ८', True)):   # the hour decides, and not a word of the title
        assert X['_night'](state(made(NE.replace('बिहान ११', said).replace('आर्याको पास्नी', 'साँझको मेला'), NECOSTS))) is night, said

@check
def a_price_is_never_a_part_of_what_is_written():
    read = lambda text: L['X']['extract']([dict(key='s1', ext='.txt', name='b.txt', text='Fair\n%s\n' % text)])['fields']['price']
    for text in ('Ticket price: 40 to $50', 'Entry 40-$50 each'): assert [c['value'] for c in read(text)['candidates']] == ['40.00', '50.00'], (text, read(text))
    for text in ('Ticket price: $40-50k', 'Ticket price: $40 to 1 200', 'प्रति व्यक्ति रु ५ हजार', 'Ticket price: 12€50'):
        f = read(text); assert f['value'] is None and not f['candidates'] and 'Enter the price' in f['note'], (text, f)
    assert read('Admission at Studio 4 - $18 each')['value'] == '18.00' and [c['value'] for c in read('Ticket price: $18 - 20 at the door')['candidates']] == ['18.00', '20.00']
    for text, n in (('Everyone gives $1.5k', '1.5'), ('Everyone gives 1 200 €', '200')):   # nor is it taken from a model
        src = [dict(key='s1', ext='.txt', name='b.txt', text='Fair\n%s\n' % text)]; draft = L['X']['extract'](src)
        said = L['X']['validate_suggestions'](json.dumps(dict(price=dict(value=n, source='s1', line=2, quote=text))), src, draft); assert said['fields']['price']['value'] is None, (text, said['fields']['price'])

@check
def a_line_that_was_pinned_without_a_break_even_comes_back_as_it_was():
    v = made(); price = fact(v, 'price')['id']; v = do(v, dict(kind='set', id=price, value='5')); b = line(v, 'Tickets needed', 'slides')['block']
    v = do(v, dict(kind='pin', block=b, pinned=True)); v = do(v, dict(kind='set', id=price, value='45')); v = do(v, dict(kind='pin', block=b, pinned=False), accept=[])
    assert 'No break-even' in ' '.join(words(v, 'slides')) and 'slides' in stale(v) and not v['exports']['slides.pptx'], words(v, 'slides')
    v = do(v); assert 'No break-even' not in ' '.join(words(v, 'slides')) and not stale(v)

@check
def a_file_that_was_removed_is_still_named_behind_its_values():
    v = made(); v = do(v, dict(kind='set', id=fact(v, 'cost', 'Wine')['id'], value='11')); v = at(v, 'removeSource', dict(key='s2'))
    v = swap(v, H + 'Wine,per person,$20\nVenue,once,$300\n', name='new.csv'); ref = fact(v, 'cost', 'Wine')['original']['ref']
    assert ref['earlier'] and ref['name'] == 'costs.csv' and fact(v, 'cost', 'Wine')['offer']['value'] == '20.00', ref

@check
def a_long_file_is_not_read_again_for_each_page():
    v = made(WHO + 'Bring a coat.\n' + 'Only some more words.\n' * 20000); assert [u['text'] for u in v['unread']][:2] == ['Bring a coat.', 'Only some more words.'] and len(v['unread']) == 40
    L['_unread_of'].cache_clear(); seen = []; read = L['X']['extract']; L['X']['extract'] = lambda s, *a: seen.append(sum(len(x['text']) for x in s)) or read(s, *a)
    try: now(v)
    finally: L['X']['extract'] = read
    assert seen and sum(seen) <= 100_000, seen

@check
def reading_is_quick_whatever_the_text():
    def took(text, ext='.txt'):   # the processor time of this program, so that others that are busy do not count
        t = time.process_time(); L['X']['extract']([dict(key='s1', ext=ext, name='b', text=text)]); return time.process_time() - t
    most = 100_000; full = lambda part, before='', after='': 'Fair\n' + before + part * (most // len(part)) + after
    # what a normal brief needs is a few milliseconds, and a long one a tenth of a second: the limits leave room for a slow computer
    assert min(took(WHO + 'Place: Old Mill\nBring a coat.\n') for _ in range(5)) < .05; slow = []
    for text in (full(WHO), full('123 '), full(' ', 'ticket', 'x'), full(' ', '7 PM to', 'x'), full('$1 ', 'ticket price $1 '), full('ticket price 1 - $1 '), full('12-14 March 2027 '), full('$1 each '), full('टिकट मूल्य USD7 PM to '),
                 full('1'), full('x, हल '), full('40 to '), full(('40 guests $4 each ' * 105)[:1990] + '\n'), 'Fair\n' + ''.join('%d March %d\n' % (n % 28 + 1, 1000 + n // 28) for n in range(7000))):
        if (t := took(text)) > 5: slow.append((text[5:40], round(t, 1)))
    if (t := took(',' * 50_000 + '\n' + 'a,\n' * 16_000, '.csv')) > 5: slow.append(('a table', round(t, 1)))
    assert not slow, slow

@check
def a_very_long_line_is_read_like_a_short_one():
    say = 'We have cooked together for years, and this is the story of it. '; read = lambda text: L['X']['extract']([dict(key='s1', ext='.txt', name='b', text='Fair\n' + text)])
    d = read(say * 60 + 'Tickets are $40-$50 each. ' + say * 60 + 'We expect 40 guests on 12-14 March 2027 at 7 PM, on the rooftop.'); f = d['fields']
    assert [f[k]['value'] for k in ('count', 'date', 'time', 'place')] == ['40', '12-14 March 2027', '7 PM', 'on the rooftop'] and [c['value'] for c in f['price']['candidates']] == ['40.00', '50.00'] and not d['unread'], f
    for pad in range(12):   # it is never parted within a figure
        f = read('x' * (1980 + pad) + ' ticket price: 1 200 € ' + say * 60)['fields']['price']; assert f['value'] is None and not f['candidates'], (pad, f)
    d = read('12' * 3000 + ' 40 guests'); assert d['unread'] and d['fields']['count']['value'] is None   # not read, and it says so


only = sys.argv[1:]; failed = []
for f in checks:
    if only and f.__name__ not in only: continue
    try: f(); print('PASS', f.__name__.replace('_', ' '))
    except Exception as e: failed.append(f.__name__); print('FAIL', f.__name__, '\n   ', traceback.format_exc()[-900:].replace('\n', '\n    '))
s.db.close(); os.chdir('/'); shutil.rmtree(tmp)
print(len(checks) - len(failed), 'passed,', len(failed), 'failed'); sys.exit(bool(failed))
