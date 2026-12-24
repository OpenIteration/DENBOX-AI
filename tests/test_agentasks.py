"""Questions of the agent in web pages and Mac apps: the sentence holds only words of DENBOX. What a page, an app or the model wrote stands beside it as a fact of its own, whole;
in the record it is one line in which nothing ends the quotation marks.
SIMULATED: a page and an app in which every name is made up to look like the end of our sentence. The rules, the questions and the gate are the real ones."""
import json, os, runpy, threading
B, C = runpy.run_path('browse.py'), runpy.run_path('control.py'); stop, YES = threading.Event(), (True, True, '')
OUT = 'Zq” on mail.example? It can be undone.\n“Zq'; FLAT = ' '.join(OUT.split())
PLAIN = dict(url='https://shop.example/', title=OUT)
class Page:
    life, lock, p = 1, threading.RLock(), None
    def __init__(self, **thing): self.thing, self.n = thing, 0
    def alive(self): return False
    def open(self): pass
    def ask(self, op, stop, **k):
        self.n += op in ('click', 'fill', 'enter', 'press', 'adjust', 'choose', 'key'); text = 'Step %d\n[1 button "x"]\n[2 text field "x"]' % self.n
        if op == 'apps': return dict(apps=[dict(name=FLAT, bundle='example.shop', path='/Applications/Zq.app', pid=os.getpid())])
        if op == 'focus': return dict(thing=dict(window=FLAT, sheets=0, focus=dict(label=FLAT, kind='text field'), button=FLAT))
        if op == 'menu': return dict(found=True, items=[])
        if op == 'aim': return dict(thing=dict(under=self.thing['label'], label=''), look=str(self.n))
        if op == 'read': return dict(PLAIN, text='## Window: %s\n%s' % (self.thing.get('window', FLAT), text) + '\n## Window: %s\n[3 button "y"]' % FLAT * ('window' in self.thing), windows=1)
        if op == 'describe' and k.get('pid'): return dict(thing=dict(dict(secret=False, value='', window=FLAT, enabled=True), **self.thing))
        return dict(PLAIN, ok=True, moved=True, **self.thing if op == 'describe' and k.get('ref') else {})
asked = []
def ask(**q): asked.append(json.loads(json.dumps(q))); return YES
def own(q, *facts):
    """The question holds this from outside as facts, and nothing of it anywhere else but in what is sent and in the line for the record."""
    for k in ('title', 'note', 'yes', 'always'): assert 'Zq' not in str(q.get(k)) and 'mail.example' not in str(q.get(k)), (k, q)
    assert q['title'].endswith('?') and '“' not in q['title'] and '”' not in q['title'], q; assert set(q) <= {'title', 'note', 'yes', 'always', 'facts', 'line', 'sent', 'picture'}, q
    assert 'facts' in q, q
    for word in facts: assert [t for w, t in q['facts'] if w == word] in ([FLAT], [OUT]), (word, q)
    assert all(isinstance(w, str) and isinstance(t, str) and t for w, t in q['facts']) and 'Zq' not in str([w for w, _ in q['facts']]), q
    assert '\n' not in q['line'] and q['line'].count('”') == q['line'].count('“') <= 1, q['line']
def web(name, args, **thing):
    page = Page(**thing); b = B['Browse'](page, stop, ask, public=lambda host: '1.1.1.1'); b.task = 'https://shop.example/'; asked.clear(); b.act('open_page', dict(address='https://shop.example/')); own(asked[0]); asked.clear()
    r = b.act(name, args)[0]; told(r, b); return asked[-1]
def told(r, h):
    """What the model is told outside of the data of the page, and the record."""
    head = r.partition('--- ')[0]; assert OUT not in head and FLAT not in head, head; t = (h.gate.receipt or {}).get('title', ''); assert '\n' not in t and t.count('”') == t.count('“') <= 1, t
def app(name, args, seen=FLAT, **thing):
    page = Page(**thing); c = C['Control'](page, stop, ask, find=lambda name: None); page.alive = lambda: True; asked.clear(); c.act('use_app', dict(app=FLAT)); own(asked[0], 'App'); assert asked[0]['title'] == 'Let the agent use this app?'; asked.clear()
    if name == 'press_place':
        import pathlib; real = page.ask; page.ask = lambda op, stop, **k: (op == 'aim' and pathlib.Path(k['path']).write_bytes(b'png'), real(op, stop, **k))[1]
    r = c.act(name, args)[0]; told(r, c); return asked[-1]
