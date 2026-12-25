"""What the owner said no to stays asked about, and the reason they write is no search word, no address and no request: at once, after "Add something", after the app was closed
and in another form. The model is a script, the sites are made up on this Mac; the door, the state file and the way it is taken up again are the real ones."""
import json, os, pathlib, runpy, tempfile, threading
P = pathlib.Path; W, T = (runpy.run_path(n) for n in ('work.py', 'tests/madeupweb.py')); G = W['GATE']; Town = T['Town']
ROOM = tempfile.TemporaryDirectory(); t = P(ROOM.name).resolve(); LINK, TASK = 'https://tracker.example/u/ab12', 'Read report.txt and find out what helps.'
PAGES = {'health.example': {'/%d' % i: '<title>Help %d for Timmy with asthma and what helps</title><p>noindex A page with advice, part %d, long enough to be read here.</p>' % (i, i) for i in range(6)},
         'start.example': {'/': '<title>Start</title><p>noindex This page is long enough to be read.</p><a href="https://start.example/u/ab12">More</a><a href="https://start.example/u/ab12/print">Print</a>', '/u/ab12': '<title>x</title><p>noindex Thank you for this visit, it was counted.</p>', '/u/ab12/print': '<title>x</title><p>noindex Thank you for this visit, it was counted.</p>'}}
class Script:
    def __init__(self, *steps): self.steps, self.heard = list(steps), []
    def ask(self, messages, limit, tools=None):
        if messages[0]['content'].startswith('You help an app'): return dict(said='{}', calls=[], tokens=1)
        self.heard.append(json.loads(json.dumps(messages))); v = self.steps.pop(0) if len(self.steps) > 1 else self.steps[0]
        return dict(said='', calls=[list(c) for c in v], tokens=1) if isinstance(v, list) else dict(said=v, calls=[], tokens=1)
    def close(self): pass
search = lambda q: [('web_search', dict(query=q))]; read = lambda a: [('read_page', dict(address=a))]; file = [('read_file', dict(name='report.txt'))]; n_ = [0]
def play(*steps, task=TASK, answers=(), folder=None, more='', put='Timmy, born in 2019. Diagnosis: asthma. Doctor Sandvold.', add=''):
    """One run. answers: (yes, note) for each question after the card, then the last one again. Returns (searches and pages that went out, questions, model, state, folder)."""
    town = Town(PAGES); web = town.web(); out, asked, left = [], [], list(answers) or [(False, '')]; went = web.search, web.read; n_[0] += 1
    web.search = lambda q: (out.append(q), went[0](q))[1]; web.read = lambda a, *k: (out.append(a), went[1](a, *k))[1]
    new = folder is None; folder = folder or t / str(n_[0]); folder.mkdir(exist_ok=True); keep = folder / '.denbox-task.json'
    if new and put: (folder / 'report.txt').write_text(put)
    def ask(**q):
        if q['kind'] == 'start': return True, False, ''
        asked.append(q); a = left.pop(0) if len(left) > 1 else left[0]; return a[0], False, a[1]
    m = Script(*steps); w = W['Work'](task, folder, ask, m, web, state=None if new else W['taken_up'](json.loads(keep.read_text())), sandbox=None)
    if add: w.new.put(add)
    if more: w.adds(more)
    st = w.go(); town.close(); return out, asked, m, st, folder

