"""Started by killwin.zsh in a staged folder. The real app is ended with SIGKILL in the middle of an answer, an import, Knowledge taking a file, a backup, a
removal, a model test, a comparison, a test of the owner's oMLX and an agent step, and opened again. The engines are stand-ins that ignore a polite request to end. After each:
what the page says, that chats and typed words are there, that nothing the app started is left, and no half file."""
import json, os, pathlib, signal, sqlite3, subprocess, sys, tempfile, threading, time
P = pathlib.Path; bad = 0; here = P.cwd()
def report(name, ok, detail=''):
    global bad
    print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + str(detail)[:700], flush=True); bad += not ok
def swap(f, a, b):
    s = P(f).read_text(); assert s.count(a) == 1, (f, a); P(f).unlink(); P(f).write_text(s.replace(a, b))
STUBBORN = "import json,os,signal,subprocess,sys,time\nsignal.signal(signal.SIGTERM,signal.SIG_IGN)\n"
CHILD = "subprocess.Popen([sys.executable,'-I','-c','import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);time.sleep(90)'],stdout=subprocess.DEVNULL)\n"
P('coordinator.py').unlink(); P('coordinator.py').write_text(STUBBORN + "v=json.loads(input())\nif 'SLOW' in v[1]:\n " + CHILD.replace('\n', '\n ') + "print(json.dumps(dict(stream='The first half of')),flush=True);time.sleep(90)\nprint(json.dumps(dict(answer='Made-up test answer.')),flush=True)\n")
P('q4run').unlink(); P('q4run').write_text('#!%s -I\n%s%stime.sleep(90)\n' % (here / 'denbox-runtime/bin/python3', STUBBORN, CHILD)); P('q4run').chmod(0o755)   # describes the picture
swap('knowledge.py', "        step('Reading %s' % name)\n", "        step('Reading %s' % name); 'slow' in name and time.sleep(90)\n")
swap('backup.py', "                files.append(dict(name=name, size=n, sha256=h.hexdigest()))\n", "                files.append(dict(name=name, size=n, sha256=h.hexdigest())); os.path.exists('slow') and (print('INFO KILL', flush=True), time.sleep(90))\n")
swap('modelcheck.py', 'import ', STUBBORN.split('\n')[0] + "\nif 'probe' in sys.argv:\n " + STUBBORN.split('\n')[1] + ';' + CHILD.strip() + ";time.sleep(90)\nimport ") if P('modelcheck.py').read_text().count('import ') == 1 else P('modelcheck.py').write_text(STUBBORN + "if 'supported' in sys.argv:print(json.dumps(dict(lm=['llama'],vlm=['llama'])));sys.exit()\n" + CHILD + "time.sleep(90)\n")
s = P('bench.py').read_text(); i = s.index('def worker():\n') + len('def worker():\n'); P('bench.py').unlink(); P('bench.py').write_text(s[:i] + "    " + CHILD.strip().replace('subprocess.Popen', 'signal.signal(signal.SIGTERM,signal.SIG_IGN);subprocess.Popen') + ";time.sleep(90)\n" + s[i:])
swap('resources.py', 'def admit(', 'def admit(*a, **k): return None\ndef _admit(')
s = P('stageapp.py').read_text(); a = "def startup_trash(path):\n pathlib.Path('trashed').mkdir(exist_ok=True);"; assert s.count(a) == 1
s = s.replace(a, "def startup_trash(path):\n import time\n if os.path.exists('slow') and os.path.exists('trashed/removing'):print('INFO KILL',flush=True);time.sleep(90)\n pathlib.Path('trashed').mkdir(exist_ok=True);os.path.exists('slow') and pathlib.Path('trashed/removing').touch();")
a='dict(pause=2,patience=20) if quick';assert s.count(a)==1;s=s.replace(a,'dict(pause=2,patience=0) if quick')
a="now['total']-now['memory'],perf.measure";assert s.count(a)==1;s=s.replace(a,"now['total'],perf.measure")   # a made-up reading: other work on this Mac must not hold up or refuse the comparison that is to be cut short
P('stageapp.py').write_text(s)
key = {}; reg = {}
for name in ('Alpha-4B', 'Beta-4B'):
    k = 'org__%s@%s' % (name, name[0].lower().replace('b', 'b') * 12); d = P('models', k); d.mkdir(parents=True); (d / 'config.json').write_text('{"model_type":"llama","max_position_embeddings":8192}'); (d / 'model.safetensors').write_bytes(b'\2\0\0\0\0\0\0\0{}')
    reg[k] = dict(repo='org/' + name, commit='1' * 40, state='READY', size=10, runtime='bundled', kind='vision', path=str(d))
