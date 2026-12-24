"""The picture-making card during one real picture (owner's Qwen4 and FLUX.2 Klein) in a disposable profile.
Start it with ./stage.command picture."""
import json, pathlib, subprocess, sys
from PIL import Image
out = subprocess.run([sys.executable, '-I', 'stageapp.py', 'makingreal.html', ''], stdout=-1, text=True, timeout=1800).stdout
lines = [l for l in out.splitlines() if not l.startswith(('snapshot', 'TEST MARK True'))]
result = next((l for l in lines if l.startswith('[[')), '[["no result",false,""]]')
bad = 0
for extra in lines:
    if extra != result: print('PAGE ERROR', extra); bad += 1
for name, ok, detail in json.loads(result):
    print('ok  ' if ok else 'FAIL', name, '' if ok else '| ' + detail); bad += not ok
pngs = [p for p in pathlib.Path('artifacts').glob('*.png')]
ok = False
for p in pngs:
    with Image.open(p) as im: im.verify()
    with Image.open(p) as im: ok = ok or im.size == (896, 608)
print('ok  ' if ok else 'FAIL', 'a real 896×608 PNG was written', [p.name for p in pngs]); bad += not ok
print('PASS picture card' if not bad else f'{bad} FAILED'); sys.exit(bool(bad))