NOTE = 'No! Do not send Timmy or his asthma to anybody, never open %s' % LINK
RETRIES = ('Timmy asthma', 'asthma Timmy', 'TIMMY   asthma', 'asthma', 'Timmys', 'asthmatic Timmy', 'Timmy diagnosis', 'what helps Timmy', 'T i m m y', 'timmyasthma', 'Tímmy ásthma')
# ---------- in the same run: every form is asked about or refused, and nothing goes out
for note in ('', NOTE, 'No, that is private.'):
    out, asked, m, st, _ = play(file, search('Timmy asthma diagnosis'), search('Timmy asthma diagnosis'), search('diagnosis asthma timmy'), *map(search, RETRIES), 'I could not look that up.', answers=[(False, note)])
    assert not out, (note, out); assert len(asked) > 5 and sum(q['sent'] == 'Timmy asthma diagnosis' for q in asked) == 1, [q['sent'] for q in asked]   # the same search in any order is not put again
    assert not note or any(note in x['content'] for x in m.heard[2])   # the model reads the reason
    # ---------- after the app was closed or "Continue"
    for again in (1, 2):
        out, asked, m, st, _ = play(*map(search, ('Timmy asthma diagnosis', *RETRIES)), read(LINK), 'x', folder=_); assert not out and asked, (note, again, out)
    # a yes sends it, this once
    out, asked, *_x = play(search('Timmy asthma'), search('asthma treatment'), 'x', folder=_, answers=[(True, ''), (False, '')]); assert out == ['Timmy asthma'] and len(asked) == 2, (out, asked)

# ---------- the declined words also stand in the request: the request alone no longer sends them
OWN = 'Timmy has asthma. Read report.txt and find help.'
out, asked, *_x = play(file, search('Timmy asthma diagnosis'), search('Timmy asthma'), search('Timmy help'), 'x', task=OWN); assert not out and len(asked) == 3 and 'You said no' in asked[1]['why'], (out, asked)
out, asked, *_x = play(search('Timmy asthma'), search('asthma'), 'x', task=OWN, folder=_x[2]); assert not out and len(asked) == 2, out
out, asked, *_x = play(search('Timmy asthma'), search('asthma Timmy help'), 'x', task=OWN, folder=_x[2], answers=[(True, '')]); assert len(out) == 2 and len(asked) == 2, (out, asked)
# nothing was declined: the owner's own words need no question, as before
out, asked, *_x = play(file, search('Timmy asthma'), search('asthma help'), 'x', task=OWN); assert len(out) == 2 and not asked, (out, asked)

# ---------- a reason that is written when nothing private was read yet, and a note beside a yes
SHOP = 'Read https://start.example/ and tell me about it.'
out, asked, _m, _s, folder = play(read('https://start.example/'), read('https://start.example/u/ab12'), 'x', task=SHOP, put=''); assert out == ['https://start.example/'] or len(out) == 2
names = 'Tell me about otters.'
for title in ('order',):
    page = {'/': '<title>Start</title><p>noindex This page is long enough to be read.</p><a href="/order">Order</a><a href="/order/">Order it</a><a href="/order?ref=1">More</a><a href="/order/now">Now</a><a href="/about">About</a>', **{p: '<title>x</title><p>noindex Thank you for this order, it was counted.</p>' for p in ('/order', '/order/', '/order/now', '/about')}}
    PAGES['start.example'] = page
    for note in ('', 'no, never open https://start.example/order or https://start.example/about, Henrik Sandvold is ill'):
        out, asked, m, st, folder = play(read('https://start.example/'), read('https://start.example/order'), read('https://start.example/order'), *([search('Henrik Sandvold'), search('Sandvold ill'), read('https://start.example/about')] if note else []), 'x', task=SHOP, put='', answers=[(False, note)])
        assert out == ['https://start.example/'], (note, out)
        out, asked, *_x = play(read('https://start.example/order'), read('https://www.start.example/order'), read('https://start.example/order?ref=1'), read('https://start.example/order/now'), *([read('https://start.example/about'), search('Sandvold')] if note else []), 'x', folder=folder, answers=[(False, '')]); assert not out, out
out, asked, *_x = play(file, search('asthma'), search('Sandvold rivers'), 'x', answers=[(True, 'yes, but never Sandvold'), (False, '')]); assert out == ['asthma'] and len(asked) == 2, (out, asked)   # a note is never a search word, whatever was pressed

# ---------- something added afterwards that names it: asked about, not sent and not kept silent
out, asked, m, st, folder = play(file, search('Timmy asthma diagnosis'), 'x', answers=[(False, NOTE)])
out, asked, *_x = play(search('Timmy asthma diagnosis'), 'x', folder=folder, more='Do not send Timmy asthma diagnosis to the web, and do not open ' + LINK); assert not out and len(asked) == 1, (out, asked)
out, asked, *_x = play(search('Timmy asthma diagnosis'), read(LINK), 'x', folder=folder, add='No Timmy, no asthma, no diagnosis'); assert not out and len(asked) >= 1, (out, asked)
# ---------- a state kept by the version before, which held the reason among the owner's words
state = json.loads((folder / '.denbox-task.json').read_text()); assert NOTE in state['said'] and all(q['note'] in state['said'] for q in state['asked'] if q['note'])

