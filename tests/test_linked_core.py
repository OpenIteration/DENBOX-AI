"""Formulas and state of Linked Artifacts (linked_formula.py, linked_core.py). Made-up drafts; no files of the owner, no model."""
import copy, decimal, json, pathlib, runpy
here = pathlib.Path.cwd(); C = runpy.run_path(str(here / 'linked_core.py')); F = C['F']; D = decimal.Decimal
build, change, diff, accept, render, status, recompute = (C[n] for n in ('build', 'change', 'diff', 'accept', 'render', 'status', 'recompute'))
def refused(what, kind=ValueError):
    try: what()
    except kind as e: return str(e)
    except Exception as e:   # each load of a module has its own classes
        assert isinstance(e, ValueError), repr(e); return str(e)
    raise AssertionError('not refused')
# 1. The allow-list, the limits and exact decimals
for bad in ('1.5', 'a.b', 'a[0]', '2 ** 3', 'f(1)', 'sum(x=1)', 'True', '1 < 2 < 3', '(1<2)==(2<3)', 'a and b', 'lambda: 1', '__import__("os")', 'min()', 'ceil(1, 2)', 'sum(*a)', '1 % 2', '+1', 'x' * 501, '-' * 25 + '1', 'sum(%s)' % ','.join(['a'] * 201), ''):
    refused(lambda: F['parse'](bad))
ev = lambda e, **v: F['evaluate'](e, v)
assert ev('a + b * 2 - -1', a=D('0.1'), b=D('0.2')).value == D('1.5') and ev('sum()').value == 0 and ev('round(a, 2)', a=D('2.345')).value == D('2.35') and ev('ceil(a) + floor(a)', a=D('1.5')).value == 3
r = ev('a / b', a=1, b=0); assert r.value is None and 'zero' in r.reason and not r.missing
r = ev('a + b', a=1, b=None); assert r.value is None and r.missing
assert ev('when(a >= 0, "surplus", "shortfall")', a=D(-1)).value == 'shortfall' and ev('a * a', a=D(10) ** 14).value is None
assert ev('breakeven(p, v, f)', p=18, v=7, f=90).value == 9 and ev('breakeven(p, v, f)', p=7, v=7, f=0).value == 0 and ev('breakeven(p, v, f)', p=9, v=7, f=0).value == 0
assert ev('breakeven(p, v, f)', p=1, v=7, f=0).value is None   # each ticket loses 6: no number of them covers the costs
assert ev('breakeven(p, v, f)', p=7, v=7, f=90).value is None and ev('breakeven(p, v, f)', p=3, v=1, f=9).value == 5
# 2. Order and cycles
assert F['order']({'c': {'formula': 'b + a'}, 'b': {'formula': 'a * 2'}, 'a': {}}) == ['a', 'b', 'c']
assert 'circle' in refused(lambda: F['order']({'a': {'formula': 'b'}, 'b': {'formula': 'a'}}))
# 3. Building
brief = 'Moonrise Supper\nSaturday at 7 PM on the rooftop\n16 guests at $18 each\nKeep this line exactly — Come hungry. Stay for the stars.\n'
costs = 'item,unit,usd\nDinner,guest,7\nRoof rental,event,90\n'
ref = lambda s, line, quote: {'source': s, 'line': line, 'col': None, 'quote': quote}
draft = {'currency': {'code': 'USD', 'sign': '$', 'places': 2}, 'fields': {
    'title': {'value': 'Moonrise Supper', 'ref': ref('s1', 1, 'Moonrise Supper')}, 'date': {'value': 'Saturday', 'ref': ref('s1', 2, 'Saturday')},
    'time': {'value': '7 PM', 'ref': ref('s1', 2, '7 PM')}, 'count': {'value': '16', 'unit': 'guests', 'ref': ref('s1', 3, '16 guests at $18 each')},
    'price': {'value': '18', 'ref': ref('s1', 3, '16 guests at $18 each')}, 'pinned': {'value': 'Come hungry. Stay for the stars.'}},
    'costs': [{'label': 'Dinner', 'basis': 'head', 'value': '7', 'ref': ref('s2', 2, 'Dinner,guest,7')}, {'label': 'Roof rental', 'basis': 'once', 'value': '90', 'ref': ref('s2', 3, 'Roof rental,event,90')}]}
