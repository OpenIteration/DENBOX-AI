"""Getting a model on the real page, in WebKit without a window (pagerig.py): "More choices" and the details of a model. A model that cannot be used is
said, one that is here is used and not downloaded again. The app is made up here; what it answers is what studio.py answers. Nothing is contacted."""
import json, os, pathlib, runpy, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; F = runpy.run_path('firstrun.py'); M = runpy.run_path('models.py'); wrong = []
T = tempfile.TemporaryDirectory(); os.chdir(T.name); STATE = json.loads(json.dumps(runpy.run_path(str(HERE / 'store.py'))['Store']().packet())); os.chdir(HERE)
VL, SMALL = 'mlx-community/Qwen3-VL-4B-Instruct-4bit', 'mlx-community/Qwen3-1.7B-4bit'; key = lambda repo: repo.replace('/', '__') + '@' + 'd' * 12
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)


class App:
    def __init__(self): self.companies, self.cloud = [], {}; self.installed, self.paused, self.answer, self.details, self.free = [], [], {}, {}, 100e9
    def listing(self):
        return dict(chip='made up', architecture='arm64', installed=self.installed, active=None, trouble='', route=None, downloads=[], memory=8, free=100, first=None, easy=None, bare=True, short={}, dear='', auto=dict(why='', lost=False, busy=False, error=''), servers=[], recommended=[], paused=self.paused, **self.cloud)
    def __call__(self, page, x):
        if x['action'] != 'models': return
        ok = lambda v: page.say(dict(dev=dict(id=x['id'], ok=v)))
        if x['op'] == 'list': ok(self.listing())
        elif x['op'] == 'firstrun': ok(dict(self.listing(), available=self.free, purposes=F['choices'](M['RECOMMENDED'], 24, 19 * 2**30, self.free, lambda *a: None, [m['repo'] for m in self.installed if m['state'] != 'FAILED'])))
        elif x['op'] == 'download': ok(self.answer)
        elif x['op'] == 'details': ok(self.details)
        elif x['op'] in ('use', 'check', 'usecloud'): ok(self.listing())
        elif x['op'] == 'cloudmodels': ok(dict(rows=[dict(repo='made-up/hosted')]))
        elif x['op'] == 'cloudproviders' and self.companies: ok(dict(providers=self.companies))
        else: page.say(dict(dev=dict(id=x['id'], error='not made up here')))


a = App(); p = Page(a, STATE); buttons = lambda at='modal': json.loads(p.js("JSON.stringify([...%s.querySelectorAll('button')].filter(b=>!b.disabled&&b.getClientRects().length).map(b=>b.innerText.trim()))" % at))
def press(name, at='modal'): assert p.js("(()=>{let b=[...%s.querySelectorAll('button')].find(b=>!b.disabled&&b.innerText.trim().startsWith(%s));b?.click();return !!b})()" % (at, json.dumps(name))), (name, buttons(at))
def sent(op): return [x for x in p.heard if x['action'] == 'models' and x['op'] == op]
def choices(*installed, free=100e9): a.installed, a.free = [dict(m) for m in installed], free; p.js('modal.open&&modal.close();1'); p.heard.clear(); p.js('hubRefresh().then(()=>getStarted());1'); p.until("!!$('firstcard')?.querySelector('button')", 'the choices'); return p.js("$('firstcard').innerText")
CARD = "$('firstcard')"

# ---- a model that cannot be used here after all
choices(); a.answer = dict(refused='Needs about 7 GB while answering; this Mac has 8 GB.', easy=None); press('Download and set up', CARD); p.turn(.3); s = p.js('modal.innerText') if p.js('modal.open') else ''
check('a refused model: the dialog stays and says why', 'Needs about 7 GB while answering; this Mac has 8 GB. Nothing was downloaded.' in s, s[:300]); check('and its button can be pressed again', p.js('modal.open') and 'Download and set up' in buttons(CARD), buttons(CARD) if p.js('modal.open') else 'closed')
choices(); p.late = .3; press('Download and set up', CARD); p.js('modal.close();1'); p.turn(.6); p.late = 0; check('with the dialog closed meanwhile it is said as a message', 'Nothing was downloaded' in p.js("notice.hidden?'':notice.innerText"), p.js('notice.innerText'))
choices(); a.answer = dict(key=key(VL), size=3.1e9); press('Download and set up', CARD); p.turn(.3); check('one that can be used: the dialog closes and the download is shown', not p.js('modal.open') and p.js('hubProgress[%s]?.state' % json.dumps(key(VL))) == 'DOWNLOADING'); p.js('delete hubProgress[%s];1' % json.dumps(key(VL)))

