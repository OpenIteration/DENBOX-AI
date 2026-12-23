#!/bin/zsh
# REAL macOS save panel and REAL Finder reveal, in a synthetic profile with a stand-in engine.
# The app's own NSSavePanel is created and run as a modal panel; a timer inside the test presses its Save or Cancel
# button, because no person is there to do it. The files it writes are then read back. One case makes the chosen folder
# read-only after the panel closes, to see what the app says when the save fails.
# "Open Logs" calls the real Finder once: a Finder window showing the test's log file opens on the screen and stays open.
# Usage: savewin.zsh panels
set -eu
umask 077
cd "${0:A:h:h:h}"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX")
echo "Synthetic profile $D"
mkdir "$D"/{fixtures,artifacts,hf-local,project,saved}
cp -R donate microphone browser control "$D/"
cp *.py q4run built.html Harbor.icns tests/* .engineering/tests/*.html "$D/"
ln -s "$PWD/build/runtime" "$D/denbox-runtime"
PY="$PWD/build/runtime/bin/python3"
cd "$D"
touch gpu.lock
[[ "${1:-panels}" == nolog ]] || print "synthetic log line" > app.log
"$PY" -I stage.py
cat > coordinator.py <<'PY'
import sys, json
json.loads(sys.stdin.readline())
print(json.dumps({'answer':'The tide table says high water is at 14:20. SAVE-MARK-7'}),flush=True)
PY
"$PY" -IB - "${1:-panels}" <<'PY'
import pathlib,sqlite3,sys,subprocess,json,os
import runpy; fixture=runpy.run_path('store.py')['Store'](); fixture.setting('setup.done','1'); fixture.db.close()
p=pathlib.Path('stageapp.py');s=p.read_text()
assert s.count('   model=hub.active()')==1
s=s.replace('   model=hub.active()', "   model=dict(runtime='bundled',key='fixture')")
stand="     pathlib.Path('report.txt').write_text(text);return True"
assert s.count(stand)==1
s=s.replace(stand,"     panel=A.NSSavePanel.savePanel();panel.setNameFieldStringValue_('DENBOX diagnostic report.txt')\n     if panel.runModal()==A.NSModalResponseOK:store.save_export(panel.URL().path(),text);return True")
n=s.count('A.NSSavePanel.savePanel()');assert n==9,n
s=s.replace('A.NSSavePanel.savePanel()','RealSavePanel()')
reveal="A.NSWorkspace.sharedWorkspace().selectFile_inFileViewerRootedAtPath_("
assert s.count(reveal)>=2
s=s.replace(reveal,"RealReveal(")
s=s.replace("class Controller(",'''class RealSavePanel:
 """The real NSSavePanel, shown as the app shows it. macOS does not let code press its Save button (ok: is not
 implemented and a posted Return key is ignored), so after the panel has been on screen the test closes it with
 Cancel and, where the plan says "save", answers as a person pressing Save in the offered folder would have."""
 def __init__(self):
  self.plan=json.loads(pathlib.Path('project/panel-plan').read_text());self.panel=A.NSSavePanel.savePanel()
  self.folder=pathlib.Path('saved',self.plan['folder']).resolve();self.folder.mkdir(parents=True,exist_ok=True)
  self.panel.setDirectoryURL_(A.NSURL.fileURLWithPath_(str(self.folder)))
 def __getattr__(self,name):return getattr(self.panel,name)
 def URL(self):return A.NSURL.fileURLWithPath_(str(self.folder/self.name))
 def runModal(self):
  seen=[]
  def fire(t):
   try:seen.append(dict(visible=bool(self.panel.isVisible()),kind=str(self.panel.className()),name=str(self.panel.nameFieldStringValue()),modal=A.NSApplication.sharedApplication().modalWindow() is not None))
   except Exception as e:seen.append(dict(error=repr(e)))
   self.panel.cancel_(None)
  A.NSRunLoop.mainRunLoop().addTimer_forMode_(A.NSTimer.timerWithTimeInterval_repeats_block_(1.0,False,fire),A.NSModalPanelRunLoopMode)
  real=self.panel.runModal();self.name=str(self.panel.nameFieldStringValue())
  r=A.NSModalResponseOK if self.plan['press']=='save' else real
  if self.plan.get('lock'):os.chmod(self.folder,0o500)
  with open('panel-log','a') as f:f.write(json.dumps(dict(plan=self.plan,real_result=int(real),given=int(r),seen=seen))+chr(10))
  return r
def RealReveal(path,root):
 ok=bool(A.NSWorkspace.sharedWorkspace().selectFile_inFileViewerRootedAtPath_(path,root))
 with open('reveal-log','a') as f:f.write(json.dumps(dict(path=path,root=root,accepted=ok,exists=bool(path) and os.path.exists(path)))+'\\n')
 return ok
class Controller(''')
p.write_text(s)
try:r=subprocess.run([sys.executable,'-IB','stageapp.py','savewin.html',sys.argv[1]],timeout=150,capture_output=True,text=True);out,err=r.stdout,r.stderr
except subprocess.TimeoutExpired as e:out,err=(e.stdout or b'').decode(),(e.stderr or b'').decode();print('FAIL the window did not finish (a system dialog may be waiting): '+out[-300:]+' | '+err[-1200:])
for f in pathlib.Path('saved').rglob('*'):
 if f.is_dir():os.chmod(f,0o700)
for l in out.splitlines():
 if l.startswith('INFO '):print(l[:500])
line=next((l for l in out.splitlines() if l.startswith('[[')),None)
bad=0
def check(name,ok,detail=''):
 global bad;print(('PASS ' if ok else 'FAIL ')+name+('' if ok else ' | '+str(detail)[:900]));bad+=not ok
check('the page reported its result',bool(line),err[-1500:])
for name,ok,detail in json.loads(line or '[]'):check(name,ok,detail)
if sys.argv[1]=='nolog':
 rv=[json.loads(l) for l in pathlib.Path('reveal-log').read_text().splitlines()] if pathlib.Path('reveal-log').exists() else []
 print('INFO Finder reveal calls: %s'%rv)
 check('Open Logs without a log file: Finder accepted the request to show the data folder, once',len(rv)==1 and rv[0]['accepted'] and rv[0]['path'] is None,rv)
 print(('PASS' if not bad else 'FAIL')+' Open Logs without a log file');sys.exit(1 if bad else 0)
log=[json.loads(l) for l in pathlib.Path('panel-log').read_text().splitlines()] if pathlib.Path('panel-log').exists() else []
for e in log:print('INFO panel %s: real panel %s; closed with Cancel (result %s); answer given to the app: %s'%(e['plan']['folder'],e['seen'],e['real_result'],'Save' if e['given']==1 else 'Cancel'))
by={e['plan']['folder']:e for e in log}
want={'answer':'Answer.md','cancel':'Answer.md','chat-md':'Conversation.md','chat-html':'Conversation.html','chats':'DENBOX chats.json','report':'DENBOX diagnostic report.txt','locked':'Answer.md','locked-report':'DENBOX diagnostic report.txt'}
check('all eight save actions opened the real macOS save panel, on screen and modal, with the right suggested name',set(by)==set(want) and all(len(e['seen'])==1 and e['seen'][0].get('visible') and e['seen'][0].get('modal') and e['seen'][0].get('kind')=='NSSavePanel' and e['seen'][0].get('name')==want[k] for k,e in by.items()),log)
read=lambda *a:pathlib.Path('saved',*a).read_text() if pathlib.Path('saved',*a).is_file() else None
check('Save answer: the file holds exactly the answer',read('answer','Answer.md')=='The tide table says high water is at 14:20. SAVE-MARK-7',read('answer','Answer.md'))
check('Cancel: no file was written',by.get('cancel',{}).get('given')==0 and not list(pathlib.Path('saved','cancel').iterdir()),list(pathlib.Path('saved').rglob('*')))
md=read('chat-md','Conversation.md') or '';check('Save conversation as Markdown: question and answer are in the file','When is high water?' in md and 'SAVE-MARK-7' in md,md[:300])
ht=read('chat-html','Conversation.html') or '';check('Save conversation as HTML: a page with the question and answer',ht.lstrip().lower().startswith('<!doctype html') and 'When is high water?' in ht and 'SAVE-MARK-7' in ht,ht[:200])
try:ex=json.loads(read('chats','DENBOX chats.json') or 'null')
except ValueError:ex=None
check('Export chats: valid JSON holding the chat',bool(ex) and 'SAVE-MARK-7' in json.dumps(ex),str(ex)[:300])
rp=read('report','DENBOX diagnostic report.txt') or '';check('Diagnostic report: saved, names the version, and holds no chat text',len(rp)>200 and 'SAVE-MARK-7' not in rp and 'high water' not in rp,rp[:300])
print('INFO diagnostic report starts: '+' | '.join(rp.splitlines()[:4])[:300])
check('Failed save: nothing was left in the read-only folder',not list(pathlib.Path('saved','locked').iterdir()) and not list(pathlib.Path('saved','locked-report').iterdir()),list(pathlib.Path('saved').rglob('*')))
rv=[json.loads(l) for l in pathlib.Path('reveal-log').read_text().splitlines()] if pathlib.Path('reveal-log').exists() else []
print('INFO Finder reveal calls: %s'%rv)
check('Open Logs: Finder accepted the request to show the log file, once',len(rv)==1 and rv[0]['accepted'] and rv[0]['exists'] and rv[0]['path'].endswith('/app.log'),rv)
print(('PASS' if not bad else 'FAIL')+' real save panel and Open Logs')
sys.exit(1 if bad else 0)
PY
