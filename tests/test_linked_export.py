"""The files of Linked Artifacts (linked_export.py): read back with python-docx, openpyxl and python-pptx, the XLSX formulas worked
out again by a small evaluator written here. Made-up drafts; no files of the owner, no model."""
import base64, decimal, hashlib, html.parser, io, pathlib, re, runpy, zipfile
import xml.etree.ElementTree as ET
import docx, openpyxl, pptx

here = pathlib.Path(__file__).resolve().parent.parent
C = runpy.run_path(str(here / 'linked_core.py')); X = runpy.run_path(str(here / 'linked_export.py'))
D = decimal.Decimal
MAKE = [X[n] for n in ('invitation_docx', 'invitation_html', 'budget_xlsx', 'slides_pptx')]


# ---- a spreadsheet's arithmetic, for the functions the budget uses ----

def evaluate(book):
    """{(sheet, cell): value} of every cell, formulas worked out from the inputs alone. A blank cell is None and counts as 0."""
    done = {}

    def cell(sheet, name):
        if (sheet, name) not in done:
            v = book[sheet][name].value
            if isinstance(v, str) and v.startswith('=') and book[sheet][name].data_type == 'f': v = formula(sheet, v[1:])
            elif isinstance(v, (int, float)): v = D(str(v))
            done[sheet, name] = v
        return done[sheet, name]

    def formula(sheet, text):
        tokens = re.findall(r'"[^"]*"|(?:\w+!)?\$?[A-Z]+\$?\d+(?::\$?[A-Z]+\$?\d+)?|[A-Z]+(?=\()|\d+|<>|<=|>=|[-+*/(),=<>]', text)
        assert ''.join(tokens) == text, text
        k = [0]
        def peek(): return tokens[k[0]] if k[0] < len(tokens) else None
        def take(want=None):
            t = peek(); assert want is None or t == want, (text, t, want); k[0] += 1; return t
        def number(v): assert not isinstance(v, str) or v == '', (text, v); return D(0) if v in (None, '') else v

        def compare():
            a = add()
            if peek() in ('=', '<>', '<', '<=', '>', '>='):
                op = take(); b = add()
                if op in ('=', '<>'): return ((('' if a is None else a) == ('' if b is None else b)) == (op == '='))
                a, b = number(a), number(b)
                return {'<': a < b, '<=': a <= b, '>': a > b, '>=': a >= b}[op]
            return a

        def add():
            a = times()
            while peek() in ('+', '-'):
                op = take(); b = times(); a = number(a) + number(b) if op == '+' else number(a) - number(b)
            return a

        def times():
            a = atom()
            while peek() in ('*', '/'):
                op = take(); b = atom(); a = number(a) * number(b) if op == '*' else number(a) / number(b)
            return a

        def atom():
            t = take()
            if t == '(': v = compare(); take(')'); return v
            if t[0] == '"': return t[1:-1]
            if t.isdigit(): return D(t)
            if peek() == '(' and t.isalpha(): return call(t)
            at = t.split('!')[-1].replace('$', ''); on = t.split('!')[0] if '!' in t else sheet
            if ':' not in at: return cell(on, at)
            (c1, r1), (c2, r2) = (re.match(r'([A-Z]+)(\d+)', p).groups() for p in at.split(':'))
            assert c1 == c2
            return [cell(on, c1 + str(r)) for r in range(int(r1), int(r2) + 1)]

        def skip():
            depth = 0
            while depth or peek() not in (',', ')'):
                t = take(); depth += (t == '(') - (t == ')')

        def call(name):
            take('(')
            if name == 'IF':
                test = compare(); take(',')
                if test: v = compare(); take(','); skip()
                else: skip(); take(','); v = compare()
                take(')'); return v
            args = [compare()]
            while peek() == ',': take(); args.append(compare())
            take(')')
            flat = [v for a in args for v in (a if isinstance(a, list) else [a])]
            if name == 'COUNT': return D(sum(isinstance(v, D) for v in flat))
            if name == 'ROUND': return number(args[0]).quantize(D(1).scaleb(-int(args[1])), decimal.ROUND_HALF_UP)
            if name == 'ROUNDUP': return number(args[0]).quantize(D(1).scaleb(-int(args[1])), decimal.ROUND_UP)
            same = lambda v, want: isinstance(v, D) and (v >= 0 if want == '>=0' else v < 0) if want in ('>=0', '<0') else ('' if v is None else v) == want
            if name == 'ROWS': return D(len(args[0]))
            if name == 'COUNTIF': return D(sum(same(v, args[1]) for v in args[0]))
            if name == 'COUNTIFS': return D(sum(all(same(args[i][n], args[i + 1]) for i in range(0, len(args), 2)) for n in range(len(args[0]))))
            if name == 'SUMIF': return sum((number(v) for c, v in zip(args[0], args[2]) if same(c, args[1])), D(0))
            raise AssertionError('not known: ' + name)

        v = compare(); assert peek() is None, text
        return v

    return {(s.title, c.coordinate): cell(s.title, c.coordinate) for s in book.worksheets for row in s.iter_rows() for c in row}


