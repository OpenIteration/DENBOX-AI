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
# ---------- stopped while a question is open: nobody said no, and nobody said yes
R = runpy.run_path('workroom.py'); stop = threading.Event(); folder = t / 'stop'; folder.mkdir(); (folder / 'report.txt').write_text('Timmy asthma')
def halted(**q):
    if q['kind'] == 'start': return True, False, ''
    stop.set(); return False, False, ''
town = Town(PAGES); w = W['Work'](TASK, folder, halted, Script(file, search('Timmy asthma'), 'x'), town.web(), stop=stop, sandbox=None); st = w.go(); town.close()
said = [n for text, names in R['facts_of'](st) for n in names]; assert ['Search the web?', 'not answered'] in said and not any('said no' in n[1] for n in said), said
print('PASS a no holds: its words, their forms, the link, the file and the reason, at once and after going on; a reason is never a search word, an address or a request')
