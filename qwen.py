import os,time,json,hashlib,pathlib,sys
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',HF_HOME=os.path.abspath('hf-local'))
import mlx.core as mx
class _Text:
 """Gives a text-only model's tokenizer the same shape as a picture model's processor."""
 def __init__(self,tok):self.tokenizer=tok;self.text_only=True
def active():
 try:a=json.loads(os.environ['HARBOR_MODEL']) if os.environ.get('HARBOR_MODEL') else json.load(open('active-model.json'))   # the first: one answer with another model (Answer again with)
 except (OSError,ValueError):a=None
 if not isinstance(a,dict):raise ValueError('The record of the chosen model is missing or damaged, so nothing was loaded. Open Preferences, Models and choose a model.')
 return a
def load4():
 """Loads the model chosen in the app. The owner's oMLX checkpoint keeps its original, verified path."""
 a=active()
 if a.get('runtime')=='cloud':
  import cloud;return cloud.Model(a),cloud.Processor(a)
 if a.get('runtime')=='bundled':
  root=str(pathlib.Path(a['path']).resolve())
  if a.get('kind')=='vision':
   import mlx_vlm;return mlx_vlm.load(root,trust_remote_code=False)
  import mlx_lm;m,tok=mlx_lm.load(root);return m,_Text(tok)
 if a.get('runtime')!='omlx' or not os.path.exists('oMLX.app/Contents/MacOS/omlx-cluster-python'):raise ValueError('The chosen model has no engine DENBOX AI knows, so nothing was loaded. Open Preferences, Models and choose a model.')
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
 import mlx_vlm
 model,processor=mlx_vlm.load(str(root),trust_remote_code=True)
 return model,processor
def token_ids(x):
 """Token ids from apply_chat_template(tokenize=True): a plain list, or (transformers 5) a BatchEncoding holding input_ids."""
 if hasattr(x,'keys') and 'input_ids' in x.keys():x=x['input_ids']
 if hasattr(x,'tolist'):x=x.tolist()
 if x and isinstance(x[0],list):x=x[0]
 return list(x)
def predict(m,t,messages,limit,think=False,temperature=0.0):
 if getattr(t,'cloud',False):return m.stream(messages,limit,temperature)
 ids=token_ids(t.tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,enable_thinking=think))
 if len(ids)>int(os.environ.get("HARBOR_BENCH_LIMIT","32768")):raise ValueError('Request too long')
 if getattr(t,'text_only',False):
  import mlx_lm
  from mlx_lm.sample_utils import make_sampler
  return mlx_lm.stream_generate(m,t.tokenizer,ids,max_tokens=limit,sampler=make_sampler(temp=temperature))
 import mlx_vlm
 return mlx_vlm.stream_generate(m,t,'',input_ids=mx.array([ids]),max_tokens=limit,temperature=temperature)
def sees_pictures(t):
 """True only when the loaded model itself receives pictures (not text read out of them)."""
 return not getattr(t,'text_only',False) and not getattr(t,'cloud',False)
def predict_images(m,t,messages,images,limit,think=False,temperature=0.0):
 """Like predict, with pictures the owner attached placed before the last message, so the model sees them."""
 import mlx_vlm
 from PIL import Image
 pics=[]
 for p in images[:4]:
  im=Image.open(p).convert('RGB');size=1536 if os.path.basename(p).startswith('sheet-') else 1024;im.thumbnail((size,size));pics.append(im)
 last=messages[-1]
 messages=messages[:-1]+[dict(role='user',content=[*({'type':'image','image':im} for im in pics),{'type':'text','text':last['content']}])]
 prompt=t.tokenizer.apply_chat_template(messages,tokenize=False,add_generation_prompt=True,enable_thinking=think)
 return mlx_vlm.stream_generate(m,t,prompt,image=pics,max_tokens=limit,temperature=temperature)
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
