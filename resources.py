import subprocess,os,time,math,json,re,pathlib,shutil,contextlib,tempfile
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
def enough(amount):
 """Whether admit() would let this through now. Asks once and does not wait."""
 r=sample('waiting for room');return r['pressure']==1 and r['free_inactive_bytes']>=amount*1024**3 and r['available_disk']>=5*1024**3
OTHER={'image':'Making a picture','LTX':'Making a video'}
def admit(label,amount):
 """The safety limit before anything large is loaded. label: who needs it, amount: how many GB, for a model as backends.need() says. It cannot be
 switched off. Refuses with a RuntimeError in words for the owner: when the amount is more than this Mac can ever give (part of the memory always
 stays with macOS, as in room() of models.py), when macOS reports pressure, and when too little memory or disk space is free after 15 seconds."""
 G=1024**3;who=OTHER.get(label,label);smaller='' if label in OTHER else 'hoose a smaller model in Preferences, Models.'
 for wait in (0,1,2,4,8):
  time.sleep(wait) if wait else None
  r=sample(label);total=r['total'];most=max(total*.8,total-max(4*G,total*.1))
  if not amount*G<=most:raise RuntimeError('%s needs about %.1f GB of memory, more than this Mac with %.0f GB can give.%s'%(who,amount,total/G,smaller and ' C'+smaller))
  if r['pressure']==1 and r['free_inactive_bytes']>=amount*G:break
 help=' Close other apps and try again'+(', or c'+smaller if smaller else '.')
 if r['pressure']>1:raise RuntimeError('%s needs about %.1f GB of memory, and macOS reports that memory is short now.%s'%(who,amount,help))
 if r['free_inactive_bytes']<amount*G:raise RuntimeError('%s needs about %.1f GB of free memory, and %.1f GB is free now.%s'%(who,amount,max(0,min(math.floor(r['free_inactive_bytes']/G*10)/10,round(amount,1)-.1)),help))   # the figure of the memory button; what is free never reads as enough
 if r['available_disk']<5*G:raise RuntimeError('Less than 5 GB of disk space is free, so nothing was started. Free some space and try again.')
