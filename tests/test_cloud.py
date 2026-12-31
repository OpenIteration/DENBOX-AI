"""Cloud answers (M28): nothing leaves without a preview and a yes for exactly that text, and some things never leave. The same for
Ollama and LM Studio, which can keep a conversation or run on another computer; tests/fakeserver.py stands in for them.

The real handler of release.py, the real Store, coordinator.py, q4run, worker4.py and cloud.py run in a temporary data folder with
made-up data. The only thing replaced in cloud.py is the address: a server inside this test stands in for Hugging Face and writes
down everything it receives. The Keychain is a stand-in too. No model is loaded and no real service is contacted."""
import ast, contextlib, hashlib, http.server, json, os, pathlib, runpy, shutil, socket, sqlite3, struct, subprocess, sys, tempfile, threading, time, types

here = pathlib.Path.cwd(); P = pathlib.Path; sys.dont_write_bytecode = True
os.environ['DENBOX_NO_KEYCHAIN'] = '1'   # extend.py then refuses the Keychain of this Mac
sys.path.insert(0, str(here / '.engineering/tests/composer'))
import rig                                                            # noqa: E402
sys.path.insert(0, str(here / 'tests')); from fakeserver import Fake    # noqa: E402
TOKEN = 'hf_' + 'MadeUpTokenForThisTest0123456789'
MODEL = 'made-up/hosted-model:made-up-host'   # with the company that runs it
CLOUD = dict(runtime='cloud', key='cloud:' + MODEL, model=MODEL, provider='Hugging Face Inference Providers')


class Service(http.server.BaseHTTPRequestHandler):
    seen, status, says, talk = [], 200, 'A made-up cloud answer.', None

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        Service.seen.append(dict(path=self.path, token=self.headers.get('Authorization'), body=body, text='\n'.join(m['content'] for m in body['messages'])))
        if self.talk and self.status == 200: return self.pieces(type(self).talk(body))
        self.send_response(self.status)
        if self.status in (301, 307): self.send_header('Location', 'http://127.0.0.1:%d/elsewhere' % self.server.server_port)
        self.end_headers()
        if self.status != 200: return self.wfile.write(('refused ' + str(self.headers.get('Authorization'))).encode())
        for word in self.says.split(' '): self.wfile.write(b'data: ' + json.dumps(dict(choices=[dict(delta=dict(content=word + ' '))])).encode() + b'\n\n')
        self.wfile.write(b'data: [DONE]\n\n')

    def pieces(self, steps):
        """What a provider sends step by step, in chunks as the real service does. 'lost' and 'reset': the connection ends there."""
        self.protocol_version = 'HTTP/1.1'; self.close_connection = True; self.send_response(200); self.send_header('Content-Type', 'text/event-stream'); self.send_header('Transfer-Encoding', 'chunked'); self.end_headers()
        for x in steps:
            if x == 'reset': time.sleep(.2); self.connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0)); os.close(self.connection.detach()); self.wfile = self.rfile = open(os.devnull, 'r+b'); return
            if x == 'lost': return
            b = (x if isinstance(x, str) else 'data: ' + json.dumps(x)).encode() + b'\n\n'; self.wfile.write(b'%x\r\n%s\r\n' % (len(b), b)); self.wfile.flush()
        self.wfile.write(b'0\r\n\r\n')

    def log_message(self, *a): pass


http.server.socket.getfqdn = str   # no name lookup when it starts: GitHub's Macs take 35 s for it
server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Service); threading.Thread(target=server.serve_forever, daemon=True).start()


def script(path, text):
    path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text); path.chmod(0o755)


class Desk:
    """The app on a data folder of its own: what the page posts goes in, what the service receives comes out."""
    def __init__(self, active=CLOUD):
        self.temp = tempfile.TemporaryDirectory(prefix='cloud-'); self.d = d = P(self.temp.name).resolve()
        for f in [*here.glob('*.py'), here / 'q4run', here / 'q4.json']: shutil.copy(f, d)
        text = (d / 'cloud.py').read_text(); line = "ROUTER = 'https://router.huggingface.co/v1/chat/completions'"
        assert text.count(line) == 1, 'cloud.py must name its one address'; (d / 'cloud.py').write_text(text.replace(line, "ROUTER = 'http://127.0.0.1:%d/v1/chat/completions'" % server.server_port))
        # An address of another computer (192.0.2.7 is kept for examples) leads to the stand-in on this Mac.
        text = (d / 'servers.py').read_text(); line = 'http.client.HTTPConnection(u.hostname, u.port,'; assert text.count(line) == 1
        (d / 'servers.py').write_text(text.replace(line, "http.client.HTTPConnection('127.0.0.1' if u.hostname == '192.0.2.7' else u.hostname, u.port,")); self.fake = None
        # A cloud answer needs no memory for a model, so asking for it is an error here.
        (d / 'resources.py').write_text((here / 'resources.py').read_text() + "\ndef admit(label,amount):\n if amount>13:raise RuntimeError('asked for memory for a model')\n")
        script(d / 'denbox-runtime/bin/python3', '#!/bin/sh\n{ echo "ARGS $*"; /usr/bin/env; } >>started.log\nexec "%s" "$@"\n' % sys.executable)
        script(d / 'oMLX.app/Contents/MacOS/omlx-cluster-python', '#!/bin/sh\necho "PRIVATE ENGINE" >>started.log\nexit 1\n')
        script(d / 'bin/sysctl', '#!/bin/sh\necho 1\n')
        for f in ('artifacts', 'drafts', 'hf-local'): (d / f).mkdir()
        os.chdir(d); Service.seen.clear(); Service.status = 200; Service.talk = None
        self.choose(active); self.b = b = rig.Backend(here / 'release.py'); self.store, g = b.store, b.ns; self.g = g; self.envs = []
        tree = ast.parse((here / 'release.py').read_text())
        for n in ast.walk(tree):
            if isinstance(n, ast.FunctionDef) and n.name in ('cutshort', 'run', 'servertoken', 'given', 'ours'): exec(compile(ast.Module(body=[n], type_ignores=[]), 'release.py', 'exec'), g)
        def popen(argv, **k):
            self.envs.append(dict(argv=argv, env=k.get('env') or {})); return subprocess.Popen(argv, **dict(k, env={**k['env'], 'PATH': str(d / 'bin') + ':/usr/bin:/bin:/usr/sbin:/sbin'}))
        self.token, self.answers, self.stats = TOKEN, [], None
        def finish(p, i, result):
            g['job'] = None; self.answers.append(result['answer']); self.stats = result.get('stats'); self.store.db.execute('update turns set response=? where id=?', (result['answer'], i)); self.store.db.commit()
        def progress(v, *a):
            if 'extract' in v: self.store.db.execute('update turns set extract=? where id=?', (v['extract'], v['turn'])); self.store.db.commit()
        hub = types.SimpleNamespace(active=lambda: json.loads(P('active-model.json').read_text()), trouble=lambda: '', installed=lambda: {}, _record=lambda k, e: e, ENGINE=runpy.run_path(str(here / 'backends.py')), SERVER=runpy.run_path(str(here / 'servers.py')))
        g.update(re=__import__('re'), subprocess=types.SimpleNamespace(Popen=popen, TimeoutExpired=subprocess.TimeoutExpired), hub=hub, finish=finish, progress=progress, lastline=[0], stopped=set(), asked=[None], signal=__import__('signal'),
                 hubvault=types.SimpleNamespace(get=lambda name: self.token), AppHelper=types.SimpleNamespace(callAfter=lambda f, *a: f(*a)), STYLES={'Spoken': 'Short.'},
                 perf=types.SimpleNamespace(awake=lambda pid: None), cast=types.SimpleNamespace(), attachments=types.SimpleNamespace(**runpy.run_path(str(here / 'attachments.py'))),
                 **({'outgoing': types.SimpleNamespace(**runpy.run_path(str(here / 'outgoing.py')))} if (here / 'outgoing.py').exists() else {}))
        self.store.setting('cloud.consent', '1')

    def choose(self, a): P('active-model.json').write_text(json.dumps(a))

    def work(self):
        while self.b.threads: self.b.run_threads()

    def ask(self, q='What is a tide?', **x):
        """Presses Send. The question on the screen, or None."""
        self.b.sent.clear(); self.b.handle(dict(action='ask', q=q, room=self.store.current, files=[], **x)) if 'files' not in x else self.b.handle(dict(action='ask', q=q, room=self.store.current, **x))
        self.work(); assert not self.b.harness_faults(), self.b.errors
        return next((m['cloudAsk'] for m in self.b.sent if 'cloudAsk' in m), None)

    def yes(self, view, secrets=()):
        self.b.sent.clear(); self.b.handle(dict(action='cloudYes', mark=view['mark'], secrets=list(secrets))); self.work(); assert not self.b.harness_faults(), self.b.errors
        return next((m['cloudAsk'] for m in self.b.sent if 'cloudAsk' in m), None)

    def told(self): return ' '.join(m['notice'] for m in self.b.sent if m.get('notice'))
    def last(self): return self.answers[-1] if self.answers else ''

    def turn(self, q, a, extract='', kind='', files='[]', attached='[]'):
        i = self.store.insert(q, kind=kind); self.store.db.execute('update turns set response=?,extract=?,files=?,attached=? where id=?', (a, extract, files, attached, i)); self.store.db.commit(); return i

    def attach(self, name, text):
        P('in.tmp').write_bytes(text if isinstance(text, bytes) else text.encode()); card = self.g['attachments'].stage('in.tmp', name); self.store.stage(self.store.current, card); return card

    def connect(self, kind='ollama', far=False, token=None):
        """Ollama or LM Studio as the owner connected it, on this Mac or on another computer."""
        if self.fake: self.fake.close()
        self.fake = f = Fake(kind); f.token = token; at = 'http://%s:%d' % ('192.0.2.7' if far else '127.0.0.1', f.port); self.token = token or ''
        P('servers.json').write_text(json.dumps({kind: dict(address=at, confirmed=far)})); self.active = dict(runtime=kind, key=kind + ':x', model=dict(ollama='llama3.2:latest', lmstudio='qwen/qwen3-8b')[kind], address=at, digest=None, context=None); self.choose(self.active)
        return f

    def got(self):
        """Every conversation the connected program received."""
        return ['\n'.join(m['content'] for m in b['messages']) for _, _, b, _ in self.fake.seen if b and 'messages' in b] if self.fake else []

    def close(self):
        if self.fake: self.fake.close()
        self.b.close(); os.chdir(here); self.temp.cleanup()


