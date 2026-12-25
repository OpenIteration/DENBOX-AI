from pathlib import Path
import subprocess,sys,os,re,json,fcntl,signal,tempfile
signal.alarm(420)
gate=open('gpu.lock','w');fcntl.flock(gate,fcntl.LOCK_EX)
class Missing(Exception):pass
class TooLarge(Exception):pass
FULL="This Mac's disk is full. Free some space and try again."
def full(e):return isinstance(e,OSError) and e.errno in (28,69) or 'disk is full' in str(e)
def extract(p,pictured=None):
 if not p.is_file() or p.is_symlink() or p.stat().st_size>50000000:raise ValueError()
 ext=p.suffix.lower()
 if ext in ['.txt','.md','.csv','.pdf','.docx','.pptx','.xlsx']:
  import runpy
  files=runpy.run_path('attachments.py');text,cut=files['extracted'](p,pictured=pictured)
  words=runpy.run_path('casestore.py');refused=words['later'](cut)
  if refused:cut+=' '+words['AGAIN']+' Import the file again in a few minutes to try again.'
  if os.environ.get('HARBOR_CASE'):   # the case holds more than is shown here, and the line about it says what was read
   cut=re.sub(r'Only the first [\d,]+ characters of this document were read(?:, which is about page 1 to page \d+ of \d+)?\.|Only pages 1 to \d+ of \d+ were read\.','Only the beginning is shown here.',cut)
   cut=re.sub(r'Pages? [\d, ]+ of this document (?:is a picture and was|are pictures and were) not read\.','The text of some scanned pages is not shown here.',cut)
  skipped=files['left_out'](p)
  return (text+('\n\n['+cut+']' if cut and (text.strip() or refused) else '')+('\n\n['+skipped+']' if skipped else '')).strip()
 if ext in ['.wav','.m4a','.mp3','.aiff','.mp4','.mov']:
  try:import imageio_ffmpeg
  except ImportError:raise Missing
  if not (Path('speech/bin/python').exists() and Path('whisper').exists()):raise Missing
  import runpy;sound=runpy.run_path('video.py')['mixed']
  audio=subprocess.check_output([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-protocol_whitelist','file','-i',str(p.absolute()),*sound(imageio_ffmpeg.get_ffmpeg_exe(),str(p.absolute())),'-t','600','-ar','16000','-ac','1','-f','f32le','-'],timeout=60)
  cmd='import mlx_whisper,sys,numpy as np;print(mlx_whisper.transcribe(np.frombuffer(sys.stdin.buffer.read(),dtype=np.float32).copy(),path_or_hf_repo="./whisper")["text"])'
  return subprocess.check_output(['speech/bin/python','-I','-c',cmd],input=audio,env={**os.environ,'HF_HUB_OFFLINE':'1'},timeout=300).decode().strip()
 raise ValueError()
if __name__=='__main__':
 try:
  i,path,display=json.loads(input());p=Path(path);display=display if isinstance(display,str) and display else p.name;print(json.dumps(dict(status='Reading locally')),flush=True)
  if not p.is_file() or p.is_symlink() or p.stat().st_size>50000000:raise ValueError()
  files=[];pictured=[]
  import hashlib;seen=dict(source=dict(name=display,size=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))   # which file the answer's text is from: a case or Knowledge document stays on this Mac (outgoing.py)
  if p.suffix.lower() in ['.png','.jpg','.jpeg','.webp']:
   from PIL import Image,ImageOps
   import runpy
   im=Image.open(p)
   opaque=runpy.run_path('attachments.py')['opaque']
   if im.width*im.height>64000000:raise TooLarge
   im.draft('RGB',(2500,2500));im=opaque(ImageOps.exif_transpose(im));im.thumbnail((2500,2500))
   making=tempfile.TemporaryDirectory(dir='artifacts',prefix='making-');target=Path(making.name)/f'Harbor-{i}.png'   # until the answer is there: when this is stopped, nothing of it stays (sweep in studio.py)
   im.save(target);files.append(target.name)
   try:written,missing=runpy.run_path('ocr.py')['reading'](target)
   except Exception:written,missing='',True
   fcntl.flock(gate,fcntl.LOCK_UN)
   print(json.dumps(dict(status='Reading image')),flush=True)
   try:s=subprocess.check_output(['./q4run','visual.py',str(target)],timeout=180,text=True).strip()
   except (subprocess.TimeoutExpired,subprocess.CalledProcessError) as e:   # the engine is gone or stuck: what was read without it is kept
    s='[Not described: %s]'%runpy.run_path('health.py')['gone'](-signal.SIGALRM if isinstance(e,subprocess.TimeoutExpired) else e.returncode)
   if written:s+='\n\nRecognized text\n'+written;pictured=[1]
   if missing=='now':words=runpy.run_path('casestore.py');s+='\n\n[%s. %s The picture is kept here. Import it again in a few minutes to try again.]'%(words['refused'](parts=bool(written)),words['AGAIN'])
   elif missing:s+='\n\n[Parts of this picture could not be read as text.]'
  else:
   try:s=extract(p,pictured)
   except Exception:
    if not os.environ.get('HARBOR_CASE'):raise
    s=''
  import runpy;words=runpy.run_path('casestore.py');note='\n\n'+words['careful']([words['named'](display,pictured)]) if pictured and s.strip() else ''
  case=os.environ.get('HARBOR_CASE')
  if files:os.replace(target,Path('artifacts')/target.name)
  if case:
   import runpy
   try:added=runpy.run_path('caseingest.py')['ingest'](case,p,display)
   except Exception as e:added='Nothing was added to the case. '+(FULL if full(e) else getattr(e,'plain','') or 'The file could not be stored ('+type(e).__name__+').')
   print(json.dumps(dict(answer=added+'\n\nLocal extract · '+display+'\n'+(s.strip() or '(no readable text)')+('' if words['CAREFUL'] in added else note),files=files,stats=seen)))
  else:
   assert s.strip()
   print(json.dumps(dict(answer='Local extract · '+display+'\n'+s+note,files=files,stats=seen)))
 except TooLarge:print(json.dumps(dict(answer='Could not read this file. This picture has too many pixels: up to 64 million can be read.')))
 except Missing:print(json.dumps(dict(answer='This recording was not read: listening to it needs the optional speech engine, which is not installed in this copy of DENBOX AI.')))
 except Exception as e:print(json.dumps(dict(answer='Could not read this file. '+(FULL if full(e) else getattr(e,'plain','') or 'Choose a supported file under 50 MB.'))))