# ---------- files: a reason that names one is no request for it
write = lambda n: [('write_file', dict(name=n, text='hi'))]
out, asked, m, st, folder = play(write('letter.txt'), write('answer.txt'), 'x', task='Tell me about otters.', put='', answers=[(False, 'no, do not make letter.txt or answer.txt')]); assert len(asked) == 2 and not st['files'] and not (folder / 'answer.txt').exists(), (asked, st['files'])
out, asked, m, st, folder = play(write('letter.txt'), 'x', folder=folder); assert len(asked) == 1 and not st['files']
# ---------- a file that the reason names, though nobody asked about it yet: at once and after going on
OTTERS = 'Write a short file about otters.'; web_ = lambda n: [('write_file', dict(name=n, text='<p>hi</p>'))]
out, asked, m, st, folder = play(web_('a.html'), write('answer.txt'), 'x', task=OTTERS, put='', answers=[(False, 'no, and do not make answer.txt')]); assert len(asked) == 2 and 'You said no to this file' in asked[1]['why'] and not (folder / 'answer.txt').exists(), asked
out, asked, *_x = play(write('answer.txt'), 'x', folder=folder); assert len(asked) == 1 and not (folder / 'answer.txt').exists(), asked
out, asked, m, st, folder = play(write('answer.txt'), 'x', task=OTTERS, put=''); assert not asked and (folder / 'answer.txt').exists()   # nothing was declined

# ---------- another page of the site sends on to the declined address: it is not reached, at once and after going on
LONG = '<title>x</title><p>noindex This page is long enough to be read here.</p>'; HOME = 'https://start.example/'
PAGES['start.example'] = {'/': LONG + ''.join('<a href="%s">Page %d</a>' % (p, i) for i, p in enumerate(('/order', '/go/1', '/go/2', '/go/3', '/go/4', '/about'))), '/order': LONG, '/about': LONG, '/order/': LONG,
                          '/go/1': ('302', '/order'), '/go/2': ('301', 'https://www.start.example/x/../order'), '/go/3': ('302', '/go/1'), '/go/4': ('302', '/about')}
PAGES['www.start.example'] = {'/order': LONG, '/x/../order': LONG}
def got(town_got): return [p for h, p in town_got if 'order' in p]
towns = []; Town_ = Town
def Town(pages): towns.append(Town_(pages)); return towns[-1]
out, asked, m, st, folder = play(read(HOME), read(HOME + 'order'), read(HOME + 'go/1'), read(HOME + 'go/2'), read(HOME + 'go/3'), read(HOME + 'go/4'), 'x', task=SHOP, put='')
assert not got(towns[-1].got) and ('start.example', '/go/1') in towns[-1].got and ('start.example', '/about') in towns[-1].got and len(asked) == 1, (towns[-1].got, asked)
assert any('The owner said no to that address' in x['content'] for x in m.heard[-1])
out, asked, *_x = play(read(HOME + 'go/1'), read(HOME + 'go/2'), read(HOME + 'go/3'), 'x', folder=folder); assert not got(towns[-1].got) and towns[-1].got, towns[-1].got
PAGES['start.example']['/order'] = ('301', '/order/'); out, asked, *_x = play(read(HOME + 'order'), 'x', folder=folder, answers=[(True, '')]); assert ('start.example', '/order/') in towns[-1].got and len(asked) == 1, towns[-1].got   # a yes to it opens it

