"""Nothing that somebody writes loses its end without a word: every box with a limit counts, and says so instead of saving a part. The real page in WebKit without a window; texts are made up."""
import json, os, pathlib, runpy, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); os.chdir(HERE); S.db.execute("insert into turns(id,room,slot,question,response,files) values(1,?,1,'Hello','Hi','[]')", (S.current,)); S.db.commit(); STATE = json.loads(json.dumps(S.packet()))
heard = []; p = Page(lambda p, x: heard.append(x), STATE); p.turn(.3); p.js("window.askHost_=1;1"); sent = lambda a: [x for x in heard if x.get('action') == a]
def paste(box, n): p.js("{let b=%s;b.focus();b.select?.();document.execCommand('insertText',false,'x'.repeat(%d))}1" % (box, n)); p.turn(.1)
def button(where, label): return p.js("{let b=[...%s.querySelectorAll('button')].find(b=>b.innerText.trim()===%s);b.disabled?'off':'on'}" % (where, json.dumps(label)))
def press(where, label): p.js("[...%s.querySelectorAll('button')].find(b=>b.innerText.trim()===%s).click();1" % (where, json.dumps(label))); p.turn(.1)
def box(title, where, area, limit, save, action, field, comma):
    paste(area, limit + 500); told = p.js(where + '.innerText'); check(title + ': all of a text that is too long is in the box', p.js(area + '.value.length') == limit + 500, p.js(area + '.value.length'))
    check(title + ': it is counted, and it cannot be saved', format(limit + 500, ',') + ' of ' + comma in told and 'Shorten' in told and button(where, save) == 'off', told[-300:])
    p.js(area + ".value='';1"); paste(area, limit); check(title + ': what fits can be saved', button(where, save) == 'on' and 'Shorten' not in p.js(where + '.innerText'), button(where, save)); heard.clear(); press(where, save); got = sent(action); check(title + ': and all of it is', got and len(got[0][field]) == limit, [str(x)[:80] for x in heard])
p.js("options(current,new MouseEvent('click',{clientX:200,clientY:200}));1"); p.turn(.1); p.js("[...document.querySelectorAll('#menu button')].find(b=>b.innerText.includes('Chat instructions')).click();1"); p.turn(.1); box('Chat instructions', 'modal', "modal.querySelector('textarea')", 1800, 'Save', 'update', 'value', '1,800')
p.js("settings('Memory');1"); p.turn(.2); box('a note', 'pane', "pane.querySelector('textarea')", 1000, 'Add note', 'memoryAdd', 'text', '1,000')
p.js("settings('Prompts');1"); p.turn(.2); p.js("pane.querySelector('input').value='Name';1"); box('a prompt', 'pane', "pane.querySelector('textarea')", 8000, 'Save prompt', 'promptSave', 'text', '8,000')
p.js("settings('Schedule');1"); p.turn(.2); p.js("pane.querySelector('input').value='Name';1"); box('a scheduled task', 'pane', "pane.querySelector('textarea')", 8000, 'Save task', 'schedule', 'prompt', '8,000')
p.js("asstEdit();1"); p.turn(.3)
if p.js("!!document.getElementById('asstinstr')"): p.js("$('asstname').value='Name';1"); box('an assistant', 'pane', "$('asstinstr')", 4000, 'Save', 'assistantSave', 'instructions', '4,000')
else: check('(the form of an assistant opens)', False, p.js('pane.innerText'))
p.js("skillForm();1"); p.turn(.1); p.js("modal.querySelector('input').value='Name';1"); paste("modal.querySelector('textarea')", 12500); check('a skill: all of it stays, and it cannot be saved', p.js("modal.querySelector('textarea').value.length") == 12500 and '12,500 of 12,000' in p.js('modal.innerText') and button('modal', 'Save') == 'off', p.js('modal.innerText'))
p.js("modal.close();form('Edit note','short',()=>{},true,1000);1"); p.turn(.1); check('a short text is not counted', 'of 1,000' not in p.js('modal.innerText'), p.js('modal.innerText')); p.js('modal.close();1')
# the agent
p.js("window.asked=0;attempt_=1;dev.folder={name:'x',path:'/x',trusted:true};$('agenttask').value='y'.repeat(12500);1"); heard.clear(); p.js("$('agentgo').click();1"); p.turn(.2); check('a task for the agent that is too long is not started', not any('start' in json.dumps(x)[:200] for x in heard) and p.js("$('agenttask').value.length") == 12500 and '12,000' in p.js("document.getElementById('notice').innerText+[...document.querySelectorAll('.kept')].map(x=>x.innerText)"), (heard, p.js("document.getElementById('notice').innerText")))
# the message box: also while an answer is being written, and after another chat
s = json.loads(json.dumps(STATE)); s['rows'][0][2] = None; p.say(s); p.turn(.2); p.js("q.value='z'.repeat(12500);q.oninput();1"); p.turn(.1); check('the message box counts during an answer', p.js("count.hidden") is False or p.js("count.hidden") == 0, p.js("count.hidden"))
S.manage({'action': 'draft', 'id': S.current, 'text': 'z' * 15000}); check('a draft that is too long to send is kept whole', len(S.db.execute('select draft from rooms where id=?', (S.current,)).fetchone()[0]) == 15000, len(S.db.execute('select draft from rooms where id=?', (S.current,)).fetchone()[0]))
# a hit far back in a long chat is asked for once
s = json.loads(json.dumps(STATE)); s['more'] = True; s['rows'][0][0] = 500; p.say(s); p.turn(.2); heard.clear(); p.js('jump=7;showTurn();1'); p.turn(.1); check('the message is named', sent('more') and sent('more')[0].get('turn') == 7, heard); p.say(s); p.turn(.2); p.say(s); p.turn(.2); check('and asked for once, also when it does not come', len(sent('more')) == 1 and p.js('jump') == 0, (len(sent('more')), p.js('jump')))
T.cleanup(); print('PASS nothing loses its end' if not wrong else '%d FAILED' % len(wrong)); sys.stdout.flush(); os._exit(bool(wrong))
