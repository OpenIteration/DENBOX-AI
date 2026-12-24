#!/bin/zsh
# The memory control at the message box in the real window. Made-up models and readings of the Mac, a stand-in for the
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
s = runpy.run_path('store.py')['Store'](); s.setting('setup.done', '1'); s.db.close()
qwen = dict(model_type='qwen3', num_hidden_layers=36, num_key_value_heads=8, head_dim=128, torch_dtype='bfloat16')
rows = {}
for key, name, size, config in (('big', 'Big-model', 5, qwen), ('small', 'Small-model', .8, dict(qwen, num_hidden_layers=12, num_key_value_heads=2)), ('odd', 'Odd-model', 3, {}), ('brief', 'Brief-model', 1, dict(qwen, max_position_embeddings=8192)), ('huge', 'Huge-model', 60, qwen),
                                ('eyes', 'Eyes-model', 2, dict(qwen, vision_config=dict(patch_size=16, spatial_merge_size=2, hidden_size=1024, num_heads=16)))):
    f = pathlib.Path('models', key); f.mkdir(parents=True); (f / 'config.json').write_text(json.dumps(config))
    rows[key] = dict(state='READY', repo='made-up/' + name, commit='0' * 40, runtime='bundled', kind='vision' if key == 'eyes' else 'text', path=str(f), size=int(size * 2**30))
M = runpy.run_path('models.py'); pathlib.Path(M['REGISTRY']).write_text(json.dumps(rows)); M['set_active']('big')
pathlib.Path('coordinator.py').write_text("""import sys, json, os
q = json.loads(sys.stdin.readline())[1]
out = {'answer': 'context %s, depth %s' % (os.environ.get('HARBOR_CONTEXT', 'none'), os.environ.get('HARBOR_DEPTH'))}
if q == 'Older': out['stats'] = dict(tokens=5, speed=1.0, read=9, load=0, cut=False, older=2)
print(json.dumps(out), flush=True)
""")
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
one("   elif op=='recommend':", "   elif op=='recommend':reply(dict(listing(),recommended=[]))\n   elif op=='search':reply(dict(rows=[]))\n   elif op=='serverconnect':reply(dict(confirm='This address is another computer. Your messages would leave this Mac.'))\n   elif op=='servermodels':reply(dict(version='1.0',models=[dict(model='made-up:8b',label='8B',size=5*10**9),dict(model='made-up:cloud',why='It answers over the internet, so it is not offered.')]))\n   elif False:")
one("  if action=='harness':\n", "  if action=='budgetsize':\n   window.setContentSize_((x['w'],x['h']));return\n  if action=='budgetreading':\n   made.clear();made.update(x);return\n  if action=='harness':\n")
one(" now=perf.memory();mb=link.mb()", """ now=dict(perf.memory(),total=48*2**30,memory=20*2**30,spare=24*2**30)
 if 'hang' in made:time.sleep(4)
 now.update({k:None if made[k] is None else made[k]*2**30 for k in ('memory','spare') if k in made});mb=link.mb()""")
one("machine_info={};lengthseen", "made={};hub.memory_gb.__globals__['memory_gb']=lambda:48.0\nmachine_info={};lengthseen")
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
r = subprocess.run([sys.executable, '-IB', 'stageapp.py', 'budgetwin.html', ''], timeout=400, capture_output=True, text=True)
line = next((l for l in r.stdout.splitlines() if l.startswith('[[')), None); bad = 0
if not line: print('FAIL no result', r.stdout[-1500:], r.stderr[-1500:]); sys.exit(1)
rows = json.loads(line) + [['no network', not pathlib.Path('network-attempt').exists(), ''], ['no error on the Python side', 'Traceback' not in r.stderr, r.stderr[-900:]]]
for l in r.stdout.splitlines():
    if l != line and not l.startswith('snapshot'): print('PAGE', l[:300])
for name, ok, detail in rows: print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + str(detail)); bad += not ok
if sys.argv[1]:
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    for f in sorted(pathlib.Path('.').glob('shot-*.png')): shutil.copy(f, out / f.name[5:])
print('PASS memory control in the window' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))
PY