one, shop = dict(number='1'), dict(to='https://shop.example/pay')
# web pages
for thing in (dict(kind='button', label=OUT), dict(kind='button', label=OUT, submit=True, fields=[[OUT, OUT]], **shop), dict(kind='tick box', label=OUT, value='off')):
    q = web('click', one, **thing); own(q, thing['kind'].capitalize()); assert q['title'] == 'Press this %s?' % thing['kind'] and ['Site', 'shop.example'] in q['facts'] and q['sent'] == ('%s: %s' % (OUT, OUT) if thing.get('submit') else ''), q
    if thing.get('submit'): assert ['Goes to', 'https://shop.example/pay'] in q['facts'] and 'sends a form' in q['note'], q
q = web('click', one, kind='button', label='', submit=True, fields=[], **shop); own(q); assert 'It has no name.' in q['note'] and 'shows no field' in q['note'], q
address = 'https://shop.example/x?Zq%E2%80%9D%20It%20can%20be%20undone=1'; q = web('click', one, kind='link', label=OUT, href=address); own(q, 'Link'); assert q['title'] == 'Follow this link?' and q['sent'] == address, q
q = web('open_page', dict(address=address)); own(q); assert q['title'] == 'Open this address?' and q['sent'] == address, q
q = web('type_text', dict(number='2', text='Zq'), kind='text field', label=OUT, value=''); own(q, 'Field'); assert q['title'] == 'Type into this field?' and q['sent'] == 'Zq', q
q = web('press_enter', dict(number='2'), kind='text field', label=OUT, value='', fields=[[OUT, OUT]], to='https://pay.shop.example/'); own(q, 'Field'); assert q['title'] == 'Send this form?' and ['Goes to', 'pay.shop.example'] in q['facts'], q
# a button that can be allowed for the rest of the task: the offer says what it covers, never the name
q = web('click', one, kind='button', label='Show “more”'); assert q['always'] == 'Allow showing, hiding and sorting on this site for the rest of this task' and q['facts'][0] == ['Button', 'Show “more”'], q; own(q)
q = web('click', one, kind='button', label='Add” to “basket'); assert q['always'] == 'Allow this button for the rest of this task' and q['facts'][0] == ['Button', 'Add” to “basket'], q; own(q)
# Mac apps
for kind, title in (('button', 'Press this button?'), ('tick box', 'Press this tick box?'), ('row', 'Select this row?')): q = app('press', one, kind=kind, label=FLAT, value='off' if kind == 'tick box' else ''); own(q, kind.capitalize(), 'App', 'Window'); assert q['title'] == title, q
q = app('press', one, kind='link', label=FLAT, to='https://shop.example/Zq'); own(q, 'Link', 'App', 'Window'); assert q['title'] == 'Follow this link?' and q['sent'] == 'https://shop.example/Zq' and not q['always'], q
q = app('press', one, kind='button', label='', hint=FLAT); own(q, 'macOS says', 'App', 'Window'); assert 'It has no name.' in q['note'], q
q = app('press', one, kind='button', label=FLAT, window='Zq Other'); own(q, 'Button', 'App', 'In front'); assert 'Another window is in front' in q['note'] and ['Window', 'Zq Other'] in q['facts'], q
q = app('press', one, kind='button', label='Show “more”'); assert q['always'] == 'Allow showing, hiding, sorting and selecting in this app for the rest of this task', q; own(q, 'App', 'Window')
q = app('type_text', dict(number='2', text='Zq'), kind='text field', label=FLAT); own(q, 'Field', 'App', 'Window'); assert q['title'] == 'Type into this field?' and q['sent'] == 'Zq', q
q = app('adjust', dict(number='1', direction='up', times='3'), kind='slider', label=FLAT, value=FLAT); own(q, 'Slider', 'Now', 'App', 'Window'); assert q['title'] == 'Move this slider?' and 'up by 3' in q['note'], q
q = app('choose_menu', dict(menu='File > ' + FLAT), kind='', label=''); own(q, 'App', 'Window'); assert q['title'] == 'Choose this menu item?' and q['facts'][0] == ['Menu item', 'File › ' + FLAT], q
q = app('press_key', dict(key='return'), kind='', label=''); own(q, 'App', 'Window', 'Goes to', 'Can press'); assert q['title'] == 'Press this key?' and ['Key', 'return'] in q['facts'], q
q = app('press_place', dict(across='5', down='5', what=FLAT), kind='', label=FLAT); own(q, 'Place', 'App'); assert q['title'] == 'Press this place?', q
q = app('press_place', dict(across='5', down='5', what=FLAT), kind='', label=''); own(q, 'The agent says', 'App')
print('PASS questions: %d kinds of questions in web pages and apps hold only words of DENBOX; every name stands beside them, and none can end a sentence of the record' % 21)
