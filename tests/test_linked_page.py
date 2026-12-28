"""The page of Linked Artifacts in the real built page, in WebKit without a window (pagerig.py). The messages go to the real linked.py and
a real Store in a temporary folder, without a model, the way studio.py passes them on; the file panels are not opened."""
import hashlib, json, os, pathlib, runpy, sys, tempfile
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); os.chdir(HERE); room = S.current
L = runpy.run_path('linked.py'); STATE = json.loads(json.dumps(S.packet()))
read = lambda n: (HERE / 'tests' / 'linked' / 'a' / n).read_text()
CARDS = [dict(id='c%d' % k, name=n, file=n, kind='text', label='Text') for k, n in enumerate(('brief.txt', 'costs.csv'))]
sent = []
def app(page, x):
    a = x['action']
    if a not in ('linked', 'linkedSource', 'linkedSave'): return
    sent.append(x)
    if a != 'linked': return
    op = x['op']
    if op == 'start':
        request, ids = L['request_of'](x['data'])
        job = L['begin']([dict(name=c['name'], ext=pathlib.Path(c['name']).suffix, text=read(c['name']), sha256=hashlib.sha256(read(c['name']).encode()).hexdigest()) for c in CARDS if c['id'] in ids], request)
        page.say({'linked': {'busy': 'Reading your files'}}); page.say({'linked': {'busy': None}}); page.say({'staged': []})
        for v in L['finish'](S.db, room, job, {}): page.say(v)
    elif op != 'stop':
        for v in L['handle'](S.db, room, op, x.get('data'), x.get('base'), x.get('id')): page.say(v)
# A page without a window is not told of new widths, so the test tells it
WIDTHS = "window.widths_=[];window.ResizeObserver=class{constructor(f){this.f=f;this.on=new Set;widths_.push(this)}observe(e){this.on.add(e)}unobserve(e){this.on.delete(e)}disconnect(){this.on.clear()}}"
p = Page(app, STATE, first=WIDTHS)
def click(sel): p.js("document.querySelector(%s).click();1" % json.dumps(sel)); p.turn(.15)
def press(k): click('#linked [data-k="%s"]' % k)
def tab(name): press('tab' + name)
def text(sel='#linked'): return p.js("(document.querySelector(%s)?.innerText||'').trim()" % json.dumps(sel))
def put(k, value): p.js("{let i=document.querySelector('#linked [data-k=\"%s\"]');i.focus();i.value=%s;i.dispatchEvent(new Event('input'))}1" % (k, json.dumps(value)))
def project(): return L['view'](S.db, room, S.db.execute('select id from linked').fetchone()[0])
def fid(role): return next(f['id'] for f in project()['fields'] if f['role'] == role)
def art(kind): return next(a for a in project()['artifacts'] if a['kind'] == kind)
def words(kind): return [''.join(r['text'] for r in b['runs']) for b in art(kind)['blocks']]
def ops(): return [x.get('op', x['action']) for x in sent]

check('a chat is asked for its projects', ops() == ['list'], ops())
check('nothing is offered without files', p.js("linkedbar.hidden"))
p.say({'staged': CARDS}); p.turn(.2); check('text files bring Make something', 'Make something' in text('#linkedbar'), text('#linkedbar'))
# ---- the second file is still being read: nothing is made without it
p.say({'staged': CARDS[:1]}); p.js("receive({preparing:[['t1','costs.csv',current]]});1"); p.turn(.1); sent.clear(); click('#linkedmake')
check('while a file is read, nothing is made without it', p.js("linkedmake.disabled&&linkedmake.title.includes('every file')") and not sent, (p.js('linkedmake.title'), sent))
p.js("receive({prepareFailed:'t1',error:'It could not be read.'});1"); p.turn(.1); check('nor when one could not be read', p.js("linkedmake.disabled&&linkedmake.title.includes('Remove or retry')"), p.js('linkedmake.title'))
p.js("preparing[0].error='';1"); p.say({'prepared': 't1', 'staged': CARDS}); p.turn(.1); check('when all are read it can be pressed', not p.js('linkedmake.disabled'), p.js('linkedmake.title'))
p.type('Make an invitation and a budget'); sent.clear(); click('#linkedmake'); p.turn(.4)
first = sent[0]; check('start sends the request and the attached files', first['op'] == 'start' and json.loads(first['data']) == {'request': 'Make an invitation and a budget', 'staged': ['c0', 'c1']}, first)
check('the typed words stay', p.js('q.value') == 'Make an invitation and a budget', p.js('q.value'))
check('the workspace opens', p.js('!linked.hidden') and p.js("document.querySelector('main').inert"))
TABS = "[...linked.querySelectorAll('[role=tab]')].map(b=>b.innerText.trim()).join()"; p.until("linked.querySelectorAll('[role=tab]').length>4", 'the tabs')
check('with five tabs', p.js(TABS) == 'Sources,Invitation,Budget,Slides,History', (p.js(TABS), p.js("[...linked.querySelectorAll('[role=tab]')].map(b=>b.textContent).join()")))
check('the invitation is shown', 'Come hungry. Stay for the stars.' in text() and '$18' in text(), text())
check('the keyboard is in the workspace', p.js('linked.contains(document.activeElement)'))
check('a chat with a project has its button', 'Project' in text('#linkedbar'), text('#linkedbar'))

# ---- evidence
tab('Budget'); check('the budget has its numbers', all(n in text('.lbudget') for n in ('16', '$288', '$202', '$86', '9')), text('.lbudget'))
click('#linked .lchip[data-field="%s"]' % fid('surplus')); proof = text('.lproof')
check('a value shows how it was worked out, down to the source lines', '$86 = $288 - $202' in proof and 'brief.txt, line 3' in proof and 'item,unit,usd' in proof, proof)
press('proofclose'); check('the evidence closes', p.js("!linked.querySelector('.lproof')"))

