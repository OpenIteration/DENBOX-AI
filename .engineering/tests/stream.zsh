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
cat > coordinator.py <<'PY'
import sys, json, time, os
json.loads(sys.stdin.readline())
if os.getenv('HARBOR_VARY'):
    print(json.dumps({'answer':'Replacement complete'}),flush=True)
else:
    print(json.dumps({'stream':'Partial tide 🌊'}),flush=True)
    time.sleep(12)
PY
"$PY" -IB - <<'PY'
import pathlib,sqlite3,sys,subprocess
import runpy; fixture=runpy.run_path('store.py')['Store'](); fixture.setting('setup.done','1'); fixture.db.close()
p=pathlib.Path('stageapp.py')
s=p.read_text()
assert s.count('   model=hub.active()')==1
start=s.index("  elif action=='exportChats'")
end=s.index("  elif action=='link'", start)
block=s[start:end]
assert block.count("A.NSSavePanel.savePanel()")==2 and block.count("A.NSOpenPanel.openPanel()")==1
block=block.replace("A.NSSavePanel.savePanel()", "FixturePanel()").replace("A.NSOpenPanel.openPanel()", "FixturePanel()")
s=s[:start]+block+s[end:]
s=s.replace("class Controller(", """class FixturePanel:
 name='DENBOX chats.json'
 def setNameFieldStringValue_(self,name):self.name=name
 def runModal(self):return A.NSModalResponseOK
 def URL(self):return self
 def path(self):return str(pathlib.Path(self.name).resolve())
 def setAllowedFileTypes_(self,types):pass
class Controller(""")
p.write_text(s.replace('   model=hub.active()', "   model=dict(runtime='bundled',key='fixture')"))
r=subprocess.run([sys.executable,'-IB','stageapp.py','stream.html',''],timeout=22,capture_output=True,text=True)
print(r.stdout,r.stderr[-500:])
assert r.returncode==0 and 'PASS streaming stop and retry' in r.stdout.splitlines()
assert 'Replacement complete' in pathlib.Path('Conversation.html').read_text()
assert 'Branch draft' not in pathlib.Path('DENBOX chats.json').read_text()
db=sqlite3.connect('history.db')
assert db.execute('select count(*) from rooms').fetchone()[0]==3
rows=db.execute('select response,active,partial from turns where room=(select min(id) from rooms) order by id').fetchall()
assert rows==[('Partial tide 🌊\n\n*Stopped before this answer was finished.*',0,None),('Replacement complete',1,None)], rows
PY