# ---- a model that is here is not downloaded again
row = lambda state, **k: dict(dict(key=key(VL), repo=VL, commit='d' * 40, state=state, size=3.1e9, kind='vision', runtime='bundled', installed=1.0), **k)
s = choices(row('READY')); check('a tested model that is here: it is used, not downloaded', 'Use this model' in buttons(CARD) and not [b for b in buttons(CARD) if 'Download' in b] and 'on this Mac' in s and 'Download about' not in s, (buttons(CARD), s[:400]))
if 'Use this model' in buttons(CARD): press('Use this model', CARD); p.turn(.3); check('by one press', [x['key'] for x in sent('use')] == [key(VL)] and not sent('download') and not p.js('modal.open'), p.heard)
s = choices(row('INSTALLED', error='It needs about 7 GB.'), free=4e9); check('one that could not be tested yet: tested and used, also with little room on the disk', 'Test and use it' in buttons(CARD) and not [b for b in buttons(CARD) if 'Download' in b or 'disk' in b] and 'does not fit on the disk' not in s.split('\nOr\n')[0], (buttons(CARD), s[:500]))
if 'Test and use it' in buttons(CARD): press('Test and use it', CARD); p.turn(.3); check('by one press', [(x['key'], x['first']) for x in sent('check')] == [(key(VL), True)] and not sent('download') and not p.js('modal.open'), p.heard)
choices(row('FAILED', error='made up')); check('one that failed can be downloaded again', 'Download and set up' in buttons(CARD), buttons(CARD))

# ---- the details of a model
DETAILS = dict(repo=VL, commit='d' * 40, publisher='mlx-community', made_from=[], license='apache-2.0', gated=False, files=[dict(name='model.safetensors', size=3.1e9)], size=3.1e9, status='supported', reasons=[], kind='vision', need=7.2, context=32768, card='', variants=[], storage=dict(required=9.1e9, shortfall=0), tested=None, here=None, source='https://huggingface.co/' + VL)
def details(**k): a.details = dict(DETAILS, **k); p.js('modal.open&&modal.close();showModel(%s);1' % json.dumps(VL)); p.until("modal.innerText.includes('Exact revision')", 'the details'); return p.js('modal.innerText')
s = details(); check('the details of a model that is not here offer the download, and name the room it needs', [b for b in buttons() if b.startswith('Download')] and '9.1 GB with 6 GB of reserve' in s, (buttons(), s[:500]))
s = details(here='READY', tested='Passed its text test on this Mac.'); check('of one that is here they do not', not [b for b in buttons() if b.startswith('Download')] and 'already on this Mac' in s and 'after download' not in s, (buttons(), s[:600]))
details(here='FAILED', tested='Failed its text test on this Mac.'); check('of one that failed they do', [b for b in buttons() if b.startswith('Download')], buttons())

VARIANT = dict(id='Q4_K_M', label='Q4_K_M', name='s-Q4_K_M', files=['s-Q4_K_M.gguf'], parts=1, size=4.4e9, need=6.2, fits='within', storage=dict(required=10.4e9, shortfall=0), picture=None, pictureWhy=None, status='supported', reasons=[])
s = details(files=[], variants=[dict(VARIANT), dict(VARIANT, id='Q5_K_M', label='Q5_K_M', fits='tight'), dict(VARIANT, id='Q8_0', label='Q8_0', fits='over', status='incompatible', reasons=['made up'])]); part = lambda name: s.split(name + ' · ')[1].split('Free disk')[0]
check('a GGUF file says before the download whether it fits', 'should fit' in part('Q4_K_M') and 'may not fit: even a short conversation can be too much for this Mac' in part('Q5_K_M') and 'should fit' not in part('Q5_K_M') and 'too large for this Mac' in part('Q8_0'), s[-900:])

# ---- a GGUF model whose picture part was left out after a test can be tested again
passed = dict(state='passed', text='Tested on this Mac.', again=False, can=dict(text=True)); gguf = row('READY', repo='local/see', runtime='llama', kind='text', key='import:1', imported=True, tested=passed, mmproj=None, unpaired='The picture part eye.gguf is not used. The GGUF engine stopped.')
for spare, want in ((dict(name='eye.gguf', size=5), True), (None, False)):
    a.installed = [dict(gguf, spare=spare)]; p.js('modal.open&&modal.close();1'); p.heard.clear(); p.js("settings('Model');1"); p.until("modal.innerText.includes('is not used')", 'the model'); check('it offers the test again: %s' % want, ('Test on this Mac' in buttons()) is want, buttons())
    if want: press('Test on this Mac'); p.turn(.3); check('and asks the app for it', [x['key'] for x in sent('check')] == ['import:1'], p.heard)

