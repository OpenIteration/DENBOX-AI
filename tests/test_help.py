"""Help: every label in an article exists in the app, every claim has a source, search works without anything else, and what DENBOX
sees leads to the right article. No model, no network, no window."""
import copy, json, pathlib, re, runpy, subprocess, tempfile, time
read = lambda p: pathlib.Path(p).read_text()
HELP = json.loads(read('help.json')); ARTICLES = {a['id']: a for a in HELP['articles']}; G = runpy.run_path('guide.py')

# The texts belong to the version in development, and are well formed.
assert HELP['version'] == re.search(r'^## (\d+\.\d+\.\d+)', read('docs/CHANGELOG.md'), re.M)[1], 'help.json is for another version than docs/CHANGELOG.md: read the articles again, then change its version'
assert len(ARTICLES) == len(HELP['articles']) and {a['topic'] for a in ARTICLES.values()} == set(HELP['topics'])
for a in ARTICLES.values():
    assert set(a) <= {'id', 'topic', 'title', 'words', 'text', 'steps', 'after', 'facts', 'see'} and a['text'] and a['steps'], a['id']
    assert a['see'] and set(a['see']) <= set(ARTICLES) - {a['id']}, (a['id'], 'see')

# 1. Labels. A page of Preferences is drawn by these files; the pages in studio.html are looked at one by one.
FILES = {'Model': ['hub.js', 'servers.js'], 'Performance': ['health.js'], 'Local API': ['serving.js'], 'Setup': ['health.js'], 'Diagnostics': ['health.js'], 'Voice': ['voice.js'], 'Knowledge': ['knowledge.js'],
         'Tools': ['tools.js'], 'Plugins': ['tools.js'], 'Skills': ['tools.js'], 'Computer use': ['tools.js']}
code = lambda s: re.sub(r'^\s*//.*$', '', s, flags=re.M)
page = code(read('studio.html')); listed = re.findall(r"\['([^']+)','[^']+'\]", page[page.index("for(let [n,i] of [['General'"):].split('){')[0])
def source(name):
    if name in FILES: return '\n'.join(code(read(f)) for f in FILES[name])
    own = page[page.index('PAGES={General'):page.index('const SETTINGS_INDEX')]; m = re.search(r'(?:^|[{,])%s\(\)\{(.*?)(?=^\w+\(\)\{|,\w+\(\)\{el\(pane|\Z)' % re.escape(name), own, re.S | re.M)
    assert m, 'Preferences has no page ' + name; return m[1] + (code(read('flight.js')) + code(read('safe.js')) if name == 'Privacy' else '')
everything = '\n'.join(code(read(f)) for f in ['studio.html', 'studio.py', *(p.name for p in pathlib.Path('.').glob('*.js') if p.name != 'help.js')])
there = lambda label, text: any(q % label in text for q in ("'%s'", '"%s"', '`%s`', '>%s<', "'%s '"))
MAC = ('System Settings', 'Finder', 'Get Info', 'Ollama', 'LM Studio', 'DENBOX', 'PerfLimiter', 'Accessibility', 'Help')   # names of macOS and of other programs, not of a control here
def label_faults(articles):
    bad = []
    for a in articles:
        for t in [*a['text'], *(s['text'] for s in a['steps']), a.get('after', '')]:
            bad += [(a['id'], l) for l in re.findall(r'\[\[(.*?)\]\]', t) if not there(l, everything)]
            bad += [(a['id'], 'not marked: ' + l) for l in re.findall(r'(?:[Cc]hoose|[Pp]ress|[Cc]lick|[Oo]pen|[Ss]witch on|[Ss]elect) ((?:[“"\'])?[A-Z][\w ]*)', t) if not l.startswith(MAC)]
            assert t.count('[[') == t.count(']]') and '“' not in t, (a['id'], t)
        for s in a['steps']:
            assert set(s) in ({'text'}, {'text', 'page', 'label'}), (a['id'], s)
            if 'page' in s: bad += [] if s['page'] in listed and there(s['label'], source(s['page'])) else [(a['id'], s['page'] + ' has no ' + s['label'])]
    return bad