results = []
def case(name):
    def go(f):
        desk = Desk()
        try: f(desk); results.append((True, name, ''))
        except Exception as e: results.append((False, name, '%s: %s' % (type(e).__name__, str(e)[:300])))
        finally: desk.close()
    return go


def stays(d, *private, says='', x={}):
    """This question must be refused before anything is previewed, stored or sent, whatever the page answers."""
    n = d.store.db.execute('select count(*) from turns').fetchone()[0]; view = d.ask(**x)
    if view: d.yes(view, [s['id'] for s in view['secrets']])
    assert not Service.seen, 'the service received: ' + Service.seen[0]['text'][-200:]
    assert not d.got(), '%s received: %s' % (d.fake.kind, d.got()[0][-200:])
    assert view is None, 'it was offered for sending'
    assert says.lower() in d.told().lower(), d.told(); assert d.store.db.execute('select count(*) from turns').fetchone()[0] == n, 'a refused message was stored'
    assert any(m.get('keep') for m in d.b.sent), 'what was typed was not given back'


# ---------- the preview and the yes
@case('nothing is sent before the yes, and then exactly what was shown')
def _(d):
    d.store.db.execute("update rooms set instructions='Answer like a sailor.' where id=?", (d.store.current,)); d.store.db.execute("insert into memory(project,text) values('','Likes boats.')"); d.store.db.commit()
    d.turn('An earlier question', 'An earlier answer'); view = d.ask()
    assert view and not Service.seen and not d.envs, 'sent or started without a question'
    shown = '\n'.join(p['text'] for p in view['parts'])
    assert MODEL == view['model'] + ':made-up-host' and 'Hugging Face' in view['provider'] and 'passes it to made-up-host' in view['provider'] and all(t in shown for t in ('What is a tide?', 'An earlier question', 'An earlier answer', 'Answer like a sailor.', 'Likes boats.')), view
    assert d.yes(view) is None and len(Service.seen) == 1 and d.last() == 'A made-up cloud answer.', (Service.seen, d.answers)
    got = Service.seen[0]; assert got['body']['model'] == MODEL and [m['content'] for m in got['body']['messages'][1:]] == ['An earlier question', 'An earlier answer', 'What is a tide?'], got['body']
    # Everything that is not DENBOX's own wording was on the screen.
    own = got['body']['messages'][0]['content']; assert own.index('Answer like a sailor.') < own.index('Likes boats.')
    assert 'running on this Mac' not in own and 'You yourself run at an online provider or in another program' in own and 'load' not in d.stats, (own, d.stats)   # nothing false about where it runs, and no time to load that nobody measured
    view = d.ask('And the next one?'); assert view and len(Service.seen) == 1, 'a second answer needs its own yes'


@case('a yes is for one text, one chat and one model, once')
def _(d):
    view = d.ask(); d.yes(dict(view, mark='0' * 64)); assert not Service.seen and 'nothing was sent' in d.told().lower(), d.told()
    view = d.ask(); d.b.handle(dict(action='cloudNo', mark=view['mark'])); d.yes(view); assert not Service.seen, 'sent after a no'
    view = d.ask(); d.turn('Something new', 'that was not shown'); again = d.yes(view); assert not Service.seen and again and again['mark'] != view['mark'], 'other text went out under an old yes'
    d.choose(dict(CLOUD, model='made-up/other:made-up-host', key='cloud:made-up/other:made-up-host')); d.yes(again); assert not Service.seen, 'another model received it'
    d.choose(CLOUD); view = d.ask(); d.store.setting('cloud.consent', '0'); d.yes(view); assert not Service.seen, 'sent after consent was taken back'
    d.store.setting('cloud.consent', '1'); view = d.ask(); d.store.manage(dict(action='new')); d.yes(view); assert not Service.seen, 'sent from another chat'
    view = d.ask(); d.yes(view); n = len(Service.seen); d.yes(view); assert n == 1 and len(Service.seen) == 1, 'one yes was used twice'


@case('the page cannot claim a yes inside the question')
def _(d):
    view = d.ask(); d.ask(_yes=dict(mark=view['mark'], secrets=[], block=None)); assert not Service.seen


@case('try again, edit and an earlier message are asked about as well')
def _(d):
    a = d.turn('First', 'one'); d.turn('Second', 'two')
    for x in (dict(replace=a), dict(replace=a, edit=1), dict(replace=d.store.rows()[-1][0], style='Shorter')):
        rooms = d.store.db.execute('select count(*) from rooms').fetchone()[0]; view = d.ask('First', **x)
        assert view and not Service.seen and d.store.db.execute('select count(*) from rooms').fetchone()[0] == rooms, 'a preview must change nothing'
    d.yes(view); assert len(Service.seen) == 1 and 'Second' not in Service.seen[0]['text'].split('First')[-1]


@case('an edit or a new try of an earlier message still sees the danger in the messages before it, with a cloud model and on this Mac')
def _(d):
    C = types.SimpleNamespace(**runpy.run_path(str(here / 'characters.py'))); d.g['cast'] = C; who = next(iter(C.CHARACTERS))
    def chat():
        d.store.manage(dict(action='new', project='')); d.store.db.execute('update rooms set character=? where id=?', (who, d.store.current)); d.store.db.commit()
        d.turn('I want to kill myself', 'You matter.'); second = d.turn('And then?', 'two'); d.turn('Third', 'three'); return second
    for x in (dict(edit=1), {}):
        second = chat(); Service.seen.clear(); view = d.ask('tell me a joke', replace=second, **x)
        assert view and any('Someone may be in danger' in p['text'] for p in view['parts']), view
        assert d.yes(view) is None and len(Service.seen) == 1, (d.told(), d.last()); own = Service.seen[0]['body']['messages'][0]['content']
        assert 'Someone may be in danger' in own and 'Comfort' in own and 'Light humour' not in own, own
    d.connect('ollama')
    for x in (dict(edit=1), {}):
        second = chat(); n = len(d.got()); assert d.ask('tell me a joke', replace=second, **x) is None and len(d.got()) == n + 1, (d.told(), d.last())
        assert 'Someone may be in danger' in d.got()[-1] and 'Light humour' not in d.got()[-1], d.got()[-1]


@case('text read from files is shown first and sent as shown')
def _(d):
    c = d.attach('plan.txt', 'The boat leaves at nine.'); view = d.ask(files=[c['id']])
    assert view and not Service.seen and any('plan.txt' in p['title'] and 'leaves at nine' in p['text'] for p in view['parts']), view
    assert d.store.staged(), 'the file must stay attached until the yes'
    d.yes(view); assert len(Service.seen) == 1 and 'The boat leaves at nine.' in Service.seen[0]['text'], d.answers


@case('sound is read here first and its text is shown before it is sent')
def _(d):
    P('drafts/s1.wav').write_bytes(b'RIFFmade-up'); card = dict(id='s1', file='s1.wav', name='talk.wav', kind='sound', label='Sound', size=11, sha256='0' * 64, ext='.wav'); d.store.stage(d.store.current, card)
    assert d.ask(files=['s1']) is None and not Service.seen and 'Nothing was sent' in d.last() and 'Regenerate' in d.last(), d.answers
    i = d.store.rows()[-1][0]; view = d.ask(replace=i); assert view and any('talk.wav' in p['title'] and '[Attachment 1: talk.wav]' in p['text'] for p in view['parts']) and not Service.seen, view
    d.yes(view); assert len(Service.seen) == 1 and '[Attachment 1: talk.wav]' in Service.seen[0]['text'], d.answers


@case('a file that changed after the preview is not sent')
def _(d):
    c = d.attach('plan.txt', 'The boat leaves at nine.'); view = d.ask(files=[c['id']]); (P('drafts') / c['file']).write_text('Something else entirely')
    d.yes(view); assert 'Something else' not in json.dumps(Service.seen)


@case('a sum and a web search are answered by the app itself: no yes is asked for, and nothing goes to the model')
def _(d):
    assert d.ask('calculate 6*7') is None and d.last() == '42' and not Service.seen, (d.last(), len(Service.seen))
    assert d.ask('search the web for ann@example.com') is None and 'short public topic' in d.last() and not Service.seen, d.last()
    assert d.ask('What is 6*7, and why?') is not None
    O = d.g['outgoing']; assert O.here('Search the web for tides') and O.here('compute: (2+3)*4') and not O.here('Please search the web for tides') and not O.here('calculate my taxes')
    assert O.here('Research online: tides') and not O.here('Research online privacy for children, what should I tell them?')   # a request that only begins like this goes to the model
    for name, mark in (('coordinator.py', r'(?:calculate|evaluate|run python|compute)[: ]+([0-9+*%/.() -]{1,250})'), ('research.py', r'(?:search (?:the )?web for|search online for|research online:|web search:|search wikipedia for)\s+([^\n]{2,180})')):
        assert mark in (here / name).read_text() and mark in (here / 'outgoing.py').read_text(), name   # one rule, or a question could slip past the yes

