"""Data of 0.16.0 in this version, and back. The history in made_by_0.16.0.json was written by the code of 0.16.0: versions of an answer by
different models, branches of branches, projects, assistants, prompts with an earlier text, notes, files, archived and deleted chats, a
temporary chat, an answer cut short. Checked: nothing is changed that is not meant to change; ending the first start by force at any moment
loses nothing; search, branches, comparing, prompts, projects and undo work on it; and what 0.16.0 does to it in between. Made-up data."""
import base64, contextlib, json, os, pathlib, runpy, shutil, signal, sqlite3, subprocess, sys, tempfile, types, unicodedata
sys.dont_write_bytecode = True
os.environ['DENBOX_NO_KEYCHAIN'] = '1'
P = pathlib.Path; source = P.cwd(); made = json.loads((source / 'tests/made_by_0.16.0.json').read_text()); ids = made['ids']; bad = 0


def check(name, ok, detail=''):
    global bad
    if callable(ok):
        try: ok = ok()
        except Exception as e: ok, detail = False, repr(e)
    print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + str(detail)[:500]); bad += not ok


@contextlib.contextmanager
def data():
    """A folder as 0.16.0 left it. It is the current folder."""
    with tempfile.TemporaryDirectory() as d:
        [shutil.copy(source / f, d) for f in ('webpage.py', 'flight.py', 'online.py')]   # read from the current folder, as in the app
        for n, raw in made['files'].items(): (P(d) / n).parent.mkdir(parents=True, exist_ok=True); (P(d) / n).write_bytes(base64.b64decode(raw))
        db = sqlite3.connect(P(d) / 'history.db'); db.executescript(made['databases']['history.db']); db.close()
        os.chdir(d)
        try: yield P(d)
        finally: os.chdir(source)


code = {n: types.SimpleNamespace(**runpy.run_path(str(source / (n + '.py')))) for n in ('store', 'extend', 'schedule', 'agent', 'routing')}


def opened(of=code['store']):
    s, aside = of.opened(); assert not aside; return s


def start():
    """The history and everything else that keeps its lists there, as the app opens them."""
    s = opened(); s.tools = code['extend'].Extend(s.db, lambda path: None); code['schedule'].Schedule(s.db)
    code['agent'].Agent(s.db, types.SimpleNamespace(root=None, trusted=False), None, ValueError); code['routing'].Routes(s.db, None); return s


def tables():
    db = sqlite3.connect('history.db'); db.row_factory = sqlite3.Row
    try: return {t: [dict(r) for r in db.execute(f'select * from "{t}"')] for t, in db.execute("select name from sqlite_master where type='table'").fetchall()}
    finally: db.close()


files = lambda: {str(f): f.read_bytes() for f in sorted(P('.').rglob('*')) if f.is_file() and f.suffix not in ('.py', '.db') and '-journal' not in f.name}
state = lambda: (tables(), files())


def differences(was, now):
    """Everything 0.16.0 wrote that is not the same any more, as table, number, column, new value."""
    out = []
    for t, rows in was.items():
        key = next(iter(rows[0])) if rows else None; got = {r[key]: r for r in now.get(t, [])} if rows else {}
        for r in rows:
            n = got.get(r[key])
            if n is None: out.append((t, r[key], 'gone', None)); continue
            out += [(t, r[key], c, n.get(c)) for c in r if n.get(c) != r[c]]
        if t != 'settings' and rows and [r[key] for r in rows if r[key] in got] != [k for k in got if k in {r[key] for r in rows}]: out.append((t, None, 'order', None))
    return out


temp, cut, silent = ids['temp'], None, None
with data() as d:
    # ---- the first start: field by field
    was, had = state(); s = start(); tools = s.tools; skills = {k['name']: k['where'] for k in tools.skills()}; plugs = [(p['name'], p['on'], p.get('broken')) for p in tools.plugins()]; offer = [t['tool'] for t in tools.offer().values()]; s.db.close(); now, have = state()
    turns = {r['room']: r['id'] for r in was['turns']}   # the newest message of each chat
    meant = {('rooms', temp, 'gone', None), ('turns', turns[temp], 'gone', None), ('settings', 'current', 'v', str(ids['draft'])),
             ('turns', turns[ids['interrupted']], 'response', 'Der Anfang der Antw\n\n*Stopped before this answer was finished.*'), ('turns', turns[ids['interrupted']], 'partial', None),
             ('turns', turns[ids['unanswered']], 'response', 'Interrupted. Send the request again to retry.')}
    check('only the temporary chat and the two unfinished answers differ, as after any start', set(differences(was, now)) == meant, set(differences(was, now)) ^ meant)
    secret = json.loads(next(r['files'] for r in was['turns'] if r['room'] == temp))
    check('every file is there, byte for byte, but the one of the temporary chat', have == {k: v for k, v in had.items() if k not in ['artifacts/' + n for n in secret]} and len(had) - len(have) == 1, set(had) ^ set(have))
    marks = {r['id']: r['local'] for r in now['rooms'] if r['local']}
    check('new is only the mark on chats that stay on this Mac', marks == {ids['assistant']: 'knowledge', ids['know']: 'knowledge', ids['agent']: 'agent', ids['case']: 'case', ids['excase']: 'case'}
          and not any(r['character'] for r in now['rooms']) and not any(r['pick'] for r in now['turns']), marks)
    check('connections, plugins and skills work as before', offer == ['list'] and plugs == [('beispiel', True, None)] and skills == {'mein-ton': '', 'kompost': ''}, (offer, plugs, skills))
    s = start(); s.db.close(); again = [x for x in differences(now, tables()) if x[1] != 'local.seen']; check('a second start changes nothing', again == [] and files() == have, again)

