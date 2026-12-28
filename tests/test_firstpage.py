"""What the first screens say before and after a press, on the real page in WebKit without a window (pagerig.py): each sentence fits the chat, the task
and the disk of the moment, and names only buttons that stand there. The app is made up here with the real firstrun.py. Nothing is contacted."""
import json, os, pathlib, runpy, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; F = runpy.run_path('firstrun.py'); M = runpy.run_path('models.py'); wrong = []
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); os.chdir(HERE)
VL, SMALL = 'mlx-community/Qwen3-VL-4B-Instruct-4bit', 'mlx-community/Qwen3-1.7B-4bit'; STARTS = 'starts the download'
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
def state(): return json.loads(json.dumps(S.packet()))


class App:
    def __init__(self, memory=48, free=500e9, **more): self.memory, self.free, self.more, self.auto = memory, free, more, {}
    def listing(self):
        o = F['easy'](M['RECOMMENDED'], dict(memory=self.memory, limit=self.memory * .75, room=self.memory * .8, cores=40, free=self.free, system=27), {})
        return dict(dict(chip='made up', architecture='arm64', installed=[], active=None, trouble='', route=None, downloads=[], memory=self.memory, free=round(self.free / 1e9), first=None, easy=o, bare=True, short=F['SHORT'], dear='', servers=[], recommended=[], paused=[],
                         auto=dict(dict(why='' if o and o['auto'] else 'room', lost=False, busy=False, error=''), **self.auto)), **self.more)
    def __call__(self, page, x):
        if x['action'] == 'agent': return page.say(dict(dev=dict(id=x['id'], error='Choose an AI model first: Preferences, Models.')))
        if x['action'] != 'models': return
        ok = lambda v: page.say(dict(dev=dict(id=x['id'], ok=v)))
        if x['op'] == 'discard': self.more['first'] = None; self.auto = dict(why='off'); ok(self.listing())
        elif x['op'] == 'firstrun': ok(dict(self.listing(), available=self.free, purposes=F['choices'](M['RECOMMENDED'], self.memory, self.memory * .8 * 2**30, self.free, lambda *a: None)))
        elif x['op'] == 'download': self.more['first'] = dict(key='new', repo=x['repo'], state='DOWNLOADING', done=0, total=3.1e9, size=3.1e9); ok(dict(key='new', size=3.1e9))
        elif x['op'] == 'servermodels': ok(self.models) if self.models else page.say(dict(dev=dict(id=x['id'], error='LM Studio does not answer at 127.0.0.1:1234.')))
        else: ok(self.listing())
    models = None


pages = []
def page(app, packet=None, **k): p = Page(app, packet or state(), **k); pages.append(p); p.js('modal.open&&modal.close();hubRefresh();1'); p.until('hubState', 'the state'); p.turn(.3); return p
line = lambda p: p.js("setupLine.hidden?'':setupLine.innerText"); start = lambda p: p.js("$('easypage')?.innerText||''")
buttons = lambda p, at: json.loads(p.js("JSON.stringify([...%s.querySelectorAll('button')].filter(b=>!b.disabled&&b.getClientRects().length).map(b=>b.innerText.trim()))" % at))
def press(p, at, name): assert p.js("(()=>{let b=[...%s.querySelectorAll('button')].find(b=>!b.disabled&&b.innerText.trim().startsWith(%s));b?.click();return !!b})()" % (at, json.dumps(name))), (name, buttons(p, at)); p.turn(.3)
asked = lambda p, op: [x for x in p.heard if x['action'] == 'models' and x['op'] == op]
WAITS = "waits={q:'What is a tide?',files:[],why:''};draw();setupBar();1"

# ---- an ordinary chat, as before
p = page(App()); check('an ordinary chat: a message starts the download, and the line says so', STARTS in line(p) and 'Qwen3-VL 4B, 3.1 GB' in line(p), line(p))

# ---- a task in Mac apps or on the web starts none
for mode in ('Browse', 'Computer'):
    p.js("pickAgent('%s');1" % mode); p.turn(.2); s = line(p); check(mode + ': the line does not say that sending starts a download', STARTS not in s and 'does not start a download: only the button does' in s, s)
    p.js("q.value='';noticeKept.clear();noticeRest();1"); p.heard.clear(); p.type('Find the opening hours of the library'); p.js('go.click();1'); p.turn(.4); s = p.js("notice.hidden?'':notice.innerText")
    check(mode + ': sent, the task stays, nothing is downloaded, and the way to the button is shown', p.js('q.value') == 'Find the opening hours of the library' and not asked(p, 'download') and 'needs an AI model' in s and 'Preferences' not in s and p.js("document.activeElement.classList.contains('easyget')"), (s, p.js('q.value'), p.js('document.activeElement.className')))
p.js("pickAgent('');q.value='';1"); p.turn(.2); check('without the task the line is as before', STARTS in line(p), line(p))
p.js("pickAgent('Work');1"); p.turn(.2); check('a task that DENBOX does alone does start it, and the line says so', STARTS in line(p), line(p)); p.js("pickAgent('');1")

