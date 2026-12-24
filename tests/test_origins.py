"""package/origins.py and package/replaced.py: a small made-up runtime, then one thing wrong at a time: each must stop the build, and be named. Then the three pieces of the app's own.
With the built runtime also the real one: what it says of itself, a real JPEG through Pillow and reportlab, and a page with a picture through pypdf."""
import io, json, os, pathlib, runpy, shutil, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[1]; O = runpy.run_path(str(ROOT / 'package/origins.py')); R = runpy.run_path(str(ROOT / 'package/replaced.py')); failed = 0
def check(name, r):
    global failed; failed += r is not True; print('ok  ' if r is True else 'FAIL', name, '' if r is True else '| %s' % str(r)[:400])
with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t); sp = 'lib/python3.12/site-packages/'
    def write(b, f, s=''): p = b / 'runtime' / sp / f; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(s)
    base = t / 'base'; (base / 'licences').mkdir(parents=True)
    for f, s in {'mlx_vlm/models/good/__init__.py': '# Adapted from https://github.com/someone/good\nx = 1\n', 'mlx_vlm/models/__init__.py': '', 'mlx_vlm/models/bad/__init__.py': 'x = 1\n', 'mlx_vlm/speculative/drafters/draft.py': '', 'mlx_lm/models/text.py': '"""Text."""\n',
                 'mlx_audio/__init__.py': '', 'mlx_audio/dsp.py': '', 'mlx_audio/tts/__init__.py': '', 'transformers/__init__.py': '', 'transformers/modeling_utils.py': 'import torch\n', 'transformers/tokenization_x.py': 'import re\n', 'transformers/models/a/__init__.py': '',
                 'transformers/models/a/modeling_a.py': 'from ...modeling_utils import B\n', 'transformers/models/a/modular_a.py': 'x = 1\n', 'transformers/models/a/processing_a.py': 'import torch\n', 'transformers/models/a/late_a.py': 'def f():\n    import torch\n',
                 'transformers/models/a/try_a.py': 'try:\n    import torch\nexcept ImportError: torch = None\n', 'pypdf/generic/_image_inline.py': 'A = 1\n\n\n# from elsewhere\n# two lines\ndef is_followed_by_binary_data(stream, length=10):\n    return 7\n\n\ndef after(): return 2\n'}.items(): write(base, f, s)
    kind = dict(origin='someone', licence='MIT'); lists = dict(only={'mlx_audio': ['__init__.py', 'dsp.py']}, kinds={'mlx_vlm/models/good': kind, 'mlx_vlm/speculative/drafters/draft': kind, 'mlx_lm/models/text': kind}, projects={}, looked_at=sorted(O['said'](base / 'runtime' / sp)))
    save = lambda b, d: (b / 'licences/origins.json').write_text(json.dumps(d)); save(base, lists); (base / 'licences/index.json').write_text(json.dumps(dict(left_out=[dict(what='Bad', paths=['mlx_vlm/models/bad']), dict(what='Tk', paths=[], runtime=['lib/tk9*'])]))); (base / 'runtime/lib/tk9.0').mkdir()
    O['remove'].__globals__['gone'].__defaults__ = (base,); n = O['remove'](base / 'runtime'); left = sorted(str(p.relative_to(base / 'runtime' / sp)) for p in (base / 'runtime' / sp / 'transformers').rglob('*.py'))
    check('what is on the list goes, the rest stays', n == 6 and left == ['transformers/__init__.py', 'transformers/models/a/__init__.py', 'transformers/models/a/late_a.py', 'transformers/models/a/processing_a.py', 'transformers/models/a/try_a.py', 'transformers/tokenization_x.py'] and not (base / 'runtime/lib/tk9.0').exists() or (n, left))
    s = (base / 'runtime' / sp / 'pypdf/generic/_image_inline.py').read_text(); check('a replaced piece says so, what stands around it stays, and its old remark goes', s.startswith('A = 1\n\n\n# Changed by DENBOX AI') and 'from elsewhere' not in s and 'return 7' not in s and s.endswith('\n\n\ndef after(): return 2\n') or s)
    check('a second time changes nothing', O['remove'](base / 'runtime') == 0 and (base / 'runtime' / sp / 'pypdf/generic/_image_inline.py').read_text() == s); check('then nothing is wrong', O['problems'](base / 'runtime', base) == [] or O['problems'](base / 'runtime', base))
    cases = {'a new kind of model': (lambda b: write(b, 'mlx_vlm/models/new/__init__.py'), ['new model code without a known origin: mlx_vlm/models/new']),
             'a new kind in mlx-lm': (lambda b: write(b, 'mlx_lm/models/new.py'), ['new model code without a known origin: mlx_lm/models/new']),
             'a kind that went': (lambda b: shutil.rmtree(b / 'runtime' / sp / 'mlx_vlm/models/good'), ['listed, but not in the app: mlx_vlm/models/good']),
             'a kind without a licence': (lambda b: save(b, dict(lists, kinds=dict(lists['kinds'], **{'mlx_lm/models/text': dict(origin='x', licence='')}))), ['no origin or licence named: mlx_lm/models/text']),
             'a part that was left out': (lambda b: write(b, 'mlx_vlm/models/bad/__init__.py'), ['left out on purpose, but in the app: Bad (mlx_vlm/models/bad)', 'new model code without a known origin: mlx_vlm/models/bad']),
             'a file of a package of which the app needs few': (lambda b: write(b, 'mlx_audio/stt.py'), ['left out on purpose, but in the app: of mlx_audio the app needs 2 files (mlx_audio/stt.py)']),
             'a file that needs PyTorch': (lambda b: write(b, 'transformers/models/a/modeling_a.py', 'import torch\n'), ['left out on purpose, but in the app: needs PyTorch, which the app does not have (transformers/models/a/modeling_a.py)']),
             'the piece of the package itself': (lambda b: write(b, 'pypdf/generic/_image_inline.py', 'def is_followed_by_binary_data(stream, length=10):\n    return 7\n'), ['not replaced by the own version: pypdf/generic/_image_inline.py'])}
    for name, words in {'port': '# Port of Someone\'s model\n', 'two lines': '# This was adapted\n# from the code of someone\n', 'docstring': '"""Ported from https://github.com/x/y"""\n', 'inside a function': 'def f():\n    x = 1  # copied from the project y\n', 'licence': '# Released under CC-BY-NC 4.0\n', 'AGPL': 'X = "AGPL-3.0"\n', 'a link to a file': '# https://github.com/x/y/blob/main/z.py\n'}.items():
        cases['words: ' + name] = (lambda b, words=words: write(b, 'mlx_vlm/models/good/more.py', words), 'nobody has looked at this yet: mlx_vlm/models/good/more.py')
    cases['a changed licence file'] = (lambda b: write(b, 'pypdf/LICENSE', 'other terms'), 'nobody has looked at this yet: pypdf/LICENSE')
    for i, (name, (spoil, want)) in enumerate(cases.items()):
        b = t / str(i); shutil.copytree(base, b); spoil(b); got = O['problems'](b / 'runtime', b); check(name + ' stops the build', got == want if isinstance(want, list) and got == want else len(got) >= 1 and all(g.startswith(want) for g in got) if isinstance(want, str) else got)
    b = t / 'same'; shutil.copytree(base, b); write(b, 'mlx_vlm/models/good/moved.py', 'y = 2\n\n\n\n#   adapted FROM https://github.com/someone/good\n'); check('words that were looked at may move', O['problems'](b / 'runtime', b) == [] or O['problems'](b / 'runtime', b))
