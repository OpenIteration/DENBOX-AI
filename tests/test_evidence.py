"""What an answer stands on: money, times, limits, offers side by side, and what a page that changed changes (evidence.py). No model and no web."""
import datetime, pathlib, runpy, types
HERE = next(p for p in pathlib.Path(__file__).resolve().parents if (p / 'evidence.py').exists())
E = types.SimpleNamespace(**runpy.run_path(str(HERE / 'evidence.py')))
for text, want in {'$84.72': ('USD', 8472), 'now $1,234.50!': ('USD', 123450), '1.234,56 €': ('EUR', 123456), '€5': ('EUR', 500), '¥900': ('JPY', 900), 'KWD 1.250': ('KWD', 1250), '90 dollars': ('USD', 9000), "CHF 1'200.00": ('CHF', 120000), 'CA$12': ('CAD', 1200),
                   '$1,234': ('USD', 123400), 'was $99, now $89': None, 'version 2.0': None, '$12.345.6': None, '65 W': None, '$5 and again $5.00': ('USD', 500)}.items(): assert E.money(text) == want, (text, E.money(text))
assert [E.said(x) for x in (('USD', 8472), ('USD', 123450), ('JPY', 900), ('EUR', 5), ('CHF', 100), ('USD', -763))] == ['$84.72', '$1,234.50', '¥900', '€0.05', 'CHF 1.00', '-$7.63']
for text, want in {'ready by 5:20 pm': 1040, '17:20': 1040, 'six tonight': 1080, '12 am': 0, '12 pm': 720, 'at noon': 720, 'costs 5.20': None, 'room 6': None, '9 in the morning': 540, '5 pm or 6 pm': None, '25:10': None, '18 Uhr': 1080}.items(): assert E.clock(text) == want, (text, E.clock(text))
now = datetime.datetime(2026, 12, 30, 16, 30)
said = lambda t: [(l['what'], l['rule'], l['value']) for l in E.limits(t, now)]
Q = 'I’m near Union Square in San Francisco. Can I get a charger for this laptop by six tonight for under $90 including tax?'
assert said(Q) == [('total', 'under', ('USD', 9000)), ('ready', 'by', 1080)], said(Q)
assert said('at most $90, before 6 pm') == [('price', 'at most', ('USD', 9000)), ('ready', 'before', 1080)]
assert said('by five') == [('ready', 'by', 1020)] and said('by 5 days') == [] and said('a book by Jane') == [] and said('tell me if it drops below $80') == [('price', 'under', ('USD', 8000))]
assert said('stand by 6 friends under the tree') == [] and said('by six, please') == said('by 6 for dinner') == [('ready', 'by', 1080)]
assert E.tells(E.limits(Q, now)[0]) == 'under $90.00 including tax'
assert E.stands('ready  by 5:20 PM', 'Kit\nReady by 5:20 pm today') == 'Ready by 5:20 pm' and not E.stands('ready by 5:40 pm', 'Ready by 5:20 pm today') and not E.stands('', 'x')

# the charger: a cheaper one that is too weak, one that needs a cable, two that fit
L = E.limits(Q, now)


def shop():
    f = E.Facts(); at = 1000
    site = lambda h: dict(title=h, url='https://%s.example/kit' % h)
    maker = site('lark')
    f.add('asked', 'Lark 14 R2', 'power', '65 W', 'Power: 65 W over USB-C', maker, at); f.add('asked', 'Lark 14 R2', 'connector', 'USB-C', 'Power: 65 W over USB-C', maker, at)

    def offer(name, power, *more):
        f.add('offer', name, 'power', power, power + ' USB-C charger', site(name.split()[0].lower()), at); f.add('offer', name, 'connector', 'USB-C', power + ' USB-C charger', site(name.split()[0].lower()), at)
        return [f.add('offer', name, w, v, q, site(name.split()[0].lower()), at) for w, v, q in more]
    market = offer('Market Street', '65 W', ('total', '$84.72', 'Total $84.72 including tax'), ('ready', '5:20 pm', 'Ready for pickup by 5:20 pm'), ('includes', 'USB-C cable', 'USB-C cable included'))
    offer('Pine Street', '65 W', ('total', '$87.40', 'Total $87.40 including tax'), ('ready', '5:40 pm', 'Ready for pickup by 5:40 pm'), ('includes', 'USB-C cable', 'USB-C cable included'))
    offer('Bay Outlet', '45 W', ('total', '$39.00', 'Total $39.00 including tax'), ('ready', '4:50 pm', 'Ready by 4:50 pm'))
    offer('Mission Parts', '65 W', ('total', '$79.10', 'Total $79.10 including tax'), ('ready', '5:00 pm', 'Ready by 5:00 pm'), ('needs', 'USB-C cable', 'USB-C cable sold separately'), ('extra', '$14.00', 'Cable: $14.00 including tax'))
    return f, market