assert not label_faults(HELP['articles']), label_faults(HELP['articles'])
# The check itself: a renamed button, a label on the wrong page, an unmarked label and an unknown page are found.
for change in (lambda a: a['steps'][1].update(text='Choose [[Get it now]].'), lambda a: a['steps'][3].update(label='Recommended'), lambda a: a['steps'][3].update(page='General'),
               lambda a: a['steps'][1].update(text='Choose Download and set up.'), lambda a: a['steps'][3].update(page='Models')):
    broken = copy.deepcopy(ARTICLES['no-model']); change(broken); assert label_faults([broken])
real, everything = everything, everything.replace("'Restart AI Engine'", "'Restart the engine'"); assert ('engine-failing', 'Restart AI Engine') in label_faults(HELP['articles']); everything = real

# 2. Claims. A sentence with a number, or that says tested, supported and the like, names the file and the words it rests on.
CLAIM = re.compile(r'\d|\b(un)?(tested|supported|supports?|compatible|guarantee\w*|verified|certified|promise\w*|always|works with|recommends?)\b', re.I)
def claim_faults(articles):
    bad = []
    for a in articles:
        plain = [re.sub(r'\[\[|\]\]', '', t) for t in [*a['text'], *(s['text'] for s in a['steps']), a.get('after', '')]]
        for f in a.get('facts', []):
            assert f['file'] in ('tested.json',) or f['file'].startswith('docs/'), f
            if f['quote'] not in read(f['file']): bad.append((a['id'], f['file'] + ' does not say: ' + f['quote']))
            if not any(f['says'] in t for t in plain): bad.append((a['id'], 'fact for a sentence that is not there: ' + f['says']))
        for t in plain:
            for s in re.split(r'(?<=[.:;])\s+(?=[A-Z])', t):
                if CLAIM.search(s) and not any(s in f['says'] or f['says'] in s for f in a.get('facts', [])): bad.append((a['id'], 'no source: ' + s))
    return bad
assert not claim_faults(HELP['articles']), claim_faults(HELP['articles'])
broken = copy.deepcopy(ARTICLES['no-model']); broken['text'].append('DENBOX is tested on every Mac.'); assert claim_faults([broken])
broken = copy.deepcopy(ARTICLES['this-mac']); broken['facts'][0]['quote'] = 'Any Mac'; assert claim_faults([broken])
macs = {r['mac'].rsplit(',', 1)[0] for r in json.loads(read('tested.json'))['rows']}; assert macs == {'Apple M4 Max, 48 GB'}, ('the article this-mac names one Mac', macs)
# Help leaves a place for a character and does not name one: the texts are true without him, and his name has one place (tests/test_name.py).
assert runpy.run_path('characters.py')['NAME'] not in re.sub('DENBOX', '', read('help.json') + read('help.js') + read('guide.py')) and 'helpPresenter' in read('help.js')

# 3. The page: the articles are inside it, and what draws them neither asks a model nor changes anything.
js = read('help.js'); assert re.findall(r"healthAsk\('(\w+)'", js) == ['help'] and not re.search(r"\bpost\((?!'copy',)|hubAsk|fetch\(|XMLHttp|innerHTML|\.click\(\)(?!;else)", js)
assert not re.search(r'subprocess|urllib|write_|unlink|rmtree|\.setting\(|os\.(remove|replace)', read('guide.py'))

