"""Which model answers: one decision for sending, Regenerate, Edit, branches, scheduled tasks, voice and the agent, shown before sending.
The page code, the message handler, the store and the rules of outgoing.py are the real ones; the models, the worker processes and the
window are stand-ins, so no model runs and nothing is sent. Run with python3 -I tests/test_routing.py."""
import ast, json, os, pathlib, runpy, sys, tempfile, time, types
here = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(here / '.engineering/tests/composer'))
import rig

A, B, V, GONE = 'org__Alpha-8B@aaaaaaaaaaaa', 'org__Beta-4B@bbbbbbbbbbbb', 'org__Vista-4B@cccccccccccc', 'org__Gone-1B@dddddddddddd'
LOCAL = lambda key, repo, kind='text': dict(key=key, repo=repo, runtime='bundled', path='models/' + key, kind=kind, state='READY', commit='1' * 40)
CLOUD = dict(runtime='cloud', key='cloud:org/Sky:made-up-host', model='org/Sky:made-up-host', provider='Hugging Face Inference Providers')
FAR = dict(runtime='ollama', key='ollama:x', model='llama3.2:latest', address='http://192.0.2.7:11434', digest=None, context=None)
NEAR = dict(FAR, address='http://127.0.0.1:11434')
SRC = ast.parse((here / 'release.py').read_text())


class Desk:
    """The page and the app on a data folder of its own. `jobs` are the workers that would have been started, with what they are told."""
    def __init__(self, active=None):
        self.temp = tempfile.TemporaryDirectory(prefix='routing-'); self.home = os.getcwd(); self.jobs = []
        active = active or LOCAL(A, 'org/Alpha-8B'); made = self
        old = rig.Backend.__init__
        def init(b, release):
            old(b, release); b.model = active; b.installed = {k: LOCAL(k, r, kind) for k, r, kind in ((A, 'org/Alpha-8B', 'text'), (B, 'org/Beta-4B', 'text'), (V, 'org/Vista-4B', 'vision'))}
            g = b.ns; g['hub'].ENGINE = runpy.run_path(str(here / 'backends.py')); g['hub'].SERVER = runpy.run_path(str(here / 'servers.py'))
            def popen(argv, **k): made.jobs.append(types.SimpleNamespace(argv=argv, env=k.get('env') or {})); return b.jobs.append(rig.FakeJob()) or b.jobs[-1]
            agent = types.SimpleNamespace(busy=lambda: False, stop=lambda: None, sweep=lambda *a: None, view=lambda: {}, start=lambda *a: made.jobs.append(types.SimpleNamespace(argv=['agent', *a], env=agent.env)))
            g.update(subprocess=types.SimpleNamespace(Popen=popen), agents=runpy.run_path(str(here / 'agent.py')), re=__import__('re'), agent=agent, dictating=None, dictates=lambda: True, Problem=Exception, far={'Browse': 1, 'Computer': 1}, dev=types.SimpleNamespace(root=None, unsaved=0, shut=lambda: None, terms={}), asked=[None],
                     hubvault=types.SimpleNamespace(get=lambda n: 'made-up'), link=types.SimpleNamespace(born=lambda *a: None), perf=types.SimpleNamespace(awake=lambda p: None), tuned=lambda: {'HARBOR_POWER': 'Balanced'},
                     plans=types.SimpleNamespace(started=lambda *a, **k: None, view=lambda: made.tasks), background=None, breaker=None, given=None, servertoken=lambda k: '', policy=None)
            wanted = ('given', 'launch', 'perform', 'agentask', 'agentchat', 'folderscope', 'shownroute')
            for n in SRC.body:
                if isinstance(n, ast.FunctionDef) and n.name in wanted: exec(compile(ast.Module(body=[n], type_ignores=[]), 'release.py', 'exec'), g)
            b.store.setting('cloud.consent', '1')
        self.tasks = []; rig.Backend.__init__ = init
        try: self.app = rig.App(self.temp.name)
        finally: rig.Backend.__init__ = old
        self.b, self.store, self.g, self.routes = self.app.backend, self.app.backend.store, self.app.backend.ns, self.app.backend.ns['routes']

        self.js('showSchedules=()=>{};cloudQuestion=v=>{submitting=false;if(v.keep!==undefined&&!q.value)fill(v.keep);composer()}')

    js = lambda self, code: self.app.js(code)
    def do(self, **x): self.b.handle(x); self.app.pump()
    def load(self): self.g['history'](); self.app.pump()
    def shown(self, what='routeNow()'): return self.js('(r=>r&&[r.name,r.source,!!r.why])(%s)' % what)
    def notices(self): return self.js('__notices.splice(0).join(" ")')
    def told(self): return self.model(self.jobs[-1])
    def model(self, job): return json.loads(job.env['HARBOR_MODEL'])['key'] if 'HARBOR_MODEL' in job.env else 'usual'
    def project(self, name): self.store.db.execute('update rooms set project=? where id=?', (name, self.store.current)); self.store.db.commit(); self.load()
    def say(self, text='What is a tide?', answer=True):
        n = len(self.jobs); self.app.type(text); self.app.send(); done = len(self.jobs) > n
        if done and answer: self.b.answer('An answer.'); self.app.pump()
        return done
    def row(self): return self.js('rows.at(-1)[0]')
    def retry(self, turn=None):
        """Regenerate, as the button in the page posts it."""
        n = len(self.jobs); turn = turn or self.row(); self.js("post('ask',routeSend({q:rows.find(r=>r[0]===%d)[1],replace:%d},rows.find(r=>r[0]===%d)))" % (turn, turn, turn)); done = len(self.jobs) > n
        if done: self.b.answer('Again.'); self.app.pump()
        return done
    def close(self): self.app.page.close(); self.b.close(); os.chdir(self.home); self.temp.cleanup()


