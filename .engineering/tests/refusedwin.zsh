#!/bin/zsh
# macOS refuses to read a picture: Preferences, Knowledge in the real window, with a stand-in for the recognition. No model, made-up picture.
set -eu
umask 077
cd "${0:A:h:h:h}"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX")
echo "Synthetic profile $D"
mkdir "$D"/{fixtures,artifacts,hf-local,project}
cp -R donate microphone browser control "$D/"
cp *.py q4run built.html Harbor.icns tests/* .engineering/tests/*.html "$D/"
ln -s "$PWD/build/runtime" "$D/denbox-runtime"
PY="$PWD/build/runtime/bin/python3"
cd "$D"
touch gpu.lock
"$PY" -I stage.py
cat > ocr.py <<'PY'
import pathlib
def reading(p, wait=40): return ('', 'now') if pathlib.Path('project/refuse').read_text() == 'yes' else ('The harbour gate opens at six.', False)
PY
"$PY" -IB - <<'PY'
import json, pathlib, subprocess, sys
from PIL import Image
Image.new('RGB', (300, 200), 'gray').save('photo.png'); pathlib.Path('pick.json').write_text('[["photo.png"]]'); pathlib.Path('project/refuse').write_text('yes')
fixture = __import__('runpy').run_path('store.py')['Store'](); fixture.setting('setup.done', '1'); fixture.db.close()
with open('window.log', 'w') as f: r = subprocess.run([sys.executable, '-IB', 'stageapp.py', 'refusedwin.html', 'x'], timeout=100, stdout=f, stderr=-2, text=True, check=False)
out = pathlib.Path('window.log').read_text()
line = next((l for l in out.splitlines() if l.startswith('[[')), None)
if not line: print('FAIL no result', out[-1500:]); sys.exit(1)
rows = json.loads(line); bad = sum(not ok for _, ok, _ in rows)
for name, ok, detail in rows: print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' | ' + detail))
kept = list(pathlib.Path('knowledge/originals').iterdir()); same = len(kept) == 1 and kept[0].read_bytes() == pathlib.Path('photo.png').read_bytes(); bad += not same
print(('PASS ' if same else 'FAIL ') + 'the picture was kept unchanged, once'); print(('FAIL' if bad else 'PASS') + ' macOS refuses to read a picture, in the window'); sys.exit(1 if bad else 0)
PY
