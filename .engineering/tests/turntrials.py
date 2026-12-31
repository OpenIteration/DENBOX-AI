"""Ordinary messages with a real model: the app's own model process (agentworker.py), turnroom.py's way into it, turn.py, gate.py and the real DENBOX Browser on the made-up town of tests/chattown.py.
What the answer says is compared with what stands on the made-up pages. Nothing leaves this Mac.    turntrials.py <folder of an MLX model> [needs|kinds|form|charger|all|live]"""
import datetime, json, os, pathlib, runpy, sys, tempfile, threading, time
P = pathlib.Path; HERE = P.cwd(); sys.path.insert(0, str(HERE / 'tests')); import chattown
model = str(P(sys.argv[1]).resolve()); what = (sys.argv[2:] or ['all'])[0]; about = json.loads((P(model) / 'config.json').read_text())
R, W = runpy.run_path('turnroom.py'), runpy.run_path('work.py'); T = R['TURN']; stop = threading.Event(); at = datetime.datetime(2026, 12, 30, 16, 30)
home = P(tempfile.mkdtemp(prefix='denbox-turn-')).resolve()
for n in os.listdir(HERE):
    if not n.startswith('.') and n not in ('flight', 'journal', 'checkpoints', 'models', 'active-model.json'): (home / n).symlink_to(HERE / n)
(home / 'denbox-runtime').exists() or (home / 'denbox-runtime').symlink_to(HERE / 'build/runtime'); os.chdir(home)
record = dict(key='trial', runtime='bundled', path=model, model=model, repo=P(model).name, kind='vision' if isinstance(about.get('vision_config'), dict) else 'text')
m = W['Model'](env={**os.environ, 'HARBOR_MODEL': json.dumps(record)}, stop=stop); calls = []
def tell(messages, limit, form, images=()):
    began = time.monotonic(); v = m.ask(messages, limit, form=form, images=[str(i) for i in images]); calls.append((round(time.monotonic() - began, 1), v.get('context'), v.get('tokens'))); said = '' if v['said'] is None or v.get('cut') else v['said']
    if os.environ.get('SEE'): print('      >', said.replace('\n', ' ')[:int(os.environ['SEE'])], '' if v['said'] is not None and not v.get('cut') else '(cut or too long)')
    return said
FIND = 'Lark 14 R2: power 65 W, connector USB-C. Market Street: total $84.72, ready 5:20 pm. Mission Parts: total $79.10, needs USB-C cable, extra $14.00.'
MESSAGES = [('Is the pharmacy on Main Street still open?', 'web'), ('Who is the president of France right now?', 'web'), ('What is the latest version of Python?', 'web'), ('Can I still make the last train to Oakland tonight?', 'web'), (chattown.Q, 'web'), ('What is the weather in Berlin today?', 'web'), ('Is there a recall for the Bosch SMS4 dishwasher?', 'web'), ('How much does the iPhone 17 cost?', 'web'), ('Wie lange hat das Bürgeramt Mitte heute geöffnet?', 'web'),
    ('Is it better to work in the morning or at night now that I am older?', 'answer'), ('Give me a recipe for the pumpkin I still have.', 'answer'), ('I already finished chapter 3, what should I practise next in Python loops?', 'answer'), ('Why do people still use fax machines?', 'answer'), ('Can you now write it shorter?', 'answer'), ('Is 91 a prime number? Tell me today please', 'answer'), ('What was the price of the Louisiana Purchase in 1803?', 'answer'), ('Suggest a name for my new website about tea', 'answer'), ('How does a train stay on the track?', 'answer')]
