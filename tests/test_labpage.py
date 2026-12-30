"""Model Lab on the real page in WebKit without a window: from an empty set of examples to a trained, tested version that answers, and back. The app around the page is the one of
tests/test_workpage.py with the lines of studio.py that belong to Model Lab, the real models.py, lab.py and trainer.py, and a very small model of random numbers. The proposals come from a
script.    build/runtime/bin/python3 -I tests/test_labpage.py [folder for pictures]"""
import contextlib, json, os, pathlib, runpy, subprocess, sys, threading, time, types
HERE = pathlib.Path(__file__).resolve().parents[1]; src = (HERE / 'tests/test_workpage.py').read_text().split('\nrooms = tempfile')[0].split("if sys.argv[1:2] == ['half']")[0]; SHOTS = pathlib.Path(sys.argv[1]).resolve() if sys.argv[1:] else None
G = dict(__name__='rig', __file__=str(HERE / 'tests/test_workpage.py')); exec(compile(src, 'test_workpage.py', 'exec'), G); check, App, STUDIO, wrong, P, AppKit, WebKit = (G[k] for k in ('check', 'App', 'STUDIO', 'wrong', 'P', 'AppKit', 'WebKit')); import tempfile
BLOCK = STUDIO[STUDIO.index('# ---------- Model Lab'):]; BLOCK = BLOCK[:BLOCK.index("\n", BLOCK.index("def labsave(name):"))+1] + BLOCK[BLOCK.index(" panel=A.NSSavePanel"):].split('\n')[0] + '\n'
os.environ.update(DENBOX_LAB_CPU='1', DENBOX_NO_KEYCHAIN='1'); rooms = tempfile.TemporaryDirectory(); PY = sys.executable; home = P(rooms.name) / 'app'; home.mkdir()
for n in (11, 12): subprocess.run([PY, '-I', str(HERE / 'tests/tinymodel.py'), str(home / 'models' / ('tiny-%d' % n)), 'qwen3', str(n)], check=True, capture_output=True)
def hear(self, x):
    if x['action'] == 'models' and x['op'] == 'lab':
        def work():
            try: v = dict(ok=self.g['labdo'](x))
            except self.g['labbad'] as e: v = dict(error=str(e))
            except Exception as e: import traceback; traceback.print_exc(); v = dict(error='FAULT ' + str(e))
            self.later(self.say, dict(dev=dict(v, id=x['id'])))
        threading.Thread(target=work, daemon=True).start(); return
    if x['action'] == 'models' and x['op'] == 'list' and self.hub: return self.say(dict(dev=dict(id=x['id'], ok=dict(active=self.hub.active(), installed=[dict(e, key=k) for k, e in self.hub.installed().items()], paused=[], downloads=[], route=self.g['shownroute']()))))
    if x['action'] in ('assistantSave', 'promptSave', 'copy', 'ask'): self.sent.append(x); return
    was(self, x)
was = App.hear; App.hear = hear; App.sent = []; App.hub = None
a = App(home); os.chdir(home); hub = a.hub = types.SimpleNamespace(**runpy.run_path(str(HERE / 'models.py'))); B = 'tiny@' + '1' * 12
hub.update(B, runtime='bundled', path=str(home / 'models/tiny-11'), kind='text', repo='made-here/Tiny-11', commit='a' * 40, size=9e5, license='apache-2.0', state='READY'); hub.set_active(B)
busy = types.SimpleNamespace(alone=lambda: contextlib.nullcontext()); a.g.update(hub=hub, quitting=threading.Event(), downloads={}, checking={}, repairs=busy, fixes=dict(Trouble=RuntimeError), cool=lambda: None, VERSION='test', TEST_FOLDERS=True, threading=threading, routing=None, shutil=__import__('shutil'),
    perf=types.SimpleNamespace(awake=lambda pid: None), onmain=lambda f: a.onmain(f), testpick=lambda: a.pick, MEASURES='measured', AppHelper=types.SimpleNamespace(callAfter=lambda f, *v: a.later(f, *v), callLater=lambda *v: None)); a.g['store'].db.execute('create table if not exists routes(scope text,task text,key text,name text)')
def onmain(f):
    if threading.current_thread() is threading.main_thread(): return f()
    done, out = threading.Event(), []
    def go():
        try: out.append((f(), None))
        except Exception as e: out.append((None, e))
        done.set()
    a.later(go); done.wait(30)
    if out[0][1]: raise out[0][1]
    return out[0][0]