f, market = shop(); rows = E.offers(f, L); by = {r['name']: r for r in rows}
assert [(r['name'], r['state']) for r in rows] == [('Market Street', 'fits'), ('Pine Street', 'fits'), ('Bay Outlet', 'no'), ('Mission Parts', 'no')], rows
assert by['Bay Outlet']['why'] == ['it gives 45 W, and 65 W is needed'] and by['Mission Parts']['total'] == ('USD', 9310) and by['Mission Parts']['why'] == ['$93.10 is $3.10 over your limit'], by
# “What if I already have the cable?”: only the offer that needed one changes
owns = E.offers(f, L, ['cable']); assert [(r['name'], r['state']) for r in owns][:2] == [('Mission Parts', 'fits'), ('Market Street', 'fits')] and owns[0]['total'] == ('USD', 7910)
assert {r['name']: r for r in owns}['Pine Street'] == by['Pine Street']
# the page changes while the review is open
new = E.again(f.all[market[0]], 'Lark kit\nTotal $92.35 including tax\nReady for pickup by 5:20 pm'); assert new == ('changed', '$92.35', 'Total $92.35 including tax'), new
k, old = f.change(market[0], new[1], new[2], 1060, 2); assert old == market[0] and f.latest(old) == k
assert E.moved(f, k, L) == 'Market Street went up by $7.63. That puts it $2.35 over your limit.', E.moved(f, k, L)
after = {r['name']: r for r in E.offers(f, L)}; assert after['Market Street']['state'] == 'no' and after['Pine Street'] == by['Pine Street'] and next(r for r in E.offers(f, L) if r['state'] == 'fits')['name'] == 'Pine Street'
needs = dict(recommendation=by['Market Street']['facts'], checkout=[market[0], market[1]], specification=[k for k, x in f.all.items() if x['about'] == 'asked'], other=by['Pine Street']['facts'])
assert E.touched([old], needs) == ['recommendation', 'checkout'], 'a price changed more, or less, than what stood on it'
# exactly at the limit is not under it; “at most” is
f.change(k, '$90.00', 'Total $90.00 including tax', 1100, 3); r = {r['name']: r for r in E.offers(f, L)}['Market Street']; assert r['state'] == 'no' and r['why'] == ['$90.00 is exactly the limit, not under it'], r
assert {r['name']: r for r in E.offers(f, E.limits('at most $90 with tax', now))}['Market Street']['state'] == 'fits'
# a price without its tax, no price, another currency, two prices: never called a fit
g = E.Facts(); s = dict(title='x', url='https://x.example/')
g.add('offer', 'A', 'price', '$70', 'Only $70', s, 1); g.add('offer', 'B', 'power', '65 W', '65 W', s, 1); g.add('offer', 'C', 'total', '€70', 'Total €70 incl. tax', s, 1); g.add('offer', 'D', 'price', '$95', 'Only $95', s, 1)
g.add('offer', 'E', 'price', '$80', 'Only $80', s, 1); g.add('offer', 'E', 'tax', '$6.90', 'Tax $6.90', s, 1); g.add('offer', 'F', 'price', '$70', '$70', s, 1); g.add('offer', 'F', 'price', '$75', '$75', dict(title='y', url='https://y.example/'), 1)
r = {r['name']: r for r in E.offers(g, L[:1])}; assert [r[n]['state'] for n in 'ABCDEF'] == ['open', 'open', 'open', 'no', 'fits', 'open'] and r['E']['total'] == ('USD', 8690) and r['A']['open'] == ['its total with tax is not known'], r
# a page that was read anew
fact = lambda v, q: dict(value=v, quote=q)
assert E.again(fact('$5', 'Only $5 today'), 'Only $5 today') == ('same',) and E.again(fact('$5', 'Only $5 today'), 'Closed') == ('gone',) and E.again(fact('$5', '$5'), '$6 $7') == ('gone',)
assert E.again(fact('$5', 'Only $5 today'), 'Only $6 today … Only $7 today') == ('gone',), 'one of two new prices was guessed'
assert E.again(fact('5:20 pm', 'Ready by 5:20 pm'), 'Ready by 6:10 pm') == ('changed', '6:10 pm', 'Ready by 6:10 pm')
h = E.Facts(); a = h.add('offer', 'Pine', 'ready', '5:20 pm', 'Ready by 5:20 pm', s, 1); assert h.add('offer', 'Pine', 'ready', '5:20 pm', 'Ready by 5:20 pm', s, 9) == a and h.all[a]['at'] == 9
b = h.add('offer', 'Pine', 'ready', '6:10 pm', 'Ready by 6:10 pm', s, 20); assert b != a and E.moved(h, b, L) == 'Pine: now 6:10 pm instead of 5:20 pm. That is too late for 6:00 pm.' and list(h.now()) == [b]
import datetime as _d
at_ = lambda h: _d.datetime(2026, 12, 30, h, 0); assert E.over(E.limits('by 6 pm', at_(20))[0], at_(20)) and not E.over(E.limits('by 6 pm', at_(16))[0], at_(16)) and not E.over(E.limits('by 6 pm tomorrow', at_(20))[0], at_(20))
# what a line says by itself, and what is left to the model
M = E.marks if hasattr(E, 'marks') else E['marks']
assert M('Total $84.72 including tax') == dict(total='$84.72') and M('Ready for pickup by 5:20 pm today') == dict(ready='5:20 pm') and M('65 W USB-C charger kit') == dict(power='65 W', connector='USB-C') and M('USB-C cable included') == dict(includes='USB-C cable')
assert M('USB-C cable sold separately') == dict(needs='USB-C cable') and M('Cable: $14.00 including tax', 'USB-C cable sold separately') == dict(extra='$14.00') and M('Delivery $5') == dict(fee='$5') and M('Open until 9 pm') == dict(closes='9 pm')
for line in ('Was $120, now $84.72', 'Save $20 today', 'Order by 3 pm for pickup from 5 pm', 'Sale ends at 6 pm', 'From $84.72'): assert not set(M(line)) & {'total', 'price', 'ready', 'extra'}, (line, M(line))
# “not over” is no “over”; the tax that comes on top is no total; the letters beside a sign say which dollars
one = lambda t: [(l['what'], l['rule'], l['value']) for l in E.limits(t, now)]
for t in ('no more than $90', 'not more than $90', 'not over $90', 'not above $90', '$90 or less', '$90 max', 'without going over $90'): assert one(t) == [('price', 'at most', ('USD', 9000))], (t, one(t))
assert one('not less than $20') == [('price', 'at least', ('USD', 2000))] and one('under $90 plus tax') == [('price', 'under', ('USD', 9000))] and one('under $90 including tax') == [('total', 'under', ('USD', 9000))] and one('under $85 CAD') == [('price', 'under', ('CAD', 8500))]
for t in ('$85.00 CAD', 'CAD $85.00', 'C$85', '85 CAD', 'CAD 85'): assert E.moneys(t)[0][:2] == ('CAD', 8500) and len(E.moneys(t)) == 1, (t, E.moneys(t))
for t in ('Total $89.00 plus tax', 'Total $89.00 before tax', 'Total: $89.00 + tax', 'Total $89.00 excluding tax', 'Price $89.00, tax not included', 'Subtotal $89.00'): assert M(t) == dict(price='$89.00'), (t, M(t))
assert not M('Total savings $20.00')
def judged(text, *lines):
    g = E.Facts()
    for l in lines:
        for w, v in M(l).items(): g.add('offer', 'Shop', w, v, l, s, 1)
    return E.offers(g, E.limits(text, now))[0]