def books(data):
    return openpyxl.load_workbook(io.BytesIO(data)), openpyxl.load_workbook(io.BytesIO(data), data_only=True)


def budget(data):
    """{label: (worked out here, cached in the file)} of the Budget sheet, after checking that the two agree."""
    formulas, cached = books(data); worked = evaluate(formulas); out = {}
    for row in range(2, formulas['Budget'].max_row + 1):
        at = 'B%d' % row
        assert formulas['Budget'][at].data_type == 'f', at
        here_, there = worked['Budget', at], cached['Budget'][at].value
        if isinstance(there, (int, float)): there = D(str(there))
        assert (None if here_ == '' else here_) == (None if there == '' else there), (formulas['Budget']['A%d' % row].value, here_, there)
        out[formulas['Budget']['A%d' % row].value] = None if there == '' else there
    return out


def reworked(data, **inputs):
    """The budget after someone types other inputs into the spreadsheet."""
    formulas, _ = books(data)
    for at, v in inputs.items(): formulas['Inputs'][at] = v
    worked = evaluate(formulas)
    return {formulas['Budget']['A%d' % r].value: worked['Budget', 'B%d' % r] for r in range(2, formulas['Budget'].max_row + 1)}


class Page(html.parser.HTMLParser):
    def __init__(self, data):
        super().__init__(); self.tags, self.attrs, self.text = [], [], {}; self.at = None
        self.feed(data.decode('utf-8'))
    def handle_starttag(self, tag, attrs): self.tags.append(tag); self.attrs += attrs; self.at = tag
    def handle_data(self, data): self.text[self.at] = self.text.get(self.at, '') + data


def slides(data):
    deck = pptx.Presentation(io.BytesIO(data))
    return [[s.text_frame.text for s in slide.shapes if s.has_text_frame] for slide in deck.slides]