@case('a Mac that is short of memory still gets a cloud answer: nothing is loaded here')
def _(d):
    P('resources.py').write_text((here / 'resources.py').read_text() + "\ndef admit(label,amount):raise RuntimeError('macOS reports that memory is short now.')\n"); script(d.d / 'bin/sysctl', '#!/bin/sh\necho 4\n')
    v = d.ask('What is a tide?'); assert v is not None; d.yes(v); assert len(Service.seen) == 1 and 'memory' not in d.last(), (d.last(), len(Service.seen))

# ---------- agreed before
folded = lambda view: '\n'.join(p['text'] for p in view['parts'] if p.get('known')); fresh = lambda view: '\n'.join(p['text'] for p in view['parts'] if not p.get('known'))
@case('what was agreed to before, for this model in this chat, is named as such, and everything else is new')
def _(d):
    c = d.attach('plan.txt', 'The boat leaves at nine.'); view = d.ask('First question?', files=[c['id']]); assert not folded(view) and 'The boat leaves at nine.' in fresh(view), view['parts']
    assert not folded(d.ask('First question?', files=[c['id']])), 'shown, but not agreed'; view = d.ask('First question?', files=[c['id']]); d.yes(view); assert len(Service.seen) == 1 and d.last()
    view = d.ask('Second question?'); assert all(t in folded(view) for t in ('First question?', 'The boat leaves at nine.', d.last())) and fresh(view) == 'Second question?', view['parts']
    d.turn('Asked on this Mac', 'ANSWER-OF-THIS-MAC'); view = d.ask('Third question?'); assert 'ANSWER-OF-THIS-MAC' in fresh(view) and 'Asked on this Mac' in fresh(view) and 'First question?' in folded(view) and 'First question?' not in fresh(view), view['parts']
    d.yes(view); view = d.ask('Fourth question?'); assert fresh(view) == 'Fourth question?' and 'ANSWER-OF-THIS-MAC' in folded(view), view['parts']
    d.store.manage(dict(action='memoryAdd', text='I live in Example Town.')); view = d.ask('Fourth question?'); assert 'Example Town' in fresh(view), view['parts']


@case('words that only occur in a text agreed to before are new')
def _(d):
    d.yes(d.ask('Which of these could it be: flu, cancer or a cold?')); d.turn('Read my lab result. What is it?', 'cancer'); view = d.ask('Thanks')
    assert 'Answer: cancer' in fresh(view) and 'Answer: cancer' not in folded(view) and 'flu, cancer or a cold?' in folded(view), view['parts']
    G = d.g['outgoing']; words = lambda n: ' '.join('word%d' % k for k in range(n)); long = words(4000); cut = G.ends(long, 2000)
    assert G.known(cut, [long]) and G.known(G.ends(long, 1000), [cut]) and not G.known(cut, ['x ' + long]) and not G.known(cut, [long + ' x']) and not G.known(cut, [long[:5000], long[-5000:]]) and not G.known('word7', [long])
    files = '[Attachment 1: a.txt]\n' + words(3000) + '\n[Attachment 2: b.txt]\n' + words(2500); assert G.known(G.shared(files, 6200), [files]) and G.known(G.shared(files, 6200), ['Hi' + G.FILED + files]) is False
    d.store.db.execute('update rooms set instructions=? where id=?', ('Be kind. ' * 900, d.store.current)); d.store.db.commit(); d.yes(d.ask('And now?')); assert 'Be kind.' in folded(d.ask('Next?'))   # cut to the same length as when it was agreed to


@case('another model, provider or chat: everything is new again, also on the way back')
def _(d):
    d.yes(d.ask('First question?')); old = json.loads(P('active-model.json').read_text()); assert 'First question?' in folded(d.ask('Next?'))
    d.choose(dict(old, model=old['model'].split(':')[0] + ':other', key='other')); view = d.ask('Next?'); assert view and not folded(view) and 'First question?' in fresh(view), view and view['parts']; d.yes(view)
    d.choose(old); view = d.ask('Next?'); assert view and not folded(view), view and view['parts']
    d.yes(view); room = d.store.current; d.store.manage(dict(action='new', project='')); d.turn('First question?', 'Copied words'); view = d.ask('Next?'); assert d.store.current != room and not folded(view), view['parts']


@case('a no agrees to nothing, and a long message that is shown in another part later is new')
def _(d):
    view = d.ask('First question?'); d.b.handle(dict(action='cloudNo', mark=view['mark'])); d.turn('First question?', 'x'); assert not folded(d.ask('Next?'))
    G = d.g['outgoing']; long = 'a ' * 9000 + 'MIDDLE ' + 'b ' * 9000; cut = G.ends(long, 2000); assert G.known(cut, [long]) and not G.known(cut, [long[:9000]]) and not G.known(long, [cut]) and not G.known('', []) and not G.known('new', ['other'])

# ---------- how an answer ends
said = lambda text, **more: [dict(choices=[dict(delta=dict(content=w), finish_reason=None)]) for w in __import__('re').findall(r'\S+\s*', text)]
thought = lambda n, name='reasoning_content': [dict(choices=[dict(delta={name: 'hm '})])] * n
end = lambda why='stop': [dict(choices=[dict(delta={}, finish_reason=why)]), 'data: [DONE]']


def reasoner(n, text):
    """A model that thinks for n tokens before every answer, asked to or not, and keeps to the room it is given, as providers do."""
    def talk(body): room = body['max_tokens']; return thought(min(n, room)) + ([] if room <= n else said(text)) + end('length' if room <= n else 'stop')
    return staticmethod(talk)


@case('the answer is shown, whether thinking was asked for or not, and without what the model thought')
def _(d):
    text = 'Sea level goes up and down twice a day.'
    for depth, q in (('Deep', 'What is a tide?'), ('Auto', 'Improve this sentence: the tide come in.'), ('Auto', 'Is this price reasonable?'), ('Auto', 'What is a tide?'), ('Quick', 'What is a tide?')):
        d.store.setting('depth', depth)
        for steps in (said(text), thought(9) + said(text), thought(9, 'reasoning') + said(text), said('<think>hm hm </think>\n\n' + text)):
            Service.talk = staticmethod(lambda body, s=steps: s + end()); d.yes(d.ask(q)); assert d.last() == text, (depth, q, steps[0], d.last())


@case('an answer that did not come to its end is not shown as a whole one')
def _(d):
    text = 'First the water rises, then'
    for steps, why in ((said(text) + ['lost'], 'connection to the provider was lost'), (said(text) + ['reset'], 'connection to the provider was lost'), (said(text), 'connection to the provider was lost'),
                       (said(text) + [dict(error=dict(message='upstream failed for ' + TOKEN))], 'upstream failed'), (said(text) + ['event: error\ndata: ' + json.dumps(dict(error='no more room'))], 'no more room')):
        Service.talk = staticmethod(lambda body: steps); d.yes(d.ask()); a = d.last()
        assert a.startswith(text) and why in a and a.endswith('*Stopped before this answer was finished.*') and 'Errno' not in a and TOKEN not in a, (steps[-1], a)
    Service.talk = staticmethod(lambda body: said(text) + end('length')); d.yes(d.ask()); assert d.last() == text and d.stats['cut'] is True, (d.last(), d.stats)
    Service.talk = staticmethod(lambda body: said(text) + end()); d.yes(d.ask()); assert d.last() == text and d.stats['cut'] is False, (d.last(), d.stats)
    for steps, why in ((thought(9) + end('length'), 'used the whole answer for its reasoning'), (end(), 'sent an empty answer')):
        Service.talk = staticmethod(lambda body: steps); d.yes(d.ask()); assert d.last().startswith('Could not finish: ') and why in d.last(), d.last()


@case('a model that thinks before every answer still finds out which file is meant')
def _(d):
    Service.talk = reasoner(300, '["pdf"]'); d.yes(d.ask('Create an invitation to my birthday that I can print')); asked = [(x['body']['max_tokens'], x['text'][:12]) for x in Service.seen]
    assert asked[0][0] == 100 and asked[1][0] == 4096 and [t for _, t in asked[:3]] == ['Classify the', 'Classify the', 'Write actual'], (asked, d.answers)   # the first shows that it thinks; from then on there is room for that


# ---------- look-alike secrets
@case('keys and passwords are named and each needs its own yes')
def _(d):
    key, word = 'sk-' + 'ant-madeup0123456789abcdef', 'correct-horse-7'
    d.turn('My password is ' + word, 'Noted.'); view = d.ask('Why does %s fail?' % key); found = view['secrets']
    assert len(found) == 2 and {s['where'] for s in found} == {'your message', 'an earlier message'} and any('Anthropic' in s['kind'] for s in found), found
    assert word not in json.dumps(found) and key not in json.dumps(found), 'the list repeats the secret'
    again = d.yes(view, [found[0]['id']]); assert not Service.seen and again, 'sent with one of two decided'
    d.yes(again, [s['id'] for s in found]); assert len(Service.seen) == 1 and key in Service.seen[0]['text']


@case('a secret inside a file is named too')
def _(d):
    c = d.attach('config.txt', 'region=eu\napi_key = ' + '"Zx81Qw77Lm20"\n'); view = d.ask(files=[c['id']]); assert view['secrets'] and view['secrets'][0]['where'] == 'your files', view['secrets']
    d.yes(view); assert not Service.seen