sources = {'s1': {'text': brief}, 's2': {'text': costs}}
state = build(draft); json.dumps(state)
role = lambda s, r: next(f for f in s['fields'].values() if f['role'] == r)
fid = lambda s, r: next(i for i, f in s['fields'].items() if f['role'] == r)
cost = lambda s, name: next(i for i, f in s['fields'].items() if f['label'] == name)
values = lambda s: [role(s, r)['value'] for r in ('revenue', 'total', 'surplus', 'min_tickets')]
text = lambda s, a: ['' .join(r['text'] for r in b['runs']) for b in render(s, a)]
assert values(state) == ['288.00', '202.00', '86.00', '9'] and role(state, 'per_head')['value'] == '7.00' and state['sources'] == {'s1': {'row': 0}, 's2': {'row': 0}}
assert set(status(state, sources).values()) == {'ok'} and text(state, 'a1')[-1] == 'Come hungry. Stay for the stars.' and '$18 each' in text(state, 'a1')
assert len(state['artifacts']['a3']['slides']) == 3 and not any(C['out_of_date'](state, a) for a in state['artifacts'])
# 4. A change, its preview, partial accept
line = next(b for b in state['artifacts']['a1']['blocks'] if b['role'] == 'when')['id']
state = change(state, [{'kind': 'edit_block', 'block': line, 'parts': [{'t': 'Saturday, on the roof'}]}], sources)[0]
before = copy.deepcopy(state); count = fid(state, 'count')
new, changed = change(state, [{'kind': 'set', 'id': count, 'value': '24'}], sources)
assert state == before and values(new) == ['432.00', '258.00', '174.00', '9'] and changed == {count, fid(new, 'revenue'), fid(new, 'total'), fid(new, 'surplus')}
assert text(new, 'a1') == text(state, 'a1') and [a['id'] for a in diff(state, new)['artifacts']] == ['a1', 'a2', 'a3'] and diff(state, new, proposed=False)['artifacts'] == []
kept = accept(new, ['a1', 'a2'])
assert C['out_of_date'](kept, 'a3') and not C['out_of_date'](kept, 'a1') and text(kept, 'a3') == text(state, 'a3') and 'A table for 24 guests' in text(kept, 'a1') and 'Saturday, on the roof' in text(kept, 'a1')
assert kept['artifacts']['a1']['style'] == state['artifacts']['a1']['style'] and [a['id'] for a in diff(kept, kept)['artifacts']] == ['a3']
# 5. Override, revert, evidence; a second price
assert role(kept, 'count')['origin'] == 'supplied' and role(kept, 'count')['original']['value'] == '16' and role(kept, 'count')['ref'] is None
back = change(kept, [{'kind': 'revert', 'id': count}], sources)[0]; assert role(back, 'count')['origin'] == 'extracted' and values(back)[2] == '86.00' and 'original' not in role(back, 'count')
other = change(kept, [{'kind': 'set', 'id': fid(kept, 'price'), 'value': '$15'}], sources)[0]; assert values(other) == ['360.00', '258.00', '102.00', '12']
# 6. Sources: changed, moved, removed, confirmed
swap = lambda body: change(kept, [{'kind': 'replace_source', 'key': 's2', 'source': {'text': body}, 'row': 3}], sources)[0]
dinner, roof = cost(kept, 'Dinner'), cost(kept, 'Roof rental')
s = swap(costs.replace('guest,7', 'guest,17')); got = status(s, {'s1': sources['s1'], 's2': {'row': 3, 'text': costs.replace('guest,7', 'guest,17')}})
assert got[dinner] == 'stale' and got[roof] == 'ok' and values(s) == values(kept)
moved = 'item,unit,usd\nTea,guest,1\nDinner,guest,7\nRoof rental,event,90\n'; s = swap(moved); now = {'s1': sources['s1'], 's2': {'text': moved}}
assert status(s, now)[dinner] == 'moved' and change(s, [{'kind': 'confirm', 'id': dinner}], now)[0]['fields'][dinner]['ref']['line'] == 3
gone = change(kept, [{'kind': 'remove_source', 'key': 's2'}], sources)[0]; assert status(gone, sources)[dinner] == 'source_missing' and gone['sources']['s2'] == {'row': None}
mine = change(gone, [{'kind': 'confirm', 'id': dinner}], sources)[0]; assert mine['fields'][dinner]['origin'] == 'supplied' and status(mine, sources)[dinner] == 'ok'
assert C['relocate'](ref('s2', 1, '7'), None, '17\n7.50')[0] == 'stale'
# 7. Pins, styles, costs, refusals
price = next(b for b in kept['artifacts']['a1']['blocks'] if b['role'] == 'price')['id']
p = change(kept, [{'kind': 'pin', 'block': price, 'pinned': True}, {'kind': 'set', 'id': fid(kept, 'price'), 'value': '20'}], sources)[0]
assert '$18 each' in text(accept(p, ['a1']), 'a1') and 'pinned' in refused(lambda: change(p, [{'kind': 'edit_block', 'block': price, 'parts': []}], sources))
assert change(kept, [{'kind': 'style', 'artifact': 'a1', 'style': {'align': 'left'}}], sources)[0]['artifacts']['a1']['style']['align'] == 'left'
more = change(kept, [{'kind': 'cost', 'label': 'Flowers', 'basis': 'once', 'value': '10'}], sources)[0]
assert values(more)[1] == '268.00' and C['out_of_date'](more, 'a2') and not C['out_of_date'](more, 'a1') and len(render(more, 'a2')) == len(render(kept, 'a2'))
assert values(change(more, [{'kind': 'cost', 'id': cost(more, 'Flowers'), 'remove': True}], sources)[0]) == values(kept)
for bad in ({'kind': 'set', 'id': fid(kept, 'total'), 'value': '1'}, {'kind': 'set', 'id': count, 'value': '2.5'}, {'kind': 'set', 'id': count, 'value': 'NaN'}, {'kind': 'set', 'id': count, 'value': '-1'},
            {'kind': 'set', 'id': count, 'value': '1', 'x': 1}, {'kind': 'formula'}, {'kind': 'style', 'artifact': 'a1', 'style': {'accent': 'url(x)'}}, {'kind': 'edit_block', 'block': line, 'parts': [{'f': 'f999', 'as': 'text'}]}):
    refused(lambda: change(kept, [bad], sources))
