"""Every attachment format the app accepts, with made-up files: checked by contents, prepared, and its text read back.
Also the refusals: wrong contents for the name, unsafe names, limits. No model, no network."""
import io, json, os, pathlib, subprocess, sys, tempfile, zipfile
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
work = pathlib.Path(tempfile.mkdtemp(prefix='DENBOXFormats.'))
os.chdir(work)
import attachments as A
src = work / 'src'; src.mkdir()
results = []
def case(name, fn):
    try:
        detail = fn()
        results.append((name, True, detail or ''))
    except Exception as e:
        results.append((name, False, '%s: %s' % (type(e).__name__, e)))
def make(name, data):
    p = src / name; p.write_bytes(data if isinstance(data, bytes) else data.encode()); return p
def good(name, data, kind, expect=None):
    def run():
        p = make(name, data) if data is not None else src / name
        card = A.stage(p, name)
        assert card['kind'] == kind, card['kind']
        f = A.DRAFTS / card['file']
        assert f.is_file() and len(card['sha256']) == 64 and card['mime'] and card['label']
        assert p.read_bytes() == (data if isinstance(data, bytes) else data.encode()) if data is not None else True, 'original changed'
        if kind == 'image':
            assert f.read_bytes()[:8] == b'\x89PNG\r\n\x1a\n' and card['thumb'].startswith('data:image/jpeg')
        if expect:
            text = A.extract(f)
            assert expect in text, text[:200]
        return card['mime']
    case('accepts ' + name, run)
def refused(label, name, data, words, pre=None):
    def run():
        p = pre() if pre else make(name, data)
        before = set(os.listdir(A.DRAFTS)) if A.DRAFTS.exists() else set()
        try: A.stage(p, name)
        except A.Refused as e:
            assert words.lower() in str(e).lower(), str(e)
            left = (set(os.listdir(A.DRAFTS)) if A.DRAFTS.exists() else set()) - before
            assert not left, 'left behind: %s' % left
            return str(e)
        raise AssertionError('was accepted')
    case('refuses ' + label, run)

from PIL import Image
def img(fmt):
    b = io.BytesIO(); Image.new('RGB', (64, 48), (200, 30, 30)).save(b, fmt); return b.getvalue()
PNG, JPG, WEBP = img('PNG'), img('JPEG'), img('WEBP')
good('p.png', PNG, 'image'); good('p.jpg', JPG, 'image'); good('p.jpeg', JPG, 'image'); good('p.webp', WEBP, 'image')
def heic():
    make('h-src.png', PNG)
    r = subprocess.run(['/usr/bin/sips', '-s', 'format', 'heic', str(src / 'h-src.png'), '--out', str(src / 'p.heic')], capture_output=True, timeout=60)
    assert r.returncode == 0 and (src / 'p.heic').is_file(), 'this Mac could not write a HEIC test picture'
    card = A.stage(src / 'p.heic', 'p.heic')
    assert card['kind'] == 'image' and (A.DRAFTS / card['file']).read_bytes()[:4] == b'\x89PNG'
    assert not list(A.DRAFTS.glob('*-heic.png')), 'temporary conversion file left behind'
case('accepts p.heic (converted by macOS)', heic)
def pdf():
    from reportlab.pdfgen import canvas
    b = io.BytesIO(); c = canvas.Canvas(b); c.drawString(72, 720, 'Tide table for Juniper harbour'); c.save(); return b.getvalue()
good('d.pdf', pdf(), 'pdf', 'Juniper harbour')
def pdf_with(user, owner):
    from pypdf import PdfReader, PdfWriter
    w = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf()))); w.encrypt(user, owner); b = io.BytesIO(); w.write(b); return b.getvalue()
good('restricted.pdf', pdf_with('', 'synthetic-owner'), 'pdf', 'Juniper harbour')            # restrictions only: opens without a password
refused('PDF that needs a password', 'locked.pdf', pdf_with('synthetic-user', 'synthetic-owner'), 'needs a password')
refused('PDF cut off after its first bytes', 'cut.pdf', pdf()[:150], 'damaged')
refused('PDF header followed by other bytes', 'junk.pdf', b'%PDF-1.7\n' + os.urandom(4000), 'damaged')
def docx():
    import docx as D
    d = D.Document(); d.add_paragraph('Quarterly note about Juniper'); b = io.BytesIO(); d.save(b); return b.getvalue()
good('d.docx', docx(), 'office', 'Juniper')
def xlsx():
    import openpyxl
    w = openpyxl.Workbook(); w.active['A1'] = 'Juniper'; w.active['B1'] = 42; b = io.BytesIO(); w.save(b); return b.getvalue()
good('s.xlsx', xlsx(), 'office', 'Juniper')
good('t.txt', 'plain Juniper text', 'text', 'Juniper'); good('t.md', '# Juniper\n', 'text', 'Juniper')
good('t.csv', 'room,seats\nJuniper,8\n', 'text', 'Juniper,8'); good('t.json', json.dumps({'room': 'Juniper'}), 'text', 'Juniper')
good('t.py', 'print("Juniper")\n', 'text', 'Juniper'); good('bom.txt', b'\xef\xbb\xbfJuniper', 'text', 'Juniper')
good('unicode-東京.txt', 'café 東京', 'text', '東京')

