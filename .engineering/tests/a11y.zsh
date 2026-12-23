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
"$PY" -IB - <<'PY'
import subprocess,sys,pathlib,runpy
# An answer from a scan and a picture in Knowledge, for the note about text read from pictures.
from PIL import Image,ImageDraw,ImageFont
im=Image.new('RGB',(1000,300),'white');ImageDraw.Draw(im).text((60,100),'The made-up quay closes at nine.',fill='black',font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',44));im.save('quay.png')
know=runpy.run_path('knowledge.py');kdb=know['connect']();know['add'](kdb,pathlib.Path('quay.png'));kdb.close()
NOTE='\n\n'+know['cs'].careful(['“tides.pdf”, page 2'])
st=runpy.run_path('store.py')['Store']();st.setting('setup.done','1')
# Two made-up chats with answers, so the chat list and the messages have something to show.
for q,a in [('Plan a weekend in a made-up town','**Day one:** walk the harbour.\n\n| Time | Plan |\n|---|---|\n| 9:00 | Breakfast |'),('Explain tides simply','Tides follow the moon.'+NOTE)]:
 i=st.insert(q);st.db.execute('update turns set response=? where id=?',(a,i));st.db.commit()
st.db.close()
p=pathlib.Path('stageapp.py');s=p.read_text()
needle="downloads={};download_gate="
assert s.count(needle)==1
s=s.replace(needle,"""def prevent_network(event,args):
 if event in ('socket.connect','socket.getaddrinfo'):
  pathlib.Path('network-attempt').touch()
  raise AssertionError('Unexpected network request')
sys.addaudithook(prevent_network)
"""+needle)
s=s.replace("   elif op=='recommend':","   elif op=='recommend':reply(dict(listing(),recommended=[]))\n   elif op=='search':reply(dict(rows=[]))\n   elif False:")
p.write_text(s)
r=subprocess.run([sys.executable,'-IB','stageapp.py','a11y.html',''],capture_output=True,text=True,timeout=90)
out=r.stdout.strip().splitlines()
print('\n'.join(l for l in out if l.startswith(('PASS','FAIL'))) or 'FAIL no result: '+r.stdout[-400:]+r.stderr[-400:])
ok=any(l.startswith('PASS') for l in out) and not any(l.startswith('FAIL') for l in out) and not pathlib.Path('network-attempt').exists()
sys.exit(0 if ok else 1)
PY
