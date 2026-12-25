"""Files made from a chat hold what they should: no total is counted twice, a PDF is made only when its letters can be shown, and an earlier answer
is written whole. The real render.py and registry.py; no model."""
import os, pathlib, runpy, shutil, sys, tempfile
here = pathlib.Path.cwd()
from openpyxl import load_workbook
from docx import Document
from pypdf import PdfReader

with tempfile.TemporaryDirectory() as t:
    for name in ('render.py', 'registry.py', 'textfile.py'): shutil.copy(here / name, t)
    os.chdir(t); os.mkdir('artifacts')
    render, numeric = runpy.run_path('render.py')['render'], runpy.run_path('registry.py')['numeric_rows']
    def sheet(n, rows):
        render(n, ['xlsx'], dict(title='Costs', paragraphs=['x'], rows=numeric(rows)))
        return [[c.value for c in r] for r in load_workbook('artifacts/Harbor-%d.xlsx' % n).active.rows]
    base = [['Rent', 1200], ['Food', 400]]
    # a total row that the model added is replaced by the sum of the sheet, also when it is added up a little wrong
    for n, label in enumerate(('Total Expenses', 'Total:', 'TOTAL (monthly)', 'Sum', 'Subtotal', 'Grand Total', 'Gesamt')):
        for k, figure in enumerate((1600, 1600.5, 1580)):
            assert sheet(100 + n * 3 + k, [*base, [label, figure]])[1:] == [['Rent', 1200], ['Food', 400], ['Total', '=SUM(B2:B3)']], (label, figure)
    # where it cannot be told, the row stays and no sum is added that would count it twice
    for n, rows in enumerate(([*base, ['Total', 9000]], [['Rent', 1200], ['Subtotal', 1200], ['Food', 400]])):
        got = sheet(200 + n, rows); assert len(got) == len(rows) + 1 and not any(str(r[1]).startswith('=') for r in got), got
    assert sheet(210, [*base, ['Summer clothes', 100]])[-1] == ['Total', '=SUM(B2:B4)']

    # a PDF shows its text, or none is made
    for n, text in enumerate(('東京の港は朝早くから船でにぎわいます。' * 8, '北京是中华人民共和国的首都。', '서울은 한국의 수도입니다.', 'กรุงเทพมหานครเป็นเมืองหลวง', 'Zürich, Ελλάδα, Москва')):
        render(300 + n, ['pdf'], dict(title=text[:12], paragraphs=[text]))
        page = PdfReader('artifacts/Harbor-%d.pdf' % (300 + n)).pages[0]; got = ''.join(page.extract_text().split())
        assert '\x00' not in got and all(c in got for c in set(text) if c.isalpha()), (text, got)
    for n, text in enumerate(('नमस्ते दुनिया', 'שלום עולם', 'مرحبا بالعالم', '\U00013000')):
        try: render(320 + n, ['pdf'], dict(title='x', paragraphs=[text])); raise AssertionError('made: ' + text)
        except RuntimeError as e: assert 'Word document' in str(e), str(e)
        assert not os.path.exists('artifacts/Harbor-%d.pdf' % (320 + n))
    render(330, ['docx'], dict(title='नमस्ते', paragraphs=['नमस्ते दुनिया'])); assert Document('artifacts/Harbor-330.docx').paragraphs[1].text == 'नमस्ते दुनिया'

    # a sign that no letter font holds is written as a word, never as an empty box; tabs and wide gaps stay
    render(340, ['pdf'], dict(title='Ready ✅', paragraphs=['Done ✅ yes ✓ no ❌ arrow → 😀 ★ • – ≤ ₹500 € 🇩🇪 👍🏽', 'make:\n\tcc a.c\na    b & c']))
    got = PdfReader('artifacts/Harbor-340.pdf').pages[0].extract_text()
    assert '\x00' not in got and 'Ready [yes]' in got and all(w in ' '.join(got.split()) for w in ('Done [yes] yes', 'no [no] arrow →', '[grinning face]', '• – ≤ INR 500 €', 'DE', '[thumbs up sign]')), got
    got = got.replace('\u00a0', ' '); assert '    cc a.c' in got and 'a    b & c' in got, repr(got)
    render(342, ['pdf'], dict(title='Keys', paragraphs=['step 1\ufe0f\u20e3 go \ue000 end'])); assert 'step 1 go [sign] end' in PdfReader('artifacts/Harbor-342.pdf').pages[0].extract_text()   # a key around a digit, and a sign of nobody's
    render(341, ['pdf'], dict(title='Plain', paragraphs=['A “quote” – 5 € • done…'])); assert 'A “quote” – 5 € • done…' in PdfReader('artifacts/Harbor-341.pdf').pages[0].extract_text()

    # an earlier answer is written whole, with its lines, and without a heading that it did not have
    title, blocks = runpy.run_path('textfile.py')['document']('Dear **Sam**,\n\n' + '\n\n'.join('Point number %d.' % n for n in range(1, 71)) + '\n\n```\nif x:\n    y()\n```\nBye `now`.')
    assert runpy.run_path('textfile.py')['document']('## Why F#\n\n# Notes ##\n\nUse `#a#` and **`b**c` now**.') == ('Why F#', ['Notes', 'Use #a# and b**c now.'])
    assert title == '' and blocks[0] == 'Dear Sam,' and len(blocks) == 72 and blocks[-1] == 'if x:\n    y()\nBye now.', (title, len(blocks), blocks[-2:])
    render(400, ['pdf', 'docx'], dict(title=title, paragraphs=blocks, whole=True))
    pdf = '\n'.join(p.extract_text() for p in PdfReader('artifacts/Harbor-400.pdf').pages); word = [p.text for p in Document('artifacts/Harbor-400.docx').paragraphs]
    assert word == blocks and all('Point number %d.' % n in pdf for n in range(1, 71)) and 'Bye now.' in pdf and pdf.index('Dear Sam,') < 3, (word[:3], pdf[:200])
    render(401, ['docx'], dict(title='Long', paragraphs=['p%d' % n for n in range(90)])); assert len(Document('artifacts/Harbor-401.docx').paragraphs) == 61   # a plan of the model stays bounded
    os.chdir(here)
print('PASS files made from a chat: totals, letters in a PDF, an earlier answer as it stands')
