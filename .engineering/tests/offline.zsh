#!/bin/zsh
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
"$PY" -I - <<'PY'
import subprocess,sys,pathlib
p=pathlib.Path('stageapp.py')
s=p.read_text().replace("if x.get('type'):", """if x.get('nav') in ('tab','back','escape'):
    window.makeFirstResponder_(view)
    window.sendEvent_(key(chr(27),53) if x['nav']=='escape' else key(chr(9),48,A.NSEventModifierFlagShift if x['nav']=='back' else 0))
   if x.get('type'):""")
needle="    free=shutil.disk_usage(hub.ROOT if hub.ROOT.exists() else '.').free\n    proof="
assert s.count(needle)==1
s=s.replace(needle,"""    seen=pathlib.Path('attempt').exists();pathlib.Path('attempt').touch();free=8*2**30 if seen else int(2.5*2**30)
    if seen:pathlib.Path('more-room').touch()
    proof=""")
needle="hub.room(link.mb()),shutil.disk_usage(hub.ROOT if hub.ROOT.exists() else '.').free,"
assert s.count(needle)==1
s=s.replace(needle,"hub.room(link.mb()),8*2**30 if pathlib.Path('more-room').exists() else int(2.5*2**30),")
s=s.replace("downloads={};download_gate=","""def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  pathlib.Path('network-attempt').touch();raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
downloads={};download_gate=""",1)
needle="   elif op=='download':\n";assert s.count(needle)==1
s=s.replace(needle,needle+"    return fail('stopped by the test: %s %d %s'%(x['repo'],x['about'],x['first']))\n")
p.write_text(s)
r=subprocess.run([sys.executable,'-IB','stageapp.py','offline.html',''],timeout=30,stdout=subprocess.PIPE,text=True,check=True)
print(r.stdout)
assert 'PASS offline recovery' in r.stdout.splitlines()
assert not pathlib.Path('network-attempt').exists()   # the first screen asks nobody
PY
"$PY" -IB - <<'PY'
import subprocess,sys
for mode,expected in [('write','requested close'),('check','restored and cleared'),('again','clear survived close')]:
    result=subprocess.run([sys.executable,'-IB','stageapp.py','quit-draft.html',mode],timeout=25,stdout=subprocess.PIPE,text=True,check=True)
    print(result.stdout)
    assert 'PASS '+expected in result.stdout.splitlines()
PY