assert judged('under $90 including tax', 'Total $85.00 CAD including tax')['state'] == 'open' and judged('under $90 including tax', 'Total $89.00 plus tax')['state'] == 'open' and judged('not over $90 including tax', 'Total $85.00 including tax')['state'] == 'fits'
assert judged('by 6 pm today', 'Ready for pickup tomorrow by 10 am')['state'] == 'no' and judged('by 6 pm today', 'Ready for pickup by 10 am on Friday')['state'] == 'open' and judged('by 6 pm today', 'Ready for pickup by 5:20 pm today')['state'] == 'fits'
# a figure is a whole one, and a price on a line of its own is known by the line above it
assert E.again(fact('$8', 'Price $8'), 'Price $80')[:2] == ('changed', '$80') and E.again(fact('$80', 'Price $80'), 'Price $80.50')[:2] == ('changed', '$80.50') and E.again(fact('5 left in stock', '5 left in stock'), '15 left in stock')[1] == '15 left in stock'
near = E.beside('$89.00', 'Lark lamp\n$89.00\nAdd'); assert near == 'Lark lamp' and not E.beside('$89.00', 'Lark lamp\n$89.00\nOther\n$89.00') and not E.beside('Price $8', 'x y z\nPrice $8')
assert E.again(dict(fact('$89.00', '$89.00'), near=near), 'Lark lamp\n$69.00\nAdd') == ('changed', '$69.00', '$69.00') and E.again(dict(fact('$89.00', '$89.00'), near=near), 'Lark lamp\n$89.00\nAdd') == ('same',) and E.again(fact('$89.00', '$89.00'), 'Was $89.00 Now $69.00') == ('gone',)
print('EVIDENCE PASS: money, times, limits, offers, changes')