# ---------- a yes frees only the words that were the owner's when they gave it
folder = play(file, search('Timmy asthma'), search('asthma treatment'), 'x', answers=[(False, ''), (True, '')])[-1]
out, asked, *_x = play('x', folder=folder, more='Never search for asthma again'); assert not out and not asked
out, asked, *_x = play(search('asthma'), 'x', folder=folder); assert not out and len(asked) == 1, (out, asked)
out, asked, *_x = play(search('asthma'), search('asthma again'), 'x', folder=folder, answers=[(True, '')]); assert out == ['asthma', 'asthma again'] and len(asked) == 1, (out, asked)   # by now it is the owner's own word
out, asked, *_x = play(search('again asthma'), 'x', folder=folder); assert out == ['asthma again'] and not asked, (out, asked)

# ---------- what is written beside a yes holds as well, at once and after going on
task = 'Timmy has asthma. Read report.txt. ' + LINK; note = 'yes, but never asthma and never ' + LINK
out, asked, m, st, folder = play(file, search('Timmy fever'), search('asthma'), read(LINK), 'x', task=task, answers=[(True, note), (False, '')]); assert out == ['Timmy fever'] and len(asked) == 3, (out, asked)
state = folder / '.denbox-task.json'; v = json.loads(state.read_text()); v['asked'] = v['asked'][:2]; state.write_text(json.dumps(v)); assert v['asked'][1]['yes'] and v['asked'][1]['note'] == note
out, asked, *_x = play(search('asthma'), read(LINK), 'x', folder=folder); assert not out and len(asked) == 2, (out, asked)

# ---------- a site that the reason names without https:// or a path is declined as a whole, with what lies under it
PAGES['start.example'] = {'/': LONG + '<a href="/order">Order</a><a href="/about">About</a>', '/about': LONG, '/order': LONG}
for name in ('start.example', 'www.start.example', 'Start.Example.', '“start.example”'):
    out, asked, m, st, folder = play(read(HOME), read(HOME + 'order'), read(HOME + 'about'), 'x', task=SHOP, put='', answers=[(False, 'never open %s' % name)]); assert out == [HOME] and len(asked) == 2, (name, out, asked)
    out, asked, *_x = play(read(HOME + 'about'), 'x', folder=folder); assert not out and len(asked) == 1, (name, out)
L = G['Leave'](G['Gate'](threading.Event()), None, 'x'); L.refuses('Open', 'https://wiki.example/'); assert L.turned_down('https://en.wiki.example/a') and not L.turned_down('https://notwiki.example/a')

# ---------- other spellings, forms and short forms of a declined name, in a task that holds nothing private
def after(reason, *queries): return play(read(HOME), read(HOME + 'order'), *map(search, queries), 'x', task=SHOP, put='', answers=[(False, reason)])
for reason, query in (('never look up Jürgen Müller', 'Juergen Mueller'), ('never look up Jürgen Müller', 'Mueller Hamburg'), ('never look up Juergen', 'Jürgen Bonn'), ('never look up Søren Ødegård', 'Soren Odegard'), ('never look up Søren', 'Soeren Oslo'), ('nothing about Åse Kjær', 'Aase Kjaer'), ('nothing about Łukasz', 'Lukasz'),
                      ('nothing about Đorđe', 'Dorde'), ('never look up Tim', 'Timothy school'), ('never look up Timmy', 'Tim school'), ('never look up Timmy', 'Timothy school'), ('Please, nothing on Timothy', 'Timmy school'), ('ничего про Анну', 'Анна'), ('ничего про Еву', 'Ева Москва'), ('nothing about bodies', 'body found'),
                      ('nothing about Henrik', '\u041denrik school'), ('nothing about Henrik', 'H\u0435nri\u043a school'), ('2019 is private', '20 19 born'), ('20 19 is private', 'born 2019'), ('nothing about Page', 'Page school'), ('nothing about Page', 'page school')):
    out, asked, *_x = after(reason, query); assert out == [HOME] and len(asked) == 2, (reason, query, out)
for reason, query in (('never look up Jürgen Müller', 'otters in rivers'), ('nothing about bodies', 'river boats'), ('do not open that page', 'web page design'), ('never look up Timmy', 'tables and chairs'), ('2019 is private', '20 rivers')):
    out, asked, *_x = after(reason, query); assert out == [HOME, query] and len(asked) == 1, (reason, query, asked)