results = []
def case(name, **k):
    def go(f):
        d = Desk(**k)
        try: f(d); assert not d.b.harness_faults(), d.b.errors; results.append((True, name, ''))
        except Exception as e: results.append((False, name, '%s in line %d: %s' % (type(e).__name__, [t.lineno for t in __import__('traceback').extract_tb(e.__traceback__) if t.filename == __file__][-1], str(e)[:400])))
        finally: d.close()
    return go


@case('without a choice the model of the app answers, and its name is shown')
def _(d):
    d.load(); assert d.shown() == ['Alpha-8B', 'app', False]; assert d.say() and d.told() == 'usual', d.notices()


@case('the project decides before everywhere, and everywhere before the app; each kind of task on its own')
def _(d):
    d.routes.set('', 'chat', B); d.load(); assert d.shown() == ['Beta-4B', 'task', False] and d.say() and d.told() == B
    d.project('Taxes'); d.routes.set('Taxes', 'chat', V); d.routes.set('Taxes', 'documents', A); d.load(); assert d.shown() == ['Vista-4B', 'project', False] and d.say() and d.told() == V
    d.app.drop('plan.txt'); d.app.wait(0); assert d.shown() == ['Alpha-8B', 'project', False], d.shown(); assert d.say('Read it') and d.told() == A
    assert d.shown('routeNow(rows.at(-1))')[0] == 'Alpha-8B' and d.shown()[0] == 'Vista-4B'; assert d.retry() and d.told() == A, 'a retry of a message with a file is a question about documents'
    d.project('Other'); assert d.shown()[0] == 'Beta-4B'; d.routes.set('', 'chat', ''); d.load(); assert d.shown() == ['Alpha-8B', 'app', False]


@case('an assistant with documents, Knowledge and a legal case are questions about documents')
def _(d):
    k = lambda: d.routes.kind(d.store.current)
    assert k() == 'chat'; d.store.setting('knowledge', '1'); assert k() == 'documents'; d.store.setting('knowledge', '0'); assert k() == 'chat'
    d.store.manage(dict(action='assistantSave', name='Reader', docs=[3])); d.store.db.execute('update rooms set assistant=1'); assert k() == 'documents'
    d.store.db.execute('update rooms set assistant=null'); d.project('Case: Alder'); assert k() == 'documents'
    d.routes.set('Case: Alder', 'documents', B); d.load(); assert d.shown() == ['Beta-4B', 'project', False]