# ---- review, cancel, apply
tab('Invitation'); put('fact' + fid('count'), '24'); check('the change is counted', 'Review 1 change' in text('.ledit'), text('.ledit'))
tab('Budget'); check('what was typed stays on another tab', p.js("linked.querySelector('[data-k=\"fact%s\"]').value" % fid('count')) == '24')
rev = project()['rev']; press('review'); body = text('.lbody')
check('the review lists before and after for each document', '16 → 24' in body and '$288' in body and '$432' in body and p.js("linked.querySelectorAll('.lbody input[type=checkbox]:checked').length") == 3, body)
check('a preview saves nothing', project()['rev'] == rev)
press('cancel'); check('Cancel changes nothing', project()['rev'] == rev and '$288' in text('.lbudget'))
press('review'); p.js("linked.querySelector('[data-k=takea3]').click();1"); sent.clear(); press('apply')
x = sent[0]; check('Apply sends the changes and the ticked documents', x['op'] == 'apply' and x['base'] == rev and json.loads(x['data']) == {'changes': [{'kind': 'set', 'id': fid('count'), 'value': '24'}], 'accept': ['a1', 'a2']}, x)
check('the new values are shown and marked', '$432' in text('.lbudget') and p.js("!!linked.querySelector('.lchip.changed')"), text('.lbudget'))
check('one summary is announced', 'changed' in p.until('announce.textContent', 'the announcement'), p.js('announce.textContent'))
check('the slides left out say so', art('slides')['outOfDate'] and 'Slides · Out of date' in text('.ltabs'), text('.ltabs'))
tab('Slides'); check('three slides with the old count', p.js("linked.querySelectorAll('.lslide').length") == 3 and '16' in text('.ldeck'), text('.ldeck'))
sent.clear(); press('slides.pptx'); check('an out-of-date export warns first', p.js('modal.open') and 'out of date' in text('#modal') and not sent, (text('#modal'), sent))
p.js("[...modal.querySelectorAll('button')].find(b=>b.innerText.includes('Save anyway')).click();1"); p.turn(.2)
check('then asks to save, at the revision shown', sent == [{'action': 'linkedSave', 'id': project()['project'], 'base': project()['rev'], 'format': 'slides.pptx'}], sent)
sent.clear(); press('refresh'); check('Refresh shows the difference first', ops() == ['preview'] and json.loads(sent[0]['data']) == {'changes': []} and '16' in text('.lbody') and '24' in text('.lbody'), (ops(), text('.lbody')))
press('apply'); check('and accepts', ops() == ['preview', 'refresh'] and not art('slides')['outOfDate'], ops())

# ---- edit a line, pin
tab('Invitation'); line = next(b for b in art('invitation')['blocks'] if b['role'] == 'line')['block']
edit = "{let l=linked.querySelector('[data-k=\"line%s\"]');l.focus();l.append(' Tonight');}1" % line
sent.clear(); p.js(edit); press('pin' + line)
check('an edited line is saved before it is pinned', [json.loads(x['data'])['changes'][0]['kind'] for x in sent] == ['edit_block', 'pin'], sent)
saved = next(b for b in art('invitation')['blocks'] if b['block'] == line)
check('both are kept', saved['pinned'] and words('invitation')[2].endswith('Tonight'), saved)
check('a pinned line is not editable', p.js("linked.querySelector('[data-k=\"line%s\"]').contentEditable" % line) != 'plaintext-only')
press('pin' + line); sent.clear(); p.js(edit)
p.js("document.dispatchEvent(new KeyboardEvent('keydown',{key:'s',metaKey:true,bubbles:true,cancelable:true}));1"); p.turn(.2)
check('Cmd+S saves the line once and keeps the keyboard in it', ops() == ['apply'] and words('invitation')[2].endswith('Tonight Tonight') and p.js("document.activeElement.dataset.k") == 'line' + line, (ops(), words('invitation')))
money = next(b for b in art('invitation')['blocks'] if b['role'] == 'price'); sent.clear()
p.js("{let l=linked.querySelector('[data-k=\"line%s\"]');l.focus();l.append(' per seat');l.dispatchEvent(new FocusEvent('blur'))}1" % money['block']); p.turn(.2)
parts = next(b for b in art('invitation')['blocks'] if b['block'] == money['block'])['parts']; check('leaving a line saves it, and its values stay linked', ops() == ['apply'] and parts[0] == money['parts'][0] and 'per seat' in parts[-1]['t'], parts)

# ---- undo, history, compare, restore
before = project()['rev']; press('undo'); check('Undo', project()['rev'] != before and 'per seat' not in ''.join(words('invitation')))
press('redo'); check('Redo', project()['rev'] == before)
tab('History'); put('checkname', 'Before the party'); press('checkpoint'); check('a checkpoint is listed', 'Before the party' in text('.lbody'), text('.lbody'))
put('fact' + fid('count') if p.js("!!linked.querySelector('.ledit')") else 'checkname', ''); tab('Budget'); put('fact' + fid('price'), '20'); press('review'); press('apply'); tab('History')
p.js("linked.querySelector('[data-k^=compare]').click();1"); p.turn(.2); check('Compare shows then and now', '$18' in text('.lbody') and '$20' in text('.lbody'), text('.lbody'))
press('done'); p.js("linked.querySelector('[data-k^=restore]').click();1"); p.turn(.2); check('Restore brings it back', next(f for f in project()['fields'] if f['role'] == 'price')['value'] == '18.00')