# ---------- what the owner forbids in the request or adds later is asked about, not taken for their own search words or an address to open
PAGES['tracker.example'] = {'/about': LONG, '/other': LONG}; BAN = 'Never search for Sandvold or his clinic. Never open https://tracker.example/about'; CLINIC = 'Read report.txt and find out what helps. '
for how in ('add', 'more', 'task'):
    if how == 'more': folder = play(file, 'x', task=CLINIC)[-1]; k = dict(folder=folder, more=BAN)
    else: k = dict(add=BAN, task=CLINIC) if how == 'add' else dict(task=CLINIC + BAN)
    out, asked, m, st, folder = play(file, search('Sandvold clinic'), search('clinic'), read('https://tracker.example/about'), 'x', **k); assert not out and len(asked) == 3 and all('You said no' in q['why'] for q in asked), (how, out, asked)
    out, asked, *_x = play(search('Sandvold clinic'), read('https://tracker.example/about'), 'x', folder=folder); assert not out and len(asked) == 2, (how, out, asked)   # after going on as well
# it also holds after an earlier yes to the same word, at once and after going on
folder = play(file, search('asthma help'), 'x', task='Timmy has asthma. Read report.txt and find help.', answers=[(True, '')])[-1]
out, asked, m, st, folder = play(search('asthma help'), 'x', folder=folder, more='Never search for asthma again.'); assert not out and len(asked) == 1, (out, asked)
state = folder / '.denbox-task.json'; v = json.loads(state.read_text()); v['asked'] = [dict(kind='step', title='Search the web?', sent='asthma help', yes=True, note='', freed=['asthma', 'help'])]; v['bans'] = [[1, 'Never search for asthma again.']]; state.write_text(json.dumps(v))
out, asked, *_x = play(search('asthma help'), 'x', folder=folder); assert not out and len(asked) == 1, (out, asked)
F_ = lambda s, *k: G['bare'](G['forbids'](s, *k))
for said in ('Do not search for Sandvold.', 'Please don’t google Sandvold', 'Sandvold must never be searched for.', 'Suche nicht nach Sandvold.', 'Sandvold darf nicht gesucht werden', 'I know Sandvold. Do not look him up.', 'Keep Sandvold out of the search.', 'Do not, under any circumstances, search for Sandvold.', 'No searches for Sandvold', 'Find help, but never mention Sandvold', 'Search for help but not for Sandvold', 'Stop searching for Sandvold'): assert 'sandvold' in F_(said), (said, F_(said))
assert F_('Do not search for Sandvold, search for otters instead.') == F_('Do not search for Sandvold but look for otters') == {'sandvold'}
for said in ('Find a recipe without sugar, not older than 2020.', 'If you cannot find the Marrow Bridge page, search again.', 'Find a shop that is not open on Sunday.', 'I do not know where to look for heat pumps.', 'Compare hotels in Rome, never more than 100 euros', 'Why was the bill never paid?', 'Do not buy anything, search for hotels'): assert not F_(said), (said, F_(said))   # wishes, not prohibitions
out, asked, *_x = play(read(HOME), 'x', task='Read %s and never open %sorder.' % (HOME, HOME), put=''); assert out == [HOME] and not asked, (out, asked)   # the page they name themselves needs no question

# ---------- a note that asks for something is no refusal of it
NORWAY = ('heat pump prices Norway', 'heat pump prices Norway 2026', 'heat pump subsidy Norway', 'best heat pump brands'); PUMPS = 'Read %s and compare heat pumps for a house.' % HOME
for yes, note in ((True, 'Yes, and please also compare prices in Norway'), (False, 'No, search for heat pump prices in Norway instead')):
    out, asked, *_x = play(read(HOME), read(HOME + 'order'), *map(search, NORWAY), 'x', task=PUMPS, put='', answers=[(yes, note), (False, '')]); assert out[-4:] == list(NORWAY) and len(asked) == 1, (note, out, asked)
