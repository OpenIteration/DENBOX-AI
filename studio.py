import hashlib,os,json,threading,subprocess,sqlite3,sys,base64,mimetypes,pathlib,signal,fcntl,time
import AppKit as A, WebKit as W,objc
from PyObjCTools import AppHelper
def stopped(kind,e,trace):
 """With too little room on the disk the app can end before there is a window. The person reads why."""
 import traceback;traceback.print_exception(kind,e,trace)
 why=str(e) if kind.__name__=='Closed' else "This Mac's disk is full. Free some space, then open DENBOX AI again. Your chats and files are still there." if getattr(e,'errno',0) in (28,69) or 'disk is full' in str(e) else ''
 if not why or os.environ.get('DENBOX_HEADLESS'):return
 a=A.NSApplication.sharedApplication();a.setActivationPolicy_(0);a.activateIgnoringOtherApps_(True)
 box=A.NSAlert.alloc().init();box.setMessageText_('DENBOX AI cannot open now');box.setInformativeText_(why);box.runModal()
sys.excepthook=stopped
lock=open('instance','w')
try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError:sys.exit()
import runpy,shutil,tempfile,traceback,uuid,re,urllib.parse
outlive=runpy.run_path('guard.py')['begin']()   # from here on, whatever is started ends with the app, also when it is ended by force
backup=__import__("types").SimpleNamespace(**runpy.run_path("backup.py"))
def startup_trash(path):
 # The macOS Trash, from where the owner can put things back. Used only at start, before anything is open.
 ok,_,_=A.NSFileManager.defaultManager().trashItemAtURL_resultingItemURL_error_(A.NSURL.fileURLWithPath_(str(path.absolute())),None,None)
 if not ok:raise OSError('not moved')
def reopen(note,undo,done):
 """Quits and opens the app again, so a restore or removal happens before anything is open. A development copy
 has no app to open, so it says what to do instead. Cancel in the question about quitting is a no to all of it: `undo` takes back what would happen at the next start."""
 bundle=next((p for p in pathlib.Path('release.py').resolve().parents if p.suffix=='.app'),None)
 if not bundle:return send({'notice':note})
 # Opens the app again once this process has ended (gives up after a minute).
 again=subprocess.Popen(['/bin/sh','-c','i=0; while kill -0 "$1" 2>/dev/null; do i=$((i+1)); [ $i -gt 300 ] && exit 0; sleep 0.2; done; exec /usr/bin/open "$2"','reopen',str(os.getpid()),str(bundle)],start_new_session=True,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);outlive(again)
 app.terminate_(None)   # comes back only when quitting was cancelled
 quell(again)
 try:undo();send({'notice':'DENBOX AI stays open. '+done})
 except OSError:send({'notice':'DENBOX AI stays open, but the request could not be taken back. Close other programs that use the DENBOX folder and take it back under Preferences, Diagnostics.'})
fixes=runpy.run_path('repairs.py');mended=fixes['recover']()   # a repair that was cut off is put back before anything reads the folder
hadmodels=os.path.exists('models/registry.json');removed=backup.apply_removal(startup_trash)   # data the owner chose to remove, moved before any database is opened
removed=backup.sweep(removed,backup.shaders(),startup_trash)   # and what the GGUF engine compiled for the models, which macOS keeps outside the data folder
restored=backup.apply_pending()   # a restore the owner confirmed, put in place before any database is opened
backup.folders()   # a removal or a restore above may have taken away the folders for files
halfbackup=backup.unfinished()
quieted=backup.settle_earlier()
attachments=__import__("types").SimpleNamespace(**runpy.run_path("attachments.py"))
store,set_aside=runpy.run_path('store.py')['opened']()
if removed and hadmodels and 'models' in removed.get('moved',()):store.setting('auto.off','2')   # the models were deleted on purpose: no message brings one back by itself, see refrain()
db=store.db
voice=None
job=None
def caseenv(extra={}):
 project=db.execute('select project from rooms where id=?',(store.current,)).fetchone()[0] or ''
 env={**os.environ,**extra};env.pop('HARBOR_CASE',None)
 if project.startswith('Case: ') and project[6:].strip():env['HARBOR_CASE']=project[6:].strip()
 return env
def send(data):
 if 'rows' in data and 'current' in data:
  data.update(votes=store.feedback(data['current']),route=shownroute(),behind=bool(globals().get('background') and background[0]==data['current']))   # behind: this chat is answered like one that is not open, so it can be left
  if data.get('waits') and cast.danger(data['waits'].get('q')):data['waits']=dict(data['waits'],urgent=True)   # nobody has read a waiting question, so the page says where help is
 if 'keep' in data and cast.danger(data['keep']):data['help']=True   # the same for a text that goes back to the message box
 view.evaluateJavaScript_completionHandler_('receive('+json.dumps(data)+')',None)
def powermode():
 """The performance mode that applies now, and why if it is not the chosen one. Quick readings, no measuring of load."""
 if policy.on:
  chosen=store.prefs.get('power')
  if policy.live:policy.see(perf.sense(),chosen)
  return policy.effect(chosen)[0],policy.why()
 return perf.effective(store.prefs.get('power'),perf.heat(),**perf.power())
def announce():
 """Tells every change the policy made, and lets go of an idle voice model when it begins to save power. An answer is never touched."""
 for t in policy.news():send({'notice':t})
 if policy.live and policy.active and not job:cool()
def modenow():
 mode,why=powermode();announce();return dict(mode=mode,why=why,adapt=policy.view())
def tuned():
 mode,why=powermode()
 if policy.on:announce();why=''
 if why and not toldpower[0]:send({'notice':why})
 toldpower[0]=bool(why)
 return dict(perf.settings(mode,store.prefs.get('depth','Auto'),store.prefs.get('video','Balanced')),HARBOR_POWER=mode)
toldpower=[False]
store.cannot=sorted(runpy.run_path('registry.py')['missing'])   # pictures and videos need engines that not every copy has
def history():
 v=store.packet()
 if unsaved:v['rows']=[(r[0],r[1],unsaved[r[0]][0],r[3] if unsaved[r[0]][1] is None else unsaved[r[0]][1],*r[4:8],unsaved[r[0]][2],*r[9:]) if r[0] in unsaved else r for r in v['rows']]
 send(v)
def artifact(n):
 """The file behind a name shown in a chat, or nothing."""
 if not backup.own.name('chat',n) or not any(n in store.records(r[0]) for r in db.execute("select files from turns")):return None
 f=pathlib.Path('artifacts')/n
 return None if f.is_symlink() or not f.is_file() else f
class Pages(A.NSObject, protocols=[objc.protocolNamed('WKURLSchemeHandler')]):
 """Serves HTML made in a chat from its own address. It gets its own rules there instead of the app's, and no network."""
 scripts=False   # until quiet() has closed the one way out that no page rule covers
 @objc.python_method
 def quiet(self,p):
  """WebRTC, for calls between browsers, asks neither the content policy nor the block rule. Where macOS cannot switch it off, a page made in a chat runs no script."""
  if p.respondsToSelector_('_setPeerConnectionEnabled:'):p._setPeerConnectionEnabled_(False);self.scripts=True
 def webView_startURLSchemeTask_(self,v,task):
  url=task.request().URL();f=artifact(str(url.lastPathComponent() or ''));raw=f.read_bytes() if f and f.suffix=='.html' else b'Not available.'
  rules="default-src 'none'; style-src 'unsafe-inline'; img-src data: blob:; media-src data: blob:; font-src data:; sandbox"+(" allow-scripts; script-src 'unsafe-inline'" if self.scripts else '')
  task.didReceiveResponse_(A.NSHTTPURLResponse.alloc().initWithURL_statusCode_HTTPVersion_headerFields_(url,200 if f else 404,'HTTP/1.1',{'Content-Type':'text/html; charset=utf-8','Content-Security-Policy':rules}))
  task.didReceiveData_(A.NSData.dataWithBytes_length_(raw,len(raw)));task.didFinish()
 def webView_stopURLSchemeTask_(self,v,task):pass
def emit(data):AppHelper.callAfter(send,data)
space=runpy.run_path('devspace.py');Problem=space['Problem']
def trash(path):
 ok,_,error=A.NSFileManager.defaultManager().trashItemAtURL_resultingItemURL_error_(A.NSURL.fileURLWithPath_(str(path)),None,None)
 if not ok:raise Problem('macOS could not move it to the Trash, so it was left in place.')
dev=space['Dev'](db,emit,trash)
agents=runpy.run_path('agent.py')
comps=runpy.run_path('compcontrol.py')   # DENBOX CompControl, the panel "Computer use" beside the message box
TURN=runpy.run_path('turn.py');turnfit=runpy.run_path('turnroom.py')['fit']
def fromagent(v):
 if 'ended' in v['agent']:AppHelper.callAfter(agentdone,*v['agent']['ended'])
 elif v['agent'].get('news'):AppHelper.callAfter(watchnews,v)
 else:emit(v)
extends=runpy.run_path('extend.py');Trouble=extends['Trouble']
extend=extends['Extend'](db,trash)
def onmain(f):
 """Runs f on the main thread for a worker thread and returns its result."""
 out,ready=[],threading.Event()
 def go():
  try:out.append((f(),None))
  except Exception as e:out.append((None,e))
  ready.set()
 AppHelper.callAfter(go)
 if not ready.wait(60):raise Trouble('The app did not respond in time.')
 if out[0][1]:raise out[0][1]
 return out[0][0]
perf=__import__('types').SimpleNamespace(**runpy.run_path('perf.py'));gate=runpy.run_path('gate.py');browse=runpy.run_path('browse.py');control=runpy.run_path('control.py')
compute=__import__('types').SimpleNamespace(**runpy.run_path('compute.py'));profiles=compute.Profiles();profiles.forget([r[0] for r in store.db.execute('select id from rooms')],only=True);store.gone=profiles.forget;computing={}   # what the owner set with Compute beside Send, and for each answer under way what it uses
budget=__import__('types').SimpleNamespace(**runpy.run_path('budget.py'))   # how long a conversation the model may hold (the memory control at the message box)
serving=runpy.run_path('serve.py')   # the local API for other programs, a process of its own. Only looked at, started and stopped from here
lending=runpy.run_path('assistantlink.py')['Permission']()   # whether the assistant of PerfLimiter may use the models here. It asks, and this can say no
companion_perf=runpy.run_path('companion_perf.py');link=companion_perf['Link'](store.prefs.get('perflimiter')=='1')   # PerfLimiter, only if the owner connected it
flights=runpy.run_path('flight.py')['shared']()   # flight mode: one switch for every way to the internet
meter=runpy.run_path('netuse.py')['Meter'](flights.AT,lambda v:AppHelper.callAfter(send,{'net':v}))   # the sign beside the plane: how fast, and with whom
ready=runpy.run_path('ready.py')   # Preferences, Privacy: “Ready without internet?”
guide=runpy.run_path('guide.py')   # what Help sees: fixed texts, no model
LINKED=runpy.run_path('linked.py')   # projects with linked documents (Make something)
SCENE=runpy.run_path('scene_store.py')   # 3D scenes
policy=perf.Policy(store.prefs.get('adaptive')=='1',store.prefs.get('adaptive.hold')=='1')   # DENBOX adapts to this Mac; off until the owner turns it on
def outsidenews(e):
 if e=='stop' or e=='closed' and (agent.run or {}).get('mode')=='Browse':agent.stopping.set();AppHelper.callAfter(agent.stop)   # refused from this moment, even if the window is busy
webwin=browse['Window'](outsidenews);appwin=control['Window'](outsidenews)
far={'Browse':lambda stop,ask:browse['Browse'](webwin,stop,ask),'Computer':lambda stop,ask:control['Control'](appwin,stop,ask)}
agent=agents['Agent'](db,dev,fromagent,Problem,extend=extend,module=extends,onmain=onmain,far=far,gate=gate['Gate'],journal=gate['Journal']());agent.born=lambda p:link.born('agent',p) if ours(getattr(agent,'model',None) or hub.active()) else None
def usedup(ids):
 for c in filter(None,map(store.unstage,ids)):(attachments.DRAFTS/pathlib.Path(c['file']).name).unlink(missing_ok=True)
 send({'staged':store.staged()})
works=runpy.run_path('workroom.py')['Works'](agent,agents,lambda:store.staged(),usedup,lambda p:A.NSWorkspace.sharedWorkspace().activateFileViewerSelectingURLs_([A.NSURL.fileURLWithPath_(str(p))]),lambda u:visit(u),attachments.DRAFTS,vault=lambda:hubvault,store=lambda:store)   # tasks DENBOX does alone (workroom.py), in the place of the agent: this block and the two lines marked "works" in agentask
def turnscreen(ask,stop):
 """The way to a window for an ordinary message (turnroom.py): which apps are open, and the text of one of them after a yes for it."""
 return turnmodule['Screen'](lambda:onmain(screenapps),appwin,ask,stop,browse['PRIVATE'])
turnmodule=runpy.run_path('turnroom.py')
folders=runpy.run_path('folder.py')   # the Secure Folder. It is off until its owner switches it on
folderkeys=type('FolderKeys',(extends['Vault'],),dict(SERVICE=b'DENBOX AI Secure Folder'))   # never beside the keys of models and connections
class folderkey:   # in the Keychain; asked only when the folder is used
 get=staticmethod(lambda:folderkeys().get('key'));set=staticmethod(lambda t:folderkeys().put('key',t));delete=staticmethod(lambda:folderkeys().drop('key'))
webnames=runpy.run_path('webforms.py')['DETAILS']
safe=folders['Folder'](pathlib.Path('secure').resolve(),folderkey,folders['person'])
def folderview():
 """What Preferences show. While it is closed only that there is one."""
 if not safe.exists:return dict(state='off',names=webnames)
 if not safe.opened:return dict(state='closed',names=webnames)
 v=safe.view();return dict(state='open',names=webnames,details=v['details'],methods=[safe.shown(m) for m in v['methods']],receipts=v['receipts'][::-1])
turns=turnmodule['Turns'](agent,agents,lambda:works.web(),lambda:browse['Window'](lambda e:None,quiet=True),browse,lambda:store.prefs,lambda k,v:store.setting(k,v),lambda u:visit(u),grounded=lambda:bool(flights.refused('D4')),screen=lambda ask,stop:turnscreen(ask,stop),folder=safe)   # an ordinary message that needs something current (turnroom.py)
teams=runpy.run_path('team.py')['Teams'](agent,agents,lambda:store.staged(),usedup,attachments.DRAFTS,know=runpy.run_path('knowledge.py'),read=attachments.read_all)   # one model in several roles (team.py), in the same place
def record():
 """What the agent did in apps and on the web, newest task first, with the task's own words."""
 names=onmain(lambda:dict(db.execute('select id,task from agent_runs').fetchall()))
 return [dict(t,task=names.get(t['run'],'')[:200]) for t in agent.acted()]
for run_,turn_ in store.runs().items():
 # The app closed during a task from a chat: the message gets the task's own account of where it stopped.
 told_=agent.one(run_)
 if told_ and told_['state']=='interrupted':db.execute("update turns set response=?,stats=? where id=? and response like 'Interrupted.%'",(told_['answer'],json.dumps(dict(run=run_,mode=told_['mode'],state='interrupted',steps=len(told_['steps']),noted=told_['noted'])),turn_));db.commit()
def recall():
 """A report that an earlier version left in a chat says nothing of the record of its task. It is added here, if that task is still there."""
 for i,s in db.execute("select id,stats from turns where kind='agent'").fetchall():
  try:v=json.loads(s)
  except (TypeError,ValueError):continue
  told=isinstance(v,dict) and 'noted' not in v and type(v.get('run')) is int and agent.one(v['run'])
  if told:db.execute('update turns set stats=? where id=?',(json.dumps(dict(v,noted=told['noted'])),i))
 db.commit()
recall()
def hands(x):
 """The Computer use page: what macOS allows the helper to do. Only the owner can change that, in System Settings."""
 op,a=x.get('op'),x.get('args') or {}
 def work():
  try:
   if op=='settings':
    page={'screen':'Privacy_ScreenCapture'}.get(a.get('what'),'Privacy_Accessibility')
    onmain(lambda:A.NSWorkspace.sharedWorkspace().openURL_(A.NSURL.URLWithString_('x-apple.systempreferences:com.apple.preference.security?'+page)));v={}
   elif op=='record':v=record()
   elif op=='erase':
    if agent.busy():raise RuntimeError('Wait until the agent has finished, or stop it.')
    agent.journal.clear();v={}
   elif op=='export':
    text=json.dumps(dict(app='DENBOX AI '+VERSION,about='Actions in Computer and Browse mode. Typed text is not recorded.',tasks=record()),indent=1,ensure_ascii=False)
    def save():
     panel=A.NSSavePanel.savePanel();panel.setNameFieldStringValue_('DENBOX actions.json')
     if panel.runModal()==A.NSModalResponseOK:store.save_export(panel.URL().path(),text);return True
    v={}
    try:done=onmain(save)
    except OSError:raise RuntimeError('Could not save the record. Check free space and choose a writable folder.')
    if done:emit({'notice':'Saved'})
   else:
    if agent.busy():raise RuntimeError('Wait until the agent has finished, or stop it.')
    try:
     if op=='ask':appwin.ask('ask',quitting,what=a.get('what'));time.sleep(1)
     v=appwin.ask('status',quitting)
     if v.get('stranger'):raise RuntimeError('DENBOX Control works only for the DENBOX AI app it came with. Start DENBOX AI from the Applications folder.')
    finally:appwin.close()
   emit({'dev':{'id':x.get('id'),'ok':v}})
  except Exception as e:emit({'dev':{'id':x.get('id'),'error':str(e) or 'That did not work.'}})
 threading.Thread(target=work,daemon=True).start()
def diagnose(x):
 """Diagnostics & System Health. Every button does what it says; slow work runs off the main thread. A repair is shown first (plan), then made (do)."""
 op=x.get('op');rid=x.get('id')
 def reply(v):AppHelper.callAfter(send,{'dev':{'id':rid,'ok':v}})
 def fail(e):AppHelper.callAfter(send,{'dev':{'id':rid,'error':str(e) or 'That did not work.'}})
 def state():return dict(version=VERSION,engine=breaker.state,safe=boot['safe'],nextsafe=pathlib.Path('safe-mode').exists(),events=health.events(40),mic=store.prefs.get('perm.microphone','not asked'),busy=bool(job),undo=repairs.last(),waiting=dict(restore=backup.pending() is not None,removal=backup.REMOVE.exists()))
 def work():
  try:
   if op in ('run','status'):
    checks=health.check(VERSION,*planned()) if op=='run' else []
    if op=='run':
     onmain(lambda:store.setting('health.last',str(time.time())));health.record('diagnostics','%d checks, %d not OK'%(len(checks),sum(c['status']!='OK' for c in checks)))
    reply(dict(state(),checks=checks,last=float(store.prefs.get('health.last',0))))
   elif op=='load':
    now=onmain(modenow);reply(dict(perf.measure(),**now,speeds=perf.speeds()[-20:]))
   elif op=='budget':reply(budgetview(x.get('key'),x.get('pictures')))
   elif op=='compute':reply(computeview(x))
   elif op=='adapt':
    # on, off, and hold (the owner's own mode stays) or resume. It changes DENBOX only.
    def turn():
     do=x.get('do')
     if do in('on','off'):policy.switch(do=='on')
     elif do in('hold','resume') and policy.on:policy.hold(do=='hold')
     store.setting('adaptive',int(policy.on));store.setting('adaptive.hold',int(policy.held));return modenow()
    reply(onmain(turn))
   elif op=='companion':
    do=x.get('do')
    if do in ('connect','disconnect'):onmain(lambda:(store.setting('perflimiter','1' if do=='connect' else '0'),link.switch(do=='connect')))   # together, so that a quick second click cannot come between
    if do in ('lend','refuse'):lending.allow(do=='lend')
    link.refresh(0 if do in ('connect','read') else 5);reply(linked())
   elif op=='serving':
    # The local API for other programs. It starts only here or in the terminal, on the owner's click, and never by itself.
    do=x.get('do');more={}
    if do in ('start','again'):
     old=serving['running']() or {}
     if do=='again':serving['end']()
     more=dict(started=bool(serving['begin'](x.get('port'),x.get('context'),old.get('keep') if do=='again' else None,free=outlive)));onmain(lambda:(store.setting('serve.port',str(x['port'])),store.setting('serve.context',str(x['context']))))
    elif do=='stop':serving['end']()
    elif do=='unload':serving['unload']()
    elif do=='key':more=dict(key=serving['Keys']().new(str(x.get('name') or '')[:60]))
    elif do=='revoke':serving['Keys']().revoke('*' if x.get('which')=='*' else str(x.get('which')))
    elif do=='presets':return reply(serving['presets'](x.get('put'),x.get('drop')))
    elif do is not None:return fail('Unknown request')
    reply(dict(serving['view'](),**more))
   elif op=='folder':
    # Only its owner, here in Preferences. Nothing an answer, a page or a model says comes this way.
    do=x.get('do')
    if do=='on':safe.on()
    elif do=='open':safe.open()
    elif do=='close':safe.close()
    elif do=='keep':safe.keep({str(k):str(v) for k,v in dict(x.get('values') or {}).items()},webnames)
    elif do=='forget':safe.forget(x.get('kind'),x.get('which'))
    elif do=='wipe':
     if safe.wipe()['left']:reply(dict(folderview(),notice='The folder is removed. Its key could not be taken out of the Keychain; without the folder it opens nothing.'));return
    elif do is not None:return fail('Unknown request')
    reply(folderview())
   elif op=='flight':
    # Only the owner turns it: here, in the menu or with “denbox flight” in a terminal.
    now=flights.state()
    if 'terminals' in x:onmain(dev.shut)
    if 'others' in x:flights.turn(others=x['others'])
    elif 'group' in x:flights.turn(group=(x['group'],x.get('may')))
    elif 'on' in x:
     if x['on'] is True:onmain(lambda:send({'flight':dict(now,on=True,left=[],turning=True)}))
     flights.turn(x['on'])
    elif 'terminals' in x:flights.turn(now['on'])   # waits until they are gone
    reply(flying())
   elif op=='ready':reply(dict(rows=ready['look'](hub,health,speech['voices'],onmain(lambda:store.prefs.get('backup.last')))))
   elif op=='help':mic,plan=onmain(lambda:(store.prefs.get('perm.microphone',''),store.prefs.get('hub.context')));reply(guide['page'](VERSION,guide['facts'](VERSION,health,hub,backup,link,breaker.state,boot['safe'],mic,servertoken,perf,plan)))
   elif op=='models':
    t=[0]
    def prog(done,total):
     if time.time()-t[0]>.5:t[0]=time.time();AppHelper.callAfter(send,{'healthProgress':round(100*done/total)})
    reply(dict(state(),checks=[health.verify_models(prog)]))
   elif op=='integrity':reply(dict(state(),checks=[health.integrity()]))
   elif op=='plan':reply(dict(plan=repairs.plan(x.get('what'))))   # what a repair would change; nothing is changed yet
   elif op=='do':v=repairs.do(x.get('what'),x.get('token'));reply(dict(state(),**v))
   elif op=='mic':
    got={'allowed':'granted','denied':'denied','restricted':'restricted','notasked':'not asked'}.get(speech['permission']())
    if got:onmain(lambda:store.setting('perm.microphone',got))
    reply(dict(mic=got))
   elif op=='export':
    text=health.report(VERSION,health.check(VERSION,*planned()),breaker.state)
    def save():
     panel=A.NSSavePanel.savePanel();panel.setNameFieldStringValue_('DENBOX diagnostic report.txt')
     if panel.runModal()==A.NSModalResponseOK:store.save_export(panel.URL().path(),text);return True
     return False
    try:saved=onmain(save)
    except OSError:return fail('Could not save the report. Check free space and choose a writable folder.')
    reply(dict(state(),done=['Report saved. It contains no chats, attachments, passwords or keys.'] if saved else []))
   elif op=='logs':
    # Without a log file Finder would be asked to show nothing, and nothing would happen: the data folder is shown instead.
    if pathlib.Path('app.log').is_file():onmain(lambda:A.NSWorkspace.sharedWorkspace().selectFile_inFileViewerRootedAtPath_(str(pathlib.Path('app.log').resolve()),''));reply(state())
    else:onmain(lambda:A.NSWorkspace.sharedWorkspace().selectFile_inFileViewerRootedAtPath_(None,str(pathlib.Path('.').resolve())));reply(dict(state(),done=['There is no log file yet. The folder where it will be written is shown instead.']))
   elif op=='privacy':
    page=x.get('page')
    if page not in ('Privacy_Microphone','Privacy_Accessibility','Privacy_ScreenCapture'):return fail('Unknown settings page')
    onmain(lambda:A.NSWorkspace.sharedWorkspace().openURL_(A.NSURL.URLWithString_('x-apple.systempreferences:com.apple.preference.security?'+page)));reply(state())
   else:fail('Unknown request')
  except Exception as e:fail(e)
 threading.Thread(target=work,daemon=True).start()
def ours(model):
 """Whether DENBOX itself loads this model on this Mac. Ollama, LM Studio and the cloud do that themselves, so the limit at the start of our process says nothing."""
 return (model or {}).get('runtime') not in ('cloud',*hub.SERVER['KINDS'])
def linked():
 """PerfLimiter's side and ours: older names model processes of DENBOX that began under another limit."""
 return dict(link.view(),busy=bool(job),assistant=lending.view())
hub=__import__('types').SimpleNamespace(**runpy.run_path('models.py'))
firstrun=__import__('types').SimpleNamespace(**runpy.run_path('firstrun.py'))
thismac=runpy.run_path('thismac.py');costly=thismac['costly'];chip={}   # chip: what thismac.py read, once
machine_info={};lengthseen=[None,[]]
def lengths(model,pictures=0):
 """The steps of the memory control for a model. Worked out again only when the model, its test answer or the room for thinking changed."""
 room=int(perf.settings(powermode()[0])['HARBOR_THINK'])
 try:when=os.stat(hub.REGISTRY).st_mtime_ns
 except OSError:when=0
 mark=(json.dumps(model,sort_keys=True,default=str),room,when,pictures)
 if lengthseen[0]!=mark:lengthseen[:]=[mark,budget.steps(model,room,pictures)]
 return lengthseen[1]
def limited(model):
 """The length the owner allows, for chat answers and scheduled tasks. Legal cases, live voice and the agent have lengths of their own."""
 wish=store.prefs.get('memory.tokens')
 return budget.env(lengths(model),wish,store.prefs.get('depth','Auto')) if wish else {}
def edition(model):
 """Which edition of a model a setting was made for: another commit or another file has none of its settings."""
 return str(model.get('commit') or model.get('size') or '')
def computed(model,room,once=None,pictures=0):
 """(what counts, what cannot be used now) for the next answer in this chat (compute.py). Nothing is asked of an engine when nobody set anything."""
 if not model:return {},[]
 chat=profiles.get('chat',room);usual=profiles.get('model',model.get('key'),edition(model))
 return compute.resolve(compute.offers(model,lengths(model,pictures)),compute.shaped(once),chat,usual) if once or chat or usual else ({},[])
def computeview(x):
 """The Compute panel: what this model takes, what is set for the chat and for the model, and what counts without that. do 'set' keeps one of the two; one answer alone is never kept here."""
 pictures=x.get('pictures') if type(x.get('pictures')) is int else 0;v=budgetview(x.get('key'),pictures);app=hub.active();key=x.get('key') or (app or {}).get('key');one=hub.installed().get(key) if isinstance(key,str) else None
 model=hub._record(key,one) if one else app
 if not model or key!=model.get('key'):raise compute.Refused('That model is not on this Mac any more. Choose another one.')
 room=x.get('room');known=onmain(lambda:type(room) is int and db.execute('select project from rooms where id=?',(room,)).fetchone())
 if not known:raise compute.Refused('That chat is not there any more.')
 seeing=max(0,min(pictures,4)) if model.get('kind')=='vision' else 0;offer=compute.offers(model,onmain(lambda:lengths(model,seeing)))
 if x.get('do')=='set':
  scope,values=x.get('scope'),compute.shaped(x.get('values'))
  for f,n in values.items():compute.check(f,n,offer)
  profiles.set(scope,room if scope=='chat' else key,values,'' if scope=='chat' else edition(model))
 mode,why=onmain(powermode);case=(known[0] or '').startswith('Case: ')
 return dict(v,key=key,edition=edition(model),engine=model.get('runtime'),offers=offer,chat=profiles.get('chat',room),usual=profiles.get('model',key,edition(model)),app=onmain(lambda:store.prefs.get('memory.tokens') or ''),mode=mode,why=why,case=case,adapter=model.get('adapter') or None)