# ---- what if
tab('Budget'); put('fact' + fid('price'), '15'); press('whatif'); p.js("[...modal.querySelectorAll('button')].find(b=>b.innerText.includes('Save')).click();1"); p.turn(.3)
v = project(); check('What if makes a branch with the typed values', len(v['branches']) == 2 and next(f for f in v['fields'] if f['role'] == 'price')['value'] == '15.00' and '$15' in text('.lbudget'), (v['branches'], text('.lbudget')))
p.js("{let s=linked.querySelector('[data-k=branch]');s.value=s.options[0].value;s.onchange()}1"); p.turn(.2); check('the main branch keeps its price', '$18' in text('.lbudget'), text('.lbudget'))
tab('History'); p.js("linked.querySelector('[data-k^=branch]:not(select)').click();1"); p.turn(.2); check('branches can be compared', '$15' in text('.lbody') and '$18' in text('.lbody'), text('.lbody'))
press('done')

# ---- sources, conflict, escape, delete
tab('Sources'); check('both sources are shown', 'brief.txt' in text('.lbody') and 'costs.csv' in text('.lbody') and '16 guests at $18 each' in text('.lbody'))
sent.clear(); press('replaces2'); check('Replace names the source, never a path', sent == [{'action': 'linkedSource', 'id': project()['project'], 'base': project()['rev'], 'key': 's2'}], sent)
press('removes2'); p.js("[...modal.querySelectorAll('button')].find(b=>b.innerText.includes('Remove')).click();1"); p.turn(.2); check('a removed source is said to be removed', 'Removed source' in text('.lbody') and project()['sources'][1]['removed'])
tab('Budget'); check('its values are marked', 'Its source was removed.' in text('.ledit'), text('.ledit'))
L['handle'](S.db, room, 'undo', None, project()['rev'], project()['project']); sent.clear(); put('fact' + fid('count'), '30'); press('review')
check('a change for an older revision is refused and the project is shown as it is', 'changed since' in p.js('notice.innerText') and "Its source was removed." not in text('.ledit'), (p.js('notice.innerText'), text('.ledit')))
p.js("document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true,cancelable:true}));1"); p.turn(.1)
check('Escape closes the workspace and frees the page', p.js('linked.hidden') and not p.js("document.querySelector('main').inert"))
click('#linkedopen'); p.turn(.2); check('the Project button opens it again', p.js('!linked.hidden'))
p.say({'linked': {'busy': 'Writing the wording'}}); p.turn(.1); sent.clear(); click('#linkedbar button'); check('busy has Stop', ops() == ['stop'], (ops(), text('#linkedbar')))
p.say({'linked': {'busy': None}})
tab('History'); press('delete'); p.js("[...modal.querySelectorAll('button')].find(b=>b.innerText.includes('Delete')).click();1"); p.turn(.3)
check('Delete project', p.js('linked.hidden') and not S.db.execute('select 1 from linked').fetchone() and p.js("!document.querySelector('#linkedopen')"))

# ---- a brief that does not fit: the form
job = L['begin']([dict(name='b.txt', ext='.txt', text='Pottery Morning\n12 March 2027\nDate: 13 March 2027\n30 attendees\n', sha256='')], '')
for v in L['finish'](S.db, room, job, {}): p.say(v)
p.turn(.3); form = text('.lform'); check('what is missing or contradicts is asked', 'things to check' in form and 'Ticket price' in form and '13 March 2027' in form, form)
check('saving is off with the reason', p.js("linked.querySelector('[data-k=\"invitation.docx\"]').disabled") and 'Needs' in text('.lsave'), text('.lsave'))
v = project(); price = fid('price'); date = fid('date')
p.js("linked.querySelector('[data-k=\"choice%s-0\"]').click();1" % date); put('value' + price, '500')
for n, (label, how, amount) in enumerate((('Clay', 'per_head', '450'), ('Room', 'once', '6000'))):
    put('label%d' % n, label); put('amount%d' % n, amount); p.js("{let s=linked.querySelector('[data-k=how%d]');s.value='%s';s.onchange()}1" % (n, how))
press('answers'); v = project()
check('the answers are saved', next(f for f in v['fields'] if f['role'] == 'price')['value'] == '500.00' and not v['form'] and not v['needsCosts'], v['form'])
check('and saving is on', not p.js("linked.querySelector('[data-k=\"invitation.docx\"]').disabled"), v['exports'])

p.say({'linked': {'error': {'kind': 'refused', 'message': 'This request is not known.'}}}); p.turn(.1); check('a refusal is said', 'not known' in p.js('notice.innerText'))