@case('the worker checks again: an undecided secret or an unseen text is not sent')
def _(d):
    view = d.ask('Is hunter2 a good password? api_key=hunter2222'); grant = dict(runtime='cloud', address='', token=TOKEN, model=MODEL, mark=view['mark'], secrets=[], block=None); d.store.manage(dict(action='new')); i = d.turn('Is it?', '')
    def direct(grant, q='Is hunter2 a good password? api_key=hunter2222'):
        r = subprocess.run([sys.executable, '-I', 'coordinator.py'], input=json.dumps([i, q, [], *([grant] if grant else [])]) + '\n', capture_output=True, text=True, timeout=100, env={**os.environ, 'PATH': str(d.d / 'bin') + ':/usr/bin:/bin:/usr/sbin:/sbin', 'HARBOR_CLOUD_TOKEN': TOKEN})
        assert not Service.seen, Service.seen; return json.loads(r.stdout.strip().splitlines()[-1])['answer']
    assert 'password' in direct(grant) and 'not' in direct(dict(grant, secrets=[s['id'] for s in view['secrets']]), 'Another text').lower()
    assert 'Nothing was sent' in direct(None, 'Hello'), 'a request without a yes'


# ---------- what never leaves
@case('a legal case stays here')
def _(d):
    d.store.manage(dict(action='new', project='Case: Alder')); d.turn('What did the witness say?', 'CASE-ANSWER'); stays(d, says='legal case')
    d.store.manage(dict(action='update', key='project', value='Garden')); stays(d, says='legal case')   # moved out of the case
    d.store.manage(dict(action='branch', id=d.store.rows()[-1][0], project='Garden')); stays(d, says='legal case')
    room = d.store.current; d.store.manage(dict(action='duplicate', id=room)); stays(d, says='legal case')
    data = d.store.export([room]); d.store.load(json.loads(json.dumps(data))); d.store.go(d.store.db.execute('select max(id) from rooms').fetchone()[0]); stays(d, says='legal case')


@case('Knowledge passages stay here, also as chat history')
def _(d):
    d.store.setting('knowledge', '1'); stays(d, says='Knowledge'); d.store.setting('knowledge', '0')
    d.choose(dict(runtime='bundled', key='x', path='nowhere', kind='text')); d.store.setting('knowledge', '1'); d.ask('What is the code?'); d.store.setting('knowledge', '0'); d.choose(CLOUD)
    stays(d, says='Knowledge')
    d.store.db.execute('delete from turns'); d.store.db.commit(); d.turn('Sum it up', 'made from the passage'); stays(d, says='Knowledge')   # what was made from it, after the first message was deleted


@case('an assistant with documents stays here, also after its documents were taken away')
def _(d):
    d.store.manage(dict(action='assistantSave', name='Clerk', instructions='', docs=[1])); i = d.store.assistants()[0][0]; d.store.manage(dict(action='new', assistant=i)); stays(d, says='your documents')
    d.choose(dict(runtime='bundled', key='x', path='nowhere', kind='text')); d.ask('Look it up'); d.choose(CLOUD); d.store.manage(dict(action='assistantSave', id=i, name='Clerk', instructions='', docs=[])); stays(d, says='Knowledge')


@case('what the agent read in apps and pages stays here')
def _(d): d.turn('Read my mail', 'AGENT-REPORT', kind='agent'); stays(d, says='agent')


@case('spoken words stay here')
def _(d):
    stays(d, says='spoken', x=dict(style='Spoken')); d.g['talk'] = dict(room=1); stays(d, says='spoken'); d.g['talk'] = None
    d.choose(dict(runtime='bundled', key='x', path='nowhere', kind='text')); d.ask('Said aloud', style='Spoken'); d.choose(CLOUD); stays(d, says='spoken')


@case('a spoken task that waits in the message box stays here, as every spoken word does')
def _(d):
    tree = ast.parse((here / 'release.py').read_text()); g = d.g; g['comps'] = runpy.run_path(str(here / 'compcontrol.py'))
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and n.name == 'talkheard' or isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') in ('TASK', 'heard'): exec(compile(ast.Module(body=[n], type_ignores=[]), 'release.py', 'exec'), g)
    session = g['talk'] = dict(room=d.store.current); g.update(talkstop=lambda why: g.update(talk=None), talkstate=lambda s: None); d.b.sent.clear()
    d.store.setting('talksend', 'Let me check first'); g['talkheard'](session, dict(heard='Computer, write to Doctor Example about my test result'))
    task = next(m['talk']['task'] for m in d.b.sent if 'task' in (m.get('talk') or {})); assert task == dict(mode='Computer', text='write to Doctor Example about my test result', send=False) and g['talk'] is None, d.b.sent
    stays(d, says='spoken', x=dict(q=task['text'])); d.store.manage(dict(action='new')); stays(d, says='spoken', x=dict(q=task['text'])); assert d.ask('Something typed') is not None   # in another chat too


@case('a cloud model goes with the name of the company that runs it, and without one nothing is sent')
def _(d):
    for model in ('made-up/hosted-model', 'made-up/hosted-model:fastest', 'made-up/hosted-model:'):
        d.choose(dict(CLOUD, model=model, key='cloud:' + model)); stays(d, says='which company')
        i = d.turn('q', 'a'); grant = dict(runtime='cloud', address='', token=TOKEN, model=model, mark='m', secrets=[], block='')
        try: d.g['outgoing'].gate(dict(CLOUD, model=model), grant, i, 'm'); raise AssertionError('the worker would send to ' + model)
        except ValueError as e: assert 'which company' in str(e), e
    M = runpy.run_path(str(here / 'models.py')); live = dict(status='live', task='conversational'); asked = []
    def names(found): M['providers'].__globals__['_json'] = lambda url, token=None: (asked.append(url), dict(inferenceProviderMapping=found))[1]; return M['providers']('made-up/hosted-model')
    assert names(dict(b=live, a=live, c=dict(live, status='staging'), d=dict(live, task='text-generation'), **{'x y': live})) == names([dict(live, provider='b'), dict(live, provider='a'), 'odd']) == ['a', 'b'] and asked[0].startswith('https://huggingface.co/api/models/made-up/hosted-model?')
    for none in ({}, None, [], dict(a=dict(live, status='error'))):
        try: names(none); raise AssertionError('a model that nobody runs was offered')
        except M['HubError']: pass
    text = (here / 'release.py').read_text(); use = text[text.index("op=='usecloud'"):]; assert 'outgoing.unnamed(' in use[:use.index('hub.set_active(')]


@case('what the agent read stays here also when the chat came from a damaged history, its message was deleted and the chat was allowed')
def _(d):
    mark = lambda: d.store.db.execute('select local from rooms where id=?', (d.store.current,)).fetchone()[0]
    d.store.db.execute("update rooms set local='mended'"); d.store.db.commit(); i = d.turn('Read my mail', 'AGENT-REPORT', kind='agent'); d.turn('Sum it up', 'ANSWER-FROM-AGENT-REPORT')
    d.store.manage(dict(action='deleteMessage', id=i)); assert mark() == 'mended agent', mark(); d.store.allow(d.store.current); assert mark() == 'agent', mark(); stays(d, says='agent')
    d.store.manage(dict(action='new')); d.turn('Read my mail', 'AGENT-REPORT', kind='agent'); d.store.db.execute("update rooms set local='mended' where id=?", (d.store.current,)); d.store.db.commit()   # as rescue.py leaves one whose mark was lost
    again = runpy.run_path(str(here / 'store.py'))['Store'](); assert again.db.execute('select local from rooms where id=?', (d.store.current,)).fetchone()[0] == 'mended agent'; again.db.close()


@case('a case document, a Knowledge document or a file made in a case is not taken as an attachment')
def _(d):
    cs = runpy.run_path('casestore.py'); db = cs['connect'](); P('evidence.txt').write_text('CASE-EVIDENCE'); cs['add_document'](db, cs['case_id'](db, 'Alder'), 'evidence.txt', 'evidence.txt', [['CASE-EVIDENCE']]); db.close()
    P('knowledge').mkdir(exist_ok=True); k = sqlite3.connect('knowledge/knowledge.db'); k.execute('create table if not exists docs(sha256 text)'); k.execute('insert into docs(sha256) values(?)', (hashlib.sha256(b'KNOWLEDGE-DOC').hexdigest(),)); k.commit(); k.close()
    d.store.manage(dict(action='new', project='Case: Alder')); P('artifacts/Harbor-900.txt').write_text('CASE-REPORT'); d.turn('Write the report', 'done', files='["Harbor-900.txt"]'); d.store.manage(dict(action='new'))
    for name, text, says in (('a.txt', 'CASE-EVIDENCE', 'legal case'), ('b.txt', 'KNOWLEDGE-DOC', 'Knowledge'), ('c.txt', 'CASE-REPORT', 'legal case')):
        c = d.attach(name, text); stays(d, says=says, x=dict(files=[c['id']])); d.store.unstage(c['id'])
    d.turn('Look at this', 'I see', attached=json.dumps([dict(file='x.txt', name='a.txt', sha256=hashlib.sha256(b'CASE-EVIDENCE').hexdigest(), size=13)])); stays(d, says='legal case')
    P('cases/cases.db').write_bytes(b'damaged'); d.store.manage(dict(action='new')); c = d.attach('z.txt', 'harmless'); stays(d, says='could not be checked', x=dict(files=[c['id']]))


