"""Ordinary messages that need the web, a window or earlier findings (turn.py): what is asked of the model, what is refused, and the charger, through the real DENBOX Browser and the real gate.
The model is played by this file. What a real model does is measured by .engineering/tests/turntrials.py."""
import datetime, json, pathlib, runpy, sys, threading, time, types
HERE = next(p for p in pathlib.Path(__file__).resolve().parents if (p / 'turn.py').exists()); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import chattown
T = types.SimpleNamespace(**runpy.run_path(str(HERE / 'turn.py'))); Q, LISTING = chattown.Q, chattown.LISTING

# ---- which messages are looked at more closely at all
for t in ('Explain how search engines work.', 'Translate “buy this now”.', "Translate 'is the shop still open today?' into German", 'Write a poem about the latest train', 'hello', 'What is 17 times 23?', 'Rewrite this: the store is open now', 'What does “currently in stock” mean?', 'How do elevators work?',
          'Erkläre mir, wie Suchmaschinen funktionieren', '```\nif open: close()\n```\nWhat does this code do'): assert T.quick(t) == 'plain', t
for t in ('Is the pharmacy still open?', 'Can I make the last train?', 'Search the web for the latest recall.', 'What does this error mean?', 'Watch this for 15 minutes and tell me if it drops below $80.', "Fill this in but don't send it.", Q, 'Who is the president of France?', 'Wie ist das Wetter heute?'): assert T.quick(t) == 'maybe', t
for t in ("dont go online. how is the weather in paris", "How is the weather in Paris? Don't look it up.", 'Without the internet: will it rain tomorrow in Oakland?', 'is it cold outside'): assert 'I do not know the weather there' in T.unseen(t, 'forbidden'), t   # nobody may look, so no model makes it up
for t in ("Don't go online. Write a poem about the weather in Paris", "Don't go online. What is the latest iPhone?", 'How warm is Rome in July?', 'Translate “how is the weather in Paris”', 'thanks'): assert not T.unseen(t, 'forbidden'), t
D = runpy.run_path('restdesk.py')['wanted']
for t in ('Rename my invoices like the first one', 'do the rest', 'Name the others like this one', 'rename these files the same way', 'Name all my receipts by date please', 'Rename the others like the first'): assert D(t), t
for t in ('How do I rename files on a Mac?', 'Rename my variable like the first one', 'Do the rest of my homework', 'Rename my invoices like the first one and send them to Anna'): assert not D(t), t
for t in ('Use only this PDF. When is it due?', "Don't go online. What is the latest iPhone?", 'Answer without the internet: is it raining?', 'nur diese PDF: was kostet das?'): assert T.quick(t) == 'local', t
for t in ("Don't look it up. What is the latest iPhone?", "Don't google it: who is the mayor now?", 'Do not browse the web. Is the shop open now?', 'Answer offline: what is the latest iPhone?', "Don't access the internet. Latest price?", 'Stay off the internet. Latest price?', 'Keep this on my Mac only. Latest price?', 'From memory only: who is the mayor now?', 'Without looking it up, what is the latest price?'): assert T.quick(t) == 'local' and T.wants(t), t
for t in ('Does Google Maps work offline now?', 'What is the newest offline map app?', 'Look it up online, is the shop open now?'): assert T.quick(t) == 'maybe', t
assert not T.wants("Don't go online. Write a poem about ships.")
# “u check”: the question before it, if that one asked for something current. “do it” only after an answer that could not look
no = 'I can’t check live weather — no real-time access here.'; P_ = [('what up', 'Hey!', '[]'), ('how is the weather in san mateo', no, '[]')]
for t in ('u check', 'look it up', 'Can you check please?', 'google it', 'check it for me', 'go d it now', 'I need u to get it', 'real one', 'why not', 'do it'): assert T.meant(t, P_) == 'how is the weather in san mateo', t
assert T.meant('go do it now', [*P_, ('u check', no, '[]'), ('Why not', 'I can make a fake one.', '[]')]) == 'how is the weather in san mateo'
for t, p in (('do it', [('Shall we write a poem about today?', 'Shall I start?', '[]')]), ('u check', [('Write a poem', 'Roses are red', '[]')]), ('check my spelling', P_), ('why not both of them for the garden', P_), ('look it up', []), ('do it', [("Don't go online. What is the latest iPhone?", no, '[]')])): assert not T.meant(t, p), t
assert T.missed('bitcoin in dollars', 'I can’t look up live prices — no internet access here.') and not T.missed('do you have internet access?', 'No, I don’t have internet access.') and not T.missed('tell me a joke', 'Why did the cat sit there?') and not T.missed("don't go online: bitcoin in dollars", 'I can’t look up live prices.')
for t in ('thanks', 'Ok thanks!', 'cool', 'what up', 'good night', 'Thank you so much'): assert T.quick(t, after=True) == 'plain', t
for t in ('is it cold outside', 'Will it rain in Berlin on Friday?', 'how is the weather in san mateo', 'wie ist das Wetter in Bonn'): assert T.quick(t) == 'maybe', t
assert T.quick('what is the weather usually like in Rome in April?') == 'plain'
assert T.quick('What about the other one?') == 'plain' and T.quick('What about the other one?', after=True) == 'maybe'
# ---- what a worker hands back is taken by the app itself, each kind of it. The app's own function reads what a small program prints
import ast, os, signal, subprocess
g = dict(json=json, time=time, os=os, signal=signal, subprocess=subprocess, traceback=__import__('traceback'), pathlib=pathlib, TURN=vars(T), lastline=[0], stopped=set(), store=types.SimpleNamespace(streamed=lambda t: t), health=types.SimpleNamespace(gone=lambda *a: ''), progress=lambda *a: None, AppHelper=types.SimpleNamespace(callAfter=lambda f, *a: f(*a))); back = []; g['finish'] = lambda p, i, r: back.append(r)
for n in ast.parse((HERE / 'release.py').read_text()).body:
    if isinstance(n, ast.FunctionDef) and n.name in ('run', 'cutshort'): exec(compile(ast.Module([n], []), 'release.py', 'exec'), g)
