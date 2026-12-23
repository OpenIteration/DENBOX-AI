"""Stop in the middle of a step in another app. SIMULATED: the helper, a small program that keeps the time of DENBOX Control: a slider in small moves 0.05 s
apart, a click of press and release 0.06 s apart after a moment of getting ready, and an end as soon as its connection ends. Real: Stop, and the way to the helper."""
import json, os, pathlib, queue, runpy, sqlite3, subprocess, sys, tempfile, threading, time, types
P = pathlib.Path; C, A = runpy.run_path('control.py'), runpy.run_path('agent.py')
HELPER = '''import json,os,queue,socket,sys,threading,time
s=socket.socket(socket.AF_UNIX);s.connect(sys.argv[1]);f=s.makefile('rwb');work=queue.Queue()
def note(t):open(sys.argv[2],'a').write('%s %.6f\\n'%(t,time.monotonic()))
def read():
    for l in f:work.put(json.loads(l))
    os._exit(0)
threading.Thread(target=read,daemon=True).start()
while True:
    q=work.get();op=q['op']
    if op=='adjust':
        for _ in range(q['times']):note('move');time.sleep(.05)
    if op in('scroll','fill'):time.sleep(.3);note(op)   # looks for its target first
    if op in('click','key'):time.sleep(.1);note('down');time.sleep(.06);note('up');time.sleep(.2)
    f.write(json.dumps(dict(id=q['id'],ok=True)).encode()+b'\\n');f.flush()
'''
with tempfile.TemporaryDirectory(prefix='stop-') as t:
    P(t, 'helper.py').write_text(HELPER); log = P(t, 'log'); kids = []
    w = C['Window'](lambda e: None, lambda path: kids.append(subprocess.Popen([sys.executable, '-I', t + '/helper.py', path, str(log)])))
    agent = A['Agent'](sqlite3.connect(':memory:', check_same_thread=False), types.SimpleNamespace(root=None, trusted=False), queue.Queue().put, ValueError)
    def halt(op, wait, how, **k):
        """Stops a step after `wait` seconds. Returns what the helper did, in seconds from the stop."""
        log.write_text(''); agent.stopping.clear(); c = C['Control'](w, agent.stopping, lambda **q: (True, False, '')); w.open(); kid = kids[-1]; said = []
        agent.run = dict(hand=c)
        def step():
            try: w.ask(op, agent.stopping, **k); said.append('done')
            except C['Trouble'] as e: said.append(str(e))
            c.done()
        th = threading.Thread(target=step); th.start(); time.sleep(wait); at = time.monotonic(); how(); took = time.monotonic() - at; th.join(8); kid.wait(8); assert not th.is_alive() and not w.alive() and said, (op, said)
        return [(n, float(x) - at) for n, x in (l.split() for l in log.read_text().splitlines())], took
    def quits(): agent.stop(); w.close()   # what the end of the app does, in this order
    for how in (agent.stop, quits):
        # small moves, scrolling and typing: nothing more, and Stop does not wait. The move under way at that moment may still be noted
        for op, k in (('adjust', dict(times=20)), ('scroll', {}), ('fill', dict(value='x'))):
            for wait in (.12, .2, .27):
                did, took = halt(op, wait, how, **k); assert not [x for x in did if x[1] > .03] and took < .5, (op, wait, did, took)
        # a click and a key: stopped at many moments, also between press and release. Never a press without its release
        for op in ('click', 'key'):
            between = 0
            for wait in [.02 + i * .012 for i in range(24)]:
                did, _ = halt(op, wait, how); names = [n for n, _ in did]; assert names in ([], ['down', 'up']), (op, wait, did); between += names == ['down', 'up'] and did[0][1] < 0 < did[1][1]
            assert between >= 2, 'the moment between press and release was not hit'
    did, _ = halt('scroll', .6, agent.stop); assert [n for n, _ in did] == ['scroll'], 'a step that is over when Stop comes was done'
    agent.stopping.clear(); assert w.ask('scroll', agent.stopping)['ok']; w.close(); kids[-1].wait(8)   # the next task starts a new helper
print('PASS stop in another app: slider, scrolling and typing end at once; a click or key that has begun is finished, never left pressed')