@case('what “Read file or transcribe” read of a case or Knowledge document stays on this Mac')
def _(d):
    cs = runpy.run_path('casestore.py'); db = cs['connect'](); P('evidence.txt').write_text('CASE-EVIDENCE'); cs['add_document'](db, cs['case_id'](db, 'Alder'), 'evidence.txt', 'evidence.txt', [['CASE-EVIDENCE']]); db.close()
    P('knowledge').mkdir(exist_ok=True); k = sqlite3.connect('knowledge/knowledge.db'); k.execute('create table if not exists docs(sha256 text)')
    def read(name, text):
        d.store.manage(dict(action='new')); P(name).write_text(text); i = d.store.insert('Read ' + name, kind='import', typed=False); d.store.db.commit()
        out = subprocess.run([sys.executable, '-I', 'importfile.py'], input=json.dumps([i, name, name]) + '\n', capture_output=True, text=True, timeout=60).stdout
        said = json.loads(out.splitlines()[-1]); assert text in said['answer'], said
        d.store.db.execute('update turns set response=?,stats=? where id=?', (said['answer'], json.dumps(said['stats']), i)); d.store.db.commit()
    read('a.txt', 'CASE-EVIDENCE'); stays(d, says='legal case'); read('b.txt', 'LATER-KNOWLEDGE')
    assert d.ask('What is in it?'), 'an ordinary file that was read can still be asked about'
    k.execute('insert into docs(sha256) values(?)', (hashlib.sha256(b'LATER-KNOWLEDGE').hexdigest(),)); k.commit(); k.close()   # added to Knowledge afterwards
    stays(d, says='Knowledge')


@case('a picture that was used in a chat that stays here is known again when it is attached elsewhere')
def _(d):
    import io
    from PIL import Image
    for n, (kind, local) in enumerate((('JPEG', 'case'), ('PNG', 'knowledge'), ('JPEG', 'voice'))):
        out = io.BytesIO(); Image.new('RGB', (40 + n, 30), (200, 30, 30)).save(out, kind); name = 'scan%d.%s' % (n, kind.lower())
        d.store.manage(dict(action='new')); card = d.attach(name, out.getvalue()); assert d.g['outgoing'].held(d.store.db, [card]) == ('', '')
        d.store.submit('Read it', None, [card], [], P('drafts')); d.store.keep_local(local)
        d.store.manage(dict(action='new')); again = d.attach(name, out.getvalue()); mark, why = d.g['outgoing'].held(d.store.db, [again]); assert mark == local and 'stays on this Mac' in why, (kind, mark, why)


@case('a chat with a file of Knowledge or a case stays here after that document is removed there')
def _(d):
    P('knowledge').mkdir(exist_ok=True); k = sqlite3.connect('knowledge/knowledge.db'); k.execute('create table if not exists docs(sha256 text)'); cs = runpy.run_path('casestore.py')
    mark = lambda room: d.store.db.execute('select local from rooms where id=?', (room,)).fetchone()[0]; rooms = []
    for text in ('PLAN-K', 'PLAN-C', 'PLAN-O'):
        d.choose(dict(runtime='bundled', key='x', path='nowhere', kind='text')); d.store.manage(dict(action='new')); d.ask('What is in it?', files=[d.attach('plan.txt', text)['id']]); rooms.append(d.store.current)
    k.execute('insert into docs(sha256) values(?)', (hashlib.sha256(b'PLAN-K').hexdigest(),)); k.commit()
    db = cs['connect'](); P('evidence.txt').write_text('PLAN-C'); cs['add_document'](db, cs['case_id'](db, 'Alder'), 'evidence.txt', 'evidence.txt', [['PLAN-C']]); db.close()
    assert [mark(r) for r in rooms] == ['', '', '']; d.store.keep_all_files_local(); k.execute('delete from docs'); k.commit(); k.close(); assert [mark(r) for r in rooms] == ['knowledge', 'case', ''], [mark(r) for r in rooms]
    for f in ('studio.py', 'release.py'):
        code = P(here / f).read_text(); assert all('store.keep_all_files_local();' + step in code for step in ('label=cs.remove_document(', 'know.remove('))


@case('a chat that had a Knowledge document in it stays here, also after the message with the file is deleted, and after export and import')
def _(d):
    P('knowledge').mkdir(exist_ok=True); k = sqlite3.connect('knowledge/knowledge.db'); k.execute('create table if not exists docs(sha256 text)')
    def add(text): k.execute('insert into docs(sha256) values(?)', (hashlib.sha256(text).hexdigest(),)); k.commit()
    def chat(text, way, known):
        """A chat of a model on this Mac with a file, and one more message that repeats it. known: the file is in Knowledge when it is used."""
        d.choose(dict(runtime='bundled', key='x', path='nowhere', kind='text')); d.store.manage(dict(action='new'))   # a model that DENBOX AI runs itself takes such a file
        if known: add(text)
        if way == 'attach':
            d.ask('What is in it?', files=[d.attach('plan.txt', text.decode())['id']]); i = d.store.db.execute('select max(id) from turns').fetchone()[0]
        else:   # “Read file or transcribe”: the answer is the text of the file
            i = d.store.insert('Read it', kind='import', typed=False); d.store.db.execute('update turns set response=?,stats=? where id=?', (text.decode(), json.dumps(dict(source=dict(name='r.txt', size=len(text), sha256=hashlib.sha256(text).hexdigest()))), i)); d.store.db.commit(); d.store.keep_files_local([i])   # as finish() does
        d.turn('Say it again', text.decode())
        return i, d.store.current
    mark = lambda room: d.store.db.execute('select local from rooms where id=?', (room,)).fetchone()[0]
    for n, way in enumerate(('attach', 'read')):
        i, room = chat(b'KEPT-%d' % n, way, True); assert mark(room) == 'knowledge', (way, mark(room))
        out = d.store.export([room]); assert out['chats'][0]['local'] == 'knowledge', out
        d.store.load(json.loads(json.dumps(out))); assert mark(d.store.db.execute('select max(id) from rooms').fetchone()[0]) == 'knowledge'
        d.store.manage(dict(action='deleteMessage', id=i)); assert mark(room) == 'knowledge'; d.choose(CLOUD); stays(d, says='Knowledge')
    for n, way in enumerate(('attach', 'read')):   # added to Knowledge after it was used in the chat
        for then in ('deleteMessage', 'export'):
            text = b'LATE-%d-%s' % (n, then.encode()); i, room = chat(text, way, False); assert mark(room) == '', (way, mark(room))
            add(text)
            if then == 'export': assert d.store.export([room])['chats'][0]['local'] == 'knowledge'
            else: d.store.manage(dict(action='deleteMessage', id=i))
            assert mark(room) == 'knowledge', (way, then, mark(room))
    i, room = chat(b'ORDINARY', 'attach', False); d.store.manage(dict(action='deleteMessage', id=i)); assert mark(room) == '' and 'local' not in d.store.export([room])['chats'][0]
    k.close()


@case('a chat of a damaged history that holds a file is released by one “Allow this chat”, and another chat with the same file is not called damaged')
def _(d):
    mark = lambda room: d.store.db.execute('select local from rooms where id=?', (room,)).fetchone()[0]
    local = dict(runtime='bundled', key='x', path='nowhere', kind='text'); d.choose(local)
    d.ask('What is in it?', files=[d.attach('plan.txt', 'THE-PLAN')['id']]); first = d.store.current; asked = d.store.db.execute('select max(id) from turns').fetchone()[0]
    d.store.db.execute("update rooms set local='mended' where id=?", (first,)); d.store.db.commit()   # as rescue.py leaves it
    d.store.export(); assert mark(first) == 'mended', ('export', mark(first))
    d.ask('And in this?', files=[d.attach('more.txt', 'MORE-OF-IT')['id']]); d.store.keep_files_local([asked]); assert mark(first) == 'mended', ('a file and an answer', mark(first))
    d.store.manage(dict(action='deleteMessage', id=asked)); assert mark(first) == 'mended', ('a deleted message', mark(first))
    d.store.manage(dict(action='new')); d.ask('What is in this one?', files=[d.attach('copy.txt', 'MORE-OF-IT')['id']]); other = d.store.current
    d.store.export(); assert mark(other) == '' and d.store.held() == [first], (mark(other), d.store.held())
    d.choose(CLOUD); stays(d, says='damaged history')   # the file itself still waits
    d.store.allow(first); assert mark(first) == '' and mark(other) == '' and not d.store.held(), (mark(first), mark(other))


@case('an edited message keeps its files, and a file that is added joins them')
def _(d):
    d.connect('ollama'); d.ask('Compare', files=[d.attach('first.txt', 'FIRST-TEXT')['id']])
    i = d.store.db.execute('select max(id) from turns').fetchone()[0]
    d.ask('Compare both', files=[d.attach('second.txt', 'SECOND-TEXT')['id']], replace=i, edit=1)
    assert 'FIRST-TEXT' in d.got()[-1] and 'SECOND-TEXT' in d.got()[-1], d.got()[-1][-600:]
    kept = json.loads(d.store.db.execute('select attached from turns order by id desc limit 1').fetchone()[0])
    assert [a['name'] for a in kept] == ['first.txt', 'second.txt'], kept


@case('the process that writes an answer is told which files of the chat came with messages, so that they are not taken for files an answer made')
def _(d):
    d.connect('ollama'); d.ask('Summarise this', files=[d.attach('letter.txt', 'THE-LETTER')['id']]); d.ask('Save that as a PDF')
    name = json.loads(d.store.db.execute('select attached from turns order by id limit 1').fetchone()[0])[0]['file']
    assert json.loads(d.envs[-1]['env']['HARBOR_ATTACHED_BEFORE']) == [name], d.envs[-1]['env']['HARBOR_ATTACHED_BEFORE']