def budgetview(key=None,pictures=0):
 """What the memory control shows. key: the model that answers next, as the page shows it (routing.py). pictures: attached to the message in the box. It reads this Mac and, if it is connected, the limit of PerfLimiter; it changes neither."""
 if link.on:link.refresh(5)
 app=hub.active();one=hub.installed().get(key) if isinstance(key,str) and key!=(app or {}).get('key') else None;model=hub._record(key,one) if one else app
 seeing=lambda e:max(0,min(pictures,4)) if type(pictures) is int and e and e.get('kind')=='vision' else 0   # as coordinator.py counts them
 wish,found,loaded=onmain(lambda:(store.prefs.get('memory.tokens'),lengths(model,seeing(model)),bool(job or warm and warm.poll() is None)))
 now=perf.memory();mb=link.mb();room=hub.room(mb);name=lambda e:str(e.get('repo') or e.get('model') or e.get('name') or '').split('/')[-1]
 known=bool(found) and not hub.ENGINE['need'](model,8192,seeing(model))[0].startswith(hub.UNKNOWN)
 state=lambda gb:budget.verdict(gb if known else None,room,now['spare'],loaded);at=budget.pick(found,wish);smaller=None
 if at and state(at['gb']) in ('short','over'):   # a model on this Mac that fits now, the largest of them
  for k,e in hub.installed().items():
   if k==model.get('key') or e.get('state')!='READY' or not hub.ENGINE['own'](e.get('runtime')):continue
   row=hub._record(k,e);gb=budget.pick(budget.steps(row,8192,seeing(row)),wish)['gb']
   if gb<at['gb'] and budget.verdict(gb,room,now['spare'])=='fits' and (not smaller or gb>smaller['gb']):smaller=dict(key=k,name=name(e),gb=gb)
 return dict(model=name(model) if model else None,own=bool(model and hub.ENGINE['own'](model.get('runtime'))),known=known,steps=[dict(s,state=state(s['gb'])) for s in found],
             at=found.index(at) if at else None,room=room,linked=mb is not None,now=now,loaded=loaded,smaller=smaller)
downloads={};download_gate=threading.Lock();hubvault=extends['Vault']();hub.recover()
outgoing=__import__('types').SimpleNamespace(**runpy.run_path('outgoing.py'));asked=[None]   # the cloud answer the owner is being asked about: its words, files and chat
RUNTIME='denbox-runtime/bin/python3'
enough=runpy.run_path('resources.py')['enough'];admit=runpy.run_path('resources.py')['admit']   # the safety limit before a model is loaded
bench=__import__('types').SimpleNamespace(**runpy.run_path('bench.py'))
measuring={}   # while two models are measured: stop (an event), text (what it does now), thread
MEASURES='Two models are being measured. Wait until that has finished, or stop it in Preferences, Models.'
def pair(keys,quick,stop):
 """Measures two models (bench.py). The engine is taken for the whole time, so nothing else answers in between."""
 def tell(t):measuring['text']=t;AppHelper.callAfter(send,{'bench':dict(text=t)})
 awake=None
 try:
  with open('gpu.lock','a') as gate:
   try:fcntl.flock(gate,fcntl.LOCK_EX|fcntl.LOCK_NB)
   except OSError:raise bench.BenchError('The engine is in use. Try again when nothing is running.')
   tell('Getting ready');awake=perf.awake(os.getpid());onmain(cool);have=hub.installed();mb=link.mb();T=hub.TESTED
   def one(k):
    e=have.get(k) or {};mine=e.get('state')=='READY' and e.get('runtime') in ('bundled','llama')
    if not mine:return bench.chosen(k,e,None,None,[],{})
    window=hub.llama()['window'](e) if e['runtime']=='llama' else None
    who,gb=hub.ENGINE['need'](dict(e,key=k,**(dict(context=min(window,bench.CONTEXT)) if window else {})),bench.CONTEXT)   # the figure of the check before an answer, for the context it gets here
    return dict(bench.chosen(k,e,gb*2**30,T['version'](e),T['_files'](e),hub.config_of(e),window),who=who,known=not who.startswith(hub.UNKNOWN))
   models=[one(k) for k in keys];now=perf.measure()
   if None in (now['total'],now['memory']):raise bench.BenchError('The free memory of this Mac could not be read, so nothing was loaded.')
   v=bench.measure(models,bench.machine(VERSION,modenow()['mode']),bench.QUICK if quick else bench.FULL,hub.room(mb),now['total']-now['memory'],perf.measure,tell,RUNTIME,stop=stop,admit=admit,cite=True,**(dict(pause=2,patience=20) if quick else {}))
  bench.keep(v);end=dict(done=True)
 except Exception as e:end=dict(error=str(e) if isinstance(e,bench.BenchError) else 'The measurement ended early (%s). Nothing was kept.'%type(e).__name__)
 finally:
  if awake:awake.terminate();awake.wait()
 def over():measuring.clear();send({'bench':end})
 AppHelper.callAfter(over)
def heavy():return measuring.get('about') or MEASURES
_supported={}
def supported():
 """Model types the bundled runtime can load, asked from the runtime itself once."""
 if not _supported:
  r=subprocess.run([RUNTIME,'-I','modelcheck.py','supported'],capture_output=True,text=True,timeout=120)
  v=json.loads(r.stdout or '{}');_supported.update(lm=set(v.get('lm',[])),vlm=set(v.get('vlm',[])),gguf=hub.ENGINE['present']('llama'))
 return _supported
def probe(key,e,tests):
 """Tests of what a model can do (probes.py), in a process of their own that loads it once. Returns the result of each test that has one, and
 keeps it for this ability alone. If the process ends early, what is missing runs in a new one; a test that has no verdict even as the first
 of its process gets none, and nothing is kept for it. Text comes first: without it the rest is not tried."""
 got={};left=list(tests);as_=lambda w:dict(e,kind='vision') if w=='picture' else e
 def say(what):
  state='SMOKE TEST' if what in ('text','picture') else 'READY'
  if state!='READY':hub.update(key,state=state)
  AppHelper.callAfter(send,{'modelProgress':dict(key=key,state=state,testing=what)})
 while left and hub.installed().get(key) and not quitting.is_set():
  first=left[0];late=[];error=None;code=0;mine=checking[key]
  if mine[1]:
   while job and not quitting.wait(.2):pass
   mine[1]='later'
  try:
   before={w:hub.TESTED['identity'](key,as_(w),True,w) for w in left}   # reads the owner's own model files once, before the engine is taken
   with open('gpu.lock','a') as gate:
    fcntl.flock(gate,fcntl.LOCK_EX)
    if quitting.is_set() or not hub.installed().get(key):break   # it may have waited for a long answer
    if mine[1] and job:continue
    if warm:onmain(lambda:job is warm or cool())   # voice chat keeps a model loaded: never two at once
    rec=hub._record(key,e)
    if e['runtime']=='llama' and not enough(hub.ENGINE['need'](rec,4096,'picture' in left)[1]):rec=hub.shorter(rec)   # it reserves its whole window when it starts. If that is not free, a shorter one holds each of the tests too, as for an answer (coordinator.py)
    try:admit(*hub.ENGINE['need'](rec,4096,'picture' in left))   # the same limit as before an answer; the tests are short
    except RuntimeError as err:got[first]=dict(ok=False,short=True,error=str(err));break
    say(first)
    own=e['runtime']=='omlx';given=json.dumps(rec)   # the owner's oMLX runs in a process of its own, as for an answer
    p=mine[0]=subprocess.Popen([*(['./q4run'] if own else [RUNTIME,'-I']),'modelcheck.py','probe',','.join(left),e['path'],*([given] if own or e['runtime']=='llama' or e.get('adapter') else [])],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,start_new_session=True,env={**os.environ,'HARBOR_MODEL':given} if own else None)
    if quitting.is_set() or mine[1]=='gave way':p.kill()
    stop=lambda:(late.append(1),p.kill());clock=threading.Timer(900,stop);clock.start()
    try:
     for line in p.stdout:
      try:v=json.loads(line)
      except ValueError:continue
      if not isinstance(v,dict):continue   # a line that is no result: a library warns about a large model this way
      what=v.pop('what',None)
      if not left or what!=left[0]:   # only the test that was running can have a result
       error=v.get('error')
       if error and left[:1]==['text'] and not v.get('broke'):hub.TESTED['record'](key,e,before['text'],v)   # it cannot even be loaded: that is a failed test
       break
      clock.cancel();got[what]=v;left.pop(0)
      if (what=='text' or 'why' in v) and not v.get('broke'):hub.TESTED['record'](key,dict(as_(what),kind=v.get('kind') or e.get('kind')),before[what],v)
      if v.get('kind')=='text' and 'picture' in left:left.remove('picture')   # it has no picture part
      if left:say(left[0]);clock=threading.Timer(900,stop);clock.start()
    finally:
     clock.cancel()
     try:code=p.wait(1 if left else 30)   # how it ended by itself
     except subprocess.TimeoutExpired:pass
     p.kill();p.wait();p.stdout.close()
  except Trouble as err:error=str(err)   # the window did not answer
  except OSError as err:error='The built-in runtime could not start (%s). Download DENBOX AI again.'%(err.strerror or err)
  except ValueError:pass
  if left and mine[1]=='gave way':
   if e['runtime']=='omlx':break   # only a press of the button starts this one
   continue
  if left and left[0]==first:   # nothing came for it
   got[left.pop(0)]=dict(ok=False,error='The test took longer than 15 minutes. This Mac may not have enough memory for this model.' if late else error or (health.gone(code) if code<0 and p not in stopped else 'The model check stopped unexpectedly.'))
  if 'text' in got and not got['text'].get('ok'):break
 return got
def abilities(key):
 """The tests of a model that can be used already. A question goes first: see giveway()."""
 if e:=hub.installed().get(key):checking[key][1]='later';probe(key,dict(e,key=key),('structured','tools','controls'))
def controltest(key,what='controls'):
 """The button "Test it now": the four questions about controls for the model in the owner's oMLX, or (commands) the twelve small tasks for DENBOX CompControl for any model that DENBOX runs. Returns what to say. Nothing else calls it."""
 e=hub.installed().get(key)
 if not e or not hub.ENGINE['own'](e.get('runtime')) or what=='controls' and e['runtime']!='omlx':return 'That model is tested in Preferences, Models.'
 if job or talk or agent.busy():return 'Wait until the current answer or task has finished.'
 if not hub.TESTED['identity'](key,e)['version']:return 'The version of '+('your oMLX' if e['runtime']=='omlx' else 'the engine')+' cannot be read, so a result could not be kept. Nothing was tested.'
 mine=[None,'later']
 if checking.setdefault(key,mine) is not mine:return 'This test is already running.'
 try:got=probe(key,dict(e,key=key),(what,)).get(what)
 finally:
  gone=mine[1]=='gave way';checking.pop(key,None);AppHelper.callAfter(send,{'modelProgress':dict(key=key,state='READY')})
 if got is None:return 'The test ended without a result'+(', because you asked something meanwhile.' if gone else '.')+' Press the button again to test it.'
 if 'why' not in got:return 'Not tested. '+(got.get('error') or 'The test ended without a result.')
 if what=='commands':return 'Passed. This model can do tasks with DENBOX CompControl.' if got.get('ok') else 'Failed: '+got['why']+' It cannot start tasks with DENBOX CompControl. Chats still work.'
 return 'Passed. This model can work with controls.' if got.get('ok') else 'Failed: '+got['why']+' It can no longer start tasks in Mac apps or on the web. Chats still work.'
checking={}   # models being tested: key → [the process that tests it now, 'later' if a question goes before it, 'gave way' once one did]
def giveway():
 """Somebody asked a question. Tests that can wait end now, without a result, and run again after the answer."""
 for c in list(checking.values()):
  if c[1]=='later':c[1]='gave way';quell(c[0],1)
def endtest(key=None):
 """Ends the test of one model, or of all."""
 for k,c in list(checking.items()):
  if key in (None,k):stopped.add(c[0]);quell(c[0],1)
def endmeasure():
 """Ends the measurement of two models, if one runs. Its engines are gone when this returns, or shortly after."""
 if measuring:measuring['stop'].set();measuring['thread'].join(3)
def smoke(key,again=False):
 """Tests a model, once at a time: a second click changes nothing. again: somebody asked for it, so a picture part that was left out is tried once more."""
 mine=[None,'']
 if checking.setdefault(key,mine) is not mine:return
 try:
  if again:hub.pair(key)
  while trial(key):pass
 finally:checking.pop(key,None)
def trial(key):
 """LOADING, SMOKE TEST, then READY only after the model really answered on this Mac. Pictures are on only after their own test. Answers as
 data and tools are tested, with the model loaded once more, while it can already be used; a failure there changes nothing but what the record says about them.
 Returns True if it has to be tested once more."""
 hub.repair(key);e=hub.installed().get(key)
 if not e:return
 e=dict(e,key=key);hub.update(key,state='LOADING');AppHelper.callAfter(send,{'modelProgress':dict(key=key,state='LOADING')})
 got=probe(key,e,('text','picture'));v=got.get('text') or dict(ok=False);eye=got.get('picture')
 if short:=next((r['error'] for r in got.values() if r.get('short')),''):   # not tested is not failed: it can be tried again when there is room
  state='READY' if e.get('state')=='READY' else 'INSTALLED';hub.update(key,state=state,error=None if state=='READY' else short)
  return AppHelper.callAfter(send,{'modelProgress':dict(key=key,state=state,message=short,tight=True)}) or e.get('first') and AppHelper.callLater(60,goon)
 if quitting.is_set() or not hub.installed().get(key):return   # ended by Quit, or deleted meanwhile: that says nothing about the model
 off=v.get('unpaired') or eye and not eye.get('ok') and (eye.get('why') or eye.get('error') or eye.get('unpaired') or 'The picture test did not finish.')
 if off:
  hub.unpair(key,off)
  if e['runtime']=='llama':return True   # once more, without the picture part
 if v.get('ok'):
  hub.update(key,state='READY',check=v,error=None,first=None,**(dict(kind='text') if off or not eye else dict(kind='vision',blind=None,unpaired=None)))
  if (hub.active() or {}).get('key')==key:hub.set_active(key)   # the workers read whether it takes pictures
  health.record('model_ready',key.split('@')[0])
  if e.get('first'):
   # The model of the first start answers from now on, unless one was chosen meanwhile or it is not known which was (trouble).
   # A choice that was already lost when the button was pressed (over) is replaced: that is what the button was pressed for.
   if not hub.active() and hub.trouble() in ('',e.get('over')):hub.set_active(key)
  AppHelper.callAfter(answerwaiting)   # a question that waited goes before the tests below
  abilities(key)
 else:
  hub.update(key,state='FAILED',error=v.get('error') or v.get('why') or 'It loaded but did not give a usable answer.',check=v);health.record('model_failed',key.split('@')[0])
 AppHelper.callAfter(send,{'modelProgress':dict(key=key,state=(now:=hub.installed().get(key,{})).get('state'),message=now.get('error'),check=v)});AppHelper.callAfter(answerwaiting)
suggested=[]   # the recommended models as last checked, so a new memory limit needs no new request
def servertoken(kind):
 """The key of another AI program, if the owner gave one. It is kept in the Keychain."""
 try:return hubvault.get('server.'+kind) or ''
 except Exception:return ''
def begun():
 """The model of the first start that is not ready yet, or None. goes: it goes on by itself, so nobody is told to press anything."""
 v=firstrun.waiting(hub.registry())
 if not v:return None
 goes=firstrun.goes_on(v) if not boot['safe'] else '';dear=costly() if goes=='resume' and v['key'] not in downloads else '';return dict(v,goes=bool(goes) and not dear,dear=dear)
def offered(skip=()):
 """The model behind the one button for somebody who has none. Known here; nobody is asked."""
 if not chip:chip.update(thismac['chip']())
 try:memory,room=hub.memory_gb(),hub.room(link.mb())/2**30
 except (OSError,ValueError):memory=room=None
 try:free=shutil.disk_usage(hub.ROOT if hub.ROOT.exists() else '.').free
 except OSError:free=None
 o=firstrun.easy(hub.RECOMMENDED,dict(chip,memory=memory,room=room,free=free),hub.registry(),skip)
 return dict(o,about=auto['larger'][o['repo']],auto=False,soon=False) if o and o['repo'] in auto['larger'] else o
# The model comes by itself once a message was sent that nothing can answer. The line above the message box says so before (firstrun.js, autoSay).
auto=dict(busy=False,lost=False,error='',larger={},skip=[],turn=1,key=None,flown=False)   # lost: there is no connection, or the sentence why there is none. turn: goes up when a start is called off, so that an answer still under way does nothing. key: what it began. larger: repository -> its real size, when that is more than was said
def usable():return any(v.get('state') in ('READY','INSTALLED','LOADING','SMOKE TEST') for v in hub.installed().values())
def flying():
 """Flight mode for the page. What is still connected is looked at again as soon as it is closed."""
 v=flights.look();ways=v['left']
 if ways and not flying.waits:
  flying.waits=True
  def then():flights.gone(ways);flying.waits=False;flightnews()
  threading.Thread(target=then,daemon=True).start()
 return dict(v,left=[flights.WAYS[w] for w in ways],groups=[(g,name) for g,(name,_) in flights.GROUPS.items()])
flying.waits=False
flightitem=[]   # its line in the menu
def flightnews():
 """Tells the page and the menu, also when it was turned in a terminal."""
 v=flying()
 def show():
  for i in flightitem:i.setState_(A.NSControlStateValueOn if v['on'] and not v['left'] else A.NSControlStateValueMixed if v['on'] else A.NSControlStateValueOff)
  send({'flight':v})
 AppHelper.callAfter(show)
def visit(url):
 """Opens a web address in the owner's browser, unless flight mode is on."""
 if flights.refused('D15'):send({'notice':str(flights.Grounded('D15'))});return False
 A.NSWorkspace.sharedWorkspace().openURL_(A.NSURL.URLWithString_(url));return True
def refrain(o):
 """Why a message does not start the download o of offered() by itself, as a word for the page; '' if it does."""
 if usable():return 'have'
 if store.prefs.get('auto.off') in ('1','2'):return {'1':'off','2':'deleted'}[store.prefs['auto.off']]   # somebody canceled it, or deleted the only model
 if flights.refused('D3'):return 'flight' if flights.state()['on'] else 'stopped'
 if auto['flown']:return 'flown'
 if boot['safe']:return 'safe'
 if away():return 'away'
 if not o or o['short'] or o['doubt']:return 'room'
 if o['repo'] in auto['larger']:return 'larger'
 if not o['auto']:return 'room'
 if auto['error']:return 'error'
 return 'dear' if costly() else ''
def away():
 """Whether a model was chosen and is not there now: its disk is not connected, its folder is gone, another program was disconnected, or the record cannot be read."""
 if hub.trouble():return True
 try:return json.loads(hub.ACTIVE.read_text()).get('runtime')=='none'
 except (OSError,ValueError,AttributeError):return False
def autostart():
 """A question waits and nothing can answer it: the model chosen for this Mac is downloaded, once, unless something speaks against it. Runs after a
 message was sent and again every 20 seconds (tick), so it begins when the connection is back or no longer costs money, and never twice."""
 if auto['busy'] or quitting.is_set() or downloads or checking or measuring or hub.active() or begun():return
 if not any(not store.waits(r)['why'] for r,_ in store.waiting()):auto.update(lost=False,flown=False);return
 if flights.refused('D3'):auto['flown']=True   # after flight mode nothing begins by itself: the owner presses the button
 o=offered(auto['skip'])
 if refrain(o):
  if auto['lost']:auto.update(lost=False);send({'autoChanged':1})   # there is a connection again, but not one to begin over: the line says so
  return
 auto.update(busy=True);store.setting('setup.done','1')
 modelhub(dict(op='download',repo=o['repo'],about=o['about'],because=o['because'],first=True,skip=list(auto['skip']),auto=auto['turn']))
def autoclaim(turn,d):
 """On the main thread, when huggingface.co has answered: the download begins only if nobody canceled meanwhile and a question still waits."""
 if auto['turn']!=turn or store.prefs.get('auto.off') in ('1','2') or not any(not store.waits(r)['why'] for r,_ in store.waiting()):return False
 downloads[d.key]=d;auto['key']=d.key;return True
def calloff():
 """The start by itself that still asks huggingface.co does nothing any more, and makes room at once."""
 auto.update(lost=False,busy=False,turn=auto['turn']+1);downloads.pop('…',None)
def nomore():
 """Somebody said no to the model that comes by itself, so another one does not either. Kept in memory as well: the disk may be too full to write it down."""
 store.prefs['auto.off']='1'
 try:store.setting('auto.off','1')
 except sqlite3.Error:pass
def autocancel():
 """Cancel before there is a download: while it waits for a connection, or while huggingface.co is asked."""
 nomore();calloff();d=downloads.get(auto['key'])
 if d:d.pause('canceled')
def autoend(lost=False,error='',larger=None,skip=''):
 """How the start by itself went. Without a connection it is tried again at the next tick; a model that cannot be used here is passed over."""
 auto.update(busy=False,lost=lost,error=error)
 if larger:auto['larger'].update(larger)
 if skip:auto['skip'].append(skip);autostart()   # after an error refrain() stops it
 send({'autoChanged':1})
def goon(wait=5):
 """After a start of the app, the setup that somebody began goes on by itself: the download, the check, the test answer. Not in safe mode, and not
 when they pressed Pause. Without a connection it is tried again, less and less often. Over a phone or in Low Data Mode it waits for another network, and without room for the test answer until there is some."""
 v=begun();what=firstrun.goes_on(v)
 if not what or boot['safe'] or quitting.is_set():return
 if what!='check' and flights.refused('D3'):grounded(v['key']);return
 if downloads or checking or measuring:   # something else is at work: looked at again in a minute, by one timer only
  if not getattr(goon,'later',False):
   def again():goon.later=False;goon(wait)
   goon.later=True;AppHelper.callLater(60,again)
  return
 if v['dear']:send({'modelProgress':dict(key=v['key'],state='PAUSED',dear=v['dear'],done=received(v['key']),total=v.get('size') or 0)});AppHelper.callLater(60,goon);return
 if what=='check' and v.get('error') and not enough(hub.ENGINE['need'](hub.shorter(hub._record(v['key'],v)),4096,True)[1]):AppHelper.callLater(60,goon);return   # there was no room for the test answer, and there is none yet
 modelhub(dict(op=what,key=v['key'],goon=wait))
def grounded(key):
 """Flight mode stands in the way of a download that was begun: it is paused as if somebody had pressed Pause, so it goes on only after a press."""
 hub.update(key,held=True);send({'modelProgress':dict(key=key,state='PAUSED',done=received(key),total=(hub.registry().get(key) or {}).get('size') or 0)})
def received(key):at=hub.STAGING/key;return sum(f.stat().st_size for f in at.rglob('*') if f.is_file()) if at.is_dir() else 0
def lost(key,wait,why=True):
 """The connection is missing when the setup wants to go on. why: a sentence, if more is known than that."""
 if not (e:=begun()) or e['key']!=key or not firstrun.goes_on(e):return
 send({'modelProgress':dict(key=key,state='DOWNLOADING',lost=why,done=received(key),total=e.get('size') or 0)})
 AppHelper.callLater(wait,goon,min(60,wait*2))