# ---- the first start ended by force, before each single statement of it
want = {t: r for t, r in now.items() if t != 'settings'}
def cut_at(n):
    """Starts in a process of its own and ends that before its n-th statement. False when it had fewer."""
    pid = os.fork()
    if pid: return os.WIFSIGNALED(os.waitpid(pid, 0)[1])
    try:
        seen, plain = [], sqlite3.connect
        def step(q):
            seen.append(q)
            if len(seen) == n: os.kill(os.getpid(), signal.SIGKILL)
        def connect(*a, **k): db = plain(*a, **k); db.set_trace_callback(step); return db
        sqlite3.connect = connect; start(); os._exit(0)
    except BaseException: os._exit(1)
lost, points = [], 0
while True:
    with data():
        if not cut_at(points + 1): break
        points += 1; s = start(); s.db.close(); t, f = state()
        if {k: r for k, r in t.items() if k != 'settings'} != want or f != have or set(differences(was, t)) != meant: lost.append(points)
check('ended by force before any of its %d statements, the next start still brings everything' % points, points > 80 and not lost, (points, lost))

with data():
    s = opened(); db = s.db; do = lambda a, **k: s.manage(dict(action=a, **k)); at = lambda r: do('select', id=r)
    row = lambda r: db.execute('select * from rooms where id=?', (r,)).fetchone()
    # ---- search
    hits = lambda t: {h[0] for h in s.find(t)['hits']}; shown = lambda t: [m[2] for m in s.find(t)['matches']]
    check('umlauts are found, however they were typed or stored', hits('GRÖSSERE ÜBUNGEN') == hits(unicodedata.normalize('NFD', 'größere übungen')) == {ids['nfd']})
    check('Chinese is found, with its punctuation', {ids['garden'], ids['branch'], ids['branch2'], ids['copy']} <= hits('胡萝卜。') and ids['long'] not in hits('胡萝卜。'))
    check('signs that mean something to a database are only signs', hits('100 % _genau_') == {ids['nfd']} and hits('_____') == set() and hits('%') == {ids['nfd']})
    check('words in „these“ quotation marks are found with "those"', hits('"Fünf Dinge"') == hits('„Fünf Dinge“') == hits('“Fünf Dinge”') and ids['garden'] in hits('"Fünf Dinge"'), hits('"Fünf Dinge"'))
    check('«guillemets» and ‘single’ ones too', hits('"guillemets"') == hits('‘einfach’') == {ids['nfd']}, (hits('"guillemets"'), hits('‘einfach’')))
    check('words are found across the end of a line, as the result shows them', hits('Rück Zeile') == hits('Rück\nZeile') == {ids['nfd']}, hits('Rück Zeile'))
    check('what is shown is the text itself, with its own quotation marks', any('„Fünf Dinge“' in t for t in shown('"fünf dinge"')), shown('"fünf dinge"'))
    at(ids['long']); i = s.rows()[-1][0]; db.execute('update turns set response=? where id=?', ('Straße und Größe. ' * 60000 + 'Zwiebelturm steht am Ende.', i)); db.commit()
    check('the last word of a very long answer is found and shown', hits('zwiebelturm') == {ids['long']} and shown('zwiebelturm')[0].endswith('Zwiebelturm steht am Ende.'), shown('zwiebelturm'))
    check('deleted and temporary chats are not found', hits('Rhabarber') == {ids['orphan']} and hits('Geheim') == set())
    # ---- branches
    at(ids['branch2']); parent = s.packet()['parent']; do('branch', id=s.rows()[1][0]); deep = s.current
    check('a branch of a branch of a branch knows where it comes from, and holds only what came before', parent == ids['branch'] and s.packet()['parent'] == ids['branch2'] and len(s.rows()) == 2)
    at(ids['branch2']); check('the branch it came from lists it and is unchanged', s.packet()['branches'] == [deep] and s.rows()[-1][2] == 'Bohnen.')
    at(ids['orphan']); gone = s.packet()['parent']; do('restore', ids=[ids['parent_gone']]); at(ids['orphan']); check('a branch whose first chat is in the Trash leads back to it once that is restored', gone is None and s.packet()['parent'] == ids['parent_gone'])
    # ---- comparing: also with a model that no longer exists
    at(ids['garden']); first = s.rows()[0]; three = do('versions', id=first[0])['versions']['answers']
    check('all versions are there with the model that wrote them, also one that no longer exists', [v[2]['model'] for v in three] == ['Qwen4-35B', 'gemma-3-12b', 'Modell-das-es-nicht-mehr-gibt'] and [v[1][:9] for v in three] == ['Radiesche', 'Fünf: Rad', 'Kartoffel'], three)
    do('version', id=three[2][0], target=three[2][0]); check('its version can be chosen', s.rows()[0][2] == 'Kartoffeln.'); do('version', id=three[1][0], target=three[1][0])
    # ---- prompts, assistants
    pid = next(p[0] for p in s.prompts() if p[1] == 'Brief'); now_, old_ = s.prompts()[0][2], s.prompt_history(pid)[0]
    check('a prompt keeps every sign of its gaps', now_ == 'Schreibe freundlich an {Name} wegen {{Thema}} am [Datum]: $1 %s \\n "x"', now_)
    do('promptRestore', id=pid, revision=old_[0]); check('its earlier text comes back, and the later one is kept', s.prompts()[0][2] == 'Schreibe an {Name} wegen {{Thema}} am [Datum].' and s.prompt_history(pid)[0][2] == now_)
    who = {a[1]: a for a in s.assistants()}; check('assistants keep instructions and documents; a damaged one says so', who['Köchin'][2:] == ['Du kochst. Nenne {Menge} und "Zeit".', [1, 2], False] and len(who['Lektor 编辑'][2]) == 4000 and who['Damaged'][4], who['Köchin'])
    # ---- projects
    do('update', id=ids['copy'], key='project', value='Anderes Projekt'); at(ids['copy']); check('a chat moved to another project uses its notes, not those of the old one', s.notes() == ['Ich heiße Mira.'], s.notes())
    do('update', id=ids['copy'], key='project', value='Garten & Küche'); check('and back', s.notes() == ['Ich heiße Mira.', 'Der Garten liegt im Schatten.'], s.notes())
    long = 'Ein sehr langer Projektname für den Garten hinter dem Haus 2027'; do('update', id=ids['copy'], key='project', value=long); do('new', project=long)
    check('a new chat in a project with a long name is in that project', row(s.current)[2] == row(ids['copy'])[2] == long, row(s.current)[2])
    # ---- undo of Move to Trash
    at(ids['garden']); before, said = row(ids['garden']), s.rows(); do('trash', ids=[ids['garden']]); left = s.current; do('restore', ids=[ids['garden']]); at(ids['garden'])
    check('undoing Move to Trash brings back all of a chat, also that it was pinned', left != ids['garden'] and row(ids['garden']) == before and s.rows() == said and before[3] == 1, (before, row(ids['garden'])))
    do('trashAll'); do('restore', ids=[ids['garden']]); check('also after all chats were moved there', row(ids['garden']) == before, row(ids['garden']))
    db.close()