a.onmain = onmain; exec(compile(BLOCK, 'studio.py', 'exec'), a.g); lab = a.g['lab']; lab.command = [PY, '-I', str(HERE / 'trainer.py')]; said = []
a.g['labmodel'] = lambda room, stop, tell: ((lambda m, n: (heard.append(m), said.pop(0))[1]), lambda: None, dict(name='Made-Up-4B', key='m')); heard = []
text = lambda: a.js("modal.open?modal.innerText:''"); at = lambda s: "modal.open&&modal.innerText.includes(%s)" % json.dumps(s)
def press(t):
    a.turn(.05); ok = a.js("(()=>{let b=[...modal.querySelectorAll('button')].filter(b=>!b.disabled&&(b.innerText.trim().split('\\n')[0]||b.title)===%s).at(-1);b?.click();return !!b})()" % json.dumps(t)); assert ok, ('no button', t, text()[:900])
wait = a.until; a.until = lambda c, s=15: wait(c, s) is not None or sys.exit('It did not come: %s\n%s' % (c, text()[-900:]))
def put(q, v): a.js("(()=>{let n=modal.querySelector(%s);n.value=%s;n.oninput?.();n.dispatchEvent(new Event('input'));n.onchange?.();return 1})()" % (json.dumps(q), json.dumps(v)))
def shot(name, w=1230, h=790, dark=False):
    if not SHOTS: return
    a.view.setFrame_(AppKit.NSMakeRect(0, 0, w, h)); a.view.setAppearance_(AppKit.NSAppearance.appearanceNamed_('NSAppearanceNameDarkAqua' if dark else 'NSAppearanceNameAqua')); a.turn(.3); a.js("document.getAnimations().forEach(a=>{try{a.finish()}catch{}});1"); got = []; a.view.takeSnapshotWithConfiguration_completionHandler_(None, lambda i, e: got.append(i)); end = time.monotonic() + 10
    while not got and time.monotonic() < end: a.turn(.02)
    rep = AppKit.NSBitmapImageRep.imageRepWithData_(got[0].TIFFRepresentation()); (SHOTS / (name + '.png')).write_bytes(bytes(rep.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, {})))

# ---------- the empty page
a.js('labOpen();1'); a.until(at('Make a version of your AI model')); t = text(); check('the five ways stand there, nothing is made and nothing runs', all(w in t for w in ('Write like me', 'Use my updated files', 'Learn from these corrections', 'Use an adapter I already have', 'Build my own model', 'None yet', 'nothing learns by itself')) and not (home / 'lab/datasets').exists() and not a.js("!!$('lablive')"), t); shot('lab-empty')
press('Learn from these corrections'); a.until(at('you need examples')); press('New set'); a.until(at('Name of the new set')); put('input', 'Counts'); press('Save'); a.until(at('0 examples approved'))
rows = [dict(messages=[dict(role='user', content='Count %s %d and %s %d.' % (x, n + 2, y, n * 3 + 1)), dict(role='assistant', content='%s — %d\n%s — %d\nTotal — %d' % (x, n + 2, y, n * 3 + 1, n * 4 + 3))]) for n, (x, y) in enumerate((x, y) for x in ('apple', 'pear', 'plum', 'cherry', 'lemon') for y in ('kiwi', 'mango', 'olive', 'onion', 'leek', 'radish'))] + [dict(messages=[dict(role='user', content='Who?'), dict(role='assistant', content='Write to ada@example.org')])]
(home / 'in.jsonl').write_text('\n'.join(map(json.dumps, rows)) + '\nnot json\n'); a.pick = str(home / 'in.jsonl'); press('Bring a file…'); a.until(at('Why may you use')); press('Save'); a.until(at('31 examples came in, 1 could not be used')); t = text(); check('a file is taken in for looking at; what cannot be used is named by its line', '0 examples approved' in t and '31 to look at' in t and a.js("[...modal.querySelectorAll('details summary')].some(s=>s.innerText.includes('1 line could not be used'))"), t); press('Approve all without a finding'); a.until(at('30 examples approved'))
put('select', 'review'); a.until("modal.querySelectorAll('.labrow').length===1"); check('the row with an address waits for a look and says why', 'an e-mail address' in text()); shot('lab-set'); press('Show it without that'); a.until(at('Nothing is changed until you save it')); check('the text without it is shown first', '[e-mail removed]' in a.js("[...modal.querySelectorAll('textarea')].map(t=>t.value).join()") or 'ada@' not in a.js("[...modal.querySelectorAll('textarea')].map(t=>t.value).join()")); press('Save'); a.until(at('Saved.')); S = lab.sets.all()[0]['id']; check('changed, it waits for approval again', lab.sets.view(S)['review'] == 1)