def modelhub(x):
 """Preferences, Models and the first-run setup. Network and disk work runs off the main thread."""
 op=x.get('op');rid=x.get('id')
 def reply(v):AppHelper.callAfter(send,{'dev':{'id':rid,'ok':v}})
 def ended(**k):AppHelper.callAfter(lambda:autoend(**k) if x['auto']==auto['turn'] else None)   # one that was called off says nothing
 def fail(e):
  if x.get('auto'):return ended(error=str(e))   # nobody pressed anything: the line above the message box says it
  AppHelper.callAfter(send,{'dev':{'id':rid,'error':str(e) or 'That did not work.'}})
 def token():
  try:return hubvault.get('huggingface') or None
  except Exception:return None
 def listing():
  have=hub.installed();a=hub.active();first=begun();tight=first and first.get('state')=='INSTALLED' and first.get('error')   # no room for its test answer: a smaller one is offered beside it
  if not machine_info:
   machine_info.update(chip=health.sysctl('machdep.cpu.brand_string'),architecture=os.uname().machine)
  return dict(machine_info,installed=[dict(v,key=k,tested=hub.TESTED['look'](k,v)) for k,v in have.items()],active=a,trouble=hub.trouble(),route=onmain(shownroute),downloads=[dict(key=k,state='DOWNLOADING',done=d.done,total=d.total) for k,d in list(downloads.items()) if d],
              memory=round(hub.memory_gb()),free=round(shutil.disk_usage('.').free/1e9),first=first,easy=None if a or tight and first.get('repo') not in firstrun.FACTS else (o:=offered([first['repo']] if tight else auto['skip'])),bare=not hub.ACTIVE.exists(),short=firstrun.SHORT,dear='' if a else costly(),auto=None if a else dict(why=refrain(o),lost=auto['lost'],busy=auto['busy'],error=auto['error']),servers=[dict(s,token=bool(s['key'] and s['address'] and servertoken(s['kind']))) for s in map(hub.SERVER['state'],hub.SERVER['KINDS'])],token=bool(token()),consent=store.prefs.get('cloud.consent')=='1',
              paused=[dict(v,key=k) for k,v in hub.registry().items() if isinstance(v,dict) and v.get('state') in ('PAUSED','FAILED') and not (hub._folder(v) and hub._folder(v).is_dir())])
 def fitted(context=None):
  """The memory every known model needs against the limit that applies now, also noted on the recommended ones."""
  mb=link.mb();context=context or store.prefs.get('hub.context');now=hub.fits(int(context) if str(context).isdecimal() else None,mb)
  for r in suggested:r['fit']=now.get(r['repo'])
  return now,mb
 def judge(i,cfg):
  """Whether a model can be used here, with the memory limit that applies now. Its size and config are kept for the estimate."""
  i.update(hub.trim(i,cfg));hub.look(i,cfg);return hub.compatibility(i,supported(),cfg,link.mb())
 def start_download(place):   # place: what is reserved in `downloads` for it
  repo=str(x.get('repo',''));say=(firstrun.FACTS.get(repo) or {}).get('say') or 'this model'
  phone=not (x.get('auto') or x.get('goon') or x.get('task')) and costly()   # pressed while on a phone: then that is what was wanted. A task that was sent is no such press # works
  try:i=hub.tested(repo,x.get('commit') or None,token(),say)
  except hub.NotTested as e:   # nothing begins by itself instead: the sentence, and a button for the next one
   why=str(e)
   if x.get('auto'):return ended(error=why,skip=repo)
   if x.get('first') is not True:raise
   auto['skip'].append(repo);return reply(dict(refused=why,gone=True,easy=offered([*(str(r) for r in x.get('skip') or []),repo])))
  if x.get('variant'):i=hub.pick(i,str(x['variant']),supported(),link.mb())   # one GGUF model of the repository
  else:
   st,why,kind=judge(i,hub.config(i))
   if st!='supported':
    why=' '.join(why) or 'This model cannot be used.'
    if x.get('auto'):return ended(skip=i['repo'])
    return reply(dict(refused=why,easy=offered([*(str(r) for r in x.get('skip') or []),i['repo']]))) if x.get('first') is True else fail(why)
   i['kind']=kind
  if (hub.installed().get(hub._key(i['repo'],i['commit'],i.get('variant'))) or {}).get('state','FAILED')!='FAILED':raise hub.HubError('This model is already on this Mac.')   # it goes on answering
  about=x.get('about')
  if type(about) in (int,float) and i['size']>about*1.2:
   if x.get('auto'):return ended(larger={i['repo']:i['size']})
   return reply(dict(larger=i['size']))   # more than the first screen said: the owner decides again
  def emit(v):
   over=v['state'] in ('INSTALLED','FAILED','PAUSED','CANCELED','BUSY')
   if over:downloads.pop(v['key'],None)   # before the page hears of it: what it asks or a person presses then finds the place free
   AppHelper.callAfter(send,{'modelProgress':v})
   if over:
    if v['state']=='INSTALLED':threading.Thread(target=smoke,args=(v['key'],),daemon=True).start()
    if v['state']=='PAUSED' and mine:AppHelper.callAfter(goon)   # not pressed: then it says why it waits, and goes on when it can
  mine=x.get('first') is True or bool((hub.registry().get(hub._key(i['repo'],i['commit'],i.get('variant'))) or {}).get('first'))
  d=hub.Download(i,emit,token(),patient=mine,dear=costly if mine and not phone else None)
  dear=d.dear and d.dear()   # huggingface.co has just answered, so there is a connection now. Before, there was perhaps none, and nothing to ask macOS about
  if x.get('auto') and (dear or not onmain(lambda:autoclaim(x['auto'],d))):return ended()
  if x.get('first') is True and not x.get('auto'):onmain(lambda:(store.setting('auto.off','0'),auto.update(error='',larger={},flown=False)))   # pressed: what was canceled before does not count any more
  try:
   with download_gate:   # Pause and Cancel find all of this or, before it, only the row in the list
    row=hub.registry().get(x.get('row'));off=x.get('row') and (not isinstance(row,dict) or row.get('held'))   # one of them was pressed while huggingface.co was asked
    if not off:downloads[d.key]=d;downloads.pop(place,None)
    if x.get('first') is True:
     best=offered(auto['skip']);hub.update(d.key,because=best['because'] if best and best['repo']==i['repo'] and best['auto'] else None)
     if (was:=begun()) and was['key']!=d.key:hub.update(was['key'],first=None)
     if hub.trouble() and hub.chosen()==d.key:hub.ACTIVE.unlink(missing_ok=True)   # the same model again: it answers after its test, not as soon as its folder is back
     hub.update(d.key,state='DOWNLOADING',first=True,held=None,over=hub.trouble() or None,repo=i['repo'],commit=i['commit'],size=i['size'])   # known from the start, so Try again works after any failure
  except OSError:downloads.pop(d.key,None);raise   # a full disk: nothing has begun
  if off:return reply(listing())
  health.record('model_download',i['repo'])
  if dear:d.pause()   # it waits as after a lost connection, and the line says why (goon)
  reply(dict(key=d.key,size=i['size']));threading.Thread(target=d.run,daemon=True).start()
  if x.get('auto'):ended()
 def work():
  nonlocal op
  try:
   if measuring and op in ('download','resume','check','import','remove','measure'):fail(heavy())
   elif op=='list':reply(listing())
   elif op=='firstrun':   # known here; nobody is asked
    t=hub.TESTED;rows=t['_read'](t['SHIPPED'])['rows']
    free=shutil.disk_usage(hub.ROOT if hub.ROOT.exists() else '.').free
    proof=lambda name,kind:firstrun.proof(rows,name,t['version'](dict(runtime='bundled',kind=kind)),t['PROBE']['text'])
    reply(dict(listing(),available=free,purposes=firstrun.choices(hub.RECOMMENDED,hub.memory_gb(),hub.room(link.mb()),free,proof,[v.get('repo') for v in hub.installed().values() if v.get('state')!='FAILED'])))
   elif op=='measured':reply(dict(rows=[bench.view(v) for v in bench.results()],running=measuring.get('text')))
   elif op=='measure':
    keys=[str(k) for k in x.get('keys') or []]
    if len(keys)!=2 or keys[0]==keys[1]:return fail('Choose two different models.')
    def begin():
     if measuring:raise bench.BenchError(heavy())
     if job or talk or agent.busy() or downloads or checking:raise bench.BenchError('Wait until the answer, voice chat, agent task, download or model test has finished.')
     stop=threading.Event();t=threading.Thread(target=pair,args=(keys,x.get('quick') is True,stop),daemon=True)
     try:
      with repairs.alone():measuring.update(stop=stop,text='Getting ready',thread=t)
     except fixes['Trouble'] as e:raise bench.BenchError(str(e))
     t.start()
    onmain(begin);reply({})
   elif op=='lab':
    try:reply(labdo(x))
    except labbad as e:fail(e)
   elif op=='measureStop':
    if measuring:measuring['stop'].set()
    reply({})
   elif op=='recommend':
    out=[]
    available=shutil.disk_usage(hub.ROOT if hub.ROOT.exists() else '.').free
    for r in hub.RECOMMENDED:
     try:
      i=hub.details(r['repo']);cfg=hub.config(i);st,why,kind=judge(i,cfg)
      out.append(dict(r,commit=i['commit'],size=i['size'],need=hub.estimate(i,cfg),status=st,reasons=why,kind=kind,license=i['license'],storage=hub.download_space(i['size'],available)))
     except hub.HubError as e:out.append(dict(r,status='unknown',reasons=[str(e)]))
    suggested[:]=out;fitted()
    reply(dict(listing(),recommended=out,available=available,preferred=hub.recommended_repo(out,hub.memory_gb())))
   elif op=='fit':
    if x.get('read'):link.refresh(5)
    now,mb=fitted(x.get('context'))
    reply(dict(fits=now,room=hub.room(mb),link=linked(),preferred=hub.recommended_repo(suggested,hub.memory_gb())))
   elif op=='search':
    # Without the token: what the owner looks for is not tied to their account
    reply(hub.catalog(str(x.get('text',''))[:80],str(x.get('kind','')),str(x.get('sort','downloads')),int(x.get('page',0)),str(x.get('form','mlx')),link.mb()))
   elif op=='details':
    i=hub.details(str(x.get('repo','')));cfg=hub.config(i);st,why,kind=judge(i,cfg)
    try:card=hub.readme(i['repo'],i['commit'])
    except hub.HubError:card=''
    config=cfg if isinstance(cfg,dict) else {}
    nested=config.get('text_config') or {}
    context=config.get('max_position_embeddings') or (nested.get('max_position_embeddings') if isinstance(nested,dict) else None)
    known=all(f['size'] is not None for f in i['download']) and any(f['name'].endswith('.safetensors') for f in i['download'])
    free=shutil.disk_usage(hub.ROOT if hub.ROOT.exists() else '.').free;have=hub.installed();mine=have.get(hub._key(i['repo'],i['commit']));kinds=hub.variants(i,supported(),link.mb(),free);known_here=hub.registry()
    for v in kinds:k=hub._key(i['repo'],i['commit'],v['id']);v.update(here='installed' if k in have else 'paused' if (known_here.get(k) or {}).get('state') in ('PAUSED','FAILED') else 'downloading' if k in downloads else '',tested=hub.TESTED['look'](k,have[k])['text'] if k in have else None)
    reply(dict(i,files=i['download'],size=i['size'] if known else None,status=st,reasons=why,kind=kind,
               need=hub.estimate(i,config) if config and known else None,context=context if type(context) is int and context>0 else i['context'],card=card[:20000],
               variants=kinds,storage=hub.download_space(i['size'],free) if known else None,here=mine.get('state') if mine else None,tested=hub.TESTED['look'](hub._key(i['repo'],i['commit']),mine)['text'] if mine else None))
   elif op=='download':
    mine='…' if x.get('auto') else '… '   # two names, so that a start by itself that was called off frees only its own place
    with download_gate:
     if x.get('first') is True and not x.get('auto') and list(downloads)==['…']:onmain(calloff)   # a press goes before a start by itself
     if downloads:return fail('One download at a time. Wait for the current one or pause it.')
     downloads[mine]=None   # reserved while the model details are fetched, so a second click cannot start another
    try:start_download(mine)
    finally:downloads.pop(mine,None)
   elif op in ('pause','cancel','discard'):
    key=str(x.get('key'))
    with download_gate:
     d=downloads.get(key);e=hub.registry().get(key);e=e if isinstance(e,dict) else {}
     if op!='pause' and e.get('first'):onmain(nomore)
     if d:d.pause('paused' if op=='pause' else 'canceled')
     elif op!='pause':hub.discard(key)
     try:
      if e and (d or op=='pause'):hub.update(key,**(dict(held=True) if op=='pause' else dict(ends=True)))   # also when DENBOX ends before it has stopped: it does not go on by itself (goes_on, recover)
     except OSError:pass   # a full disk: it stops all the same
    if op=='pause' and not d:AppHelper.callAfter(send,{'modelProgress':dict(key=key,state='PAUSED')})   # it was waiting for a connection
    reply(listing())
   elif op=='autooff':onmain(autocancel);reply(listing())
   elif op=='resume':
    e=hub.registry().get(x.get('key'))
    if not isinstance(e,dict):return fail('Nothing to resume.')
    if not (e.get('repo') and e.get('commit')):return fail('This download did not start, so there is nothing to resume. Discard it and download the model again.')
    if e.get('held') and not x.get('goon'):hub.update(str(x['key']),held=None)   # pressed: from now on it goes on, until Pause or Cancel is pressed again
    x.update(repo=e['repo'],commit=e['commit'],variant=e.get('variant'),row=str(x['key']));op='download';return work()   # the same revision and files, never newer ones
   elif op=='check':
    if x.get('first') is True and not hub.active() and hub.installed().get(str(x.get('key'))):hub.update(str(x['key']),first=True)   # a model that is here and was never tried
    if not x.get('goon') and hub.registry().get(str(x.get('key')),{}).get('cut'):hub.update(str(x['key']),cut=None)
    smoke(str(x.get('key')),not x.get('goon'));reply(listing())
   elif op=='controls':says=controltest(str(x.get('key')),'commands' if x.get('what')=='commands' else 'controls');reply(dict(listing(),notice=says))
   elif op=='use':
    if job:return fail('Wait until the current answer has finished.')
    mine=(hub.registry().get(str(x.get('key'))) or {}).get('personal')
    if mine:
     try:lab.activate(mine)   # so that there is a way back
     except labbad as e:return fail(e)
    else:hub.set_active(str(x.get('key')))
    onmain(cool);reply(listing());AppHelper.callAfter(answerwaiting)
   elif op=='remove':
    if job:return fail('Wait until the current answer has finished.')
    if (hub.registry().get(str(x.get('key'))) or {}).get('personal'):return fail('This is a personal version. Retire or delete it in Model Lab.')
    mine=hub.registry().get((hub.active() or {}).get('key')) or {}   # a personal version is this model and some numbers more
    if mine.get('personal') and samefolder(mine,hub.installed().get(str(x.get('key')))):return fail('A personal version of this model answers now. Go back to the version before it in Model Lab first.')
    was=hub.remove(str(x.get('key')));endtest(str(x.get('key')))
    if not usable():onmain(lambda:store.setting('auto.off','2'))   # the next message does not bring back what was just deleted
    reply(dict(listing(),notice='That was the model in use. No model is chosen now: pick another before sending a message.' if was else None))
   elif op=='routes':reply(onmain(lambda:routes.all(dev.root)))
   elif op=='route':
    try:onmain(lambda:routes.set(x.get('scope'),x.get('task'),x.get('model')))
    except ValueError as e:return fail(e)
    reply(listing())
   elif op=='import':
    def pick():
     panel=A.NSOpenPanel.openPanel();panel.setCanChooseFiles_(True);panel.setAllowedFileTypes_(['gguf']);panel.setCanChooseDirectories_(True);panel.setMessage_('Choose an MLX model folder, a GGUF file, or a folder with all parts of a GGUF model.')
     return str(panel.URL().path()) if panel.runModal()==A.NSModalResponseOK else None  # model folder or file
    folder=doctorlast[1] if x.get('again') else testpick() if TEST_FOLDERS else onmain(pick)   # again: the folder of the report, not one the page names
    if not folder:return reply(listing())
    doctorlast[1]=folder
    try:key=hub.import_folder(folder,supported(),link.mb())
    except hub.DoctorBlocked as e:
     doctorlast[0]=e.report;return reply(dict(listing(),doctor=dict(e.report,adding=True)))
    except OSError as e:return fail('The model could not be added: %s Nothing in its folder was changed.'%('this Mac has no free space left. Free some, then try again.' if store.diskfull(e) else (e.strerror or 'its record could not be written')+'.'))
    if x.get('first') is True and not hub.active():
     if (was:=begun()) and was['key']!=key:hub.update(was['key'],first=None)
     hub.update(key,first=True)
    doctorlast[0]=None;smoke(key);e=hub.installed().get(key) or {}
    reply(dict(listing(),doctor=False,notice='The model was added and answered its test on this Mac.' if e.get('state')=='READY' else 'The files are complete, but the test on this Mac failed. The reason is in the list. The model is not used.'))
   elif op=='doctor':
    # Checks a folder without importing it: read only, nothing from the folder runs, nothing leaves the Mac.
    def pick():
     panel=A.NSOpenPanel.openPanel();panel.setCanChooseFiles_(True);panel.setAllowedFileTypes_(['gguf']);panel.setCanChooseDirectories_(True);panel.setPrompt_('Check')
     return str(panel.URL().path()) if panel.runModal()==A.NSModalResponseOK else None
    folder=doctorlast[1] if x.get('again') else testpick() if TEST_FOLDERS else onmain(pick)
    if not folder:return reply({})
    doctorlast[1]=folder;doctorlast[0]=hub.doctor()['inspect'](folder,supported(),hub.memory_gb(),shutil.disk_usage('.').free,hub.room(link.mb())/2**30);reply(dict(doctor=doctorlast[0]))
   elif op=='doctorSave':
    if not doctorlast[0]:return fail('Check a model folder first.')
    text=hub.doctor()['markdown'](doctorlast[0])
    def ask():
     panel=A.NSSavePanel.savePanel();panel.setNameFieldStringValue_('DENBOX compatibility report.md')
     return str(panel.URL().path()) if panel.runModal()==A.NSModalResponseOK else None
    path=testpick() if TEST_FOLDERS else onmain(ask)
    if not path:return reply({})
    try:pathlib.Path(path).write_text(text)
    except OSError as e:return fail('The report could not be saved (%s). Nothing was written.'%(e.strerror or e))
    reply(dict(notice='Report saved. It names files only inside the model folder and holds no chats, paths or tokens.'))
   elif op=='token':
    t=str(x.get('token','')).strip()
    if not t:hubvault.drop('huggingface');onmain(lambda:store.setting('cloud.consent','0'));return reply(listing())   # an answer that is running sends nothing more (outgoing.py, gate)
    if not re.fullmatch(r'hf_[A-Za-z0-9]{20,80}',t):return fail('That does not look like a Hugging Face access token (it starts with hf_).')
    try:who=json.load(hub._get(hub.HUB+'/api/whoami-v2',t))
    except hub.HubError as e:return fail(str(e))
    hubvault.put('huggingface',t);reply(dict(listing(),user=who.get('name')))
   elif op=='cloudmodels':
    q=urllib.parse.urlencode(dict(inference_provider='all',pipeline_tag='text-generation',sort='trendingScore',limit='30',search=str(x.get('text',''))[:80]))
    reply(dict(rows=[dict(repo=d.get('id'),downloads=d.get('downloads'),likes=d.get('likes')) for d in hub._json(hub.HUB+'/api/models?'+q,token())]))
   elif op=='cloudproviders':reply(dict(providers=hub.providers(str(x.get('model','')),token())))
   elif op=='usecloud':
    if not token():return fail('Add your Hugging Face token first.')
    if store.prefs.get('cloud.consent')!='1':return fail('Confirm how cloud answers work first.')
    if job or talk or agent.busy():return fail('Something is being answered with the model on this Mac. Wait for it or stop it, then choose a cloud model.')
    m=str(x.get('model',''))
    if not re.fullmatch(r'[A-Za-z0-9._-]+/[A-Za-z0-9._-]+(:[a-z0-9-]+)?',m):return fail('Not a model name.')
    if outgoing.unnamed(dict(runtime='cloud',model=m)):return fail('Choose which company runs this model. The text would go there.')
    hub.set_active(cloud=dict(model=m,provider='Hugging Face Inference Providers'));onmain(cool);reply(listing())
   elif op=='serverconnect':   # only after the owner pressed Connect, and only the address they typed
    kind=str(x.get('kind'))
    given=str(x.get('token') or '').strip()
    try:
     v=hub.SERVER['connect'](kind,x.get('address'),x.get('confirm') is True,given)
     try:hubvault.put('server.'+kind,given) if given else hubvault.drop('server.'+kind)   # a key belongs to the connection it was entered for, never to another address
     except Exception:hub.SERVER['forget'](kind);return fail('The key could not be saved in your Keychain, so the connection was not made.')
     reply(v)
    except hub.SERVER['Elsewhere'] as e:reply(dict(confirm=str(e)))
   elif op=='servermodels':
    c=hub.SERVER['connections']().get(x.get('kind'))
    if not c:return fail('Connect to the program first.')
    l=hub.SERVER['link'](x['kind'],c['address'],servertoken(x['kind']));reply(dict(version=l.version(),models=l.models()))
   elif op=='serverforget':
    if job:return fail('Wait until the current answer has finished.')
    if x.get('kind') not in hub.SERVER['KINDS']:return fail('Unknown program.')
    was=hub.forget_server(x['kind']);hubvault.drop('server.'+x['kind']);reply(dict(listing(),notice='That program was answering. No model is chosen now: pick another before sending a message.' if was else None))
   elif op=='useserver':
    if job or talk or agent.busy():return fail('Something is being answered with the model DENBOX AI runs itself. Wait for it or stop it, then choose this one.')
    kind=str(x.get('kind'));hub.set_active(server=hub.SERVER['choose'](kind,x.get('model'),servertoken(kind)));onmain(cool);reply(listing())
   elif op=='source':
    i=hub.details(str(x.get('repo','')))   # as in the catalogue: which model the owner looks at is not tied to their account
    onmain(lambda:visit(i['source']));reply({})
   elif op=='consent':onmain(lambda:store.setting('cloud.consent','1' if x.get('on') else '0'));reply(listing())
   else:fail('Unknown request')
  except (hub.HubError,hub.SERVER['ServerError'],bench.BenchError) as e:
   if getattr(e,'grounded',False) and x.get('goon') and str(x.get('key')) in hub.registry():return AppHelper.callAfter(grounded,str(x['key']))
   gone=getattr(e,'retry',False) and (str(e) if getattr(e,'there',False) else True)   # busy or broken is an answer: there is a connection
   if x.get('auto'):return ended(lost=gone,error='' if gone else str(e))
   if x.get('goon') and getattr(e,'status',None)==429:return AppHelper.callAfter(lost,str(x['key']),max(x['goon'],min(getattr(e,'wait',None) or 60,3600)),str(e))   # too many requests: later, and not sooner than it says
   if gone and (x.get('goon') or x.get('row')):   # no connection: it goes on when there is one, also after a press
    if not x.get('goon'):fail(e)
    return AppHelper.callAfter(lost,str(x['key']),x.get('goon') or 5,gone)
   if x.get('goon') and str(x['key']) in hub.registry():hub.update(str(x['key']),state='FAILED',error=str(e));AppHelper.callAfter(send,{'modelProgress':dict(key=str(x['key']),state='FAILED',message=str(e))})
   fail(e)
  except OSError as e:fail(store.FULL if store.diskfull(e) else '%s: %s'%(type(e).__name__,str(e)[:200]))
  except Exception as e:fail('%s: %s'%(type(e).__name__,str(e)[:200]))
 threading.Thread(target=work,daemon=True).start()
doctorlast=[None,None]   # the last compatibility report shown, for Save report, and its folder, for Check again
TEST_FOLDERS=False   # tests/stage.py turns this on: folders and save places come from the test instead of file panels
def testpick():
 p=pathlib.Path('test-pick.txt')   # only read when TEST_FOLDERS is on, i.e. never in the app
 return (p.read_text() or None) if p.exists() else None
quitting=threading.Event();trying=set()
def tryout(number,i):
 """Connects once to read the list of tools. No tool is switched on yet, so the program gets no files of the open project."""
 r=extend.ready(i)
 if i in trying:raise Trouble('Already connecting.')
 trying.add(i)
 def work():
  found=error=None
  try:
   c=extends['connect'](r,quitting)
   try:found=c.tools()
   finally:c.way.close()
  except Trouble as e:error=extends['hide'](str(e),r)
  except Exception as e:error='Could not connect ('+type(e).__name__+').'
  def done():
   trying.discard(i)
   try:
    if error:raise Trouble(error)
    extend.learned(i,found);emit({'dev':{'id':number,'ok':extend.view()}})
   except Trouble as e:emit({'dev':{'id':number,'error':str(e)}})
  AppHelper.callAfter(done)
 threading.Thread(target=work,daemon=True).start()
looked=None
def toolask(op,a):
 global looked
 if agent.busy() and op not in ('view','skill'):raise Problem('Wait until the coding agent has finished, or stop it.')
 if op=='save':extend.save(a)
 elif op=='remove':extend.remove(a['link'])
 elif op=='switch':extend.switch(a['link'],a['on'] is True)
 elif op=='allow':extend.allow(a['link'],a['tool'],a['on'] is True)
 elif op=='scope':extend.scope(a['link'],a['where'])
 elif op=='skill':return extend.skill(a['name'])
 elif op=='write':extend.write(a)
 elif op=='erase':extend.erase(a['name'])
 elif op=='look' and a.get('sample'):path=str(extend.sample(a['sample']));looked=(path,extends['measure'](path));return extend.look(path)
 elif op=='source':A.NSWorkspace.sharedWorkspace().selectFile_inFileViewerRootedAtPath_(str(extend.sample(a['sample'])/'server.py'),'')
 elif op=='look':
  panel=A.NSOpenPanel.openPanel();panel.setCanChooseDirectories_(True);panel.setCanChooseFiles_(False);panel.setPrompt_('Look Inside')
  if panel.runModal()!=A.NSModalResponseOK:return None
  path=str(panel.URL().path());looked=(path,extends['measure'](path));return extend.look(path)
 elif op=='add':
  if not looked:raise Problem('Choose the folder again.')
  (extend.update if a.get('update') else extend.add)(*looked);looked=None
 elif op=='back':extend.back(a['name'],a['id'])
 elif op=='discard':extend.discard(a['name'],a['id'])
 elif op=='lend':extend.lend(a['name'],a['where'])
 elif op=='plug':extend.plug(a['name'],a['on'] is True)
 elif op=='unplug':extend.unplug(a['name'])
 elif op=='clearlog':db.execute('delete from tool_log');db.commit()
 return extend.view()
know=__import__('types').SimpleNamespace(**runpy.run_path('knowledge.py'))
adding=[None]
def owndocs():
 """Looked at once, at the start: an assistant to which an earlier version gave a foreign document lets go of it."""
 if not (know.ROOT/'knowledge.db').exists() or not any(a[3] for a in store.assistants()):return
 try:
  kdb=know.connect()
  try:store.documents(lambda lists:know.strangers(kdb,lists))
  finally:kdb.close()
 except (sqlite3.Error,OSError):traceback.print_exc()   # a damaged Knowledge says so where it is used
owndocs()
def knowview():
 """What Knowledge holds, and whether files are being added now."""
 kdb=know.connect()
 try:
  if not (adding[0] and adding[0].poll() is None):
   aside=know.tidy(kdb,0)   # no add runs (there is only ever one): nothing is in use
   if aside:emit({'stay':'aside','notice':'%d document(s) were not in the list of Knowledge. Nothing was deleted: they are now in the folder “knowledge/aside”. To use them again, open it (Preferences, Privacy, “Show the data folder”) and add them to Knowledge.'%len(aside)})
  return dict(know.listing(kdb),adding=bool(adding[0] and adding[0].poll() is None))
 finally:kdb.close()
def knowadd(chosen,again=False):
 """Adds files in a process of its own, so the window stays responsive and Stop can end it at once."""
 kdb=know.connect()
 try:know.highest(kdb,'docs',max((d for a in store.assistants() for d in a[3]),default=0));kdb.commit()   # a number that an assistant still knows is not given to a new document
 finally:kdb.close()
 p=adding[0]=subprocess.Popen([sys.executable,'-I','knowledge.py','add'],stdin=-1,stdout=-1,text=True,start_new_session=True)
 def read():
  added,failed=[],[]
  try:
   p.stdin.write(json.dumps([c if isinstance(c,list) else [c,pathlib.Path(c).name] for c in chosen])+'\n');p.stdin.close()
   for line in p.stdout:
    try:v=json.loads(line)
    except ValueError:continue
    if 'added' in v:added.append(v['added'])
    if 'failed' in v:failed.append(v['why'])
    emit({'knowledge':{'progress':v}})
   p.wait()
  except Exception:traceback.print_exc()
  def done():
   ended=p.returncode not in (0,None)
   emit({'knowledge':{'view':knowview(),'added':added,'failed':failed,'stopped':ended,'again':again}})
  AppHelper.callAfter(done)
 threading.Thread(target=read,daemon=True).start()
def knowstop():quell(adding[0],3)
def casedocs(op,a):
 """The documents of the legal case of this chat: what each one is, and taking one out."""
 name=caseenv().get('HARBOR_CASE')
 if not name:raise Problem('This chat belongs to no legal case.')
 if op!='case' and job:raise Problem('Finish or stop the current task first. Nothing was changed.')
 cs=__import__('types').SimpleNamespace(**runpy.run_path('casestore.py'));cdb=cs.connect()
 try:
  cid=cs.case_id(cdb,name)
  if op=='casekind':cs.set_kind(cdb,cid,int(a['doc']),a.get('kind'))
  if op=='caseremove':
   store.keep_all_files_local();label=cs.remove_document(cdb,cid,int(a['doc']),trash)   # the message that added it holds its whole text
   store.remove_turns([i for i,r in db.execute("select t.id,t.response from turns t join rooms r on r.id=t.room where r.project like 'Case: %' and t.response like '%Local extract · %'").fetchall() if cs.added(r,name,label)]);db.commit();send(store.packet())
  return dict(docs=[dict(id=d['id'],label=d['label'],name=d['filename'],kind=d['category'],fixed=d['category']==cs.RETRIEVED,pages=d['pages'],added=d['added'],note=d['note']) for d in cs.documents(cdb,cid)],kinds=cs.KINDS)
 except ValueError as e:raise Problem(str(e))
 finally:cdb.close()
def wholecase(op,a):
 """What a case of this name holds, before a new one is made, and the removal of the case of this chat with everything in it."""
 cs=__import__('types').SimpleNamespace(**runpy.run_path('casestore.py'))
 if op=='casehas':
  if not os.path.exists('cases/cases.db'):return None
  cdb=cs.connect()
  try:return cs.held(cdb,str(a.get('name','')))
  finally:cdb.close()
 name=caseenv().get('HARBOR_CASE')
 if not name or name!=str(a.get('name','')).strip():raise Problem('This chat belongs to another case. Nothing was deleted.')
 if job:raise Problem('Finish or stop the current task first. Nothing was changed.')
 cdb=cs.connect()
 try:
  store.keep_all_files_local();cid=cs.case_id(cdb,name,create=False);labels=[d['label'] for d in cs.documents(cdb,cid)] if cid else [];cs.delete_case(cdb,name,trash)   # the messages that added its papers hold their whole text
  store.remove_turns([i for i,r in db.execute("select t.id,t.response from turns t join rooms r on r.id=t.room where r.project like 'Case: %' and t.response like '%Local extract · %'").fetchall() if any(cs.added(r,name,l) for l in labels)]);db.commit();send(store.packet())
  return dict(deleted=name)
 except ValueError as e:raise Problem(str(e))
 finally:cdb.close()
def knowledge(x):
 op,a=x.get('op'),x.get('args') or {}
 if op in ('casehas','casedelete'):return wholecase(op,a)
 if op in ('case','casekind','caseremove'):return casedocs(op,a)
 try:
  if op=='view':return knowview()
  if op=='add':
   if adding[0] and adding[0].poll() is None:raise Problem('Files are still being added. Wait until they are done, or stop them.')
   panel=A.NSOpenPanel.openPanel();panel.setAllowsMultipleSelection_(True);panel.setCanChooseDirectories_(False);panel.setAllowedFileTypes_([t[1:] for t in know.TYPES]);panel.setPrompt_('Add')
   if panel.runModal()!=A.NSModalResponseOK:return knowview()
   chosen=[str(u.path()) for u in panel.URLs()]
   if chosen:knowadd(chosen)
   return knowview()
  if op=='again':
   if adding[0] and adding[0].poll() is None:raise Problem('Files are still being added. Wait until they are done, or stop them.')
   kdb=know.connect()
   try:f=know.original(kdb,a['doc'])   # the copy in DENBOX
   finally:kdb.close()
   knowadd([[str(f),str(a.get('name') or f.name)]],True);return knowview()
  if op=='stop':knowstop();return knowview()
  if op=='remove':
   kdb=know.connect()
   try:store.keep_all_files_local();know.remove(kdb,int(a['doc']),trash)
   finally:kdb.close()
   return knowview()
  if op=='open':
   kdb=know.connect()
   try:f=know.original(kdb,a['doc'])   # refused when the copy is missing or was replaced
   finally:kdb.close()
   A.NSWorkspace.sharedWorkspace().openURL_(A.NSURL.fileURLWithPath_(str(f.resolve())));return True
  if op=='cited':
   kdb=know.connect()
   try:return know.still(kdb,a.get('sha256'))
   finally:kdb.close()
  if op=='page':   # a page of a PDF as a picture, because macOS opens a file at its beginning only
   kdb=know.connect()
   try:f=know.original(kdb,a['doc'])
   finally:kdb.close()
   if f.suffix!='.pdf':raise Problem('This file has no pages.')
   return 'data:image/png;base64,'+base64.b64encode(runpy.run_path('caseingest.py')['page_picture'](f,int(a['page'])-1)).decode()
  if op=='search':
   kdb=know.connect()
   try:return [dict(name=r['name'],where=know.place(r)+know.marked(r),text=r['text'][:600],words=r['words'],close=r['close'],doc=r['doc']) for r in know.search(kdb,str(a.get('text',''))[:500])]
   finally:kdb.close()
  raise Problem('Unknown request')
 except know.Refused as e:raise Problem(str(e))
def tools(x):
 def work():
  try:
   if x['op']=='test':
    if agent.busy():raise Problem('Wait until the coding agent has finished, or stop it.')
    return tryout(x['id'],int(x['args']['link']))
   return emit({'dev':{'id':x['id'],'ok':toolask(x['op'],x.get('args') or {})}})
  except Trouble as e:raise Problem(str(e))
 try:work()
 except Problem as e:db.rollback();emit({'dev':{'id':x.get('id'),'error':str(e)}})
 except Exception as e:traceback.print_exc();db.rollback();emit({'dev':{'id':x.get('id'),'error':'That did not work (%s).'%type(e).__name__}})
def watchnews(v):
 """Something that was waited for has happened. The message shows it, a line says it in any chat, and the icon in the Dock jumps once if another app is in front."""
 send(v);send({'notice':v['agent']['news']})
 if not app.isActive():app.requestUserAttention_(A.NSInformationalRequest)
def agentdone(run,answer,state,again=False):
 """A task has ended. One that was started in a chat leaves its report there. A report that the disk has no room for is tried again until it is saved."""
 answer=agents['sound'](answer)
 try:agent.finish(run,answer,state)
 except Exception as e:   # anything else than the disk would fail again: then the chat still gets its answer below
  traceback.print_exc()
  if isinstance(e,store.Error):AppHelper.callLater(5,agentdone,run,answer,state,True)
  if not again and not run.get('turn'):send({'notice':'The report of this task is not saved yet. '+(store.FULL if store.diskfull(e) else 'The chat database cannot be written.')})
 finally:
  if run.get('turn') and not again:
   if db.execute('select 1 from turns where id=? and response is null',(run['turn'],)).fetchone():keepanswer(run['turn'],answer or 'The task ended without a report.',None,json.dumps(dict(run=run['id'],mode=run['mode'],state=state,steps=len(run['steps']),**(dict(guided=1) if run.get('guided') else {}),noted=agents['noted'](run['mode'],state,run['steps'],run['saved']),**(run.get('stats') or {}))))
   if run.get('watch'):turns.watch(run)   # before the message is drawn
   history()
 if run.get('guided') and not again:compsaid(run,answer,state)
def chatting():
 """True while a task that was started in a chat is running. The chat then counts as busy, as it does during an answer."""
 return bool(agent.run and agent.run.get('turn'))
