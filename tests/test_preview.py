"""The side panel's view of a file: large files are shown in part, quickly, and say so. Files made here; no model."""
import os, pathlib, runpy, sys, tempfile, time
sys.dont_write_bytecode = True; os.chdir(pathlib.Path(__file__).resolve().parents[1]); preview = runpy.run_path('preview.py')['preview']
from docx import Document; from openpyxl import Workbook
with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t); b = Workbook(write_only=True); s = b.create_sheet(); [s.append([i, 'Row %d' % i, None, i * 2, '<b>x</b>']) for i in range(30000)]; b.save(t / 'large.xlsx')
    at = time.monotonic(); page = preview(t / 'large.xlsx').decode(); took = time.monotonic() - at
    assert 'Row 999<' in page and 'Row 1000<' not in page and 'first 1,000 rows' in page, page[-300:]; assert 'None' not in page and '<b>x' not in page; assert took < 3, took
    b = Workbook(); [b.active.append(['Pen', i]) for i in range(1000)]; b.save(t / 'small.xlsx'); page = preview(t / 'small.xlsx').decode(); assert page.count('<tr>') == 1000 and 'This preview shows' not in page
    d = Document(); d.add_heading('Report'); [d.add_paragraph('Line %d.' % i) for i in range(1500)]; d.save(t / 'long.docx'); page = preview(t / 'long.docx').decode(); assert 'Report' in page and 'Line 900.' in page and 'Line 1400.' not in page and 'This preview shows' in page
    d = Document(); d.add_paragraph('Hello'); r = d.add_table(1, 2).rows[0].cells; r[0].text, r[1].text = 'a', 'b'; d.save(t / 'short.docx'); page = preview(t / 'short.docx').decode(); assert 'Hello' in page and '<td>a</td><td>b</td>' in page and 'This preview shows' not in page
print('PASS the view of a file, large ones in part (%.2f s for 30,000 rows)' % took)