# ---------- plan, trial, training
a.js('labOpen();1'); a.until(at('Counts')); press('Learn from these corrections'); a.until(at('Name of the new version')); put('input', 'My counts'); press('Show the plan'); a.until("!modal.querySelector('.laberror').hidden"); check('without the word about the licence there is no plan', 'may adapt this model' in a.js("modal.querySelector('.laberror').textContent"))
a.js("(()=>{let c=modal.querySelector('.labcheck input');c.checked=true;let s=[...modal.querySelectorAll('select')].at(-1);s.value='check';s.onchange();return 1})()"); shot('lab-plan'); press('Show the plan'); a.until(at('Plan: My counts')); t = text(); check('the plan names the model, licence, examples, settings and what is not known yet, and nothing has begun', all(w in t for w in ('Tiny-11', 'apache-2.0', '20 steps', 'unknown until one step was tried', 'It is not touched')) and 'Start the training' not in t and not lab.live, t)
press('Try one step'); a.until("$('lablive')"); a.until("!$('lablive')&&modal.innerText.includes('Trainings')", 60); press('Look at the plan'); a.until(at('measured on this Mac')); check('after one real step memory and time are measured, and only then it can start', 'Start the training' in text() and lab.every('experiments')[0]['trial']['peak_bytes'] > 0); shot('lab-measured')
press('Start the training'); a.until("$('lablive')"); a.until("$('labbar')&&!$('labbar').hidden", 60); check('the line shows the real step, and Stop is there', a.js("/Step \\d+ of 20/.test($('labstatus').textContent)&&!!modal.querySelector('[data-stop]')"), a.js("$('labstatus')?.textContent")); shot('lab-training'); press('Stop'); a.until("!$('lablive')", 60); a.turn(.3)
x = lab.every('experiments')[0]; check('stopped, it says so and offers to go on', x['state'] in ('interrupted', 'candidate') and (x['state'] == 'candidate' or 'Go on' in text()), (x['state'], text()[-600:]))
if x['state'] == 'interrupted': press('Go on'); a.until("$('lablive')"); a.until("!$('lablive')", 90)
a.until("modal.querySelectorAll('.labnode').length===2"); t = text(); check('the candidate stands under its model and answers nothing', 'candidate, not tested yet' in t.lower() and hub.active()['key'] == B and a.js("modal.querySelector('.labdot.on').parentNode.innerText").startswith('Tiny-11'), t)
# ---------- test, make ready, use, back
a.js("[...modal.querySelectorAll('button')].find(b=>b.getAttribute('aria-label')==='Open the version My counts').click();1"); a.until(at('Not tested yet')); check('untested it cannot be used', 'Make it ready' not in text() and 'Use for every chat' not in text()); press('Test it'); a.until("$('lablive')"); a.until("!$('lablive')", 120); v = lab.every('versions')[0]; check('the test ran', bool(v['judged']), v['state'])
a.until("[...modal.querySelectorAll('.labnode button')].length"); a.js("[...modal.querySelectorAll('button')].find(b=>b.getAttribute('aria-label')==='Open the version My counts').click();1"); a.until("modal.querySelector('[data-result]')"); t = text(); r = v['judged']['result']; check('the result says what it shows and what it does not', 'Not tested:' in t and 'Before' in t and ('not known' in t or r != 'mechanics'), t); shot('lab-result')
if r == 'mechanics':
    press('Make it ready to use'); a.until(at('Make “My counts” ready')); check('it asks, and says that nothing is known about quality', 'too few held-back examples' in text()); press('Make it ready'); a.until(at('Use for every chat')); check('ready is not in use', hub.active()['key'] == B)
    press('Use for every chat'); a.until(at('It answers from your next message on')); press('Use it'); a.until("modal.innerText.includes('Go back to the one before')"); K = lab.key(v); check('now it answers, and the mark stands at it', hub.active()['key'] == K and a.js("modal.querySelector('.labdot.on').parentNode.innerText").startswith('My counts'), text()); shot('lab-active'); shot('lab-active-dark', dark=True);
    press('Go back to the one before'); a.until("modal.querySelector('.labdot.on')?.parentNode.innerText.startsWith('Tiny-11')"); check('one press leads back', hub.active()['key'] == B)