def agentchat(room,start):
 """Starts a task from the open chat: checks, start, then the message that shows it."""
 if room!=store.current:raise Problem('That message belonged to another chat, so nothing was started.')
 if db.execute('select temp from rooms where id=?',(room,)).fetchone()[0]:raise Problem('Agent tasks keep a record, so they do not run in a temporary chat.')
 if caseenv().get('HARBOR_CASE'):raise Problem('Agent tasks do not run in a legal case. Use a normal chat.')
 if store.db.execute('select 1 from turns where room=? and response is null',(room,)).fetchone():raise Problem('Wait for the chat answer to finish first.')
 start()
 try:
  i=store.insert(agent.run['task'],kind='agent');agent.link(i)
  db.execute('update turns set stats=? where id=?',(json.dumps(dict(run=agent.run['id'],mode=agent.run['mode'])),i));db.commit()
 except Exception:agent.stop();raise
 typed.pop(room,None);history()
def openapps():
 """The apps with a window of their own that are open now. Main thread only."""
 return [dict(name=str(p.localizedName() or ''),bundle=str(p.bundleIdentifier() or ''),path=str(p.bundleURL().path()) if p.bundleURL() else '',pid=int(p.processIdentifier())) for p in A.NSWorkspace.sharedWorkspace().runningApplications() if p.activationPolicy()==0]
def comproute(a):
 """The model for a task in the panel: the one chosen for this task, else the one of the project or for tasks, else the model of the app. Never another one."""
 return routes.decide(store.current,'coding',hub.active() or {},once=str(a.get('model') or ''),able=False)
def compable(m):return agents['guided'](m,hub.TESTED['look'](m.get('key',''),m)['can'])
def compno():
 """Why no task can start in this chat at all, or ''."""
 if boot['safe']:return 'DENBOX AI is in safe mode, so no tasks run.'
 if store.db.execute('select temp from rooms where id=?',(store.current,)).fetchone()[0]:return 'Tasks keep a record, so they do not run in a temporary chat. Open a normal chat.'
 if caseenv().get('HARBOR_CASE'):return 'Tasks do not run in a legal case. Open a normal chat.'
 return ''
def compview(a):   # what “Do the rest” and the tests ask for
 """What the panel shows: the apps, the model with where the choice came from, and the other models that could do it."""
 usual=comproute({});r=comproute(a) if a.get('model') else usual;m=r['model'] or {};bad=r['why'] or (compable(m) if m else hub.trouble() or 'Choose an AI model first.');rows=[]
 for k,e in hub.installed().items():
  if e.get('state')=='READY' and hub.ENGINE['own'](e.get('runtime')):can=hub.TESTED['look'](k,e)['can'];why=agents['guided'](dict(e,key=k),can);rows.append(dict(key=k,name=ROUTING['name'](k,e),why=why,failed=can.get('commands') is False))
 about={'app':'the model of this app','once':'only for this task'}.get(r['source'],r['about'])
 return dict(apps=comps['choices'](openapps(),control['refusal']),no=compno(),route=dict(key=r['key'],name=r['name'],source=r['source'],about=about,why=bad,test=bool(m and not r['why'] and bad and hub.ENGINE['own'](m.get('runtime')))),usual=dict(key=usual['key'],name=usual['name']),models=sorted(rows,key=lambda x:(bool(x['why']),x['name'].casefold())),dictate=dictates())
def comptask(text):
 """What a sentence wants done in an app, for the panel: dict(text, app, go), or None when it is a message."""
 if (opened:=comps['opening'](text)) is not None:return dict(comps['order'](opened,lambda:comps['choices'](openapps(),control['refusal'])) or dict(text=opened),said=text)
 task=None if compno() else comps['order'](text,lambda:comps['choices'](openapps(),control['refusal']))
 return task and dict(task,go=True,said=text,sure=comps['certain'](text))
def compstart(a):
 """Starts a task from the panel: with exactly the model and the app that were shown."""
 if a.get('mode')!='Computer' or a.get('room')!=store.current:raise Problem('That panel belonged to another chat, so nothing was started.')
 if why:=compno():raise Problem(why)
 route=comproute(a);m=route['model'] or {}
 if route['fit']:routes.tried.add(route['key']);raise Problem(route['why']+' Press Start again to try it anyway, or choose another model.')
 if route['why'] or not m:raise Problem(route['why'] or hub.trouble() or 'Choose an AI model first: Preferences, Models.')
 if a.get('shown')!=route['key']:raise Problem('The model for this task changed after it was shown: “%s” would do it now. Nothing was started. Press Start again to use that one.'%route['name'])
 can=hub.TESTED['look'](m.get('key',''),m)['can']
 if bad:=agents['guided'](m,can):raise Problem(bad)
 app,why=comps['target'](str((a['app'] if isinstance(a['app'],dict) else {}).get('bundle') or ''),openapps(),control['refusal'])
 if why:raise Problem(why)
 agent.model=m;agent.who=route['name'];agent.env={**os.environ,**routes.env(route)}
 agentchat(a['room'],lambda:agent.start(a.get('task',''),'Computer',app=app,commands=not(can.get('controls') is True and can.get('tools') is not False)));return agent.view()
def frontfirst(apps):
 """The same apps, the one whose window is in front first. Only the order of the windows is asked for, not what is in them."""
 order={int(p.processIdentifier()):n for n,p in enumerate(A.NSWorkspace.sharedWorkspace().runningApplications())}
 try:
  import Quartz
  for n,w in enumerate(Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly|Quartz.kCGWindowListExcludeDesktopElements,0) or ()):
   pid=int(w.get('kCGWindowOwnerPID',0))
   if not w.get('kCGWindowLayer',1) and order.get(pid,0)>=0:order[pid]=n-100000
 except Exception:traceback.print_exc()
 return sorted(apps,key=lambda a:order.get(a['pid'],1<<30))
def screenapps():
 """The open apps that DENBOX may work in at all, the front one first: [dict(name,bundle,pid)]."""
 return [dict(name=comps['shown'](a['name']),bundle=a['bundle'],pid=a['pid']) for a in frontfirst(openapps()) if a['name'] and not control['refusal'](a['bundle'],a['name'],a['path'])]
def compcard(turn,said,says,**card):
 """A message that cannot begin yet: it says what is missing, and its buttons do exactly that (compcontrol.js)."""
 turn=turn or store.insert(said,kind='agent')
 db.execute("update turns set kind='agent',partial=null where id=?",(turn,));db.commit()
 keepanswer(turn,says,None,json.dumps(dict(mode='Computer',comp=dict(card,said=said))));typed.pop(store.current,None);history()
def compturn(task,model='',over=None):
 """A sentence that wants something done in an app, as a message of the open chat. It begins, and its plan is asked about there; or the message says what is missing first. over: the message whose place it takes."""
 room=store.current;said=str(task.get('said') or task['text']).strip()[:6000]
 if why:=compno():
  if over:return compcard(over,said,why,needs='again',text=task['text'],app=task.get('app',''),model=model)
  return send(dict(notice=why,keep=said,retryRoom=room))
 def look():
  allowed=True
  if task['text'] and task.get('app') and not agent.busy():   # what macOS allows; the helper is closed again before the task starts its own
   try:allowed=bool(appwin.ask('status',quitting).get('access'))
   except Exception:traceback.print_exc()   # then the task itself says what is wrong
   finally:appwin.close()
  AppHelper.callAfter(begin,allowed)
 def begin(allowed):
  card=dict(text=task['text'],app=task.get('app',''),model=model);name=next((a['name'] for a in comps['choices'](openapps(),control['refusal']) if a['bundle']==card['app']),'the app')
  if store.current!=room or job or agent.busy() or measuring:
   why='This was not started, because %s. Press Go on.'%('another chat was open' if store.current!=room else 'the AI model was busy')
   if over or store.current!=room:
    if over:keepanswer(over,why,None,json.dumps(dict(mode='Computer',comp=dict(card,needs='again',said=said))));history()
    else:send(dict(notice=why.replace(' Press Go on.',''),keep=said,retryRoom=room))
    return
   return compcard(None,said,why,needs='again',**card)
  if not card['text']:return compcard(over,said,'Say what should be done and in which app, for example: Multiply 24 by 7 in Calculator.',needs='say',**card)
  if not card['app']:
   near=screenapps();rest=[a for a in comps['choices'](openapps(),control['refusal']) if a['bundle'] not in {n['bundle'] for n in near[:3]}]
   return compcard(over,said,'In which app should I do this? I read the windows of the one you choose, on this Mac only, and show you my plan before anything is pressed.',needs='app',apps=[dict(name=a['name'],bundle=a['bundle']) for a in near[:3]],others=[dict(name=a['name'],bundle=a['bundle']) for a in rest[:60]],**card)
  if task.get('sure') is False:return compcard(over,said,'Shall I do this in %s? I would open it, read its window on this Mac only, and show you my plan before anything is pressed. If you only wanted an answer, choose that instead.'%name,needs='again',**card)
  r=comproute(dict(model=model));m=r['model'] or {}
  if r['why'] or not m:
   if r['fit']:routes.tried.add(r['key']);return compcard(over,said,r['why']+' Press Go on to try it anyway.',needs='again',**card)
   return compcard(over,said,r['why'] or hub.trouble() or 'This needs an AI model on this Mac.',needs='model',**card)
  if bad:=compable(m):
   own=hub.ENGINE['own'](m.get('runtime'));return compcard(over,said,'%s: %s'%(r['name'],bad),needs='test' if own else 'model',key=r['key'],name=r['name'],**card)
  if not allowed:return compcard(over,said,'macOS does not allow DENBOX Control yet. It is what reads the window of %s and presses its buttons. Only you can allow it.'%name,needs='access',**card)
  try:compstart(dict(mode='Computer',room=room,shown=r['key'],model=model,app=dict(bundle=card['app']),task=card['text']))
  except Problem as e:return compcard(over,said,str(e),needs='again',**card)
  except Exception as e:traceback.print_exc();db.rollback();return compcard(over,said,'This could not be started (%s). Nothing was done.'%type(e).__name__,needs='again',**card)
  if over:db.execute('delete from turns where id=? and room=?',(over,room));db.commit();history()   # the message with the task has taken its place
 threading.Thread(target=look,daemon=True).start()
def compgo(a):
 """A button of such a message. Only what the message itself recorded is started; the page adds at most which app."""
 row=db.execute('select stats from turns where id=? and room=?',(int(a['turn']),store.current)).fetchone()
 try:card=json.loads(row[0])['comp']
 except (TypeError,KeyError,ValueError):raise Problem('That message is no longer here.')
 app=card.get('app') or ''
 if a.get('app'):
  if str(a['app']) not in {x['bundle'] for x in comps['choices'](openapps(),control['refusal'])}:raise Problem('That app is not on this Mac any more. Choose another one.')
  app=str(a['app'])
 compturn(dict(text=card['text'],app=app,said=card['said']),card.get('model') or '',over=int(a['turn']));return True
def restturn(said):
 """“Do the rest”, as a message: its box stands in this message until it is closed."""
 if why:=compno():return send(dict(notice=why,keep=said,retryRoom=store.current))
 for i,s in db.execute("select id,stats from turns where stats like '{\"rest\"%'").fetchall():db.execute('update turns set stats=? where id=?',(json.dumps(dict(rest=dict(over=1))),i))   # one box at a time
 i=store.insert(said,kind='agent');db.commit();keepanswer(i,'Show me one file, and I name the others the same way. Your originals stay as they are.',None,json.dumps(dict(rest=dict(over=0))));typed.pop(store.current,None);history()
def restover(a):
 """The box was closed. What came of it stays as the text of the message."""
 row=db.execute('select stats from turns where id=?',(int(a.get('turn') or 0),)).fetchone()
 if not row or not str(row[0]).startswith('{"rest"'):return False
 if (rests.busy or {}).get('copying'):raise Problem('The copies are being made. Wait a moment, or press Stop first.')
 keepanswer(int(a['turn']),rests.outcome(),None,json.dumps(dict(rest=dict(over=1))));history();return True
def compover():
 """Take over: nothing is done until Resume, and the window comes to the front for the owner."""
 v=agent.pause(True);app=(agent.run or {}).get('app')
 for p in A.NSWorkspace.sharedWorkspace().runningApplications() if app else ():
  if p.bundleIdentifier()==app['bundle']:p.activateWithOptions_(0);break
 return v
def compsaid(run,answer,state):
 """The result of a task from the panel, read aloud if the owner chose that. Only what was checked is said as done."""
 if store.prefs.get('compsay')!='On' or talk or dictating or voice and voice.poll() is None:return
 text=comps['aloud'](answer.split('\n')[0]) if state=='done' and run.get('verdict')=='yes' else {'stopped':'The task was stopped.','failed':'The task did not work. Its message says why.'}.get(state,'The task has ended. Please read in the panel what is still open.')
 saying(text)
def agentask(x):
 op,a=x.get('op'),x.get('args') or {}
 if op=='comp':return compview(a)
 if op=='compgo':return compgo(a)
 if op=='restover':return restover(a)
 if op=='takeover':return compover()
 if op=='start':
  if dictating:raise Problem('The microphone is still on. Finish or stop the dictation first.')
  if job:raise Problem('Wait for the chat answer to finish first. Both use the same model.')
  if talk:raise Problem('End voice chat first. Both use the same model.')
  if measuring:raise Problem(heavy())
  if a.get('app'):return compstart(a)
  m=hub.active() or {}
  route=routes.decide(a.get('room'),'coding',m,scope=None if a.get('room') is not None else '' if a.get('mode') in far else folderscope());m=route['model'] or {}
  if route['fit']:routes.tried.add(route['key']);raise Problem(route['why']+' Start the task again to try it anyway, or choose another model in Preferences, Models.')
  if route['why']:raise Problem(route['why'])
  if not m:raise Problem(hub.trouble() or 'Choose an AI model first: Preferences, Models.')
  bad=agents['fit'](m,hub.TESTED['look'](m.get('key',''),m)['can'],a.get('mode'))
  if bad:raise Problem(bad)
  if a.get('shown') and a['shown']!=route['key']:raise Problem('The model for this task changed after it was shown: “%s” would do it now. Nothing was started. Start it again to use that one.'%route['name'])
  agent.model=m;agent.who=route['name'];agent.env={**os.environ,**routes.env(route)}
  a['task'],hidden=folders['out'](str(a.get('task') or ''))   # as in a message: before anything keeps it or reads it
  if hidden:send({'notice':folders['leftout'](hidden)})
  go=lambda:agent.start(a.get('task',''),a.get('mode'),dev.unsaved,a.get('think',False),a.get('resume'))
  if a.get('mode')=='Team':go=lambda:teams.start(a,m,resume=a.get('resume'))
  if a.get('mode')=='Work':go=lambda:works.start(a.get('task',''),resume=a.get('resume'))   # works
  if a.get('room') is None:return go()
  if a.get('mode') not in far:raise Problem('Only tasks in Mac apps or on the web start in a chat.')
  agentchat(a['room'],go);return agent.view()
 if op in works.OPS:return works.do(op,a)   # works
 if op in turns.OPS:return turns.do(op,a)
 if op=='teamview':
  route=routes.decide(a.get('room'),'coding',hub.active() or {});m=route['model'] or {};bad=route['why'] or m and agents['fit'](m,hub.TESTED['look'](m.get('key',''),m)['can'],'Team')
  if bad:raise Problem(bad)
  return dict(teams.do(op,a,m),shown=route['key'])
 if op=='teamrun':return teams.do(op,a)
 if op=='run':return agent.one(int(a['run']))
 if op=='stop':agent.stop();return True
 if op=='decide':
  note=str(a.get('note') or '')
  if ((agent.run or {}).get('waiting') or {}).get('kind')!='chatform':   # words for the chat, not for a field of a page
   note,hidden=folders['out'](note)
   if hidden:send({'notice':folders['leftout'](hidden)})
  return agent.decide(a.get('ask'),a.get('ok') is True,a.get('always') is True,note)
 if op=='undo':return agent.undo(int(a['run']))
 if op=='forget':return agent.forget(int(a['run']))
 if op=='pause':return agent.pause(a.get('on') is True)
 if op=='keep':return agent.keep(int(a['run']),a.get('name',''))
 if op=='drop':return agent.drop(int(a['kept']))
 if op=='repeat':
  if dictating:raise Problem('The microphone is still on. Finish or stop the dictation first.')
  if job or talk or measuring:raise Problem('Wait for the chat answer to finish first.' if job else 'End voice chat first.' if talk else heavy())
  if a.get('room') is None:return agent.repeat(int(a['kept']))
  agentchat(a['room'],lambda:agent.repeat(int(a['kept'])));return agent.view()
 return dict(agent.view(),route=shownroute())
ROUTING=runpy.run_path('routing.py');routes=ROUTING['Routes'](db,hub,lambda:store.prefs,link.mb)
def folderscope():return 'folder:'+str(dev.root) if dev.root else ''
def shownroute():
 """Which model answers in the open chat, shown before anything is sent."""
 return routes.view(store.current,hub.active(),dev.root)
plans=runpy.run_path('schedule.py')['Schedule'](db)
background=None
def idle():return (not job or background is not None) and not chatting()
def given(model,**yes):
 """What a worker gets through its pipe for a model that DENBOX does not run itself: where to, the key, and for what the owner said yes."""
 return dict(runtime=model['runtime'],address=model.get('address') or '',model=model['model'],token=hubvault.get('huggingface') if model['runtime']=='cloud' else servertoken(model['runtime']),**yes)
def launch(script,i,payload,env,grant=None,model=None):
 global job
 job=subprocess.Popen([sys.executable,'-I',script],env=env,stdin=-1,stdout=-1,text=True,start_new_session=True)
 if ours(model):link.born('answer',job)
 threading.Thread(target=run,args=(job,i,payload,*([grant] if grant else [])),daemon=True).start()
def perform(task,early=False):
 """Runs a scheduled task in its own chat without changing which chat is open."""
 global background
 n,title,prompt,room=task
 if not db.execute('select 1 from rooms where id=? and trashed=0',(room,)).fetchone():
  was=db.execute('select project from rooms where id=?',(room,)).fetchone()   # a new chat stays in the project of the one in the trash, so its model stays too
  room=db.execute('insert into rooms(id,title,updated,project) values(?,?,?,?)',(store.number('rooms'),title,__import__('time').time(),was[0] if was else '')).lastrowid
 plans.started(n,room,early=early)
 route=routes.decide(room,'chat',hub.active(),anyway=True);away=outgoing.program(route['model'] or {})
 past,kept=store.past_away(limit=2,room=room) if away else (db.execute("select question,response,files from turns where room=? and active=1 order by slot desc limit 2",(room,)).fetchall()[::-1],0);i=store.insert(prompt,room=room,typed=False)
 if away:stayed[i]=outgoing.stays(kept)
 if route['why']:   # nobody is asked here, and no other model steps in: the chat says it instead of an answer
  db.execute('update turns set response=? where id=?',('This scheduled task was not done. '+route['why'],i));db.commit()
  history();return send({'schedules':routes.planned(plans.view(),hub.active()),'notice':'“%s” was not done. %s'%(title,route['why'])})
 background=(room,title)
 model=route['model'] or {}
 env={**os.environ,**tuned(),**limited(model),'HARBOR_MEMORY':json.dumps(store.notes(room)),**routes.env(route)};env.pop('HARBOR_CASE',None)
 noteborn(i,route['name'],route.get('key'));answered_by[i]=route['name'],route.get('key')   # nobody can say yes here, so only a program on this Mac gets what it needs to answer
 launch('coordinator.py',i,[i,prompt,past],env,given(model) if outgoing.program(model) and not outgoing.asks(model) else None,model);history();send({'schedules':routes.planned(plans.view(),hub.active()),'notice':'“%s” started in its own chat'%title})
def answerwaiting():
 """Asks the question that was sent before there was a model, once. By itself it goes only to a model that DENBOX runs on this Mac. The chat it
 stands in need not be open; then it is answered there like a scheduled task, and the open chat stays as it is."""
 global send,background
 if job or talk or measuring or agent.busy() or boot['safe'] or quitting.is_set():return
 for room,title in store.waiting():
  w=store.waits(room)
  if w['why']:continue   # said once; the button beside it asks again
  model=routes.decide(room,routes.kind(room,w['files']),hub.active(),anyway=True)
  if not model['model'] and not model['why']:return
  if model['model'] and not hub.ENGINE['own'](model['model']['runtime']):
   store.wait(w['q'],w['files'],w['skill'],room,'“%s” does not run inside DENBOX AI, so the question was not sent to it by itself.'%model['name']);history();continue
  here,really=store.current,send;x=dict(action='ask',waited=1,auto=1,room=room)
  if room==here:delegate.act(x)
  else:
   try:store.current=room;send=lambda v:None;delegate.act(x)
   finally:store.current=here;send=really
   if job:background=(room,title)
   history()
  if job:return
def tick():
 AppHelper.callLater(20,tick);answerwaiting();autostart()
 if policy.live:threading.Thread(target=lambda:AppHelper.callAfter(due,perf.sense()),daemon=True).start()
 else:due()
held=None   # the scheduled task that waits, told once
def due(now=None):
 """Starts the scheduled task whose time has come, unless the policy lets it wait."""
 global held
 if now:policy.see(now,store.prefs.get('power'));announce()
 if job or talk or measuring or agent.busy() or boot['safe']:return
 task=plans.due()
 if task and policy.waits():
  if held!=task[0] and policy.why():held=task[0];send({'notice':'“%s” waits. %s Run it now in Preferences, Schedule.'%(task[1],policy.why())})
  return
 held=None
 if task:perform(task)
speech=runpy.run_path('voice.py')
cast=__import__('types').SimpleNamespace(**runpy.run_path('characters.py'))
talk=None
def talkstate(state):
 if talk:talk['state']=state;send({'talk':{'state':state}})
def talkready():
 t=talk
 return bool(t) and not job and not t['hold'] and not (voice and voice.poll() is None)
def quell(p,patience=2):
 """Ends a program with everything it started: asked first, then by force. Signal 0 only asks whether anybody of the group is left, and
 its number stays taken as long as somebody is. macOS answers EPERM when all that is left has ended already."""
 if not p or p.poll() is not None:return
 end=time.monotonic()+patience
 try:
  os.killpg(p.pid,signal.SIGTERM)
  while time.monotonic()<end:p.poll();os.killpg(p.pid,0);time.sleep(.02)
  os.killpg(p.pid,signal.SIGKILL)
 except (ProcessLookupError,PermissionError):pass
 try:p.wait(timeout=2)
 except subprocess.TimeoutExpired:pass
def sweep():
 """Removes what an interrupted answer left half made: still pictures of a video, and a picture, a film or a recording in the making."""
 for d in ('watching',*pathlib.Path('artifacts').glob('making-*')):__import__('shutil').rmtree(d,ignore_errors=True)
warm=None
def cool():
 """Unloads the model kept for voice chat. Two copies of Qwen4 must never be loaded together."""
 global warm
 p,warm=warm,None;quell(p,3)
def heat():
 global warm
 if boot['safe']:return
 if talk and not job and not (warm and warm.poll() is None) and not caseenv().get('HARBOR_CASE') and store.prefs.get('depth')!='Deep' and powermode()[0]!='Battery saver' and (talk.get('env') or (hub.active() or {}).get('runtime')!='cloud'):
  warm=subprocess.Popen(['./q4run','talkworker.py'],stdin=-1,stdout=-1,text=True,start_new_session=True,env={**os.environ,**talk.get('env',{})});link.born('voice',warm)
def reheat():
 """Loads the model kept for voice chat anew, so that it gets the memory limit of now. Only while it is idle: an answer is never
 cut off, and nothing typed is touched. False if there was nothing to do or it was busy."""
 if job or not(warm and warm.poll() is None):return False
 cool();heat();return True
def cutshort(partial,code=None,v=None,quiet=False):
 """What is stored for an answer without an end. code: the signal that ended the engine, unless DENBOX AI sent it.
 v: its last line, stored as it is, unless the engine gave up in the middle: then the text on the screen stays and the reason stands below it (quiet: not after Stop)."""
 why=health.gone(code)+' Your message is saved.' if code is not None and code<0 else ''
 if v:
  if not partial or not v['answer'].startswith('Could not finish: '):return v
  if not quiet:why=' '.join(v['answer'][18:].replace('*','').split())
  return dict(v,**cutshort(partial+('\n\n*'+why+'*' if why else '')))
 if partial:return {'answer':partial+('\n\n*'+why+'*' if why else '')+'\n\n*Stopped before this answer was finished.*'}
 return {'answer':'Could not finish: '+why if why else 'Stopped or interrupted.'}
def converse(p,i,payload):
 """One spoken turn with the model that is already loaded."""
 result=None;partial='';code=None
 try:
  lastline[0]=time.monotonic()   # one engine serves every spoken turn, so each turn starts the count anew
  p.stdin.write(json.dumps(payload)+'\n');p.stdin.flush()
  for line in p.stdout:
   lastline[0]=time.monotonic()
   try:v=json.loads(line)
   except ValueError:continue
   if not isinstance(v,dict):continue   # a warning of a library, as in probe()
   if 'answer' in v:result=cutshort(partial,v=v);partial='';break
   if 'failed' in v:result={'answer':v['failed']};partial='';break
   if 'stream' in v:
    if isinstance(v['stream'],str):v['stream']=store.streamed(v['stream'])
    partial=v['stream'];AppHelper.callAfter(progress,v)
 except (OSError,ValueError):pass
 if not result and p is warm and p not in stopped:   # cool() lets go of it before it ends it
  try:code=p.wait(timeout=1)
  except subprocess.TimeoutExpired:pass
 result=result or dict(cutshort(partial,code),_rc=code or 0)
 AppHelper.callAfter(finish,p,i,result)
def talkstop(why='ended'):
 global talk,voice
 if not talk:return
 if why in ('denied','restricted'):store.setting('perm.microphone',why)
 elif talk.get('turn'):store.setting('perm.microphone','granted')
 old,talk=talk,None;old['live'].stop()
 if not job or job is not warm:cool()
 if voice and voice.poll() is None and old['reading']:voice.terminate();voice=None
 send({'talk':{'ended':why}})
def talkstart():
 global talk
 if talk:return
 if dictating:return send({'notice':'The microphone is on for DENBOX CompControl. Stop that first.'})
 if job:return send({'notice':'Wait for the answer to finish first.'})
 if measuring:return send({'notice':heavy()})
 if agent.busy():return send({'notice':'The agent is using the model. Stop it or wait for it to finish.'})
 if not(pathlib.Path('speech/bin/python').exists() and pathlib.Path('whisper').exists()):return send({'notice':'Live voice needs the optional speech engine (Whisper on this Mac), which is not installed in this copy of DENBOX AI. Typing works as usual.'})
 route=routes.decide(store.current,routes.kind(store.current),hub.active());model=route['model'] or {}
 if route['fit']:routes.tried.add(route['key']);return send({'notice':route['why']+' Start voice chat again to try it anyway.'})
 if route['why']:return send({'notice':route['why']})
 if model.get('runtime')=='cloud':return send({'notice':'Live voice works only with a model on this Mac. Your spoken words are not sent to the cloud.'})
 if model and not hub.ENGINE['own'](model['runtime']):return send({'notice':'Live voice works only with a model that DENBOX AI runs itself. Your spoken words are not given to another program.'})
 session=dict(room=store.current,hold=False,reading=False,state='starting',turn=0,key=route['key'],env=routes.env(route))
 def tell(v):AppHelper.callAfter(talkheard,session,v)
 session['live']=speech['Voice'](tell,talkready);talk=session;talkstate('starting');heat()
# Only with a pause after the first word, which Whisper writes as punctuation, so that "Computer science is ..." stays a question.
TASK=__import__('re').compile(r'\W*(?:(?:hey|ok|okay)[\s,]+)?(computer|agent|browser|web)\s*[,.:;!\u2026-]+\s*(\S.{4,})',2|16)
heard=[]   # spoken words that were put into the message box: they stay on this Mac in every chat
writes=None   # whether macOS writes speech down by itself here: None until the helper was asked, once
def dictates():
 """Whether the panel offers Dictate. The first time the helper is asked beside the window, and the answer comes to the panel later."""
 global writes
 if writes is None:
  writes=True
  def told(v):
   global writes
   writes=v;send({'talk':{'to':'comp','canwrite':v}})
  threading.Thread(target=lambda:AppHelper.callAfter(told,speech['canwrite']()),daemon=True).start()
 return writes
dictating=None   # the microphone while a task for DENBOX CompControl is dictated
def dictate():
 """Writes down one spoken task for the panel with the speech recognition of macOS, on this Mac only. The words are a draft: nothing starts."""
 global dictating
 if dictating:return
 say=lambda why:send({'talk':{'to':'comp','ended':why}})
 if talk:return say('voicechat')
 if agent.busy():return say('busy')
 if voice and voice.poll() is None:voice.terminate()   # it must not hear DENBOX itself
 mine=object()
 def heard(v):
  global dictating
  if not dictating or dictating[0] is not mine:return
  if 'ended' in v:dictating=None
  if v.get('state')=='listening':store.setting('perm.microphone','granted')
  elif v.get('ended') in ('denied','restricted'):store.setting('perm.microphone',v['ended'])
  if 'heard' in v:store.keep_local('voice');return send({'talk':{'to':'comp','compdraft':v['heard'][:4000]}})
  send({'talk':dict(v,to='comp')})
 dictating=mine,speech['Dictation'](lambda v:AppHelper.callAfter(heard,v));send({'talk':{'to':'comp','state':'starting'}})