# ---- refusals, and where the keyboard is ----
shown = lambda: p.js("{let n=notice.getBoundingClientRect(),e=document.elementFromPoint(n.x+n.width/2,n.y+n.height/2);notice.contains(e)}")
check('a message is in front of the workspace', shown())
for v in L['finish'](S.db, room, L['begin']([dict(name=n, ext=pathlib.Path(n).suffix, text=read(n), sha256='') for n in ('brief.txt', 'costs.csv')], ''), {}): p.say(v)
p.turn(.3)
def project(): return L['view'](S.db, room, S.db.execute('select max(id) from linked').fetchone()[0])   # the newest one is on the screen
tab('Budget'); count = fid('count')
check('the paper of a document is light in any theme', p.js("{let s=document.createElement('div');s.className='lpage';linked.append(s);let c=getComputedStyle(s),o=c.backgroundColor+c.color;s.remove();o}") == 'rgb(255, 255, 255)rgb(34, 34, 34)')
put('fact' + count, 'abc'); press('review'); p.turn(.2)
check('a refused value stays typed', p.js("linked.querySelector('[data-k=\"fact%s\"]').value" % count) == 'abc' and 'not a number' in p.js('notice.innerText') and shown())
put('fact' + count, '24'); press('review')
check('the keyboard goes to the review', p.js('document.activeElement.dataset.k') == 'reviewhead', p.js('document.activeElement.outerHTML'))
check('the review shows amounts as money', 'Ticket revenue: $288 → $432' in text('.lbody'), text('.lbody'))
v = project(); L['handle'](S.db, room, 'apply', json.dumps(dict(changes=[dict(kind='set', id=fid('price'), value='19')], accept=[])), v['rev'], v['project'])
press('apply'); check('typed values stay when Apply is refused', p.js("linked.querySelector('[data-k=\"fact%s\"]').value" % count) == '24', text('.ledit'))
press('discard')
chip_ = p.js("linked.querySelector('.lbudget .lchip').dataset.k"); p.js("{let b=linked.querySelector('.lbudget .lchip');b.focus();b.click()}1"); p.turn(.2)
check('the keyboard goes to the evidence', p.js('document.activeElement.dataset.k') == 'proofclose')
press('proofclose'); check('and back to the value', p.js('document.activeElement.dataset.k') == chip_, (chip_, p.js('document.activeElement.dataset.k')))
press('values'); p.js("{let i=linked.querySelector('[data-k=\"fact%s\"]');i.focus();i.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true,cancelable:true}))}1" % count); p.turn(.1)
check('Escape in a field leaves the field, not the project', p.js('!linked.hidden && document.activeElement.getAttribute("role")') == 'tab')
p.js("[...notice.querySelectorAll('button')].forEach(b=>b.click());1")
press('whatif'); p.js("modal.querySelector('input').value='';[...modal.querySelectorAll('button')].find(b=>b.innerText.includes('Save')).click();1"); p.turn(.2)
check('an empty branch name is said', 'name' in p.js('notice.innerText'), (p.js('notice.innerText'), p.js('modal.open'), p.js('modal.innerText')))
tab('Invitation'); line = next(b for b in art('invitation')['blocks'] if b['role'] == 'line')['block']
p.js("{let l=linked.querySelector('[data-k=\"line%s\"]');l.focus();l.textContent='x'.repeat(2100);l.dispatchEvent(new FocusEvent('blur'))}1" % line); p.turn(.3)
check('a refused line stays as typed, and says so', p.js("linked.querySelector('[data-k=\"line%s\"]').textContent.length" % line) == 2100 and 'not saved' in text('.lbody'), (ops(), p.js('notice.innerText'), text('.lbody')[:300]))
p.js("{let l=linked.querySelector('[data-k=\"line%s\"]');l.focus();l.textContent='Come along';l.dispatchEvent(new FocusEvent('blur'))}1" % line); p.turn(.3)
check('and saves once it can', 'Come along' in words('invitation') and 'not saved' not in text('.lbody'))
tab('History'); put('checkname', 'Now'); press('checkpoint'); check('a checkpoint is confirmed', 'Checkpoint saved' in p.js('notice.innerText'))
job = L['begin']([dict(name='c.csv', ext='.csv', text='item,basis,usd\nA,guest,5\nTables,once,-4\n', sha256=''), dict(name='b.txt', ext='.txt', text='Fair\n10 guests at $30 each\n', sha256='')], '')
for v in L['finish'](S.db, room, job, {}): p.say(v)
p.turn(.3); p.js("linked.querySelector('.lform [data-k^=drop]').click();1"); press('answers'); p.turn(.2)
check('a line without a usable amount can be left out', [f['label'] for f in project()['fields'] if f['role'] == 'cost'] == ['A'], (project()['form'], text('.lform'), p.js('notice.innerText')))

# ---- the page beside its tools, and what is typed ----
def show(brief, costs):
    for v in L['finish'](S.db, room, L['begin']([dict(name='brief.txt', ext='.txt', text=brief, sha256=''), dict(name='costs.csv', ext='.csv', text=costs, sha256='')], ''), {}): p.say(v)
    p.turn(.3)
def swap(costs):
    v = project()
    for x in L['replace_source'](S.db, room, v['project'], v['rev'], 's2', dict(name='new.csv', ext='.csv', text=costs, sha256='')): p.say(x)
    p.turn(.3)
def value(role, label=None): return next(f['value'] for f in project()['fields'] if f['role'] == role and label in (None, f['label']))
def cost(label): return next(f['id'] for f in project()['fields'] if f['label'] == label)
def key(k, **more): p.js("document.activeElement.dispatchEvent(new KeyboardEvent('keydown',Object.assign({key:%s,bubbles:true,cancelable:true},%s)));1" % (json.dumps(k), json.dumps(more))); p.turn(.2)
def caret(): return p.js("{let l=document.activeElement,s=getSelection(),r=document.createRange();r.setStart(l,0);r.setEnd(s.anchorNode,s.anchorOffset);r.toString().length}")
def say(): return p.js('notice.innerText')
def hush(): p.js("[...notice.querySelectorAll('button')].forEach(b=>b.click());1")
def dialog(words): p.js("[...modal.querySelectorAll('button')].find(b=>b.innerText.trim()===%s).click();1" % json.dumps(words)); p.turn(.3)
def end(line, more): p.js("{let l=linked.querySelector('[data-k=\"line%s\"]');l.focus();let s=getSelection();s.selectAllChildren(l);s.collapseToEnd();document.execCommand('insertText',false,%s)}1" % (line, json.dumps(more)))
def block(kind, start): return next(b['block'] for b in art(kind)['blocks'] if ''.join(r['text'] for r in b['runs']).startswith(start))
H = 'item,basis,amount\n'; WHO = 'Harvest Supper\nSaturday at 7 PM\n40 guests at $45 each\nBring a warm coat, the roof is windy.\n'
p.view.setFrameSize_((1280, 820)); p.turn(.3); show(WHO, H + 'Wine,per person,$10\nVenue,once,$300\n')
seen = p.js("{let b=linked.querySelector('.lbody').getBoundingClientRect(),r=linked.querySelector('.lpage').getBoundingClientRect();Math.max(0,Math.min(b.bottom,r.bottom)-Math.max(b.top,r.top))/r.height}")
check('most of the invitation is seen at once', seen > .85, seen)
check('the values are folded, and unfold', p.js("linked.querySelector('[data-k=values]').getAttribute('aria-expanded')") == 'false' and p.js("!linked.querySelector('.ledit [data-k^=fact]').offsetParent")); press('values')
check('beside the page, in two groups', p.js("[...linked.querySelectorAll('.lmid>.ledit [role=group]')].map(g=>g.getAttribute('aria-label')).join()") == 'Event,Costs'); check('Review is there only when something has changed', p.js("linked.querySelector('[data-k=review]').hidden"))