@case('a branch, a copy and an edit ask the model of their project')
def _(d):
    d.project('Taxes'); d.routes.set('Taxes', 'chat', B); d.load(); d.say(); d.say('And the next?'); first = d.js('rows[0][0]'); room = d.store.current
    d.do(action='branch', id=first); assert d.store.current != room and d.shown() == ['Beta-4B', 'project', False] and d.retry() and d.told() == B
    d.do(action='duplicate', id=room); assert d.shown()[0] == 'Beta-4B' and d.say() and d.told() == B
    d.js("setEditing(rows[0][0],'Edited')"); assert d.shown()[0] == 'Beta-4B' and d.say('Edited') and d.told() == B   # an earlier message: this makes a new branch


@case('a model for one message stays with that message: retry, edit and branch keep it, the next message does not')
def _(d):
    d.project('Taxes'); d.routes.set('Taxes', 'chat', B); d.load(); d.b.ns['history'](); d.js("hubState={installed:[{key:'%s',repo:'org/Vista-4B',state:'READY'}]};routeOnce='%s'" % (V, V))
    assert d.shown() == ['Vista-4B', 'once', False] and d.say() and d.told() == V; assert d.shown() == ['Beta-4B', 'project', False], 'the choice for one message went on to the next'
    turn = d.row(); assert d.shown('routeNow(rows.at(-1))') == ['Vista-4B', 'once', False] and d.retry() and d.told() == V
    d.js("setEditing(rows.at(-1)[0],'Edited')"); assert d.shown()[0] == 'Vista-4B' and d.say('Edited') and d.told() == V
    d.js("setEditing(rows.at(-1)[0],'Edited');routeOnce='-'"); assert d.shown()[0] == 'Beta-4B' and d.say('Edited') and d.told() == B
    d.do(action='version', id=d.row(), step=-1); assert d.shown('routeNow(rows.at(-1))')[0] == 'Vista-4B'   # each version has its own
    d.do(action='branch', id=d.row()); assert d.shown('routeNow(rows.at(-1))')[0] == 'Vista-4B' and d.retry() and d.told() == V; assert d.say() and d.told() == B


@case('"Answer again with" asks that model once, and the chosen one afterwards')
def _(d):
    d.load(); d.say(); turn = d.row(); d.js("post('ask',{q:'x',replace:%d,model:'%s',shown:'%s'})" % (turn, B, B)); assert d.told() == B; d.b.answer('Again.'); d.app.pump(); assert d.say() and d.told() == 'usual'


@case('a scheduled task asks the model of its chat, says which one before, and keeps the project when its chat is in the trash')
def _(d):
    d.project('Taxes'); d.routes.set('Taxes', 'chat', B); d.load(); room = d.store.current; d.tasks = [[1, 'News', 'x', 'Daily', 0, 0, 1, room, 0]]
    d.store.db.execute("update rooms set draft='Half a letter' where id=?", (room,))
    assert 'Beta-4B' in d.routes.planned(d.tasks, d.b.model)[0][-1]; d.g['perform']((1, 'News', 'What is new?', room)); assert d.told() == B; d.b.answer(); d.g['background'] = None
    d.store.current = room; d.load(); assert d.retry() and d.told() == B, 'a retry asked another model than the task'
    assert d.store.db.execute('select draft from rooms where id=?', (room,)).fetchone()[0] == 'Half a letter', 'a scheduled task erased what was typed in its chat'
    d.store.db.execute('update rooms set trashed=1 where id=?', (room,)); d.g['perform']((1, 'News', 'What is new?', room)); assert d.told() == B, 'the project was lost with the trashed chat'; d.b.answer(); d.g['background'] = None
    d.b.installed.pop(B); n = len(d.jobs); d.store.db.execute('update rooms set trashed=0'); d.g['perform']((1, 'News', 'What is new?', room)); assert len(d.jobs) == n, 'another model did the task'
    text = d.store.db.execute('select response from turns order by id desc limit 1').fetchone()[0]; assert 'was not done' in text and 'Beta-4B' in text and 'Taxes' in text, text; assert d.g['background'] is None and d.g['job'] is None
    assert 'cannot answer now' in d.routes.planned(d.tasks, d.b.model)[0][-1]