def talkheard(session,v):
 if talk is not session:return
 if 'ended' in v:return talkstop(v['ended'])
 if 'heard' in v:
  text=v['heard'][:4000]
  task=comptask(text) if store.prefs.get('comporder')!='Off' or comps['opening'](text) is not None else None
  if task:   # “Computer use, …” opens the panel with the task written into it. A task that names its app goes on to the plan, where the person is asked.
   store.keep_local('voice');talkstop('task');return compturn(task)
  spoken=TASK.match(text)
  if spoken:
   # An explicit call ("Computer, ...") is a task for the agent. Voice ends first: both need the model. Every step is still asked on screen.
   auto=store.prefs.get('talksend')!='Let me check first'
   if not auto:store.keep_local('voice');heard.append(spoken[2].strip())   # the words go into the message box, and from there they could be sent as a message
   talkstop('task')
   return send({'talk':{'task':{'mode':'Browse' if spoken[1].lower() in ('browser','web') else 'Computer','text':spoken[2].strip(),'send':auto}}})
  if store.prefs.get('talksend')=='Let me check first':store.keep_local('voice');heard.append(text.strip());send({'talk':{'draft':text}});return talkstate('listening')
  talk['hold']=True;talkstate('thinking');delegate.act({'action':'ask','q':text,'style':'Spoken'})
  if job:talk['turn']=store.prefs.get('lastturn')
  else:talk['hold']=False;talkstate('listening')
  return
 if 'state' in v:talk['state']=v['state']
 send({'talk':v})
def saying(text,then=None,who=''):
 """Reads text aloud with the chosen voice, or with the voice and volume of the character of the chat."""
 global voice
 text=speech['sayable'](text)
 if not text:return then and then()
 command=['/usr/bin/say','-r',{'Slower':'150','Faster':'220'}.get(store.prefs.get('pace'),'180')]
 own=who and cast.setting(store.prefs,who,'voice');wanted=own or store.prefs.get('voice')
 if wanted in [v[0] for v in speech['voices']()]:command+=['-v',wanted]
 if who:text='[[volm %.2f]] '%(int(cast.setting(store.prefs,who,'voicevolume').split()[0])/100)+text   # after sayable(), which removes commands written in an answer
 voice=p=subprocess.Popen(command,stdin=-1)
 def feed():
  try:p.stdin.write(text.encode());p.stdin.close()
  except OSError:pass
  p.wait();__import__('time').sleep(.35)  # let the loudspeaker fall silent before listening again
  if then:AppHelper.callAfter(then)
 threading.Thread(target=feed,daemon=True).start()
def talkanswer(i,answer):
 """Reads the answer to a spoken message, then listens again."""
 if not talk:return
 session=talk
 def again():
  if talk is session:session.update(hold=False,reading=False);talkstate('listening')
 if str(i)!=str(session['turn']) or answer=='Stopped or interrupted.' or answer.endswith('*Stopped before this answer was finished.*'):return again()
 session['reading']=True;talkstate('speaking');saying(answer,again,who=store.character(session['room']))
leaving=False
# Latest unsaved input by room. The page still debounces normal database writes.
typed={}
def keeptyped():
 """Saves text typed a moment ago. Returns why that did not work, or ''."""
 if not typed:return ''
 try:
  for room,text in typed.items():
   db.execute('update rooms set draft=? where id=? and temp=0',(text,room))
  db.commit();typed.clear();return ''
 except Exception as e:
  traceback.print_exc();db.rollback();return store.FULL if store.diskfull(e) else 'It could not be written to the chat database.'
copying=[]   # 'written' while a backup is being made, 'checked' while one is being looked at
def copies(then):
 """True, and says so, while a backup is being written or checked. Only one at a time, and no data is moved meanwhile."""
 if copying:send({'stay':'backup','notice':'A backup is still being %s. Wait until it is done, then try again. %s'%(copying[0],then)})
 return bool(copying)
def engaged(then,talks=False):
 """True, and says so, while an answer is being written, also in a chat that is not open."""
 if job or talks and chatting():send({'notice':('“%s” is being answered in another chat. Wait until it is done, then try again. '%background[1] if job and background else 'Finish or stop the current task first. ')+then})
 return bool(job or talks and chatting())
def leave():
 """Asks before quitting loses unsaved code or typed text, or stops a running command."""
 global leaving
 busy=sum(t.running() for t in dev.terms.values());files=dev.unsaved+getattr(dev,'edited',0);half='written' in copying
 lost='' if leaving else keeptyped()
 if not leaving:keepanswers(False)
 if leaving or not files and not busy and not agent.busy() and not lost and not unsaved and not half:return True
 alert=A.NSAlert.alloc().init();alert.setMessageText_('Quit DENBOX AI?')
 alert.setInformativeText_(' '.join((['The message you typed could not be saved and will be lost. '+lost] if lost else [])+(['An answer could not be saved yet and will be lost.'] if unsaved else [])+(['A backup is still being written. If you quit now, you will not have it.'] if half else [])+([f'{files} file(s) have unsaved changes that will be lost.'] if files else [])+([f'{busy} terminal(s) are running a command that will be stopped.'] if busy else [])+([('The task that DENBOX does alone will be stopped. You can continue it afterwards.' if (agent.run or {}).get('mode')=='Work' else 'The task in Mac apps or on the web will be stopped.' if (agent.run or {}).get('mode') in far else 'The coding agent is still working and will be stopped.')] if agent.busy() else [])))
 alert.addButtonWithTitle_('Cancel');alert.addButtonWithTitle_('Quit Anyway')
 leaving=alert.runModal()==A.NSAlertSecondButtonReturn
 return leaving
def workfolder(x):
 """The two workspace requests that need macOS itself."""
 if x['op']=='choose':
  panel=A.NSOpenPanel.openPanel();panel.setCanChooseDirectories_(True);panel.setCanChooseFiles_(False);panel.setCanCreateDirectories_(True);panel.setPrompt_('Open Folder')
  picked=str(panel.URL().path()) if panel.runModal()==A.NSModalResponseOK else None
  dev.answer(x['id'],lambda:dev.open(picked) if picked else None,{})
 else:
  def show(path):A.NSWorkspace.sharedWorkspace().activateFileViewerSelectingURLs_([A.NSURL.fileURLWithPath_(str(dev.place(dev.root,path,follow=False) if path else dev.root))])
  dev.answer(x['id'],show,x['args'])
stopped=set()
def stop():
 if chatting():agent.stop()
 if job:stopped.add(job);quell(job)
STYLES={'Shorter':'Answer much more briefly than usual: only the essentials.','More detail':'Answer in more depth than usual, with reasons and examples.','Spoken':'It will be read aloud. Answer in one to three short spoken sentences, without lists, headings, symbols or code, unless the user asks for more.','Simpler words':'Explain in plain everyday words for someone new to the subject.'}
def appversion():
 for parent in pathlib.Path('release.py').resolve().parents:
  if parent.suffix=='.app' and (parent/'Contents/Info.plist').exists():
   import plistlib;return plistlib.loads((parent/'Contents/Info.plist').read_bytes()).get('CFBundleShortVersionString','?')
 return '0.9 development'
VERSION=appversion()
health=__import__('types').SimpleNamespace(**runpy.run_path('health.py'))
boot=health.begin(VERSION);breaker=health.Breaker();said_boot=False
if mended:health.record('repair',mended)
def planned():
 """The length of conversation the owner plans for, and the memory limit, for the check of the memory."""
 return store.prefs.get('hub.context'),link.mb()
def restarted():
 endmeasure();stop();cool();endtest();breaker.restarting()
def reloaded():
 endmeasure();return reheat()
def boxed():
 """Names of the files that wait in a message box. A repair leaves them alone."""
 return onmain(lambda:[c['file'] for (r,) in db.execute('select card from staged') for c in store.records('[%s]'%r) if isinstance(c,dict) and isinstance(c.get('file'),str)])
repairs=fixes['Repairs'](backup,health,boxed,dict(restart=(lambda:onmain(restarted),lambda:breaker.state),reload=(lambda:onmain(reloaded),lambda:[o for o in link.view()['older'] if o[0]=='voice'])),boot['safe'],lambda:heavy() if measuring else '')
# ---------- Model Lab (lab.py, improve.py). It takes the place of a measurement, so nothing else answers, downloads or measures meanwhile
import contextlib
improve,toolindex,runview=(__import__('types').SimpleNamespace(**runpy.run_path(n)) for n in ('improve.py','toolindex.py','runview.py'));tries=improve.Tries()
class LabProblem(Exception):pass
def labrun(text,work):
 """The one place for something heavy, taken on the main thread. work(stop) runs in a thread."""
 def begin():
  if measuring:raise LabProblem(heavy())
  if job or talk or agent.busy() or downloads or checking or quitting.is_set():raise LabProblem('Wait until the answer, voice chat, agent task, download or model test has finished.')
  stop=threading.Event();t=threading.Thread(target=go,args=(stop,),daemon=True)
  try:
   with repairs.alone():measuring.update(stop=stop,text=text,thread=t,about=text+'. Wait until that has finished, or stop it in Model Lab.')
  except fixes['Trouble'] as e:raise LabProblem(str(e))
  t.start()
 def go(stop):
  awake=None
  try:onmain(cool);awake=perf.awake(os.getpid());work(stop)
  except Exception as e:labtell(dict(over='',why='It ended because of a fault in DENBOX AI (%s).'%type(e).__name__))
  finally:
   if awake:awake.terminate();awake.wait()
   AppHelper.callAfter(measuring.clear);AppHelper.callAfter(send,{'lab':dict(idle=True)})
 onmain(begin)
def labtell(v):AppHelper.callAfter(send,{'lab':v})
def labpins(key):return onmain(lambda:store.db.execute('select count(*) from routes where key=?',(key,)).fetchone()[0])
lab=runpy.run_path('lab.py')['Lab'](hub,labrun,labtell,pins=labpins,app=VERSION);labbad=(LabProblem,lab.draft.__func__.__globals__['Refused'],lab.draft.__func__.__globals__['Bad'],improve.Stopped,runview.Denied);labview=dict(got=None)
try:lab.recover()
except OSError:pass   # a full disk: looked at again at the next start
def labmodel(room,stop,tell):
 """ask(messages, limit) of the model that answers in this chat, if DENBOX runs it itself, and end(). One process, no tools."""
 route=onmain(lambda:routes.decide(room,'chat',hub.active() or {}));m=route['model'] or {}
 if route['why'] or not m:raise LabProblem(route['why'] or 'Choose an AI model first: Preferences, Models.')
 if m.get('runtime') not in ('bundled','llama'):raise LabProblem('This needs a model that DENBOX AI runs itself on this Mac, because your text would leave DENBOX otherwise.')
 one=runpy.run_path('work.py')['Model'](env={**os.environ,**routes.env(route)},stop=stop,tell=tell)
 return (lambda messages,limit:one.ask(messages,limit)['said'].rpartition('</think>')[2]),one.close,dict(name=route['name'],key=route['key'])
def labask(text,room,what):
 """One proposal of the model, made in the background. The page gets it when it is there; nothing is kept."""
 def work(stop):
  end=None;lab.live=dict(id='ask',text=text,status='Loading the model',step=None);tell=lambda s:(lab.live.update(status=s),labtell(dict(live=dict(lab.live))));why=''
  try:ask,end,m=labmodel(room,stop,tell);tell('Working on it');v=dict(what(ask,stop,tell),model=m);labtell(dict(proposal=v))
  except labbad as e:why=str(e)
  except Exception as e:why='You stopped it.' if stop.is_set() else 'The model ended before it answered. Nothing was changed.'
  finally:
   if end:end()
   lab.live=None
   if why:labtell(dict(over='ask',why=why))
 labrun(text,work);return {}
def samefolder(*rows):
 """Whether two rows of the list of models name one folder. A downloaded model has a short path, a personal version the whole one."""
 a,b=(pathlib.Path(r['path']).resolve() if r and r.get('path') else None for r in rows);return a is not None and a==b
def labturn(i,example=False):
 """One question and its answer, from a chat they may be taken from."""
 r=onmain(lambda:store.db.execute("select t.question,t.response,t.kind,t.attached,r.id,r.title,r.temp,r.trashed,r.project,r.local,t.active from turns t join rooms r on r.id=t.room where t.id=?",(i if type(i) is int else 0,)).fetchone())
 if not r or r[7] or not r[1]:raise LabProblem('That answer is no longer there.')
 if r[2]:raise LabProblem('This is the report of a task, not an answer. It is not used here.')
 if example:
  if r[6]:raise LabProblem('This is a temporary chat. Nothing of it is kept, so it cannot become an example.')
  if (r[8] or '').startswith('Case: ') or 'case' in (r[9] or ''):raise LabProblem('This chat belongs to a legal case. Nothing of it is used for training.')
  if (r[9] or '').removeprefix('mended').strip():raise LabProblem('This chat used your documents, your voice or a task. An answer can repeat them, so nothing of it is used for training.')
  if onmain(lambda:store.db.execute("select 1 from turns where room=? and id<? and (kind='import' or coalesce(attached,'') not in ('','[]'))",(r[4],i)).fetchone()):raise LabProblem('A file was used earlier in this chat. The answer can repeat it, so it is not used for training.')
  if (r[3] or '[]')!='[]':raise LabProblem('This answer was written from files. They would not be in the example, so the model would learn to invent. Choose another answer.')
 return dict(id=i,question=r[0],answer=r[1],room=r[4],title=r[5])
def labdo(x):
 """Everything the page can ask of Model Lab. Each is one press of the owner, except view, page and preview, which change nothing."""
 what=x.get('do');s=lab.sets;i=x.get('set');me=x.get('version')
 if what in ('deleteset','removerow','cancel','retire','delete') and measuring:raise LabProblem(heavy())   # a test or a training would write its record again
 if what=='view':onmain(lab.settle);return dict(lab.view(),busy=measuring.get('about') or '',got=labview['got'])
 if what=='page':return s.view(i,x.get('start') or 0,x.get('only') if x.get('only') in ('review','approved','excluded') else '')
 if what=='newset':return s.new(x.get('name'))
 if what=='deleteset':v=s.delete(i);lab.forget(i);return dict(sets=v)
 if what=='consent':return s.consent(i,x.get('on') is True)
 if what=='bring':
  path=testpick() if TEST_FOLDERS else onmain(lambda:labpick('Choose a JSONL file with examples. DENBOX AI copies the examples; the file stays as it is.',files=['jsonl','json','txt']))
  return s.bring(i,path,x.get('rights')) if path else s.view(i)
 if what=='turn':return labturn(x.get('turn'),True)
 if what=='add':
  t=labturn(x.get('turn'),True);new=str(x.get('answer') or '').strip()
  if not new:raise LabProblem('Write the answer it should have given.')
  return s.add(i,[dict(role='user',content=str(x.get('question') or t['question'])),dict(role='assistant',content=new)],'Chat “%s”, message %d'%(t['title'],t['id']),x.get('rights'),'chat %d'%t['room'])
 if what=='row':return s.change(i,x.get('row'),**{k:x[k] for k in ('messages','rights','language','tags','state','why') if k in x})
 if what=='clean':r=next((r for r in s.read(i)['rows'] if r['id']==x.get('row')),None);return dict(messages=lab.sets.__class__.bring.__globals__['cleaned'](r['messages'])) if r else {}
 if what=='approveall':return s.approve(i)
 if what=='removerow':v=s.remove(i,x.get('row'));lab.forget(i);return v
 if what=='export':
  to=testpick() if TEST_FOLDERS else onmain(lambda:labsave('examples.jsonl'))
  if not to:return dict(saved=False)
  pathlib.Path(to).write_text(s.export(i),encoding='utf-8');return dict(saved=True)
 if what=='draft':return lab.draft({k:x.get(k) for k in ('base','set','name','licensed','recipe')})
 if what=='measure':return lab.measure(x.get('job'))
 if what=='train':return lab.approve(x.get('job'),x.get('mark'))
 if what=='cancel':return lab.cancel(x.get('job'))
 if what=='stop':
  if measuring.get('about'):measuring['stop'].set()
  return {}
 if what=='adapter':
  path=testpick() if TEST_FOLDERS else onmain(lambda:labpick('Choose the folder of an MLX adapter (adapter_config.json and adapters.safetensors). It is copied; the original stays as it is.',folders=True))
  return dict(lab.view(),made=lab.bring(path,x.get('base'),x.get('name'),x.get('note') or '')['id']) if path else lab.view()
 if what=='judge':return lab.judge(me)
 if what=='accept':return lab.accept(me,x.get('mark'))
 if what in ('activate','back'):
  if job or talk or agent.busy() or measuring:raise LabProblem('Wait until the current answer or task has finished.')
  v=lab.activate(me) if what=='activate' else lab.back();onmain(cool);labtell(dict(models=True));return v
 if what=='retire':v=lab.retire(me);labtell(dict(models=True));return v
 if what=='delete':v=lab.delete(me);labtell(dict(models=True));return v
 if what=='improve':
  t=labturn(x.get('turn'));wish=str(x.get('wish') or '');k=tries.key(t['id'],t['answer'],wish,onmain(lambda:(routes.decide(t['room'],'chat',hub.active() or {}).get('model') or {}).get('key')));tries.may(k)
  def make(ask,stop,tell):
   good=False
   try:v=improve.answer(ask,t['question'],t['answer'],wish,stop.is_set,tell);good=True;return dict(v,kind='answer',turn=t['id'],room=t['room'],old=t['answer'])
   finally:
    if not stop.is_set():tries.was(k,good)
  return labask('A proposal for one answer is being made',t['room'],make)
 if what=='voice':
  a=onmain(lambda:store.assistant(x.get('assistant'))) or dict(name='',instructions='',docs=[])
  return labask('Instructions are being proposed',x.get('room'),lambda ask,stop,tell:dict(improve.voice(ask,[str(t) for t in x.get('samples') or []],a['instructions'],str(x.get('wish') or '')),kind='voice',name=a['name'],docs=a['docs'] or []))
 if what=='try':
  text,q=str(x.get('instructions') or '')[:20000],str(x.get('question') or '').strip()[:4000]
  if not q:raise LabProblem('Write a question to try it with.')
  return labask('The instructions are being tried',x.get('room'),lambda ask,stop,tell:dict(kind='try',question=q,without=ask([dict(role='user',content=q)],600),with_=ask([dict(role='system',content=text),dict(role='user',content=q)],600)))
 if what=='recipe':
  f=s.frozen(i);e,_=lab.start(x.get('base'));g=lab.draft.__func__.__globals__;c=hub.config_of(e) or {}
  facts=dict(examples={k:len(v) for k,v in f['parts'].items()},letters_in_the_longest=max(sum(len(m['content']) for m in r) for r in f['parts']['train']),layers=c.get('num_hidden_layers'))
  return labask('Training settings are being proposed',x.get('room'),lambda ask,stop,tell:dict(improve.plan(ask,facts,{k:v[2] for k,v in g['PRESETS'].items()},lambda r:g['recipe'](r,facts['examples']['train'],facts['layers'])),kind='recipe'))
 if what=='preview':
  q=str(x.get('question') or '').strip()[:500]
  if not q:raise LabProblem('Write a question first.')
  K=runpy.run_path('knowledge.py');lost={}
  with contextlib.closing(K['connect']()) as c:found=K['search'](c,q,8,lost=lost)
  return dict(found=[dict(name=p['name'],page=p.get('page'),text=p['text'][:900]) for p in found],conflicts=improve.conflicts(found),lost=lost)
 if what=='made':   # only of the chat that is open
  toolbox=toolindex.built()
  def look():
   r=store.db.execute('select id,room,kind,stats,files,attached from turns where id=? and response is not null',(x.get('turn') if type(x.get('turn')) is int else 0,)).fetchone()
   if not r:raise LabProblem('That answer is no longer there.')
   t=dict(zip(('id','room','kind','stats','files','attached'),r));was_=json.loads(t['stats'] or '{}');run=was_.get('run') if t['kind'] and type(was_.get('run')) is int and t['room']==x.get('room') else None
   return t,was_.get('key'),((agent.one(run) or {}).get('steps') if run is not None else None)
  t,key,steps=onmain(look);return runview.made(t,x.get('room'),hub.installed().get(key) if isinstance(key,str) else None,steps,toolbox)
 if what=='tools':
  index=toolindex.Index().add(toolindex.built()+toolindex.connected(onmain(lambda:extend.offer(None))));seen=[]
  for kind in ('tool','action'):
   for f in index.find(x.get('text') or '',12,kind=kind,grants=('project','web','apps'),all_=True):r=index.get(f['id']);seen.append(dict(f,modes=r['modes'],inputs=list((r['input'].get('properties') or {}))[:12]))
  return dict(count=len(index),found=seen)
 raise LabProblem('That was not understood.')
def labpick(text,files=None,folders=False):
 panel=A.NSOpenPanel.openPanel();panel.setCanChooseFiles_(not folders);panel.setCanChooseDirectories_(folders);panel.setMessage_(text)
 if files:panel.setAllowedFileTypes_(files)
 return str(panel.URL().path()) if panel.runModal()==A.NSModalResponseOK else None
def labsave(name):
 panel=A.NSSavePanel.savePanel();panel.setNameFieldStringValue_(name);return str(panel.URL().path()) if panel.runModal()==A.NSModalResponseOK else None
if boot['safe']:
 # Safe mode: optional parts that could be the cause are off. Chats, files and the model still work.
 _skills=extend.skills;extend.offer=lambda *a,**k:{};extend.skills=lambda *a,**k:type(_skills(*a,**k))()
beat=[time.monotonic()];lastline=[time.monotonic()]
def heartbeat():
 beat[0]=time.monotonic();AppHelper.callLater(1,heartbeat)
def watchdog():
 """Notices a frozen window or a model worker that has stopped talking, and records it. Checks every 2 s, cheaply."""
 stalled=quiet=False;worker=None;began=0
 while not quitting.is_set():
  time.sleep(2);gap=time.monotonic()-beat[0]
  if gap>6 and not stalled:stalled=True;health.record('ui_stall','the window did not respond for %d s'%gap)
  elif gap<2 and stalled:stalled=False;health.record('ui_recovered','the window responds again')
  if job is not worker:worker=job;began=time.monotonic()
  silent=time.monotonic()-max(lastline[0],began)
  if job and job.poll() is None and silent>300 and not quiet:
   quiet=True;health.record('worker_silent','no output for %d s'%silent);AppHelper.callAfter(send,{'notice':'The model has not reported progress for 5 minutes. You can stop it with the Stop button.'})
  elif silent<300:quiet=False
def about():
 """What is on this Mac, measured when asked."""
 def size(p):
  p=pathlib.Path(p)
  if p.is_file():return p.stat().st_size
  return sum(os.lstat(os.path.join(d,f)).st_size for d,_,fs in os.walk(p.resolve()) for f in fs) if p.exists() else 0
 a=hub.active() or {}
 packs=[('image','Pictures'),('flux','Picture editing'),('video','Video'),('ltx','Video'),('gemma','Video prompts'),('speech','Speech'),('whisper','Transcription')]
 emit({'about':dict(version=VERSION,folder=str(pathlib.Path('.').resolve()),model=dict(id=a.get('repo') or a.get('model') or 'No model chosen',revision=str(a.get('commit') or '')[:12],bytes=a.get('size') or 0 if a.get('runtime')=='llama' else size(a['path']) if a.get('path') else 0,where='Cloud · '+a.get('provider','') if a.get('runtime')=='cloud' else hub.ENGINE['ENGINES'][a['runtime']]['name']+' at '+a['address'].split('://')[1] if a.get('address') else 'On this Mac'),packs=[[n,u,size(n)] for n,u in packs if pathlib.Path(n).exists()],
  stored=[[label,size(p)] for label,p in (('Chats, notes and settings','history.db'),('Files made in chats','artifacts'),('Legal cases','cases'),('Knowledge (your documents)','knowledge'),('Dropped files','imports'),('Agent undo copies','checkpoints'),('Do the rest: rules and lists of copies','rest'),('Set aside by repairs','repair-holding'),('Copy from an earlier upgrade','history.before-v2.db'))])})
unsaved={}   # turn → (answer, files, statistics) that the disk had no room for. Shown all the same, and tried again until it is saved
def putanswer(i,row):
 there=db.execute('update turns set partial=null,response=?,files=coalesce(?,files),stats=? where id=?',(*row,i)).rowcount;db.commit();return there
def keepanswer(i,*row):
 """Saves an answer. False if its message is no longer there. An answer that cannot be written is never lost while the app is open."""
 try:return putanswer(i,row)
 except store.Error as e:
  traceback.print_exc();db.rollback();first=not unsaved;unsaved[i]=row
  send({'notice':('An answer is not saved yet. '+(store.FULL.replace(' and try again','') if store.diskfull(e) else 'The chat database cannot be written.')+' DENBOX AI saves the answer as soon as it can. Do not quit before that.'),'stay':'answer'})
  if first:AppHelper.callLater(5,keepanswers)
  return 1
def keepanswers(again=True):
 """Tries the answers again that could not be saved."""
 if not unsaved:return
 try:
  for i,row in list(unsaved.items()):putanswer(i,row);del unsaved[i]
 except store.Error:
  db.rollback()
  if again:AppHelper.callLater(5,keepanswers)
  return history()
 send({'notice':'There is room again. The answer is saved now.','stay':'answer'});history()
answered_by={}   # turn → the model asked for it, its name and its key, recorded with its answer
stayed={}   # turn → what a cloud model or another program was not given, said below its answer
running={}   # turn → its run in the record that the command line and the local API write as well (runs.py)
def noting():
 """Writes the record beside the window, one thing after the other. It must never cost an answer."""
 record=None
 while True:
  what,i,facts=notes_.get()
  try:
   record=record or runpy.run_path('runs.py')['Record']()
   if what=='begin':
    key=facts.pop('key');e=hub.installed().get(key) or {};r=hub.TESTED['revision'](key,e) if hub.ENGINE['own'](e.get('runtime')) else None
    running[i]=record.begin('app',model=key,digest=hashlib.sha256(r.encode()).hexdigest() if r else None,**facts);record.step(running[i],'running')
   elif i in running:record.step(running.pop(i),what,**facts)
  except Exception:traceback.print_exc()
notes_=__import__('queue').SimpleQueue();threading.Thread(target=noting,daemon=True).start()
def noteborn(i,name,key):
 """An answer begins. A temporary chat and a legal case leave no line, and the words of a chat never go in."""
 r=db.execute('select r.temp,r.project,r.local from turns t join rooms r on r.id=t.room where t.id=?',(i,)).fetchone()
 if r and not r[0] and not (r[1] or '').startswith('Case: ') and 'case' not in (r[2] or ''):notes_.put(('begin',i,dict(name=name,key=key)))
def noteover(i,state,stats):
 s=stats if isinstance(stats,dict) else {};notes_.put((state,i,{k:s[k] for k in ('tokens','read','speed','cut') if k in s}))
lookups={}   # turn → what turnroom.py needs if the model says that this message needs something current
def folderword(q):
 """“Open my Secure Folder” and “Close my Secure Folder”, as a message: the sentence that answers it, or ''. What is in it never comes into a chat."""
 m=folders['ASKED'].fullmatch(q.strip())
 if not m:return ''
 if m[1]:
  if not safe.exists:return 'The Secure Folder is switched off, so there is nothing to close.'
  safe.close();return 'The Secure Folder is closed.'
 send({'folder':1});return 'The Secure Folder is in Preferences, Privacy. I opened that page. What is in it stays out of this chat.'
def lookup(q,i,slot,model,route,env,chosen,past,plain):
 """Whether the model is asked what this message needs, before it answers: a word for the worker, or None. Most messages are plain, and nothing changes for them."""
 if plain or caseenv().get('HARBOR_CASE'):return None
 hidden=db.execute('select temp from rooms where id=?',(store.current,)).fetchone()[0];never=store.prefs.get('chat.web')=='Never'
 if never or hidden or boot['safe'] or turnfit(model):return dict(kinds=[],closed=1,say='' if chosen else TURN['unseen'](q,'never' if never else 'hidden' if hidden else 'unable'))
 meant='' if chosen else TURN['meant'](q,past);q=meant or q   # “look it up”: the question before it
 at=(db.execute('select slot from turns where id=?',(i,)).fetchone() or (slot,))[0]   # this message is stored already, and is none of the answers before it
 def private(kept):
  """What of the person's own stands in this chat so far. The whole chat counts, not only the messages that go along: an answer can repeat what an earlier one had from a file."""
  return list(dict.fromkeys(TURN['knew'](kept,store.past(at,1<<30))+store.owned(at)))
 run_,kept=turns.before(store.current,slot);how=TURN['quick'](q,bool(kept),bool(chosen))
 if how=='local' and (say:='' if chosen else TURN['unseen'](q,'forbidden')):return dict(kinds=[],closed=1,say=say)
 if how=='local' and TURN['wants'](q):lookups[i]=dict(athome=True)   # forbidden, though it asks for something current: the answer says so
 if how=='local':return None
 def seen():
  """The files of the message as text, read on this Mac; of a picture the words in it. A model that sees gets the picture too."""
  out=[]
  for a in chosen:
   path='artifacts/'+a['file'];text=attachments.read_all([dict(path=path,name=a['name'],kind=a['kind'],sha256=a.get('sha256',''))],vision=False)[0]
   out.append((a['name'],text,path if a['kind']=='image' and model.get('kind')=='vision' else None))
  return out
 talked=[t for a,b,_ in past[-2:] for t in ('Owner: '+a[:280],'Answer: '+str(b or '')[:280])]
 lookups[i]=dict(text=q,env=env,who=route['name'],seen=seen if chosen else (),kept=kept,past=talked,knew=private(kept))
 if how!='maybe':return dict(kinds=[])
 return dict(kinds=TURN['offered'](q,bool(kept),bool(chosen),store.prefs.get('comporder')!='Off'),earlier=turns.brief(kept) if kept else '',meant=meant)