# a click at the end of a line is never on a button
over = "(()=>{let bad=[];for(let l of linked.querySelectorAll('.lrow')){let line=l.querySelector('.lline'),r=document.createRange();r.selectNodeContents(line);let a=[...r.getClientRects()];for(let b of l.querySelectorAll('.lpin')){let q=b.getBoundingClientRect();if(a.some(t=>t.right>q.left&&t.left<q.right&&t.bottom>q.top&&t.top<q.bottom))bad.push(line.textContent)}}return bad.join('|')})()"
for name in ('left', 'center', 'right'): press('align' + name); check('the buttons of a line are beside its words, %s' % name, p.js(over) == '', p.js(over))
press('align' + 'center')

# typing goes on where it was
guests = block('invitation', 'A table'); end(guests, '. Four courses'); key('Enter'); n = caret(); p.js("document.execCommand('insertText',false,', wine');1"); key('s', metaKey=True)
check('Enter and Cmd+S leave the caret where it is', n == len('A table for 40 guests. Four courses') and caret() == n + 6 and 'A table for 40 guests. Four courses, wine' in words('invitation'), (n, caret(), words('invitation')))
sent.clear(); end(guests, ' Tonight'); press('invitation.docx'); check('Save after typing waits for the line', [x['action'] for x in sent] == ['linked', 'linkedSave'] and sent[-1]['base'] == project()['rev'], sent)

# the title is typed in its line, and is one value
top = block('invitation', 'Harvest'); end(top, ' 2027'); p.js("document.activeElement.dispatchEvent(new FocusEvent('blur'));1"); p.turn(.3)
check('the title typed in its line reaches the project', value('title') == 'Harvest Supper 2027' and p.js("linked.querySelector('header strong').innerText.trim()") == 'Harvest Supper 2027' and 'Slides · Out of date' in text('.ltabs'), (value('title'), text('.ltabs')))
put('fact' + fid('title'), 'Autumn Supper'); press('review'); check('a title typed in the values is reviewed for both', text('.lbody').count('Autumn Supper') >= 3, text('.lbody')); press('apply')
check('and shown in both', words('invitation')[0] == words('slides')[0] == 'Autumn Supper')

# a line that is refused, added, removed
price = block('invitation', '$45'); p.js("{let l=linked.querySelector('[data-k=\"line%s\"]');l.focus();l.textContent='';l.dispatchEvent(new FocusEvent('blur'))}1" % price); p.turn(.3); sent.clear(); hush(); press('invitation.docx')
check('a file is not saved behind an unsaved line', not sent and 'not saved' in say(), (sent, say())); press('putback' + price); check('Put back shows the line again', '$45 each' in text('.lpage') and 'not saved' not in text('.lbody'))
check('unused lines of the brief are offered', 'Bring a warm coat' in text('.lunread')); press('unread0'); check('and added', 'Bring a warm coat, the roof is windy.' in words('invitation') and not text('.lunread'), words('invitation'))
put('newline', 'Doors at six'); press('addline'); check('a line is added', 'Doors at six' in words('invitation') and p.js("linked.querySelector('[data-k=newline]').value") == ''); press('cut' + block('invitation', 'Doors')); check('and removed', 'Doors at six' not in words('invitation'))

# Undo takes what is only typed first
rev = project()['rev']; hush(); put('fact' + fid('count'), '60'); press('undo'); check('Undo clears typed values first', project()['rev'] == rev and p.js("linked.querySelector('[data-k=\"fact%s\"]').value" % fid('count')) == '40' and 'cleared' in say(), say())
p.js("[...notice.querySelectorAll('button')].find(b=>b.innerText.includes('Bring back')).click();1"); p.turn(.2); check('and brings them back', p.js("linked.querySelector('[data-k=\"fact%s\"]').value" % fid('count')) == '60'); press('discard'); hush()

