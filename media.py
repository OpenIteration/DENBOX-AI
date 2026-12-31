from pathlib import Path
import os,runpy,subprocess,math,wave,struct,random
FLIGHT=runpy.run_path(str(Path(__file__).with_name('flight.py')))['shared']()
def make(f,ext,d):
 if ext=='mp4':
  import imageio_ffmpeg as ff  # only in the full video toolkit; not needed for speech
  exe=ff.get_ffmpeg_exe()
 def engine(f,*a,what='video',**kw):
  try:f(*a,**kw)
  except (OSError,subprocess.SubprocessError) as e:raise RuntimeError('The %s engine %s, so nothing was made. Try again.'%(what,'took too long' if isinstance(e,subprocess.TimeoutExpired) else 'stopped or is damaged'))
 def call(args,**kw):engine(FLIGHT.engine if args[0].startswith('image/') else subprocess.run,args,check=True,timeout=300,stdout=subprocess.DEVNULL,what='picture' if args[0].startswith('image/') else 'speech' if args[0].startswith('/usr/bin/') else 'video',**kw)
 if ext=='mp4' and d.get('_video'):
  import runpy,re
  if not re.fullmatch(r'Harbor-\d+\.mp4',d['_video']):raise ValueError()
  old=Path('artifacts')/d['_video']
  if old.is_symlink() or not old.is_file():raise ValueError()
  args=[exe,'-loglevel','error','-i',str(old)]
  mode=d['_operation']
  if mode=='mute':call(args+['-an','-c:v','copy',str(f)])
  elif mode=='slow':call(args+['-vf','setpts=2*PTS','-af','atempo=0.5','-t','60',str(f)])
  else:
   if ff.count_frames_and_secs(str(old))[1]>55:raise ValueError()
   last=f.with_name('last.png');extra=f.with_name('extra.mp4')
   call(args+['-update','1','-y',str(last)])
   runpy.run_path('resources.py')['admit']('LTX',24)
   print('{"status":"Continuing from final frame · LTX 2.3"}',flush=True)
   engine(runpy.run_path('motion.py')['motion'],extra,d['motion'],last)
   filtergraph='[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1' if b'Audio:' in subprocess.run([exe,'-i',str(old)],stderr=subprocess.PIPE).stderr else '[0:v][1:v]concat=n=2:v=1:a=0'
   call(args+['-i',str(extra),'-filter_complex',filtergraph,'-pix_fmt','yuv420p',str(f)])
  call([exe,'-v','error','-xerror','-i',str(f),'-f','null','-'])
  return
 if ext in ('png','mp4'):
  from PIL import Image
  pic=Path(d['_still']) if d.get('_still') else f.with_suffix('.png')
  if not pic.exists():
   old=d.get('_source')
   edit=old and d.get('edit') is True
   cmd=['image/bin/mflux-generate-flux2'+('-edit' if edit else ''),'--model',str(Path('flux').absolute()),'--base-model','flux2-klein-4b','--no-exif','--steps','4','--width','896','--height','608','--prompt',str(d['_request'])[:2000],'--seed',str(random.randrange(2**30)),'--output',str(pic)]
   if edit:cmd+=['--image-paths',old]
   call(cmd,env={**os.environ,'HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1'})
  with Image.open(pic) as im:im.verify()
  if ext=='mp4':
   import runpy
   runpy.run_path('resources.py')['admit']('LTX',24)
   print('{"status":"Generating motion · LTX 2.3"}',flush=True)
   engine(runpy.run_path('motion.py')['motion'],f,str(d.get('motion') or d['_request'])[:1500],pic)
   call([exe,'-v','error','-xerror','-i',str(f),'-f','null','-'])
 elif ext=='wav':
  voice=f.with_suffix('.aiff')
  call(['/usr/bin/say','-o',str(voice)],input=str(d.get('narration') or ' '.join(d['paragraphs']))[:4000].encode())
  call(['/usr/bin/afconvert','-f','WAVE','-d','LEI16@24000',str(voice),str(f)]);voice.unlink(missing_ok=True)
 elif ext=='sound':
  import numpy as np
  t=np.arange(48000)/24000
  if any(x in d['_request'].lower() for x in ('rain','wind','noise','surf')):
   a=np.random.default_rng().normal(0,.25,len(t))*np.sin(np.pi*t/2)
  else:a=(np.sin(2*np.pi*660*t)+.6*np.sin(2*np.pi*990*t))*.5*np.exp(-3*t)
  with wave.open(str(f),'wb') as w:w.setparams((1,2,24000,0,'NONE','NONE'));w.writeframes((np.clip(a,-1,1)*30000).astype('<i2').tobytes())
 elif ext=='music':
  notes=d.get('notes') or []
  if not notes:raise ValueError('No melody generated')
  with wave.open(str(f),'wb') as w:
   w.setparams((1,2,24000,0,'NONE','NONE'))
   for n in notes[:96]:
    freq=440*2**((max(30,min(95,int(n)))-69)/12)
    w.writeframes(b''.join(struct.pack('<h',int(16000*math.sin(2*math.pi*freq*j/24000)*min(1,j/300,(9000-j)/900)*math.exp(-j/5100))) for j in range(9000)))
 else:raise ValueError('Unsupported export')
 if f.suffix=='.wav':
  with wave.open(str(f)) as w:assert w.getnframes()>2000