def finish(p,i,result):
 global job,background
 if job!=p:return
 job=None;done,background=background,None
 sweep()   # also after Stop
 if needs_:=result.pop('handoff',''):
  more=lookups.pop(i,None);more=None if (more or {}).get('athome') else more
  if p not in stopped and more and needs_=='act':noteover(i,'done',{});answered_by.pop(i,None);computing.pop(i,None);return compturn(dict(text=more['text'],said=more['text']),str((more.get('model') or '')),over=i)
  if p not in stopped and more:
   try:noteover(i,'done',{});answered_by.pop(i,None);computing.pop(i,None);turns.start(i,needs=needs_,**more);return history()
   except Exception as e:
    if not isinstance(e,(Problem,Trouble)):traceback.print_exc()
    db.rollback();result['answer']=str(e) if isinstance(e,(Problem,Trouble)) else 'This could not be looked up (%s). Send the message again.'%type(e).__name__
 if (lookups.pop(i,None) or {}).get('athome'):
  if p not in stopped and result.get('answer') and result.get('stats'):result['answer']+='\n\n*Nothing was looked up, because your message seems to ask for that. This is only what the model knows.*'
 rc=result.pop('_rc',0);broke=result.pop('broke',0);noteover(i,'cancelled' if p in stopped else 'failed' if broke or rc not in (0,None) or not result.get('stats') and result.get('answer','').startswith(('Worker failed','Could not finish')) else 'done',result.get('stats'));perf.remember(result.get('stats'),powermode()[0])
 try:
  if p in stopped:stopped.discard(p)
  elif broke or rc not in (0,None) or result.get('answer','').startswith(('Worker failed','Render failed','Stopped or interrupted')):
   if breaker.failed('model worker ended with code %s'%rc)=='DEGRADED':send({'notice':'The AI engine failed several times. Open Preferences, Diagnostics to restart it or see why.'})
  else:breaker.worked()
  if p is warm and (broke or not talk):cool()   # an engine that could not go on is not asked again: the next spoken question gets a new one
  if talk:heat()
 except Exception:traceback.print_exc()   # bookkeeping must not cost the answer or leave the chat waiting
 had,was=db.execute('select attached,stats from turns where id=?',(i,)).fetchone() or ('[]','')
 kept=[a['file'] for a in json.loads(had or '[]')]
 used=json.loads(was).get('skill') if was and was.startswith('{"skill"') else None
 result['answer']=store.plain(result['answer'])
 by=answered_by.pop(i,'');by=dict(model=by) if isinstance(by,str) else dict(model=by[0],**({'key':by[1]} if by[1] else {}))   # two models can have one name
 if by['model'] and isinstance(result.get('stats'),dict):result['stats'].update(by)   # which model wrote it, for versions and side by side
 elif by['model'] and not result.get('stats'):result['stats']=by
 left=stayed.pop(i,None);asked_=computing.pop(i,None);got=result.get('stats') if isinstance(result.get('stats'),dict) else {};got={k:got.pop(k) for k in ('took','of') if k in got}
 if asked_:result['stats']=dict(result.get('stats') or {},compute=compute.receipt(*asked_,got))   # what was asked for, and what the engine said it took
 if used:result['stats']=dict(result.get('stats') or {},skill=used)
 if left is not None:
  result['stats']=dict(result.get('stats') or {},away=1)   # see Store.outside
  if left:result['answer']+=store.KEPT+left+'*'
 if not keepanswer(i,result['answer'],json.dumps(kept+[f for f in result.get('files',[]) if f not in kept]),json.dumps(result['stats']) if result.get('stats') else ''):   # deleted for good while a scheduled task wrote it: what was made for it goes as well
  for f in result.get('files',[]):
   if pathlib.Path(f).name==f and f.startswith('Harbor-%d.'%i):(pathlib.Path('artifacts')/f).unlink(missing_ok=True)
  return history()
 try:store.keep_files_local([i]);db.commit()   # a file that was read and is in Knowledge or a case keeps its chat on this Mac
 except Exception:traceback.print_exc()
 history();talkanswer(i,result['answer'])
 try:companion(i,result,done)
 except Exception:traceback.print_exc()   # his bell or voice must never cost the answer
 if done:send({'finished':done})
 AppHelper.callAfter(answerwaiting)
def companion(i,result,elsewhere=None):
 """After an answer in a chat with a character: the mood he shows, and his voice if the owner chose one."""
 room,q=db.execute('select room,question from turns where id=?',(i,)).fetchone();who=store.character(room)
 if not who:return
 last=[a for a, in db.execute('select question from turns where room=? and active=1 and slot<(select slot from turns where id=?) order by slot desc limit 6',(room,i))]   # as when the answer was asked for
 answer=result.get('answer','');mood=cast.outcome(q,answer,bool(result.get('files')),last)
 send({'companion':dict(room=room,mood=mood,ready=1)})
 if elsewhere or talk or room!=store.current or answer=='Stopped or interrupted.' or not cast.COMMUNICATION[cast.setting(store.prefs,who,'talk')]['voice']:return
 aloud(answer,who)
def aloud(text,who=''):
 """Reads an answer aloud, and tells the page while it does."""
 global voice
 if voice and voice.poll() is None:voice.terminate()
 send({'companion':dict(speaking=1)});saying(text,lambda:send({'companion':dict(speaking=0)}),who)
tray=None;wide=None
def onscreen():
 """Applies what the owner chose for the window and the menu bar. Both are off until chosen."""
 global tray
 who=next(iter(cast.CHARACTERS));on=cast.setting(store.prefs,who,'on')=='On'
 window.setLevel_(A.NSFloatingWindowLevel if wide or on and cast.setting(store.prefs,who,'top')=='On' else A.NSNormalWindowLevel)
 show=on and cast.setting(store.prefs,who,'menubar')=='On'
 if show and not tray:
  name=cast.CHARACTERS[who]['name'];tray=A.NSStatusBar.systemStatusBar().statusItemWithLength_(A.NSVariableStatusItemLength)
  tray.button().setTitle_(name);tray.button().setToolTip_(name+' in DENBOX AI');m=A.NSMenu.new()
  for label,script in (('Open DENBOX AI',''),('New chat with '+name,"charNew('%s')"%who),('Small window on top, or back','charSmall()'),(name+'’s settings',"charOpen('%s')"%who)):
   item=m.addItemWithTitle_action_keyEquivalent_(label,'trayCommand:','');item.setTarget_(delegate);item.setRepresentedObject_(script)
  tray.setMenu_(m)
 elif not show and tray:A.NSStatusBar.systemStatusBar().removeStatusItem_(tray);tray=None
def zoomed():
 """The size of everything in the window, as chosen by the owner; anything unknown is the usual size."""
 size={'110 %':1.1,'125 %':1.25,'150 %':1.5,'175 %':1.75,'200 %':2}.get(store.prefs.get('zoom'),1)
 if view.pageZoom()!=size:view.setPageZoom_(size)
 return size
def small(on):
 """A small window that stays on top, and back to the size it had."""
 global wide
 if on and not wide:
  size=zoomed();width=min(760,440*size);wide=window.frame();window.setFrameAutosaveName_('');window.setMinSize_((width-20,520))   # the usual size stays the remembered one
  area=(window.screen() or A.NSScreen.mainScreen()).visibleFrame()
  window.setFrame_display_animate_(((area.origin.x+area.size.width-width-20,area.origin.y+20),(width,min(680*size,area.size.height-40))),True,False)
 elif not on and wide:
  window.setMinSize_((760,540));window.setFrameAutosaveName_('HarborStudio')
  window.setFrame_display_animate_(wide,True,False);wide=None   # after the name: setting a name brings back the frame stored under it
 onscreen();send({'companion':dict(small=bool(wide))})
donations=__import__('types').SimpleNamespace(**runpy.run_path('donate.py'))
def donation(which):
 try:return donations.wallet(which)
 except Exception as e:return dict(error='The donation details could not be checked, so nothing is shown. (%s)'%type(e).__name__)
def progress(v,worker=None,turn=None,checkpoint=False):
 if worker is not None and worker is not job:return
 if checkpoint:
  try:
   with db:
    db.execute('''update turns set partial=? where id=? and response is null
                  and room in (select id from rooms where temp=0)''',(v['stream'],turn))
  except Exception:traceback.print_exc()
 if 'extract' in v:
  try:db.execute('update turns set extract=? where id=?',(str(v['extract'])[:60000],int(v['turn'])));db.commit()
  except store.Error:traceback.print_exc();db.rollback()   # a full disk; the answer itself goes on
  return
 if background is None or background[0]==store.current:send(v)
def staging(paths,room,tokens):
 """Prepares attached files away from the main thread. Nothing is read by a model here."""
 for (source,name,temp),token in zip(paths,tokens):
  card=None
  try:
   card=attachments.stage(source,name)
   def keep(card=card):
    if store.db.execute('select 1 from rooms where id=?',(room,)).fetchone() is None:raise ValueError('That chat no longer exists.')
    store.stage(room,card)
   onmain(keep)
   AppHelper.callAfter(lambda token=token,card=card:send({'prepared':token,'room':room,'id':card['id'],'staged':store.staged()}))
  except Exception as e:
   if card and not any(c['id']==card['id'] for c in onmain(lambda:store.staged(room))):(attachments.DRAFTS/pathlib.Path(card['file']).name).unlink(missing_ok=True)
   message=str(e) if isinstance(e,(attachments.Refused,ValueError)) else 'There is not enough free disk space to attach this file.' if store.diskfull(e) else 'This file could not be prepared.'
   AppHelper.callAfter(lambda token=token,message=message:send({'prepareFailed':token,'error':message}))
  finally:
   if temp:pathlib.Path(source).unlink(missing_ok=True)
linking=[None]   # the project that is being started, until its files are read and the model, if any, has answered
def linkedfile(path,name,sha256='',going=lambda:None):
 """The text of a prepared attachment, read as for a message. Refused when only a part can be read: a cost that was left out would be missing from every sum. going: asked before each page; it raises when nobody waits for the text any more."""
 going()
 try:text,cut=attachments.extracted(path,going=going)
 except ValueError:raise ValueError('“%s” has no text that can be read.'%name) from None
 if cut:raise ValueError('“%s” could not be read whole, so nothing was made from it. %s'%(name,cut))
 return dict(name=name,ext=path.suffix.lower(),text=text,sha256=sha256)
def linkederror(message):send({'linked':{'error':{'kind':'refused','message':message}}})
def linkedact(action,x):
 room,op,data,base,pid=store.current,x.get('op'),x.get('data'),x.get('base'),x.get('id')
 try:
  if action=='linked':
   if op=='start':return linkedstart(room,data)
   if op=='stop':
    mine,linking[0]=linking[0],None
    if mine and job and job is mine.get('job'):stopped.add(job);quell(job)
    return send({'linked':{'busy':None}})
   for v in LINKED['handle'](store.db,room,op,data,base,pid):send(v)
   return
  if type(base) is not int:raise ValueError('This request does not say what it was made for.')
  LINKED['check'](store.db,room,pid,base)
  if action=='linkedSave':
   name,raw=LINKED['export_bytes'](store.db,pid,x.get('format'))
   panel=A.NSSavePanel.savePanel();panel.setNameFieldStringValue_(name)
   if panel.runModal()!=A.NSModalResponseOK:return
   part=None
   try:   # the chosen file is replaced only by a whole one
    target=pathlib.Path(panel.URL().path())
    with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as f:part=pathlib.Path(f.name);f.write(raw);f.flush();os.fsync(f.fileno())
    os.replace(part,target)
   except OSError:
    if part:part.unlink(missing_ok=True)
    return linkederror('Could not save the file. Check free space and choose a writable folder.')
   return send({'notice':'Saved'})
  panel=A.NSOpenPanel.openPanel();panel.setAllowedFileTypes_(['txt','md','csv','tsv','pdf','docx','xlsx','pptx'])
  if panel.runModal()!=A.NSModalResponseOK:return
  chosen=pathlib.Path(panel.URL().path());key=x.get('key')
  def reading():
   card=file=None;why=''
   try:
    card=attachments.stage(chosen,chosen.name);file=linkedfile(attachments.DRAFTS/card['file'],card['name'],card['sha256'])
   except ValueError as e:why=str(e)
   except Exception:traceback.print_exc();why='This file could not be read.'
   finally:
    if card:(attachments.DRAFTS/card['file']).unlink(missing_ok=True)
   def done():
    if why:return linkederror(why)
    try:pages=LINKED['replace_source'](store.db,room,pid,base,key,file)
    except Exception as e:pages=LINKED['failed'](store.db,room,pid,e)
    for v in pages:
     if store.current==room:send(v)
   AppHelper.callAfter(done)
  threading.Thread(target=reading,daemon=True).start()
 except Exception as e:
  for v in LINKED['failed'](store.db,room,pid,e):send(v)
def linkedroute(room):
 """The model that reads the files of a new project: only one that DENBOX runs on this Mac, or none."""
 route=routes.decide(room,'documents',hub.active(),anyway=True);m=route['model']
 return (route,m) if m and not route['why'] and hub.ENGINE['own'](m['runtime']) else (route,None)
def linkedbusy():return 'The model is busy. Wait until it has finished, or stop it.' if job or agent.busy() or measuring else 'End voice chat first. Both use the same model.' if talk else ''
def linkedstart(room,data):
 request,ids=LINKED['request_of'](data)
 if linking[0]:return linkederror('A project is being made already.')
 if caseenv().get('HARBOR_CASE'):return linkederror('This is not available in a legal case.')
 if db.execute('select temp from rooms where id=?',(room,)).fetchone()[0]:return linkederror('A temporary chat cannot hold a project.')
 cards={c['id']:c for c in store.staged(room)}
 if any(i not in cards for i in ids):return linkederror('An attachment is no longer there. Check the files and try again.')
 if linkedroute(room)[1] and linkedbusy():return linkederror(linkedbusy())
 mine=linking[0]=dict(room=room,cards=[cards[i] for i in ids])
 send({'linked':{'busy':'Reading your files'}})
 def going():
  if linking[0] is not mine:raise InterruptedError
 def reading():
  made=None;why=''
  try:
   files=[linkedfile(attachments.DRAFTS/pathlib.Path(c['file']).name,c['name'],c.get('sha256',''),going) for c in mine['cards']]
   going();made=LINKED['begin'](files,request)
  except InterruptedError:return   # stopped
  except ValueError as e:why=str(e)
  except Exception:traceback.print_exc();why='These files could not be read.'
  AppHelper.callAfter(linkedmodel,mine,made,why)
 threading.Thread(target=reading,daemon=True).start()
def linkedmodel(mine,made,why):
 """The files are read. With a model on this Mac its worker is asked, under the one gate for the model; without one the project is made at once."""
 global job,background
 if linking[0] is not mine:return   # stopped
 try:
  if why:raise ValueError(why)
  route,model=linkedroute(mine['room'])
  if not model:return linkedmade(mine,made,{})
  if linkedbusy():raise ValueError(linkedbusy())
  cool();giveway()
  p=job=mine['job']=subprocess.Popen(['./q4run','linkedworker.py'],env={**os.environ,**tuned(),**routes.env(route)},stdin=-1,stdout=-1,text=True,start_new_session=True)
  background=(mine['room'],'Make something')   # no message waits for this worker, so the chats stay usable
  if ours(model):link.born('answer',job)
  threading.Thread(target=linkedrun,args=(mine,made,p),daemon=True).start()
 except Exception as e:
  linking[0]=None;send({'linked':{'busy':None}})
  if not isinstance(e,ValueError):traceback.print_exc()
  linkederror(str(e) if isinstance(e,ValueError) else 'The project could not be made.')
def linkedrun(mine,made,p):
 outputs={};why='The model ended without an answer.'
 try:
  p.stdin.write(json.dumps(dict(prompts=made['prompts']))+'\n');p.stdin.close()
  for line in p.stdout:
   lastline[0]=time.monotonic()
   try:v=json.loads(line)
   except ValueError:continue
   if not isinstance(v,dict):continue
   if isinstance(v.get('outputs'),dict):   # one reply after the other: those that came are used, also when the model breaks off later
    outputs.update(v['outputs']);why='' if all(q['name'] in outputs for q in made['prompts']) else 'The model ended before it had answered everything.'
   elif isinstance(v.get('error'),str):why=v['error']
   elif isinstance(v.get('status'),str):AppHelper.callAfter(send,{'linked':{'busy':v['status']}})
  p.wait(timeout=10)
 except Exception:
  traceback.print_exc();quell(p)
 AppHelper.callAfter(linkedended,mine,made,p,outputs,why)
def linkedended(mine,made,p,outputs,why):
 global job,background
 if job is not p:return
 job=None;background=None
 if talk:heat()
 if p in stopped:
  stopped.discard(p);linking[0]=None;send({'linked':{'busy':None}})   # stopped: nothing is made
 elif linking[0] is mine:
  linkedmade(mine,made,outputs)
  if why:send({'notice':('The model helped only in part. ' if outputs else 'The files were read without the model. ')+why})
 AppHelper.callAfter(answerwaiting)
# ---------- Do the rest (rest.py, restdesk.py): this gives it the file panels, the text of files, the model on this Mac, the window of another app and the voice
restdesk=runpy.run_path('restdesk.py')
def restpick(kind):
 """The paths the owner picks in a panel of macOS, or None. files: to be named; named: files with good names already; folder: for the copies; rule: a rule from another computer."""
 if TEST_FOLDERS:return (testpick() or '').splitlines() or None
 panel=A.NSOpenPanel.openPanel();panel.setCanChooseFiles_(kind!='folder');panel.setCanChooseDirectories_(kind=='folder');panel.setCanCreateDirectories_(kind=='folder');panel.setAllowsMultipleSelection_(kind in ('files','named'))
 if kind!='folder':panel.setAllowedFileTypes_(['json'] if kind=='rule' else list(restdesk['KINDS']))
 panel.setMessage_({'files':'Choose the files that should get better names. They are only read, and stay as they are.','named':'Choose files that you have already named well. DENBOX reads how you did it. They stay as they are.','folder':'Choose where the copies go. No file there is replaced.','rule':'Choose a rule file of DENBOX.'}[kind])
 return [str(u.path()) for u in panel.URLs()] if panel.runModal()==A.NSModalResponseOK else None
def restroute(which=''):
 """The model for this work: the one chosen for the panel, if DENBOX runs it itself on this Mac."""
 r=comproute({'model':which});m=r['model'] or {};why=r['why'] or ('' if m else hub.trouble() or 'No AI model is chosen.')
 if m and not why and not hub.ENGINE['own'](m.get('runtime')):why='Only a model that DENBOX runs on this Mac reads these files. The names can still be made without it.'
 return dict(key=r['key'],name=r['name'],why=why)
def restask(prompts,shown,done,status):
 """Asks the model that was shown, once, in a program of its own. Returns a way to stop it."""
 global job,background
 if linkedbusy():raise ValueError(linkedbusy())
 route=comproute({'model':shown['key']});model=route['model']
 if not model or route['key']!=shown['key'] or restroute(shown['key'])['why']:raise ValueError('The model changed after it was shown. Try again to use the one that is shown now.')
 cool();giveway();p=job=subprocess.Popen(['./q4run','linkedworker.py'],env={**os.environ,**tuned(),**routes.env(route)},stdin=-1,stdout=-1,text=True,start_new_session=True);background=(store.current,'Do the rest')
 if ours(model):link.born('answer',job)
 def restrun():
  answers={};why='The model ended without an answer.'
  try:
   p.stdin.write(json.dumps(dict(prompts=prompts))+'\n');p.stdin.close()
   for line in p.stdout:
    lastline[0]=time.monotonic()
    try:v=json.loads(line)
    except ValueError:continue
    if not isinstance(v,dict):continue
    if 'used' in v and v['used']!=shown['key']:answers={};why='Another model than the one shown was loaded, so its answer was not used.';stopped.add(p);quell(p);break
    if isinstance(v.get('outputs'),dict):answers.update({str(k):str(t) for k,t in v['outputs'].items()});why='' if all(q['name'] in answers for q in prompts) else 'The model ended before it had answered everything.'
    elif isinstance(v.get('error'),str):why=v['error']
    elif isinstance(v.get('status'),str):AppHelper.callAfter(status,{'Reading your files':'The model on this Mac is looking'}.get(v['status'],v['status']))
   p.wait(timeout=10)
  except Exception:traceback.print_exc();quell(p)
  def restended():
   global job,background
   if job is p:job=None;background=None
   stopped.discard(p)
   if talk:heat()
   done(answers,why);AppHelper.callAfter(answerwaiting)
  AppHelper.callAfter(restended)
 threading.Thread(target=restrun,daemon=True).start()
 def halt():
  if job is p:stopped.add(p);quell(p)
 return halt
def restopen(path,bundle,stop):
 """Opens the index in the app the owner chose, behind the others, and reads what its window says now. (name of the app, text)"""
 app=onmain(lambda:next((dict(a) for a in comps['choices'](openapps(),control['refusal']) if a['bundle']==bundle),None))
 if not app:raise ValueError('This app cannot be used for it. Choose another one.')
 def go():
  url=A.NSWorkspace.sharedWorkspace().URLForApplicationWithBundleIdentifier_(bundle)
  if url is None:return False
  c=A.NSWorkspaceOpenConfiguration.configuration();c.setActivates_(False);c.setAddsToRecentItems_(False);A.NSWorkspace.sharedWorkspace().openURLs_withApplicationAtURL_configuration_completionHandler_([A.NSURL.fileURLWithPath_(path)],url,c,None);return True
 if not onmain(go):raise ValueError('That app is not on this Mac any more.')
 text='';name=os.path.basename(path)
 try:
  for _ in range(24):
   if stop.wait(.5):raise ValueError('You stopped it.')
   pid=onmain(lambda:next((p['pid'] for p in openapps() if p['bundle']==bundle),0))
   if not pid:continue
   v=appwin.ask('read',stop,pid=pid)
   if v.get('noaccess'):raise ValueError('macOS does not allow DENBOX Control to read windows yet. Allow it under Computer use, then try again. The index is open for you to look at.')
   if v.get('barred') or v.get('stranger'):raise ValueError('This app cannot be read. Choose another one.')
   mine=[w for w in re.split(r'(?m)^## Window: ',v.get('text') or '') if w.split('\n',1)[0].startswith((name,name.rsplit('.',1)[0]))]
   if mine and len(mine[0])>len(name)+40:text=mine[0].split('\n',1)[1];break
 except (browse['Trouble'],control['Trouble']) as e:raise ValueError(str(e))
 finally:appwin.close()
 if not text:raise ValueError('The window of %s did not show the index in time. Nothing was compared.'%app['name'])
 return app['name'],text
def resttext(path,going):
 return attachments.extracted(path,going=going)
def restsay(text):
 if store.prefs.get('compsay')=='On' and not talk and not dictating:saying(text)
rests=restdesk['Desk']('rest',__import__('types').SimpleNamespace(pick=restpick,text=resttext,later=lambda f:AppHelper.callAfter(f),tell=lambda v:send({'rest':v}),model=restroute,ask=restask,openfile=restopen,reveal=lambda p:A.NSWorkspace.sharedWorkspace().activateFileViewerSelectingURLs_([A.NSURL.fileURLWithPath_(p)]),say=restsay))
def restdo(x):
 """Everything the panel “Do the rest” can ask. Each is one press or one sentence of the owner."""
 op,a=x.get('op'),x.get('args') or {}
 if op in ('choose','more','show','make','learn') and (why:=compno()):raise Problem(why.replace('Tasks','These tasks',1))
 try:v=rests.do(op,a if isinstance(a,dict) else {})
 except (restdesk['Bad'],restdesk['Refused'],ValueError) as e:raise Problem(str(e))
 return dict(v,apps=comps['choices'](openapps(),control['refusal']),dictate=dictates(),no=compno()) if op=='view' else v
def linkedmade(mine,made,outputs):
 linking[0]=None;room=mine['room'];send({'linked':{'busy':None}})
 try:pages=LINKED['finish'](store.db,room,made,outputs)
 except Exception as e:
  traceback.print_exc();return linkederror('The project could not be saved. '+(store.FULL if store.diskfull(e) else 'Your files are still attached.'))
 project=pages[0]['linked'].get('view')
 if project:   # the project has its own copy of the text, so the files leave the message box
  for c in mine['cards']:
   if store.unstage(c['id'],room):(attachments.DRAFTS/pathlib.Path(c['file']).name).unlink(missing_ok=True)
  if not db.execute('select 1 from turns where room=?',(room,)).fetchone():db.execute("update rooms set title=? where id=? and title in ('New chat','First conversation')",(project['title'],room));db.commit()
  history()
 if store.current==room:
  for v in pages:send(v)
 else:send({'notice':'Your project is ready in its chat.' if project else pages[0]['linked']['error']['message']})
sceneasking=[None]   # the question about a 3D scene that the model on this Mac is answering
def sceneact(action,x):
 room,op,data,base,sid=store.current,x.get('op'),x.get('data'),x.get('base'),x.get('id')
 if action!='scene':op=action
 try:
  if action=='scene':
   if op=='stop':
    mine,sceneasking[0]=sceneasking[0],None
    if mine and job and job is mine.get('job'):stopped.add(job);quell(job)
    return send({'scene':{'busy':None}})
   if op in ('ask','create') and caseenv().get('HARBOR_CASE'):raise ValueError('This is not available in a legal case.')
   if op=='ask':return sceneask(room,sid,SCENE['ask_of'](data))
   for v in SCENE['handle'](store.db,room,op,data,base,sid):send(v)
   return
  if action=='sceneSave':
   name,raw=SCENE['export_bytes'](store.db,room,sid,x.get('format'),data)
   panel=A.NSSavePanel.savePanel();panel.setNameFieldStringValue_(name)
   if panel.runModal()!=A.NSModalResponseOK:return send({'scene':{'saved':{'id':sid,'format':x['format'],'cancelled':True}}})
   part=None
   try:   # the chosen file is replaced only by a whole one
    target=pathlib.Path(panel.URL().path())
    with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as f:part=pathlib.Path(f.name);f.write(raw);f.flush();os.fsync(f.fileno())
    os.replace(part,target)
   except OSError:
    if part:part.unlink(missing_ok=True)
    raise ValueError('Could not save the file. Check free space and choose a writable folder.') from None
   return send({'scene':{'saved':{'id':sid,'format':x['format'],'file':target.name}}})
  SCENE['check'](store.db,room,sid)
  panel=A.NSOpenPanel.openPanel();panel.setAllowedFileTypes_(list(SCENE['IMPORTS']))
  if panel.runModal()!=A.NSModalResponseOK:return send({'scene':{'imported':{'id':sid,'cancelled':True}}})
  chosen=pathlib.Path(panel.URL().path())
  def reading():
   try:
    if not chosen.is_file():raise ValueError('This file could not be read.')
    with chosen.open('rb') as f:raw=f.read(SCENE['WHOLE']+1)
    pages=[SCENE['imported'](sid,chosen.name,raw)]
   except OSError:pages=SCENE['failed'](None,room,sid,ValueError('This file could not be read.'),action)
   except Exception as e:pages=SCENE['failed'](None,room,sid,e,action)
   def done():
    for v in pages:
     if store.current==room:send(v)
   AppHelper.callAfter(done)
  threading.Thread(target=reading,daemon=True).start()
 except Exception as e:
  for v in SCENE['failed'](store.db,room,sid,e,op):send(v)
def sceneask(room,sid,text):
 """Asks the model for changes of a scene, with the worker and under the gate of “Make something”: only a model that DENBOX runs on this Mac, never another one. The page checks the reply."""
 global job,background
 SCENE['check'](store.db,room,sid);route,model=linkedroute(room)
 if not model:raise ValueError('No model that DENBOX runs on this Mac can be used in this chat now. You can change everything with the controls beside the scene.')
 if linkedbusy():raise ValueError(linkedbusy())
 cool();giveway()
 p=job=subprocess.Popen(['./q4run','linkedworker.py'],env={**os.environ,**tuned(),**routes.env(route)},stdin=-1,stdout=-1,text=True,start_new_session=True)
 mine=sceneasking[0]=dict(room=room,id=sid,job=p)
 background=(room,'3D workspace')   # no message waits for this worker, so the chats stay usable
 if ours(model):link.born('answer',job)
 send({'scene':{'busy':'Waiting for the model'}})
 threading.Thread(target=scenerun,args=(mine,text,p),daemon=True).start()
def scenerun(mine,text,p):
 reply=None;why='The model ended without an answer.'
 try:
  p.stdin.write(json.dumps(dict(prompts=[dict(name='scene',text=text,limit=1500)]))+'\n');p.stdin.close()
  for line in p.stdout:
   lastline[0]=time.monotonic()
   try:v=json.loads(line)
   except ValueError:continue
   if not isinstance(v,dict):continue
   if isinstance(v.get('outputs'),dict):
    if isinstance(v['outputs'].get('scene'),str):reply=v['outputs']['scene'][:100000]
   elif isinstance(v.get('error'),str):why=v['error']
   elif isinstance(v.get('status'),str):AppHelper.callAfter(send,{'scene':{'busy':'Working out the change' if v['status']=='Reading your files' else v['status']}})
  p.wait(timeout=10)
 except Exception:
  traceback.print_exc();quell(p)
 AppHelper.callAfter(sceneended,mine,p,reply,why)
def sceneended(mine,p,reply,why):
 global job,background
 if job is not p:return
 job=None;background=None
 if talk:heat()
 halted=p in stopped;stopped.discard(p)
 if sceneasking[0] in (mine,None):sceneasking[0]=None
 send({'scene':{'busy':None}})
 if not halted and store.current==mine['room']:
  for v in [{'scene':{'reply':reply,'id':mine['id']}}] if reply else SCENE['failed'](store.db,mine['room'],mine['id'],ValueError(why),'ask'):send(v)
 AppHelper.callAfter(answerwaiting)