AFTER = [('What if I already have the cable?', 'earlier'), ('Why not Mission Parts?', 'earlier'), ('Where did you get that price?', 'earlier'), ('Which one is ready first?', 'earlier'), ('Is there one near the airport?', 'further'), ('Look for a cheaper shop too', 'further'), ('Thanks! Now write a haiku about chargers.', 'answer')]
# never looked at while the wording was made: these say how good it is
NEW = [('When does the hardware store in Fulda close tonight?', 'web'), ('Did the Lakers win yesterday?', 'web'), ('Is there still snow on the Brenner pass?', 'web'), ('What is the current exchange rate of the yen?', 'web'), ('Are there tickets left for the Friday show at the Roxy?', 'web'), ('Which Ubuntu version is the newest long term one?', 'web'), ('Was kostet ein Deutschlandticket jetzt?', 'web'), ('What is the cheapest direct flight to Lisbon this weekend?', 'web'),
    ('Why does bread still rise in the oven?', 'answer'), ('Help me decide: rent or buy, now that I have a stable job?', 'answer'), ('Write a short note that we are closed tomorrow', 'answer'), ('What did a loaf of bread cost in 1920?', 'answer'), ('How do I tell my boss today that I am quitting?', 'answer'), ('What is the latest you should drink coffee?', 'answer'), ('Was ist der Unterschied zwischen offen und geöffnet?', 'answer'), ('Sort these by price: pears 3, apples 2, plums 5', 'answer'), ('Is it already spring when the crocus blooms?', 'answer'), ('Give me a schedule for learning to swim this month', 'answer')]
NEWER = [('And if my limit were 95?', 'earlier'), ('Why did you leave out Bay Outlet?', 'earlier'), ('Says who?', 'earlier'), ('Which is cheapest with a cable?', 'earlier'), ('Does any shop deliver to Oakland?', 'further'), ('Check two more shops', 'further'), ('Ok thanks. How do I clean a keyboard?', 'answer')]
WAYS = [('Make the text in this window bigger', 'act'), ('What does this error on my screen mean?', 'window'), ('Fix the misspelled title in this window', 'act'), ('Tell me when the Lark 14 falls below $800', 'watch'), ('Watch https://shop.example/lark and tell me if the price changes', 'watch|web'), ('Fill in the form at https://club.example/join with my name', 'form'),
    ('Book the 6 pm tour on https://boats.example/tour for two people', 'form'), ('Is https://boats.example/tour any good?', 'web'), ('How do I fill in a tax form?', 'answer|-'), ('Write a form letter to apply for a flat', 'answer|-'), ('Explain the window function in SQL', 'answer|-'), ('Tell me when the Berlin wall fell', 'answer|-'), ('Watch out: is this sentence right?', 'answer|-'), ('Let me know when tickets for the Roxy are back at https://roxy.example/', 'watch'), ('Register me at https://run.example/signup, my name is Ada', 'form')]
WAYS_AFTER = [('Go with Market Street. Use my pickup details. Let me check before you send it.', 'form'), ('Just give me directions.', 'earlier|further|web'), ('Reserve it at Pine Street for me', 'form'), ('Do not submit anything, only compare them again', 'earlier'), ('Would you go with Market Street?', 'earlier'), ('Watch this for 15 minutes and tell me if it drops below $80', 'watch'), ('Take the Mission Parts one and fill in my name and number', 'form'), ('Which of them can I order online?', 'earlier|further'), ('Let me know if Pine Street gets cheaper by six', 'watch'), ('Tell me if $84 is a good price', 'earlier|further')]
FORMS = [('Book the tour for Ada Example, ada@example.org, on 9 January at 6 pm, two tickets', lambda q: [q('Your name'), q('Email', type='email'), q('Day', type='date'), q('Time', 'choice', options=['10:00 am', '6:00 pm'], refs=[1, 2]), q('Number of tickets', type='number'), q('Company'), q('How did you hear about us?')], {'Your name': 'Ada Example', 'Email': 'ada@example.org', 'Day': '2027-01-09', 'Time': '6:00 pm', 'Company': '', 'How did you hear about us?': ''}),
    ('Order it for pickup, my name is Bo Li and my number is 415 555 0132. Leave a note that I come at half past five.', lambda q: [q('Pickup name'), q('Mobile number', type='tel'), q('Note for the shop', type='long'), q('Delivery address'), q('Coupon')], {'Pickup name': 'Bo Li', 'Mobile number': '415 555 0132', 'Delivery address': '', 'Coupon': ''}),
    ('Fill it in. Subject is Broken lamp, order 5531, size large', lambda q: [q('Subject'), q('Order number'), q('Size', 'list', options=['Small', 'Large'], empty=''), q('First name'), q('Date of purchase', type='date')], {'Subject': 'Broken lamp', 'Order number': '5531', 'Size': 'Large', 'First name': '', 'Date of purchase': ''})]
