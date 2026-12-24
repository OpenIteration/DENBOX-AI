"""The line about the first download above the message box goes when another model answers. The real page in WebKit without a window (pagerig.py); what the app
knows about models is made up here."""
import json, os, pathlib, runpy, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); STATE = json.loads(json.dumps(S.packet())); os.chdir(HERE)
p = Page(None, STATE)
FIRST = dict(key='made__up@' + 'd' * 12, repo='mlx-community/Qwen3-1.7B-4bit', size=10**9, because='chosen', first=True, error='The test answer was wrong.', message='The test answer was wrong.')
OTHER = dict(key='other@' + 'e' * 12, repo='mlx-community/Other-4bit', runtime='bundled', size=10**9, kind='text')
def line(state, active):
    hub = dict(active=active, first=dict(FIRST, state=state), installed=[], downloads=[], paused=[], short={}, memory=16, free=100, easy=None, bare=not active, dear='', auto=dict(why='', busy=False, error='', lost=False), servers=[], recommended=[])
    p.js('hubState=%s;setupBar();1' % json.dumps(hub)); return p.js("setupLine.hidden?'':setupLine.innerText")
for state in ('FAILED', 'PAUSED', 'INSTALLED'):
    got = line(state, None); check('without a model the way on is shown (%s)' % state, got, got)
    got = line(state, OTHER); check('with another model answering it is gone (%s)' % state, not got, got)
got = line('DOWNLOADING', OTHER); check('a download that goes on is still shown', got, got)
T.cleanup()
if wrong: sys.exit('%d failed' % len(wrong))
print('PASS the first-download line')