assert set(T.HANDED) == set(T.KINDS) - {'answer'}
for k in T.HANDED:
    p = subprocess.Popen([sys.executable, '-I', '-c', 'import sys,json;sys.stdin.read();print(json.dumps(dict(handoff=%r)))' % k], stdin=-1, stdout=-1, text=True, start_new_session=True); g['run'](p, 1, [1, 'q', []]); assert back.pop().get('handoff') == k, k
# ---- what was private in the messages before stays private, also when the next message is about something else
assert T.knew(dict(knew=['a window of Mail']), [('q', 'a', [])]) == ['a window of Mail'] and T.knew(None, [('q\n[Attached: a.pdf]', 'a', []), ('q', 'a', [])]) == ['the files of this chat'] and T.knew(None, [('Is it open?', 'Yes', [])]) == []
assert T.knew(None, [('q\n[The agent did this in Mac apps or on the web. x]', 'a', [])]) and not T.knew(dict(facts={}), [('q\n[The agent did this in Mac apps or on the web. x]', 'a', [])])
# ---- one object, strictly
form = dict(anyOf=[T.step('open', 4, refs=dict(T.several(dict(enum=['R1', 'R2']), 2), uniqueItems=True)), T.step('answer', 4)])
assert T.strict('{"kind":"open","revision":4,"refs":["R1"]}', form)['refs'] == ['R1'] and T.strict('```json\n{"kind":"answer","revision":4}\n```', form)
for bad in ('{"kind":"open","revision":4,"refs":["R9"]}', '{"kind":"open","revision":3,"refs":["R1"]}', '{"kind":"open","revision":4,"refs":["R1","R1"]}', '{"kind":"open","kind":"answer","revision":4}', '{"kind":"answer","revision":4} {"kind":"answer","revision":4}', '{"kind":"answer","revision":4,"approved":true}',
            '{"kind":"run","revision":4}', '{"kind":"open","revision":4,"refs":["R1"', 'I will open R1', '{"kind":"answer","revision":true}', '{"kind":"open","revision":4,"refs":[]}', '[]', '', '{"kind":"answer","revision":NaN}', '{"kind":"open","revision":4,"refs":"R1"}'):
    try: T.strict(bad, form); raise SystemExit('taken: ' + bad)
    except T.Bad: pass


