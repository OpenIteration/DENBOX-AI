"""A part of the page that is drawn anew keeps the keyboard where it was. The real page in WebKit without a window (pagerig.py); no model, the texts are made up here."""
import json, os, pathlib, runpy, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); S.db.execute("insert into turns(id,room,slot,question,response,files) values(1,?,1,'Why is there a tide?','The moon.','[]')", (S.current,)); S.db.commit(); STATE = json.loads(json.dumps(S.packet())); os.chdir(HERE)
def versions(n): s = json.loads(json.dumps(STATE)); s['rows'][0][5] = n; s['rows'][0][6] = 3; return s
p = Page(None, versions(3)); p.until("!!document.querySelector('#t1 .versions')", 'the versions')
AT = "(a=>a===document.body?'body':(a.closest('[data-key]')?.dataset.key||a.closest('section[id]')?.id||'')+' '+a.getAttribute('aria-label'))(document.activeElement)"
def press(label): p.js("document.querySelector('#t1 [aria-label=\"%s\"]').focus();1" % label)
press('Previous version'); p.say(versions(2)); p.turn(.3); check('the arrow of the versions keeps the keyboard', p.js(AT) == 't1 Previous version', p.js(AT))
press('Previous version'); p.say(versions(1)); p.turn(.3); check('at the first version it goes to the other arrow', p.js(AT) == 't1 Next version', p.js(AT))
p.js("settings('Memory');1"); p.turn(.3); NOTES = [[7, '', 'Short answers', 1], [8, '', 'No lists', 1]]
box = "[...document.querySelectorAll('#notes .note')]"
p.js('showMemory(%s);1' % json.dumps(NOTES)); p.js("%s[1].querySelector('input').focus();1" % box); p.js('showMemory(%s);1' % json.dumps([NOTES[0], [8, '', 'No lists', 0]])); check('a note keeps it after it was switched off', p.js(AT) == 'n8 Use this note', p.js(AT))
p.js("%s[0].querySelector('[aria-label=\"Delete note\"]').focus();1" % box); p.js('showMemory(%s);1' % json.dumps([NOTES[1]])); check('after a deletion it goes to the same button of the next note', p.js(AT) == 'n8 Delete note', p.js(AT))
p.js("settings('Schedule');1"); p.turn(.3); TASKS = [[3, 'Tides', 'say', 'daily', 0, 2000000000, 1, 0, None, '']]
p.js('showSchedules(%s);1' % json.dumps(TASKS)); p.js("document.querySelector('#schedules [aria-label=\"Edit task\"]').focus();1"); p.js('showSchedules(%s);1' % json.dumps(TASKS)); check('a scheduled task keeps it too', p.js(AT) == 's3 Edit task', p.js(AT))
p.js('modal.close();1'); p.turn(.2)
# a chat gets a new title with Return: the keyboard stays on that chat
p.js("renaming=current;sidebar();1"); p.turn(.2); p.js("{let i=rooms.querySelector('input.name');i.value='Tides';i.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}))}1")
s = json.loads(json.dumps(STATE)); p.say(s); p.turn(.3); check('a renamed chat keeps it', p.js("document.activeElement.closest('.room')?.dataset.id") == str(STATE['current']), p.js('document.activeElement.outerHTML.slice(0,200)'))
T.cleanup()
if wrong: sys.exit('%d failed' % len(wrong))
print('PASS the keyboard stays')