# ---- back to 0.16.0 with the same folder, and here again
with data() as d:
    git = subprocess.run(['/usr/bin/git', '-C', str(source), 'show', 'v0.16.0:store.py'], capture_output=True)
    if git.returncode: print('not tested: the source of 0.16.0 is not in this copy (no version history)')
    else:
        (d / 'store016.py').write_bytes(git.stdout); old = types.SimpleNamespace(**runpy.run_path('store016.py'))
        s = opened(); at = lambda r: s.manage(dict(action='select', id=r))
        at(ids['long']); s.keep_local('voice'); at(ids['nfd']); i = s.rows()[-1][0]; s.db.execute("update turns set pick='made-up__tiny@0123456789ab' where id=?", (i,)); s.manage(dict(action='character', id=ids['nfd'], character='mascot')); s.db.close(); mine = tables()
        s = opened(old); s.db.close(); check('0.16.0 opens it and changes nothing', differences(mine, tables()) == [], differences(mine, tables()))
        s = opened(old); at(ids['long']); s.manage(dict(action='branch', id=s.rows()[-1][0])); branch = s.current; at(ids['nfd']); s.manage(dict(action='duplicate', id=ids['nfd'])); s.db.close()
        s = opened(); local = lambda r: s.db.execute('select local from rooms where id=?', (r,)).fetchone()[0]
        check('a branch that 0.16.0 made of a chat that stays on this Mac stays here too', local(branch) == 'voice', local(branch))
        check('the choices of this version are still there', s.character(ids['nfd']) == 'mascot' and s.db.execute('select pick from turns where id=?', (i,)).fetchone()[0].startswith('made-up__tiny')); s.db.close()
print('%s upgrade' % ('PASS' if not bad else 'FAIL (%d)' % bad)); sys.exit(1 if bad else 0)