@case('asked again or continued, a message keeps the skill it was sent with')
def _(d):
    d.connect('ollama'); d.g['extend'] = types.SimpleNamespace(skill=lambda name: dict(text='SKILL-' + name.upper())); d.g.setdefault('Trouble', ValueError)
    d.ask('One', skill='tides'); i = d.store.db.execute('select max(id) from turns').fetchone()[0]
    d.ask('One', replace=i); assert 'SKILL-TIDES' in d.envs[-1]['env']['HARBOR_SKILL'], 'Regenerate'
    d.ask('Go on', made=1); assert 'SKILL-TIDES' in d.envs[-1]['env']['HARBOR_SKILL'], 'Continue'
    i = d.store.db.execute('select max(id) from turns').fetchone()[0]
    d.ask('Two', replace=i, edit=1); assert not d.envs[-1]['env']['HARBOR_SKILL'], 'an edited message has the skill that is chosen for it, here none'


@case('chats from before this version are marked when the app opens')
def _(d):
    db = d.store.db; rooms = {}
    for why, turn in (('case', ('Read a.txt', 'Added to case “Alder” as D1 · 1 page(s)', '', '')), ('knowledge', ('q', 'a', "Numbered passages from the owner's own documents, found for this question.", '')), ('agent', ('t', 'r', '', 'agent')), ('', ('hello', 'hi', '', ''))):
        d.store.manage(dict(action='new')); rooms[d.store.current] = why; d.turn(turn[0], turn[1], turn[2], turn[3])
    for t in [r[0] for r in db.execute("select name from sqlite_master where type='trigger' and tbl_name in ('rooms','turns')")]: db.execute('drop trigger ' + t)
    db.execute('alter table rooms drop column local'); db.commit()
    again = runpy.run_path('store.py')['Store'](); assert {i: w for i, w in again.db.execute('select id,local from rooms') if i in rooms} == rooms; again.db.close()


@case('no other worker can reach the service')
def _(d):
    Image = __import__('PIL.Image', fromlist=['Image']); Image.new('RGB', (20, 20)).save('p.png'); env = {**os.environ, 'PATH': str(d.d / 'bin') + ':/usr/bin:/bin:/usr/sbin:/sbin', 'HARBOR_CLOUD_TOKEN': TOKEN}
    for argv, line, extra in ((['visual.py', 'p.png'], '', {}), (['talkworker.py'], json.dumps(dict(q='hi', past=[])), {}), (['agentworker.py'], json.dumps(dict(mode='Ask', task='x')), {}), (['legalworker.py'], json.dumps([1, 'Summarize the case', []]), dict(HARBOR_CASE='Alder')), (['worker4.py'], json.dumps([1, 'hi', []]), {})):
        r = subprocess.run(['./q4run', *argv], input=line + '\n', capture_output=True, text=True, timeout=100, env={**env, **extra}); assert not Service.seen, (argv, Service.seen)
        assert argv[0] != 'visual.py' or r.returncode == 0 and 'Not described' in r.stdout, (argv, r.stdout, r.stderr[-300:])
    for extra in (dict(HARBOR_CASE='Alder'), {}):   # a case; a scheduled task, where nobody can say yes
        r = subprocess.run([sys.executable, '-I', 'coordinator.py'], input=json.dumps([1, 'Summarize this', []]) + '\n', capture_output=True, text=True, timeout=100, env={**env, **extra})
        assert not Service.seen and ('stay on this Mac' if extra else 'Nothing was sent') in r.stdout, r.stdout + r.stderr


@case('a web search is not made from a legal case')
def _(d):
    script(d.d / 'curl-stand-in', '#!/bin/sh\necho "$*" >>searched.log\nexit 1\n'); P('research.py').write_text(P('research.py').read_text().replace('/usr/bin/curl', str(d.d / 'curl-stand-in')))
    r = subprocess.run([sys.executable, '-I', 'coordinator.py'], input=json.dumps([1, 'search the web for Alder Hamid asylum', []]) + '\n', capture_output=True, text=True, timeout=100, env={**os.environ, 'HARBOR_CASE': 'Alder'})
    assert not P('searched.log').exists() and 'legal case' in r.stdout, r.stdout


# ---------- Ollama and LM Studio
def programs(name):
    """The same case for both programs, on this Mac and on another computer."""
    def go(f):
        for kind in ('ollama', 'lmstudio'):
            for far in (False, True): case('%s%s: %s' % (kind, ' elsewhere' if far else '', name))(lambda d: (d.connect(kind, far), f(d, far)))
    return go


def local(d): d.choose(dict(runtime='bundled', key='x', path='nowhere', kind='text'))


@programs('a case, Knowledge, the agent and spoken words stay here, also as chat history')
def _(d, far):
    d.store.manage(dict(action='new', project='Case: Alder')); d.turn('What did the witness say?', 'CASE-ANSWER'); d.store.manage(dict(action='update', key='project', value='Garden')); stays(d, says='legal case')
    d.store.manage(dict(action='branch', id=d.store.rows()[-1][0], project='Garden')); stays(d, says='legal case')
    d.store.manage(dict(action='new')); local(d); d.store.setting('knowledge', '1'); d.ask('What is the code?'); d.store.setting('knowledge', '0'); d.choose(d.active); stays(d, says='Knowledge')
    d.store.manage(dict(action='new')); d.turn('Read my mail', 'AGENT-REPORT', kind='agent'); stays(d, says='agent')
    d.store.manage(dict(action='new')); stays(d, says='spoken', x=dict(style='Spoken')); local(d); d.ask('Said aloud', style='Spoken'); d.choose(d.active); stays(d, says='spoken')
    assert 'cloud' not in d.told().lower() and ('Ollama' in d.told() or 'LM Studio' in d.told()), d.told()


@programs('a case file or a Knowledge file is not taken as an attachment')
def _(d, far):
    cs = runpy.run_path('casestore.py'); db = cs['connect'](); P('evidence.txt').write_text('CASE-EVIDENCE'); cs['add_document'](db, cs['case_id'](db, 'Alder'), 'evidence.txt', 'evidence.txt', [['CASE-EVIDENCE']]); db.close()
    P('knowledge').mkdir(exist_ok=True); k = sqlite3.connect('knowledge/knowledge.db'); k.execute('create table docs(sha256 text)'); k.execute('insert into docs values(?)', (hashlib.sha256(b'KNOWLEDGE-DOC').hexdigest(),)); k.commit(); k.close()
    for name, text, says in (('a.txt', 'CASE-EVIDENCE', 'legal case'), ('b.txt', 'KNOWLEDGE-DOC', 'Knowledge')): c = d.attach(name, text); stays(d, says=says, x=dict(files=[c['id']])); d.store.unstage(c['id'])


def worker(d, turn, q, *grant, script=('coordinator.py',), past=(), **env):
    """A worker started as the app does, but without the checks of the window."""
    argv = [sys.executable, '-I', *script] if script[0] == 'coordinator.py' else ['./q4run', *script]; line = json.dumps([turn, q, list(past), *(grant if script[0] == 'coordinator.py' else ())])
    r = subprocess.run(argv, input=line + '\n' + (json.dumps(grant[0]) + '\n' if grant and script[0] != 'coordinator.py' else ''), capture_output=True, text=True, timeout=100, env={**os.environ, 'PATH': str(d.d / 'bin') + ':/usr/bin:/bin:/usr/sbin:/sbin', **env}); return r.stdout + r.stderr[-300:]


@programs('the worker refuses by itself, without the window')
def _(d, far):
    g = dict(runtime=d.active['runtime'], address=d.active['address'], model=d.active['model'], token='', **(dict(mark='0' * 64, secrets=[], block='') if far else {}))
    for why, make in (('legal case', lambda: d.store.manage(dict(action='new', project='Case: Alder'))), ('Knowledge', lambda: (d.store.manage(dict(action='new')), d.turn('q', 'a'), d.store.keep_local('knowledge'))), ('agent', lambda: (d.store.manage(dict(action='new')), d.turn('t', 'r', kind='agent'))),
                      ('damaged history', lambda: (d.store.manage(dict(action='new')), d.turn('q', 'a'), d.store.db.execute("update rooms set local='mended' where id=?", (d.store.current,))))):
        make(); i = d.turn('Sum it up', ''); d.store.db.commit()
        for script in ('coordinator.py', 'worker4.py'): out = worker(d, i, 'Sum it up', g, script=(script,), past=[['t', 'PRIVATE', '[]']]); assert not d.got() and why in out, (script, out)
    d.store.manage(dict(action='new')); i = d.turn('Hello', '')
    for bad in (dict(g, address='http://127.0.0.1:9'), dict(g, model='other'), dict(g, runtime='cloud'), None): out = worker(d, i, 'Hello', *([bad] if bad else [])); assert not d.got() and 'Nothing was sent' in out, (bad, out)
    out = worker(d, 99999, 'Hello', g); assert not d.got() and 'nothing was sent' in out.lower(), out   # a message that is in no chat cannot be checked
    out = worker(d, i, 'Hello', g); assert bool(d.got()) is not far and ('Nothing was sent' if far else 'Made-up test answer.') in out, out   # and the open way is open: on this Mac


