"""Rules of the agent's browser and of app control, with made-up windows in place of the real programs. No program is started and no window opened."""
import ast, pathlib, runpy, threading, types
P = pathlib.Path; B = runpy.run_path('browse.py'); C = runpy.run_path('control.py'); Trouble, Declined = B['Trouble'], B['Declined']
YES = (True, False, '')


def refused(do, says, kind=Trouble):
    try: r = do()
    except Exception as e: assert type(e).__name__ in (kind.__name__, 'Declined') and says.lower() in str(e).lower(), (type(e).__name__, str(e)); return str(e)
    raise AssertionError('allowed: ' + str(r)[:300])


# ---- the browser
SITE = 'https://garden.example'; LIST = SITE + '/stories'


class Page:
    """A list of stories, each with a link of the same name. `answer` replaces the reply to one kind of request."""
    def __init__(self): self.url, self.asked, self.answer = '', [], {}
    def alive(self): return False
    def ask(self, op, stop, allow=None, **k):
        self.asked.append((op, k.get('url') or k.get('ref')))
        if op in self.answer: return dict(self.answer[op])
        if op == 'open': self.url = k['url']
        if op == 'click': self.url = SITE + '/story/%d' % k['ref']
        if op == 'back': self.url = LIST
        v = dict(ok=True, can=True, url=self.url, title='Garden')
        if op == 'read': v['text'] = ' '.join('[%d link "Read more"]' % n for n in range(1, 5)) if self.url == LIST else 'Story at ' + self.url
        if op == 'describe' and k.get('ref'): v.update(kind='link', label='Read more', href=SITE + '/story/%d' % k['ref'], at=self.url, near=['', ''])
        return v


def browser():
    page, says = Page(), []
    b = B['Browse'](page, threading.Event(), lambda **q: says.append(q) or YES, public=lambda host: '1.1.1.1'); b.task = 'Read the stories at ' + LIST
    return page, says, b


page, says, b = browser(); b.act('open_page', dict(address=LIST))
for n in (1, 2, 3, 4):
    assert 'Followed the link' in b.act('click', dict(number=str(n)))[0]; b.act('go_back', {})
assert [ref for op, ref in page.asked if op == 'click'] == [1, 2, 3, 4], 'links of one name that lead to four places are four steps'
page, says, b = browser(); b.act('open_page', dict(address=LIST))
for n in (1, 2):
    b.act('click', dict(number='1')); b.act('go_back', {})
refused(lambda: b.act('click', dict(number='1')), 'already done twice')   # the same link from the same page stays guarded

# the first page leads to another site: what the window says about it reaches the model
page, says, b = browser(); page.answer['open'] = dict(url='', blocked='sign.example', notes=[])
refused(lambda: b.act('open_page', dict(address=SITE + '/go')), 'tried to go to sign.example'); assert not b.made

# the part after # is opened, shown in the question, and counts like the rest of the address
page, says, b = browser(); APP = 'https://app.example.com/'; b.task = 'Open ' + APP + '#/settings/billing'
b.act('open_page', dict(address=APP + '#/settings/billing')); assert page.asked[0] == ('open', APP + '#/settings/billing') and says[0]['sent'] == APP + '#/settings/billing', (page.asked, says)
says.clear(); b.act('open_page', dict(address=APP + '#/made/up/by/the/model')); assert [q['title'] for q in says] == ['Open this address?'] and says[0]['sent'].endswith('#/made/up/by/the/model'), says
assert b.vet(APP + 'a?q=1#x y'.replace(' ', '%20'))[0] == APP + 'a?q=1#x%20y' and b.vet(APP + '#')[0] == APP
refused(lambda: b.vet(APP + '#a b'), 'characters')
page, says, b = browser(); b.ask = lambda **q: says.append(q) or ((True, False, '') if q['title'].startswith('Let the agent') else (False, False, ''))
b.act('open_page', dict(address=SITE + '/b')); refused(lambda: b.act('open_page', dict(address=SITE + '/order/confirm?pay=yes')), 'declined'); n = len(says)
refused(lambda: b.act('open_page', dict(address=SITE + '/order/confirm?pay=yes#again')), 'already declined'); assert len(says) == n

# a reply that the window could not put together is said at once
page, says, b = browser(); b.act('open_page', dict(address=LIST)); page.answer['read'] = dict(unreadable=True)
refused(lambda: b.act('read_page', {}), 'cannot be passed on')

# doubt about an earlier try is kept also for steps that are told apart by where they lead
G = runpy.run_path('gate.py'); g = G['Gate'](threading.Event()); g.permit('click', 'Follow it', 'site', same='a'); g.effect('click', {}, lambda: {})
assert g.doubtful('Follow it', 'site') and not g.doubtful('Follow it', 'other')

