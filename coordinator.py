import sys,os,json,subprocess,signal,fcntl,runpy,pathlib
def late(*_):
 # Too long without a sign of life. Say so, and take every helper along: a speech or model process must not go on unseen.
 print(json.dumps(dict(answer='This took too long and was ended. Try again, or choose fewer pictures and less sound in Preferences, Performance.')),flush=True)
 try:__import__('shutil').rmtree('watching',ignore_errors=True)
 finally:
  if os.getpgrp()==os.getpid():os.killpg(0,signal.SIGKILL)
  subprocess.run(['/usr/bin/pkill','-KILL','-P',str(os.getpid())]);os._exit(1)
signal.signal(signal.SIGALRM,late);signal.alarm(720)
lock=open("gpu.lock","w");alone=True
try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError:alone=False;print(json.dumps(dict(status='Waiting until the model is free: it is being tested, or another task uses it')),flush=True)
request=input()   # before the wait: a long one fills the pipe, and until it is read the app does not hear that it waits
if not alone:fcntl.flock(lock,fcntl.LOCK_EX)
i,question,past,*rest=json.loads(request);request=json.dumps([i,question,past])
grant=rest[0] if rest else None   # only for a cloud model or another program: where to, the key, and the text the owner said yes to (outgoing.py). It goes on through a pipe, never into an environment
import re
# The model for this answer. A record that names no usable engine is not replaced by another one: whatever needs a model ends
# here with the way to repair it. Sums, web research and the case tools that need no model still work.
try:chosen,unusable=runpy.run_path('backends.py')['chosen'](),''
except ValueError as e:chosen,unusable={},str(e)
def needs_model():
 if unusable:print(json.dumps(dict(answer=unusable)),flush=True);sys.exit(0)
outgoing=runpy.run_path('outgoing.py');asks=outgoing['asks'](chosen)   # whether each answer needs the owner's yes
yes=grant if asks and isinstance(grant,dict) and grant.get('mark') else None
def needs_yes():
 if asks and not yes:
  where=outgoing['program'](chosen);where=where+' on another computer' if where else 'the cloud model'
  print(json.dumps(dict(answer=('Your files were read on this Mac. Nothing was sent. Press Regenerate to see the text that would go to '+where+', and decide.' if attached else 'Nothing was sent. The chosen model is not on this Mac, and each of its answers needs your yes after you have seen what would be sent. A scheduled task cannot ask, so it needs a model on this Mac: choose one in Preferences, Models.'))),flush=True);sys.exit(0)
attached=json.loads(os.environ.get('HARBOR_ATTACH') or '[]')
if attached:
 needs_model()
 # Files sent with this message are read here, on this Mac, only now that the owner pressed Send.
 reader=runpy.run_path('attachments.py')
 # Pictures go to the model only if the chosen model itself takes pictures; otherwise their text is read out (and labelled so).
 if chosen.get('runtime')=='omlx':
  try:vision='vision_config' in json.load(open(pathlib.Path(json.load(open('q4.json'))['id'].split('/')[-1])/'config.json'))
  except (OSError,ValueError,KeyError):vision=False
 else:vision=chosen.get('kind')=='vision' and chosen.get('runtime') in ('bundled','llama')
 more={} if not asks else None;viewer=reader['viewer']();viewer['clear']()   # pictures of an earlier video that was stopped half way
 import atexit;atexit.register(viewer['clear'])
 def tell(s):signal.alarm(720);print(json.dumps(dict(status=s)),flush=True)   # a long recording may take its time as long as it moves on
 # If the owner had to say yes, the text is the one they saw. Text that nobody has seen yet is shown first.
 block,images=(yes['block'],[]) if yes else reader['read_all'](attached,tell,vision,os.environ.get('HARBOR_VIDEO','Balanced'),more)[:2]
 print(json.dumps(dict(extract=block,turn=i)),flush=True)
 needs_yes();more=more or {}
 question=question or outgoing['NO_WORDS']
 os.environ['HARBOR_IMAGES']=json.dumps(images)
 # The file text is passed apart from the owner's words, so nothing written inside a file can choose what the app does.
 request=json.dumps([i,question,past,block,more.get('parts',[])])
