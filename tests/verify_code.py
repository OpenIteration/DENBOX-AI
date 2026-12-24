"""Drives the code workspace in the real window with a made-up project and real Qwen4, then reopens it.
Start it with ./stage.command code."""
import base64, json, os, pathlib, subprocess, sys, tempfile
P = pathlib.Path
if P('project').exists(): raise SystemExit('Use ./stage.command code to create a fresh test folder')
os.environ.update(GIT_CONFIG_GLOBAL='/dev/null', GIT_AUTHOR_NAME='Test', GIT_AUTHOR_EMAIL='t@example.test', GIT_COMMITTER_NAME='Test', GIT_COMMITTER_EMAIL='t@example.test')
P('project').symlink_to(P(tempfile.mkdtemp()).resolve())   # outside the data folder, which the workspace does not open
(P('project') / 'src').mkdir()
for name, text in {'README.md': '# Sample project\n\nMade up for a test.\n', 'src/app.py': 'import sys\n\n\ndef greet(name):\n    return "Hello " + name\n\n\nif __name__ == "__main__":\n    print(greet(sys.argv[1]))\n', 'src/birds.js': 'const birds = ["heron", "kingfisher"];\n\nfunction wings(bird) {\n  return 2;\n}\n'}.items(): (P('project') / name).write_text(text)
from PIL import Image
Image.new('RGB', (8, 8), 'teal').save('project/logo.png'); P('project/data.bin').write_bytes(bytes(range(256)))
g = lambda *a: subprocess.run(['git', '-C', 'project', *a], check=True, stdout=subprocess.DEVNULL)
g('init', '-q'); g('add', '-A'); g('commit', '-qm', 'Start'); subprocess.run(['git', 'init', '-q', '--bare', 'remote.git'], check=True); g('remote', 'add', 'origin', 'far.test:' + str(P('remote.git').resolve()))
P('ssh').write_text('#!/bin/sh\nunset GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT GIT_ALLOW_PROTOCOL\nfor a; do :; done\nexec sh -c "$a"\n'); P('ssh').chmod(0o755); os.environ.update(GIT_SSH_COMMAND=str(P('ssh').resolve()), GIT_SSH_VARIANT='simple')   # another computer, played by this one: a folder on this Mac is no place to push to
bad = 0
for part in ('first', 'second'):
    out = subprocess.run([sys.executable, '-I', 'stageapp.py', 'code.html', part], stdout=-1, text=True, timeout=240).stdout
    lines = [l for l in out.splitlines() if not l.startswith(('snapshot', 'TEST MARK True'))]
    asked = [l for l in lines if l.startswith('QUIT?')]; lines = [l for l in lines if not l.startswith('QUIT?')]
    result = next((l for l in lines if l.startswith('[[')), '[["no result",false,""]]')
    for extra in lines:
        if extra != result: print('PAGE ERROR', extra); bad += 1
    for name, ok, detail in json.loads(result):
        print('ok  ' if ok else 'FAIL', name, '' if ok else '| ' + detail); bad += not ok
    good = len(asked) == 1 and 'unsaved' in asked[0] if part == 'first' else not asked
    print('ok  ' if good else 'FAIL', 'quitting asks about unsaved work' if part == 'first' else 'quitting with nothing open does not ask', asked); bad += not good
trashed = os.listdir('trashed'); good = any('renamed.txt' in n for n in trashed) and any('README' in n for n in trashed); bad += not good; print('ok  ' if good else 'FAIL', 'deleted and discarded files are in the Trash', trashed)
good = not P('RAN').exists(); bad += not good; print('ok  ' if good else 'FAIL', 'a program named in the repository settings did not run')
left = subprocess.run(['pgrep', '-f', '^sleep 60$'], capture_output=True).returncode; bad += not left; print('ok  ' if left else 'FAIL', 'no command left running')
print('PASS code workspace' if not bad else f'{bad} FAILED'); sys.exit(bool(bad))