def entries(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.testzip() is None
        for info in z.infolist():
            assert info.date_time == (1980, 1, 1, 0, 0, 0) and not info.comment and not info.extra
            ET.fromstring(z.read(info))
        return {i.filename: z.read(i).decode('utf-8') for i in z.infolist()}


def refused(what):
    try: what()
    except ValueError as e: return str(e)
    raise AssertionError('not refused')


SECRETS = ('SECRETFILE.txt', 'SECRETCOSTS.csv', '/Users/someone', 'SECRETQUOTE', 'SECRETBRANCH', 'SECRETPROMPT', 'SECRETNOTE')
ref = lambda s, line, quote: {'source': s, 'line': line, 'col': None, 'quote': quote, 'text': quote + ' SECRETQUOTE'}


def draft(currency, fields, costs):
    return {'currency': currency, 'sources': [{'key': 's1', 'name': 'SECRETFILE.txt', 'path': '/Users/someone/SECRETFILE.txt'}, {'key': 's2', 'name': 'SECRETCOSTS.csv'}],
            'fields': {k: {'ref': ref('s1', 1, str(v)), **({'value': v} if not isinstance(v, dict) else v)} for k, v in fields.items()},
            'costs': [{'label': i, 'basis': b, 'value': a, 'ref': ref('s2', n, str(a))} for n, (i, b, a) in enumerate(costs, 2)]}


USD = {'code': 'USD', 'sign': '$', 'places': 2}
state = C['build'](draft(USD, {'title': 'Lantern <Supper> & "Friends"', 'date': 'Saturday', 'time': '7 PM', 'count': '16', 'price': '18',
                               'pinned': 'Come as you are.'}, [('Dinner', 'per_head', '7'), ('Roof rental', 'once', '90')]))
role = {f['role']: i for i, f in state['fields'].items()}

# 1. All four open in their readers, with the accepted values
docx_, page_, xlsx_, pptx_ = (make(state) for make in MAKE)
words = [p.text for p in docx.Document(io.BytesIO(docx_)).paragraphs]
assert words == ['Lantern <Supper> & "Friends"', 'Saturday at 7 PM', 'A table for 16 people', '$18 each', 'Come as you are.'], words
runs = [p.runs[0] for p in docx.Document(io.BytesIO(docx_)).paragraphs]
assert runs[0].font.name == 'Georgia' and str(runs[0].font.color.rgb) == '7A3B2E' and runs[-1].italic
p = Page(page_)
assert p.text['h1'] == words[0] == p.text['title'] and all(w in page_.decode() for w in ('$18 each', 'Come as you are.'))
assert not {'script', 'img', 'link', 'a', 'iframe', 'supper'} & set(p.tags) and not any(n in ('src', 'href') for n, _ in p.attrs)
policy = next(v for n, v in p.attrs if n == 'content' and "default-src 'none'" in v)
assert base64.b64encode(hashlib.sha256(p.text['style'].encode()).digest()).decode() in policy and '@media print' in p.text['style']
values = budget(xlsx_)
assert values['Ticket revenue'] == 288 and values['Total cost'] == 202 and values['Projected surplus'] == 86 and values['Minimum tickets to cover costs'] == 9, values
formulas, cached = books(xlsx_)
assert formulas.sheetnames == ['Inputs', 'Budget'] and cached['Inputs']['B2'].value == 16 and formulas['Budget']['B2'].value.startswith('=')
assert formulas['Budget']['B4'].number_format == '"$"#,##0.00'
text = slides(pptx_)
assert len(text) == 3 and all(len(s) == 2 for s in text) and 'Ticket revenue: $288' in text[1][1] and 'Projected surplus: $86' in text[2][1], text

# 2. The formulas still work when the inputs are edited in the spreadsheet
v = reworked(xlsx_, B2=24)
assert (v['Ticket revenue'], v['Total cost'], v['Projected surplus'], v['Minimum tickets to cover costs']) == (432, 258, 174, 9), v
assert reworked(xlsx_, B2=24, B3=15)['Minimum tickets to cover costs'] == 12
assert reworked(xlsx_, B3=7)['Minimum tickets to cover costs'] == 'No break-even' and reworked(xlsx_, B3=7, B7=0)['Minimum tickets to cover costs'] == 0
for spoiled in (dict(C7=None), dict(C7='maybe'), dict(B7='TBC'), dict(B7=None)):   # a cost that cannot be counted is never left out of the sum in silence
    v = reworked(xlsx_, **spoiled); assert v['Total cost'] in (None, '') and v['Projected surplus'] in (None, '') and v['Minimum tickets to cover costs'] in (None, ''), (spoiled, v)
v = reworked(xlsx_, A7=None, B7=None, C7=None); assert v['Total cost'] == 112   # a row that was emptied whole counts for nothing
v = reworked(xlsx_, B3=5, B7=0); assert v['Minimum tickets to cover costs'] == 'No break-even', v   # each ticket loses, also when nothing is paid once
v = reworked(xlsx_, B6=None)
assert v['Cost per person'] == v['Total cost'] == v['Projected surplus'] == v['Minimum tickets to cover costs'] == '' and v['Fixed costs'] == 90 and v['Ticket revenue'] == 288, v

# 3. A document that is out of date is saved as it was accepted
later, _ = C['change'](state, [{'kind': 'set', 'id': role['count'], 'value': '24'}], {})
assert [make(later) for make in MAKE] == [docx_, page_, xlsx_, pptx_]
some = C['accept'](later, ['a2'])
assert budget(X['budget_xlsx'](some))['Total cost'] == 258 and slides(X['slides_pptx'](some)) == text

# 4. Nothing of the sources, their names, the history or the maker goes into a file; the same state gives the same bytes
state['fields'][role['price']]['original'] = {'value': '99123', 'ref': ref('s1', 1, 'SECRETNOTE')}
state.update(branch='SECRETBRANCH', prompt='SECRETPROMPT')
assert [make(state) for make in MAKE] == [docx_, page_, xlsx_, pptx_]
for data in (docx_, xlsx_, pptx_):
    files = entries(data)
    assert not any(n.startswith('docProps') for n in files)
    assert not [s for s in (*SECRETS, '99123') for body in files.values() if s in body]
assert not [s for s in SECRETS if s.encode() in page_]

# 5. Words that look like formulas stay words; another script, another currency, no break-even, a shortfall
NPR = {'code': 'NPR', 'sign': 'NPR', 'places': 2}
other = C['build'](draft(NPR, {'title': 'हिमाल Pottery Morning', 'date': '12 March 2027', 'time': '10:00', 'count': {'value': '30', 'unit': 'attendees'}, 'price': '500'},
                         [('=HYPERLINK("http://example.invalid","x")\x07', 'per_head', '450'), ('Tea', 'per_head', '120'),
                          ('Studio hire', 'once', '6000'), ('Instructor', 'once', '9000')]))
data = X['budget_xlsx'](other); formulas, _ = books(data)
assert formulas['Inputs']['A6'].value == '=HYPERLINK("http://example.invalid","x")' and formulas['Inputs']['A6'].data_type != 'f'
assert formulas['Budget']['A5'].data_type != 'f' and not any('HYPERLINK' in f for f in re.findall('<f>(.*?)</f>', ''.join(entries(data).values())))
v = budget(data)
assert (v['Ticket revenue'], v['Total cost'], v['Minimum tickets to cover costs']) == (15000, 32100, 'No break-even'), v
assert reworked(data, B3=570)['Minimum tickets to cover costs'] == 'No break-even'
v = reworked(data, B3=1000); assert v['Projected surplus'] == -2100 and v['Minimum tickets to cover costs'] == 35
assert docx.Document(io.BytesIO(X['invitation_docx'](other))).paragraphs[0].text == 'हिमाल Pottery Morning'
assert 'हिमाल'.encode() in X['invitation_html'](other) and 'Tickets needed to cover costs: No break-even' in slides(X['slides_pptx'](other))[2][1]

# 6. A missing value: no document that needs it, and a blank in the spreadsheet, never 0
gap = C['build'](draft(NPR, {'title': 'Morning', 'date': '12 March 2027', 'count': '30'}, [('Clay', 'per_head', '450'), ('Hire', 'once', '6000')]))
for name in ('invitation_docx', 'invitation_html', 'slides_pptx'): assert 'price' in refused(lambda: X[name](gap))
data = X['budget_xlsx'](gap); formulas, cached = books(data); v = budget(data)
assert formulas['Inputs']['B3'].value is None and v['Ticket price'] is None and v['Ticket revenue'] is None and v['Projected surplus'] is None
assert v['Total cost'] == 19500 and v['Minimum tickets to cover costs'] is None, v
v = reworked(data, B3=1000); assert v['Ticket revenue'] == 30000 and v['Minimum tickets to cover costs'] == 11, v
unsure = C['build'](draft(USD, {'count': '10', 'price': '5'}, [('Food', None, '2')]))
v = budget(X['budget_xlsx'](unsure)); assert v['Ticket revenue'] == 50 and v['Cost per person'] is None and v['Fixed costs'] is None and v['Total cost'] is None, v
data = X['budget_xlsx'](C['build'](draft(USD, {'count': '10', 'price': '5'}, [])))
formulas, cached = books(data); worked = evaluate(formulas)
rows = {formulas['Budget']['A%d' % r].value: (formulas['Budget']['B%d' % r].value, cached['Budget']['B%d' % r].value) for r in range(2, formulas['Budget'].max_row + 1)}
assert rows['Cost per person'] == rows['Fixed costs'] == (None, None) and cached['Budget']['B4'].value == 50, rows
assert worked['Budget', 'B7'] == worked['Budget', 'B9'] == '', rows

print('PASS test_linked_export')