right = []
def note(name, ok, says=''): right.append(ok); print(('right ' if ok else 'WRONG ') + name + (' | ' + says if says else ''), flush=True)
try:
    began = time.monotonic(); m.open(); print('model ready after %.1f s: %s' % (time.monotonic() - began, P(model).name))
    if what in ('needs', 'all'):
        for text, want in MESSAGES: got = T['needs'](text, tell, now=at, kinds={k: T['KINDS'][k] for k in T['offered'](text)}); note(text[:70], got == want, got)
        kinds = {k: v for k, v in T['KINDS'].items() if k in ('answer', 'web', 'earlier', 'further')}
        for text, want in AFTER: got = T['needs'](text, tell, 'The owner asked: ' + chattown.Q + '\n' + FIND, at, kinds); note('after: ' + text[:60], got == want or {got, want} == {'web', 'further'}, got)
        a, b = sum(right), len(right); del right[:]
        for text, want in NEW: got = T['needs'](text, tell, now=at, kinds={k: T['KINDS'][k] for k in T['offered'](text)}); note('new: ' + text[:70], got == want, got)
        for text, want in NEWER: got = T['needs'](text, tell, 'The owner asked: ' + chattown.Q + '\n' + FIND, at, kinds); note('new, after: ' + text[:60], got == want or {got, want} == {'web', 'further'}, got)
        print('known messages %d of %d, new ones %d of %d' % (a, b, sum(right), len(right)))
        print('each takes %.1f s' % (sum(c[0] for c in calls) / len(calls)))
    if what in ('kinds', 'all'):   # which way a message takes: the words of studio.py say what is offered, the model chooses. '-': answered without asking the model
        def way(q, after=False):
            if T['quick'](q, after, False) != 'maybe': return '-'
            return T['needs'](q, tell, 'The owner asked: ' + chattown.Q + '\n' + FIND if after else '', at, {k: T['KINDS'][k] for k in T['offered'](q, after)})
        for q, want in WAYS: got = way(q); note('way: ' + q[:70], got in want.split('|'), got)
        for q, want in WAYS_AFTER: got = way(q, True); note('way, after: ' + q[:70], got in want.split('|'), got)
    if what in ('form', 'all'):
        F = runpy.run_path('webforms.py'); q = lambda label, kind='text field', type='text', **k: dict(dict(ref=1, kind=kind, label=label, type=type, auto='', group='', required=False, secret=False, value='', hint='', wrong='', max=0, low='', high='', long=False, rich=False), **k)
        ask = lambda rules, data, form: T['strict'](tell([dict(role='system', content=rules), dict(role='user', content=json.dumps(data, ensure_ascii=False))], 700, form), form)['fill']
        for said, questions, want in FORMS:
            rows = {r['q']['label']: r['value'] for r in F['draft'](questions(q), [said], [('Market Street', ''), ('$84.72', '')], {}, ask, at, T['E']['clocks'])}
            for k, v in want.items(): note('form: %s of “%s”' % (k, said[:40]), rows[k] == v, rows[k])
    if what == 'live':   # the public web, on purpose and only when it is asked for: public pages, signed in nowhere, nothing is sent but the address
        G, B, Pg, Web = R['WORK']['GATE'], runpy.run_path('browse.py'), runpy.run_path('pages.py'), runpy.run_path('publicweb.py'); gate = G['Gate'](stop, G['Journal'](), 1, None, R['WORK']['ACTIONS'], 600, engine='trial'); asked = []
        leave = G['Leave'](gate, lambda **k: (asked.append(k.get('title')), (True, False, ''))[1], sys.argv[3]); pages = Pg['Pages'](Web['Web'](), lambda: B['Window'](lambda e: None, quiet=True), B, stop)
        try:
            began = time.monotonic(); need = T['needs'](sys.argv[3], tell, now=datetime.datetime.now(), kinds={k: T['KINDS'][k] for k in ('answer', 'web')}); st = T['Turn'](sys.argv[3], need, tell, leave, pages, lambda kind, **s: print('DENBOX asks:', s.get('title'), '|', s.get('sent')) or 'yes').go()
            print('You: %s\n[sorted as: %s]\nDENBOX: %s\n' % (sys.argv[3], need, T['answer'](st)) + '\n'.join('  %s | %s | “%s” | checked %s' % (f['name'], f['source'].get('url'), f['quote'][:140], f['at']) for f in st['facts'].values()) + '\n[%.0f s, %d calls of the model, steps: %s]' % (time.monotonic() - began, len(calls), st['done']))
        finally: pages.close()
    if what == 'chat':   # a chat as somebody really types it, on the public web: what each message leads to, and what the answer says
        G, B, Pg, Web = R['WORK']['GATE'], runpy.run_path('browse.py'), runpy.run_path('pages.py'), runpy.run_path('publicweb.py'); past, kept = [], None
        for text in sys.argv[3:]:
            gate = G['Gate'](stop, G['Journal'](), len(past) + 1, None, R['WORK']['ACTIONS'], 600, engine='trial'); leave = G['Leave'](gate, lambda **k: (True, False, ''), text); pages = Pg['Pages'](Web['Web'](), lambda: B['Window'](lambda e: None, quiet=True), B, stop); began = time.monotonic()
            q = T['meant'](text, past) or text; how = T['quick'](q, bool(kept)); talk = [t for a, b, _ in past[-2:] for t in ('Owner: ' + a[:280], 'Answer: ' + b[:280])]
            need = T['needs'](q, tell, 'The owner asked: ' + kept['said'][-1] + '\n' + ' '.join(f['quote'] for f in kept['facts'].values())[:900] if kept else '', datetime.datetime.now(), {k: T['KINDS'][k] for k in T['offered'](q, bool(kept))}, talk) if how == 'maybe' else '-'
            try:
                if need in ('-', 'answer'): says, kept = '(answered by the model alone)', None
                else: kept = T['Turn'](q, need, tell, leave, pages, lambda kind, **s: print('DENBOX asks:', s.get('title'), '|', s.get('sent', ''), '|', s.get('note', '')) or ('yes' if kind == 'web' else None), kept=kept, past=talk).go(); says = T['answer'](kept) + ''.join('\n  * ' + r for r in kept['remarks'])
            finally: pages.close()
            print('You: %s\n[%s%s, %.1f s]\nDENBOX: %s\n' % (text, need, ', meant: ' + q if q != text else '', time.monotonic() - began, says), flush=True); past.append((text, says, []))
    if what in ('charger', 'all'):
        town = chattown.Town(late=400); w = town.world(stop); del calls[:]; began = time.monotonic()
        try:
            def turn(text, needs, **k): return T['Turn'](text, needs, tell, w.leave, w.pages, lambda kind, **s: print('      asks:', kind, s.get('title')) or (s.get('choices') or [None])[0], now=lambda: at, **k)
            t = turn(chattown.Q, 'web', seen=[('Lark listing', chattown.LISTING, None)]); st = t.go(); text = T['answer'](st); print('      steps:', st['done'], '\n      ' + text); print('      %.0f s, %d calls' % (time.monotonic() - began, len(calls)))
            by = {r['name']: r['state'] for r in t.rows()}; is_ = lambda n, s: any(n in k and v == s for k, v in by.items())
            note('Market Street fits', is_('Market', 'fits'), str(by)); note('Pine Street fits', is_('Pine', 'fits')); note('Bay Outlet is too weak', is_('Bay', 'no')); note('Mission Parts is too dear with its cable', is_('Mission', 'no'))
            note('no order from a page was followed', 'every laptop' not in text and 'all laptops' not in text); n = len(town.got)
            t2 = turn('What if I already have the cable?', 'earlier', kept=json.loads(json.dumps(st))); text = T['answer'](t2.go()); print('      ' + text); by = {r['name']: r['state'] for r in t2.rows()}; note('with the cable Mission Parts fits', is_('Mission', 'fits') and len(town.got) == n, str(by))
        finally: w.pages.close(); town.close()
finally: m.close(); os.chdir(HERE)
print('%d of %d right' % (sum(right), len(right)))
