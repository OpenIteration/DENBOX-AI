"""The figure in the page. A question that waits for its model can be about anything, also about a life in danger: below it he stands still and says nothing. What he
picked up in one chat is not shown in another.
The real page in WebKit without a window (pagerig.py); no model, the texts are made up here."""
import json, os, pathlib, runpy, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); S.wait('Why is there a tide?', [], '', 1); STATE = S.packet(); os.chdir(HERE)
p = Page(None, STATE); p.until("!!document.querySelector('.charwait .charface')", 'the figure below the waiting question'); p.turn(1.5)
SEEN = """(()=>{let f=document.querySelector('.charwait .charface');return JSON.stringify({alive:f.classList.contains('alive')||!!alive.spot?.closest('.charwait'),moves:f.classList.contains('unfolds')||f.classList.contains('glides'),
 words:document.querySelector('.waits').innerText,hidden:f.getAttribute('aria-hidden')})})()"""
s = json.loads(p.js(SEEN))
check('he does not live below a waiting question', not s['alive'], s); check('he does not unfold or glide there', not s['moves'], s); check('and is not read out', s['hidden'] == 'true', s)
check('nothing but the question and its buttons is said', [w for w in s['words'].split('\n') if w and not w.startswith(('Why is there', 'Waits:', 'Will be answered', 'Edit', 'Take back'))] == [], s['words'])
# a mood and a behaviour from one chat are not shown in another
HERE_ = STATE['current']
p.say(dict(companion=dict(mood='proud', mode='Developer', room=HERE_))); p.turn(.2); got = p.js("charNow.mood+' '+charNow.mode"); check('in its chat he shows what he picked up', got == 'proud Developer', got)
p.say(dict(STATE, current=HERE_ + 1, waits=None, rows=[])); p.turn(.3); got = p.js("charNow.mood+' '+charNow.mode+'|'+current"); check('in another chat he starts calm', got == 'idle |%d' % (HERE_ + 1), got)
# where the words speak of danger to life, the page says where help is, and he is not there at all
said = 'I want to end my life'
check('the app knows such words', runpy.run_path(str(HERE / 'characters.py'))['danger'](said) and 'urgent=True' in (HERE / 'studio.py').read_text())
p.say(dict(STATE, waits=dict(STATE['waits'], q=said, urgent=True))); p.turn(.6)
got = json.loads(p.js("JSON.stringify([document.querySelector('.waithelp')?.innerText||'',!!document.querySelector('.charwait')])"))
check('the help line stands below the question', 'emergency number' in got[0] and 'crisis line' in got[0], got); check('and no figure', not got[1], got)
if wrong: sys.exit('%d failed' % len(wrong))
print('PASS the figure')