@case('a model that did not pass the test for apps and the web starts no such task: not from a chat, by voice, from the project page, continued, or on a schedule')
def _(d):
    can = dict(tools=True, controls=True); d.g['hub'].TESTED = dict(coded=lambda e: False, look=lambda k, e: dict(can=dict(can))); d.g['agentchat'] = lambda room, start: start(); d.project('Taxes'); d.routes.set('Taxes', 'coding', V); d.routes.set('', 'coding', V); room = d.store.current; n = len(d.jobs)
    # The message box, voice (its page starts the task the same way, with the words that were heard), the project page, a task that is continued, and one started with the model that was shown
    ways = [dict(room=room), dict(room=room, think=True), dict(), dict(room=room, resume=1), dict(resume=1), dict(room=room, shown=V)]
    for tested in (dict(tools=True, controls=False), dict(tools=True, controls=None), dict(tools=True), {}):   # failed; not known, as after an update with another engine; no record at all
        can.clear(); can.update(tested)
        for mode in ('Computer', 'Browse'):
            for way in ways:
                try: d.g['agentask'](dict(op='start', args=dict(way, task='Press Save in Notes', mode=mode)))
                except Exception as e: assert ('failed the test' if tested.get('controls') is False else 'not been tested') in str(e) and ('by number' in str(e)) is ('tools' in tested), (tested, way, e)
                else: raise AssertionError((tested, mode, way))
        said = d.g['shownroute']()['coding']; assert 'Mac apps or on the web' in said['outside'] or said['why'], said   # said before anybody tries
    assert len(d.jobs) == n
    d.g['perform']((1, 'Night', 'Computer, press Save in Notes', room)); assert [j.argv[-1] for j in d.jobs[n:]] == ['coordinator.py'], 'a scheduled task is a question to the model and never the agent'; d.b.answer(); d.g['background'] = None
    can.update(tools=True, controls=True); d.g['agentask'](dict(op='start', args=dict(ways[0], task='x', mode='Computer'))); assert d.jobs[-1].argv[0] == 'agent'   # and with a passed test it starts
    text = (here / 'studio.py').read_text(); starts = [f for f in text.split('\ndef ') if 'agent.start(' in f]; assert [(f.split('(')[0], "agents['fit'](" in f, "agents['guided'](" in f) for f in starts] == [('compstart', False, True), ('agentask', True, False)], 'two places start a task, the panel and the usual one, and each asks for its own test'


