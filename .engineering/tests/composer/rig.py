"""Mock rig for the chat composer (CHAT-01B; CHAT-01A's rig plus the app's own quit and close handlers).

Two real pieces of DENBOX source are run, each against stand-ins:

  page side    The composer code is cut out of studio.html as it stands (state variables, saveDraft, setEditing,
               fill, the whole receive() function, and everything from the queue to the Enter-key handler) and run
               in the system JavaScript shell (jsc). Page elements, timers and FileReader are small fakes; the
               bridge to Python is a list the test drains. Nothing is rendered.

  Python side  The message handler (userContentController…, act, staging, history, idle, caseenv) is cut out of
               release.py as it stands and executed with the real Store from store.py on a temporary profile
               folder. The model registry, worker processes, threads and attachment preparation are stand-ins,
               so no model, process, window or network is involved.

App.pump() carries messages both ways until nothing is left, so a test exercises the same round trips as the app:
click -> post -> handler -> store -> send -> receive -> page state.
"""
import ast, json, os, pathlib, subprocess, hashlib

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
JSC = '/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc'

FAKE_PAGE = r'''
// ---- stand-ins for the page ------------------------------------------------------------------------------------
var __posts=[],__notices=[],__timers=[],__now=0,__tid=0
function E(name){return {name,hidden:false,disabled:false,value:'',title:'',textContent:'',className:'',dataset:{},style:{},children:[],scrollHeight:20,
 replaceChildren(){this.children=[]},append(...c){this.children.push(...c)},setAttribute(k,v){this[k]=v},removeAttribute(){},addEventListener(){},focus(){},click(){if(!this.disabled&&this.onclick)this.onclick()},
 contains(){return false},querySelector(){return this.inner??=E('inner')},querySelectorAll(){return []},classList:{toggle(){},add(){},remove(){}},cloneNode(){return E(name)}}}
var q=E('q'),go=E('go'),composerBox=E('composerBox'),count=E('count'),clearDraftButton=E('clearDraftButton'),attachButton=E('attachButton'),attachbar=E('attachbar'),
 queueBar=E('queueBar'),editBar=E('editBar'),heading=E('heading'),statusText=E('statusText'),thread=E('thread'),modal=E('modal'),codepane=E('codepane'),notice=E('notice'),
 preview=E('preview'),find=E('find')
thread.children=[1];modal.open=false;statusText.parentElement=E('hint')
var document={body:E('body'),activeElement:null,getElementById:id=>E(id)}
var el=(p,t,s='',c='')=>{let a=E(t);a.textContent=s;a.className=c;p.append(a);return a}
var btn=(p,ic,label,fn,title)=>{let a=E('button');a.textContent=label||'';a.title=title||label||'';a.onclick=fn;p.append(a);return a}
var icon=()=>{},icons=()=>{},sidebar=()=>{},applyPrefs=()=>{},draw=()=>{},showTurn=()=>{},pickSkill=()=>{},devReceive=()=>false,caseOf=()=>'',chosenSkill='',agentFor='',settings=()=>{__notices.push('[Preferences opened]')}
var __by={},$=id=>__by[id]??=E(id),hubState=null,modelName=m=>(m.repo||m.key).split('/').pop(),modelLabel=()=>'mock model',setupWords=()=>null,shortName=n=>n,easyShow=()=>{},__asked=null
var message=(s,label,fn)=>{__notices.push(s)},announceText=()=>{},chatNow=()=>{}
var flow={from(){},dialog(){},panel(){},keep:()=>()=>{},page:()=>E('page')}   // how things move; nothing is drawn here
var post=(action,v={})=>{__posts.push(JSON.parse(JSON.stringify({action,...v})))}
var setTimeout=(fn,ms)=>{__timers.push({id:++__tid,at:__now+(ms||0),fn});return __tid},clearTimeout=id=>{__timers=__timers.filter(t=>t.id!==id)}
function advance(ms){let end=__now+ms;for(;;){let due=__timers.filter(t=>t.at<=end).sort((a,b)=>a.at-b.at)[0];if(!due)break;__timers=__timers.filter(t=>t!==due);__now=due.at;due.fn()}__now=end}
function FileReader(){this.readAsDataURL=file=>{setTimeout(()=>{this.result='data:application/octet-stream;base64,'+file.b64;this.onload()},file.delay||0)}}
function findButton(root,title){for(let c of root.children||[]){if(c&&c.name==='button'&&c.title===title)return c;let d=c&&findButton(c,title);if(d)return d}return null}
function chips(){return attachbar.children.map(c=>c.children.map(x=>x.children.map(y=>y.textContent).join(' | ')).join('').trim()+(c.className?' ['+c.className+']':''))}
// ---- the page's own composer code, cut from studio.html --------------------------------------------------------
'''

