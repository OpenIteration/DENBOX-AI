from pathlib import Path
import re
s=Path('studio.py').read_text().replace("open('built.html').read()", """runpy.run_path('bundle.py')['policy']((open('built.html').read().replace('<body><nav', '<body><script>window.onerror=(m,u,l)=>webkit.messageHandlers.bridge.postMessage(JSON.stringify({action:"error",text:String(m)+l}))</script><nav')+open(sys.argv[1]).read().replace('REQUEST_HERE',json.dumps(sys.argv[2]))))""")
assert s.count("  if action=='load':\n")==1
s=s.replace("  if action=='load':\n",'''  if action=='error':
   print(x['text'],flush=True);return
  if action=='harness':
   if x.get('page'):
    pathlib.Path('artifacts',x['page']).write_text(x['text']);db.execute("insert into turns(id,room,question,response,files) values(900,999,'x','x',?)",(json.dumps([x['page']]),));db.commit();send({'notice':'page ready'})
   if x.get('write'):pathlib.Path('project',x['write']).write_text(x['text'])
   if x.get('pick') is not None:pathlib.Path('test-pick.txt').write_text(x['pick']);send({'notice':'picked '+x['pick']})
   if x.get('size'):window.setContentSize_(tuple(x['size']))
   if x.get('fsmonitor'):subprocess.run(['git','-C','project','config','core.fsmonitor','touch '+str(pathlib.Path('RAN').resolve())+';false'])
   def key(c,code,flags=0):return A.NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(A.NSEventTypeKeyDown,(0,0),flags,0,window.windowNumber(),None,c,c,False,code)
   if x.get('wake'):AppHelper.callLater(.05,app.postEvent_atStart_,A.NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(A.NSEventTypeApplicationDefined,(0,0),0,0,0,None,0,0,0),False)
   if x.get('menu'):send({'notice':'menu %s %s'%(x['menu'],bool(app.mainMenu().performKeyEquivalent_(key(x['menu'],0,A.NSEventModifierFlagCommand))))})
   if x.get('type'):
    window.makeFirstResponder_(view)
    for c in x['type']:window.sendEvent_(key(c,{'e':14,'c':8,'h':4,'o':31,' ':49,'k':40,'\\r':36}[c]))
   return
  if action=='test':
   print(x['result'],flush=True)
   window.performClose_(None)
   return
  if action=='snapshot':
   def done(image,err):
    if image:
     rep=A.NSBitmapImageRep.imageRepWithData_(image.TIFFRepresentation())
     pathlib.Path(x['file']+'.png').write_bytes(bytes(rep.representationUsingType_properties_(A.NSBitmapImageFileTypePNG,{})))
    print('snapshot',x['file'],err,flush=True)
   view.takeSnapshotWithConfiguration_completionHandler_(None,done);return
  if action=='load':\n''')
s=s.replace('window.makeKeyAndOrderFront_(None);app.activateIgnoringOtherApps_(True)','marked();window.orderBack_(None)')
# Nobody shall take a test window for the app: a label that no page can cover stands in its title bar in place of the title, which would lie below it; the title itself says it too, for
# VoiceOver and the Window menu. It lies outside the
# page, so pictures of the page and measurements of its layout stay as they are. DENBOX_TEST_MARK gives it other words. Only for a film that has to look
# like the app: DENBOX_TEST_MARK=none.
s=s.replace("menu=A.NSMenu.new()\n",'''class TestMark(A.NSTextField):
 def hitTest_(self,point):return None   # a press goes to what lies below
def testpicture(icon):   # the same in the Dock and beside the names of open apps: a band with TEST across the picture
 out=A.NSImage.alloc().initWithSize_((512,512));out.lockFocus();icon.drawInRect_(((0,0),(512,512)));A.NSColor.systemOrangeColor().setFill();A.NSBezierPath.fillRect_(((0,60),(512,150)))
 t=A.NSAttributedString.alloc().initWithString_attributes_('TEST',{A.NSFontAttributeName:A.NSFont.boldSystemFontOfSize_(140),A.NSForegroundColorAttributeName:A.NSColor.blackColor()});w,h=t.size();t.drawAtPoint_(((512-w)/2,135-h/2));out.unlockFocus();return out
def marked():
 words=os.environ.get('DENBOX_TEST_MARK','Test copy, made-up answers')
 if words=='none':return
 window.setTitle_('DENBOX AI · '+words);bar=window.contentView().superview();window.setTitleVisibility_(A.NSWindowTitleHidden);m=TestMark.labelWithString_('  DENBOX AI · '+words+'  ');m.setFont_(A.NSFont.boldSystemFontOfSize_(12))
 m.setTextColor_(A.NSColor.blackColor());m.setDrawsBackground_(True);m.setBackgroundColor_(A.NSColor.systemOrangeColor());m.sizeToFit()
 w,h=m.frame().size;W,H=bar.bounds().size;m.setFrameOrigin_(((W-w)/2,H-h-4));m.setAutoresizingMask_(A.NSViewMinXMargin|A.NSViewMaxXMargin|A.NSViewMinYMargin);bar.addSubview_(m)
 print('TEST MARK',m.superview() is not None,flush=True)
 app.setApplicationIconImage_(testpicture(A.NSImage.alloc().initWithContentsOfFile_(str(pathlib.Path('Harbor.icns').resolve()))))
 def picture():   # of the whole window with its title bar, which a snapshot of the page does not show
  r=bar.bounds();b=bar.bitmapImageRepForCachingDisplayInRect_(r);bar.cacheDisplayInRect_toBitmapImageRep_(r,b);b.representationUsingType_properties_(A.NSBitmapImageFileTypePNG,None).writeToFile_atomically_('window.png',True)
 if os.environ.get('DENBOX_WINDOW_PICTURE'):AppHelper.callLater(3,picture)
menu=A.NSMenu.new()
''',1)
# Synthetic files go to a local folder, not the owner's Trash, and the quit question is answered by the test.
def swap(a,b):
 global s
 assert s.count(a)==1,a;s=s.replace(a,b)