# 8. Another event: missing and conflicting values are never invented
other = {'currency': {'code': 'NPR', 'sign': 'NPR', 'places': 2}, 'fields': {'title': {'value': 'हिमाल Pottery Morning'}, 'count': {'value': '30', 'unit': 'attendees'},
    'date': {'value': None, 'candidates': [{'value': '12 March 2027', 'ref': ref('s1', 2, '12 March 2027')}, {'value': '13 March 2027', 'ref': ref('s1', 3, '13 March 2027')}]}},
    'costs': [{'label': n, 'basis': b, 'value': a} for n, b, a in (('Clay and glaze', 'per_head', '450'), ('Tea', 'per_head', '120'), ('Studio hire', 'once', '6,000'), ('Instructor', 'once', '9000'))]}
s = build(other); got = status(s, {}); assert got[fid(s, 'date')] == 'conflict' and got[fid(s, 'price')] == 'missing' and values(s) == [None, '32100.00', None, None]
assert role(s, 'surplus')['reason'] == 'Needs ticket price' and any(r.get('gap') for b in render(s, 'a3') for r in b['runs'])
s = change(s, [{'kind': 'choose', 'id': fid(s, 'date'), 'index': 0}], {})[0]; assert role(s, 'date')['value'] == '12 March 2027'
at = lambda p: change(s, [{'kind': 'set', 'id': fid(s, 'price'), 'value': p}], {})[0]
for p in ('500', '570'):
    t = at(p); assert role(t, 'min_tickets')['value'] is None and status(t, {})[fid(t, 'min_tickets')] == 'error' and 'does not cover its per-person cost NPR 570' in role(t, 'min_tickets')['reason']
    assert any(line.endswith('No break-even') for line in text(accept(t, ['a3']), 'a3'))