class Player:
    """The model of these tests. It proposes what a good one would, and copies its facts from the text it is given."""
    def __init__(self, steps=()): self.steps, self.asked, self.data = list(steps), [], []
    def __call__(self, messages, limit, form, images=()):
        data = json.loads(messages[1]['content']); self.data.append(data); self.asked.append(messages); props = form.get('properties', {})
        if 'needs' in props: return json.dumps(dict(needs='web'))
        if 'things' in props: return json.dumps(dict(things=self.facts(data)))
        if 'clauses' in props: return self.write(data, form)
        rev = form['anyOf'][0]['properties']['revision']['const']; s = self.steps.pop(0) if self.steps else dict(kind='answer')
        return s if isinstance(s, str) else json.dumps(dict(s(data) if callable(s) else s, revision=rev))
    def facts(self, d):
        """A careful reader: the thing, and the lines that matter. One of them is a line that does not exist."""
        lines = {int(k): v for k, v in d['lines'].items()}; name = d['title'].split(' Electronics')[0].split(' Computers')[0]
        at = lambda *w: [dict(line=n, what=k) for x, k in w for n, l in lines.items() if x in l]
        if any('Power' in l or 'Model:' in l for l in lines.values()): return [dict(about='asked', name='Lark 14 R2', lines=at(('over USB-C', 'power'), ('Model:', 'other')) or at(('Lark', 'other')))]
        return [dict(about='offer', name=name, lines=at(('charger', 'power'), ('Total', 'total')) + [dict(line=77, what='price')])] if at(('charger', 'power')) else []
    def write(self, d, form): return json.dumps(dict(clauses=[dict(text='It is ready by %s.' % d['facts'][0]['value'], facts=[d['facts'][0]['ref']])], open=[]))


# ---- “the newest version” is one that is finished: the first line of such a list is often a pre-release, and small models take it
LIST = '''Download Python 3.15.3
- 3.16 pre-release Download 2027-10-06 (planned)
- 3.15 bugfix Download 2026-10-09
Want to help test development versions of Python 3.16? Pre-releases'''
def shown(message, text=LIST):
    got = []
    def tell(messages, limit, form, images=()): got.append(json.loads(messages[1]['content'])); return json.dumps(dict(things=[]))
    t = T.Turn(message, 'web', tell, types.SimpleNamespace(gate=types.SimpleNamespace(stop=threading.Event(), check=lambda: None), knows=lambda *a: None, holds=lambda *a: None), None, None); t.take(text, dict(kind='page', title='Downloads', url='https://python.example/'), 0); return ' '.join(got[0]['lines'].values()), t.st['remarks']
for q in ('What is the newest version of Python right now?', 'latest python version', 'Which version of Python is the newest?', 'the current release of python'):
    l, r = shown(q); assert '3.15.3' in l and '3.15 bugfix' in l and '3.16' not in l and r == ['Versions that are not finished yet, such as pre-releases, were left out.'], (q, l, r)
for q in ('What is the latest pre-release version of Python?', 'Is there a newer beta of the latest version?', 'When does Python 3.16 come out?'): l, r = shown(q); assert '3.16 pre-release' in l and not r, (q, l, r)
assert '0.9 beta' in shown('What is the newest version of Gull?', 'Gull 0.9 beta is out\nThanks to all 12 helpers')[0]   # there is no other one


