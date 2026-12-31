"""Chats of 0.16.0 and 0.16.1 in this version: what stayed on the Mac there stays here too. 0.16.1 gave a cloud model only what a cloud model was asked
itself (`cloud` in the figures of a message) and wrote "Stayed on this Mac" below the answer. The app's own handler, coordinator, worker and cloud.py run
(the Desk of test_cloud.py); a server inside the test stands in for Hugging Face, another one for Ollama. Made-up data."""
import pathlib, sys
T = (pathlib.Path.cwd() / 'tests/test_cloud.py').read_text(); exec(T[:T.index('def stays(d')])   # its stand-ins and case()

class Old(Desk):
    def __init__(self):
        super().__init__(); g = self.g; stub = g['finish']; self.ended = []
        for n in ast.parse((here / 'release.py').read_text()).body:   # the real end of an answer, and the lists it keeps
            if isinstance(n, ast.FunctionDef) and n.name in ('finish', 'talkheard', 'perform') or isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') in ('stayed', 'heard', 'answered_by', 'TASK'): exec(compile(ast.Module(body=[n], type_ignores=[]), 'release.py', 'exec'), g)
        real = g['finish']; g.update(lookups={}, comps=runpy.run_path(str(here / 'compcontrol.py')), noteborn=lambda *a: None, noteover=lambda *a: None, stopped=set(), background=None, sweep=lambda: None, talkanswer=lambda *a: None, companion=lambda *a: None, talkstate=lambda *a: None, heat=lambda: None, powermode=lambda: ('Balanced',), breaker=types.SimpleNamespace(worked=lambda: None, failed=lambda w: ''))
        g['perf'].remember = lambda *a: None
        def finish(p, i, result): real(p, i, result); self.answers.append(self.store.db.execute('select response from turns where id=?', (i,)).fetchone()[0])
        g['finish'] = finish; self.store.current == 1 or self.store.manage(dict(action='new'))

    def before(self, q, a, stats='', room=None, **k):
        """A message as store.py of 0.16.0 and 0.16.1 writes it."""
        s = self.store; i = s.next_turn(); room = room or s.current; k = dict(dict(kind='', attached='[]', extract=''), **k)
        s.db.execute("insert into turns(id,question,files,room,slot,active,kind) values(?,?,'[]',?,?,1,?)", (i, q, room, i, k['kind'])); s.db.execute('update turns set response=?,stats=?,attached=?,extract=? where id=?', (a, stats, k['attached'], k['extract'], i)); s.db.commit(); return i

    def sent(self, q='HELLO', **x):
        """Asks, says yes to what is shown. What was shown, and what the service received."""
        Service.seen.clear(); view = self.ask(q, **x); shown = json.dumps(view, ensure_ascii=False) if view else ''
        if view: self.yes(view, [s['id'] for s in view['secrets']])
        return shown, ''.join(v['text'] for v in Service.seen)

    def clean(self, *private):
        shown, got = self.sent(); assert 'HELLO' in got, (shown[:200], self.told())
        for p in private: assert p not in shown and p not in got, p + ' was shown or sent'
        assert 'stay on this Mac' in shown and 'Stayed on this Mac: ' in self.last(), 'nothing says what stayed: ' + self.last()


Desk = Old; CASE = ('What did he say?', 'SECRET-CASE')

@case('a chat that left a legal case, held spoken words or files in an older version: not shown, not sent, and said')
def _(d):
    d.before(*CASE); d.store.manage(dict(action='update', key='instructions', value='SECRET-INSTR')); d.clean(*CASE, 'SECRET-INSTR')

@case('an answer of a cloud model in 0.16.0, which can repeat private text, stays as well')
def _(d): d.before('q', 'SECRET-CASE', '{"model":"b","tokens":2}'); d.clean('SECRET-CASE')

@case('what 0.16.1 asked a cloud model goes along, without the remark below the answer')
def _(d):
    d.before(*CASE); d.before('CLOUD-Q', 'CLOUD-A\n\n*Stayed on this Mac: 1 earlier message of this chat. A cloud model gets only what it was asked itself.*', '{"model":"b","cloud":1}')
    shown, got = d.sent(); assert 'CLOUD-Q' in got and 'CLOUD-A' in got and 'SECRET-CASE' not in got + shown and 'A cloud model gets only' not in got, got

@case('a chat of 0.16.1 that only a cloud model answered goes on as before')
def _(d): d.before('CLOUD-Q', 'CLOUD-A', '{"cloud":1}'); shown, got = d.sent(); assert 'CLOUD-Q' in got and 'Stayed on this Mac' not in d.last(), (got, d.last())

@case('the mark does not cover what was read or done by the agent')
def _(d): d.before('q', 'SECRET-FILE', '{"cloud":1}', attached='[{"name":"SECRET-NAME.pdf","file":"Harbor-1.pdf"}]'); d.before('q', 'a', '{"cloud":1}', extract='SECRET-PASSAGE'); d.clean('SECRET-FILE', 'SECRET-NAME', 'SECRET-PASSAGE')

@case('an answer of a model on this Mac in this version can repeat older text, so it stays too; what the cloud model was asked goes along')
def _(d):
    d.before(*CASE); d.sent('HELLO one'); d.turn('and again?', 'SECRET-REPEATED'); shown, got = d.sent('HELLO two'); assert 'HELLO one' in got and 'SECRET' not in got + shown, got
    assert '2 earlier messages' in d.last(), d.last()