# ---- a temporary chat keeps no question
S.manage(dict(action='new', temp=True)); TEMP = state(); p = page(App(), TEMP); s = start(p)
check('a temporary chat still says what it is', 'Temporary chat' in s and 'removed when you leave it' in s and 'Time Machine' in s, s); check('and offers the model below', 'needs an AI model' in s and [b for b in buttons(p, "$('easypage')") if b.startswith('Download and start chatting')], s)
check('the line says that a message starts no download there', STARTS not in line(p) and 'does not start a download: only the button does' in line(p), line(p))
a = App(dear='You are on a phone.'); a.auto = dict(why='dear'); p = page(a, TEMP); check('over a phone too', 'on a phone' in line(p) and 'another network' not in line(p) and 'only the button does' in line(p), line(p))
p = page(App(8, 5e9), TEMP); check('and with a full disk it does not say that a question waits', 'by itself' not in line(p) and 'waits here' not in line(p), line(p)); S.manage(dict(action='new'))

# ---- too little room on the disk: what happens by itself later is said before
p = page(App(8, 5e9)); s = line(p); check('a full disk: before sending the line says that the download begins by itself later', 'waits here' in s and 'enough free space' in s and 'Qwen3 1.7B, 1.0 GB, from Hugging Face by itself' in s, s)
p.js(WAITS); p.turn(.3); s = line(p); check('under the question that waits too, beside what is missing', 'does not fit on the disk' in s and 'As soon as there is enough free space, DENBOX downloads Qwen3 1.7B, 1.0 GB, from Hugging Face by itself. Then your question is answered.' in s and 'Check the disk again' in s, s)
p = page(App(48, 5e9)); p.js(WAITS); p.turn(.3); s = line(p); check('where a larger model can come instead, both are named', 'Qwen3 1.7B, 1.0 GB, or Qwen3-VL 4B, 3.1 GB, if there is room for it' in s, s)
for why in (dict(why='off'), dict(why='safe'), dict(error='made up')):
    a = App(8, 5e9); a.auto = why; p = page(a); p.js(WAITS); p.turn(.3); check('nothing begins by itself, so nothing is promised: %s' % why, 'does not fit' in line(p) and 'by itself' not in line(p), line(p))
a = App(3, 5e9); p = page(a); p.js(WAITS); p.turn(.3); check('nor on a Mac with too little memory', 'by itself' not in line(p), line(p))

# ---- More choices with too little room
a = App(48, 5e9); p = page(a); p.js('getStarted();1'); p.until("!!$('firstcard')?.querySelector('button')", 'the choices'); s = p.js("$('firstcard').innerText")
check('the text fits the button that looks at the disk again', 'Check the disk again' in s and 'This button asks huggingface.co' not in s and 'only looks at this Mac again: nothing is asked or downloaded' in s, s)
p.heard.clear(); press(p, "$('firstcard')", 'Check the disk again'); check('and that is all it does', [x['op'] for x in p.heard if x['action'] == 'models'] == ['firstrun'], p.heard)
a.free = 500e9; p.js('modal.close();getStarted();1'); p.until("!!$('firstcard')?.querySelector('button')", 'the choices'); s = p.js("$('firstcard').innerText"); check('with room the button downloads, and says so', 'Download and set up' in s and 'This button asks huggingface.co' in s, s)

# ---- a first download that failed names the buttons that stand there
failed = lambda why: dict(key='k@1', repo=VL, state='FAILED', error=why, size=3.1e9, first=True)
p = page(App(first=failed(M['FULL']))); s = line(p); check('a full disk: "then press Go on"', 'free some space, then press Go on.' in s and 'resume' not in s and 'Go on' in buttons(p, 'setupLine'), s)
p = page(App(first=failed(M['CHANGED']))); s, b = line(p), buttons(p, 'setupLine'); check('changed files: a button discards what came and begins again', 'Discard and begin again' in b and 'Go on' not in b and 'Discard it and download' not in s, (s, b))
if 'Discard and begin again' in b: p.heard.clear(); press(p, 'setupLine', 'Discard and begin again'); p.turn(.3); check('and it does both', [x['op'] for x in p.heard if x.get('op') in ('discard', 'download', 'resume')] == ['discard', 'download'] and asked(p, 'download')[0]['repo'] == VL and 'Downloading' in line(p), (p.heard, line(p)))

# ---- a connected program that does not answer now
a = App(servers=[dict(kind='lmstudio', name='LM Studio', port=1234, about='', key=True, address='http://127.0.0.1:1234', local=True, token=False)]); CARD = "modal.querySelector('.servercard')"; GOOD = dict(version=None, models=[dict(model='m1', size=None, label='', why='')]); there = "!!%s?.querySelector('[role=alert]:not([hidden])')" % CARD
p = page(a); p.js("settings('Model');1"); p.until(there, 'the error'); s = p.js(CARD + '.innerText'); check('no answer at first: not called connected', 'Connected to' not in s and 'Set up for 127.0.0.1:1234' in s, s)
a.models = GOOD; press(p, CARD, 'Refresh list'); s = p.js(CARD + '.innerText'); check('it answers: connected, with its models', 'Connected to 127.0.0.1:1234' in s and 'Use this model' in s and 'does not answer' not in s, s)
a.models = None; press(p, CARD, 'Refresh list'); s = p.js(CARD + '.innerText'); check('a refresh that fails: the old models are gone, and so is "Connected"', 'does not answer' in s and 'Connected to' not in s and 'm1' not in s and 'Use this model' not in s, s)

T.cleanup(); print('PASS the first screens say what happens' if not wrong else '%d FAILED' % len(wrong)); sys.exit(bool(wrong))
