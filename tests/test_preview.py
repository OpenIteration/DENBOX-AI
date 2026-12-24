"""The side panel's view of a file: large files are shown in part, quickly, and say so. Files made here; no model."""
import os, pathlib, runpy, sys, tempfile, time
sys.dont_write_bytecode = True; os.chdir(pathlib.Path(__file__).resolve().parents[1]); preview = runpy.run_path('preview.py')['preview']
from docx import Document; from openpyxl import Workbook
with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t); b = Workbook(write_only=True); s = b.create_sheet(); [s.append([i, 'Row %d' % i, None, i * 2, '<b>x</b>']) for i in range(30000)]; b.save(t / 'large.xlsx')
    at = time.monotonic(); page = preview(t / 'large.xlsx').decode(); took = time.monotonic() - at
    assert 'Row 999<' in page and 'Row 1000<' not in page and 'first 1,000 rows' in page, page[-300:]; assert 'None' not in page and '<b>x' not in page; assert took < 3, took
    b = Workbook(); [b.active.append(['Pen', i]) for i in range(1000)]; b.save(t / 'small.xlsx'); page = preview(t / 'small.xlsx').decode(); assert page.count('<tr>') == 1000 and 'This preview shows' not in page
    # one formatted empty cell far to the right is a few bytes in the file and must be little in the preview; columns beyond 100 are left out and it is said
    b = Workbook(); [b.active.append([i, 'x', i]) for i in range(1000)]; b.active['XFD1'].style = 'Good'; b.save(t / 'far.xlsx'); page = preview(t / 'far.xlsx').decode(); assert len(page) < 100_000 and page.count('<tr>') == 1000 and 'This preview shows' not in page, len(page)
    b = Workbook(); b.active.append(list(range(300))); b.save(t / 'wide.xlsx'); page = preview(t / 'wide.xlsx').decode(); assert page.count('<td>') == 100 and 'first 100 columns' in page
    b = Workbook(); [b.active.append(['y' * 200] * 50) for i in range(1000)]; b.save(t / 'full.xlsx'); page = preview(t / 'full.xlsx').decode(); assert len(page) < 2_000_000 and 'This preview shows' in page
    # a total saved as a formula without its result, as in the spreadsheets this app makes, shows the number
    b = Workbook(); [b.active.append(r) for r in (['Item', 'Value'], ['Pens', 2.5], ['Paper', 4], ['Total', '=SUM(B2:B3)'], ['Other', '=B2*2'])]; b.save(t / 'sum.xlsx'); page = preview(t / 'sum.xlsx').decode()
    assert '<td>Total</td><td>6.5</td>' in page and '<td>Other</td><td>=B2*2</td>' in page, page
    # a total above rows that are not worked out stays a formula; one above totals that are is worked out after them or left, never too small
    b = Workbook(); [b.active.append(r) for r in (['Total', '=SUM(B2:B3)'], ['Pens', '=1+1'], ['Paper', 4])]; b.save(t / 'ahead.xlsx'); page = preview(t / 'ahead.xlsx').decode()
    assert '<td>Total</td><td>=SUM(B2:B3)</td>' in page, page
    d = Document(); d.add_heading('Report'); [d.add_paragraph('Line %d.' % i) for i in range(1500)]; d.save(t / 'long.docx'); page = preview(t / 'long.docx').decode(); assert 'Report' in page and 'Line 900.' in page and 'Line 1400.' not in page and 'This preview shows' in page
    d = Document(); d.add_paragraph('Hello'); r = d.add_table(1, 2).rows[0].cells; r[0].text, r[1].text = 'a', 'b'; d.save(t / 'short.docx'); page = preview(t / 'short.docx').decode(); assert 'Hello' in page and '<td>a</td><td>b</td>' in page and 'This preview shows' not in page
print('PASS the view of a file, large ones in part (%.2f s for 30,000 rows)' % took)
