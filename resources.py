import subprocess,os,time,json,re,pathlib,shutil,contextlib,tempfile
def sample(label):
 def read(*cmd):return subprocess.check_output(cmd,text=True,timeout=5)
 pressure=int(read('/usr/sbin/sysctl','-n','kern.memorystatus_vm_pressure_level'))
 vm=read('/usr/bin/vm_stat')
 pages={k:int(v) for k,v in re.findall(r'([A-Za-z ]+):\s+(\d+)\.',vm)}
 free=int(re.search('page size of (\\d+)',vm)[1])*sum(pages.get('Pages '+k,0) for k in ('free','inactive','speculative'))
 total=int(read('/usr/sbin/sysctl','-n','hw.memsize'))
 swap=read('/usr/sbin/sysctl','-n','vm.swapusage').strip()
 record=dict(stage=label,epoch=time.time(),pressure=pressure,free_inactive_bytes=free,swap=swap,available_disk=shutil.disk_usage('.').free)
 with open('resources.jsonl','a') as f:f.write(json.dumps(record)+'\n')
 return record
def admit(label,amount):
 for wait in (0,1,2,4,8):
  time.sleep(wait)
  r=sample(label)
  if r['pressure']==1 and r['free_inactive_bytes']>=amount*1024**3:break
 if r['pressure']>1 or r['free_inactive_bytes']<amount*1024**3 or r['available_disk']<5*1024**3:raise RuntimeError('Insufficient memory or free disk space for '+label+'. Close unused applications and retry.')