def refs(*words): return lambda d: dict(kind='open', refs=[r['ref'] for w in words for r in d['can_open'] if w in r['title']])


# ---- a window as text: what a person sees in it, without numbers and kinds; private fields stay out
R = types.SimpleNamespace(**runpy.run_path(str(HERE / 'turnroom.py')))
for line, says in (('## Window: Disk Utility', 'Disk Utility'), ('Error 28: No space left on device', 'Error 28: No space left on device'), ('[3 button "Try Again"]', 'Try Again'), ('[4 button "Erase", switched off]', 'Erase'), ('[5 text field "Name" = "Backup"]', 'Name: Backup'), ('[6 tick box "Encrypt" = on]', 'Encrypt: on'), ('[7 pop-up button "Format" = APFS, switched off]', 'Format: APFS'),
                   ('[8 text field "Password", private: only the owner fills it]', ''), ('[9 scroll area "Log", 0% down]', ''), ('[10 text field "Note" = "first line', 'Note: first line'), ('last line"]', 'last line'), ('[picture: a disk]', '[picture: a disk]')): assert R.words(line) == says, (line, R.words(line))


class Window:
    """The helper, as far as one look at a window needs it."""
    def __init__(self, **v): self.v, self.read, self.closed = v, [], 0
    def ask(self, op, stop, **k): self.read.append((op, k['pid'], k['secrets'])); return self.v
    def close(self): self.closed += 1


OPEN = [dict(name='Disk Utility', bundle='com.apple.DiskUtility', pid=5), dict(name='Notes', bundle='com.apple.Notes', pid=6)]; asked = []
def screen(yes=True, **v): h = Window(**v); return R.Screen(lambda: OPEN, h, lambda **s: (asked.append(s), (yes, False, ''))[1], threading.Event(), 'PRIVATE'), h
s, h = screen(text='## Window: Disk Utility\nError 28: No space left on device\n[8 text field "Password", private: only the owner fills it]\n[3 button "Try Again"]')
assert s.read('com.apple.DiskUtility') == 'Disk Utility\nError 28: No space left on device\nTry Again' and h.read == [('read', 5, 'PRIVATE')] and h.closed == 1 and 'Disk Utility' in asked[-1]['title'], (h.read, asked)
for yes, v, says, looked in ((False, dict(text='x'), 'did not want', 0), (True, dict(noaccess=True), 'does not allow', 1), (True, dict(barred=True), 'no text', 1), (True, dict(text=' '), 'no text', 1), (True, dict(quit=True), 'no text', 1)):
    s, h = screen(yes, **v)
    try: s.read('com.apple.DiskUtility'); raise SystemExit('read: %s' % v)
    except Exception as e: assert type(e).__name__ == 'Refused' and says in str(e) and len(h.read) == h.closed == looked, (e, h.read)
try: s.read('com.apple.Safari'); raise SystemExit('an app that was not offered was read')
except Exception as e: assert 'not open any more' in str(e), e