LOOP = r'''
// ---- command loop ------------------------------------------------------------------------------------------------
for(;;){let line=readline();if(line===undefined||line===null||line==='quit')break
 let out={};try{out.result=(0,eval)(line)}catch(e){out.error=String(e)+' '+(e.stack||'').split('\n')[0]}
 out.posts=__posts;__posts=[];let s;try{s=JSON.stringify(out)}catch(e){s=JSON.stringify({error:'unserializable result',posts:out.posts})}print(s)}
'''


def page_source(studio_html):
    """The composer code exactly as it is in studio.html, located by its own first and last words."""
    text = pathlib.Path(studio_html).read_text()
    lines = text.split('\n')

    def line(start):
        found = [l for l in lines if l.startswith(start)]
        assert len(found) == 1, 'expected one line starting %r, found %d' % (start, len(found))
        return found[0]

    def span(first, before):
        a, b = text.index('\n' + first) + 1, text.index('\n' + before)
        assert 0 < a < b
        return text[a:b]
    parts = [line('let current=1,all=[],rows=[]'), line('function saveDraft(){'), line('function setEditing('), line('function fill(v,all){'),
             span('function receive(v){', 'let queued=null'), span('let queued=null', 'window.onkeydown=')]
    routing = pathlib.Path(studio_html).parent / 'routing.js'   # which model answers: the page's own code too, except its dialog
    start = (pathlib.Path(studio_html).parent / 'firstrun.js').read_text(); back = next(l for l in start.split('\n') if l.startswith('function waitBack('))
    return '\n'.join([*parts, back]) + '\n' + routing.read_text() + routing.with_name('budget.js').read_text() + routing.with_name('compute.js').read_text() + '\nrouteQuestion=v=>{__asked=v.routeAsk}\n'


