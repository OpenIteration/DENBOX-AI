"""Stand-ins for CHAT-02A: a scripted worker and the backend functions that drive it.

From release.py, as it stands in the file given: the message handler and `act` (to start an answer and to stop it),
`run` (reads the worker's lines), `progress`, `finish` and `stop`. They are executed with the real Store from
store.py in the current (temporary) folder.

Everything about processes is a stand-in that only records: `subprocess.Popen` hands out a FakeWorker, `os.killpg`
marks it as signalled, threads are run by the test, one at a time, on the test's own thread. So nothing is started,
signalled or waited for, and every test is finite: a FakeWorker never blocks, it raises the timeout instead.
"""
import ast, json, os, pathlib, signal, subprocess, sys, time, types

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parents[2]


class FakeWorker:
    """What release.py sees of a worker process: stdin, stdout lines, poll, wait, returncode.

    script     what it prints, in order: a dict is printed as one JSON line, a str as a raw line, and a function is
               called at that point (the test uses it to press Stop while the answer is streaming)
    tail       text left on its output, without a line end, when it is killed (a line cut off mid-write)
    lingers    its output ends but the process does not exit by itself
    stubborn   it ignores the polite signal (SIGTERM) and only dies when killed
    """
    count = 0

    def __init__(self, script, tail=None, lingers=False, stubborn=False, broken_stdin=False, rc=0):
        FakeWorker.count += 1
        self.pid = 900000 + FakeWorker.count                          # no real process has been started under this number
        self.script, self.tail, self.lingers, self.stubborn, self.rc = list(script), tail, lingers, stubborn, rc
        self.broken_stdin, self.received, self.signals = broken_stdin, [], []
        self.killed = self.eof = self.asked_politely = False
        self._rc = None
        self.stdin, self.stdout = self, self

    # stdin
    def write(self, text):
        if self.broken_stdin:
            raise BrokenPipeError(32, 'Broken pipe')
        self.received.append(text)

    def flush(self):
        pass

    def close(self):
        pass

    # stdout
    def __iter__(self):
        for item in self.script:
            if self.killed:
                break
            if callable(item):
                item()
                continue
            yield (json.dumps(item) if isinstance(item, dict) else item) + '\n'
        if self.killed and self.tail:
            yield self.tail
        self.eof = True

    # process
    @property
    def returncode(self):
        return self._rc

    def poll(self):
        if self._rc is None and self.eof and not self.lingers:
            self._rc = self.rc
        return self._rc

    def wait(self, timeout=None):
        if self.poll() is None:
            raise subprocess.TimeoutExpired('fake worker', timeout)     # never blocks: a real wait would have timed out
        return self._rc

    def signal(self, sig):
        self.signals.append(sig)
        if sig == signal.SIGTERM and self.stubborn:
            self.asked_politely = True
            return
        self.killed, self._rc = True, -int(sig)


