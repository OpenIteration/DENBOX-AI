import os,time,json,hashlib,pathlib,sys
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',HF_HOME=os.path.abspath('hf-local'))
import mlx.core as mx
def load4():
 """Loads the model chosen in the app: (the engine, its MLX processor or None). Every engine has the same interface (docs/RUNTIMES.md):
 sees, stream(messages,limit,temperature,think,images) and close(). The owner's oMLX checkpoint keeps its original, verified path."""
 import mlxengine
 from backends import chosen;a=chosen()
 if a.get('runtime')=='cloud':
  import cloud;return cloud.Model(a),None
 if a.get('runtime') in ('ollama','lmstudio'):
  import servers;return servers.Model(a),None
 if a.get('runtime')=='llama':
  import llamacpp;return llamacpp.Model(a),None
 if a.get('runtime')=='bundled':
  m=mlxengine.load(str(pathlib.Path(a['path']).resolve()),a.get('kind')=='vision' or bool(a.get('blind')),False if a.get('blind') else None,**(dict(adapter=a['adapter']) if a.get('adapter') else {}));return m,m.processor
 m=json.load(open('q4.json'))
 root=pathlib.Path(m['id'].split('/')[-1]).resolve()
 for x in m['siblings']:
  if not x['rfilename'].endswith(('.py','.json','.model','.safetensors')):continue
  p=root/x['rfilename']
  if p.is_symlink() or p.stat().st_size!=x['size']:raise ValueError('Unexpected local file')
  if 'lfs' not in x and hashlib.sha1(b'blob '+str(x['size']).encode()+b'\0'+p.read_bytes()).hexdigest()!=x['blobId']:raise ValueError('File changed')
 from omlx.utils.model_loading import maybe_apply_pre_load_patches
 from omlx.model_settings import ModelSettings
 maybe_apply_pre_load_patches(str(root),ModelSettings(qwen4_ple_ssd_offload=True,trust_remote_code=True),for_vlm=True)
 m=mlxengine.load(str(root),True,trust_remote_code=True);return m,m.processor
def predict(m,t,messages,limit,think=False,temperature=0.0):return m.stream(messages,limit,temperature,think)
def pictures(paths,side=None):
 """Opens attached pictures in the size a model gets: a sheet of video stills larger than one picture."""
 from PIL import Image
 return [fitted(Image.open(p),side or (1536 if os.path.basename(p).startswith('sheet-') else 1024)) for p in paths[:4]]
def inline(texts):
 """The pictures that came inside a request, in base64 (assistantworker.py), as small as attached ones. Only these bytes are read, no file."""
 import base64,io
 from PIL import Image
 out=[]
 for t in texts:
  try:
   im=Image.open(io.BytesIO(base64.b64decode(t)),formats=('PNG','JPEG','WEBP'))
   if im.width*im.height>50_000_000:raise ValueError
   out.append(fitted(im))
  except Exception:raise ValueError('A picture cannot be read, or it has more than 50 million points.')
 return out
def fitted(im,size=1024):
 from PIL import Image
 im=im.convert('RGB');im.thumbnail((size,size))
 if max(im.size)>100*min(im.size):strip=im;im=Image.new('RGB',[max(n,max(strip.size)//100+1) for n in strip.size],'white');im.paste(strip)   # picture models refuse strips narrower than 1 to 200
 return im
def predict_images(m,t,messages,images,limit,think=False,temperature=0.0):
 """Like predict, with pictures the owner attached placed before the last message, so the model sees them."""
 return m.stream(messages,limit,temperature,think,pictures(images))
if __name__=='__main__':
 import fcntl
 gate=open('gpu.lock','w');fcntl.flock(gate,fcntl.LOCK_EX)
 s=time.monotonic();m,t=load4();print('Loaded',time.monotonic()-s,flush=True)
 for q in ['What is 137 times 19? Only return digits.','Write just the JSON array of file extensions for a PDF and Word file using lowercase extensions without dots.']:
  s=time.monotonic();out=''
  for j,r in enumerate(predict(m,t,[dict(role='user',content=q)],96)):
   if not j:print('TTFT',time.monotonic()-s,flush=True)
   out+=r.text
  print(repr(out),r.generation_tps,mx.get_peak_memory(),flush=True)