refused('text named .png', 'x.png', 'not a picture', 'do not match')
refused('PNG named .jpg', 'x.jpg', PNG, 'do not match')
refused('text named .pdf', 'x.pdf', 'hello', 'do not match')
refused('a plain zip named .docx', 'x.docx', (lambda b: (zipfile.ZipFile(b, 'w').writestr('a.txt', 'x'), b.getvalue())[1])(io.BytesIO()), 'do not match')
refused('a Word file named .xlsx', 'x.xlsx', docx(), 'do not match')
def rezip(data, part, new):
    o = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as z, zipfile.ZipFile(o, 'w') as y:
        for i in z.infolist(): y.writestr(i, new if i.filename == part else z.read(i))
    return o.getvalue()
refused('a Word file whose text part is broken', 'broken.docx', rezip(docx(), 'word/document.xml', b'<w:document><broken'), 'damaged')
refused('an Excel file whose sheet is broken', 'broken.xlsx', rezip(xlsx(), 'xl/worksheets/sheet1.xml', b'<worksheet><oops'), 'damaged')
refused('a Word file cut off half way', 'cut.docx', docx()[:len(docx()) // 2], 'damaged')
refused('a password-protected or old-format Word file', 'old.docx', bytes.fromhex('d0cf11e0a1b11ae1') + bytes(3000), 'needs a password')
refused('a program named .txt', 'x.txt', b'\xcf\xfa\xed\xfe\x07\x00\x00\x01' + b'\x00' * 64, 'not plain text')
refused('text whose letters cannot be told', 'l.txt', bytes(range(0x81, 0xff)) * 3, 'not UTF-8')
refused('broken JSON', 'b.json', '{"a": ', 'mistake')
refused('an empty file', 'e.txt', b'', 'empty')
refused('a kind that is not allowed (.exe)', 'x.exe', b'MZ' + b'\x00' * 64, 'cannot be attached')
refused('a shell script kind (.command)', 'x.command', '#!/bin/sh\n', 'cannot be attached')
refused('no extension', 'README', 'text', 'cannot be attached')
def link():
    make('real.txt', 'secret'); p = src / 'link.txt'; p.symlink_to(src / 'real.txt'); return p
refused('a symbolic link', 'link.txt', None, 'not a regular file', pre=link)
refused('a folder', 'dir.txt', None, 'not a regular file', pre=lambda: (src / 'dir.txt').mkdir() or src / 'dir.txt')
def manyzip():
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        z.writestr('[Content_Types].xml', '<x/>'); z.writestr('word/document.xml', '<x/>')
        for i in range(5001): z.writestr('word/f%d' % i, '')
    return b.getvalue()
refused('a document with more than 5,000 parts', 'many.docx', manyzip(), 'unusually large')
def bigzip():
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', '<x/>'); z.writestr('word/document.xml', b'0' * 151_000_000)
    return b.getvalue()
refused('a small document that unpacks to over 150 MB', 'bomb.docx', bigzip(), 'unusually large')
def pixels():
    old = A.MAX_PIXELS; A.MAX_PIXELS = 1000
    try: refusedcall = A.stage(make('big.png', PNG), 'big.png')
    except A.Refused as e: return str(e)
    finally: A.MAX_PIXELS = old
    raise AssertionError('accepted')
case('refuses a picture over the pixel limit', pixels)
def size():
    old = A.MAX_BYTES; A.MAX_BYTES = 10
    try: A.stage(make('long.txt', 'x' * 100), 'long.txt')
    except A.Refused as e: assert '50 MB' in str(e); return str(e)
    finally: A.MAX_BYTES = old
    raise AssertionError('accepted')
case('refuses a file over the size limit', size)
def traversal():
    p = make('t2.txt', 'inside')
    for name in ('../../escape.txt', '/etc/passwd.txt', '..\\..\\win.txt', 'a/b/../../../c.txt'):
        card = A.stage(p, name)
        f = (A.DRAFTS / card['file']).resolve()
        assert f.parent == A.DRAFTS.resolve(), f
        assert '/' not in card['name'], card['name']
    assert not (work.parent / 'escape.txt').exists() and not (work / 'escape.txt').exists()
case('a name with ../ or a full path stays inside the drafts folder', traversal)
def nocode():
    p = make('run.py', 'import pathlib\npathlib.Path("EXECUTED").write_text("x")\n')
    card = A.stage(p, 'run.py'); A.extract(A.DRAFTS / card['file'])
    assert not pathlib.Path('EXECUTED').exists() and not (A.DRAFTS / card['file']).stat().st_mode & 0o111
case('attached code is copied without execute permission and is not run', nocode)
def limit():
    card = A.stage(make('long2.txt', 'y' * 60_000), 'long2.txt')
    assert len(A.extract(A.DRAFTS / card['file'])) == A.TEXT_LIMIT
case('a long text is cut to the text limit for the model', limit)

bad = 0
for name, ok, detail in results:
    print(('PASS  ' if ok else 'FAIL  ') + name + ('' if ok else ' | ' + detail)); bad += not ok
print('\nattachment formats: %d passed, %d failed, %d total' % (len(results) - bad, bad, len(results)))
import shutil; shutil.rmtree(work, ignore_errors=True)
sys.exit(1 if bad else 0)
