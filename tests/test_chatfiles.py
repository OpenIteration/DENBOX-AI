"""The files of a chat and what the app says when it cannot do something at once: the Trash, a restore, adding files while an answer is being written, more files
than a message takes, a file that is gone, and the notice about a model that has gone silent. The real handler of release.py and the real Store in a temporary
folder with made-up data; panels, processes and the clock are stand-ins, and nothing is contacted."""
import ast, base64, json, os, pathlib, sys, tempfile, textwrap, types
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(HERE / '.engineering/tests/composer'))
import rig   # noqa: E402
SRC = (HERE / 'release.py').read_text(); TREE = ast.parse(SRC); ns = types.SimpleNamespace; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)

T = tempfile.TemporaryDirectory(); os.chdir(T.name); os.mkdir('artifacts'); os.mkdir('drafts')
b = rig.Backend(HERE / 'release.py'); S, g = b.store, b.ns
for n in TREE.body:
    if isinstance(n, ast.FunctionDef) and n.name in ('artifact', 'idle'): exec(compile(ast.Module(body=[n], type_ignores=[]), 'release.py', 'exec'), g)
binned = []
g.update(Problem=type('Problem', (Exception,), {}), trash=lambda f: (binned.append(f.name), f.unlink()), base64=base64)
told = lambda: ' '.join(v.get('notice', '') for v in b.sent)
def do(**x):
    b.sent.clear(); b.handle(x); assert not b.harness_faults(), b.errors

i = S.insert('Write it'); pathlib.Path('artifacts/Harbor-%d.txt' % i).write_text('text'); name = 'Harbor-%d.txt' % i
S.db.execute('update turns set response=?,files=?,attached=? where id=?', ('Here', json.dumps([name]), json.dumps([dict(file=name, name='plan.txt', kind='text', label='Text', size=4, sha256='0' * 64)]), i)); S.db.commit()
turns = lambda: S.db.execute('select count(*) from turns').fetchone()[0]

# ---- while an answer is being written
g['job'] = object(); n = turns()
do(action='trashFile', name=name); check('the Trash while an answer is written: it is said, and the file stays', 'move the file to the Trash' in told() and pathlib.Path('artifacts', name).is_file() and not binned, (b.sent, binned))
S.db.execute("insert into rooms(id,title,project,updated,trashed) values(77,'Old','',1,1)"); S.db.commit()
do(action='restore', ids=[77]); check('a restore while an answer is written: it is said', 'restore the chat' in told() and S.db.execute('select trashed from rooms where id=77').fetchone()[0], b.sent)
for action in ('import', 'drop'):
    do(action=action, name='a.txt', data=base64.b64encode(b'x').decode()); check(action + ' while an answer is written: it is said that the file was not added', 'was not added' in told() and turns() == n, b.sent)
g['job'] = None; g['measuring'] = None; held = g.get('agent'); g['agent'] = ns(busy=lambda: True, run={}); n = turns()
do(action='web', url='https://example.com/'); check('Read a web page while a task runs: it is said, and nothing is started', 'busy' in told() and turns() == n, b.sent)
g['agent'] = held

# ---- a pasted file and a full disk
class Full:
    name = 'drafts/in-made-up.png'
    def __enter__(self): pathlib.Path(self.name).write_bytes(b''); return self
    def __exit__(self, *a): return False
    def write(self, raw): raise OSError(28, 'No space left on device')
real = g['tempfile']; g['tempfile'] = ns(NamedTemporaryFile=lambda **k: Full())
do(action='stageData', name='pic.png', data=base64.b64encode(b'x').decode(), tokens=['t1']); g['tempfile'] = real
check('a pasted file on a full disk: its card is told, and no half file stays', any(v.get('prepareFailed') == ['t1'] and 'full' in v['error'] for v in b.sent) and not pathlib.Path(Full.name).exists(), b.sent)

# ---- Attach with more files than a message takes
picked = [ns(path=lambda k=k: '/made-up/f%d.txt' % k) for k in range(12)]
panel = ns(setAllowsMultipleSelection_=lambda v: None, setAllowedFileTypes_=lambda v: None, runModal=lambda: 1, URLs=lambda: picked)
g['A'].NSOpenPanel = ns(openPanel=lambda: panel); g['A'].NSModalResponseOK = 1; g['attachments'].ALLOWED = ['.txt']; staging = []; g['staging'] = lambda paths, room, tokens: staging.append(paths)
do(action='stage', tokens=[]); b.run_threads(); check('12 files chosen: 10 are taken and the message says that 2 were not', len(staging[-1]) == 10 and 'so 2 of the chosen files were not attached' in told(), (len(staging[-1]), told()))
picked[:] = picked[:3]; do(action='stage', tokens=[]); b.run_threads(); check('3 files chosen: all are taken, without a notice', len(staging[-1]) == 3 and not told(), (len(staging[-1]), told()))

# ---- a file that was moved to the Trash
do(action='trashFile', name=name); check('afterwards the file goes to the Trash', binned == [name] and 'Moved to the macOS Trash' in told(), (binned, told()))
do(action='preview', name=name); shown = next((v for v in b.sent if v.get('name') == name and v.get('url', '').startswith('data:text/plain;base64,')), None)
check('its card opens a panel that says it is gone', shown and b'no longer here' in base64.b64decode(shown['url'].split(',')[1]), b.sent)
for action in ('show', 'export'):
    do(action=action, name=name); check(action + ' of it says so, too', 'no longer here' in told(), b.sent)

# ---- the model has gone silent: counted from the start of the present work, not from the last line of an earlier answer
def watch(jobs, lastline, printed=()):
    """Runs the real watchdog(): jobs[k] is the worker at tick k, 2 s apart. The notices it sends, with the tick."""
    clock, tick, said = [10000.0], [0], []
    def sleep(s):
        clock[0] += s; env['job'] = jobs(tick[0])
        if tick[0] in printed: env['lastline'][0] = clock[0]
        tick[0] += 1
    env = dict(time=ns(sleep=sleep, monotonic=lambda: clock[0]), quitting=ns(is_set=lambda: tick[0] >= 200), beat=[0], lastline=[clock[0] + lastline], job=None,
               health=ns(record=lambda *a: None), AppHelper=ns(callAfter=lambda f, *a: f(*a)), send=lambda v: said.append(tick[0]))
    env['beat'] = type('Beat', (), {'__getitem__': lambda s, k: clock[0]})()
    exec(textwrap.dedent(next(ast.get_source_segment(SRC, n) for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == 'watchdog')), env); env['watchdog']()
    return said
worker = ns(poll=lambda: None)
check('a job that has just started after half an hour without one: no notice', not watch(lambda k: worker if k < 100 else None, -1800))
said = watch(lambda k: worker, -1800); check('5 minutes without a line since it started: the notice, once', len(said) == 1 and 150 <= said[0] <= 153, said)
check('a worker that goes on writing: no notice', not watch(lambda k: worker, -1800, printed=range(0, 200, 100)))

os.chdir(HERE); b.close(); T.cleanup()
print('%s chat files and notices: %d failed' % ('FAIL' if wrong else 'PASS', len(wrong))); sys.exit(bool(wrong))
