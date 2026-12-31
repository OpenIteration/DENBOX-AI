from pathlib import Path
import os,runpy,subprocess,time
FLIGHT=runpy.run_path(str(Path(__file__).with_name('flight.py')))['shared']()
def motion(out,prompt,source=None,frames=49,w=640,h=384):
 env={**os.environ,'HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1','PATH':str(Path('video/bin').absolute())+':/usr/bin:/bin','HF_HUB_DISABLE_TELEMETRY':'1'}
 cmd=['video/bin/ltx-2-mlx','generate','--distilled','--model',str(Path('ltx').absolute()),'--gemma',str(Path('gemma').absolute()),'--prompt',prompt,'--frames',str(frames),'--frame-rate','24','--width',str(w),'--height',str(h),'--seed','107','--output',str(out)]
 if source:cmd.extend(['--image',str(source),'0','0.85'])
 FLIGHT.engine(cmd,env=env,timeout=530,check=True,stdout=subprocess.DEVNULL)
if __name__=='__main__':
 import fcntl
 fp=open('gpu.lock','w');fcntl.flock(fp,fcntl.LOCK_EX)
 t=time.monotonic()
 motion('artifacts/river-test.mp4','A red paper boat gently floats downstream on a clear mountain brook. Water ripples around the paper hull, sunlight shimmers across small stones below. Slow tracking shot, natural daylight.',frames=33,w=512,h=320)
 print('Time',time.monotonic()-t)
