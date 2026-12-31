"""Calculator and TextEdit of this Mac, started hidden, with a throwaway file: like comptrials.py, but the apps are real. An app the owner has open is left alone.
It leaves one line in the history of Calculator and one in the recent files of TextEdit. The rest is as in comptrials.py: everything real but the app: agent.py, gate.py, control.py, the helper DENBOX Control, agentworker.py, skydive.py and a real model.
The app is made up and transparent (tests/compapp.swift), and its own log says what reached it. Each task is judged by that log, not by what the model says.
The helper runs as a child of this program and so has this program's macOS permissions, not its own. Nothing leaves this Mac.
Usage: comprealapps.py <folder of an MLX model> [seconds]     run with build/runtime/bin/python3 from the root of the project"""
import json, os, pathlib, plistlib, queue, random, runpy, secrets, sqlite3, statistics, subprocess, sys, tempfile, threading, time, types
P = pathlib.Path; HERE = P.cwd(); model = str(P(sys.argv[1]).resolve()); most = float(sys.argv[2]) if len(sys.argv) > 2 else 60; pick = random.SystemRandom()
A, C = runpy.run_path('agent.py'), runpy.run_path('control.py'); G = C['SHARED']['GATE']; about = json.loads((P(model) / 'config.json').read_text()); kids, rows = [], []
def build(folder):
    app = P(folder).resolve() / 'Comp Trial.app'; (app / 'Contents/MacOS').mkdir(parents=True); bundle = 'example.comp.trial.r' + secrets.token_hex(4)
    (app / 'Contents/Info.plist').write_bytes(plistlib.dumps(dict(CFBundleExecutable='Comp Trial', CFBundleIdentifier=bundle, CFBundleName='Comp Trial', CFBundlePackageType='APPL', LSMinimumSystemVersion='14.0', LSUIElement=True)))
    subprocess.run(['swiftc', '-swift-version', '5', 'tests/compapp.swift', '-o', app / 'Contents/MacOS/Comp Trial'], check=True, stderr=subprocess.DEVNULL); subprocess.run(['codesign', '--force', '--sign', '-', app], check=True, capture_output=True)
    return dict(name='Comp Trial', bundle=bundle, path=str(app), pid=0)
class Problem(Exception): pass
with tempfile.TemporaryDirectory() as t:
    made = build(t); log = P(t, 'app.log'); home = P(t, 'home'); home.mkdir()
    for n in os.listdir(HERE):   # a data folder of its own, with the program linked into it
        if not n.startswith('.') and n not in ('flight', 'journal', 'checkpoints', 'models', 'active-model.json'): (home / n).symlink_to(HERE / n)
    (home / 'denbox-runtime').exists() or (home / 'denbox-runtime').symlink_to(HERE / 'build/runtime'); os.chdir(home)
    record = dict(key='trial', runtime='bundled', path=model, model=model, repo=P(model).name, kind='vision' if isinstance(about.get('vision_config'), dict) else 'text')
    w = C['Window'](lambda e: None, lambda path: kids.append(subprocess.Popen(['control/DENBOX Control.app/Contents/MacOS/DENBOX Control', path])))
    out = queue.Queue(); dev = types.SimpleNamespace(root=None, trusted=False)
    far = dict(Computer=lambda stop, ask: C['Control'](w, stop, ask, find=lambda n: dict(made)))
    a = A['Agent'](sqlite3.connect(t + '/d.db', check_same_thread=False), dev, out.put, Problem, far=far, gate=G['Gate'], journal=G['Journal'](t + '/j')); a.env = {**os.environ, 'HARBOR_MODEL': json.dumps(record)}; a.model = dict(record)
    def task(goal, say=lambda q: (True, False), during=None):
        """(answer, state, questions, seconds to the first question, seconds in all). say: the owner's answer to a question."""
        began, asked, first = time.monotonic(), [], None; a.start(goal, 'Computer', app=dict(made), commands=True); last = 0
        while True:
            v = out.get(timeout=100)['agent']
            if 'ended' in v: run, answer, state = v['ended']; a.finish(run, answer, state); return answer, state, asked, first, time.monotonic() - began, run
            q = (v.get('live') or {}).get('waiting')
            if q and q['ask'] != last:
                last = q['ask']; first = first or time.monotonic() - began; asked.append(q); r = say(q)
                if r: a.decide(q['ask'], *r)
            if during: during(v.get('live') or {})
    def ps(n): return [int(x) for x in subprocess.run(['pgrep','-x',n],capture_output=True,text=True).stdout.split()]
    try:
        for name,path,goal in (('Calculator','/System/Applications/Calculator.app','Multiply 24 by 7 in Calculator'),('TextEdit','/System/Applications/TextEdit.app','Type “Hello from DENBOX” into the document')):
            if ps(name): print(name,'is in use by the owner: skipped'); continue
            f=P(t,'denbox trial.txt'); f.write_text('')
            subprocess.run(['open','-g','-j','-a',path,*([str(f)] if name=='TextEdit' else []),'--args','-ApplePersistenceIgnoreState','YES'],check=True); time.sleep(2.5); pid=ps(name)
            made.clear(); made.update(name=name,bundle='com.apple.calculator' if name=='Calculator' else 'com.apple.TextEdit',path=path,pid=0)
            try:
                r=task(goal); print(name,'|',r[1],'|',r[0][:400],'| %.1f s'%r[4]); [print('   asked:',json.dumps(q,ensure_ascii=False)[:500]) for q in r[2]]
                for st in (r[5].get('steps') or [])[-14:]: print('   step:',json.dumps(st,ensure_ascii=False,default=str)[:260])
                time.sleep(1); print('   file:',repr(f.read_text()))
            finally:
                for p in pid: os.kill(p,15)
    finally:
        w.close()
        for k in kids:
            if k.poll() is None: k.kill()
