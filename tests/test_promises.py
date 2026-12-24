"""What the pages promise is true for every setting: what the start page suggests works in this copy, what stays on this Mac, and who answers in a legal case. The real page in WebKit without a window."""
import json, os, pathlib, re, runpy, subprocess, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); os.chdir(HERE); STATE = json.loads(json.dumps(S.packet())); p = Page(lambda p, x: None, STATE); p.turn(.3)
START = "[...document.querySelectorAll('#thread .examples button')].map(b=>b.innerText.trim())"
def state(**v): s = json.loads(json.dumps(STATE)); s.update(v); p.say(s); p.turn(.1); p.js('draw();1'); p.turn(.1)
state(cannot=['png', 'mp4']); got = p.js(START); check('a copy without the picture and video engines does not suggest them', not {'Illustrate', 'Make a video'} & set(got) and len(got) == 4, got)
state(cannot=[]); got = p.js(START); check('with them it does', got == ['Illustrate', 'Write', 'Make a video', 'Research'], got); state(cannot=['mp4']); got = p.js(START); check('pictures only', 'Illustrate' in got and 'Make a video' not in got and len(got) == 4, got)
unable = runpy.run_path('registry.py'); cannot = {'png', 'mp4'}
state(cannot=['png', 'mp4']); texts = p.js("[...document.querySelectorAll('#thread .examples button')].map(b=>{q.value='';b.click();let v=q.value;q.value='';return v})"); unable['unable'].__globals__['missing'] = cannot; check('and none of the suggestions is refused', len(texts) == 4 and all(texts) and not any(unable['unable'](x + 'a cat', []) for x in texts), texts)
host = pathlib.Path('studio.py').read_text(); S.cannot = ['mp4']; check('the window host says what is missing', S.packet()['cannot'] == ['mp4'] and "store.cannot=sorted(runpy.run_path('registry.py')['missing'])" in host); S.cannot = []
# a legal case
def asked(room, **v): r = list(STATE['rooms'][0]); r[2], r[12], r[13] = room, v.get('a'), v.get('c', ''); state(rooms=[r], assistants=[[1, 'Contract reviewer', 'x', [1, 2], False]])
asked('', a=1); check('an assistant names its documents', 'answers only from its 2 documents' in p.js("$('asstChip').title")); asked('Case: Roe', a=1); t = p.js("$('asstChip').title"); check('in a case it does not promise them', 'answers only' not in t and 'legal case' in t, t)
asked('', c='mascot'); check('Denbo answers in his chat', p.js("charOf(current)") == 'mascot'); asked('Case: Roe', c='mascot'); check('and not in a case', p.js("charOf(current)") == '' and 'Denbo' not in p.js("$('charbar').hidden?'':$('charbar').innerText"), p.js("$('charbar').innerText"))
S.db.execute("update rooms set character='mascot' where id=?", (S.current,)); one = S.character(); S.db.execute("update rooms set project='Case: Roe' where id=?", (S.current,)); check('nor is anything read aloud in his voice there', one == 'mascot' and S.character() == '', (one, S.character()))
# the name a file is saved under: what it is about, not the app's own number
S.db.executemany("insert into turns(id,room,slot,question,response,files) values(?,?,?,?,?,'[]')", [(41, S.current, 41, 'Draft a PDF about my rent', '# Letter: rent / May\n\nDear landlord', ), (42, S.current, 42, 'Draw a red cat on a roof, please, with a moon', 'Here it is.'), (43, S.current, 43, 'My edited version of Harbor-41.txt', 'Saved as a new version.'), (44, S.current, 44, '...', '# ../..'), (45, S.current, 45, 'My edited version of Harbor-45.txt', 'x')])
for n, want in (('Harbor-41.pdf', 'Letter rent May.pdf'), ('Harbor-42.png', 'Draw a red cat on a roof, please, with a moon.png'), ('Harbor-43.txt', 'Letter rent May.txt'), ('Harbor-44.txt', 'Harbor-44.txt'), ('Harbor-45.txt', 'Harbor-45.txt'), ('Harbor-99.txt', 'Harbor-99.txt'), ('Roe.docx', 'Roe.docx'), ('Harbor-42.music.wav', 'Draw a red cat on a roof, please, with a moon.wav')):
    got = S.filename(n) if hasattr(S, 'filename') else n; check('saved as: ' + want, got == want, got)
check('the save window proposes it', 'setNameFieldStringValue_(store.filename(n))' in host)
# privacy in one sentence
for f in ('assistants.js', 'workspace.js', 'characters.js', 'studio.html', 'health.js', 'tools.js', 'knowledge.js'):
    for m in re.finditer(r"[^.'\"]*\b(everything stays|chats and files stay|settings stay|files stay) on this mac[^'\"]*", pathlib.Path(f).read_text(), re.I): check('%s: "%s" names the exception' % (f, m[0].strip()[:60]), re.search(r'unless|otherwise|cloud model|git push', m[0], re.I), m[0])
check('the privacy text says where a web search goes', 'Wikipedia and Crossref' in pathlib.Path('studio.html').read_text())
# the check of the app's own files
with tempfile.TemporaryDirectory() as t:
    import hashlib; app = pathlib.Path(t) / 'Fake.app'; inside = app / 'Contents/Resources/denbox'; inside.mkdir(parents=True); (app / 'Contents/MacOS').mkdir(); (app / 'Contents/MacOS/Fake').write_bytes(pathlib.Path('/usr/bin/true').read_bytes()); (app / 'Contents/MacOS/Fake').chmod(0o755)
    (app / 'Contents/Info.plist').write_text('<?xml version="1.0"?><plist version="1.0"><dict><key>CFBundleExecutable</key><string>Fake</string><key>CFBundleIdentifier</key><string>test.fake</string></dict></plist>'); (inside / 'a.py').write_text('x=1\n'); (inside / 'MANIFEST.sha256').write_text('%s  a.py\n' % hashlib.sha256(b'x=1\n').hexdigest())
    subprocess.run(['/usr/bin/codesign', '--force', '--deep', '--sign', '-', str(app)], check=True, capture_output=True); H = runpy.run_path('health.py'); H['integrity'].__globals__.update(bundle=lambda: app, record=lambda *a: None); got = H['integrity'](); check('a copy without a developer signature is not called proven', got['status'] == 'OK' and 'Signature valid' not in got['detail'] and 'does not prove' in got['detail'] and 'checksum' in got['detail'], got); print('    ' + got['detail'])
p.js("settings('Privacy');1"); t = p.js('modal.innerText'); check('Privacy names every way the app goes online, also web tasks of the agent and connected services', all(w in t for w in ('web search', 'law lookup', 'agent work on the web', 'web service', 'allowed onto the internet')), t[:900]); p.js('modal.close();1')
T.cleanup(); print('PASS what the pages promise' if not wrong else '%d FAILED' % len(wrong)); sys.stdout.flush(); os._exit(bool(wrong))
