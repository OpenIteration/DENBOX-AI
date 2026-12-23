#!/bin/zsh
# Window sizes, twice the text size, keyboard, unsent text and contrast in the real window. Made-up chats, a stand-in for the
# model, no network. The test window comes to the front, because real key presses are used. DENBOX_SHOTS: folder for the pictures.
set -eu
umask 077
cd "${0:A:h:h:h}"
RT="${DENBOX_RT:-$PWD/build/runtime}"; PY="$RT/bin/python3"; OUT="${DENBOX_SHOTS:-}"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX")
echo "Synthetic profile $D"
mkdir "$D"/{fixtures,artifacts,hf-local}
cp -R donate microphone browser control "$D/"
cp *.py *.json q4run built.html Harbor.icns tests/* .engineering/tests/*.html "$D/"
ln -s "$RT" "$D/denbox-runtime"
cd "$D"; touch gpu.lock
"$PY" -I stage.py
"$PY" -IB - "$OUT" <<'PY'
import json, pathlib, runpy, shutil, subprocess, sys, time
s = runpy.run_path('store.py')['Store'](); s.setting('setup.done', '1'); db = s.db; now = int(time.time())
titles = ['Garden plans', 'A very long title that somebody pasted in from a letter and never shortened at all', 'Bread for Sunday', 'Train times', 'Donaudampfschifffahrtsgesellschaft', 'Book club', 'Paint for the shed', 'Packing list', 'Bicycle repair', 'Birthday ideas']
for i, t in enumerate(titles): db.execute('insert into rooms(id,title,updated) values(?,?,?)', (200 + i, t, now - i * 60))
cells = lambda *c: '| ' + ' | '.join(c) + ' |\n'
answer = 'Start with the **herb bed**.\n\n' + cells('Plan', 'Cost', 'Time', 'First harvest', 'Tools', 'Best month', 'Water each week', 'Light') + '|---' * 8 + '|\n' + cells('Herb bed', '40 euros', 'One afternoon', '4 weeks', 'Spade', 'April', '10 litres', 'Six hours') + '\nOne word: ' + 'Rindfleischetikettierungs' * 8 + ' and https://example.invalid/' + 'path/' * 30 + '\n\n```python\nseedlings = {' + ', '.join('"herb %d": %d' % (i, i) for i in range(20)) + '}\n```\n'
turn = lambda i, room, q, a, files='[]': db.execute('insert into turns(id,room,question,response,files,slot,active) values(?,?,?,?,?,?,1)', (i, room, q, a, files, i))
turn(500, 200, 'Compare the garden plans. ' + 'Long' * 90, answer)
pathlib.Path('artifacts/Harbor-501.md').write_text('# Shopping list\n\n- 3 bags of soil\n- 24 seedlings\n')
turn(501, 200, 'Make a shopping list.', 'It is ready.', json.dumps(['Harbor-501.md']))
db.commit(); s.setting('current', '202'); db.close()
M = runpy.run_path('models.py'); rows = {}
for key, name, size in (('big', 'Big-model', 5), ('small', 'Small-model', 1)):   # made-up models, so that there is something to choose
    f = pathlib.Path('models', key); f.mkdir(parents=True); (f / 'config.json').write_text(json.dumps(dict(model_type='qwen3', num_hidden_layers=12, num_key_value_heads=8, head_dim=128)))
    rows[key] = dict(state='READY', repo='made-up/' + name, commit='0' * 40, runtime='bundled', kind='text', path=str(f), size=size * 2**30)
pathlib.Path(M['REGISTRY']).write_text(json.dumps(rows)); M['set_active']('big')
gguf = lambda i, label, size, status, **k: dict(dict(id=i, label=label, size=size, parts=1, picture=False, need=size / 2**30 + 1.6, fits='within', storage=dict(required=size + 2**31, shortfall=0), pictureWhy='', status=status, reasons=[], here='', tested=''), **k)
details = dict(repo='made-up/Tiny-GGUF', publisher='made-up', made_from=['made-up/Tiny'], commit='b' * 40, license='apache-2.0', files=[dict(name='Tiny-Q4_K_M.gguf', size=9)], kind='text', size=9, storage=None, tested='', context=40960, gated=False,
               source='https://example.invalid', card='A made-up card. ' * 20, status='unknown', reasons=[], variants=[gguf('q4', 'Q4_K_M', 4 * 10**9, 'supported', picture=True), gguf('q8', 'Q8_0', 8 * 10**9, 'supported', here='installed', tested='It passed its test answer.'),
               gguf('bf16', 'BF16, with a long name that the publisher gave it', 60 * 10**9, 'incompatible', fits='over', parts=4, reasons=['The engine in this DENBOX AI does not read this kind.'])])
pathlib.Path('details.json').write_text(json.dumps(details))
p = pathlib.Path('stageapp.py'); a = p.read_text()
def one(x, y):
    global a
    assert a.count(x) == 1, x; a = a.replace(x, y)
one('downloads={};download_gate=', """def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  pathlib.Path('network-attempt').touch()
  raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
downloads={};download_gate=""")
one("   elif op=='recommend':", "   elif op=='recommend':reply(dict(listing(),recommended=[]))\n   elif op=='search':reply(dict(rows=[]))\n   elif op=='details':reply(json.load(open('details.json')))\n   elif op=='serverconnect':reply(dict(confirm='This address is another computer. Your messages would leave this Mac.'))\n   elif op=='servermodels':reply(dict(version='1.0',models=[dict(model='made-up:8b',label='8B',size=5*10**9),dict(model='made-up:cloud',why='It answers over the internet, so it is not offered.')]))\n   elif False:")
one("  if action=='harness':\n", "  if action=='layoutsize':\n   window.setContentSize_((x['w'],x['h']));return\n  if action=='harness':\n")
one("   if x.get('type'):\n", """   if x.get('activate'):app.activateIgnoringOtherApps_(True);window.makeKeyAndOrderFront_(None)
   if x.get('keys'):
    window.makeFirstResponder_(view)
    for c,code,flags in x['keys']:
     e=A.NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(A.NSEventTypeKeyDown,(0,0),flags,0,window.windowNumber(),None,c,c,False,code)
     if not (flags&A.NSEventModifierFlagCommand and app.mainMenu() and app.mainMenu().performKeyEquivalent_(e)):window.sendEvent_(e)
     window.sendEvent_(A.NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(A.NSEventTypeKeyUp,(0,0),flags,0,window.windowNumber(),None,c,c,False,code))
   if x.get('type'):
""")
p.write_text(a)
r = subprocess.run([sys.executable, '-IB', 'stageapp.py', 'layoutwin.html', ''], timeout=560, capture_output=True, text=True)
line = next((l for l in r.stdout.splitlines() if l.startswith('[[')), None); bad = 0
if not line: print('FAIL no result', r.stdout[-1500:], r.stderr[-1500:]); sys.exit(1)
rows = json.loads(line) + [['no network', not pathlib.Path('network-attempt').exists(), ''], ['no error on the Python side', 'Traceback' not in r.stderr, r.stderr[-900:]]]
for l in r.stdout.splitlines():
    if l != line and not l.startswith('snapshot'): print('PAGE', l[:300])
for name, ok, detail in rows: print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + str(detail)); bad += not ok
if sys.argv[1]:
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    for f in sorted(pathlib.Path('.').glob('shot-*.png')): shutil.copy(f, out / f.name[5:])
print('PASS sizes and keyboard' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))
PY
