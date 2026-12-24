"""Clicks every chat-management control in the real window with real Qwen4, reopens, and scans the donation screen.
Start it with ./stage.command chats."""
import json, pathlib, sqlite3, subprocess, sys
from PIL import Image
if pathlib.Path('history.db').exists():
    raise SystemExit('Use ./stage.command chats to create a fresh test folder')
bad = 0
for part in ('first', 'second'):
    out = subprocess.run([sys.executable, '-I', 'stageapp.py', 'chats.html', part], stdout=-1, text=True, timeout=1500).stdout
    lines = [l for l in out.splitlines() if not l.startswith(('snapshot', 'TEST MARK True'))]
    for extra in lines[:-1]:
        print('PAGE ERROR', extra); bad += 1
    for name, ok, detail in json.loads(lines[-1]):
        print('ok  ' if ok else 'FAIL', name, '' if ok else '| ' + detail); bad += not ok
import runpy
decode = runpy.run_path('test_donate.py')['decode']
shots = sorted(pathlib.Path('.').glob('donate[0-9]~*.png')); wallets = json.loads(pathlib.Path('donate/wallets.json').read_text())['wallets']
for shot, w in zip(shots, wallets):
    shown = shot.name.split('~')[1][:-4]; scanned = decode(Image.open(shot))
    ok = shown == w['address'] and scanned == {w['address']}; bad += not ok
    print('ok  ' if ok else 'FAIL', 'on-screen QR scans to the address shown:', w['asset'], 'on', w['network'], '' if ok else scanned)
bad += len(shots) != 9
raw = pathlib.Path('history.db').read_bytes()
for secret in (b'whisper', b'marmalade', b'copper'):
    if secret in raw: print('FAIL deleted text still in the database file:', secret); bad += 1
print('PASS chat management' if not bad else f'{bad} FAILED'); sys.exit(bool(bad))