P('models/registry.json').write_text(json.dumps(reg)); first = next(iter(reg)); P('active-model.json').write_text(json.dumps(dict(key=first, **{k: reg[first][k] for k in ('runtime', 'path', 'kind', 'repo', 'commit')})))
from PIL import Image
Image.new('RGB', (60, 40), 'red').save('red.png'); P('slow notes.txt').write_text('Notes about the tide. ' * 200); P('pick.json').write_text(json.dumps([['slow notes.txt']]))
away = P(tempfile.mkdtemp(), 'project').resolve(); away.mkdir(); P('project').symlink_to(away); P('project/a.txt').write_text('one\n')

def family(pid):
    """Everything the app has started, and what that has started, as {number: what it is}. The programs macOS runs for the page are not among them."""
    rows = [l.split(None, 2) for l in subprocess.run(['/bin/ps', '-axo', 'pid=,ppid=,command='], capture_output=True, text=True).stdout.splitlines()]; got, new = {}, [str(pid)]
    while new: at = new.pop(); kids = [r for r in rows if r[1] == at]; got.update({int(r[0]): r[2] for r in kids}); new += [r[0] for r in kids]
    return got
alive = lambda pid: subprocess.run(['/bin/ps', '-o', 'stat=', '-p', str(pid)], capture_output=True, text=True).stdout.strip()[:1] not in ('', 'Z')
def start(part):
    p = subprocess.Popen([sys.executable, '-IB', 'stageapp.py', 'killwin.html', part], stdout=subprocess.PIPE, stderr=open('err.log', 'a'), text=True, start_new_session=True); clock = threading.Timer(60, p.kill); clock.start(); return p, clock
def cut(part, least):
    """Runs a part until it says that its work is in the middle, and ends the app by force there."""
    p, clock = start(part); said = []
    for l in p.stdout:
        said.append(l[:300])
        if l.startswith(('INFO KILL', '[[')): break
    time.sleep(1.2); kids = family(p.pid); p.kill(); p.wait(); clock.cancel(); at = time.monotonic()
    report(part + ': its work was going on', said and said[-1].startswith('INFO KILL') and sum('guard.py' not in c for c in kids.values()) >= least, (said, kids, P('err.log').read_text()[-900:]))
    while any(map(alive, kids)) and time.monotonic() - at < 8: time.sleep(.05)
    left = {k: c[-120:] for k, c in kids.items() if alive(k)}; report('%s: ended by force: nothing it started is left (%.1f s, %d programs)' % (part, time.monotonic() - at, len(kids)), not left, left)
    for k in left: os.kill(k, signal.SIGKILL)
def look(part):
    P('slow').unlink(missing_ok=True); p, clock = start('after ' + part); out = p.communicate()[0]; clock.cancel(); P('health.jsonl').unlink(missing_ok=True)   # each forced end is the first one: a third would offer safe mode
    for name, ok, detail in json.loads(next((l for l in out.splitlines() if l.startswith('[[')), '[["no result",false,%s]]' % json.dumps(out[-500:] + P('err.log').read_text()[-900:]))): report('after %s: %s' % (part, name), ok, detail)
def ask(q):
    d = sqlite3.connect('history.db')
    try: return d.execute(q).fetchall()
    finally: d.close()