# 4. Search, in the JavaScript of the page itself.
QUESTIONS = {
    'How do I set up DENBOX?': 'no-model', 'which model should I choose for my mac': 'which-model', 'how much memory do I need': 'which-model', 'use my own model file': 'own-model', 'gguf': 'own-model',
    'can i use ollama': 'other-program', 'LM Studio is not answering': 'program-silent', 'does it work without internet': 'offline', 'offline': 'offline', 'is my data private?': 'privacy', 'do you upload my files': 'privacy',
    'what permissions does it want': 'permissions', 'microphone not allowed': 'microphone', 'connect perflimiter': 'perflimiter', 'perflimiter missing': 'perflimiter-missing', 'back up my chats': 'backup',
    'restore a backup': 'backup', 'my restore is waiting': 'restore-waiting', 'disk full': 'disk-full', 'not enough space': 'disk-full', 'model damaged': 'model-damaged', 'engine missing': 'engine-missing', 'why is it so slow?': 'slow',
    'battery': 'performance', 'my mac gets hot': 'performance', 'uninstall': 'remove-data', 'download stopped': 'download-stopped', 'safe mode': 'safe-mode', 'the app crashed': 'ends-unexpectedly', 'ask about a pdf': 'documents',
    'voice chat': 'voice', 'mcp': 'tools', 'weather tomorrow': 'look-up', 'hugging face token': 'cloud', 'does it run on an intel mac': 'this-mac', 'microfone': 'microphone', 'perflimitr': 'perflimiter', 'bakcup': 'backup', 'RESTAURÉ BACKUP': 'backup'}