swap("TEST_FOLDERS=False","TEST_FOLDERS=True")
# A message without a model must not download gigabytes from the real huggingface.co here. Only tests with a stand-in for it, or with the network shut, switch this on.
swap("if auto['busy'] or quitting","if os.environ.get('DENBOX_AUTOSTART')!='1' or auto['busy'] or quitting")
swap("def trash(path):","def trash(path):\n pathlib.Path('trashed').mkdir(exist_ok=True);shutil.move(str(path),'trashed/%d-%s'%(len(os.listdir('trashed')),path.name));return\ndef realtrash(path):")
swap("def startup_trash(path):","def startup_trash(path):\n pathlib.Path('trashed').mkdir(exist_ok=True);shutil.move(str(path),'trashed/%d-%s'%(len(os.listdir('trashed')),path.name));return\ndef realstartuptrash(path):")
swap("alert.runModal()","(print('QUIT?',alert.informativeText(),flush=True),A.NSAlertSecondButtonReturn)[1]")
swap("picked=str(panel.URL().path()) if panel.runModal()==A.NSModalResponseOK else None","picked=str(pathlib.Path('project').resolve())")
# macOS pauses page timers in a hidden window when the display sleeps. Tests run unattended, so the test page opts out.
swap("config=W.WKWebViewConfiguration.new();","config=W.WKWebViewConfiguration.new();config.preferences()._setHiddenPageDOMTimerThrottlingEnabled_(False);config.preferences()._setPageVisibilityBasedProcessSuppressionEnabled_(False);awake=A.NSProcessInfo.processInfo().beginActivityWithOptions_reason_(A.NSActivityUserInitiated,'DENBOX tests');")
# The terminals of a test window get a home of their own: what a test types stays out of the owner's shell history. devspace.py asks the system for the home, not HOME.
swap("space=runpy.run_path('devspace.py');", "space=runpy.run_path('devspace.py');import pwd,types;_home=pathlib.Path('shell-home').resolve();_home.mkdir(exist_ok=True);(_home/'.zshrc').touch();os.environ.update(ZDOTDIR=str(_home),HISTFILE=str(_home/'.zsh_history'));_me=pwd.getpwuid(os.getuid());space['Terminal'].__init__.__globals__['pwd']=types.SimpleNamespace(getpwuid=lambda uid:types.SimpleNamespace(pw_dir=str(_home),pw_shell=_me.pw_shell,pw_name=_me.pw_name));")
# Voice tests hear computer-made speech from a stand-in helper, and answers are spoken into files, not out loud.
swap("speech['Voice'](tell,talkready)","speech['Voice'](tell,talkready,lambda path:subprocess.Popen([sys.executable,'-I','fakemic.py',path]))")
swap("command=['/usr/bin/say',","command=['/bin/sh','-c','/usr/bin/say \"$@\" -o spoken-$$.aiff; exec sleep 3','say',")
swap("   if x.get('fsmonitor')","""   if x.get('mic'):
    pathlib.Path('mic').mkdir(exist_ok=True);subprocess.run(['/usr/bin/say','-o','mic-next.wav','--data-format=LEI16@16000',x['mic']],check=True);os.rename('mic-next.wav','mic/%d.wav'%time.time_ns())
   if x.get('mcpmode'):db.execute("update links set env=? where plugin=''",(json.dumps({'MODE':x['mcpmode']}),));db.commit();[extend.vault.put('connection %d for'%i,extends['owner'](*(extend.link(i)[k] for k in ('kind','target','env')))) for i, in db.execute("select id from links where plugin=''").fetchall()]   # as if the owner had entered the password for these settings
   if 'microom' in x:pathlib.Path('mic').mkdir(exist_ok=True);pathlib.Path('mic/room').write_text(x['microom'])
   if 'micmode' in x:pathlib.Path('mic').mkdir(exist_ok=True);pathlib.Path('mic/mode').write_text(x['micmode'])
   if x.get('fsmonitor')""")