# closing the browser window ends a Browse task, and nothing else
for name in ('studio.py', 'release.py'):
    code = next(n for n in ast.parse(P(name).read_text()).body if isinstance(n, ast.FunctionDef) and n.name == 'outsidenews')
    for event, run, ends in (('closed', dict(mode='Browse'), True), ('closed', None, False), ('closed', dict(mode='Computer'), False), ('closed', dict(mode='Edit'), False), ('stop', dict(mode='Browse'), True), ('stop', dict(mode='Computer'), True)):
        agent = types.SimpleNamespace(run=run, stopping=threading.Event(), stop=lambda: None); scope = dict(agent=agent, AppHelper=types.SimpleNamespace(callAfter=lambda f: f()))
        exec(compile(ast.Module([code], []), name, 'exec'), scope); scope['outsidenews'](event); assert agent.stopping.is_set() == ends, (name, event, run)


# ---- app control
class Helper:
    """Answers like DENBOX Control. `did` is what would have reached the app."""
    def __init__(self): self.did, self.asked, self.focus, self.button, self.under, self.words = [], [], 'Name', 'Done', '', ''
    def alive(self): return True
    def close(self): pass
    def ask(self, op, stop, **k):
        self.asked.append(op)
        if op in ('choose', 'key', 'click', 'press'): self.did.append(op); return dict(ok=True)
        if op == 'apps': return dict(apps=[])
        if op == 'read': return dict(text='## Window: Vault\n[1 button "Show"]', windows=1)
        if op == 'focus': return dict(thing=dict(window='Vault', sheets=0, button=self.button, focus=dict(label=self.focus, kind='button')))
        if op == 'menu': return dict(found=True, items=[] if len(k['path']) > 1 else ['Restart', 'Shut Down…'])
        if op == 'aim': return dict(thing=dict(kind='place', label=self.words, under=self.under, window='Vault'), picture=False, look='1')
        return dict(ok=True)


def control():
    helper, says = Helper(), []
    c = C['Control'](helper, threading.Event(), lambda **q: says.append(q) or YES); c.app = dict(name='Vault', bundle='com.example.vault', pid=4321, path='')
    return helper, says, c


for first in ('Apple', 'apple', 'Apple.', '.Apple', 'Apple…', 'Apple .', '…apple', 'Apple..', '.'):
    helper, says, c = control()
    for name, menu in (('read_menu', first), ('read_menu', first + ' > Recent Items'), ('choose_menu', first + ' > Shut Down…'), ('choose_menu', first)):
        refused(lambda: c.act(name, dict(menu=menu)), 'not available')
    assert not helper.asked and not says, (first, helper.asked)
helper, says, c = control(); assert 'Restart' in c.act('read_menu', dict(menu='File'))[0]; c.act('choose_menu', dict(menu='File > New')); assert helper.did == ['choose'] and len(says) == 1
for word in ('Services', 'Dienste', 'Servicios', 'Servizi', 'サービス', 'dienste…'):   # the Services menu in the language of the Mac
    helper, says, c = control()
    for name in ('read_menu', 'choose_menu'): refused(lambda: c.act(name, dict(menu='Finder > %s > New Terminal at Folder' % word)), 'not available')
    assert not helper.asked and not says, word

OWNER = 'only the owner presses it'
for menu in ('Item > Password > Show', 'Edit > Password > Copy', 'Item > Copy > Password'):
    helper, says, c = control(); refused(lambda: c.act('choose_menu', dict(menu=menu)), OWNER); assert not helper.did and not says, menu
for label in ('Copy password', 'Show password', 'Copy API key'):
    helper, says, c = control(); helper.under = label; refused(lambda: c.act('press_place', dict(across='50', down='50')), OWNER)
    helper.under, helper.words = '', label; c.spots = '[7 spot "%s"] at 50%% across, 50%% down' % label; refused(lambda: c.act('press', dict(number='7')), OWNER)
    refused(lambda: c.act('choose_menu', dict(menu='Edit > ' + label)), OWNER)
    helper.focus = label
    for key in ('return', 'space'): refused(lambda: c.act('press_key', dict(key=key)), OWNER)
    helper.focus, helper.button = 'Name', label; refused(lambda: c.act('press_key', dict(key='return')), OWNER)
    assert not helper.did and not says, (label, helper.did, says)
    c.act('press_key', dict(key='space')); c.act('press_key', dict(key='tab')); assert helper.did == ['key', 'key'], 'other keys, which cannot press that button, are asked about as before'
helper, says, c = control(); helper.under = 'Show details'; c.act('press_place', dict(across='50', down='50')); c.act('press_key', dict(key='return')); assert helper.did == ['click', 'key'] and len(says) == 2
print('PASS rules of browser and app control: links of one name, redirects, addresses with #, closing the window, the Apple menu and buttons for passwords')
