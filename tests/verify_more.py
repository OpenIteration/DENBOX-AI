"""File editing, web pages and scheduled tasks with real Qwen4 in the real window. Contacts example.com once.
Start it with ./stage.command more."""
import json, sqlite3, subprocess, sys
bad = 0
for part in ('first', 'second'):
    out = subprocess.run([sys.executable, '-I', 'stageapp.py', 'more.html', part], stdout=-1, text=True, timeout=900).stdout
    if part == 'first':
        db = sqlite3.connect('history.db'); bad += db.execute("update schedules set start=start-4*86400,next=next-4*86400 where title='Missed'").rowcount != 1; db.execute("update schedules set active=0 where title<>'Missed'"); db.commit(); db.close()
    lines = [l for l in out.splitlines() if not l.startswith(('snapshot', 'TEST MARK True'))]
    result = next((l for l in lines if l.startswith('[[')), '[["no result",false,""]]')
    for extra in lines:
        if extra != result: print('PAGE ERROR', extra); bad += 1
    for name, ok, detail in json.loads(result):
        print(name if name.startswith('    ') else ('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + detail); bad += not ok
print('PASS more' if not bad else f'{bad} FAILED'); sys.exit(bool(bad))