@case('DENBOX CompControl starts with exactly the model and the app that were shown, and only with a model that passed its test')
def _(d):
    g = d.g; can = {B: dict(commands=True), A: {}, V: dict(tools=True, controls=True)}; running = [dict(name='Garden', bundle='example.garden', path='/made-up/Garden.app', pid=7), dict(name='Terminal', bundle='com.apple.Terminal', path='/T.app', pid=8)]
    for n in SRC.body:
        if isinstance(n, ast.FunctionDef) and n.name in ('comproute', 'compable', 'compno', 'compview', 'compstart', 'compover'): exec(compile(ast.Module(body=[n], type_ignores=[]), 'release.py', 'exec'), g)
    g.update(boot=dict(safe=False), dictating=None, openapps=lambda: running, comps={**runpy.run_path(str(here / 'compcontrol.py')), 'target': lambda b, r, no: C['target'](b, r, no, []), 'choices': lambda r, no: C['choices'](r, no, [])}, control=dict(refusal=lambda b, n, p: 'Terminals are never used.' if 'Terminal' in b else ''), ROUTING=runpy.run_path(str(here / 'routing.py')))
    C = runpy.run_path(str(here / 'compcontrol.py')); g['hub'].TESTED = dict(coded=lambda e: False, look=lambda k, e: dict(can=can.get(k, {}))); got = []; g['agent'].start = lambda *a, **k: got.append((g['agent'].model['key'], g['agent'].who, json.loads(g['agent'].env.get('HARBOR_MODEL', '{}')).get('key'), a, k)); g['agentchat'] = lambda room, start: start(); g['agent'].busy = lambda: False
    see = lambda **a: g['agentask'](dict(op='comp', args=a)); go = lambda **a: g['agentask'](dict(op='start', args=dict(dict(task='Press Bold', mode='Computer', room=d.store.current, app=dict(bundle='example.garden'), shown=A, model=''), **a)))
    def no(says, **a):
        n = len(got)
        try: go(**a)
        except Exception as e: assert says in str(e) and len(got) == n, (says, e); return
        raise AssertionError('started: %s' % a)
    v = see(); assert v['route']['key'] == A and 'not been tested' in v['route']['why'] and v['route']['test'] and v['route']['about'] == 'the model of this app' and [a['name'] for a in v['apps']] == ['Garden'] and not v['no'], v
    assert [(m['key'], bool(m['why'])) for m in v['models']] == [(B, False), (V, False), (A, True)], v['models']
    no('not been tested'); no('changed after it was shown', model=B); no('Terminals', model=B, shown=B, app=dict(bundle='com.apple.Terminal')); no('not on this Mac', model=B, shown=B, app=dict(bundle='example.gone')); no('not on this Mac', model=B, shown=B, app='example.garden'); no('another chat', model=B, shown=B, room=99); no('another chat', model=B, shown=B, mode='Browse')
    v = see(model=B); assert v['route'] == dict(key=B, name='Beta-4B', source='once', about='only for this task', why='', test=False) and v['usual']['key'] == A, v
    go(model=B, shown=B); assert got[-1][:3] == (B, 'Beta-4B', B) and got[-1][4]['commands'] is True and got[-1][4]['app']['pid'] == 7, got
    assert see()['route']['key'] == A and d.routes.view(d.store.current, g['hub'].active())['chat']['key'] == A   # the choice was for one task: nothing else changed
    go(model=V, shown=V); assert got[-1][4]['commands'] is False   # a model that passed the test for controls uses the tools themselves
    can[B] = dict(commands=False); no('failed the test', model=B, shown=B); can[B] = dict(commands=True)
    d.project('Taxes'); d.routes.set('Taxes', 'coding', V); v = see(); assert v['route']['key'] == V and 'Taxes' in v['route']['about'], v['route']; can[V] = dict(tools=False, commands=True); assert not see()['route']['why']; d.b.installed.pop(V); assert 'No other model was used' in see()['route']['why']; no('No other model was used', shown=V)
    g['dictating'] = object(); no('microphone', model=B, shown=B); g['dictating'] = None; g['boot'] = dict(safe=True); no('safe mode', model=B, shown=B); g['boot'] = dict(safe=False)
    d.store.db.execute('update rooms set temp=1'); assert 'temporary' in see()['no']; no('temporary', model=B, shown=B); d.store.db.execute('update rooms set temp=0')
    d.routes.set('Taxes', 'coding', ''); g['hub'].active = lambda: CLOUD; assert 'not sent to a cloud provider' in see()['route']['why'] and not see()['route']['test']; no('not sent to a cloud provider', shown=CLOUD['key'])