cut('answer', 2); look('answer')
cut('import', 2); report('import: the half read picture belongs to no message', all('Harbor' not in r[0] for r in ask("select files from turns where kind='import'"))); look('import')
cut('knowledge', 1); look('knowledge'); report('knowledge: no part of the document is left', not [f for f in P('knowledge').glob('originals/*')], list(P('knowledge').glob('originals/*')))
P('slow').touch(); cut('backup', 0); look('backup'); lying = [n for n in ('.backup-history.db', '.backup-work', 'DENBOX backup.zip') if os.path.lexists(n)]
report('backup: no half backup counts as one, and no copy of the chats is left in the data folder', not lying, lying); P('DENBOX backup.zip.partial').unlink(missing_ok=True); look('again')
B = __import__('runpy').run_path('backup.py'); P('Backups/older').mkdir(parents=True); P('Backups/older/a.txt').write_text('x'); chats = ask('select question,response from turns'); gone = ('resources.jsonl', 'speed.json', 'Backups')
for n in gone[:2]: P(n).write_text('')
B['schedule_removal'](['logs', 'backups']); P('slow').touch(); cut('removal', 0); report('removal: some of it was moved, some not', sum(os.path.lexists(n) for n in gone) in (1, 2), sorted(os.listdir('trashed'))); look('removal')
report('removal: it was finished, and only what was chosen is gone', not any(map(os.path.lexists, gone)) and ask('select question,response from turns')[:len(chats)] == chats and not os.path.lexists(B['REMOVE']), [n for n in gone if os.path.lexists(n)])
cut('test', 2); look('test')
P('models/registry.json').write_text(json.dumps(reg)); P('models/measured.json').unlink(missing_ok=True); cut('compare', 2); look('compare'); report('compare: nothing was kept', not list(P('models').glob('measured*')), list(P('models').glob('*')))
# "Test it now" for the model in the owner's own oMLX, which is made up here: a folder, a version and a program that is never the real one
P('Big-35B').mkdir(); P('Big-35B/config.json').write_text('{"vision_config": {}}'); P('q4.json').unlink(missing_ok=True); P('q4.json').write_text(json.dumps(dict(id='own/Big-35B', sha='c' * 40, siblings=[]))); own = P('oMLX.app/Contents/MacOS/omlx-cluster-python')
assert not os.path.lexists('oMLX.app'); own.parent.mkdir(parents=True); own.write_text('#!/bin/sh\nexit 1\n'); own.chmod(0o755); P('oMLX.app/Contents/Info.plist').write_bytes(__import__('plistlib').dumps(dict(CFBundleShortVersionString='1.4', CFBundleVersion='7')))
cut('controls', 2); look('controls')
P('agentworker.py').unlink(); P('agentworker.py').write_text(STUBBORN + CHILD + '''sys.stdin.readline()
for c in (dict(name='edit_file',args=dict(path='a.txt',old='one',new='two')),dict(name='run_command',args=dict(command='sleep 90 & echo begun; sleep 90'))):print(json.dumps(dict(call=c)),flush=True);sys.stdin.readline()
''')
swap('stageapp.py', "downloads={};download_gate=", "hub.TESTED['look']=lambda k,e:dict(state='passed',text='',again=False,can=dict(tools=True,controls=True))\ndownloads={};download_gate=")   # a model that passed the tool test, which a coding task asks for
P('q4run').unlink(); P('q4run').write_text('#!/bin/sh\nexec ./denbox-runtime/bin/python3 -IB "$@"\n'); P('q4run').chmod(0o755)
cut('agent', 4); report('agent: the file is whole', P('project/a.txt').read_text() == 'two\n'); look('agent'); report('agent: and undone after the new start', P('project/a.txt').read_text() == 'one\n', P('project/a.txt').read_text())
report('no temporary file is left in the data folder', not [str(f) for f in P('.').rglob('*') if f.suffix in ('.tmp', '.partial', '.new') or f.name.startswith('.denbox-')], [str(f) for f in P('.').rglob('*') if f.suffix in ('.tmp', '.partial', '.new')])
print('PASS ended by force in the middle of its work, simulated engines' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))
