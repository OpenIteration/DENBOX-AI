"""The limit of 5 minutes in agentworker.py is for an engine that is silent. An answer that is still being written goes on, in a task that works by itself and in a
project. The real agentworker.py and work.py run with a made-up model that writes one word after the other; the 5 minutes last one second here. No model is loaded."""
import json, os, pathlib, runpy, shutil, signal, subprocess, sys, tempfile

here = pathlib.Path.cwd(); P = pathlib.Path; sys.dont_write_bytecode = True
MODEL = '''import os, time, types
class M:
    vision = sees = os.environ.get('EYES') == '1'; context = 32768; cut = False
    def pieces(self, limit):
        for n in range(1, 13):
            if os.environ.get('SILENT') and n == 4: time.sleep(30)
            time.sleep(.2); yield types.SimpleNamespace(text='word%d ' % n, count=n, cut=False)
    def stream(self, messages, limit, heat=0.0, think=False, images=()): return self.pieces(limit)
    def run(self, ids, limit, prompt_cache_state=None): return self.pieces(limit)
    def ids(self, messages, think, tools=None): return [0] * 9
    def size(self, messages, tools, think=False): return 9
    def count(self, messages, think): return 9
    def read(self, text, tools): return text.strip(), []
    def call(self, messages, tools, limit, think=False, alive=None):
        said = ''
        for r in self.pieces(limit):
            said += r.text
            if alive: alive()
        return said.strip(), []
def load4(): return M(), None
'''
OPEN = "import signal, sys, runpy; sys.path.insert(0, '.'); real = signal.setitimer; signal.alarm = lambda s: real(signal.ITIMER_REAL, 1 if s >= 300 else 0 if not s else 20); runpy.run_path('agentworker.py', run_name='__main__')"
WHOLE = ' '.join('word%d' % n for n in range(1, 13)); TOOLS = [dict(type='function', function=dict(name='calculate', description='x', parameters=dict(type='object', properties={}, required=[])))]
wrong = []


def check(name, ok, got=''):
    print('ok  ' if ok else 'FAIL', name, '' if ok else '· %s' % (got,)); wrong.extend([name] * (not ok))


with tempfile.TemporaryDirectory(prefix='steady-') as t:
    for f in here.glob('*.py'): shutil.copy(f, t)
    os.chdir(t); P('qwen.py').write_text(MODEL); P('resources.py').write_text('def admit(*a): pass\n'); P('active-model.json').write_text(json.dumps(dict(runtime='bundled', key='k', kind='text', path='nowhere')))
    P('denbox-runtime/bin').mkdir(parents=True); P('denbox-runtime/bin/python3').touch(); P('mlx_vlm/generate').mkdir(parents=True); [P(n).touch() for n in ('mlx_vlm/__init__.py', 'mlx_vlm/generate/__init__.py')]; P('mlx_vlm/generate/common.py').write_text('class PromptCacheState: pass\n')
    W = runpy.run_path('work.py'); hello = [dict(role='user', content='Write twelve words.')]

    def alone(tools=None, **env):
        m = W['Model'](command=(sys.executable, '-s', '-c', OPEN), env=dict(os.environ, **env))
        try: return m.ask(hello, 4000, tools)['said'].strip()
        except W['Gone'] as e: return 'Gone: %s' % e
        finally: m.close()

    def project(mode, **env):
        r = subprocess.run([sys.executable, '-s', '-c', OPEN], input=json.dumps(dict(mode=mode, task='What is it?')) + '\n', capture_output=True, text=True, env=dict(os.environ, **env), timeout=60)
        return r.returncode, [json.loads(l) for l in r.stdout.splitlines()][-1].get('answer')
    check('a task that works by itself: an answer without tools is written to its end', (got := alone()) == WHOLE, got)
    check('the same with tools', (got := alone(TOOLS)) == WHOLE, got)
    check('the same with a model that reads pictures', (got := alone(TOOLS, EYES='1')) == WHOLE, got)
    check('a question about a project: a text model finishes a long step', (got := project('Ask')) == (0, WHOLE), got)
    check('the same with a model that reads pictures', (got := project('Ask', EYES='1')) == (0, WHOLE), got)
    check('an engine that has gone silent is still ended', alone(SILENT='1').startswith('Gone: ') and project('Ask', SILENT='1') == (-signal.SIGALRM, None))
    os.chdir(here)
print('FAIL %d' % len(wrong) if wrong else 'PASS a slow model may finish, a silent one is ended'); sys.exit(bool(wrong))