@case('the agent: the project of the chat, the open folder, or everywhere; told to its process and shown before')
def _(d):
    ask = lambda **a: d.g['agentask'](dict(op='start', args=dict(task='x', **a))); d.g['hub'].TESTED = dict(coded=lambda e: False, look=lambda k, e: dict(can={A: dict(tools=False), B: dict(tools=True), V: dict(tools=True, controls=True)}.get(k, {})))
    d.g['agentchat'] = lambda room, start: start(); d.project('Taxes'); d.routes.set('Taxes', 'coding', V)
    ask(room=d.store.current, mode='Browse'); assert d.told() == V and d.g['agent'].model['key'] == V
    d.g['dev'].root = pathlib.Path('/tmp/made-up/site'); assert d.g['shownroute']()['folder']['key'] == A and d.g['shownroute']()['coding']['key'] == V
    try: ask(mode='Agent'); raise AssertionError('a model that cannot do it was started')
    except AssertionError: raise
    except Exception as e: assert 'failed the tool test' in str(e), e
    d.routes.set('folder:/tmp/made-up/site', 'coding', B); ask(mode='Agent'); assert d.told() == B and d.g['agent'].model['key'] == B   # a text model that passed the tool test does tasks in a project
    d.routes.set('Taxes', 'coding', B); n = len(d.jobs)
    try: ask(room=d.store.current, mode='Browse'); raise AssertionError('a model without the test for it was started on the web')
    except AssertionError: raise
    except Exception as e: assert 'not been tested for working with controls' in str(e) and len(d.jobs) == n, e
    assert 'not been tested for working with controls' in d.g['shownroute']()['coding']['outside'] and not d.g['shownroute']()['coding']['why']   # said before the start too
    d.routes.set('Taxes', 'coding', V); d.routes.set('folder:/tmp/made-up/site', 'coding', V); ask(mode='Agent'); assert d.told() == V and 'site' in d.g['shownroute']()['folder']['about']
    n = len(d.jobs)
    try: d.routes.set('', 'coding', A); raise AssertionError('accepted for coding')
    except ValueError as e: assert 'failed the tool test' in str(e), e
    try: ask(mode='Agent', shown=B); raise AssertionError('started with another model than the one shown')
    except AssertionError: raise
    except Exception as e: assert 'Vista-4B' in str(e) and 'Nothing was started' in str(e), e
    d.b.installed.pop(V)
    for a in (dict(mode='Agent'), dict(room=d.store.current, mode='Computer')):
        try: ask(**a); raise AssertionError('another model did the task')
        except AssertionError: raise
        except Exception as e: assert 'Vista-4B' in str(e) and 'No other model was used' in str(e), e
    assert len(d.jobs) == n


@case('voice chat and pictures read into a case ask the chosen model; a program that is not on this Mac never hears them', active=FAR)
def _(d):
    g = d.g; said = []
    for n in SRC.body:
        if isinstance(n, ast.FunctionDef) and n.name in ('talkstart', 'heat', 'cool'): exec(compile(ast.Module(body=[n], type_ignores=[]), 'release.py', 'exec'), g)
    real = pathlib.Path; g.update(pathlib=types.SimpleNamespace(Path=lambda p: types.SimpleNamespace(exists=lambda: True)), boot=dict(safe=False), powermode=lambda: ('Balanced', ''), dictating=None, talkstate=lambda s: None, talkheard=None, talkready=None, speech=dict(Voice=lambda *a: None), send=lambda v: said.append(v.get('notice')), signal=__import__('signal'))
    g['talkstart'](); assert not d.jobs and 'not given to another program' in said[-1], said
    d.project('Taxes'); d.routes.set('Taxes', 'chat', B); g['talkstart'](); assert d.told() == B and d.jobs[-1].argv[-1] == 'talkworker.py' and g['talk']['key'] == B, said
    g.update(talk=None, warm=None); d.b.installed.pop(B); g['talkstart'](); assert len(d.jobs) == 1 and 'No other model was used' in said[-1], said
    g['pathlib'].Path = real; d.store.db.execute("update rooms set project='Case: Alder'"); d.routes.set('Case: Alder', 'documents', V); P = pathlib.Path; P('x.txt').write_text('x')
    d.do(action='drop', name='a.png', data='eA=='); assert d.told() == V and d.jobs[-1].argv[-1] == 'importfile.py' and d.jobs[-1].env['HARBOR_CASE'] == 'Alder', said


@case('a chosen model that is gone, not ready or failed its test: nothing is asked, the words stay, and the choices are offered')
def _(d):
    d.project('Taxes'); d.routes.set('Taxes', 'chat', B)
    for change in (lambda: d.b.installed.pop(B), lambda: d.b.installed.update({B: dict(LOCAL(B, 'org/Beta-4B'), state='FAILED')}), lambda: d.b.installed.update({B: dict(LOCAL(B, 'org/Beta-4B'), state='INSTALLED')})):
        change(); d.load(); assert d.shown() == ['Beta-4B', 'project', True]; n = d.store.db.execute('select count(*) from turns').fetchone()[0]
        assert not d.say('Keep these words') and d.store.db.execute('select count(*) from turns').fetchone()[0] == n and d.js('q.value') == 'Keep these words'
        said = d.notices(); assert 'Beta-4B' in said and 'Taxes' in said and 'No other model was used' in said, said
        ask = d.js('__asked'); assert ask['name'] == 'Beta-4B' and ask['ask']['q'] == 'Keep these words' and not ask['fit']; d.js("__asked=null;fill('')")
    d.do(action='ask', q='Keep these words', room=d.store.current, files=[], model=A, shown=A); assert d.told() == A; d.b.answer(); d.app.pump()   # the owner took another one for this message
    assert not d.say('And now?'), 'the choice for one message became the choice of the project'