class Page:
    def __init__(self, studio_html, workdir):
        script = pathlib.Path(workdir) / 'page-under-test.js'
        script.write_text(FAKE_PAGE + page_source(studio_html) + LOOP)
        self.p = subprocess.Popen([JSC, str(script)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.posts = []

    def js(self, code):
        """Evaluate one line in the page; anything the page posted is collected in self.posts."""
        assert '\n' not in code
        self.p.stdin.write(code + '\n')
        self.p.stdin.flush()
        raw = self.p.stdout.readline()
        if not raw:
            raise RuntimeError('the JavaScript shell stopped: ' + code)
        out = json.loads(raw)
        if 'error' in out:
            raise RuntimeError('page error in %r: %s' % (code, out['error']))
        self.posts += out['posts']
        return out.get('result')

    def close(self):
        try:
            self.p.stdin.write('quit\n')
            self.p.stdin.flush()
        except Exception:
            pass
        self.p.wait(timeout=5)


class FakeJob:
    pid = 0

    def poll(self):
        return None


class Backend:
    """release.py's message handler, run on a real Store in the current (temporary) folder."""

    NAMES = ('visit', 'ours', 'quell', 'sweep', 'userContentController_didReceiveScriptMessage_', 'act', 'staging', 'history', 'answerwaiting', 'putanswer', 'keepanswer', 'keepanswers', 'idle', 'caseenv', 'edition', 'computed', 'heavy',
             'keeptyped', 'copies', 'engaged', 'leave', 'applicationShouldTerminate_', 'windowShouldClose_', 'applicationWillTerminate_', 'windowWillClose_')
    STATE = ('typed', 'unsaved', 'copying')                                     # module-level variables taken from release.py when it has them

    def __init__(self, release_py):
        import runpy, shutil, sys, tempfile, base64, uuid, time, types
        self.sent, self.errors, self.threads, self.jobs, self.starts = [], [], [], [], []   # starts: a message without a model
        self.terminated, self.alerts, self.alert_answer = False, 0, 1000      # 1000: the alert's first button, Cancel
        self.model = {'runtime': 'local', 'key': 'mock'}     # what the stand-in model registry answers; an Exception is raised
        self.installed, self.fits = {}, {}                   # models on this Mac, and what is known of their memory
        store = runpy.run_path(str(PROJECT / 'store.py'))['Store']()
        outer = self

        class Refused(Exception):
            pass

        def stage(source, name):                              # stand-in for attachments.stage: no parsing, no thumbnails
            raw = pathlib.Path(source).read_bytes()
            if raw.startswith(b'REFUSE'):
                raise Refused('This kind of file cannot be attached.')
            sid, ext = 'm' + hashlib.sha256(raw + name.encode()).hexdigest()[:10], pathlib.Path(name).suffix.lower()
            pathlib.Path('drafts').mkdir(mode=0o700, exist_ok=True)
            (pathlib.Path('drafts') / (sid + ext)).write_bytes(raw)
            return dict(id=sid, file=sid + ext, name=name, kind='text', label='Text', size=len(raw), sha256=hashlib.sha256(raw).hexdigest(), ext=ext)

        class Thread:
            def __init__(self, target=None, args=(), daemon=None):
                self.target, self.args = target, args

            def start(self):
                outer.threads.append(self)

        def popen(*a, **k):
            job = FakeJob()
            outer.jobs.append(job)
            return job

        def active():
            if isinstance(outer.model, Exception):
                raise outer.model
            return outer.model
        ns = types.SimpleNamespace
        backup = ns(own=ns(**runpy.run_path(str(PROJECT / 'own.py'))))
        nothing = lambda *a: None

        class Alert:                                          # stand-in for the "Quit DENBOX AI?" question
            alloc = classmethod(lambda c: c())
            init = lambda s: s
            setMessageText_ = setInformativeText_ = addButtonWithTitle_ = lambda s, v: None

            def runModal(s):
                outer.alerts += 1
                return outer.alert_answer

        def terminate(_):                                     # what macOS does with app.terminate_: ask, then tell
            if g['applicationShouldTerminate_'](outer.this, None) == 1:
                g['applicationWillTerminate_'](outer.this, None)
                outer.terminated = True
        self.ns = g = dict(
            json=json, pathlib=pathlib, shutil=shutil, sys=sys, os=os, tempfile=tempfile, base64=base64, uuid=uuid, time=time,
            store=store, backup=backup, db=store.db, job=None, background=None, voice=None, talk=None, measuring={}, warm=None, said_boot=True, made=dict(note=''), STYLES={}, speech={}, comptask=lambda q: None,
            send=lambda data: self.sent.append(json.loads(json.dumps(dict(data, route=self.ns['routes'].view(store.current, active() if not isinstance(self.model, Exception) else None)) if 'rows' in data else data))),
            traceback=ns(print_exc=lambda: self.errors.append(sys.exc_info()[1])),
            threading=ns(Thread=Thread), giveway=lambda: None, endtest=lambda: None, endmeasure=lambda: None, subprocess=ns(Popen=popen),
            attachments=ns(DRAFTS=pathlib.Path('drafts'), MAX_FILES=10, stage=stage, Refused=Refused),
            outgoing=ns(**runpy.run_path(str(PROJECT / 'outgoing.py'))), cast=ns(**runpy.run_path(str(PROJECT / 'characters.py'))), hub=ns(active=active, trouble=lambda: "", ENGINE=dict(own=lambda r: r != 'cloud'), SERVER=dict(KINDS={}), TESTED=dict(coded=lambda e: False, look=lambda k, e: dict(can={})), installed=lambda: dict(self.installed), _record=lambda k, e: dict(e, key=k), fits=lambda *a: dict(self.fits)), agent=ns(busy=lambda: False, stop=nothing, sweep=nothing), meter=ns(close=nothing), turns=ns(close=nothing, before=lambda *a: (None, None), ends=lambda q: None, OPS=()), chatting=lambda: False, link=ns(born=lambda kind, process: None, close=nothing), tuned=lambda: dict(HARBOR_POWER='Balanced'), powermode=lambda: ('Balanced', ''), perf=ns(remember=lambda *a: None), hubvault=ns(get=lambda k: None),
            flights=runpy.run_path(str(PROJECT / 'flight.py'))['shared'](), leaving=False, begun=lambda: None, health=ns(end=nothing), quitting=ns(set=nothing, is_set=lambda: False), boot=dict(safe=False), talkstop=nothing, webwin=ns(close=nothing), appwin=ns(close=nothing),
            dev=ns(shut=nothing, terms={}, unsaved=0), app=ns(terminate_=terminate),
            A=ns(NSTerminateNow=1, NSTerminateCancel=0, NSAlertSecondButtonReturn=1001, NSAlert=Alert),
            extend=ns(skill=lambda name: {'text': ''}), Trouble=type('Trouble', (Exception,), {}),
            lookups={}, lookup=lambda *a: None, folders=runpy.run_path(str(PROJECT / 'folder.py')), folderword=lambda q: '', restdesk=dict(wanted=lambda q: False), onmain=lambda f: f(), AppHelper=ns(callAfter=lambda f, *a: f(*a)), noteborn=lambda *a: None, cool=lambda: None, zoomed=lambda: 1, limited=lambda model: {}, lengths=lambda model, pictures=0: [], budget=ns(**runpy.run_path(str(PROJECT / 'budget.py'))), compute=ns(**runpy.run_path(str(PROJECT / 'compute.py'))), computing={}, stop=lambda: None, knowstop=lambda: None, autostart=lambda: self.starts.append(store.current), answered_by={}, stayed={}, heard=[], run=lambda *a: None, converse=lambda *a: None)
        g['profiles'] = g['compute'].Profiles(pathlib.Path(store.db.execute('pragma database_list').fetchone()[2]).parent / 'lab/compute.json'); store.gone = g['profiles'].forget
        g['routes'] = runpy.run_path(str(PROJECT / 'routing.py'))['Routes'](store.db, g['hub'], lambda: store.prefs)
        tree = ast.parse(pathlib.Path(release_py).read_text())
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(isinstance(n, ast.Name) and n.id in self.STATE for n in node.targets):
                exec(compile(ast.Module(body=[node], type_ignores=[]), str(release_py), 'exec'), g)
        wanted = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name in self.NAMES}
        assert set(wanted) == set(self.NAMES), sorted(set(self.NAMES) - set(wanted))
        for node in wanted.values():
            node.decorator_list = []
            exec(compile(ast.Module(body=[node], type_ignores=[]), str(release_py), 'exec'), g)
        self.store = store
        g['delegate'] = self.this = ns(act=lambda x: g['act'](self.this, x))

    def handle(self, message):
        """One message from the page, through the real entry point (including its try/except)."""
        body = json.dumps(message)
        msg = type('Msg', (), {'frameInfo': lambda s: type('F', (), {'isMainFrame': lambda s: True})(), 'body': lambda s: body})()
        self.ns['userContentController_didReceiveScriptMessage_'](self.this, None, msg)

    def harness_faults(self):
        """Errors that mean the rig is missing a stand-in, as opposed to a failure a test injected on purpose."""
        return [e for e in self.errors if isinstance(e, (NameError, AttributeError))]

    def run_threads(self):
        pending, self.threads = self.threads, []
        for t in pending:
            t.target(*t.args)

    def answer(self, text='A mock answer.'):
        """Stand-in for the model finishing: fill in the waiting message and tell the page."""
        self.store.db.execute('update turns set response=? where response is null', (text,))
        self.store.db.commit()
        self.ns['job'] = None
        self.ns['history']()

    def close(self):
        self.store.db.close()


class App:
    """A page and a backend on one profile folder. restart() throws both away and starts again on the same folder."""

    def __init__(self, profile, release_py=None, studio_html=None):
        self.profile, self.release_py = pathlib.Path(profile), pathlib.Path(release_py or PROJECT / 'release.py')
        beside = self.release_py.parent / 'studio.html'             # a patched release.py is tested with the page next to it
        self.studio_html = studio_html or (beside if beside.is_file() else PROJECT / 'studio.html')
        self.page = self.backend = None
        self.start()

    def start(self):
        os.chdir(self.profile)
        for folder in ('artifacts', 'hf-local'):                 # the launcher creates these before the program starts
            (self.profile / folder).mkdir(exist_ok=True)
        self.backend = Backend(self.release_py)
        self.page = Page(self.studio_html, self.profile)
        self.page.js("post('load')")
        self.pump()

    def restart(self):
        """Stop abruptly and reopen, as CHAT-01A's rig did: no quit handler runs (a crash or a forced quit)."""
        self.page.close()
        self.backend.close()
        self.start()

    def quit(self, how='quit'):
        """A normal quit (Cmd+Q, the menu) or closing the window, through release.py's own handlers, then reopen.
        Returns False if the app asked "Quit DENBOX AI?" and the answer was Cancel; the app then keeps running."""
        b = self.backend
        if how == 'quit':
            b.ns['app'].terminate_(None)
        else:
            if b.ns['windowShouldClose_'](b.this, None):
                b.ns['windowWillClose_'](b.this, None)
        assert not b.errors, 'an error was logged while quitting: %r' % b.errors
        if not b.terminated:
            return False
        self.page.close()
        self.backend.close()
        self.start()
        return True

    def pump(self):
        for _ in range(50):
            moved = False
            while self.page.posts:
                self.backend.handle(self.page.posts.pop(0))
                moved = True
            while self.backend.sent:
                self.page.js('receive(%s)' % json.dumps(self.backend.sent.pop(0)))
                moved = True
            if not moved:
                faults = self.backend.harness_faults()
                assert not faults, 'the rig is missing a stand-in: %r' % faults
                return
        raise AssertionError('messages never settled')

    def js(self, code):
        result = self.page.js(code)
        self.pump()
        return result

    # ---- what a person does -------------------------------------------------------------------------------------
    def type(self, text):
        self.js('q.value=%s;q.oninput()' % json.dumps(text))

    def drop(self, name, content='synthetic file\n', delay=0):
        import base64
        self.js('addFiles([{name:%s,size:%d,b64:%s,delay:%d}])' % (json.dumps(name), len(content), json.dumps(base64.b64encode(content.encode()).decode()), delay))

    def wait(self, ms):
        self.js('advance(%d)' % ms)
        self.backend.run_threads()
        self.pump()

    def send(self):
        self.js('go.click()')

    def new_chat(self):
        self.js("saveDraft();post('new',{project:'',temp:false})")       # the body of newChat() in studio.html
        return self.js('current')

    def open_chat(self, room):
        self.js("saveDraft();post('select',{id:%d})" % room)             # the chat button's handler in studio.html
        assert self.js('current') == room

    # ---- what a person sees, and what is on disk ----------------------------------------------------------------
    def composer(self):
        return {'text': self.js('q.value'), 'files': self.js('staged.map(c=>c.name)'), 'state': self.js('composerState()')}

    def stored(self, room):
        draft = self.backend.store.db.execute('select draft from rooms where id=?', (room,)).fetchone()[0]
        return {'draft': draft, 'files': [c['name'] for c in self.backend.store.staged(room)]}

    def turns(self, room):
        return [dict(question=r[0], response=r[1], attached=[a['name'] for a in json.loads(r[2] or '[]')])
                for r in self.backend.store.db.execute('select question,response,attached from turns where room=? order by id', (room,))]

    def notices(self):
        return self.js('__notices.splice(0)')

    def close(self):
        self.page.close()
        self.backend.close()