# ---- the three pieces
def after(data):   # called as pypdf calls it: the spaces after EI and the first sign behind them are read already
    f = io.BytesIO(b'0 EI ' + data); f.seek(5); c = f.read(1)
    while c and c in b' \n\r\t\0': c = f.read(1)
    at = f.tell(); r = R['is_followed_by_binary_data'](f); return r if f.tell() == at else 'moved'
page = [b'', b' ', b'\n', b'Q', b'\nQ\n', b' Q q 1 0 0 1 0 0 cm', b'\r\nEMC', b' BT /F1 12 Tf (a) Tj ET', b' /Im1 Do', b' /Span<</MCID 0>>BDC', b' 1 0 0 rg', b' -.5 0 l', b' +1. 2 m', b' [3 5] 0 d', b' [] 0 d', b' % remark', b' f*\n', b" W* n", b' BI /W 1', b'\x00Q', b'\x0cS\n', b'EMC\n', b' 0.5 g', b' T* ', b' h S']
other = [b'\xff\xd8\xff', b' \x01\x02\x03', b'\nQ\x80\x81', b' 12\xfe4', b' /\x01', b'abc def', b' Qx', b' I ', b' [\xff', b'~~~', b' -', b' .', b'\x80Q ', b' {', b' EMCx']
check('what a page goes on with is known as such', not (w := [x for x in page if after(x) is not False]) or w); check('and what cannot be a page belongs to the picture', not (w := [x for x in other if after(x) is not True]) or w)
try: R['GimpGradientFile'](io.BytesIO(b'GIMP Gradient\nName: x\n1\n')); check('a gradient is not read', 'read')
except SyntaxError: check('a gradient is not read, in the way Pillow expects', True)
py = ROOT / 'build/runtime/bin/python3'
if not py.exists(): print('note  no built runtime here, so the real packages were not tried')
else:
    work = r'''
import io, itertools, os, sys, tempfile
from PIL import Image, ImagePalette
from reportlab.pdfbase import pdfutils
from reportlab.pdfgen import canvas
import pypdf, reportlab.rl_config; reportlab.rl_config.invariant = 1
from reportlab.pdfbase.pdfdoc import PDFError
bad = []; page, other = PAGE, OTHER
from pypdf.generic._image_inline import extract_inline_default
def picture(x):   # how many bytes pypdf takes for the picture, three of which are it
    try: return len(extract_inline_default(io.BytesIO(b'\1\2 EI ' + x + b'\nEI Q\n')))
    except Exception as e: return repr(e)
bad += [('page', x, picture(x)) for x in page if picture(x) != 3] + [('other', x, picture(x)) for x in other if not isinstance(picture(x), int) or picture(x) <= 3]
for mode, more in itertools.product(('L', 'RGB', 'CMYK'), ({}, dict(progressive=True), dict(dpi=(300, 150)), dict(comment=b'x' * 3000), dict(exif=b'Exif\0\0' + b'\xff\xc0\0\x11\x08' * 50), dict(restart_marker_blocks=2))):
    f = io.BytesIO(); Image.new(mode, (37, 21)).save(f, 'JPEG', **more); f.seek(0); got = pdfutils.readJPEGInfo(f); want = (37, 21, len(mode) if mode != 'L' else 1, more.get('dpi', got[3] if mode != 'CMYK' else (72, 72)))
    if tuple(got) != want: bad.append((mode, more, got))
for name, data in (('nothing', b''), ('no picture', b'hello' * 20), ('cut off', f.getvalue()[:30]), ('12 bits', b'\xff\xd8\xff\xc0\0\x11\x0c\0\x10\0\x10\x03' + b'\0' * 20), ('lossless', b'\xff\xd8\xff\xc3\0\x11\x08\0\x10\0\x10\x03' + b'\0' * 20)):
    try: bad.append((name, pdfutils.readJPEGInfo(io.BytesIO(data))))
    except PDFError: pass
d = tempfile.mkdtemp(); j = os.path.join(d, 'a.jpg'); Image.radial_gradient('L').convert('RGB').resize((64, 48)).save(j)
c = canvas.Canvas(os.path.join(d, 'a.pdf')); c.drawImage(j, 50, 50); c.drawInlineImage(j, 200, 200); c.drawString(50, 700, 'After the pictures'); c.save()
page = pypdf.PdfReader(os.path.join(d, 'a.pdf')).pages[0]; sizes = sorted(i.image.size for i in page.images)
if sizes != [(64, 48)] * 2 or 'After the pictures' not in page.extract_text(): bad.append(('pdf', sizes, page.extract_text()[:80]))
raw = bytes(range(256)) * 3 + b' EI \x80\x81 EI Q\xff' + b'\0' * 7   # a picture without compression that holds the letters EI itself
w = pypdf.PdfWriter(); p = w.add_blank_page(200, 200); s = pypdf.generic.DecodedStreamObject(); s.set_data(b'q 10 0 0 10 0 0 cm\nBI /W %d /H 1 /BPC 8 /CS /G ID ' % len(raw) + raw + b'\nEI\nQ\nBT ET\n'); p[pypdf.generic.NameObject('/Contents')] = w._add_object(s)
f = io.BytesIO(); w.write(f); ops = [o for _, o in pypdf.generic.ContentStream(pypdf.PdfReader(f).pages[0]['/Contents'], None).operations]
if ops != [b'q', b'cm', b'INLINE IMAGE', b'Q', b'BT', b'ET']: bad.append(('inline', ops))
g = os.path.join(d, 'x.ggr'); open(g, 'w').write('GIMP Gradient\nName: x\n1\n0 .5 1 0 0 0 1 1 1 1 1 0 0\n'); q = os.path.join(d, 'x.gpl'); open(q, 'w').write('GIMP Palette\nName: x\n#\n' + '1 2 3 a\n' * 256)
try: ImagePalette.load(g); bad.append('a gradient was read')
except OSError: pass
if len(ImagePalette.load(q)[0]) != 768: bad.append('a palette of GIMP is not read any more')
print('BAD', bad) if bad else print('GOOD')
'''
    r = subprocess.run([str(py), '-I', '-c', work.replace('PAGE, OTHER', '%r, %r' % (page, other))], capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1')); check('JPEG, PDF and palettes through the real packages', r.stdout.strip() == 'GOOD' or r.stdout + r.stderr[-600:])
    r = subprocess.run([str(py), '-I', str(ROOT / 'package/origins.py'), 'check', str(ROOT / 'build/runtime')], capture_output=True, text=True); check('nothing in the built runtime is without a known origin', r.returncode == 0 or r.stdout[:600] + r.stderr[-300:])
print('PASS program code of unknown origin stops the build' if not failed else '%d FAILED' % failed); sys.exit(bool(failed))