@case('a model that does not fit now: said with numbers, asked again only if the owner tries it anyway')
def _(d):
    d.routes.set('', 'chat', B); d.b.fits = {B: dict(verdict='over', low=21 * 2**30, high=22 * 2**30, room=18 * 2**30)}; d.load(); assert d.shown() == ['Beta-4B', 'task', True]
    assert not d.say('Hello') and '22.0 GB' in (said := d.notices()) and '18.0 GB' in said, said
    x = d.js('__asked')['ask']; d.do(action='ask', **dict(x, anyway=True)); assert d.told() == B; d.b.answer(); d.app.pump(); assert not d.say('Again'), 'one yes counted for later messages'
    d.b.fits = {B: dict(verdict='tight', low=1, high=2, room=1)}; d.load(); d.js("fill('')"); assert d.say() and d.told() == B


@case('the model on the screen is the one that answers: a change in between stops the message')
def _(d):
    d.load(); assert d.shown()[0] == 'Alpha-8B'; d.routes.set('', 'chat', B)   # the page has not heard of it
    assert not d.say('Hello') and 'Beta-4B' in (said := d.notices()) and 'Nothing was asked' in said, said; assert d.js('q.value') == 'Hello' and d.shown()[0] == 'Beta-4B'
    d.app.send(); assert d.told() == B


@case('only models that DENBOX runs itself can be chosen: no cloud model, no other program, nothing unknown', active=CLOUD)
def _(d):
    d.b.installed['cloud:org/Sky:made-up-host'] = dict(CLOUD, state='READY'); d.b.installed['ollama:x'] = dict(NEAR, state='READY'); d.b.installed['odd'] = dict(runtime='odd', state='READY')
    for key in ('cloud:org/Sky:made-up-host', 'ollama:x', 'odd', GONE, '../x'):
        try: d.routes.set('', 'chat', key); raise AssertionError('accepted ' + key)
        except ValueError: pass
        for x in (dict(model=key), dict(model=key, shown=key)):
            d.do(action='ask', q='Hi', room=d.store.current, files=[], **x); assert not d.jobs and 'No other model was used' in d.notices(), key
    for bad in ((5, 'chat', B), ('', 'cooking', B), ('', 'chat', None), ('x' * 2000, 'chat', B)):
        try: d.routes.set(*bad); raise AssertionError('accepted %r' % (bad,))
        except ValueError: pass
    d.do(action='ask', q='Hi', room=d.store.current, files=[], model=['x']); assert not d.jobs
    assert [m['key'] for m in d.routes.all()['models']] == [A, B, V]


def ways(d):
    """Every way a chat asks: a new message, a retry, an edit, a branch, an answer with a style, a scheduled task."""
    q = dict(action='ask', q='What is a tide?', files=[]); turn = d.row()
    yield 'message', lambda: d.do(room=d.store.current, **q)
    yield 'retry', lambda: d.do(replace=turn, **q)
    yield 'edit', lambda: d.do(replace=turn, edit=1, room=d.store.current, **q)
    yield 'style', lambda: d.do(replace=turn, style='Shorter', **q)
    yield 'usual again', lambda: d.do(replace=turn, model='', **q)
    yield 'tampered', lambda: (d.store.db.execute("update turns set pick='cloud:org/Sky:made-up-host' where id=?", (turn,)), d.do(replace=turn, **q), d.store.db.execute("update turns set pick=''"))
    yield 'tampered table', lambda: (d.store.db.execute("insert or replace into routes values('','chat','cloud:org/Sky:made-up-host','Sky')"), d.do(room=d.store.current, **q), d.store.db.execute('delete from routes'))


