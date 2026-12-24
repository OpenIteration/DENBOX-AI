"""The owner's Qwen4 on the same drawn screens, asked for a place as the app's look step does."""
import fcntl,json,re,statistics,sys,time,pathlib
sys.path.insert(0,'.')
gate=open('gpu.lock','w');fcntl.flock(gate,fcntl.LOCK_EX)
import qwen,mlx.core as mx
S=pathlib.Path(sys.argv[1]);m,t=qwen.load4();tot={};ms=[]
for a in json.loads((S/'asked.json').read_text()):
 im=qwen.pictures([S/a['file']],1024)
 q='This is a screen picture. The task is: %s. Where is the middle of that control, in percent across from the left and percent down from the top? Answer only with two numbers like 12.5, 40.0. If it is not in the picture, answer only: none.'%a['ask']
 b=time.time();o=''.join(r.text for r in m.stream([dict(role='user',content=q)],40,images=im)).replace('<|im_end|>','').strip();ms.append((time.time()-b)*1000)
 n=re.findall(r'\d+(?:\.\d+)?',o);k=tot.setdefault(a['kind'],dict(right=0,wrong=0,none=0,tries=0));k['tries']+=1
 if len(n)<2:k['none']+=1
 else:
  x,y=float(n[0])/100*1280,float(n[1])/100*800;B=a['box'];k['right' if B and B[0]<=x<=B[2] and B[1]<=y<=B[3] else 'wrong']+=1
 if k['tries']<3:print(a['ask'],B if (B:=a['box']) else None,repr(o),flush=True)
print(json.dumps(dict(results=tot,ms=dict(median=round(statistics.median(ms)),p95=round(sorted(ms)[int(len(ms)*.95)])),peak_gb=round(mx.get_peak_memory()/1e9,1))))