town, stop = chattown.Town(), threading.Event(); shown = []; at = datetime.datetime(2026, 12, 30, 16, 30)
def turn(text, needs, model, w, **k): return T.Turn(text, needs, model, w.leave, w.pages, k.pop('ask', lambda kind, **s: None), show=lambda **v: shown.append(v), now=lambda: at, **k)
w = town.world(stop)
try:
    model = Player([dict(kind='search', words='Lark 14 R2 charger specifications San Francisco')])
    t = turn(Q, 'web', model, w, seen=[('Lark listing', LISTING, None)]); began = time.monotonic(); st = t.go(); took = time.monotonic() - began; text = T.answer(st)
    assert [q['title'] for q in town.asked] == ['Search the web?'] or all('Search' in q['title'] or 'Open this link' in q['title'] for q in town.asked), town.asked   # it holds text from the person's file, so words from it are shown first
    by = {r['name']: r for r in t.rows()}
    assert by['Market Street']['state'] == by['Pine Street']['state'] == 'fits' and by['Bay Outlet']['state'] == by['Mission Parts']['state'] == 'no', by
    for piece in ('The Lark 14 R2 needs 65 W over USB-C.', 'This fits: **Market Street**, **$84.72 including tax**, ready by **5:20 pm**.', 'Also fits: **Pine Street**, **$87.40 including tax**', 'It gives 45 W, and 65 W is needed', '$93.10 is $3.10 over your limit'): assert piece in text, (piece, text)
    assert '$1.00' not in text and any('spoke to an AI' in r for r in st['remarks']) and not any('AI assistants' in json.dumps(d) for d in model.data), 'a made-up fact or an order from a page was taken'
    assert all(c['facts'] for c in st['clauses']) and all(st['facts'][k]['quote'] and (st['facts'][k]['source'].get('url') or st['facts'][k]['private']) for c in st['clauses'] for k in c['facts'])
    assert any(v['found'] for v in shown if v['phase'] != 'completed'), 'nothing was shown before the end'
    # “this error”: the window in front is read after a yes, and the answer rests on it; after a no it says that it was not read. Nothing goes to the web by itself
    class Reader(Player):
        def facts(self, d): return [dict(about='asked', name='Disk Utility', lines=[dict(line=int(n), what='other') for n, l in d['lines'].items() if 'Error 28' in l])]
        def write(self, d, form): return json.dumps(dict(clauses=[dict(text='The disk is full: no space is left on it.', facts=[f['ref'] for f in d['facts']][:1])], open=[]))
    for yes in (True, False):
        s, h = screen(yes, text='## Window: Disk Utility\nError 28: No space left on device\n[3 button "Try Again"]'); model = Reader()
        t = turn('What does this error mean?', 'window', model, town.world(stop), screen=s); text = T.answer(t.go())
        assert len(h.read) == int(yes) and not town.asked, (h.read, town.asked)
        assert ('disk is full' in text.lower()) == yes and (yes or 'Disk Utility was not read' in text), text
        assert not any('Error 28' in json.dumps(a) for a in town.asked), 'words of a window were sent away'
    # the same at eight in the evening: six is over, which is said first
    late = T.Turn(Q, 'web', Player([dict(kind='search', words='charger')]), town.world(stop).leave, w.pages, lambda kind, **s: None, now=lambda: at.replace(hour=20, minute=0)); text = T.answer(late.go())
    assert text.startswith('It is already **8:00 pm**, so this no longer works by 6:00 pm today.') and 'Market Street' in text, text
    # “What if I already have the cable?”: nothing is asked of the web, only what the cable changes is another answer
    n = len(town.got); kept = json.loads(json.dumps(st)); model2 = Player()
    t2 = turn('What if I already have the cable?', 'earlier', model2, w, kept=kept); st2 = t2.go(); text2 = T.answer(st2)
    assert len(town.got) == n and not model2.data and 'This fits: **Mission Parts**, **$79.10 including tax**' in text2 and 'Also fits: **Market Street**, **$84.72' in text2, text2
    t4 = turn('And if my limit were 95?', 'earlier', Player(), w, kept=json.loads(json.dumps(st))); text4 = T.answer(t4.go()); assert 'Also fits: **Mission Parts**, **$93.10' in text4 and len(town.got) == n, text4
    # ten minutes later the price has moved: seen before it is used again
    for f in st2['facts'].values(): f['at'] -= 700
    town.prices['market'] = '$92.35'; t3 = turn('So which one should I take?', 'earlier', Player(), w, kept=json.loads(json.dumps(st))|dict(facts=json.loads(json.dumps(st2['facts'])))); st3 = t3.go(); text3 = T.answer(st3)
    assert text3.startswith('Market Street went up by $7.63. That puts it $2.35 over your limit.') and 'This fits: **Pine Street**, **$87.40' in text3 and not town.sent, text3
    # no connection: it says so, waits, and goes on by itself. Then: the person does not want to wait
    line = [False]; said = []
    def ask(kind, **s):
        said.append((kind, s.get('title')))
        if kind == 'offline': assert s['wait']() is False; threading.Timer(.3, lambda: line.__setitem__(0, True)).start()
    f = turn('Is the Lark 14 R2 still made?', 'web', Player([dict(kind='search', words='Lark 14 R2 charger')]), town.world(stop), line=lambda: line[0], ask=ask); got = f.go()
    assert [k for k, _ in said] == ['offline'] and 'There is no internet connection. Connect this' in said[0][1] and got['facts'], said
    f = turn('Is the pharmacy still open today?', 'web', Player([dict(kind='search', words='pharmacy opening hours')]), town.world(stop), line=lambda: False, ask=lambda kind, **s: 'Answer without the internet'); got = f.go(); text = T.answer(got)
    assert got['state'] == 'partly' and 'there is no internet connection' in text and 'could not find this out' in text and not any(x in text for x in ('Error', 'errno', 'nodename', 'Traceback')), text
    f = turn('What is the newest Lark?', 'web', Player([dict(kind='search', words='Lark')]), town.world(stop), grounded=lambda: True, ask=lambda kind, **s: said.append(s['title']) or 'Answer without the internet'); assert 'flight mode is on' in T.answer(f.go()) and said[-1].startswith('Flight mode is on')
    # a shop that does not answer costs only itself; a step that makes no sense ends in an answer, not in a loop
    town.down.add('pine'); f = turn(Q, 'web', Player([dict(kind='search', words='charger'), dict(kind='search', words='charger'), dict(kind='search', words='charger'), '{"kind":"buy"}', '{"kind":"buy"}']), town.world(stop)); got = f.go()
    assert 'Market Street' in T.answer(got) and 'Pine Street' not in T.answer(got) and 'could not be read: ' in T.answer(got), T.answer(got); town.down.clear()
    bad = Exception('The browser window could not be started.'); assert T.plainly(bad) == 'DENBOX’s own browser could not be started' and 'errno' not in T.plainly(OSError(61, 'errno 61'))
    # a sentence of the model with a figure from nowhere, or one that claims to have done something, is not used
    class Liar(Player):
        def write(self, d, form): return json.dumps(dict(clauses=[dict(text='It costs $12.', facts=[d['facts'][0]['ref']]), dict(text='I have booked it for you.', facts=[]), dict(text='The Lark 14 R2 needs 65 W.', facts=[d['facts'][0]['ref']])], open=[]))
    f = turn('What does the newest Lark 14 R2 need?', 'web', Liar([dict(kind='search', words='Lark 14 R2')]), town.world(stop)); f.facts.now = f.facts.now; text = ' '.join(c['text'] for c in f.go()['clauses'])
    assert '$12' not in text and 'booked' not in text and '65 W' in text, text
    # nothing may leave the computer
    n = len(town.got); f = turn("Don't go online. Is the shop open now?", 'web', Player([dict(kind='search', words='shop open')]), town.world(stop), local=True); got = f.go(); assert len(town.got) == n and got['state'] == 'partly'
    # words from a file of the person are still asked about in the next messages, and a link is judged by its name there as well
    x = town.world(stop); x.leave.covered = frozenset(('search', 'read')); n = len(town.asked); f = turn('Are there others who can help with that?', 'further', Player([dict(kind='search', words='Anna Berg invoice Halden')]), x, kept=dict(json.loads(json.dumps(st)), knew=['the files you sent'])); f.go(); assert len(town.asked) > n and 'Anna Berg' in str(town.asked[n:]), town.asked[n:]
    x = town.world(stop); f = turn('And what else?', 'further', Player(), x, kept=dict(refs=dict(R1=dict(url='https://a.example/', title='A', about='', read=True), L1=dict(url='https://a.example/unsubscribe/1', title='Specifications', about='', read=False)))); assert x.leave.addresses['https://a.example/unsubscribe/1'] == 'page' and x.leave.addresses['https://a.example/'] == 'result' and x.leave.doubt('https://a.example/unsubscribe/1')
    x = town.world(stop); f = turn('And now?', 'web', Player(), x, knew=['the files of this chat']); assert x.leave.private == ['the files of this chat'] and f.go()['knew'] == ['the files of this chat']
    # a connection that comes back for one moment only: it is said again, and nobody waits without a word
    states, told_ = iter([False, True, False, True, True, True, True, True]), []; f = turn('Is the Lark 14 R2 still made?', 'web', Player(), town.world(stop), line=lambda: next(states, True), ask=lambda kind, **s: told_.append(kind) or (s['wait']() if kind == 'offline' else None), sleep=lambda s: None); assert f.online('look') and told_ == ['offline', 'offline'], told_
    # connected, but nothing answers: a network that wants a sign-in first
    x = town.world(stop); f = turn('Is the pharmacy open now?', 'web', Player([dict(kind='search', words='pharmacy hours')]), x, ask=lambda kind, **s: 'yes'); refuse = type('Refused', (Exception,), {}); x.pages.search = lambda t: (_ for _ in ()).throw(refuse('The search did not answer.')); text = T.answer(f.go()); assert 'first want a sign-in' in text and 'Preferences' not in text, text
    # the weather comes from one service, in the words of the program: which town, which day, the next message, a place that nobody knows, no answer, no
    SKY = T.SKY; day = [str(datetime.date(2026, 12, 30) + datetime.timedelta(k)) for k in range(9)]
    def service(url):
        got.append(url)
        if 'geocoding' in url: return dict(results=[dict(name=n, admin1='California', country='United States', country_code='US', timezone='America/Los_Angeles', population=9999, latitude=1., longitude=2.) for n in ('San Mateo', 'Oakland') if n.casefold().replace(' ', '+') in url.casefold()])
        return dict(current=dict(time='2026-12-30T21:45', temperature_2m=50.2, apparent_temperature=45.4, relative_humidity_2m=77, weather_code=3, wind_speed_10m=7.3, wind_gusts_10m=8), daily=dict(time=day, weather_code=[63] * 9, temperature_2m_max=[58] * 9, temperature_2m_min=[49] * 9, precipitation_probability_max=[90] * 9))
    def sky(text, needs='web', get=service, **k):
        said.clear(); got.clear(); f = turn(text, needs, Player(), k.pop('world', None) or town.world(stop), ask=k.pop('ask', lambda kind, **s: said.append((kind, s)) or 'yes'), **k); f.sky = SKY['Sky'](get, lambda: ('US', 'America/Los_Angeles')); f.leave.covered = frozenset(); return f, f.go()
    got = []; f, a = sky('how is the weather in san mateo'); assert T.answer(a).startswith('**San Mateo, California, United States**: **50 °F** and overcast at 9:45 pm there.') and a['state'] == 'done' and [k for k, _ in said] == ['web'] and said[0][1]['sent'] == 'san mateo' and 'Open-Meteo' in said[0][1]['note'] and 'browser' not in said[0][1]['note'], (a, said)
    assert all(c['facts'] and a['facts'][c['facts'][0]]['source']['title'] == 'Weather data by Open-Meteo.com' for c in a['clauses']) and not f.leave.gate.stop.is_set()
    f, b = sky('and tomorrow?', 'earlier', kept=json.loads(json.dumps(a))); assert T.answer(b) == '**San Mateo, California, United States**, tomorrow: rain, 49 to 58 °F, 90% chance of rain or snow.', T.answer(b)
    f, b = sky('what about Oakland', 'further', kept=json.loads(json.dumps(b))); assert T.answer(b).startswith('**Oakland, California') and got[0].count('Oakland'), T.answer(b)
    f, b = sky('weather', ask=lambda kind, **s: said.append(kind) or ('San Mateo' if kind == 'question' else 'yes')); assert said == ['question', 'web'] and T.answer(b).startswith('**San Mateo'), (said, b)
    f, b = sky('weather', past=['Owner: is it raining in Oakland', 'Answer: I cannot look.']); assert T.answer(b).startswith('**Oakland'), b
    f, b = sky('weather in Atlantis'); assert 'knows no place called “Atlantis”' in T.answer(b) and b['state'] == 'partly' and len([g for g in got if 'forecast' in g]) == 0, b
    f, b = sky('weather in Oakland', get=lambda url: {}); assert 'Oakland' in T.answer(b) and '°' not in T.answer(b), b
    f, b = sky('weather in Oakland', get=lambda url: dict(service(url), current={}) if 'forecast' in url else service(url)); assert 'could not look up the weather in Oakland. Try again' in T.answer(b) and '°' not in T.answer(b), b
    f, b = sky('weather in Oakland', ask=lambda kind, **s: None); assert not got and 'as you wished' in T.answer(b) and '°' not in T.answer(b), b
    f, b = sky('weather in Oakland', line=lambda: False, ask=lambda kind, **s: said.append(s['title']) or ('yes' if kind == 'web' else 'Answer without the internet')); assert not got and 'There is no internet connection' in said[-1] and '°' not in T.answer(b), (said, b)
    f, b = sky("Don't go online. Weather in Oakland?", local=True); assert not got and '°' not in T.answer(b), b
    # Stop in the middle: nothing more is opened
    halt = threading.Event(); x = town.world(halt); f = turn(Q, 'web', Player([lambda d: halt.set() or dict(kind='search', words='charger')]), x); n = len(town.got)
    try: f.go(); raise SystemExit('it went on after Stop')
    except Exception as e: assert type(e).__name__ == 'Refused', e
    assert len(town.got) == n; x.pages.close()