class Backend:
    NAMES = ('ours', 'quell', 'sweep', 'userContentController_didReceiveScriptMessage_', 'act', 'history', 'putanswer', 'keepanswer', 'keepanswers', 'idle', 'caseenv', 'edition', 'computed', 'cutshort', 'run', 'progress', 'finish', 'stop', 'noteborn', 'noteover')

    def __init__(self, release_py):
        import runpy, shutil, tempfile, base64, uuid
        self.noted = []   # what the record of runs would get (runs.py)
        self.sent, self.errors, self.threads, self.started, self.signals, self.queue = [], [], [], [], [], []
        self.breaker = dict(worked=0, failed=0)
        self.cooled = 0
        store = runpy.run_path(str(PROJECT / 'store.py'))['Store']()
        outer, ns = self, types.SimpleNamespace
        nothing = lambda *a: None

        class Thread:
            def __init__(self, target=None, args=(), daemon=None):
                self.target, self.args = target, args

            def start(self):
                outer.threads.append(self)

        def popen(argv, **kw):                                        # stand-in: nothing is started
            worker = outer.queue.pop(0) if outer.queue else FakeWorker([{'answer': 'A mock answer.'}])
            outer.started.append(dict(argv=list(argv), env=dict(kw.get('env') or {}), worker=worker))
            return worker

        def killpg(pid, sig):                                         # stand-in: nothing is signalled
            for s in outer.started:
                if s['worker'].pid == pid:
                    if not sig:                                       # only asks whether it is still there
                        if s['worker'].poll() is not None: raise ProcessLookupError(pid)
                        return
                    outer.signals.append((pid, int(sig)))
                    return s['worker'].signal(sig)
            raise AssertionError('a signal was aimed at process %r, which is not one of the fake workers' % pid)

        class Os:                                                     # the real os, except for signalling
            def __getattr__(self, name):
                assert name not in ('kill', 'system', 'fork', 'execv', 'posix_spawn'), name
                return killpg if name == 'killpg' else getattr(os, name)

        def count(name, answer=None):
            def call(*a):
                self.breaker[name] += 1
                return answer
            return call

        def cool():
            self.cooled += 1
        self.ns = g = dict(
            json=json, pathlib=pathlib, shutil=shutil, sys=sys, os=Os(), signal=signal, time=time, tempfile=tempfile, base64=base64, uuid=uuid,
            store=store, backup=ns(own=ns(**runpy.run_path(str(PROJECT / 'own.py')))), db=store.db, job=None, background=None, voice=None, talk=None, measuring={}, warm=None, said_boot=True, made=dict(note=''), STYLES={}, speech={},
            typed={}, unsaved={}, health=ns(gone=runpy.run_path(str(PROJECT / 'health.py'))['gone']), stopped=set(), lastline=[0.0], answered_by={}, stayed={}, heard=[], notes_=ns(put=self.noted.append),
            send=lambda data: self.sent.append(json.loads(json.dumps(data))),
            traceback=ns(print_exc=lambda: self.errors.append(sys.exc_info()[1])),
            threading=ns(Thread=Thread), giveway=lambda: None, subprocess=ns(Popen=popen, TimeoutExpired=subprocess.TimeoutExpired),
            breaker=ns(worked=count('worked'), failed=count('failed', 'OK')),
            attachments=ns(DRAFTS=pathlib.Path('drafts'), MAX_FILES=10), outgoing=ns(**runpy.run_path(str(PROJECT / 'outgoing.py'))), hub=ns(active=lambda: {'runtime': 'local', 'key': 'mock'}, trouble=lambda: '', ENGINE=dict(own=lambda r: r != 'cloud'), SERVER=dict(KINDS={}), TESTED=dict(coded=lambda e: False, look=lambda k, e: dict(can={})), installed=lambda: {}, _record=lambda k, e: dict(e, key=k), fits=lambda *a: {}),
            agent=ns(busy=lambda: False, sweep=lambda still: None), chatting=lambda: False, link=ns(born=lambda kind, process: None, close=lambda: None), tuned=lambda: dict(HARBOR_POWER='Balanced'), limited=lambda model: {}, lengths=lambda model, pictures=0: [], budget=ns(**runpy.run_path(str(PROJECT / 'budget.py'))), compute=ns(**runpy.run_path(str(PROJECT / 'compute.py'))), computing={}, lookups={}, lookup=lambda *a: None, folders=runpy.run_path(str(PROJECT / 'folder.py')), folderword=lambda q: '', restdesk=dict(wanted=lambda q: False), turns=ns(ends=lambda q: None, before=lambda *a: (None, None), close=lambda: None), meter=ns(close=lambda: None), powermode=lambda: ('Balanced', ''), perf=ns(remember=lambda *a: None), hubvault=ns(get=lambda k: None), extend=ns(skill=lambda name: {'text': ''}),
            Trouble=type('Trouble', (Exception,), {}), onmain=lambda f: f(), AppHelper=ns(callAfter=lambda f, *a: f(*a), callLater=lambda s, f, *a: None),
            cool=cool, comptask=lambda q: None, answerwaiting=nothing, heat=nothing, talkanswer=nothing, companion=nothing, talkstop=nothing)
        g['profiles'] = g['compute'].Profiles(pathlib.Path(store.db.execute('pragma database_list').fetchone()[2]).parent / 'lab/compute.json')
        g['routes'] = runpy.run_path(str(PROJECT / 'routing.py'))['Routes'](store.db, g['hub'], lambda: store.prefs)
        tree = ast.parse(pathlib.Path(release_py).read_text())
        wanted = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name in self.NAMES}
        assert set(wanted) == set(self.NAMES), sorted(set(self.NAMES) - set(wanted))
        for node in wanted.values():
            node.decorator_list = []
            exec(compile(ast.Module(body=[node], type_ignores=[]), str(release_py), 'exec'), g)
        self.store = store
        self.this = ns(act=lambda x: g['act'](self.this, x))

    # ---- what the page does -------------------------------------------------------------------------------------
    def handle(self, message):
        body = json.dumps(message)
        msg = type('Msg', (), {'frameInfo': lambda s: type('F', (), {'isMainFrame': lambda s: True})(), 'body': lambda s: body})()
        self.ns['userContentController_didReceiveScriptMessage_'](self.this, None, msg)

    def ask(self, text, worker=None, **more):
        """Send a message (or, with replace=<id>, retry one). The worker's thread is recorded, not run."""
        if worker is not None:
            self.queue.append(worker)
        self.handle(dict(action='ask', q=text, **more))
        return self.store.db.execute('select max(id) from turns').fetchone()[0]

    def press_stop(self):
        self.handle({'action': 'stop'})

    # ---- what the test drives -----------------------------------------------------------------------------------
    def work(self):
        """Run the recorded worker threads to their end, here and now. Returns anything that escaped one."""
        escaped = []
        pending, self.threads = self.threads, []
        for t in pending:
            try:
                t.target(*t.args)
            except Exception as e:                                    # in the app the thread would die silently
                escaped.append(e)
        return escaped

    # ---- what can be observed -----------------------------------------------------------------------------------
    @property
    def job(self):
        return self.ns['job']

    def turn(self, i):
        r = self.store.db.execute('select question,response,slot,active,stats from turns where id=?', (i,)).fetchone()
        return dict(question=r[0], response=r[1], slot=r[2], active=r[3], stats=r[4])

    def waiting(self):
        """Messages without an answer: what the page shows as still generating."""
        return [r[0] for r in self.store.db.execute('select id from turns where response is null')]

    def streams(self):
        return [m['stream'] for m in self.sent if 'stream' in m]

    def faults(self):
        """Errors that mean this rig lacks a stand-in, as opposed to a failure a test injected."""
        return [e for e in self.errors if isinstance(e, (NameError, AttributeError)) and not getattr(e, 'injected', False)]

    def close(self):
        self.store.db.close()
