"""package/gpl.py, which stops a build that holds something under the GPL: made-up files that say it in the ways seen in 0.16.2, and what must not stop a build.
Then the lines of both build scripts that look for the parts left out."""
import pathlib, runpy, subprocess, sys, tempfile
here = pathlib.Path.cwd(); G = runpy.run_path(str(here / 'package/gpl.py')); M = b'\xcf\xfa\xed\xfe' + b'\0' * 40; failed = 0
def check(name, ok):
    global failed; failed += ok is not True; print('ok  ' if ok is True else 'FAIL', name, '' if ok is True else '| %s' % str(ok)[:300])
BAD = {'libavutil.59.dylib': M + b'\0libavutil license: GPL version 3 or later\0', 'libswscale.8.dylib': M + b'--enable-shared --enable-gpl --enable-libaom', 'cv2.abi3.so': M + b'License GPLv3+: GNU GPL version 3 or later <%s>', 'tool': M + b'under the terms of the GNU General\n Public License as',
       'libx264.164.dylib': M, 'libx265.215.dylib': M, 'libvidstab.1.2.dylib': M, 'librubberband.3.dylib': M, 'libpostproc.58.dylib': M, 'Dark.pfb': b'%!PS\n%Copyright:  the terms of the GNU General Public License as', 'Dark.afm': b'Comment GNU General Public License for more details.', 'agpl.so': M + b'AGPL version 3', 'spdx.dylib': M + b'SPDX: GPL-2.0-or-later', 'Dark.ttf': b'\0\1\0\0' + 'Licensed under the GNU GPL, version 2'.encode('utf-16-be'), 'Dark.otf': b'OTTO' + 'GNU General Public License'.encode('utf-16-be'),
       'd-1.dist-info/licenses/COPYING': b'\n                    GNU GENERAL PUBLIC LICENSE\n                       Version 3, 29 June 2007\n', 'e-1.egg-info/PKG-INFO': b'Name: e\nLicense: GPLv3\n\n',
       'a-1.dist-info/METADATA': b'Metadata-Version: 2.4\nName: a\nLicense-Expression: GPL-3.0-or-later\n\ntext', 'b-1.dist-info/METADATA': b'Name: b\nClassifier: License :: OSI Approved :: GNU General Public License v2 (GPLv2)\n\n', 'c-1.dist-info/METADATA': b'Name: c\nLicense: AGPL-3.0\n\n'}
GOOD = {'libavutil.59.dylib': M + b'libavutil license: LGPL version 2.1 or later\0--disable-gpl', 'libfribidi.0.dylib': M + b'the terms of the GNU Lesser General Public License.', 'libold.dylib': M + b'GNU Library General Public License version 2', 'random.metallib': b'MTLB\x01gpl;\x02gPL3\x03' + M, 'mlx.so': M + b'\x7fgpl3\xffHGPL.H',
        'libxml265.dylib': M, 'spdx.so': M + b'LGPL-2.1-or-later', 'Fine.ttf': b'\0\1\0\0' + 'GNU Lesser General Public License, or the OFL'.encode('utf-16-be'), 'd-1.dist-info/licenses/COPYING': b'                  GNU LESSER GENERAL PUBLIC LICENSE\n Version 3\n It uses the terms of the GNU General Public License', 'LICENSE.txt': b'FreeType: the FTL or the GNU General Public License version 2', 'x.py': b'# GPL version 3', 'a-1.dist-info/METADATA': b'Name: a\nLicense: LGPL-2.1\nClassifier: License :: OSI Approved :: GNU Lesser General Public License v3 (LGPLv3)\n\nNot under the GPL version 3.',
        'numpy-2.dist-info/METADATA': b'Name: numpy\nLicense: BSD-3-Clause\n        License: GPL-3.0-or-later WITH GCC-exception-3.1\n\n'}   # the last: libgfortran, whose exception allows this use
with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t)
    for part, files in (('bad', BAD), ('good', GOOD)):
        for n, b in files.items(): f = t / part / 'lib' / n; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b)
    got = {f[4:] for f, _ in G['found'](t / 'bad')}; check('each way of saying it is found', got == set(BAD) or set(BAD) - got); check('LGPL, other texts and chance letters pass', G['found'](t / 'good') == [] or G['found'](t / 'good'))
    run = lambda d: subprocess.run([sys.executable, '-I', str(here / 'package/gpl.py'), str(d)], capture_output=True, text=True)
    check('it ends with an error and names the files', run(t / 'bad').returncode == 1 and 'libx264.164.dylib (known' in run(t / 'bad').stdout); check('and without one when nothing is there', run(t / 'good').returncode == 0); check('a folder that is not there is an error, not a pass', run(t / 'none').returncode != 0)
    b, r = ((here / 'package' / n).read_text() for n in ('build.command', 'runtime.command')); at = b.index('"$PY" -I package/gpl.py "$A" ||')
    check('the build runs it on the whole app, after the runtime is in it and before signing', b.index('ditto "$RT" "$A') < at < b.index('codesign --force') and '-I package/gpl.py "$R" ||' in r or 'not called')
    # the two guards themselves, as they stand in the scripts, on empty folders with one part put back
    for name, text, var, sub in (('runtime.command', r, 'SP', ''), ('build.command', b, 'A', 'Contents/Resources/runtime/lib/python3.12/site-packages')):
        line = next(l for l in text.splitlines() if l.startswith('[[ -z "$(print -r -- "$%s"/' % var)); stop = lambda d: subprocess.run(['/bin/zsh', '-f', '-c', 'set -eu; %s=$1\n%s\n:' % (var, line), 'guard', str(d)], capture_output=True, text=True)
        clean = t / name; (clean / sub / 'mlx_vlm/models/lfm3_vl').mkdir(parents=True); (clean / sub / 'transformers/models/dpt').mkdir(parents=True); a = stop(clean); check(name + ' goes on without the parts', a.returncode == 0 and not a.stderr or a.stderr)
        missed = []
        for x in ('cv2', 'opencv_python-5.dist-info', 'reportlab/fonts', 'mlx_audio/ui', 'scipy/odr', 'scipy/.dylibs', 'mlx_vlm/models/d1', 'mlx_vlm/models/d1_omni', 'mlx_vlm/models/d1_lfm3_vl', 'mlx_vlm/models/d1_lfm3_omni', 'mlx_vlm/models/sapiens2', 'transformers/models/sapiens2', 'transformers/models/tipsv2_dpt', 'transformers/models/bert/modeling_bert.py', 'mlx_audio/v2a', 'mlx_audio/tts', 'mlx_audio/sts', *('mlx_vlm/models/' + k for k in ('yolo11', 'sam3', 'sam3_1', 'sam3d_body', 'sam3d_objects', 'indic_ocr', 'fastvlm', 'depth_pro_2', 'moondream2', 'moondream3', 'jina_vlm', 'kimi_k25', 'kimi_k3'))):
            d = t / (name + '-' + x.replace('/', '-')); (d / sub / x).mkdir(parents=True); missed += [x] * (stop(d).returncode != 1)
        check(name + ' stops for each part that must be left out', not missed or missed)
print('PASS nothing under the GPL gets into the app unnoticed' if not failed else '%d FAILED' % failed); sys.exit(bool(failed))