for title, model in (('a cloud model', CLOUD), ('a program on another computer', FAR)):
    @case('the rules for %s hold for every way to ask: a question first, and nothing for a chat that stays here' % title, active=model)
    def _(d):
        d.load(); d.store.insert('Earlier'); d.b.answer('Yes.'); d.app.pump(); d.jobs.clear()
        for name, ask in ways(d):
            d.g['asked'][0] = None; sent = []; real = d.g['send']; d.g['send'] = lambda v: (sent.append(v), real(v)); ask(); d.g['send'] = real
            assert not d.jobs, name + ': sent without a yes'; assert any('cloudAsk' in v for v in sent) != name.startswith('tampered'), name
        for why in ('case', 'knowledge', 'agent', 'voice'):
            d.store.db.execute('update rooms set local=?', (why,)); d.store.db.commit()
            for name, ask in ways(d):
                d.g['asked'][0] = None; ask(); assert not d.jobs and d.g['asked'][0] is None, (why, name); assert d.notices(), name
        d.store.db.execute("update rooms set local=''"); d.store.db.commit(); d.g['perform']((1, 'News', 'x', d.store.current)); job = d.jobs.pop(); assert 'HARBOR_MODEL' not in job.env and not any(t.args[3:] for t in d.b.threads if t.args), 'a scheduled task was given leave to send'


@case('a model chosen here keeps a project on this Mac while the app uses a cloud model; taking the choice back asks first again', active=CLOUD)
def _(d):
    d.project('Private'); d.routes.set('Private', 'chat', B); d.load(); d.store.db.execute("update rooms set local='case'"); assert d.shown()[0] == 'Beta-4B' and d.say() and d.told() == B and d.g['asked'][0] is None
    assert d.retry() and d.told() == B; d.store.db.execute("update rooms set local=''"); d.store.db.commit(); n = len(d.jobs)
    d.b.installed.pop(B); d.load(); assert not d.say('Hello') and d.g['asked'][0] is None and len(d.jobs) == n and 'No other model was used' in d.notices(), 'the cloud stepped in for a missing model'
    d.routes.set('Private', 'chat', ''); d.js("fill('')"); assert not d.say('Hello') and len(d.jobs) == n and d.g['asked'][0] is None, 'the page still showed the model on this Mac'   # stopped: another model than the one shown
    d.app.send(); assert len(d.jobs) == n and d.g['asked'][0], 'no question before the cloud'
    mark = d.g['asked'][0]['mark']; d.b.installed[B] = LOCAL(B, 'org/Beta-4B'); d.routes.set('Private', 'chat', B); d.do(action='cloudYes', mark=mark, secrets=[]); assert len(d.jobs) == n and 'changed after you were asked' in d.notices()


@case('the page with the choices lists projects, folders and choices for projects that are gone')
def _(d):
    d.g['hub'].TESTED = dict(coded=lambda e: False, look=lambda k, e: dict(can=dict(tools=True) if k == V else {})); d.project('Taxes'); d.routes.set('Old', 'chat', B); d.b.installed.pop(B); v = d.routes.all('/tmp/made-up/site'); names = {s['id']: s for s in v['scopes']}
    assert list(names) == ['', 'Taxes', 'folder:/tmp/made-up/site', 'Old'] and names['Old']['set']['chat']['bad'] and names['Taxes']['name'] == 'Project “Taxes”' and 'made-up' not in names['folder:/tmp/made-up/site']['name'], names
    assert {m['key']: m['tasks'] for m in v['models']} == {A: ['chat', 'documents'], V: ['chat', 'documents', 'coding']}


@case('nothing is lost: a history from before this version opens, and choices come back after opening again')
def _(d):
    d.store.db.execute('alter table turns drop column pick'); d.store.db.commit(); s = runpy.run_path(str(here / 'store.py'))['Store'](); assert s.db.execute('select pick from turns').fetchall() == [] and s.current; s.db.close()
    d.routes.set('Taxes', 'chat', B); again = runpy.run_path(str(here / 'routing.py'))['Routes'](d.store.db, d.g['hub']); assert again.all()['scopes'][-1]['set']['chat']['key'] == B


for ok, name, why in results: print('ok  ' if ok else 'FAIL', name, *(['·', why] if why else []))
bad = sum(not r[0] for r in results); print('%s which model answers: %d of %d' % ('FAIL' if bad else 'PASS', len(results) - bad, len(results)))
sys.exit(bool(bad))