found=None;lost={}
if os.environ.get('HARBOR_KNOWLEDGE')=='1':
 needs_model()
 # Knowledge: passages from the owner's own documents are found here, on this Mac, and given to the model as data.
 # The answer must cite them; what it cites is checked below before the owner sees it.
 if not runpy.run_path('backends.py')['own'](chosen.get('runtime')):
  print(json.dumps(dict(answer='Knowledge answers stay on this Mac, so they are not sent to a cloud model or to another program. Choose a model DENBOX AI runs itself in Preferences, Models.')),flush=True);sys.exit(0)
 print(json.dumps(dict(status='Searching your documents')),flush=True)
 know=runpy.run_path('knowledge.py');kdb=know['connect']()
 only=json.loads(os.environ.get('HARBOR_KNOWLEDGE_DOCS') or 'null')
 found=know['search'](kdb,question,docs=only,lost=lost);why='' if found or lost else know['nothing'](kdb,only);unread=know['unread'](kdb,only);kdb.close()
 if not found and lost:
  print(json.dumps(dict(answer='Nothing could be answered from your documents.'+know['absent'](lost)+unread)),flush=True);sys.exit(0)
 if not found:print(json.dumps(dict(answer=why+unread)),flush=True);sys.exit(0)
 sent=json.loads(request);sent+=['',[]][len(sent)-3:]
 sent[3]=(sent[3]+'\n\n' if sent[3] else '')+know['block'](found)
 request=json.dumps(sent);os.environ['HARBOR_KNOWLEDGE_RULE']=know['RULE']
 print(json.dumps(dict(extract=sent[3],turn=i)),flush=True)
covered='\n\n'+'\n'.join('*What was looked at in %s*'%c.replace('*','') for c in more['cover']) if attached and more.get('cover') else ''
if attached:covered+=reader['careful'](block)+reader['gaps'](block)
if lost:covered+=know['absent'](lost)
if found:covered+=unread
expr=None if attached or found else re.fullmatch(r'(?:calculate|evaluate|run python|compute)[: ]+([0-9+*%/.() -]{1,250})',question.strip(),re.I)
if expr:
 try:answer=str(runpy.run_path('calc.py')['calc'](expr.group(1)))
 except Exception:answer='Unsupported or invalid arithmetic expression.'
 print(json.dumps(dict(answer=answer)),flush=True);sys.exit(0)
asked=None if attached or found else re.match(r'(?:search (?:the )?web for|search online for|research online:|web search:|look up online:?)\s+\S',question.strip(),re.I)
offer=json.loads(os.environ.get('HARBOR_NEEDS') or '{}')
if offer.get('say') and not attached and not found:print(json.dumps(dict(answer=offer['say'])),flush=True);sys.exit(0)   # the weather of now, and nobody may look: a model would make it up
if asked and offer.get('kinds'):print(json.dumps(dict(handoff='web')),flush=True);sys.exit(0)   # they said so: no model has to find out
online=None if attached or found else runpy.run_path('research.py')['search'](question,bool(os.environ.get('HARBOR_CASE')))
if online is not None:
 print(json.dumps(dict(answer=online)),flush=True)
 sys.exit(0)
if not os.environ.get('HARBOR_CASE') and not attached and (no:=runpy.run_path('registry.py')['unable'](question,past)):   # said now, not after a model was loaded for it; a message with files is about them
 print(json.dumps(dict(answer=no)),flush=True);sys.exit(0)
resources=runpy.run_path('resources.py')
if os.environ.get('HARBOR_CASE'):
 legal=runpy.run_path('legalflow.py')['run'](i,request,question,past,os.environ['HARBOR_CASE'],resources)
 if legal is not None:
  print(json.dumps(legal),flush=True);sys.exit(0)
 signal.alarm(720)