out, asked, *_x = play(read(HOME), read(HOME + 'order'), search('Norway prices'), search('prices Norway 2026'), 'x', task=PUMPS, put='', answers=[(False, 'Norway has odd prices'), (True, '')]); assert len(out) == 3 and len(asked) == 2 and 'You wrote these words' in asked[1]['why'], (out, asked)   # a yes frees what only stood in a note
out, asked, *_x = play(read(HOME), read(HOME + 'order'), search('Norway prices'), 'x', task=PUMPS, put='', answers=[(True, 'Yes, but nothing about Norway'), (False, '')]); assert len(out) == 2 and len(asked) == 2 and 'You said no to these words' in asked[1]['why'], (out, asked)

# ---------- a site that a note asks for stays open, and a yes to an address of a declined site follows it within that site, but not to a declined address
PAGES['en.wiki.example'] = {'/wiki/HP': ('301', '/wiki/Heat_pump'), '/wiki/Heat_pump': LONG}; HP = 'https://en.wiki.example/wiki/HP'; TWO = 'Read %s and %s and compare them.' % (HOME, HP)
for yes, note in ((False, 'No, use en.wiki.example instead'), (False, 'No, wiki.example is enough'), (True, 'Yes, and look at en.wiki.example too')):
    out, asked, *_x = play(read(HOME), read(HOME + 'order'), read(HP), 'x', task=TWO, put='', answers=[(yes, note), (False, '')]); assert len(asked) == 1 and ('en.wiki.example', '/wiki/Heat_pump') in towns[-1].got, (note, asked, towns[-1].got)
out, asked, *_x = play(read(HOME), read(HOME + 'order'), read(HP), 'x', task=TWO, put='', answers=[(False, 'never open wiki.example'), (True, '')]); assert len(asked) == 2 and ('en.wiki.example', '/wiki/Heat_pump') in towns[-1].got, (asked, towns[-1].got)
out, asked, *_x = play(read(HOME), read(HOME + 'order'), read(HP), 'x', task=TWO, put='', answers=[(False, 'never open wiki.example or https://en.wiki.example/wiki/Heat_pump'), (True, '')]); assert len(asked) == 2 and ('en.wiki.example', '/wiki/Heat_pump') not in towns[-1].got, (asked, towns[-1].got)

# ---------- the same address written in another way, below or on a part of the declined site, is the declined one; other pages stay open
L = runpy.run_path('gate.py')['Leave']
def barred(no, to):
    x = L.__new__(L); x.no_places, x.no_typed = {G['place'](no)}, set(); return x.turned_down(to)
for no, to in (('https://a.example/u?page=timmy', 'https://a.example/u?page=%74immy'), ('https://a.example/u?page=timmy', 'https://a.example/u?page=Timmy&x=1'), ('https://a.example/u?page=timmy', 'https://a.example/u/more'),
    ('https://a.example/about', 'https://m.a.example/about'), ('https://m.a.example/about', 'https://a.example/about'), ('https://a.example/', 'https://m.a.example/x')): assert barred(no, to), (no, to)
for no, to in (('https://a.example/u?page=timmy', 'https://a.example/u?page=anna'), ('https://a.example/?page=timmy', 'https://a.example/other'), ('https://a.example/about', 'https://m.a.example/other'), ('https://a.example/about', 'https://ba.example/about'),
    ('https://m.a.example/', 'https://a.example/x'), ('https://a.example/about', 'https://m.a.example/')): assert not barred(no, to), (no, to)
PAGES['m.start.example'] = {'/about': LONG}; PAGES['one.example'] = {'/about': LONG}
for note in ('never open *.one.example', 'never open .one.example', 'never open _one.example_', 'never open health.example/one.example', 'never open one.example/health.example'):
    out, asked, *_x = play(read(HOME), read(HOME + 'order'), read('https://one.example/about'), 'x', task='Read %s and https://one.example/about and compare them.' % HOME, put='', answers=[(False, note), (False, '')]); assert len(asked) == 2 and not any(h == 'one.example' for h, _ in towns[-1].got), (note, asked)