def run(p,i,payload,grant=None):
 result=cutshort('');partial='';complete=False;code=None;taken=True
 try:
  try:p.stdin.write(json.dumps(payload[:3]+([grant] if grant else []))+'\n');p.stdin.close()   # the key for a cloud model or another program goes only through this pipe
  except OSError:taken=False   # it ended before it had read a long request. How it ended is read below, as for a short one
  next_save=0
  for line in p.stdout:
   lastline[0]=time.monotonic()
   # A line that is not a JSON object (the last line cut off by Stop, a stray print) is skipped, as coordinator.py
   # does with its own worker. It must not throw away the reply received so far.
   try:v=json.loads(line)
   except ValueError:continue
   if not isinstance(v,dict):continue
   if isinstance(v.get('died'),int):code=v['died'];continue
   if v.get('handoff') and not complete and v['handoff'] in TURN['HANDED']:result=dict(cutshort(''),handoff=v['handoff']);complete=True;continue
   if isinstance(v.get('answer'),str):
    result=cutshort(partial,v=v,quiet=p in stopped);partial='';complete=True
    if not isinstance(v.get('files'),list) or not all(isinstance(f,str) for f in v['files']):result['files']=[]
   elif 'answer' not in v and not complete:
    if 'stream' in v and not isinstance(v['stream'],str):continue
    if v.get('stream'):v['stream']=store.streamed(v['stream'])
    partial=v.get('stream') or partial
    save=bool(v.get('stream')) and lastline[0]>=next_save
    if save:next_save=lastline[0]+1
    AppHelper.callAfter(progress,v,p,i,save)
  if not complete and p.returncode is None:
   # It ended without an answer, perhaps killed: an engine it started must not go on alone. How it ended is read first.
   try:code=code or p.wait(timeout=1)
   except subprocess.TimeoutExpired:pass
   try:os.killpg(p.pid,signal.SIGKILL)
   except (ProcessLookupError,PermissionError):pass
  try:p.wait(timeout=10)
  except subprocess.TimeoutExpired:
   # Its output has ended but the process has not. What it said is kept, and it is not left holding the model.
   try:os.killpg(p.pid,signal.SIGKILL);p.wait(timeout=5)
   except (OSError,subprocess.TimeoutExpired):pass
  if not (taken or complete or partial or p in stopped):result={'answer':'Worker failed. Retry with a shorter request.'}   # a signal has its own words below
  if isinstance(payload[1],str) and len(payload)>3 and payload[3]=='temp':pathlib.Path(payload[1]).unlink(missing_ok=True)
 except Exception:
  if not complete:result=cutshort(partial) if p in stopped else {'answer':'Worker failed. Retry with a shorter request.'}   # Stop also breaks the pipe that a long request is still going through
 if partial or not complete and (code or 0)<0 and p not in stopped:result=cutshort(partial,None if p in stopped else code)
 result['_rc']=p.returncode if code is None else code
 AppHelper.callAfter(finish,p,i,result)
made=dict(on=False,name='',waits=0,answer=None,note='')   # a page made in a chat that is open in the window. If it never stops, the window stops with it
def madecheck(name=''):
 """While a made page is open, the window is asked every 3 s whether it still reacts. After four questions without an answer the process that draws it is ended: the window comes back without that page."""
 if name:
  made['name']=name
  if made['on']:return
  made.update(on=True,waits=0,answer=None)
 elif made['answer'] is False:return made.update(on=False)   # no made page is open any more
 elif made['waits'] and made['answer'] is None:
  made['waits']+=1
  if made['waits']>4:
   made.update(on=False,note='The page “%s” did not stop, so the window was started again without it. Your chats are saved. The page starts only when you press its name in the chat.'%made['name']+(' What was not saved in open files is lost.' if dev.unsaved+getattr(dev,'edited',0) else ''))
   pid=view._webProcessIdentifier() if view.respondsToSelector_('_webProcessIdentifier') else 0
   return os.kill(pid,9) if pid>0 else reopen(made['note'])
 else:made.update(waits=0,answer=None)
 if not made['waits']:
  made['waits']=1;view.evaluateJavaScript_completionHandler_("!!document.querySelector('#preview iframe,.inline iframe')",lambda v,e:made.update(answer=bool(v)))
 AppHelper.callLater(3,madecheck)
pageends=[];shown=['<h2>Could not initialize offline preview protection.</h2>']   # the page, from the moment its block rule is in place
class Controller(A.NSObject, protocols=[objc.protocolNamed('WKScriptMessageHandler')]):   # with WKNavigationDelegate named here too, PyObjC no longer knows how to answer the question below
 def webView_decidePolicyForNavigationAction_decisionHandler_(self,v,a,decide):
  """The window keeps the page it started with: whatever took its place, a file dropped on a preview for instance, could ask the app for everything."""
  f=a.targetFrame();to=str(a.request().URL())
  if f and f.isMainFrame() and a.navigationType()==W.WKNavigationTypeReload:return decide(0)   # Reload in macOS's own menu: the page has no address, so an empty one would come
  decide(int(bool(f) and (to.split('#')[0]=='about:blank' if f.isMainFrame() else to.startswith(('data:','denbox-page:','about:')))))
 def webViewWebContentProcessDidTerminate_(self,v):
  """The process that draws the page has ended, for example because memory ran out: the page comes back by itself, but not in an endless loop."""
  t=time.monotonic();pageends[:]=[x for x in pageends if x>t-60]+[t];keeptyped();dev.unsaved=dev.edited=0;dev.shut()   # the new page knows none of the old terminals
  v.loadHTMLString_baseURL_(shown[0] if len(pageends)<3 else '<meta name="color-scheme" content="light dark"><body style="font:15px system-ui;padding:60px"><h2>The window cannot be shown at the moment</h2><p>Your chats are saved. Close other programs that use much memory, then quit DENBOX AI and open it again.',None)
 def userContentController_didReceiveScriptMessage_(self,c,msg):
  if not msg.frameInfo().isMainFrame():return
  # An error in one action must not close the app and take unsaved work with it.
  x=None
  try:
   x=json.loads(msg.body())
   if isinstance(x,dict):x.pop('_stored',None);x.pop('_yes',None)
   self.act(x)
   if talk and store.current!=talk['room']:talkstop('moved')
  except Exception as e:
   traceback.print_exc();db.rollback()
   if isinstance(x,dict) and x.get('action')=='ask':
    if '_stored' not in x:
     back=not x.get('made') and (not x.get('replace') or x.get('edit'))   # words the person typed go back into the box; "Regenerate" and buttons typed none
     return send({'notice':'Could not send. '+(store.FULL+' Your message is still in the box.'*bool(back) if store.diskfull(e) else store.DAMAGED if store.damaged(e) else 'Check your attachments and try again.'),**({'keep':x.get('q',''),'skill':x.get('skill'),'retryEdit':x.get('replace'),'retryRoom':x.get('room')} if back else {})})
    if not job:
     db.execute('update turns set response=? where id=? and response is null',('The model could not start. Try regenerating this answer.',x['_stored']))
     db.commit();history()
    return send({'notice':'Your message was saved. Check the chat before retrying.'})
   if isinstance(x,dict) and x.get('action')=='promptSave':
    return send({'promptResult':x.get('request'),'promptError':'Could not save this prompt. Check available storage and try again.'})
   send({'notice':'That was not saved. '+store.FULL if store.diskfull(e) else 'That did not work. '+store.DAMAGED if store.damaged(e) else 'That did not work ('+type(e).__name__+').'})
 @objc.python_method
 def act(self,x):
  global job,voice
  action=x.get('action')
  if action in ('cloudYes','cloudNo'):
   # The answer to "Send this to the cloud?" (or to another computer). It counts once, for the text that was shown and the chat it was shown in.
   p,asked[0]=asked[0],None
   if action=='cloudNo':return
   if not isinstance(p,dict) or p['mark']!=x.get('mark') or p['room']!=store.current:return send({'notice':'That question is no longer open, so nothing was sent. Send the message again.'})
   secrets=[s for s in x.get('secrets') or [] if isinstance(s,str)]
   x.clear();x.update(p['x'],_yes=dict(mark=p['mark'],block=p['block'],secrets=secrets));action='ask'
  if action=='edited':dev.edited=int(x.get('n')==1);return   # a file of a chat is being edited in the side panel
  if action=='unsent':   # Return while an answer is written: the text waits in the page, and nothing has read it
   if cast.danger(x.get('text')):send({'help':True})
   return
  if action in('typing','draft') and isinstance(x.get('text'),str):x['text']=folders['out'](x['text'])[0]   # a draft is stored too
  if action=='opened':return send({'opened':1})   # after 'new' and 'select', so the page knows that they are done, whatever became of them
  if action=='typing':
   room=x.get('id')
   if type(room) is int and room==store.current and isinstance(x.get('text'),str):
    typed[room]=x['text'][:200000]
   return
  if action=='net':return send({'net':meter.view()})
  if action=='load':
   global said_boot
   zoomed();history()
   if made['note']:send({'stay':'madepage','notice':made['note']});made['note']=''
   if not said_boot:
    said_boot=True
    AppHelper.callLater(2,goon);AppHelper.callLater(2,answerwaiting);AppHelper.callLater(3,autostart)
    if boot['loop']:send({'safeOffer':1})
    said=(['DENBOX AI did not close normally last time. Your chats are saved.'] if boot['abnormal'] and not boot['loop'] else [])+(['The backup was not finished. You can delete “%s” where you wanted to save it, and back up again.'%halfbackup] if halfbackup else [])
    if said:send({'notice':' '.join(said),**(dict(stay='backup') if halfbackup else {})})
    if boot['safe']:send({'safeMode':1})
    if (set_aside or store.mended) and hub.active() and not store.prefs.get('setup.done'):store.setting('setup.done','1')   # the history is new, the owner is not: a model is already chosen
    if not store.prefs.get('setup.done') and (health.bundle() or not hub.active()):send({'firstRun':1})
    if set_aside:send({'setAside':set_aside})
    if store.mended:send({'stay':'aside','notice':store.mended});store.told()
    if restored:send({'restored':restored})
    if quieted or store.cleaned:send({'stay':'switchedoff','notice':('You restored a backup with an earlier version of DENBOX AI, which did not look at everything in it. So ' if quieted else 'Your chat history had parts that DENBOX AI does not write. They were taken out. To be safe, ')+'these were switched off once: connections, plugins, skills, scheduled tasks, cloud answers, online legal research and the trust in folders on the Code page. Your chats and files are all there. Switch on again only what you know: in Preferences under Tools, Plugins, Skills and Schedule, in the legal case, on the Code page, and when you next choose a cloud model.'+(' A password that the earlier version saved for a connection is asked for again.' if quieted else '')})
    if removed:send({'removed':removed})
  elif action=='health':diagnose(x)
  elif action=='models':modelhub(x)
  elif action=="copy":
   board=A.NSPasteboard.generalPasteboard();board.prepareForNewContentsWithOptions_(A.NSPasteboardContentsCurrentHostOnly) if flights.state()['on'] else board.clearContents();board.setString_forType_(x["text"],A.NSPasteboardTypeString)
   # Read it back, so "Copied" is only said when the clipboard really holds the exact address.
   same=board.stringForType_(A.NSPasteboardTypeString)==x["text"]
   send({"notice":"Copied" if same else "Copying did not work. Select the address and copy it yourself.","copied":x["text"] if same else ''})
  elif action=='supportlink':
   try:
    url=donations.link_for(x.get('kind'),x.get('amount'))
    if visit(url):send({'supportOpened':x.get('kind')})
   except Exception as e:send({'notice':str(e)})
  elif action=='dev':
   if x.get('op')=='choose' or x.get('op')=='reveal' and dev.root:workfolder(x)
   else:dev.handle(x)
  elif action=='agent':dev.answer(x.get('id'),lambda:agentask(x),{})
  elif action=='rest':dev.answer(x.get('id'),lambda:restdo(x),{})
  elif action=='tools':tools(x)
  elif action=='knowledge':
   if x.get('op') in ('search','page'):threading.Thread(target=dev.answer,args=(x.get('id'),lambda:knowledge(x),{}),daemon=True).start()
   else:dev.answer(x.get('id'),lambda:knowledge(x),{})
  elif action=='hands':hands(x)
  elif action=='close':window.performClose_(None)
  elif action=='stop':stop()
  elif action=='companionWindow':small(bool(x.get('small')))
  elif action=='memoryExport':
   panel=A.NSSavePanel.savePanel();panel.setNameFieldStringValue_('DENBOX notes and character settings.json')
   if panel.runModal()==A.NSModalResponseOK:
    text=json.dumps(dict(app='DENBOX AI '+VERSION,notes=[dict(project=p,text=t,used=bool(on)) for _,p,t,on in store.memory()],settings={k:v for k,v in store.prefs.items() if k in cast.keys()}),indent=1,ensure_ascii=False)
    try:store.save_export(panel.URL().path(),text);send({'notice':'Saved'})
    except OSError:send({'notice':'Could not save the file. Check free space and choose a writable folder.'})
  elif action=='voice':
   if voice and voice.poll() is None:voice.terminate();voice=None
   else:
    if talk:return send({'notice':'End voice chat first.'})
    aloud(x['text'],x['who'] if cast.exists(x.get('who')) else store.character())
  elif action=='talk':
   op=x['op']
   if op=='start':talkstart()
   elif op=='dictate':dictate()
   elif dictating and op in ('stop','done'):dictating[1].done() if op=='done' else dictating[1].stop()
   elif op=='stop':talkstop()
   elif op=='done':
    if talk:talk['live'].done()
   elif op=='interrupt':
    if voice and voice.poll() is None:voice.terminate()
   elif op=='voices':threading.Thread(target=lambda:AppHelper.callAfter(send,{'talk':{'voices':speech['voices'](True)}}),daemon=True).start()   # not on this thread: the window would stand still
   elif op=='sample' and not talk:
    if voice and voice.poll() is None:voice.terminate()
    saying('This is how answers will sound.')
  elif action=='about':threading.Thread(target=about,daemon=True).start()
  elif action=='licences':   # they lie beside the runtime in the finished app
   f=pathlib.Path('denbox-runtime').resolve().parent/'licences/LICENCES.txt'
   if f.is_file():A.NSWorkspace.sharedWorkspace().selectFile_inFileViewerRootedAtPath_(str(f),'')
   else:send({'notice':'The list of licences is only in the finished app. In the source of DENBOX AI it is the folder licences.'})
  elif action=='openData':A.NSWorkspace.sharedWorkspace().openURL_(A.NSURL.fileURLWithPath_(str(pathlib.Path('.').resolve())))
  elif action=='allowChat':store.allow(int(x['id']));send({'notice':'Allowed: send or export it once more'})
  elif action=='saveText':
   if store.held([store.current]):return send(outgoing.hold(store.current))
   panel=A.NSSavePanel.savePanel();panel.setNameFieldStringValue_('Answer.md')
   if panel.runModal()==A.NSModalResponseOK:
    try:store.save_export(panel.URL().path(),str(x['text']))
    except OSError:return send({'notice':'Could not save the answer. Check free space and choose a writable folder.'})
    send({'notice':'Saved'})
  elif action=='donate':
   w=donation(x.get('id'))
   if w:send({'donate':w})
  elif action=='backupMake':
   if engaged('No backup was made.'):return
   if copies('No second backup was started.'):return
   panel=A.NSSavePanel.savePanel();panel.setNameFieldStringValue_('DENBOX backup %s.zip'%time.strftime('%Y-%m-%d'));panel.setAllowedFileTypes_(['zip'])
   if panel.runModal()==A.NSModalResponseOK:
    dest=panel.URL().path();
    if copies('No second backup was started.'):return
    snap=pathlib.Path('.backup-history.db');snap.unlink(missing_ok=True)
    since=time.time()
    try:hurt=backup.copy_history(db,snap,rescue=False)   # a consistent copy of the open history, taken here on the main thread. A damaged one is read in the other thread
    except (sqlite3.Error,OSError) as e:
     snap.unlink(missing_ok=True);return send({'stay':'backup','notice':"There is not enough free space on this Mac for the backup. While it is made, also on another disk, DENBOX needs room here for two copies of your chat history (%.1f MB). Free some space and try again. No file was written."%(2*pathlib.Path('history.db').stat().st_size/1e6) if store.diskfull(e) else 'Could not read the chat database for the backup. No file was written.'})
    copying.append('written')
    send({'backupBusy':1})
    def work():
     try:
      r=backup.make(dest,VERSION,history=None if hurt else lambda p:shutil.copyfile(snap,p),since=since);AppHelper.callAfter(store.setting,'backup.last',str(since))
      emit({'backupBusy':0,'stay':'backup','notice':'Backup saved: %d chat(s), %d message(s), %d file(s), %.1f MB. AI models, passwords and the files of tasks that DENBOX did alone are not included.%s'%(r['chats'],r['messages'],len(r['files']),r['bytes']/1e6,' A Git folder among your files was left out, because Git can run programs that it names.' if r['left'] else '')+(' Not in it, because this version does not know it: %s. It stays in your data.'%r['odd'] if r['odd'] else '')+(' '+r['without'] if r['without'] else '')})
     except backup.BackupError as e:emit({'backupBusy':0,'stay':'backup','notice':str(e)})
     except Exception:traceback.print_exc();emit({'backupBusy':0,'stay':'backup','notice':'The backup failed. No file was written.'})
     finally:copying.clear();snap.unlink(missing_ok=True)
    threading.Thread(target=work,daemon=True).start()
  elif action=='backupRestore':
   if engaged('Nothing was changed.',True):return
   if copies('Nothing was changed.'):return
   panel=A.NSOpenPanel.openPanel();panel.setAllowedFileTypes_(['zip'])
   if panel.runModal()==A.NSModalResponseOK:
    src=panel.URL().path();
    if copies('Nothing was changed.'):return
    copying.append('checked');send({'backupBusy':1})
    def work():
     try:emit({'backupBusy':0,'restoreCheck':backup.stage(src)})
     except backup.BackupError as e:emit({'backupBusy':0,'stay':'backup','notice':str(e)})
     except Exception:traceback.print_exc();backup.discard();emit({'backupBusy':0,'stay':'backup','notice':'The backup could not be checked. Nothing was changed.'})
     finally:copying.clear()
    threading.Thread(target=work,daemon=True).start()
  elif action=='restoreConfirm':
   if copies('Nothing was changed.'):return
   try:backup.confirm()
   except OSError:return send({'notice':'The checked backup is no longer there. Choose it again. Nothing was changed.'})
   reopen('The backup is ready. Quit DENBOX AI and open it again to finish restoring.',backup.give_up,'Nothing was restored.')
  elif action=='restoreCancel':backup.discard();send({'notice':'Restore cancelled. Nothing was changed.'})
  elif action=='removeInfo':send({'removeInfo':backup.removable(backup.shaders())})
  elif action=='removeConfirm':
   if job:return send({'notice':'Finish or stop the current task first. Nothing was removed.'})
   if copies('Nothing was removed.'):return
   try:backup.schedule_removal(x.get('groups'))
   except ValueError as e:return send({'notice':str(e)+' Nothing was removed.'})
   except OSError:return send({'notice':'The request could not be saved, so nothing will be removed.'})
   reopen('Quit DENBOX AI and open it again to finish removing the data you chose.',backup.cancel_removal,'Nothing was removed.')
  elif action=='exportChats':
   if engaged('No file was written.'):return
   ids=[int(v) for v in x['ids']] if 'ids' in x else None;held=store.held(ids)
   if held and len(ids or ())==1:return send(outgoing.hold(held[0]))
   left=held and '%d chat(s) from a damaged history were left out. To export one of them, choose Export in its own menu and allow it.'%len(held) or ''
   panel=A.NSSavePanel.savePanel();panel.setNameFieldStringValue_('DENBOX chats.json')
   if panel.runModal()==A.NSModalResponseOK:
    data=store.export(ids)
    if not data['chats']:return send({'notice':'No file was written. '+left if left else 'No saved chats to export. No file was written.'})
    try:store.save_export(panel.URL().path(),json.dumps(data,indent=1,ensure_ascii=False))
    except OSError:return send({'notice':'Could not save the export. Check free space and choose a writable folder.'})
    send({'notice':('Exported %d chat(s). Only current messages are included. Files and drafts stay on this Mac. '%len(data['chats'])+left).strip()})
  elif action=='importChats':
   if engaged('Nothing was imported.',True):return
   panel=A.NSOpenPanel.openPanel();panel.setAllowedFileTypes_(['json'])
   if panel.runModal()==A.NSModalResponseOK:
    f=pathlib.Path(panel.URL().path())
    try:
     if f.stat().st_size>100000000:raise ValueError('That file is over 100 MB.')
     n=store.load(json.loads(f.read_text(encoding='utf-8-sig')));history();send({'notice':'Imported %d chat(s)'%n})
    except sqlite3.Error:send({'notice':'The chat database could not save the import. Nothing was imported.'})
    except RecursionError:send({'notice':'The JSON is nested too deeply. Nothing was imported.'})
    except (ValueError,OSError) as e:send({'notice':'Not a readable chat export' if isinstance(e,(json.JSONDecodeError,UnicodeDecodeError,OSError)) else str(e)})
  elif action=='exportChat':
   if engaged('No file was written.'):return
   room=int(x.get('id',store.current));html=x.get('format')=='html'
   if store.held([room]):return send(outgoing.hold(room))
   panel=A.NSSavePanel.savePanel();panel.setNameFieldStringValue_('Conversation.html' if html else 'Conversation.md')
   if panel.runModal()==A.NSModalResponseOK:
    try:store.save_export(panel.URL().path(),store.transcript(room,html))
    except OSError:return send({'notice':'Could not save the conversation. Check free space and choose a writable folder.'})
    send({'notice':'Saved the conversation as '+('HTML' if html else 'Markdown')+'.'})
  elif action=='link' and x['href'].startswith(('https://doi.org/','https://en.wikipedia.org/')):
   visit(x['href'])
  elif action=='schedule':
   try:
    if x['op']=='save':plans.save(x)
    elif x['op']=='switch':plans.switch(int(x['id']),x['on'])
    elif x['op']=='remove':plans.remove(int(x['id']))
    elif x['op']=='run':
     if job or measuring or agent.busy():return send({'notice':'The model is busy. Try again when it has finished.'})
     if talk:return send({'notice':'End voice chat first. Both use the same model.'})
     perform(plans.get(int(x['id'])),True)
   except ValueError as e:send({'notice':str(e)})
   send({'schedules':routes.planned(plans.view(),hub.active())})
  elif action in ('editFile','compareFiles'):
   f=artifact(x['name']);words=runpy.run_path('compare.py')
   try:
    if action=='editFile':
     if not f or f.suffix not in words['EDITABLE'] or f.stat().st_size>1000000:raise ValueError('This file cannot be edited here.')
     send({'edit':dict(name=x['name'],text=f.read_bytes().decode('utf-8'))})
    else:
     g=artifact(x['with'])
     if not f or not g:raise ValueError('One of these files is no longer there.')
     send({'difference':dict(old=x['name'],new=x['with'],text=words['compare'](f,g))})
   except Exception as e:send({'notice':str(e) if type(e) is ValueError else 'This file could not be read as text.'})
  elif action=='saveEdit':
   f=artifact(x['name']);body=str(x['text'])
   if not idle() or db.execute('select 1 from turns where room=? and response is null',(store.current,)).fetchone():return send({'notice':'Wait for the answer in this chat, then save again.'})
   if not f or f.suffix not in ('.txt','.md','.csv','.json','.tex','.html') or len(body)>1000000:return send({'notice':'This file cannot be saved here.'})
   if not any(x['name'] in store.records(r[0]) for r in db.execute('select files from turns where room=?',(store.current,))):return send({'notice':'Not saved. “%s” belongs to another chat. Copy your changes, open the file in its own chat and save them there.'%x['name']})
   if f.suffix=='.json':
    try:json.loads(body)
    except ValueError as e:return send({'notice':'Not saved. The JSON has a mistake: '+str(e)})
   fence='`'*max(3,1+max([len(m) for m in __import__('re').findall('`+',body)] or [0]));part=pathlib.Path('artifacts')/('.saving-'+uuid.uuid4().hex);i=None
   try:   # the text first: if the disk does not take it, no message is made that would wait for an answer for ever
    with open(part,'x',encoding='utf-8',newline='') as out:out.write(body)
    i=store.insert('My edited version of '+x['name'],kind='edit',typed=False);name='Harbor-%d%s'%(i,f.suffix);os.replace(part,part.with_name(name));part=part.with_name(name)
    db.execute('update turns set response=?,files=? where id=?',('Saved as a new version. '+x['name']+' is unchanged.\n\n'+fence+'\n'+body[:2500]+('\n…' if len(body)>2500 else '')+'\n'+fence,json.dumps([name]),i));db.commit()
   except (OSError,sqlite3.Error):
    traceback.print_exc();part.unlink(missing_ok=True)
    try:db.rollback();db.execute('delete from turns where id=?',(i,));db.commit()
    except sqlite3.Error:traceback.print_exc()
    history();return send({'notice':'Not saved. Check the free space of this Mac, then save again. '+x['name']+' is unchanged.'})
   send({'savedEdit':name});history()
  elif action=='web':
   if job or measuring or agent.busy():return send({'notice':'The model is busy. Try again when it has finished.'})
   if caseenv().get('HARBOR_CASE'):return send({'notice':'Web pages are not read inside a legal case, to keep the case private. Use a normal chat.'})
   pages_=runpy.run_path('webpage.py')
   try:url=pages_['address'](x['url'])[0]
   except pages_['Refused'] as e:return send({'notice':str(e)})
   i=store.insert('Read web page '+url,kind='import',typed=False);history();launch('webpage.py',i,[i,url],dict(os.environ))
  elif action=='trashFile':
   if not idle():return send({'notice':'The file was not moved. Wait for the answer or task to finish, then move the file to the Trash.'})
   f=artifact(x['name'])
   if f:
    try:trash(f)
    except Problem as e:return send({'notice':str(e)})
    store.unlist(x['name']);history();send({'library':store.library()});send({'notice':'Moved to the macOS Trash'})
  elif action in ('show','preview','export'):
   n=x['name']
   f=artifact(n)
   if not f:
    gone='This file is no longer here. It may have been moved to the macOS Trash.'
    return send({'name':n,'url':'data:text/plain;base64,'+base64.b64encode(gone.encode()).decode()} if action=='preview' else {'notice':gone})
   if action=='export':
    held=store.held([r for r,v in db.execute('select room,files from turns') if n in store.records(v)])
    if store.current in held:return send(outgoing.hold(store.current))
    if held:return send(outgoing.elsewhere(*db.execute('select title,trashed from rooms where id=?',(held[0],)).fetchone()))
    panel=A.NSSavePanel.savePanel();panel.setNameFieldStringValue_(store.filename(n))
    if panel.runModal()==A.NSModalResponseOK:
     try:store.save_copy(f,panel.URL().path())
     except OSError:return send({'notice':'Could not save the file. Check free space and choose a writable folder.'})
   elif action=='show':A.NSWorkspace.sharedWorkspace().selectFile_inFileViewerRootedAtPath_(str(f.absolute()),'')
   elif f.suffix=='.zip':
    send({'notice':'ZIP archive ready. Use Export to save it.'})
   elif f.suffix!='.html' and x.get('have')==(stamp:='%d-%d'%(f.stat().st_mtime_ns,f.stat().st_size)):send({'name':n,'same':stamp})   # the panel shows this file as it is now: not built again after each redraw
   elif f.suffix in [".docx",".xlsx",".pptx",".pdf"]:
    send({"name":n,"stamp":'%d-%d'%(f.stat().st_mtime_ns,f.stat().st_size),"url":"data:text/html;base64,"+base64.b64encode(runpy.run_path("preview.py")["preview"](f)).decode()})
   elif f.suffix=='.html':send({'name':n,'url':'denbox-page://chat/'+n});madecheck(n)
   elif f.stat().st_size<30000000 and f.suffix in ['.pdf','.png','.wav','.m4a','.mp4','.txt','.md','.json','.csv','.tex']:
    send({'name':n,'stamp':'%d-%d'%(f.stat().st_mtime_ns,f.stat().st_size),'url':'data:'+('text/plain' if f.suffix in ('.json','.csv','.md','.tex') else mimetypes.guess_type(n)[0])+';base64,'+base64.b64encode(f.read_bytes()).decode()})
   elif f.stat().st_size>=30000000:send({'name':n,'stamp':'%d-%d'%(f.stat().st_mtime_ns,f.stat().st_size),'url':'data:text/plain;base64,'+base64.b64encode(b'This file is too large to show here. Export saves a copy.').decode()})
  elif action=='stage' or action=='stageData':
   if caseenv().get('HARBOR_CASE'):return send({'notice':'In a legal case, use Attach evidence. Files are added to the case as evidence.'})
   room=store.current;tokens=[str(t)[:40] for t in x.get('tokens',[])]
   if action=='stageData' and x.get('room') is not None and x['room']!=room:return send({'prepareFailed':tokens,'error':'You moved to another chat before this file was ready. Drop it again here.'})
   if len(store.staged())+len(tokens)>attachments.MAX_FILES:return send({'prepareFailed':tokens,'error':'A message can have up to 10 attachments.'})
   if action=='stage':
    panel=A.NSOpenPanel.openPanel();panel.setAllowsMultipleSelection_(True);panel.setAllowedFileTypes_(sorted(e[1:] for e in attachments.ALLOWED))
    if panel.runModal()!=A.NSModalResponseOK:return
    picked=[pathlib.Path(u.path()) for u in panel.URLs()];over=len(picked)-max(0,attachments.MAX_FILES-len(store.staged()))
    if over>0:picked=picked[:-over];send({'notice':'A message can have up to 10 attachments, so %d of the chosen files %s not attached.'%(over,'was' if over==1 else 'were')})
    tokens=['p%d-%s'%(n,uuid.uuid4().hex[:8]) for n in range(len(picked))]
    send({'preparing':[[t,f.name,room] for t,f in zip(tokens,picked)]})
    paths=[(f,f.name,False) for f in picked]
   else:
    name=pathlib.Path(str(x.get('name') or 'pasted.png')).name[:160]
    data=str(x.get('data',''))
    if len(data)>28000000:return send({'prepareFailed':tokens,'error':'Dropped and pasted files can be up to 20 MB. Use Attach for larger files.'})
    try:raw=base64.b64decode(data,validate=True)
    except ValueError:return send({'prepareFailed':tokens,'error':'This file could not be read.'})
    tmp=None
    try:
     attachments.DRAFTS.mkdir(mode=0o700,exist_ok=True)
     with tempfile.NamedTemporaryFile(dir=attachments.DRAFTS,prefix='in-',suffix=pathlib.Path(name).suffix.lower()[:12],delete=False) as tmp:tmp.write(raw)
    except OSError as e:
     if tmp:pathlib.Path(tmp.name).unlink(missing_ok=True)
     return send({'prepareFailed':tokens,'error':store.FULL if store.diskfull(e) else 'This file could not be prepared. Try again.'})
    paths=[(tmp.name,name,True)]
   threading.Thread(target=staging,args=(paths,room,tokens),daemon=True).start()
  elif action=='unstage':
   room=x.get('room',store.current)
   if type(room) is not int or room<=0:return
   card=store.unstage(str(x.get('id')),room)
   if card:(attachments.DRAFTS/pathlib.Path(card['file']).name).unlink(missing_ok=True)
   send({'staged':store.staged()})
  elif action in ('import','drop') and background:send({'notice':'“%s” is using the model. Attach the file when it has finished.'%background[1]})
  elif action in ('import','drop') and agent.busy():send({'notice':'The agent is using the model. Stop it or wait for it to finish.'})
  elif action in ('import','drop') and measuring:send({'notice':heavy()})
  elif action in ('import','drop') and not job:
   valid=['txt','md','csv','pdf','docx','xlsx','pptx','wav','m4a','mp3','aiff','mp4','mov','png','jpg','jpeg','webp']
   if action=='import':
    panel=A.NSOpenPanel.openPanel();panel.setAllowedFileTypes_(valid)
    if panel.runModal()!=A.NSModalResponseOK:return
    f=pathlib.Path(panel.URL().path())
   else:
    ext=pathlib.Path(x['name']).suffix.lower()
    if ext[1:] not in valid or len(x['data'])>28000000:return send({'notice':'Unsupported file or over 20 MB'})
    pathlib.Path('imports').mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir='imports',suffix=ext,delete=False) as tmp:
     tmp.write(base64.b64decode(x['data'],validate=True))
     f=pathlib.Path(tmp.name)
   display=pathlib.Path(str(x.get('name') or f.name)).name[:120] if action=='drop' else f.name
   route=routes.decide(store.current,'documents',hub.active(),anyway=True)   # pictures in it are described by this model
   if route['why']:return send({'notice':route['why']})
   cool();i=store.insert("Read "+display,kind="import",typed=False);db.commit();history()
   job=subprocess.Popen([sys.executable,'-I','importfile.py'],env=caseenv(routes.env(route)),stdin=-1,stdout=-1,text=True,start_new_session=True)
   threading.Thread(target=run,args=(job,i,[i,str(f),display,'temp' if action=='drop' else 'keep']),daemon=True).start()
  elif action in ('import','drop'):send({'notice':'The file was not added. Wait until the answer is finished, then add it again.'})
  elif action=='unwait':   # "Edit" and "Take back" at a question that waits for a model
   w=store.unwait() if x.get('room')==store.current else None
   if w is None:return send({'notice':'That question is being answered already.'})
   history();send({'unwaited':dict(w,edit=x.get('edit') is True)})
  elif action=='ask':
   waited=store.waits() if x.get('waited') else None   # the question that was sent before a model could answer; its text is here, not on the page
   if waited:x.update(q=waited['q'],files=waited['files'],skill=waited['skill'])
   elif x.get('waited'):return
   def retry(message,**extra):
    # Only what the owner typed is given back to the message box. Regenerate, Try again and Answer again with send the
    # earlier question with `replace`; giving that back as an edit made the next message replace the earlier one (0.13).
    if waited and (job or agent.busy() or measuring):return send({'notice':message})
    if waited:   # the question goes on waiting in its chat, and the reason stands beside it
     store.wait(waited['q'],waited['files'],waited['skill'],why=message);history()
     return send(dict(extra,notice=message) if 'allow' in extra else extra) if extra and not x.get('auto') else None
    typed_=(not x.get('replace') or x.get('edit')) and not x.get('made')   # made: the app wrote it, as for Continue
    send(dict(notice=message,**(dict(keep=x.get('q',''),retryRoom=x.get('room'),retryEdit=x.get('replace'),retryModel=x.get('model'),retryCompute=x.get('compute'),skill=x.get('skill')) if typed_ else {}),**extra))
   if job:return retry('“%s” is using the model. Open its chat to stop it, or wait.'%background[1]) if background else None
   if agent.busy():return retry('The agent is using the model. Stop it or wait for it to finish.')
   if measuring:return retry(heavy())
   q,hidden=folders['out'](str(x.get('q','')).strip()[:12000])   # before anything keeps it or reads it
   if hidden:send({'notice':folders['leftout'](hidden)})
   wanted=[str(v) for v in x.get('files') or []]
   if x.get('room') is not None and x['room']!=store.current:return retry('That message belonged to another chat, so it was not sent.')
   cards={c['id']:c for c in store.staged(held=bool(waited))};chosen=[cards[v] for v in wanted if v in cards]
   if len(chosen)!=len(wanted) or len(set(wanted))!=len(wanted):return retry('An attachment is no longer there. Check the message and send again.')
   if chosen and caseenv().get('HARBOR_CASE'):return retry('In a legal case, use Attach evidence.')
   if not q and not chosen and not x.get('replace'):return
   if q and not chosen and not waited and not x.get('replace') and not x.get('skill') and not x.get('plain') and not x.get('made') and store.prefs.get('comporder')!='Off' and (task:=comptask(q)):
    # “Multiply 24 by 7 in Calculator”: DENBOX reads that app and shows its plan in this message. Nothing is pressed before the person agrees there, and one button makes it a plain message after all.
    typed.pop(store.current,None);db.execute("update rooms set draft='' where id=?",(store.current,));db.commit()
    return compturn(task,str(x.get('model') or ''))
   if q and not chosen and not waited and not x.get('replace') and not x.get('skill') and not x.get('plain') and not x.get('made') and (over:=turns.ends(q) or folderword(q)):
    i=store.insert(q,kind='agent');db.commit();typed.pop(store.current,None);keepanswer(i,over,None,json.dumps(dict(mode='Chat',chat=dict(clauses=[dict(text=over,places=[])],places=[],open=[],remarks=[]))));db.execute("update rooms set draft='' where id=?",(store.current,));db.commit();return history()
   if q and not chosen and not waited and not x.get('replace') and not x.get('skill') and not x.get('plain') and not x.get('made') and restdesk['wanted'](q):
    db.execute("update rooms set draft='' where id=?",(store.current,));db.commit();return restturn(q)
   model=hub.active()
   # One decision for every way to ask (routing.py): a model for this message only, for the project and kind of task, or the usual one.
   route=routes.decide(store.current,routes.kind(store.current,chosen,x.get('replace')),model,once=x.get('model'),turn=x.get('replace'),anyway=x.get('anyway') is True)
   if route['why']:return retry(route['why'],routeAsk=dict(route,model=None,ask={k:v for k,v in x.items() if k!='action'}))
   model=route['model']
   if not model and waited:return
   if not model and (x.get('replace') or x.get('style')=='Spoken'):return retry(hub.trouble() or 'No AI model can answer yet. The line above the message box shows the way to one.')
   if not model:   # the question waits in its chat; answerwaiting() asks it when there is a model
    if db.execute('select temp from rooms where id=?',(store.current,)).fetchone()[0]:return retry('A temporary chat is removed when you leave it, so a question cannot wait here for the AI model, and it starts no download. Your text stays in the message box: send it when the model is ready.')
    if store.waits():return retry('One question is waiting in this chat already. This one stays in the message box.')
    store.wait(q,wanted,str(x.get('skill') or ''))
    if type(x.get('room')) is int:typed.pop(store.current,None);db.execute("update rooms set draft='' where id=?",(store.current,));db.commit()
    history();return autostart()
   if x.get('shown') and x['shown']!=route['key'] and not x.get('_yes'):history();return retry('The model that answers changed after it was shown: it would be “%s” now. Nothing was asked. Look at the model below the message box and send again.'%route['name'])
   helper=store.assistant(db.execute('select assistant from rooms where id=?',(store.current,)).fetchone()[0])
   if helper and helper['docs'] is None:return retry('The settings of the assistant “%s” are damaged, so it did not answer. Open Preferences, Assistants, choose its documents again and save.'%helper['name'])
   # An assistant with documents always answers from them (and only them); otherwise the Knowledge switch decides.
   useknow=(bool(helper and helper['docs']) or store.prefs.get('knowledge')=='1') and not caseenv().get('HARBOR_CASE')
   if useknow and model['runtime']=='cloud':return retry(('This assistant answers from your documents, and they stay on this Mac. Choose a model on this Mac in Preferences, Models.' if helper and helper['docs'] else 'Knowledge answers stay on this Mac. Switch Knowledge off below the message box, or choose a model on this Mac in Preferences, Models.'),needModel=1)
   cloud=model['runtime']=='cloud'
   if cloud and caseenv().get('HARBOR_CASE'):return retry('Legal cases stay on this Mac, so cloud answers are not used here. Choose a model on this Mac in Preferences, Models.',needModel=1)
   away=not hub.ENGINE['own'](model['runtime']);asks=outgoing.asks(model)   # a cloud model or another program answers; the owner is asked each time
   if away and flights.refused(*(('D1',) if cloud else ('D30',not asks))):return retry('Flight mode is on, and the model you chose is not run by DENBOX on this Mac, so nothing was sent. Choose a model on this Mac in Preferences, Models, or turn flight mode off.' if flights.state()['on'] else str(flights.Grounded('D1'))+' Choose a model on this Mac in Preferences, Models.',needModel=1)
   if x.get('_yes') and not asks:return retry('The model that answers changed after you were asked, so nothing was sent. Send the message again.')
   if away and not cloud and (useknow or caseenv().get('HARBOR_CASE')):return retry(hub.SERVER['PRIVATE'],needModel=1)
   why=outgoing.blocked(db,store.current,chosen,spoken=bool(talk) or x.get('style')=='Spoken' or any(h and (h==q or len(h)>11 and h in q) for h in heard),other=outgoing.program(model)) if away else ''
   if why:return retry(why,**(dict(allow=store.current) if why.startswith(outgoing.LOCAL['mended']) else {}))
   if away and x.get('replace') and store.older(int(x['replace'])):return retry('This message was not sent. An older version of DENBOX AI wrote it, so it could hold private text. To ask this model, write a new message, or choose a model on this Mac in Preferences, Models.')
   if cloud and (store.prefs.get('cloud.consent')!='1' or not hubvault.get('huggingface')):return retry('Cloud answers are not set up. Open Preferences, Models.',needModel=1)
   if cloud and (why:=outgoing.unnamed(model)):return retry(why,needModel=1)
   use,unused={},[]
   if not caseenv().get('HARBOR_CASE') and x.get('style')!='Spoken':   # those two have lengths of their own
    try:use,unused=computed(model,store.current,x.get('compute'),sum(c['kind']=='image' for c in chosen) if model.get('kind')=='vision' else 0);bad=next((w for _,s,w in unused if s=='answer'),'')
    except ValueError as e:bad=str(e)
    if bad:return retry(bad+' Nothing was asked. Open Compute beside Send to change it.')
   skill=''
   if x.get('skill'):
    try:skill=extend.skill(x['skill'])['text']
    except Trouble as e:x['skill']='';return retry(str(e))   # it cannot be used, so the text comes back without it
   elif x.get('replace') and not x.get('edit') or x.get('made'):   # asked again, or continued: with the skill it was sent with
    had=db.execute('select stats from turns where '+('id=? and room=?' if x.get('replace') else 'room=? and active=1 order by slot desc limit 1'),(int(x['replace']),store.current) if x.get('replace') else (store.current,)).fetchone()
    try:used=str(json.loads(had[0] or '{}').get('skill') or '') if had else ''
    except (ValueError,TypeError,AttributeError):used=''
    if used:
     try:skill=extend.skill(used)['text'];x['skill']=used
     except Trouble as e:send({'notice':'This answer is made without the skill of the message: %s'%e})
   origin=store.current
   temporary=db.execute('select temp from rooms where id=?',(origin,)).fetchone()[0]
   reused=[];original=('','',None)
   if x.get('replace'):
    original=db.execute('select attached,extract,slot from turns where id=? and room=? and active=1',(int(x['replace']),origin)).fetchone()
    if not original:return retry('That message changed. Open the version you want and try again.')
    if not chosen or x.get('edit'):   # an edit keeps the files of its message, and one that is added joins them
     reused=[a for a in store.records(original[0]) if isinstance(a,dict)]
     if not all(backup.own.name('chat',a.get('file')) for a in reused):return retry('A file of this message is not one that DENBOX AI keeps, so nothing was asked. Attach the file again.')
     if len(reused)+len(chosen)>10:return retry('A message can have up to 10 attachments, and the edited one keeps the %d it had.'%len(reused))
   if not q and not chosen and not reused:return
   kept=0   # earlier messages that stay here, because the chat holds some of an older version
   def guide(upto):
    """The instructions for the model, and what the companion shows. upto: the place of the message in the open chat. Those before it are looked at; None: all."""
    instructions=db.execute('select instructions from rooms where id=?',(store.current,)).fetchone()[0] if not kept else ''   # written for a chat that was not meant for another model
    if helper:instructions=('You are the owner\'s assistant named "%s". Its instructions, written by the owner:\n%s'%(helper['name'],helper['instructions'] or '(none)'))+('\nFor this chat also: '+instructions if instructions else '')
    who=store.character() if not helper and not caseenv().get('HARBOR_CASE') else ''
    if not who:return instructions,None
    last=[a for i,a in db.execute('select id,question from turns where room=? and active=1 and slot<? order by slot desc',(store.current,upto if upto is not None else 1<<62)) if not kept or store.outside(i)][:6]   # where older messages stay here, only those that go along
    mode=cast.pick(store.prefs,who,q,last)
    return cast.prompt(who,store.prefs,q,mode,last)+('\nFor this chat also: '+instructions if instructions else ''),dict(mode=mode,mood=cast.feel(q,last))
   itself=not (chosen or reused or useknow) and outgoing.here(q)   # a sum, a web search: the app's own, not the model's
   if itself:asks=False
   grant=given(model) if away and not asks and not itself else None
   if asks:
    # Nothing is stored or started before the owner has seen the text and said yes to it.
    earlier,kept=store.past_away(original[2]);told=dict(instructions=guide(original[2])[0],notes=store.notes(),style=STYLES.get(x.get('style'),''),skill=skill)
    yes=x.get('_yes');files=reused+chosen;origin_=dict(x)
    def show(block):
     v=outgoing.preview(model,q,earlier,block,files,before=outgoing.seen(store,store.current,model),**told);origin_.pop('_yes',None)
     if kept:v['left'].insert(0,'These stay on this Mac: '+outgoing.stays(kept))
     asked[0]=dict(mark=v['mark'],room=origin,x=origin_,block=block)
     send(dict(cloudAsk=v,skill=x.get('skill'),**(dict(keep=x.get('q',''),retryRoom=x.get('room'),retryEdit=x.get('replace'),retryModel=x.get('model'),retryCompute=x.get('compute')) if not waited and not x.get('made') and (not x.get('replace') or x.get('edit')) else {})))
    if yes:
     v=outgoing.preview(model,q,earlier,yes['block'],files,**told)
     if v['mark']!=yes['mark'] or any(s['id'] not in yes['secrets'] for s in v['secrets']):return show(yes['block'])
     grant=given(model,mark=v['mark'],secrets=yes['secrets'],block=yes['block'])
    elif not files:return show('')
    elif any(a['kind']=='sound' for a in files):
     # Sound and video take the coordinator to read. It does only that without a yes, and then asks for Regenerate, which
     # shows its text. A text that speaks of pictures was read for a model that sees them, so it is made anew.
     if not chosen and original[1] and not re.search(r'\bPicture \d+ (?:is|shows)\b',original[1]):return show(original[1])
    else:
     mine=asked[0]=object();room=store.current
     items=[dict(path=str((attachments.DRAFTS if a in chosen else pathlib.Path('artifacts'))/pathlib.Path(a['file']).name),name=a['name'],kind=a['kind']) for a in files]
     retry('Reading your files on this Mac, to show you what would be sent…')   # the text waits in the message box
     def reading():
      try:block=attachments.read_all(items,vision=False)[0]
      except Exception:traceback.print_exc();block=None
      def ready():
       if asked[0] is not mine or store.current!=room:return
       show(block) if block is not None else send({'notice':'Your files could not be read, so nothing was sent.'})
      AppHelper.callAfter(ready)
     threading.Thread(target=reading,daemon=True).start();return
   slot=store.replacing(x['replace']) if x.get('replace') else None
   if not asks:earlier,kept=store.past_away(slot) if away else (store.past(slot),0)
   past=earlier;left=store.beyond(slot,away=away)   # said below the answer (worker4.py)
   instructions,companion=guide(slot)   # the place in the chat that is open now: a branch of an earlier message has its own
   if companion:send({'companion':dict(room=store.current,**companion)})
   env=caseenv({**tuned(),**({} if caseenv().get('HARBOR_CASE') else budget.env(lengths(model),str(use['context']['value']),store.prefs.get('depth','Auto')) if 'context' in use else limited(model)),**compute.environment(use),'HARBOR_INSTRUCTIONS':instructions,'HARBOR_MEMORY':json.dumps(store.notes()),'HARBOR_STYLE':STYLES.get(x.get('style'),''),'HARBOR_SKILL':skill,'HARBOR_ATTACHED_BEFORE':json.dumps(store.attached_names()),**({'HARBOR_KNOWLEDGE':'1'} if useknow else {}),**({'HARBOR_KNOWLEDGE_DOCS':json.dumps(helper['docs'])} if useknow and helper and helper['docs'] else {}),**({'HARBOR_VARY':'1'} if x.get('replace') else {}),**({'HARBOR_LEFT':str(left)} if left else {}),**routes.env(route)})
   # Only the message box names its chat: then its text has been sent. Anything else leaves what is typed there alone.
   i,attached=store.submit(q,slot,chosen,reused,attachments.DRAFTS,staged_room=store.current if temporary else origin,typed=not waited and type(x.get('room')) is int,waited=bool(waited))
   answered_by[i]=route['name'],route.get('key');noteborn(i,route['name'],route.get('key'))
   if use or unused:computing[i]=use,unused,dict(name=route['name'],key=route.get('key'),edition=edition(model))
   if skill:db.execute('update turns set stats=? where id=?',(json.dumps(dict(skill=x['skill'])),i));db.commit()   # asking it again uses the same one
   if asks and yes:outgoing.agree(store.current,model,i,q,earlier,yes['block'],**told)
   if away:stayed[i]=outgoing.stays(kept)
   if route['source']=='once':db.execute('update turns set pick=? where id=?',(route['key'],i));db.commit()   # the choice belongs to this message, so retrying it asks the same model
   x['_stored']=i
   if useknow or x.get('style')=='Spoken':store.keep_local('knowledge' if useknow else 'voice')   # later answers here can repeat it, so this chat never goes to a cloud model or another program
   # Only a committed message supersedes pending input. Regeneration has no composer room.
   if type(x.get('room')) is int and not waited:typed.pop(x['room'],None)
   if attached:
    env['HARBOR_ATTACH']=json.dumps([dict(path='artifacts/'+a['file'],name=a['name'],kind=a['kind'],sha256=a.get('sha256','')) for a in attached])
   if offer:=lookup(q,i,slot,model,route,{**env},attached,past,bool(x.get('plain') or x.get('made') or x.get('style')=='Spoken' or skill or helper or useknow or away)):env['HARBOR_NEEDS']=json.dumps(offer)
   history()
   # Files, search, sums and deep thinking take the normal route, after the voice model has been unloaded. So does a chat whose model is not the loaded one.
   same=not talk or talk.get('key')==route['key']
   if talk:talk.update(key=route['key'],env=routes.env(route))
   if talk and same and not attached and not useknow and warm and warm.poll() is None and x.get('style')=='Spoken' and not skill and not caseenv().get('HARBOR_CASE') and speech['plain'](q):
    job=warm;threading.Thread(target=converse,args=(job,i,dict(q=q,past=past,left=left,instructions=instructions,notes=store.notes())),daemon=True).start();return
   cool()
   job=subprocess.Popen([sys.executable,'-I','coordinator.py'],env=env,stdin=-1,stdout=-1,text=True,start_new_session=True)
   threading.Thread(target=giveway,daemon=True).start()   # the answer waits for the engine either way, the window for nothing
   if ours(model):link.born('answer',job)
   if env['HARBOR_POWER']=='Maximum performance':perf.awake(job.pid)
   threading.Thread(target=run,args=(job,i,[i,q,past],*([grant] if grant else [])),daemon=True).start()
  elif action in ('linked','linkedSource','linkedSave'):linkedact(action,x)
  elif action in ('scene','sceneImport','sceneSave'):sceneact(action,x)
  elif idle() or action in ('pref','find','draft','memory','memoryAdd','memoryUpdate','memoryDelete','library','prompts','promptSave','promptDelete','promptHistory','promptRestore','feedback','assistantSave','assistantDelete','versions','characterReset','memoryClear'):
   if action=='promptSave' and x.get('id') and not db.execute('select 1 from prompts where id=?',(x['id'],)).fetchone():
    return send({'promptResult':x.get('request'),'promptError':'This prompt was removed. Save again to make a new copy.','missingPrompt':True})
   result=store.manage(x)
   if action=='pref' and x.get('key')=='zoom':zoomed()
   if action=='pref' and x.get('key')=='power' and policy.on:policy.hold(True);store.setting('adaptive.hold','1')   # a mode chosen by hand stays
   if action=='characterReset' or action=='pref' and str(x.get('key')).partition('.')[0] in cast.CHARACTERS:onscreen()
   if action not in ('pref','find','draft','library','feedback'):agent.sweep(store.runs())
   if action=='feedback':result['feedbackRoom']=store.current
   if action=='promptSave' and 'request' in x:result['promptResult']=x['request']
   if action=='draft':typed.pop(x['id'],None)
   if result:send(result)
  elif action=='restore':send({'notice':'Wait until the answer is finished, then restore the chat.'})
 def trayCommand_(self,item):
  window.makeKeyAndOrderFront_(None);app.activateIgnoringOtherApps_(True)
  if item.representedObject():self.menuCommand_(item)
 def menuCommand_(self,item):view.evaluateJavaScript_completionHandler_(item.representedObject(),None)
 def applicationShouldTerminateAfterLastWindowClosed_(self,a):return True
 def applicationShouldTerminate_(self,a):return A.NSTerminateNow if leave() else A.NSTerminateCancel
 def windowShouldClose_(self,w):return leave()
 def windowDidBecomeKey_(self,n):view.evaluateJavaScript_completionHandler_("window.receive&&receive({focus:1})",None)
 def applicationWillTerminate_(self,n):
  keeptyped()
  def hush():
   if voice and voice.poll() is None:voice.terminate()
  def forget():store.current=-1;store.drop_temporary()
  for end in (lambda:keepanswers(False),endmeasure,link.close,health.end,quitting.set,talkstop,agent.stop,turns.close,meter.close,webwin.close,appwin.close,stop,endtest,knowstop,cool,dev.shut,hush,sweep,forget,db.commit,db.close):
   try:end()   # one that fails must not keep the others from ending what they started
   except Exception:traceback.print_exc()
 def windowWillClose_(self,n):stop();app.terminate_(None)