needs_model();needs_yes()
# What this answer can use: everything the model reads, and the room it gets for thinking and writing (worker4.py).
engines=runpy.run_path('backends.py');E=os.environ.get;sent=json.loads(request);new=[question,*(sent[3:4]),E('HARBOR_INSTRUCTIONS',''),E('HARBOR_MEMORY',''),E('HARBOR_SKILL',''),E('HARBOR_KNOWLEDGE_RULE','')]
def length(*words):return (engines['LONGEST'] if sent[4:] and sent[4] else min(engines['LONGEST'],engines['tokens'](*words)+1500))+(4096 if E('HARBOR_DEPTH')=='Quick' else 16384 if E('HARBOR_THINK')=='16384' else 8192)
most=length(*(m['content'] for m in outgoing['history'](past)),*new)
if E('HARBOR_CONTEXT'):most=min(most,int(E('HARBOR_CONTEXT')))   # the length the owner allows with the memory button (budget.py); worker4.py keeps to it
seen=sum(3 if os.path.basename(p).startswith('sheet-') else 1 for p in json.loads(E('HARBOR_IMAGES') or '[]')[:4])   # a sheet of stills is larger than one picture
ask=engines['need'](chosen,most,seen)
least=min(most,length(*new));eyes=sum(2304 if os.path.basename(p).startswith('sheet-') else 1024 for p in json.loads(E('HARBOR_IMAGES') or '[]')[:4]) if chosen.get('kind')=='vision' else 0   # what the pictures take of the length (worker4.py)
if not E('HARBOR_CONTEXT') and (chosen.get('runtime')=='llama' or chosen.get('runtime')=='bundled' and least<most):
 free=resources['sample']('context')['free_inactive_bytes']/1024**3
 def held(n):os.environ.update(HARBOR_CONTEXT=str(n+eyes),HARBOR_HELD='1');return engines['need'](chosen,n+eyes*(chosen['runtime']=='llama'),seen)   # for MLX need() counts the pictures itself
 if free<ask[1]:ask=held(most)   # a GGUF engine reserves its whole context: then only as much as this answer can use
 if free<ask[1]:   # still too much: the conversation is held shorter, never shorter than the new message and its answer need. worker4.py leaves out what is oldest, and the page says so
  while most-least>512:
   n=(least+most)//2
   if held(n)[1]<=free:least=n
   else:most=n
  ask=held(least)
try:
 if engines['own'](chosen.get('runtime')):resources['admit'](*ask)   # nothing is loaded here for a cloud model or another program
except RuntimeError as e:
 print(json.dumps(dict(answer=str(e))),flush=True);sys.exit(0)
plan=None;last={}
with subprocess.Popen(['./q4run','worker4.py'],stdin=-1,stdout=-1,text=True) as p:
 p.stdin.write(request+'\n'+(json.dumps(grant)+'\n' if grant else ''));p.stdin.close()
 for line in p.stdout:
  try:v=json.loads(line)
  except ValueError:continue
  signal.alarm(720);last=v
  if 'plan' in v:plan=v['plan']
  elif (covered or found) and 'answer' in v and not str(v['answer']).startswith('Could not finish'):print(json.dumps(dict(v,answer=(know['finished'](str(v['answer']),found) if found else v['answer'])+covered,**(dict(stats=dict(v.get('stats') or {},**know['sources'](str(v['answer']),found))) if found else {}))),flush=True)
  else:print(line.strip(),flush=True)
if p.returncode<0 and 'answer' not in last:print(json.dumps(dict(died=p.returncode)),flush=True)   # ended by a signal; studio.py says what that means
if plan and p.returncode==0:
 try:
  tools,data=plan
  runpy.run_path("registry.py")["check"](tools,data)
  resources['sample']('after reasoning')
  if 'png' in tools:resources['admit']('image',13)
  # The page shows its "being made" card only from here, when a picture or video is really being rendered.
  if 'png' in tools or 'mp4' in tools:
   video='mp4' in tools
   said=('Working on your video' if data.get('_video') else 'Animating your picture · LTX 2.3' if data.get('_still') else 'Making your video · FLUX.2 Klein, then LTX 2.3') if video else 'Editing your picture · FLUX.2 Klein' if data.get('edit') else 'Making your picture · FLUX.2 Klein'
   print(json.dumps(dict(status=said,making='video' if video else 'picture')),flush=True)
  files=runpy.run_path('render.py')['render'](i,tools,data)
  resources['sample']('after rendering')
  answer='\n\n'.join(([data['title']] if data['title'] else [])+data['paragraphs'])
  used=dict(stats=know['sources'](answer,found)) if found else {}   # what its citations stand for, kept with it
  answer=(know['finished'](answer,found) if found else answer)+covered
  if 'mp4' in tools and not data.get('_video'):answer+='\n\nVideo format: LTX 2.3 · 49 frames at 24 fps.'
  if 'music' in tools:answer+='\n\nAudio format: synthesized instrumental melody.'
  print(json.dumps(dict(answer=answer,files=files,**used)),flush=True)
 except Exception as e:print(json.dumps(dict(answer='Render failed: '+(str(e) if isinstance(e,RuntimeError) else type(e).__name__+'. Check the requested formats.'))))