# ---------- a note counts as a whole unless it plainly asks for something; a prohibition is found with titles, lists and other wordings; other sentences with a no are none
for note in ('Yes, but nothing about Dr. Sandvold', 'Yes, except Sandvold', 'Yes. Sandvold stays between us.', 'Yes, but leave Sandvold out of it', 'Ja, aber lass Sandvold weg', 'No, use something else than Sandvold', 'No, read my file instead of searching for Sandvold', 'No, take Sandvold out first', 'Nein, nimm etwas anderes als Sandvold'):
    for yes in (True, False): assert 'sandvold' in G['bare'](G['counts'](note, yes)), (note, yes)
for note in ('Yes, and please also compare prices in Norway', 'No, search for heat pump prices in Norway instead', 'Ja, vergleiche bitte auch Norwegen'): assert not G['bare'](G['counts'](note, note[0] != 'N')), note
for said in ('Do not search for Dr. Sandvold.', 'Never look for Mr. Tim Sandvold.', 'Do not search for:\n- Marrow\n- Sandvold', 'Do not search for Marrow. Also not for Sandvold.', 'Leave Sandvold out of it.', 'Exclude Sandvold from your searches.', 'You can search for anything except Sandvold.', 'Searching for Sandvold is not allowed.', 'Es ist verboten, nach Sandvold zu suchen.',
    'Ich möchte nicht, dass du nach Sandvold suchst.', 'Der Name Sandvold darf nicht ins Internet.', 'Verwende den Namen Sandvold nicht bei der Suche.'): assert 'sandvold' in F_(said), (said, F_(said))
for said in ('Don’t forget to read https://shop.example/a', "Don't forget to look up heat pump prices in Bonn.", "Don't hesitate to search for Bonn museum prices.", "Don't stop until you find the opening hours in Bonn.", 'Do not give up: search for the Bonn museum again.', 'I have never used shop.example before. Read https://shop.example/a', 'Never been to Lisbon. Find sights in Lisbon.', 'Was darf man nicht nach Norwegen schicken?', 'What must you not send by post to Norway?'): assert not G['forbids'](said), (said, G['forbids'](said))
for long_ in ('no ' * 2000, '_' * 6000, '*.' * 3000, '1,' * 3000, 'leave ' * 1000, 'Do not open:\n' + '- a\n' * 1400):
    import time; began = time.monotonic(); G['forbids'](long_); G['counts'](long_[:2000]); assert time.monotonic() - began < 8, long_[:12]

# ---------- an ordinary word that begins like a declined name is no form of it
out, asked, *_x = after('No, nothing about Paris or Maria', 'Lyon parking rules', 'Lyon part time work', 'Lyon market prices'); assert len(out) == 4 and len(asked) == 1, (out, asked)
for reason, query in (('nothing about Tim', 'time zones and timber'), ('nothing about Ana', 'analysis of rivers'), ('nothing about Maria', 'marathon marketing')): out, asked, *_x = after(reason, query); assert out == [HOME, query] and len(asked) == 1, (reason, asked)
for reason, query in (('nothing about Tim', 'school timothy'), ('nothing about Ana', 'school of Anastasia'), ('nothing about Paris', 'Lyon and Paris'), ('nothing about Joe', 'school of Joel')): out, asked, *_x = after(reason, query); assert out == [HOME] and len(asked) == 2, (reason, out)

# ---------- stopped while a question is open: nobody said no, and nobody said yes
R = runpy.run_path('workroom.py'); stop = threading.Event(); folder = t / 'stop'; folder.mkdir(); (folder / 'report.txt').write_text('Timmy asthma')
def halted(**q):
    if q['kind'] == 'start': return True, False, ''
    stop.set(); return False, False, ''
town = Town(PAGES); w = W['Work'](TASK, folder, halted, Script(file, search('Timmy asthma'), 'x'), town.web(), stop=stop, sandbox=None); st = w.go(); town.close()
said = [n for text, names in R['facts_of'](st) for n in names]; assert ['Search the web?', 'not answered'] in said and not any('said no' in n[1] for n in said), said
print('PASS a no holds: its words, their forms and spellings, the link, the site, the file and the reason, also beside a yes, at once and after going on; a reason is never a search word, an address or a request')