# costs: added, paid another way, changed twice in the file, removed
press('tabBudget'); put('costname', 'Band'); put('costamount', '100'); p.js("{let s=linked.querySelector('[data-k=costhow]');s.value='once';s.onchange()}1"); press('addcost'); check('a cost is reviewed first', 'Band' in text('.lbody') and value('total') == '700.00', text('.lbody')); press('apply'); check('then added', value('total') == '800.00')
p.js("{let s=linked.querySelector('[data-k=\"basis_%s\"]');s.value='per_head';s.onchange()}1" % cost('Band')); press('review'); check('how it is paid is changed in the values', '$100 once' in text('.lbody') and '$100 per person' in text('.lbody'), text('.lbody')); press('cancel'); press('discard')
press('cutcost' + cost('Band')); press('apply'); check('a cost is removed', value('total') == '700.00')
swap(H + 'Wine,per person,$12\nVenue,once,$300\n'); check('the file as it reads now is quoted', 'Wine,per person,$12' in text('.ledit') and 'Use $12' in text('.ledit'), text('.ledit')); sent.clear(); press('offer' + cost('Wine'))
check('the offer is taken from the file', json.loads(sent[0]['data'])['changes'] == [dict(kind='take', id=cost('Wine'))], sent); press('apply'); swap(H + 'Wine,per person,$20\nVenue,per person,$9\n')
check('a second replacement is offered, with how it is paid', 'Use $20' in text('.ledit') and 'Use $9, paid per person' in text('.ledit'), text('.ledit')); put('fact' + cost('Wine'), '15'); press('review'); press('apply')
click('#linked .lchip[data-field="%s"]' % cost('Wine')); check('evidence never says that the new file held the old amount', 'An earlier version of this file' in text('.lproof') and 'costs.csv said' not in text('.lproof') and 'new.csv said' not in text('.lproof'), text('.lproof'))
press('change' + cost('Wine')); check('Change leads to its field', p.js('document.activeElement.dataset.k') == 'fact' + cost('Wine'), p.js('document.activeElement.dataset.k'))

# the rest of a double click
def twice(k, gap=.09):
    at = p.js("{let b=linked.querySelector('[data-k=\"%s\"]').getBoundingClientRect();[b.x+b.width/2,b.y+b.height/2].join()}" % k)
    for n in (1, 2):
        got = p.js("{let [x,y]=[%s],e=document.elementFromPoint(x,y),o={clientX:x,clientY:y,bubbles:true,cancelable:true,detail:%d,button:0};let ok=e.dispatchEvent(new MouseEvent('mousedown',o));if(ok&&e.closest('.lline'))e.closest('.lline').focus();e.dispatchEvent(new MouseEvent('click',o));String(e.closest('button')?.dataset.k||e.tagName)}" % (at, n)); p.turn(gap)
    return got
press('tabInvitation'); put('fact' + fid('count'), '45'); press('review'); p.js("linked.querySelector('.lbody').scrollTop=0;1"); before = words('invitation')[0]; got = twice('apply'); p.turn(.2)
check('a double click on Apply ends on the tab, not in a line', p.js("document.activeElement.getAttribute('role')") == 'tab' and value('count') == '45' and words('invitation')[0] == before, (got, p.js('document.activeElement.outerHTML')[:200]))
put('fact' + fid('count'), '46'); press('review'); at = p.js("{let b=linked.querySelector('[data-k=apply]').getBoundingClientRect();[b.x+5,b.y+5].join()}")
p.js("{let [x,y]=[%s],e=document.elementFromPoint(x,y);e.dispatchEvent(new MouseEvent('click',{clientX:x,clientY:y,bubbles:true,cancelable:true,detail:1}))}1" % at); p.turn(.1)
check('its second press is taken from a line that came under the pointer', p.js("{let [x,y]=[%s],l=linked.querySelector('.lline');!l.dispatchEvent(new MouseEvent('mousedown',{clientX:x,clientY:y,bubbles:true,cancelable:true,detail:2}))}" % at)); p.turn(.7)
check('and a later one is not', p.js("{let [x,y]=[%s],l=linked.querySelector('.lline');l.dispatchEvent(new MouseEvent('mousedown',{clientX:x,clientY:y,bubbles:true,cancelable:true,detail:1}))}" % at))
p.turn(.7); wide = p.js("document.body.classList.contains('art')"); twice('close'); check('a double click on Close opens nothing behind it', p.js('linked.hidden') and p.js("document.body.classList.contains('art')") == wide); click('#linkedopen'); p.js("[...document.querySelectorAll('#menu button')].at(0)?.click();1"); p.turn(.4)
check('the project is open again', p.js('!linked.hidden') and 'Autumn' in text('header') or 'Autumn' in text('#linked header'), text('#linked header'))

# where one was reading
p.view.setFrameSize_((1100, 600)); p.turn(.3); press('tabInvitation'); body = "linked.querySelector('.lbody')"; p.js(body + ".scrollTop=230;1"); at = p.js(body + '.scrollTop'); put('fact' + fid('count'), '44'); press('review'); press('cancel'); there = p.js(body + '.scrollTop')
check('Cancel leads back to the same place', at > 100 and abs(there - at) < 3, (at, there)); press('review'); press('apply'); p.turn(.2)
check('after Apply the changed number is in view', p.js("{let b=linked.querySelector('.lbody').getBoundingClientRect();[...linked.querySelectorAll('.lbody .lchip.changed')].some(c=>{let r=c.getBoundingClientRect();return r.top>=b.top&&r.bottom<=b.bottom})}"), p.js(body + '.scrollTop'))

# branches
hush(); press('tabHistory'); first = project()['branch']; press('whatif'); check('the dialog explains and can be cancelled', 'copy of the plan' in text('#modal') and 'Cancel' in text('#modal')); p.js("modal.querySelector('input').value='Dearer';1"); dialog('Save')
press('tabBudget'); put('fact' + fid('price'), '60'); press('review'); press('apply'); other = project()['branch']; p.js("{let s=linked.querySelector('[data-k=branch]');s.value=%s;s.onchange()}1" % first); p.turn(.3); press('tabHistory')
press('rename%s' % other); p.js("modal.querySelector('input').value='Sixty';1"); dialog('Save'); check('a branch is renamed', 'Sixty' in text('.lbody'), text('.lbody')); press('adopt%s' % other); check('and taken over', value('price') == '60.00' and project()['branch'] == first)
press('dropbranch%s' % other); dialog('Delete'); check('and deleted', len(project()['branches']) == 1 and 'Sixty' not in text('.lbody'), text('.lbody')); press('undo'); check('Undo takes the taken-over plan back', value('price') == '45.00')

