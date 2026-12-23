"""A stand-in for the AI model in a staged test folder, so that everybody can start the window tests without a model.
It follows simple words in the task and never more. What a real model would do, for example with orders hidden in an answer, is not tested by it."""
import os, pathlib
P = pathlib.Path
AGENT = r'''import json,re,sys,time
time.sleep(1)   # a page that waits for the start must be able to see it
job=json.loads(sys.stdin.readline());task=job['task'].rsplit('Current task:',1)[-1];tools=[t[0] for t in job.get('tools') or []]
def do(name,**a):
    print(json.dumps(dict(call=dict(name=name,args=a))),flush=True);line=sys.stdin.readline()
    if not line:sys.exit()
    return json.loads(line)['result']
said='I have no tool for this, so I cannot find out.'
m=re.search(r'how many (?:of )?([a-z ]+?) are in stock',task)
if m and any(t.endswith('__stock') for t in tools):said='The tool said: '+do(next(t for t in tools if t.endswith('__stock')),product=m[1])
for name,args in re.findall(r'CALL (\w+) (\{.*?\})(?= CALL|$)',task):said='The tool said: '+do(name,**json.loads(args))
print(json.dumps(dict(answer=said)),flush=True)
'''
CHAT = r'''import json,os,sys,time
time.sleep(1)
i,q,past=json.loads(input())[:3];skill=os.environ.get('HARBOR_SKILL','')
print(json.dumps(dict(answer=('Ahoy! ' if 'Ahoy' in skill else '')+'A made-up answer.')),flush=True)
'''


def put():
    P('agentworker.py').write_text(AGENT); P('coordinator.py').unlink(missing_ok=True); P('coordinator.py').write_text(CHAT)
    P('q4run').write_text('#!/bin/zsh\nexec ./denbox-runtime/bin/python3 -IB "$@"\n'); os.chmod('q4run', 0o755); P('gpu.lock').touch()
    s = P('stageapp.py').read_text()
    for a, b in (("  m=hub.active() or {}\n", "  m=dict(runtime='omlx',key='stand-in')\n"), ('   model=hub.active()\n', "   model=dict(runtime='omlx',key='stand-in')\n")):
        assert s.count(a) == 1, a; s = s.replace(a, b)
    P('stageapp.py').write_text(s)