NONE = ['', '   ', '?!…', 'zzzz qqqq', 'how do i', 'recipe for pancakes', 'horoscope of my cat', '🙂', '<script>alert(1)</script>', 'Größe über Österreich', '今日の天気', '[[', '\\', 'constructor __proto__ toString']
LONG = [('zebra ' * 50_000, None), ('x' * 400_000, None), ('backup ' + 'lorem ipsum ' * 30_000, 'backup'), ('microphone ' * 40_000, 'microphone')]
stub = "const PAGES={};\n" + js.replace('/*HELP*/null', json.dumps(HELP)) + "\nconst asked=/*ASKED*/;print(JSON.stringify(asked.map(q=>{let t=Date.now(),r=helpSearch(q).map(a=>a.id);return [r,Date.now()-t]})))"
with tempfile.TemporaryDirectory() as d:
    asked = [*QUESTIONS, *NONE, *(q for q, _ in LONG)]; f = pathlib.Path(d) / 'help.js'; f.write_text(stub.replace('/*ASKED*/', json.dumps(asked)))
    r = subprocess.run(['/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc', str(f)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout[-600:] + r.stderr[-600:]
    got = dict(zip(asked, json.loads(r.stdout)))
wrong = [(q, want, got[q][0][:3]) for q, want in QUESTIONS.items() if got[q][0][:1] != [want]]; assert not wrong, wrong
wrong = [(q, got[q][0]) for q in NONE if got[q][0]]; assert not wrong, wrong
for q, want in LONG: assert (got[q][0][:1] == [want] if want else not got[q][0]) and got[q][1] < 200, (q[:20], got[q])
assert all(len(v[0]) <= 8 for v in got.values())

# 5. What DENBOX sees: each state, the article it leads to, and nothing called fine that is not known.
ok = lambda key, detail='x': dict(key=key, label=key, status='OK', detail=detail, fix='')
FINE = dict(checks={k: ok(k) for k in ('os', 'chip', 'memory', 'pressure', 'disk', 'write', 'database', 'runtime', 'model', 'integrity', 'network', 'crashes')}, model=dict(runtime='bundled', repo='maker/Small-1'), trouble='',
            engine='HEALTHY', engine_there=True, broken=0, paused=0, servers=[dict(kind='ollama', name='Ollama', address='', local=True)], answers={}, link=dict(on=False, state='off'), mic='granted', restore=False, removal=False, safe=False)
states = 0
def see(**change):
    global states; states += 1
    f = copy.deepcopy(FINE); f['checks'].update({k: dict(ok(k, 'what was found'), status=s) for k, s in change.pop('checks', {}).items()}); f.update(change)
    rows = G['look'](f); assert all(r['article'] is None or r['article'] in ARTICLES for r in rows) and len({r['key'] for r in rows}) == len(rows); assert all(r['article'] for r in rows if r['state'] == 'problem')
    assert [G['ORDER'].index(r['state']) for r in rows] == sorted(G['ORDER'].index(r['state']) for r in rows); return rows
bad = lambda rows: [(r['key'], r['article']) for r in rows if r['state'] == 'problem']
assert bad(see()) == []
server = dict(kind='ollama', name='Ollama', address='http://127.0.0.1:11434', local=True); silent = 'Ollama does not answer at 127.0.0.1:11434. Start Ollama, then try again.'
for change, want in [
    (dict(model=None, engine_there=None), ('model', 'no-model')), (dict(checks=dict(runtime='FAIL')), ('engine', 'engine-missing')), (dict(engine_there=False), ('engine', 'engine-missing')), (dict(checks=dict(model='FAIL')), ('model', 'model-damaged')),
    (dict(checks=dict(disk='WARN')), ('disk', 'disk-full')), (dict(checks=dict(disk='FAIL')), ('disk', 'disk-full')), *((dict(link=dict(on=True, state=s, why='w')), ('perflimiter', 'perflimiter-missing')) for s in ('missing', 'old', 'denied', 'hung', 'malformed')),
    (dict(servers=[server], answers=dict(ollama='silent')), ('ollama', 'program-silent')), (dict(mic='denied'), ('mic', 'microphone')), (dict(mic='restricted'), ('mic', 'microphone')), (dict(restore=True), ('restore', 'restore-waiting')),
    (dict(removal=True), ('removal', 'removal-waiting')), (dict(trouble='The note is damaged. Open Preferences, Models.'), ('model', 'model-record')), (dict(trouble='made up', model=None, engine_there=False), ('engine', 'engine-missing')), (dict(engine='DEGRADED'), ('engine', 'engine-failing')), (dict(broken=1), ('broken', 'model-failed')),
    (dict(paused=1), ('download', 'download-stopped')), (dict(safe=True), ('safe', 'safe-mode')), *((dict(checks={k: 'WARN'}), (k, a)) for k, a in (('os', 'this-mac'), ('chip', 'this-mac'), ('memory', 'which-model'), ('pressure', 'slow'), ('write', 'data-folder'),
     ('database', 'history-damaged'), ('integrity', 'app-changed'), ('crashes', 'ends-unexpectedly')))]:
    assert bad(see(**change)) == [want], (change, bad(see(**change)))
state = lambda rows, key: next(r['state'] for r in rows if r['key'] == key)
assert state(see(mic=''), 'mic') == state(see(mic='not asked'), 'mic') == 'unknown' and state(see(servers=[dict(server, local=False)]), 'ollama') == 'unknown' and state(see(link=dict(on=True, state='asking')), 'perflimiter') == 'unknown'
assert state(see(servers=[server], answers=dict(ollama='')), 'ollama') == 'ok' and state(see(), 'ollama') == 'off' == state(see(), 'perflimiter')
blind = G['look'](dict(FINE, checks={})); assert state(blind, 'disk') == state(blind, 'engine') == 'unknown'
several = see(model=None, engine_there=None, restore=True, checks=dict(disk='FAIL')); assert bad(several) == [('model', 'no-model'), ('disk', 'disk-full'), ('restore', 'restore-waiting')]
# Only a connected program on this Mac is asked, both at once, and a silent one does not hold the page.
asked = []
def reach(kind, address):
    asked.append(kind)
    if kind == 'lmstudio': time.sleep(5)
    raise OSError(silent)
t = time.monotonic(); v = G['ask']([server, dict(kind='lmstudio', name='LM Studio', address='http://127.0.0.1:1234', local=True), dict(kind='far', name='Far', address='http://10.0.0.9:1', local=False), dict(kind='off', name='Off', address='', local=True)], reach, .3)
assert v == dict(ollama='silent', lmstudio='silent') and sorted(asked) == ['lmstudio', 'ollama'] and time.monotonic() - t < 2
print('PASS help: %d articles, every label and claim checked against the app and its documents, %d questions, %d states' % (len(ARTICLES), len(QUESTIONS) + len(NONE) + len(LONG), states))