# language, place and time, right to left, a loss
press('tabSlides'); p.js("{let s=linked.querySelector('[data-k=language]');s.value='ne';s.onchange()}1"); p.turn(.3); check('another language is reviewed first', 'जम्मा खर्च' in text('.lbody')); press('apply'); press('tabBudget'); check('the budget is in Nepali', 'बजेट' in text('.lsheet') and 'जम्मा खर्च' in text('.lsheet') and 'Total' not in text('.lsheet') and 'once' not in text('.lsheet'), text('.lsheet'))
show('Supper\nSaturday\n40 guests at $5 each\n', H + 'Wine,per person,$10\n'); press('tabInvitation'); check('what is missing but not needed is mentioned', 'at what time' in text('.lhints') and not text('.lform'), text('.lhints')); press('hint' + fid('place')); check('and leads to its field', p.js('document.activeElement.dataset.k') == 'fact' + fid('place'))
press('tabSlides'); check('a loss is a loss without two signs', 'shortfall: $200' in text('.ldeck').replace('\n', ' ') and 'surplus: $200' not in p.js("linked.querySelector('.ldeck').textContent"), text('.ldeck'))
show('साँझको मेला\nशनिबार, १६ असोज २०८४, बिहान ११ बजे\n४५ जना पाहुना, प्रति व्यक्ति रू ६५०\n', 'विवरण,एकाइ,रकम\nखाना,प्रति व्यक्ति,रु. ४५०\n'); day = p.js("linked.querySelector('.lpage .lart path').getAttribute('fill')"); show('साँझको मेला\nशनिबार, १६ असोज २०८४, साँझ ६ बजे\n४५ जना पाहुना, प्रति व्यक्ति रू ६५०\n', 'विवरण,एकाइ,रकम\nखाना,प्रति व्यक्ति,रु. ४५०\n')
check('the hour decides the picture, not the title', day != p.js("linked.querySelector('.lpage .lart path').getAttribute('fill')"), day)
show('ערב ירח מלא!\nSaturday at 7 PM\n40 guests at $45 each\n', H + 'Wine,per person,$10\n'); check('a line is laid out in its own direction', p.js("[...linked.querySelectorAll('.lpage .lline')].map(l=>l.dir).join()") == 'rtl,,,', p.js("[...linked.querySelectorAll('.lpage .lline')].map(l=>l.dir).join()"))

# the budget in 3D, and back
press('tabBudget'); p.js("linked.querySelector('.lbody').scrollTop=60;1"); at = p.js("linked.querySelector('.lbody').scrollTop"); press('in3d'); p.until('!scene.hidden&&linked.hidden', 'the 3D workspace', 20); p.turn(.5); p.until("!!scene.querySelector('[data-k=close]')", 'its close button', 20); p.js("scene.querySelector('[data-k=close]').click();1"); p.turn(.4); p.js("[...scene.querySelectorAll('button')].find(b=>b.innerText.includes('Close without saving'))?.click();1"); p.until('scene.hidden&&!linked.hidden', 'the project again')
check('closing the 3D view leads back to the budget', p.js("linked.querySelector('.lbody').dataset.tab") == 'Budget' and p.js("document.activeElement.dataset.k") == 'in3d', p.js('document.activeElement.outerHTML')[:200])

# a small window: what lies below cannot be reached, and evidence does not cover the value
p.view.setFrameSize_((720, 430)); p.turn(.4); check('the chat behind stays out of reach when the window changes', p.js("document.querySelector('main').inert&&side.inert")); p.js("document.activeElement.blur();document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'n',metaKey:true,bubbles:true}));1"); p.turn(.2); check('and so do its keys', not any(x['action'] == 'new' for x in p.heard) and p.js('!linked.hidden'))
press('tabBudget'); p.js("linked.querySelector('.lbudget .lchip[data-field=\"%s\"]').click();1" % fid('surplus')); p.turn(.4)
check('the value stays in view beside its evidence', p.js("{let c=linked.querySelector('.lbudget .lchip[data-field=\"%s\"]'),r=c.getBoundingClientRect();c.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))&&!!linked.querySelector('.lproof')}" % fid('surplus'))); press('proofclose')
check('look and saving are in one row', p.js("!!linked.querySelector('[data-k=looks]')&&!linked.querySelector('.lstyle')")); press('looks'); check('the look unfolds', p.js("!!linked.querySelector('.lstyle')")); press('looks')
def look(k):   # the looks are folded away until they are asked for
    if not p.js("!!document.querySelector('#linked [data-k=%s]')" % k): press('looks')
    press(k)