t = at('1000'); assert values(t) == ['30000.00', '32100.00', '-2100.00', '35'] and role(t, 'surplus_word')['value'] == 'shortfall' and 'Projected shortfall: NPR 2,100' in text(accept(t, ['a3']), 'a3')
u = copy.deepcopy(other); u['costs'][0]['basis'] = None; u = build(u); assert role(u, 'total')['value'] is None and 'per person or once' in role(u, 'total')['reason']
assert role(build({}), 'total')['value'] is None
# The joining words are of the language of the brief, or not there
for lines, want in ((['Moonrise Supper, Saturday at 7 PM', '16 guests at $18 each'], 'en'), (['हिमाल माटो बिहान', 'शनिबार १० बजे', '30 जना, प्रति व्यक्ति रु 500'], 'ne'), (['Cena de la luna, el sábado a las 19:00', '16 personas, 18 € por persona'], ''), (['月見の夕べ 土曜日 19時', '16人'], ''), (['Fair', '10 May'], 'en'), ([None], 'en')): assert C['language'](lines) == want, lines
for name, price, when, count_ in (('en', '$18 each', 'Saturday at 7 PM', '16 guests at $18 each'), ('ne', 'प्रति व्यक्ति $18', 'Saturday, 7 PM', '16 guests, प्रति व्यक्ति $18'), ('', '$18', 'Saturday, 7 PM', '16 guests, $18')):
    t = build(dict(draft, language=name)); assert price in text(t, 'a1') and any(l.startswith(when) for l in text(t, 'a1')) and count_ in text(t, 'a3'), (text(t, 'a1'), text(t, 'a3'))
# 9. From the files themselves: what linked_extract reads, built
X = runpy.run_path(str(here / 'linked_extract.py'))
def read(folder):
    files = sorted((here / 'tests' / 'linked' / folder).iterdir(), key=lambda p: p.suffix == '.csv')
    got = [{'key': 's%d' % k, 'name': p.name, 'ext': p.suffix, 'text': p.read_text()} for k, p in enumerate(files, 1) if p.suffix in ('.txt', '.csv')]
    return build(dict(X['extract'](got, ''), sources=got)), {x['key']: x for x in got}
a, texts = read('a'); assert values(a) == ['288.00', '202.00', '86.00', '9'] and set(status(a, texts).values()) == {'ok'} and text(a, 'a1')[-1] == 'Come hungry. Stay for the stars.'
b, texts = read('b'); assert values(b) == [None, '32100.00', None, None] and status(b, texts)[fid(b, 'date')] == 'conflict' and status(b, texts)[fid(b, 'price')] == 'missing'
# 10. Wording with placeholders, recompute of dependents only, newer schema
w = build(draft, {'invitation': ['Join {count} of us'], 'slides': [{'title': 'Hello'}, {'lines': ['All in: {total}']}]})
assert 'Join 16 of us' in text(w, 'a1') and text(w, 'a3')[0] == 'Hello' and 'All in: $202' in text(w, 'a3')
assert recompute(copy.deepcopy(w), {fid(w, 'price')}) == set()
assert C['migrate'](w) == w and 'newer version' in refused(lambda: C['migrate'](dict(w, schema=2)))
# 11. Defects found in review: a long sheet, reasons that keep a cost's name, comparisons in words, empty lines
for n in (95, 150, 1500):
    long = build({'costs': [{'label': 'c%d' % k, 'basis': 'once', 'value': '1'} for k in range(n)], 'fields': {'count': {'value': '2'}, 'price': {'value': '5000'}}})
    assert role(long, 'fixed')['value'] == '%d.00' % n
long, _ = change(long, [{'kind': 'cost', 'label': 'one more', 'basis': 'once', 'value': '1'}], {}); assert role(long, 'fixed')['value'] == '1501.00'
for bad in ('sum(%s)' % ', '.join(['f1'] * 4001), 'sum(f1) + ' * 60 + 'f1'): refused(lambda: F['parse'](bad))
named = build({'costs': [{'label': 'A', 'basis': 'once', 'value': None}]})
assert role(named, 'fixed')['reason'] == 'Needs the amount of “A”'
gone, _ = change(a, [{'kind': 'set', 'id': fid(a, 'count'), 'value': ''}], texts)
told = diff(a, gone)
assert not any('Needs' in (b['after'] or '') for x in told['artifacts'] for b in x['blocks']) and any('(not filled in)' in (b['after'] or '') for x in told['artifacts'] for b in x['blocks'])
assert next(x for x in told['fields'] if x['label'] == 'Ticket revenue')['beforeText'] == '$288'
line = next(b for b in a['artifacts']['a1']['blocks'] if b['role'] == 'line')['id']
assert 'empty' in refused(lambda: change(a, [{'kind': 'edit_block', 'block': line, 'parts': [{'t': ' '}]}], texts))
# The place is optional: without one there is no field; with one it follows the day and time and can be changed like any fact
assert not any(f['role'] == 'place' for f in build(draft)['fields'].values())
placed = build(dict(draft, fields=dict(draft['fields'], place={'value': 'on the rooftop', 'ref': ref('s1', 2, 'on the rooftop')})))
when = lambda st, a: [''.join(r['text'] for r in b['runs']) for b in C['render'](st, a)]
assert all('Saturday at 7 PM, on the rooftop' in when(placed, a) for a in ('a1', 'a3')), when(placed, 'a1')
moved = change(placed, [{'kind': 'set', 'id': fid(placed, 'place'), 'value': 'in the garden'}], {})[0]
assert C['out_of_date'](moved, 'a1') and 'Saturday at 7 PM, in the garden' in when(accept(moved, ['a1']), 'a1')
# A typed amount with a thousands dot is not read as a decimal
for said, places in (('1.200', 2), ('12.500.000', 2)):
    try: C['read_value']('money', said, {'code': 'EUR', 'sign': '€', 'places': places}); raise AssertionError(said)
    except ValueError: pass