# ---------- proposals: they change nothing
db = a.store.db; db.execute("insert into turns(id,room,question,response,files) values(500,(select id from rooms order by id limit 1),'How much are 2 tins at 27 euro?','Dear user, it is 52 euro, I am happy to help!','[]')"); db.commit(); before = db.execute('select response from turns where id=500').fetchone()
said[:] = [json.dumps(dict(problem='reasoning', evidence=['it is 52 euro'], repair='examples', text='2 × 27 euro = 54 euro.', test='How much are 3 tins at 27 euro?')), json.dumps(dict(better=True, problems=[dict(quote='99 euro', why='x')]))]
a.js("modal.close();labImprove(500);1"); a.until(at('What should be better?')); press('Save'); a.until("notice.innerText.includes('better answer is being worked on')||notice.innerText.includes('is ready')"); a.until("notice.innerText.includes('proposal of the model is ready')")
check('it does not open by itself over what somebody writes, and the note that it is being made is gone', a.js("!modal.open&&!notice.innerText.includes('being worked on')"), a.js('notice.innerText')); a.js("[...notice.querySelectorAll('button')].find(b=>b.innerText.trim()==='Show it').click();1"); a.until(at('A better answer?')); t = text(); check('its question belongs to its own chat only', 'Ask that question' in t and a.js("(()=>{let was=current,o=labUI.shown;current=-1;labProposal(labUI.shown);let n=modal.innerText.includes('Ask that question');current=was;labProposal(o);return !n&&modal.innerText.includes('Ask that question')})()"))
check('one new text with its reason, one review, and a word about what that is worth', all(w in t for w in ('it is 52 euro', '54 euro', 'no proof', '1 remark pointed at words that are not there')) and len(heard) == 2 and db.execute('select response from turns where id=500').fetchone() == before, t); check('numbers that nobody gave are named', '54' in t[t.index('These numbers'):][:140] if 'These numbers' in t else False, t); shot('lab-improve')
check('the review was not told what the first request said besides the texts', 'reasoning' not in json.dumps(heard[1])); press('Keep as an example…'); a.until(at('Correct the answer')); press('Put it in the set'); a.until(at('Approve it when you are sure')); check('kept as an example it waits for approval', lab.sets.view(S)['review'] == 2)
said[:] = ['I think it is fine.', '']; a.js("modal.close();labTry('improve',{turn:500,wish:'x'});1"); a.until("document.body.innerText.includes('did not answer in the form')"); check('an answer in no form is no proposal', len(heard) == 3)
for sql, why in (("update rooms set temp=1", 'temporary chat'), ("update rooms set temp=0,project='Case: X'", 'legal case')):
    db.execute(sql); db.commit(); a.js("window.no='';labAsk('turn',{turn:500}).catch(e=>no=e.message);1"); a.until('no'); check('no example from a ' + why, why in a.js('no'), a.js('no'))
db.execute("update rooms set project='',local=''"); db.commit(); said[:] = [json.dumps(dict(instructions='Write short sentences.', evidence=['See you. Bye.']))]; a.js("labVoice();1"); put('textarea', 'It rains. See you. Bye.'); press('Propose instructions'); a.until(at('Proposed instructions')); check('instructions are shown with what changes and where it saw it', 'Write short sentences.' in text() and '“See you. Bye.”' in text()); shot('lab-voice'); press('Save as a new assistant'); a.turn(.3); check('only a press saves them, as a new assistant', a.sent[-1]['action'] == 'assistantSave' and a.sent[-1]['id'] is None and a.sent[-1]['instructions'] == 'Write short sentences.', a.sent[-1:])
# ---------- sizes, keyboard
a.js('labOpen();1'); a.until("labOn()&&labUI.at==='home'"); press('Write like me'); a.until("labUI.at==='voice'"); check('from one page to the next the keyboard stays in the dialog', a.js("modal.contains(document.activeElement)"), a.js("document.activeElement.tagName"))
a.js("labUI.rowsOf='another set';labUI.rows={start:0,only:'excluded'};labSet(%s);1" % json.dumps(S)); a.until("labUI.at.startsWith('set ')"); check('what was shown of one set does not hide another', a.js("labUI.rows.only===''"))
for w, h in ((760, 540), (1230, 790), (1600, 1000)):
    a.view.setFrame_(AppKit.NSMakeRect(0, 0, w, h)); a.js('labOpen();1'); a.until("labOn()&&labUI.at==='home'"); a.turn(.2); check('it fits at %d by %d' % (w, h), a.js("modal.scrollWidth<=modal.clientWidth+1&&[...modal.querySelectorAll('button')].every(b=>{let r=b.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1})")); shot('lab-%d' % w, w, h)
check('every field and button has a name', a.js("(()=>{let bad=[];for(let f of [()=>labPlan(labUI.seen),()=>labVoice(),()=>labFiles(),()=>labBring(labUI.seen)]){f();for(let n of modal.querySelectorAll('button,input,select,textarea'))if(!(n.innerText?.trim()||n.title||n.getAttribute('aria-label')||n.labels?.length))bad.push(n.outerHTML.slice(0,90))}return JSON.stringify(bad)})()") == '[]')
a.js("agentMenu;1"); check('it stands in Commands, in the menu of an answer and in the menu of models', a.js("(()=>{palette();let c=modal.innerText.includes('Model Lab');modal.close();return c})()") and 'Model Lab…' in (HERE / 'routing.js').read_text() and 'labImprove(id)' in (HERE / 'lab.js').read_text())
a.clean('Model Lab'); print('%d wrong' % len(wrong)); sys.exit(bool(wrong))