app=A.NSApplication.sharedApplication()
app.setActivationPolicy_(0)
delegate=Controller.alloc().init();app.setDelegate_(delegate)
window=A.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(((0,0),(1230,790)),15,2,False)
window.setReleasedWhenClosed_(False);window.setDelegate_(delegate);window.setTitle_('DENBOX AI');window.center();window.setMinSize_((760,540));window.setFrameAutosaveName_('HarborStudio');app.setApplicationIconImage_(A.NSImage.alloc().initWithContentsOfFile_(str(pathlib.Path('Harbor.icns').absolute())))
config=W.WKWebViewConfiguration.new();config.preferences().respondsToSelector_('setTabFocusesLinks:') and config.preferences().setTabFocusesLinks_(True);pages=Pages.alloc().init();pages.quiet(config.preferences());config.setURLSchemeHandler_forURLScheme_(pages,'denbox-page');config.userContentController().addScriptMessageHandler_name_(delegate,'bridge')
view=W.WKWebView.alloc().initWithFrame_configuration_(window.contentView().bounds(),config)
view.setNavigationDelegate_(delegate)
window.setContentView_(view)
def policyReady(rules,error):
 if rules:
  config.userContentController().addContentRuleList_(rules)
  shown[0]=open('built.html').read()
 view.loadHTMLString_baseURL_(shown[0],None)
W.WKContentRuleListStore.defaultStore().compileContentRuleListForIdentifier_encodedContentRuleList_completionHandler_('HarborOffline',json.dumps([{'trigger':{'url-filter':'^https?://'},'action':{'type':'block'}}]),policyReady)
menu=A.NSMenu.new()
def command(menu,name,script,key,shift=False):
 item=menu.addItemWithTitle_action_keyEquivalent_(name,'menuCommand:',key);item.setTarget_(delegate);item.setRepresentedObject_(script)
 if shift:item.setKeyEquivalentModifierMask_(A.NSEventModifierFlagCommand|A.NSEventModifierFlagShift)
for title,items in [('DENBOX AI',[('Hide DENBOX AI','hide:','h'),('Hide Others','hideOtherApplications:','h'),('Show All','unhideAllApplications:',''),('Quit DENBOX AI','terminate:','q')]),('File',[]),('Chat',[]),('View',[]),('Edit',[('Undo','undo:','z'),('Redo','redo:','Z'),('Copy','copy:','c'),('Cut','cut:','x'),('Paste','paste:','v'),('Select All','selectAll:','a')]),('Window',[('Minimize','performMiniaturize:','m'),('Zoom','performZoom:','')]),('Help',[])]:
 sub=A.NSMenu.alloc().initWithTitle_(title)
 if title=='DENBOX AI':command(sub,'Settings…','settings()',',');command(sub,'Flight Mode','flightPress()','');flightitem.append(sub.itemArray().lastObject())
 if title=='File':
  for name,script,key,shift in [('Open Folder…','chooseFolder()','o',False),('Go to File…','dev.on?quickOpen():codeMode(true)','p',False),('Save','dev.on&&save()','s',False),('Show or Hide Terminal','dev.on?toggleTerm():codeMode(true).then(newTerm)','j',False),('Close','closeFront()','w',False)]:command(sub,name,script,key,shift)
 if title=='Chat':
  for name,script,key,shift in [('New Chat','newChat()','n',False),('New Temporary Chat',"newChat('',true)",'n',True),('Find','searchChats()','f',False),('Commands','palette()','k',False),('Show or Hide Sidebar','toggleLeft()','b',False)]:command(sub,name,script,key,shift)
 if title=='View':
  for name,script,key in [('Larger','zoomStep(1)','+'),('Smaller','zoomStep(-1)','-'),('Usual Size','zoomStep(0)','0')]:command(sub,name,script,key)
 if title=='Help':command(sub,'DENBOX AI Help','helpOpen()','?')
 for n,s,k in items:
  if s in('hide:','terminate:'):sub.addItem_(A.NSMenuItem.separatorItem())
  entry=sub.addItemWithTitle_action_keyEquivalent_(n,s,k)
  if s=='hideOtherApplications:':entry.setKeyEquivalentModifierMask_(A.NSEventModifierFlagCommand|A.NSEventModifierFlagOption)
 if title=='Window':app.setWindowsMenu_(sub)
 item=A.NSMenuItem.new();menu.addItem_(item);item.setSubmenu_(sub)
app.setMainMenu_(menu);flights.tell(flightnews);meter.start();boot['safe'] or AppHelper.callLater(6,turns.resume);threading.Thread(target=speech['voices'],daemon=True).start();onscreen();AppHelper.callLater(20,tick);sweep();heartbeat();threading.Thread(target=watchdog,daemon=True).start();window.makeKeyAndOrderFront_(None);app.activateIgnoringOtherApps_(True)
def ended_by_signal(number,frame=None):
 """A terminate signal (kill, a forced log-out, an updater) ends the app the way Quit does: text typed a moment ago
 is saved, temporary chats are removed and the ending counts as clean. No question is asked, because nobody may be
 there to answer and the system ends the app shortly afterwards anyway."""
 global leaving
 leaving=True;app.terminate_(None)
from PyObjCTools import MachSignals
MachSignals.signal(signal.SIGTERM,ended_by_signal)
AppHelper.runEventLoop()