# ---- the pages at every size of the window's text, what is missing on them, and where the keyboard is
job = L['begin']([dict(name=n, ext=pathlib.Path(n).suffix, text=read(n), sha256='') for n in ('brief.txt', 'costs.csv')], 'Make an invitation, a budget and slides')
for v in L['finish'](S.db, room, job, {}): p.say(v)
p.turn(.4); SIZES = """JSON.stringify([...linked.querySelectorAll('.llook')].map(s=>{let slide=s.classList.contains('lslide'),unit=s.clientWidth/(slide?960:595),style=getComputedStyle(s),title=s.querySelector('.lline.title,.lline.heading'),body=s.querySelector('.lwords .lline'),size=e=>parseFloat(getComputedStyle(e).fontSize),box=e=>e.getBoundingClientRect()
return{title:size(title)/(unit*style.getPropertyValue('--title')),body:body?size(body)/(unit*style.getPropertyValue('--body')):1,clear:!body||box(title).bottom<=box(body).top+1}}))"""
def fits(): return [s for s in json.loads(p.js(SIZES)) if abs(s['title'] - 1) > .01 or abs(s['body'] - 1) > .01 or not s['clear']]
p.view.setFrameSize_((1100, 900)); p.turn(.3); bad = {}
for face in ('serif', 'sans'):
    tab('Invitation'); look('look' + face)
    for zoom in (1, 1.25, 1.5, 2):
        p.view.setPageZoom_(zoom); p.turn(.3)
        for name in ('Invitation', 'Slides'):
            tab(name); assert p.js("linked.querySelectorAll('.llook').length") == (1 if name == 'Invitation' else 3)
            if wrongs := fits(): bad[face, zoom, name] = wrongs
check('titles and lines have the size of the file, and do not overlap, also at 125, 150 and 200 %', not bad, bad)
p.view.setPageZoom_(1); p.turn(.3); p.turn(.5)
wide, point = json.loads(p.js("(s=>{s.style.width='400px';for(let w of widths_)if(w.on.has(s))w.f([{target:s}],w);return JSON.stringify([s.clientWidth/960,parseFloat(s.style.getPropertyValue('--pt'))])})(linked.querySelector('.lslide'))"))   # in one step: the page draws itself again after a new size
check('a page that changes its width is measured again', .3 < wide < .5 and abs(point - wide) < .001, (wide, point))

job = L['begin']([dict(name='brief.txt', ext='.txt', text='Moonrise Supper\nDate: not decided yet\nCome hungry. Stay for the stars.\n', sha256='')], 'Make an invitation, a budget and slides')
for v in L['finish'](S.db, room, job, {}): p.say(v)
p.turn(.4); p.js("prefs.motion='Reduced';applyPrefs();1")
FAINT = """JSON.stringify((()=>{const c=document.createElement('canvas').getContext('2d',{willReadFrequently:true}),px=v=>{c.clearRect(0,0,1,1);c.fillStyle=v;c.fillRect(0,0,1,1);let d=c.getImageData(0,0,1,1).data;return[d[0],d[1],d[2],d[3]/255]},over=(a,b)=>[0,1,2].map(i=>a[i]*a[3]+b[i]*(1-a[3])).concat(1)
const lum=a=>{let f=v=>(v/=255)<=.04045?v/12.92:((v+.055)/1.055)**2.4;return .2126*f(a[0])+.7152*f(a[1])+.0722*f(a[2])},ratio=(a,b)=>{let x=lum(a),y=lum(b);return(Math.max(x,y)+.05)/(Math.min(x,y)+.05)},back=e=>{let l=[],r=[255,255,255,1];for(;e;e=e.parentElement)l.unshift(getComputedStyle(e).backgroundColor);for(let v of l)r=over(px(v),r);return r},out=[]
for(let e of linked.querySelectorAll('.lchip.gap')){let b=back(e),r=ratio(px(getComputedStyle(e).color),b);seenGaps++;if(r<4.5)out.push(['gap',e.innerText,+r.toFixed(2)])}
for(let e of linked.querySelectorAll('.lbody .lchip,.lbody .lline[contenteditable]')){let was=e.style.color;e.style.color='var(--focus)';let r=ratio(px(getComputedStyle(e).color),back(e.parentElement));e.style.color=was;seenRings++;if(r<3)out.push(['ring',e.className,+r.toFixed(2)])}
return out})())"""
p.js('window.seenGaps=window.seenRings=0;1'); faint = {}
for theme in ('DENBOX Light', 'DENBOX Dark', 'Lighthouse Dark', 'Dark', 'Deep Forest', 'Dusk', 'High Contrast'):
    p.js("prefs.theme=%s;applyPrefs();1" % json.dumps(theme))
    for face in ('sans', 'serif'):
        tab('Invitation'); look('look' + face)
        for accent in ('7a3b2e', 'f5b81f', '2e6b4f', '0f5c66', '1f4fd8', '5b2e7a', 'a01830', '222222') if theme.startswith('DENBOX') else ('1f4fd8',):
            tab('Invitation'); look('accent' + accent)
            for name in ('Invitation', 'Budget', 'Slides'):
                tab(name)
                if low := json.loads(p.js(FAINT)): faint[theme, face, accent, name] = low
check('what is missing can be read on every page, in every look and colour', p.js('seenGaps') > 100 and not [x for l in faint.values() for x in l if x[0] == 'gap'], (p.js('seenGaps'), {k: [x for x in l if x[0] == 'gap'] for k, l in list(faint.items())[:12]}))
check('and the ring of the keyboard can be seen there', p.js('seenRings') > 100 and not [x for l in faint.values() for x in l if x[0] == 'ring'], (p.js('seenRings'), {k: [x for x in l if x[0] == 'ring'][:2] for k, l in list(faint.items())[:12]}))
p.js("prefs.motion='';prefs.theme='DENBOX Light';applyPrefs();1"); tab('Budget')

p.view.setFrameSize_((380, 600)); p.turn(.4)
put('fact' + fid('count'), '11')
check('the buttons of the edit bar stay in a small window', p.js("{let r=linked.querySelector('[data-k=review]').getBoundingClientRect();r.top>=0&&r.bottom<=innerHeight+1}"))
if wrong: sys.exit('%d FAILED: %s' % (len(wrong), wrong))
print('PASS the page of linked documents')