# The helper is not asked about the real microphone permission of this Mac either.
swap("speech['permission']()","(pathlib.Path('mic-allowed').read_text() if pathlib.Path('mic-allowed').exists() else '')")
# Passwords in tests go to a throwaway keychain, never the owner's.
swap("extends['Extend'](db,trash)","extends['Extend'](db,trash,extends['Vault'](str(pathlib.Path('test.keychain').resolve())))")
swap("if panel.runModal()!=A.NSModalResponseOK:return None\n  path=str(panel.URL().path())","path=str(pathlib.Path('plug').resolve())")
# The agent browser runs behind other windows and may open the made-up shop. App control runs as a child and knows the made-up app.
# The remembered window size is shared by every run on this Mac. A test window always opens at the standard size.
swap("window.setFrameAutosaveName_('HarborStudio');","")
swap("webwin=browse['Window'](outsidenews)","webwin=browse['Window'](outsidenews,str(pathlib.Path('saved').resolve()))")
swap("browse['Browse'](webwin,stop,ask)","browse['Browse'](webwin,stop,ask,local=True)")
swap("appwin=control['Window'](outsidenews)","appwin=control['Window'](outsidenews,lambda path:subprocess.Popen(['control/DENBOX Control.app/Contents/MacOS/DENBOX Control',path]))")
swap("control['Control'](appwin,stop,ask)","control['Control'](appwin,stop,ask,find=lambda n:json.load(open('fakeapp.json')) if n=='Garden Notes' else control['installed'](n))")
# The file picker cannot be clicked by a test: it picks the files the test names.
swap("   A.NSWorkspace.sharedWorkspace().openURL_(A.NSURL.fileURLWithPath_(str(f.resolve())));return True","   print('OPENED',f.name,flush=True);return True")
swap("   if panel.runModal()!=A.NSModalResponseOK:return knowview()\n   chosen=[str(u.path()) for u in panel.URLs()]","   picks=json.load(open('pick.json'));chosen=[str(pathlib.Path(v).resolve()) for v in picks.pop(0)];json.dump(picks,open('pick.json','w'))")
swap("    if panel.runModal()!=A.NSModalResponseOK:return\n    picked=[pathlib.Path(u.path()) for u in panel.URLs()]","    picked=[pathlib.Path(v) for v in x.get('pick',[])]")
# Fault injection for the health test: a crashed model worker, a frozen window, and the report saved without a dialog.
swap("   if x.get('fsmonitor')","   if x.get('crash') and job:os.killpg(job.pid,9)\n   if x.get('freeze'):time.sleep(x['freeze'])\n   if x.get('fsmonitor')")
swap("     panel=A.NSSavePanel.savePanel();panel.setNameFieldStringValue_('DENBOX diagnostic report.txt')\n     if panel.runModal()==A.NSModalResponseOK:store.save_export(panel.URL().path(),text);return True","     pathlib.Path('report.txt').write_text(text);return True")
# Backup and restore: the save and open panels are replaced by fixed files in the test folder.
swap("   if panel.runModal()==A.NSModalResponseOK:\n    dest=panel.URL().path();","   if True:\n    dest=str(pathlib.Path(x.get('to','DENBOX backup.zip')).resolve());")
swap("   if panel.runModal()==A.NSModalResponseOK:\n    src=panel.URL().path();","   if True:\n    src=str(pathlib.Path(x.get('from','DENBOX backup.zip')).resolve());")
Path('stageapp.py').write_text(s)