assert C['read_value']('money', '1.20', {'code': 'EUR', 'sign': '€', 'places': 2}) == '1.20'
# The title of the documents is the Title: a new one marks them out of date and is taken when they are accepted, also in a project made before this
title = fid(placed, 'title'); before_ = copy.deepcopy(placed)
for a in before_['artifacts'].values():
    for b_ in a.get('blocks', []):
        if b_['parts'] == [{'f': title, 'as': 'text'}]: b_['parts'] = [{'t': 'Moonrise Supper'}]
    if 'blocks' in a: del a['shown'][title]
assert before_ != placed and C['titled'](before_) == placed and C['titled'](placed) is placed
own_ = change(before_, [{'kind': 'edit_block', 'block': before_['artifacts']['a1']['blocks'][0]['id'], 'parts': [{'t': 'My own heading'}]}, {'kind': 'pin', 'block': before_['artifacts']['a3']['slides'][0][0], 'pinned': True}], {})[0]
assert C['titled'](own_) == own_ and 'My own heading' in text(own_, 'a1')
renamed = change(C['titled'](before_), [{'kind': 'set', 'id': title, 'value': 'Harvest Supper'}], {})[0]
assert [C['out_of_date'](renamed, a) for a in ('a1', 'a2', 'a3')] == [True, False, True] and text(renamed, 'a1')[0] == 'Moonrise Supper'
renamed = accept(renamed, ['a1', 'a3']); assert text(renamed, 'a1')[0] == text(renamed, 'a3')[0] == 'Harvest Supper'
# A document that is held back keeps its words, and the reason why it has no figure, whatever the facts say now
low = accept(change(state, [{'kind': 'set', 'id': fid(state, 'price'), 'value': '5'}], sources)[0], ['a1', 'a2', 'a3']); was = [text(low, a) for a in ('a2', 'a3')]
assert all(any('No break-even' in l for l in w) for w in was)
held = change(low, [{'kind': 'set', 'id': fid(low, 'price'), 'value': '20'}], sources)[0]
assert [text(held, a) for a in ('a2', 'a3')] == was and not any(r.get('gap') for a in ('a2', 'a3') for b_ in render(held, a) for r in b_['runs']) and C['out_of_date'](held, 'a2') and C['out_of_date'](held, 'a3')
unset = accept(change(state, [{'kind': 'set', 'id': fid(state, 'price'), 'value': ''}], sources)[0], ['a1', 'a2', 'a3'])
held = change(unset, [{'kind': 'set', 'id': fid(unset, 'price'), 'value': '5'}], sources)[0]
assert not any('No break-even' in l for a in ('a2', 'a3') for l in text(held, a)) and any(r.get('gap') for r in render(held, 'a2')[-1]['runs']) and C['out_of_date'](held, 'a3')
assert any('No break-even' in l for l in text(accept(held, ['a3']), 'a3'))
# A source that is removed first and replaced afterwards shows its changed lines like one that is replaced at once
one_ = build({'fields': {'count': {'value': '16', 'unit': 'guests', 'ref': ref('s1', 1, '16 guests')}}}); s1 = {'s1': {'text': '16 guests\n'}}; new_ = {'text': '16 guests maximum, 12 guests expected\n'}
swap_ = [{'kind': 'replace_source', 'key': 's1', 'source': new_}]
for st in (change(one_, swap_, s1)[0], change(change(one_, [{'kind': 'remove_source', 'key': 's1'}], s1)[0], swap_, {})[0]): assert status(st, {'s1': new_})[fid(st, 'count')] == 'stale'
print('PASS linked formulas and state: allow-list, exact sums, preview, partial accept, overrides, sources, missing values')