finally:
    w.pages.close(); town.close()
# the app ends in the middle: what the message says after the next start
import os, sqlite3, tempfile
with tempfile.TemporaryDirectory() as t:
    was = os.getcwd(); os.chdir(t); space, agents, gate = (runpy.run_path(str(HERE / n)) for n in ('devspace.py', 'agent.py', 'gate.py')); db = sqlite3.connect('a.db'); jr = gate['Journal'](); make = lambda: agents['Agent'](db, space['Dev'](db, lambda v: None, lambda p: None), lambda v: None, space['Problem'], far={}, gate=gate['Gate'], journal=jr); make()
    step = lambda run, n, risk, title, over=None: (jr.write(run, what='intent', key='%d-%d' % (run, n), op='click', title=title, where='h', risk=risk, engine='', seen=''), over and jr.write(run, what='result', key='%d-%d' % (run, n), state=over, evidence='', took=.1))
    ids = [db.execute("insert into agent_runs(folder,task,mode,state,started) values('Chat','x','Chat','running',1)").lastrowid for _ in range(5)]; db.commit()
    step(ids[1], 1, 'type', 'Fill in “Name” on h', 'verified'); step(ids[2], 1, 'grave', 'Send “Book” on h'); step(ids[3], 1, 'grave', 'Send “Book” on h', 'verified'); step(ids[4], 1, 'grave', 'Send “Book” on h', 'canceled')
    a = make(); told = [a.one(i)['answer'] for i in ids]; assert all(s.startswith('DENBOX AI closed before this message was answered.') for s in told), told
    for s, want in zip(told, ('Nothing was sent. Send the message again', 'can have seen what was filled in', 'I couldn’t confirm whether this worked: Send “Book” on h. I won’t do it again.', 'I couldn’t confirm', 'Nothing was sent')): assert want in s, s
    os.chdir(was)
print('TURN PASS: which messages, strict steps, the charger in the real browser (%.1f s), changes, no connection, Stop' % took)
