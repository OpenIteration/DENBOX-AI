#!/bin/zsh
# Keyboard pass over every dialog, menu and Preferences page, with real key events sent to the synthetic window only.
# No system setting is read or changed: the app itself must make its buttons reachable with Tab.
set -eu
umask 077
cd "${0:A:h:h:h}"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX")
echo "Synthetic profile $D"
mkdir "$D"/{fixtures,artifacts,hf-local}
cp -R donate microphone browser control "$D/"
cp *.py q4run built.html Harbor.icns tests/* .engineering/tests/*.html "$D/"
ln -s "$PWD/build/runtime" "$D/denbox-runtime"
PY="$PWD/build/runtime/bin/python3"
cd "$D"
touch gpu.lock
"$PY" -I stage.py
cat > coordinator.py <<'PY'
# Stand-in engine: answers. No model.
import sys, json, time
sys.stdin.readline()
print(json.dumps({'stream': 'Made-up test '}), flush=True)
time.sleep(0.4)
print(json.dumps({'answer': 'Made-up test answer.'}), flush=True)
PY
"$PY" -IB - <<'PY'
import subprocess,sys,pathlib,json
fixture=__import__('runpy').run_path('store.py')['Store'](); fixture.setting('setup.done','1')
for q,a in [('Plan a weekend in a made-up town','Day one: walk the harbour.'),('Explain tides simply','Tides follow the moon.')]:
 i=fixture.insert(q);fixture.db.execute('update turns set response=? where id=?',(a,i));fixture.db.commit()
fixture.db.close()
p=pathlib.Path('stageapp.py');s=p.read_text()
needle="downloads={};download_gate="
assert s.count(needle)==1 and s.count('   model=hub.active()')==1
s=s.replace(needle,"""def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  pathlib.Path('network-attempt').touch()
  raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
"""+needle)
s=s.replace('   model=hub.active()', "   model=dict(runtime='bundled',key='fixture')")
s=s.replace("   elif op=='recommend':","   elif op=='recommend':reply(dict(listing(),recommended=[]))\n   elif op=='search':reply(dict(rows=[]))\n   elif False:")
# real key events, to this window only: [characters, key code, modifier flags]
harness="   if x.get('type'):\n"
assert s.count(harness)==1
s=s.replace(harness,"""   if x.get('activate'):app.activateIgnoringOtherApps_(True);window.makeKeyAndOrderFront_(None)
   if x.get('keys'):
    window.makeFirstResponder_(view)
    for c,code,flags in x['keys']:
     e=A.NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(A.NSEventTypeKeyDown,(0,0),flags,0,window.windowNumber(),None,c,c,False,code)
     if not (flags&A.NSEventModifierFlagCommand and app.mainMenu() and app.mainMenu().performKeyEquivalent_(e)):window.sendEvent_(e)
     window.sendEvent_(A.NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(A.NSEventTypeKeyUp,(0,0),flags,0,window.windowNumber(),None,c,c,False,code))
"""+harness)
p.write_text(s)
r=subprocess.run([sys.executable,'-IB','stageapp.py','keysall.html','keys'],timeout=900,capture_output=True,text=True)
line=next((l for l in r.stdout.splitlines() if l.startswith('[[')),None)
for l in r.stdout.splitlines():
 if 'INFO ' in l:print(l[l.index('INFO '):][:2500])
bad=0
if not line: print('FAIL no result',r.stdout[-1200:],r.stderr[-1800:]);sys.exit(1)
for name,ok,detail in json.loads(line):
 print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+detail));bad+=not ok
if pathlib.Path('network-attempt').exists():print('FAIL no network attempt');bad+=1
else:print('PASS no network attempt')
print(('PASS' if not bad else 'FAIL')+' keyboard pass over dialogs, menus and Preferences pages')
sys.exit(1 if bad else 0)
PY