@case('Regenerate and Edit of an older message: refused, nothing changed, typed text is given back')
def _(d):
    i = d.before(*CASE)
    for x in ({}, dict(edit=1)):
        shown, got = d.sent(CASE[0], replace=i, **x); assert not shown and not got and 'new message' in d.told() and d.store.db.execute('select count(*) from turns').fetchone()[0] == 1, (shown, got, d.told())
    assert any(m.get('keep') for m in d.b.sent)

for name, leave in (('a copy', lambda d, i: d.store.manage(dict(action='duplicate', id=d.store.current))), ('a branch', lambda d, i: d.store.manage(dict(action='branch', id=i, project=''))),
                    ('a chat moved to a project', lambda d, i: d.store.manage(dict(action='update', key='project', value='Taxes'))), ('an exported and imported chat', lambda d, i: (d.store.load(d.store.export()), d.store.go(d.store.db.execute('select max(id) from rooms').fetchone()[0]))),
                    ('a file exported by 0.16.1', lambda d, i: (d.store.load(dict(format='denbox-chats', version=1, chats=[dict(title='t', project='', instructions='', messages=[dict(question=CASE[0], answer=CASE[1], files=[])])])), d.store.go(d.store.db.execute('select max(id) from rooms').fetchone()[0])))):
    @case(name + ' keeps the protection')
    def _(d): i = d.before(*CASE); leave(d, i); d.clean(*CASE)

@case('0.16.1 used in between: what it wrote or copied stays, whatever the chat was before')
def _(d):
    d.turn('mine', 'answer'); d.before(*CASE); d.clean('SECRET-CASE'); d.store.manage(dict(action='new')); d.before('mine', 'SECRET-COPIED'); d.clean('SECRET-COPIED')

@case('a chat of this version alone: everything goes along after the question, also after a copy and an export')
def _(d):
    d.turn('MINE-Q', 'MINE-A'); d.store.manage(dict(action='update', key='instructions', value='MINE-I')); shown, got = d.sent(); assert all(w in got and w in shown for w in ('MINE-Q', 'MINE-A', 'MINE-I')) and 'Stayed' not in d.last()
    d.store.manage(dict(action='duplicate', id=d.store.current)); assert 'MINE-A' in d.sent()[1]; d.store.load(d.store.export([d.store.current])); d.store.go(d.store.db.execute('select max(id) from rooms').fetchone()[0]); assert 'MINE-A' in d.sent()[1]

@case('Ollama on this Mac, where nobody is asked: the same, and the answer says so')
def _(d):
    d.before(*CASE); d.store.manage(dict(action='update', key='instructions', value='SECRET-INSTR')); d.connect(); assert d.ask('HELLO') is None; got = ''.join(d.got()); assert 'HELLO' in got and 'SECRET' not in got, got[-300:]
    assert 'Stayed on this Mac: ' in d.last(), d.last(); d.ask('HELLO two'); assert 'HELLO' in d.got()[-1] and 'SECRET' not in d.got()[-1]

@case('a scheduled task that Ollama answers in an older chat')
def _(d):
    d.before(*CASE); d.connect(); room = d.store.current; g = d.g; g.update(plans=types.SimpleNamespace(started=lambda *a, **k: None, view=lambda: []), routes=types.SimpleNamespace(decide=lambda *a, **k: dict(why='', name='x', model=d.active), env=lambda r: {}, planned=lambda *a: [], view=lambda *a: None), tuned=lambda: {})
    if 'launch' not in g or True: exec(compile(ast.Module(body=[n for n in ast.parse((here / 'release.py').read_text()).body if isinstance(n, ast.FunctionDef) and n.name == 'launch'], type_ignores=[]), 'release.py', 'exec'), g)
    g['link'] = types.SimpleNamespace(born=lambda *a: None); g['perform']((1, 'Every day', 'HELLO', room)); d.work(); got = ''.join(d.got()); assert 'HELLO' in got and 'SECRET' not in got, (got[-300:], d.answers)

@case('a model on this Mac is still given everything, without the remark')
def _(d): d.before(*CASE); d.before('q', 'A\n\n*Stayed on this Mac: 1 earlier message of this chat.*', '{"cloud":1}'); assert [p[1] for p in d.store.past()] == ['SECRET-CASE', 'A'], d.store.past()

@case('spoken words that were put into the message box do not leave from another chat either')
def _(d):
    d.store.setting('talksend', 'Let me check first'); d.g['talk'] = v = dict(room=d.store.current, hold=False); d.g['talkheard'](v, dict(heard='SECRET-VOICE and more words')); d.g['talk'] = None; d.store.manage(dict(action='new'))
    shown, got = d.sent('Please: SECRET-VOICE and more words'); assert not shown and not got and 'poken words' in d.told(), (shown[:200], d.told())

for ok, name, why in results: print('ok  ' if ok else 'FAIL', name, '' if ok else '| ' + why)
bad = [n for ok, n, _ in results if not ok]; print('PASS chats of 0.16.0 and 0.16.1 keep their protection' if not bad else '%d of %d FAILED' % (len(bad), len(results))); sys.exit(bool(bad))