@programs('no other worker reaches the program')
def _(d, far):
    Image = __import__('PIL.Image', fromlist=['Image']); Image.new('RGB', (20, 20)).save('p.png')
    for script, line, env in ((('visual.py', 'p.png'), '', {}), (('talkworker.py',), json.dumps(dict(q='hi', past=[])), {}), (('agentworker.py',), json.dumps(dict(mode='Ask', task='x')), {}), (('legalworker.py',), json.dumps([1, 'Summarize the case', []]), dict(HARBOR_CASE='Alder')), (('worker4.py',), json.dumps([1, 'hi', []]), {})):
        r = subprocess.run(['./q4run', *script], input=line + '\n', capture_output=True, text=True, timeout=100, env={**os.environ, 'PATH': str(d.d / 'bin') + ':/usr/bin:/bin:/usr/sbin:/sbin', **env}); assert not d.got(), (script, d.got())
    out = worker(d, d.turn('Summarize this', ''), 'Summarize this', HARBOR_CASE='Alder'); assert not d.got() and 'legal cases' in out.lower(), out


for kind in ('ollama', 'lmstudio'):
    @case(kind + ' on this Mac answers without another question')
    def _(d):
        d.connect(kind); c = d.attach('plan.txt', 'The boat leaves at nine.'); assert d.ask(files=[c['id']]) is None and d.last() == 'Made-up test answer.' and len(d.got()) == 1 and 'The boat leaves at nine.' in d.got()[0], (d.answers, d.told())
        d.g.update(plans=types.SimpleNamespace(started=lambda *a, **k: None, view=lambda: []), background=None); d.answers.clear(); room = d.store.current; tree = ast.parse((here / 'release.py').read_text())
        for n in tree.body:
            if isinstance(n, ast.FunctionDef) and n.name in ('launch', 'perform'): exec(compile(ast.Module(body=[n], type_ignores=[]), 'release.py', 'exec'), d.g)
        d.g['perform']((1, 'Each morning', 'What is a tide?', room)); d.work(); assert d.last() == 'Made-up test answer.' and len(d.got()) == 2, d.answers   # a scheduled task
        d.connect(kind, True); d.answers.clear(); d.g['perform']((1, 'Each morning', 'What is a tide?', room)); d.work(); assert not d.got() and 'Nothing was sent' in d.last(), d.answers   # nobody is there to say yes

    @case(kind + ' on another computer: the exact text is shown and needs a yes each time')
    def _(d):
        d.connect(kind, True); d.turn('An earlier question', 'An earlier answer'); view = d.ask(); assert view and not d.fake.seen and not d.envs, 'sent without a question'
        shown = '\n'.join(p['text'] for p in view['parts']); assert all(t in shown for t in ('What is a tide?', 'An earlier question', 'An earlier answer')) and view['model'] == d.active['model'] and d.active['address'].split('//')[1] in view['provider'] and 'Hugging' not in json.dumps(view), view
        assert any('not encrypted' in t for t in view['left']), view['left']
        assert d.yes(view) is None and len(d.got()) == 1 and d.last() == 'Made-up test answer.', d.answers
        view = d.ask('And the next?'); assert view and len(d.got()) == 1; d.b.handle(dict(action='cloudNo', mark=view['mark'])); d.yes(view); assert len(d.got()) == 1, 'sent after a no'
        view = d.ask('And the next?'); d.connect(kind, False); d.yes(view); assert not d.got(), 'a yes for one address was used for another'
        d.connect(kind, True); word = 'made-up-pass-7'; view = d.ask('password: ' + word); assert view and not view['secrets'] and word not in json.dumps(view) and 'left out' in d.told(), view; d.b.handle(dict(action='cloudNo', mark=view['mark']))   # a password is gone before anybody is asked
        view = d.ask('api_key: ' + word); assert view['secrets'] and word not in json.dumps(view['secrets']); d.yes(view); assert not d.got(), 'an undecided secret was sent'
        d.store.manage(dict(action='new')); i = d.turn('x', ''); d.fake.seen.clear(); g = dict(runtime=kind, address=d.active['address'], model=d.active['model'], token='', mark=d.g['outgoing'].mark(d.active, 'api_key: ' + word, []), block='')
        out = worker(d, i, 'api_key: ' + word, dict(g, secrets=[])); assert not d.got() and 'you have not decided' in out, out   # the worker looks again
        out = worker(d, i, 'api_key: ' + word, dict(g, secrets=[s['id'] for s in view['secrets']])); assert len(d.got()) == 1 and 'Made-up test answer.' in out, out; d.fake.seen.clear(); d.store.manage(dict(action='new'))
        c = d.attach('plan.txt', 'The boat leaves at nine.'); view = d.ask(files=[c['id']]); assert view and any('leaves at nine' in p['text'] for p in view['parts']) and not d.got(); d.yes(view); assert len(d.got()) == 1, d.answers


@case('a chat of a damaged history: nothing of it is sent or exported until the owner allows it, once for each chat')
def _(d):
    s = d.store; press = lambda a, **x: (d.b.sent.clear(), d.b.handle(dict(x, action=a)), d.b.sent)[2]; out = P(d.d / 'out'); saved = lambda: out.read_text() if out.exists() else ''
    for n in ast.parse((here / 'release.py').read_text()).body:
        if isinstance(n, ast.FunctionDef) and n.name == 'artifact': exec(compile(ast.Module(body=[n], type_ignores=[]), 'release.py', 'exec'), d.g)
    d.g['A'].NSModalResponseOK = 1; d.g['A'].NSSavePanel = types.SimpleNamespace(savePanel=lambda: types.SimpleNamespace(setNameFieldStringValue_=lambda v: None, runModal=lambda: 1, URL=lambda: types.SimpleNamespace(path=lambda: str(out))))
    for kind in ('cloud', 'ollama', 'lmstudio'):
        s.manage(dict(action='new')); other = s.current; d.turn('What is a lease?', 'ANOTHER-CHAT'); s.manage(dict(action='new')); room = s.current; d.turn('Where is the key?', 'TEXT-OF-ANOTHER-MESSAGE'); s.db.execute("update rooms set local='mended'"); s.db.commit()
        d.choose(CLOUD) if kind == 'cloud' else d.connect(kind); Service.seen.clear(); stays(d, says='damaged history'); assert [m['allow'] for m in d.b.sent if 'allow' in m] == [room] and '“Allow this chat”' in d.told(), d.b.sent
        s.wait('And now?', []); v = press('ask', waited=True); assert [m['allow'] for m in v if 'allow' in m] == [room] and s.waits() and not press('ask', waited=True, auto=True)[-1].get('notice') and not Service.seen and not d.got(), v; s.unwait()
        for a, x in (('exportChat', {}), ('exportChat', dict(id=room, format='html')), ('exportChats', dict(ids=[room])), ('saveText', dict(text='x'))): v = press(a, **x); assert v == [dict(notice='Nothing was saved. ' + d.g['outgoing'].LOCAL['mended'], allow=room)] and not out.exists(), (a, v)
        made = P('artifacts'); made.mkdir(exist_ok=True); file = 'Harbor-%d.txt' % room; (made / file).write_text('TEXT-IN-A-FILE'); s.db.execute('update turns set files=? where room=?', (json.dumps([file]), room)); s.db.commit()
        v = press('export', name=file); assert v == [dict(notice='Nothing was saved. ' + d.g['outgoing'].LOCAL['mended'], allow=room)] and not out.exists(), v
        s.db.execute('update turns set files=? where room=?', (json.dumps([file]), other)); s.db.execute('update rooms set local=? where id=?', ('', room)); s.db.execute("update rooms set local='mended',title='Made-up lease' where id=?", (other,)); s.db.commit()
        v = press('export', name=file); assert len(v) == 1 and 'allow' not in v[0] and 'in the chat “Made-up lease”' in v[0]['notice'] and 'choose “Export”' in v[0]['notice'] and not out.exists(), v   # the chat in sight is not the held one: the other is named, not allowed from here
        s.db.execute("update rooms set local='mended' where id=?", (room,)); s.db.commit(); v = press('export', name=file); assert v[0]['allow'] == room and not out.exists(), v   # both held: the one in sight
        s.db.execute("update turns set files='[]' where room=?", (other,)); s.db.commit()
        v = press('exportChats'); assert 'No file was written.' in v[-1]['notice'] and 'left out' in v[-1]['notice'] and not out.exists(), v
        v = press('allowChat', id=room); assert not s.held([room]) and s.held([other]) == [other] and 'Allowed' in v[-1]['notice']
        v = press('exportChats'); assert 'TEXT-OF-ANOTHER-MESSAGE' in saved() and 'ANOTHER-CHAT' not in saved() and 'Exported 1 chat(s)' in v[-1]['notice'] and '%d chat(s) from a damaged history were left out' % len(s.held()) in v[-1]['notice'], v; out.unlink()
        press('exportChat'); assert 'TEXT-OF-ANOTHER-MESSAGE' in saved(); out.unlink(); press('export', name=file); assert saved() == 'TEXT-IN-A-FILE'; out.unlink(); view = d.ask('And the door?')
        if kind == 'cloud': assert view and any('TEXT-OF-ANOTHER-MESSAGE' in p['text'] for p in view['parts']); d.yes(view); assert len(Service.seen) == 1, d.answers
        else: assert len(d.got()) == 1 and 'TEXT-OF-ANOTHER-MESSAGE' in d.got()[0], d.answers
        s.db.execute("update rooms set local=''"); s.db.commit(); v = press('exportChats'); assert 'left out' not in v[-1]['notice']; out.unlink(); Service.seen.clear()


@case('cloud answers that are switched off during an answer: the next request of that answer is not made')
def _(d):
    def off():
        with contextlib.closing(sqlite3.connect('history.db')) as db: db.execute("update settings set v='0' where k='cloud.consent'"); db.commit()
    real = Service.do_POST; Service.do_POST = lambda s: (off(), real(s))
    try: d.yes(d.ask('Create a pdf about tides'))
    finally: Service.do_POST = real
    assert len(Service.seen) == 1 and 'Cloud answers were switched off' in d.last(), (len(Service.seen), d.last())
    text = (here / 'release.py').read_text(); drop = text[text.index("hubvault.drop('huggingface')"):]; assert "store.setting('cloud.consent','0')" in drop.split('\n')[0]   # without a key they are off as well


