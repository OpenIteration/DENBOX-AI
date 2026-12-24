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
"$PY" -I - <<'PY'   # neither showing this screen nor skipping it may ask anybody
import pathlib
p=pathlib.Path('stageapp.py');s=p.read_text();needle="downloads={};download_gate=";assert s.count(needle)==1
p.write_text(s.replace(needle,"""def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  pathlib.Path('network-attempt').touch();raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
"""+needle))
PY
"$PY" -I - <<'PY'
import subprocess,sys,pathlib
for page, label in [('welcome','welcome options and skip'),('reopen','skip persisted')]:
    p=subprocess.run([sys.executable,'-I','stageapp.py',page+'.html',''],timeout=35,stdout=subprocess.PIPE,text=True,check=True)
    print(p.stdout)
    if 'PASS '+label not in p.stdout.splitlines(): sys.exit(1)
assert not pathlib.Path('network-attempt').exists()
for theme in ('first','light','dark'):
    assert pathlib.Path(theme+'.png').read_bytes().startswith(b'\x89PNG')
PY
