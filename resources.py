import subprocess,os,runpy,time,json,re,pathlib,shutil,contextlib,tempfile
def sample(label):
 def read(*cmd):return subprocess.check_output(cmd,text=True,timeout=5)
 pressure=int(read('/usr/sbin/sysctl','-n','kern.memorystatus_vm_pressure_level'))
 vm=read('/usr/bin/vm_stat')
 pages={k:int(v) for k,v in re.findall(r'([A-Za-z ]+):\s+(\d+)\.',vm)}
 free=int(re.search('page size of (\\d+)',vm)[1])*sum(pages.get('Pages '+k,0) for k in ('free','inactive','speculative'))
 total=int(read('/usr/sbin/sysctl','-n','hw.memsize'))
 swap=read('/usr/sbin/sysctl','-n','vm.swapusage').strip()
 record=dict(stage=label,epoch=time.time(),pressure=pressure,free_inactive_bytes=free,swap=swap,available_disk=shutil.disk_usage('.').free,total=total)
 with open('resources.jsonl','a') as f:f.write(json.dumps(record)+'\n')
 return record
def need(request=None):
 """Who and how many GB, for the chosen model: weights, the memory of a conversation as long as this one (request) with its answer, working space and
 pictures. The figure is the estimate of Preferences, Models. What is not known, and the owner's own oMLX, counts as a large model: 25 GB."""
 try:e=json.loads(os.environ.get('HARBOR_MODEL') or pathlib.Path('active-model.json').read_text())
 except (OSError,ValueError):e={}
 name=str(e.get('repo') or '').split('/')[-1] or 'The chosen model'
 if e.get('runtime')=='cloud':return 'DENBOX AI',1
 if e.get('runtime')!='bundled':return name,25
 try:
  folder=pathlib.Path(e['path']);size=sum(f.stat().st_size for f in folder.glob('*.safetensors'));c=json.loads((folder/'config.json').read_text());t=c.get('text_config') or c
  known=size and all(type(t.get(k)) is int and t[k]>0 for k in ('num_hidden_layers','num_key_value_heads')) and (t.get('head_dim') or t.get('hidden_size') and t.get('num_attention_heads'))
  if not known or t.get('kv_lora_rank'):raise ValueError()
  tokens=32768 if request is None else min(32768,1500+sum(len(x)//3+len(re.findall(r'[^\w\s]|\d',x)) for x in (request,*(os.environ.get('HARBOR_'+k) or '' for k in ('INSTRUCTIONS','MEMORY','SKILL')))))+(16384 if os.environ.get('HARBOR_THINK')=='16384' else 8192)
  return name,runpy.run_path('models.py')['estimate'](dict(size=size),c,tokens)+(1.3*max(1,len(json.loads(os.environ.get('HARBOR_IMAGES') or '[]'))) if 'vision_config' in c else 0)
 except (OSError,ValueError,KeyError,TypeError,AttributeError):return 'How much memory %s takes is not known, so it counts as a large model and'%name,25
def admit(label,amount,request=None):
 G=1024**3;model=label=='Qwen4';who=label
 if model:who,amount=need(request)
 for wait in (0,1,2,4,8):
  time.sleep(wait)
  r=sample(label);most=max(r['total']*.8,r['total']-max(4*G,r['total']*.1))   # the rest always stays with macOS
  if amount*G>most:raise RuntimeError('%s needs about %.1f GB of memory, more than this Mac with %.0f GB can give.%s'%(who,amount,r['total']/G,' Choose a smaller model in Preferences, Models.' if model else ''))
  if r['pressure']==1 and r['free_inactive_bytes']>=amount*G:break
 if r['pressure']>1 or r['free_inactive_bytes']<amount*G or r['available_disk']<5*G:raise RuntimeError('%s needs about %.1f GB of free memory, and %.1f GB is free now%s. Close other apps and try again%s'%(who,amount,r['free_inactive_bytes']/G,', macOS reports that memory is short' if r['pressure']>1 else ', with less than 5 GB of disk space' if r['available_disk']<5*G else '',', or choose a smaller model in Preferences, Models.' if model else '.'))