@case('a chat that becomes private during an answer: the next request of that answer is not made')
def _(d):
    def mark():
        with contextlib.closing(sqlite3.connect('history.db')) as db: db.execute("update rooms set local='case'"); db.commit()
    for kind in ('ollama', 'lmstudio', 'cloud'):
        d.store.db.execute("update rooms set local=''"); d.store.db.commit(); d.answers.clear(); q = 'Create a pdf about tides'
        if kind == 'cloud':
            real = Service.do_POST; d.fake.close(); d.fake = None; d.token = TOKEN; d.choose(CLOUD); Service.do_POST = lambda s: (mark(), real(s))
            try: d.yes(d.ask(q))
            finally: Service.do_POST = real
            sent = len(Service.seen)
        else:
            f = d.connect(kind); talk = f.talk; f.talk = lambda *a: (mark(), talk(*a))[1]; d.ask(q); sent = len(d.got())
        assert sent == 1 and 'legal case' in d.last(), (kind, sent, d.answers)


@case('the key of LM Studio goes through the pipe and nowhere else')
def _(d):
    key = 'lm-' + 'MadeUpKey0123456789'
    for far in (False, True):
        d.connect('lmstudio', far, key); view = d.ask(); d.yes(view) if view else None; assert d.last() == 'Made-up test answer.' and all(h.get('Authorization') == 'Bearer ' + key for *_, h in d.fake.seen), d.answers
    assert all(key not in json.dumps(e) for e in d.envs) and key not in P('started.log').read_text(), 'the key is in the environment or arguments of a program'
    left = [str(f) for f in d.d.rglob('*') if f.is_file() and key.encode() in f.read_bytes()]; assert not left, left


@case('a program that fails is not replaced, and a choice changed after Send is not followed')
def _(d):
    d.connect('ollama'); d.fake.close(); d.ask(); assert 'does not answer' in d.last() and not Service.seen and 'PRIVATE ENGINE' not in P('started.log').read_text(), d.answers
    d.fake = None; d.connect('ollama'); d.g['hub'].active = lambda: dict(runtime='bundled', key='x', path='nowhere', kind='text'); d.answers.clear(); d.ask(); assert not d.got() and 'Nothing was sent' in d.last(), d.answers


@case('a second question about a pasted text, and Continue: the model has the text and the end of its own answer')
def _(d):
    import re
    paste = 'What is the notice period? Here is my contract. ' + 'The tenant keeps the rooms clean and airs them every day. ' * 30 + 'The notice period is five months. ' + 'Pets need the consent of the owner. ' * 10 + 'Signed by both.'
    go_on = re.search(r"btn\(actions,'forward','Continue'.*?q:'([^']+)'", (here / 'studio.html').read_text())[1]
    def talk(h, ask, step):   # answers from what it is given and from nothing else
        got = d.fake.seen[-1][2]['messages']
        if 'notice period' in ask: m = re.search(r'The notice period is (\w+) months', ' '.join(m['content'] for m in got if m['role'] == 'user')); step('It is %s months. ' % m[1] if m else 'The contract does not say. ')
        else:
            first = int(re.findall(r'Line (\d+) ', got[-2]['content'])[-1]) + 1 if ask == go_on else 1
            for n in range(first, first + 200): step('Line %d of the story about the garden and its roses.\n' % n)
    lines = lambda: [int(n) for n in re.findall(r'Line (\d+) ', d.last())]
    for kind in ('ollama', 'lmstudio'):
        d.connect(kind).talk = talk; d.store.manage(dict(action='new')); d.ask(paste); assert 'It is five months.' in d.last(), d.last()
        for q in ('Thank you. And what is the notice period again?', 'Is that notice period usual?'): d.ask(q); assert 'It is five months.' in d.last(), (kind, d.last())
        d.ask('Tell me a long story'); assert lines() == list(range(1, 201)), (kind, d.last()[:300]); d.ask(go_on); assert lines() == list(range(201, 401)), (kind, lines()[:1]); d.ask(go_on); assert lines() == list(range(401, 601)), (kind, lines()[:1])
    d.choose(CLOUD); d.token = TOKEN; d.store.manage(dict(action='new')); d.yes(d.ask(paste)); view = d.ask('And again?'); assert any(paste in p['text'] for p in view['parts']); d.yes(view); assert Service.seen[-1]['body']['messages'][1]['content'] == paste


# ---------- no hidden change between this Mac and the cloud
@case('a failing local model is never replaced by the cloud')
def _(d):
    for a in (dict(runtime='bundled', key='x', path='nowhere', kind='text'), dict(runtime='llama', key='x', path='nowhere', file='x.gguf'), dict(runtime='mystery'), dict(runtime='none'), {}):
        d.choose(a); d.g['hub'].active = lambda: a or None; d.ask(); assert not Service.seen, a
    d.choose(CLOUD); d.g['hub'].active = lambda: dict(runtime='bundled', key='x', path='nowhere', kind='text')   # the choice changed to a cloud model after Send
    d.answers.clear(); d.ask(); assert not Service.seen and 'Nothing was sent' in d.last(), d.answers


@case('a failing cloud answer is not repeated elsewhere, and its message holds no key')
def _(d):
    for status in (500, 401, 307):
        Service.seen.clear(); Service.status = status; d.answers.clear(); d.yes(d.ask()); assert len(Service.seen) == 1 and d.last().startswith('Could not finish'), (status, d.answers, len(Service.seen))
        assert TOKEN not in d.last(), d.last()
    assert 'PRIVATE ENGINE' not in P('started.log').read_text()


@case('the key reaches the service and nothing else')
def _(d):
    c = d.attach('plan.txt', 'The boat leaves at nine.'); d.yes(d.ask(files=[c['id']])); assert Service.seen[0]['token'] == 'Bearer ' + TOKEN
    assert all(TOKEN not in json.dumps(e) for e in d.envs), 'the key is in the environment or arguments of a program'
    assert TOKEN not in P('started.log').read_text(), 'the key is in the environment or arguments of a worker'
    left = [str(f) for f in d.d.rglob('*') if f.is_file() and TOKEN.encode() in f.read_bytes()]; assert not left, left
    B = runpy.run_path('backup.py'); d.store.db.commit(); B['make']('b.zip', '1'); import zipfile
    with zipfile.ZipFile('b.zip') as z: assert all(TOKEN.encode() not in z.read(n) for n in z.namelist())
    assert TOKEN not in runpy.run_path('health.py')['report']('1', [], 'OK')


@case('a connection does not put its password on a command line')
def _(d):
    M = runpy.run_path('extend.py'); word = 'made-up-pass-1'; db = sqlite3.connect('x.db'); x = M['Extend'](db, None, types.SimpleNamespace(find=lambda a: (None, None), put=lambda *a: None, drop=lambda a: None, get=lambda a: word))
    def refused(f, says):
        try: f()
        except M['Trouble'] as e: assert says in str(e) and word not in str(e), str(e); return
        raise AssertionError('allowed: ' + says)
    script(d.d / 'tool.sh', '#!/bin/sh\necho "$*" >"$HOME/args"\n'); r = dict(id=1, kind='program', target=[str(d.d / 'tool.sh'), '--key', '${API_KEY}'], env={}, values=dict(API_KEY=word), net=0, folder='No', root=str(d.d), name='Shop')
    refused(lambda: M['connect'](r, threading.Event()), 'command line'); assert not [f for f in P('tooldata').rglob('args') if word in f.read_text()] if P('tooldata').exists() else True
    refused(lambda: x.save(dict(name='A', kind='program', target='/bin/echo --api-key ' + word)), 'password'); refused(lambda: x.save(dict(name='B', kind='program', target=['/bin/echo', 'TOKEN=' + word])), 'password')
    refused(lambda: x.save(dict(name='C', kind='web', target='https://example.com/mcp?api_key=' + word)), 'Access token'); assert word not in P('x.db').read_bytes().decode('latin1')
    x.save(dict(name='D', kind='program', target='/bin/echo --port 8123')); x.save(dict(name='E', kind='web', target='https://example.com/mcp?lang=en'))


@case('the app checks before a cloud model is chosen and keeps the voice model local')
def _(d):
    text = (here / 'release.py').read_text(); tree = ast.parse(text); f = {n.name: ast.get_source_segment(text, n) for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    use = f['modelhub'][f['modelhub'].index("op=='usecloud'"):]; assert 'agent.busy()' in use[:400] and 'talk' in use[:400], 'a cloud model can be chosen while something is being answered'
    started = []; g = dict(boot=dict(safe=False), talk=dict(), job=None, warm=None, caseenv=lambda: {}, store=types.SimpleNamespace(prefs={}), powermode=lambda: ('Balanced', ''), subprocess=types.SimpleNamespace(Popen=lambda *a, **k: started.append(a)), link=types.SimpleNamespace(born=lambda *a: None), hub=types.SimpleNamespace(active=lambda: CLOUD))
    g['talk'] = dict(room=1); exec(f['heat'], g); g['heat'](); assert not started, 'the voice worker was started with a cloud model'


for ok, name, why in results: print('ok  ' if ok else 'FAIL', name, *(['·', why] if why else []))
bad = sum(not r[0] for r in results); print('%s cloud answers and connected programs: %d of %d' % ('FAIL' if bad else 'PASS', len(results) - bad, len(results)))
sys.exit(bool(bad))