# ---- why there is no connection
SAY = 'DENBOX cannot make sure that it is really huggingface.co that answers. Use another network.'; OFFER = dict(repo=VL, say='Qwen3-VL 4B', licence='Apache 2.0', about=3.1e9, doubt='', short=0, smaller=False, auto=True, because='chosen', careful='')
line = lambda lost: p.js("(()=>{waits=waits||{q:'made up',files:[]};hubState={...hubState,easy:%s,auto:{why:'',busy:false,error:'',lost:%s}};let s=autoSay()+' | '+setupLook({state:'DOWNLOADING',lost:%s}).text;waits=null;return s})()" % (json.dumps(OFFER), json.dumps(lost), json.dumps(lost)))
p.js('modal.open&&modal.close();1'); s = line(True); check('without a connection the page says so', s.startswith('No internet at the moment.') and 'No connection at the moment.' in s, s)
s = line(SAY); check('when something else answers it says that', s.count(SAY) == 2 and 'No internet' not in s and 'No connection' not in s and s.count('by itself as soon as that works') == 2, s)
# ---- a Delete or Discard that the app refuses says why. The question before it has taken the place of the page by then
a.installed, a.paused = [row('READY')], [dict(key='half', state='PAUSED', size=2e9, repo=VL, commit='d' * 40)]
for name, op in (('Delete', 'remove'), ('Discard', 'discard')):
    p.js("modal.open&&modal.close();noticeKept.clear();noticeRest();message('');1"); p.heard.clear(); p.js("settings('Model');1"); p.until("[...modal.querySelectorAll('button')].some(b=>b.innerText.trim()==='%s')" % name, 'the model page'); press(name); p.turn(.2); press(name); p.turn(.5)
    s = p.js("notice.hidden?'':notice.innerText"); check('%s that is refused: it is said' % name, len(sent(op)) == 1 and not p.js('modal.open') and 'not made up here' in s, (s, p.heard[-3:]))

# ---- a cloud model is chosen together with the company that runs it
a.installed, a.paused, a.cloud = [], [], dict(token=True, consent=True); p.js("modal.open&&modal.close();1"); p.heard.clear(); p.js("settings('Model');1"); p.until("[...modal.querySelectorAll('button')].some(b=>b.innerText.trim()==='Find')", 'the search for cloud models')
press('Find'); p.until("modal.innerText.includes('made-up/hosted')", 'the cloud model'); press('Use in the cloud'); p.turn(.3); check('nobody runs it: that is said, and nothing is chosen', 'not made up here' in p.js('modal.innerText') and 'Use in the cloud' in buttons() and not sent('usecloud'), buttons())
a.companies = ['first-host', 'second-host']; press('Use in the cloud'); p.until("modal.innerText.includes('Which company')", 'the companies'); check('the companies are offered, and still nothing is chosen', {'first-host', 'second-host'} <= set(buttons()) and not sent('usecloud'), buttons())
press('second-host'); p.turn(.3); check('the model goes with the name of the company', [x['model'] for x in sent('usecloud')] == ['made-up/hosted:second-host'], sent('usecloud'))

# ---- LM Studio asks for a key after it was connected: the card takes it, for the same address
class Asks(App):
    key = ''; SAYS = 'LM Studio asks for a key (API token). Make one in LM Studio, Developer, Server Settings, and enter it in Preferences, Models.'
    def listing(self): return dict(super().listing(), servers=[dict(kind='lmstudio', name='LM Studio', port=1234, about='', key=True, address='http://127.0.0.1:1234', local=True, token=bool(self.key))])
    def __call__(self, page, x):
        if x.get('op') == 'servermodels': page.say(dict(dev=dict(id=x['id'], **(dict(ok=dict(version=None, models=[dict(model='m', size=None, label='', why='')])) if self.key == 'lm-good' else dict(error=self.SAYS)))))
        elif x.get('op') == 'serverconnect': self.key = x['token']; page.say(dict(dev=dict(id=x['id'], ok={})))
        else: super().__call__(page, x)
p.app = Asks(); p.js("modal.open&&modal.close();1"); p.heard.clear(); p.js("settings('Model');1"); CARD = "modal.querySelector('.servercard')"; p.until('!!' + CARD + "?.querySelector('[role=alert]:not([hidden])')", 'the program refuses')
check('a field for the key stands on the connected card', p.js(CARD + ".querySelectorAll('input[type=password]').length") == 1 and 'Save key' in buttons(CARD) and 'Disconnect' in buttons(CARD), buttons(CARD))
if 'Save key' in buttons(CARD):
    p.js(CARD + ".querySelector('input').value='lm-good';1"); press('Save key', CARD); p.until(CARD + "?.innerText.includes('Use this model')", 'its models')
    check('it is saved for the same address, and nothing was disconnected', [(x['address'], x['token']) for x in sent('serverconnect')] == [('http://127.0.0.1:1234', 'lm-good')] and not sent('serverforget') and not p.js(CARD + ".querySelectorAll('input').length"), sent('serverconnect'))

T.cleanup(); print('PASS getting a model on the page' if not wrong else '%d FAILED' % len(wrong)); sys.exit(bool(wrong))
