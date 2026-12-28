"""The 3D workspace in the real built page, in WebKit without a window (pagerig.py): open, look around, change a material, undo, save, open again, history,
the pages of a linked project on the paper, a suggestion of a stand-in model, export and import. The messages go to the real scene_store.py and linked.py and a real
Store in a temporary folder, the way studio.py passes them on. No file panel and no model. SCENE_SHOTS=folder keeps pictures of the page."""
import base64, hashlib, json, os, pathlib, runpy, sys, tempfile, time
import AppKit
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []; SHOTS = os.environ.get('SCENE_SHOTS')
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); os.chdir(HERE); room = S.current
C, L = runpy.run_path('scene_store.py'), runpy.run_path('linked.py'); STATE = json.loads(json.dumps(S.packet()))
sent, files, told, reply, choose, late = [], [], [], [''], [None], []
def app(page, x):
    a = x['action']
    if a == 'edited': told.append(x['n'])
    if a == 'pref': S.manage(x)
    if a == 'linked':
        for v in L['handle'](S.db, room, x['op'], x.get('data'), x.get('base'), x.get('id')): page.say(v)
    if a not in ('scene', 'sceneImport', 'sceneSave'): return
    sent.append(x); op, sid = x.get('op'), x.get('id')
    if a == 'sceneSave': files.append(C['export_bytes'](S.db, room, sid, x['format'], x['data'])); return page.say({'scene': {'saved': {'id': sid, 'format': x['format'], 'file': files[-1][0]}}})
    if a == 'sceneImport' and late: late.append(C['imported'](sid, *choose[0])); return   # the file window is still open
    if a == 'sceneImport': return page.say(C['imported'](sid, *choose[0]) if choose[0] else {'scene': {'imported': {'id': sid, 'cancelled': True}}})
    if op == 'stop': return page.say({'scene': {'busy': None}})
    if op == 'ask': assert 'You change a 3D scene' in C['ask_of'](x['data']); page.say({'scene': {'busy': 'Waiting for the model'}}); page.say({'scene': {'busy': None}}); return page.say({'scene': {'reply': reply[0], 'id': sid}})
    for v in C['handle'](S.db, room, op, x.get('data'), x.get('base'), sid): page.say(v)
# Reduce Motion of the Mac cannot be switched here, so what the page asks about it is answered by a stand-in
QUIET = "window.scenequiet={matches:false,tell:[],addEventListener(n,f){this.tell.push(f)},removeEventListener(n,f){this.tell=this.tell.filter(g=>g!==f)}};{let real=matchMedia.bind(window);window.matchMedia=q=>/reduced-motion/.test(q)?scenequiet:real(q)}"
p = Page(app, STATE, size=(1280, 820), first=QUIET)
# A page without a window counts as hidden, and then neither draws nor gets frames. These three stand in for a window; everything else is as in the app.
p.js("""Object.defineProperty(document,'hidden',{get:()=>false});window.requestAnimationFrame=f=>setTimeout(()=>f(performance.now()),16);window.cancelAnimationFrame=clearTimeout
window.IntersectionObserver=class{constructor(f){this.f=f}observe(e){setTimeout(()=>this.f([{target:e,isIntersecting:true,intersectionRatio:1}]))}unobserve(){}disconnect(){}}
window.faults=[];addEventListener('error',e=>faults.push(e.message));addEventListener('unhandledrejection',e=>faults.push(String(e.reason&&e.reason.stack||e.reason)));document.addEventListener('securitypolicyviolation',e=>faults.push('policy: '+e.violatedDirective+' '+e.blockedURI));1""")
def shot(name):
    if not SHOTS: return
    pathlib.Path(SHOTS).mkdir(parents=True, exist_ok=True); p.turn(.6); r = AppKit.NSBitmapImageRep.imageRepWithData_(AppKit.NSData.dataWithBytes_length_(*(lambda b: (b, len(b)))(p.picture())))
    (pathlib.Path(SHOTS) / (name + '.png')).write_bytes(bytes(r.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, None)))
def click(sel): p.js("(e=>{e.focus();e.click()})(document.querySelector(%s));1" % json.dumps(sel)); p.turn(.15)
def press(k): click('#scene [data-k="%s"]' % k)
def named(where, words): p.js("((all,w)=>(all.find(b=>b.innerText.trim()===w)||all.find(b=>b.innerText.trim().startsWith(w))).click())([...document.querySelectorAll(%s)],%s);1" % (json.dumps(where), json.dumps(words))); p.turn(.2)
def text(sel='#scene'): return p.js("(document.querySelector(%s)?.innerText||'').trim()" % json.dumps(sel))   # WebKit of macOS 15 ends some of it with an empty line
def head(): return [dict(zip(('id', 'title', 'head'), r)) for r in S.db.execute('select id,title,head from scenes order by id')]
def state(): return json.loads(S.db.execute('select state from scene_revisions where id=?', (head()[0]['head'],)).fetchone()[0])
def ops(): return [x.get('op', x['action']) for x in sent]
def ready(): p.until("document.querySelector('.sc-root')?.dataset.ready==='1'", 'the first picture of the scene', 30); p.turn(.3)
def look():
    """The middle of the picture of the scene as the page shows it: every eighth point, as red, green, blue."""
    p.turn(.5); r = AppKit.NSBitmapImageRep.imageRepWithData_(p.picture()); w, h, n, row = r.pixelsWide(), r.pixelsHigh(), r.samplesPerPixel(), r.bytesPerRow(); raw = bytes(r.bitmapData()[:row * h]); k = w / 1280
    x0, y0, x1, y1 = (int(v * k) for v in p.js("(r=>[r.left+20,r.top+60,r.right-20,r.bottom-20])(document.querySelector('.sc-stage').getBoundingClientRect())")); return [tuple(raw[y * row + x * n + c] for c in range(3)) for y in range(y0, y1, 8) for x in range(x0, x1, 8)]
def apart(a, b): return sum(max(abs(x - y) for x, y in zip(m, n)) > 14 for m, n in zip(a, b)) / len(a)
def button(k): return p.js("(b=>b?!b.disabled&&b.getAttribute('aria-disabled')!=='true':null)(document.querySelector('#scene [data-k=\"%s\"]'))" % k)
def key(k, **more): p.js("document.activeElement.dispatchEvent(new KeyboardEvent('keydown',%s));1" % json.dumps(dict(key=k, bubbles=True, cancelable=True, **more))); p.turn(.05)
def save(): press('save'); p.until("/Saved/.test(document.querySelector('.sc-title').innerText)", 'the scene to be saved'); p.turn(.1)
def pick(name): named('.sc-tree .sc-row', name)
def color(name): x = state(); return next(x['materials'][o['mat']]['color'] for o in x['objects'].values() if o['name'] == name)

shot('start'); check('a chat asks for its scenes once', ops() == ['list'], ops())
check('nothing of the workspace is loaded at the start', p.js("!document.querySelector('.sc-root')&&!document.getElementById('sceneLook').sheet&&typeof sceneLoaded==='undefined'"))
gl = p.js("(()=>{let c=document.createElement('canvas'),g=c.getContext('webgl2');if(!g)return null;let d=g.getExtension('WEBGL_debug_renderer_info');return [g.getParameter(g.VERSION),d?g.getParameter(d.UNMASKED_RENDERER_WEBGL):'',!!g.getExtension('EXT_color_buffer_float')].join(', ')})()"); print('     WebGL 2 in this WKWebView:', gl or 'none'); check('WebGL 2 is there', gl)

# ---- open, look around
start = time.monotonic(); named('.startmore button', 'Open 3D'); p.until("!!document.querySelector('#scene .fl-ground')", 'the ground of the first picture')
said_ = p.js("(e=>e&&[e.getAttribute('role'),e.innerText||e.textContent,e.getBoundingClientRect().width])(document.querySelector('#scene .fl-said'))"); check('the first opening shows paper and says to screen readers what happens', said_ and said_[0] == 'status' and 'Opening' in said_[1] and said_[2] <= 2, said_)
ready(); p.until("!document.querySelector('#scene .fl-ground,#scene .fl-said,#scene .fl-soon')", 'the picture to take the place of the ground'); print('     opened after %.1f s' % (time.monotonic() - start)); first = look(); shot('open')
check('the lamp is drawn', len(set(first)) > 300, len(set(first))); check('with WebGL, not the simple picture', 'Simple picture' not in text(), text('.sc-hud'))
check('the chat behind it is out of reach', p.js("document.querySelector('main').inert&&scene.contains(document.activeElement)")); check('opening alone saves nothing', head() == [])
for _ in range(6): key('ArrowLeft')
turned = look(); check('the arrow keys turn the view', apart(first, turned) > .05, apart(first, turned))
p.js("""(()=>{let c=document.querySelector('.sc-stage canvas'),r=c.getBoundingClientRect(),go=(t,x,y,b)=>c.dispatchEvent(new PointerEvent(t,{pointerId:1,pointerType:'mouse',isPrimary:true,button:t==='pointermove'?-1:0,buttons:b,clientX:r.left+x,clientY:r.top+y,bubbles:true,cancelable:true}));c.setPointerCapture=()=>{}
go('pointerdown',200,300,1);for(let i=1;i<9;i++)go('pointermove',200+i*20,300+i*4,1);go('pointerup',360,332,0)})();1"""); dragged = look(); check('and so does dragging', apart(turned, dragged) > .05, apart(turned, dragged)); shot('orbit')

press('view'); p.js("document.querySelector('[name=sc-quality][value=high]').click();1"); p.turn(3); traced = look(); shot('traced'); p.js("document.querySelector('[name=sc-quality][value=auto]').click();1"); key('Escape'); p.turn(.2)
check('High quality traces rays in this WebKit', apart(dragged, traced) > .02 and 'not possible' not in text('.sc-hud'), (apart(dragged, traced), text('.sc-hud')))

# ---- change a material, undo, save, open again
was = look(); pick('Shade'); shot('selected'); named('.sc-finish', 'Brushed copper'); copper = look(); shot('copper'); check('the shade is copper', apart(was, copper) > .01, apart(was, copper)); check('the app knows that something is not saved', told and told[-1] == 1, told)
press('undo'); back = look(); check('undo gives the shade back', apart(copper, back) > .01 and not button('undo'), (apart(copper, back), button('undo'))); check('and leaves the view where it was', apart(was, back) < .02, apart(was, back))
press('redo'); p.turn(.2); save(); check('saving makes one scene with the copper shade', len(head()) == 1 and color('Shade')[0] > color('Shade')[2] + .2, (head(), color('Shade'))); check('and the app is told', told[-1] == 0, told); one = look()
desk = lambda: (lambda x: [x['materials'][m]['name'] for o in x['objects'].values() if o['name'] == 'Desk' for m in o['source'].get('mats') or [o['mat']]])(state()); first_desk = desk(); made = json.loads(next(x for x in sent if x.get('op') == 'create')['data']); check('files travel once, beside the scene', len(made['assets']) == len({a['sha256'] for a in made['state']['assets'].values()}) and not any('bytes' in a for a in made['state']['assets'].values()))
pick('Desk'); named('.sc-finish', 'Walnut'); sent.clear(); save(); x = sent[0]; check('the next save names its base and sends only new files', ops() == ['save'] and x['base'] and not set(json.loads(x['data'])['assets']) & set(made['assets']), ops()); shot('walnut'); walnut = desk()
two = look(); press('close'); p.turn(.3); check('it closes', p.js("scene.hidden&&!document.querySelector('main').inert&&!document.querySelector('.sc-root')")); check('the chat has its button', '3D workspace' in text('#scenebar'), text('#scenebar'))
click('#sceneopen'); ready(); again = look(); shot('again'); check('opened again it looks the same, from where it was left', apart(two, again) < .02, apart(two, again)); check('with nothing to save', text('.sc-title').split('\n')[-1] in ('Saved', 'Nothing changed yet'), text('.sc-title'))

# ---- a new scene does not take the place of the one that was saved
def start_new(name): press('add'); named('.sc-menuitem', 'New scene'); p.until("!!document.querySelector('.sc-starts')", 'the list of scenes'); p.js("[...document.querySelectorAll('.sc-start')].find(b=>b.querySelector('b').innerText.trim()===%s).click();1" % json.dumps(name)); p.turn(.3)
def whole_(i): return S.db.execute('select r.state from scenes s join scene_revisions r on r.id=s.head where s.id=?', (i,)).fetchone()[0]
old = head(); kept_ = whole_(old[0]['id']); start_new('Empty scene'); check('a new scene is not the saved one', 'New scene' in text('.sc-title') and button('past') is False, text('.sc-title'))
save(); now_ = head(); check('saving it leaves the earlier scene as it was', len(now_) == len(old) + 1 and now_[0] == old[0] and whole_(old[0]['id']) == kept_, now_)
start_new('Desk lamp'); named('.sc-toast button', 'Undo'); check('undo brings back the scene and its place', 'New scene' in text('.sc-title') and button('past') is True, text('.sc-title'))
p.js("(i=>{i.value='Second';i.dispatchEvent(new Event('change',{bubbles:true}))})(document.querySelector('.sc-right [data-k=namescene]'));1"); p.turn(.2); save(); check('and it is saved where it was', len(head()) == len(now_) and head()[-1]['title'] == 'Second', head())
sent.clear(); press('more'); named('#menu button', 'Delete'); named('#modal button', 'Delete'); p.turn(.4); click('#sceneopen'); ready()

# ---- the pages of a linked project
read = lambda n: (HERE / 'tests' / 'linked' / 'a' / n).read_text(); plain = look()
request, _ = L['request_of'](json.dumps(dict(request='Make an invitation and a budget', staged=['c0'])))
job = L['begin']([dict(name=n, ext=pathlib.Path(n).suffix, text=read(n), sha256=hashlib.sha256(read(n).encode()).hexdigest()) for n in ('brief.txt', 'costs.csv')], request)
press('close')
for v in L['finish'](S.db, room, job, {}): p.say(v)
p.turn(.4); p.js("linked.querySelector('[data-k=close]').click();1"); p.turn(.3); shot('bar'); check('the button stands beside that of the project', p.js("!linkedbar.hidden&&!scenebar.hidden&&Math.abs(linkedbar.getBoundingClientRect().top-scenebar.getBoundingClientRect().top)<8"))
click('#sceneopen'); ready(); p.turn(1); paper = look(); shot('paper'); check('the invitation and the budget lie on the desk', apart(plain, paper) > .004, apart(plain, paper))

# ---- words of a page change in the project, after its review
def fact(role): return next(f['value'] for f in json.loads(S.db.execute('select state from linked_revisions order by id desc limit 1').fetchone()[0])['fields'].values() if f['role'] == role)
def revisions_(): return S.db.execute('select count(*) from linked_revisions').fetchone()[0]
def type_(sel, v): p.js("((i,v)=>{i.focus();i.value=v;i.dispatchEvent(new Event('change',{bubbles:true}))})(document.querySelector(%s),%s);1" % (json.dumps(sel), json.dumps(v))); p.turn(.4)
def shown(): return p.js("!linked.hidden&&document.getElementById('scene').inert")
def line(words): return p.js("(e=>e?e.dataset.k:'')([...document.querySelectorAll('.sc-right [data-k^=page]')].find(e=>e.value&&e.value.includes(%s)))" % json.dumps(words))
def pressl(k): click('#linked [data-k="%s"]' % k)
pick('Invitation'); p.turn(.3); at = line('Moonrise'); check('the lines of the page can be typed in beside the scene', at, text('.sc-right')); n = revisions_(); type_('[data-k=%s]' % at, 'Lantern Supper')
check('new words are shown for review first, over the scene, and nothing is written', shown() and 'Review the changes' in text('#linked') and 'Lantern Supper' in text('#linked') and revisions_() == n, text('#linked')); shot('words')
pressl('cancel'); check('Cancel goes back to the scene and changes nothing', p.js("linked.hidden&&!document.getElementById('scene').inert&&document.querySelector('main').inert") and revisions_() == n and line('Moonrise') == at, text('.sc-right'))
type_('[data-k=%s]' % at, 'Lantern Supper'); pressl('apply'); p.turn(.6); check('Apply changes the document, and the page follows', revisions_() == n + 1 and p.js('linked.hidden') and line('Lantern Supper') == at, text('.sc-right'))
at = line('$18'); type_('[data-k=%s]' % at, 'Come along'); check('a value cannot be typed out of its line', p.js('linked.hidden') and 'comes from the values' in text('#notice') and line('$18') == at and revisions_() == n + 1, text('#notice'))
press('pageopen'); check('the document opens from the scene at its place', shown() and p.js("linked.querySelector('[role=tab][aria-selected=true]').innerText.trim()") == 'Invitation', (p.js("linked.querySelector('[role=tab][aria-selected=true]')?.innerText"), text('#linked'))); pressl('close'); check('and closing it leads back', p.js("linked.hidden&&!!document.querySelector('.sc-root')&&!document.getElementById('scene').inert&&document.getElementById('scene').contains(document.activeElement)"))

# ---- the model proposes words
block = lambda role: next(b['id'] for a in json.loads(S.db.execute('select state from linked_revisions order by id desc limit 1').fetchone()[0])['artifacts'].values() for b in a.get('blocks', []) if b['role'] == role)
def ask_(words, edits): reply[0] = json.dumps(dict(edits=edits)); click('#sc-tab-ask'); p.js("(t=>{t.value=%s;t.dispatchEvent(new Event('input',{bubbles:true}))})(document.querySelector('textarea[data-k=ask]'));1" % json.dumps(words)); press('askgo'); p.turn(.8)
n = revisions_(); sent.clear(); ask_('Make the price 20 and invite friends', [dict(op='words', artifact='invitation', block=block('price'), text='$20 each'), dict(op='words', artifact='invitation', block='b999', text='Nowhere')])
asked = json.loads(next(x for x in sent if x.get('op') == 'ask')['data'])['prompt']; check('the model is told the words of the pages', json.dumps(block('price')) in asked and 'Lantern Supper' in asked and '"words"' in asked)
check('words for a line that is not there are refused', '$20 each' in text('.sc-right') and 'There is no line' in text('.sc-right'), text('.sc-right')); shot('askwords'); press('askwords'); p.turn(.3)
check('the others go to the review of the project, with all that follows from them', shown() and '$20' in text('#linked') and '$320' in text('#linked') and revisions_() == n, text('#linked')); pressl('apply'); p.turn(.6); check('and are kept when they are accepted', fact('price') == '20.00' or fact('price') == '20', fact('price')); check('then the proposal is done', '$20 each' not in text('.sc-right'), text('.sc-right')); click('#sc-tab-props')

# ---- a name in the picture
pick('Shade'); click('.sc-right [data-k=label]'); p.turn(.3); shot('named'); check('the name stands in the picture', p.js("[...document.querySelectorAll('.sc-over .sc-named text')].map(e=>e.textContent).join()") == 'Shade'); press('undo'); p.turn(.2); check('until it is taken back', p.js("document.querySelectorAll('.sc-over .sc-named').length") == 0)

# ---- how fine the picture is, is remembered
press('view'); p.js("document.querySelector('[name=sc-quality][value=light]').click();1"); key('Escape'); p.turn(.2); check('the quality is told to the app', S.prefs.get('scene.quality') == 'light', S.prefs); save(); press('close'); click('#sceneopen'); ready(); press('view'); check('and is there again', p.js("document.querySelector('[name=sc-quality]:checked').value") == 'light'); p.js("document.querySelector('[name=sc-quality][value=auto]').click();1"); key('Escape'); p.turn(.2)

# ---- the budget in 3D
def last(): return json.loads(S.db.execute('select state from scene_revisions order by id desc limit 1').fetchone()[0])
have = len(head()); kept_ = whole_(head()[0]['id']); press('add'); named('.sc-menuitem', 'New scene'); p.until("!!document.querySelector('.sc-starts')", 'the list of scenes'); check('the list of new scenes begins with the budget of the project', p.js("document.querySelector('.sc-start b').innerText.trim()") == 'Your budget', text('.sc-starts')[:200])
p.turn(1); shot('starts'); p.js("document.querySelector('.sc-start').click();1"); p.turn(.8); shot('budget3d'); save(); names = {f['label'] for f in json.loads(S.db.execute('select state from linked_revisions order by id desc limit 1').fetchone()[0])['fields'].values() if f['role'] == 'cost'}
check('it has a part for each cost', all(any(n in o['name'] for o in last()['objects'].values()) for n in names), (names, [o['name'] for o in last()['objects'].values()])); sheet = json.loads(S.db.execute('select state from linked_revisions order by id desc limit 1').fetchone()[0]); accent = next(x['style']['accent'] for x in sheet['artifacts'].values() if x['kind'] == 'invitation'); check('in the colour of the documents', [[round(c * 255) for c in m['color']] for m in last()['materials'].values() if m['name'] == 'Cost'] == [[int(accent[i:i + 2], 16) for i in (1, 3, 5)]], (accent, last()['materials'])); check('and says what it is', text('.sc-title').split('\n')[0].endswith(' · Budget'), text('.sc-title')); check('and becomes a scene of its own', len(head()) == have + 1 and whole_(head()[0]['id']) == kept_ and S.db.execute('select project from scenes order by id desc limit 1').fetchone()[0], head()); press('close')
english = S.db.execute('select id,state from linked_revisions order by id desc limit 1').fetchone(); ne_ = json.loads(english[1]); ne_['language'] = 'ne'; [x.update(language='ne') for x in ne_['artifacts'].values()]; S.db.execute('update linked_revisions set state=? where id=?', (json.dumps(ne_), english[0])); S.db.commit()
mine_ = S.db.execute('select project from scenes order by id desc limit 1').fetchone()[0]
for v in L['handle'](S.db, room, 'open', None, None, mine_): p.say(v)
p.turn(.2)
click('#linkedopen'); p.turn(.3); pressl('tabBudget'); shot('budgettab'); pressl('in3d'); ready(); check('with the word of the language of the documents', text('.sc-title').split('\n')[0].endswith(' · बजेट'), text('.sc-title')); S.db.execute('update linked_revisions set state=? where id=?', (english[1], english[0])); S.db.commit(); check('the budget opens in 3D from its document', 'Bars' in text('.sc-left') and button('past') is False and p.js('linked.hidden'), text('.sc-left')); shot('budget3d2')
press('close'); S.db.execute('delete from scenes where id=?', (head()[-1]['id'],)); S.db.commit(); p.js("post('scene',{op:'list'});1"); p.turn(.3); click('#sceneopen'); ready()

# ---- history
press('past'); shot('history'); check('the history has its saves', 'Made' in text('#modal') and 'Saved' in text('#modal') and 'Now' in text('#modal'), text('#modal'))
p.js("modal.querySelector('input').value='Copper';1"); named('#modal button', 'Save checkpoint'); press('past'); check('a checkpoint has its name', 'Copper' in text('#modal'), text('#modal'))
p.js("[...modal.querySelectorAll('.scenepast button')].at(-1).click();1"); ready(); check('the first state is back, as a new one', S.db.execute("select count(*) from scene_revisions where kind='restore'").fetchone()[0] == 1 and desk() == first_desk != walnut, (desk(), first_desk, walnut)); shot('restored')

# ---- a conflict
r = head()[0]; other = state(); other['name'] = 'Changed elsewhere'; C['save'](S.db, room, r['id'], r['head'], other, 'save'); pick('Shade'); named('.sc-finish', 'Brass'); press('save'); p.turn(.4)
check('a scene changed elsewhere is not overwritten', 'somewhere else' in text('#modal') and state()['name'] == 'Changed elsewhere', text('#modal')); shot('conflict'); named('#modal button', 'Save what is shown'); p.turn(.5); check('unless asked', state()['name'] != 'Changed elsewhere', state()['name'])

# ---- asking the model (a stand-in), files out and in
shade = next(i for i, o in state()['objects'].items() if o['name'] == 'Shade'); arm = next(i for i, o in state()['objects'].items() if o['name'] == 'Arm')
reply[0] = json.dumps(dict(edits=[dict(op='finish', id=shade, value='brushed copper'), dict(op='set', id=arm, path='nonsense', value=1)])); click('#sc-tab-ask'); p.js("(t=>{t.value='Make the shade copper';t.dispatchEvent(new Event('input',{bubbles:true}))})(document.querySelector('textarea[data-k=ask]'));1"); press('askgo'); p.turn(.6); shot('ask')
check('a suggestion is shown first, and what cannot be used is refused', 'Suggested changes' in text('.sc-right') and 'Left out' in text('.sc-right'), text('.sc-right')); press('askkeep'); save(); check('then it is kept', color('Shade')[0] > color('Shade')[2] + .2, color('Shade'))
def out(words): press('export'); named('.sc-menuitem', words); p.turn(.3); named('.sc-dialog .sc-main', 'Export') if 'Whole' not in words else None; p.turn(2.5)
out('Picture'); out('Model'); p.js("document.querySelector('.sc-dialog .sc-main')?.click();1"); p.turn(.2); out('Whole scene')
check('a picture, a model and the whole scene are given to the app', [pathlib.Path(n).suffix for n, _ in files] == ['.png', '.glb', '.json'], [n for n, _ in files])
if SHOTS and files: (pathlib.Path(SHOTS) / 'exported.png').write_bytes(files[0][1])
dot = choose[0] = ('Dot.png', base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==')); press('import'); p.turn(.8); check('a picture comes in', 'Dot' in text('.sc-left'), text('.sc-left')); save(); shot('import')
one, had = head(), whole_(head()[0]['id']); choose[0] = files[-1]; press('import'); p.turn(1); check('a whole scene that was saved to a file comes in again', 'The scene is open' in text() and 'Dot' not in text('.sc-left') and 'Shade' in text('.sc-left') and button('past') is False, text('.sc-left')); save(); check('as a scene of its own; the one that was open stays as it was', len(head()) == len(one) + 1 and whole_(one[0]['id']) == had, head())
press('more'); named('#menu button', 'Delete'); named('#modal button', 'Delete'); p.turn(.4); click('#sceneopen'); ready()

# ---- several scenes, another chat, dark
sent.clear(); press('more'); shot('more'); named('#menu button', 'New 3D scene'); ready(); save(); check('a second scene', len(head()) == 2 and p.js("scene.querySelector('header select')?.options.length") == 2, head())
def again_(): press('close'); p.js("sceneUI.open({preventDefault(){},stopPropagation(){},clientX:300,clientY:300,currentTarget:document.body});1"); p.turn(.1); named('#menu button', 'Folding desk lamp'); ready()
p.js("document.body.className='dark warmdark sunny';1"); again_(); pick('Shade'); shot('dark'); p.js("document.body.className='warm sunny';1")
p.view.setFrameSize_(AppKit.NSMakeSize(700, 760)); p.turn(.3); again_(); shot('narrow'); check('nothing is wider than a small window, and the picture has room', p.js("document.documentElement.scrollWidth<=innerWidth&&document.querySelector('.sc-root').scrollWidth<=innerWidth&&document.querySelector('.sc-stage').clientWidth>380"))
p.view.setFrameSize_(AppKit.NSMakeSize(1280, 820)); p.turn(.3); again_(); pick('Shade'); named('.sc-finish', 'Walnut');
gone = json.loads(json.dumps(S.packet())); gone['current'] = 99999; gone['rooms'] = [[99999, *gone['rooms'][0][1:]], *gone['rooms']]; p.say(gone); p.turn(.4); check('another chat closes it and keeps what was not saved', p.js('scene.hidden&&sceneUI.unsaved()'), text('#notice'))
p.say(STATE); p.turn(.5); sent.clear(); p.js('sceneUI.open();1'); ready(); check('which is there again in its chat', button('save') and 'not saved' in text('.sc-title'), text('.sc-title'))
press('more'); named('#menu button', 'Delete'); named('#modal button', 'Delete'); p.turn(.4); check('a deleted scene is gone', len(head()) == 1 and p.js('scene.hidden'), head())

# ---- work that is not saved: it is asked about, and the app knows of it
away = json.loads(json.dumps(gone)); note = lambda: p.js("sceneUI.unsaved()"); asks = lambda: 'Keep the scene that is open?' in text('.sc-dialog')
def there(sql, *a): return S.db.execute(sql, a).fetchone()[0]
def elsewhere(): p.say(away); p.turn(.4); p.say(STATE); p.turn(.4); p.js('sceneUI.open();1'); ready()
click('#sceneopen'); ready(); check('a scene that was only opened is nothing to lose', told[-1] == 0 and not note(), told)
choose[0] = dot; late.append(None); press('import'); p.turn(.5); check('nor is a file window', told[-1] == 0, told); p.say(late.pop()); late.clear(); p.turn(.8); check('the app is told of a file that came in by itself', 'Dot' in text('.sc-left') and 'not saved' in text('.sc-title') and told[-1] == 1, (told, text('.sc-title')))
elsewhere(); check('the change waited in its chat', 'not saved' in text('.sc-title') and told[-1] == 1, told); start_new('Empty scene'); check('another scene does not take its place without a question', asks() and 'New scene' not in text('.sc-title'), text('.sc-title')); named('.sc-dialog button', 'Stay here')
save(); check('saved, the app is told so', told[-1] == 0, told); start_new('Empty scene'); check('then nothing is asked', not asks() and 'New scene' in text('.sc-title'), text('.sc-title')); press('close'); named('.sc-dialog button', 'Close without saving'); p.turn(.3); check('and what was left behind is not waited for', told[-1] == 0 and not note(), told)

# ---- the project of a scene is deleted before the scene is saved
project = there('select id from linked'); n = len(head()); click('#linkedopen'); p.turn(.3); pressl('tabBudget'); pressl('in3d'); ready(); p.js("(i=>{i.value='Costs';i.dispatchEvent(new Event('change',{bubbles:true}))})(document.querySelector('.sc-right [data-k=namescene]'));1"); p.turn(.2); elsewhere()
for v in L['handle'](S.db, room, 'delete', None, None, project): p.say(v)
p.turn(.3); check('the project is gone', there('select count(*) from linked') == 0); save(); check('a scene made from it can still be saved', len(head()) == n + 1 and there('select project from scenes order by id desc limit 1') is None and head()[-1]['title'] == 'Costs', head()); press('close')

# ---- the keyboard after the costs of a project were shown, and Reduce Motion of the Mac
for v in L['finish'](S.db, room, L['begin']([dict(name=n, ext=pathlib.Path(n).suffix, text=(HERE / 'tests/linked/a' / n).read_text(), sha256='') for n in ('brief.txt', 'costs.csv')], 'Make an invitation, a budget and slides'), {}): p.say(v)
p.turn(.4); pressl('tabBudget'); pressl('in3d'); ready(); check('the keyboard is in the picture of the costs', p.js('scene.contains(document.activeElement)')); press('close')
if p.js("!!document.querySelector('.sc-dialog')"): named('.sc-dialog button', 'Close without saving')
p.turn(.3); check('closed again, the keyboard is at the button that opened it, or at the one of the workspace, not lost', p.js("scene.hidden&&(n=>(['sceneopen','q'].includes(n.id)||n.dataset.k==='in3d')&&n.checkVisibility()&&!n.closest('[inert],[hidden]'))(document.activeElement)"), p.js("document.activeElement.outerHTML.slice(0,200)"))
still = lambda: p.js("document.querySelector('.sc-root').classList.contains('sc-still')")
p.js("scenequiet.matches=true;1"); sent.clear(); click('#sceneopen'); p.turn(.1); p.js("document.querySelector('#menu button')?.click();1"); ready(); check('Reduce Motion of the Mac counts in the workspace', p.js('calm()') and still())
press('view'); check('and its menu says so', p.js("document.querySelector('[name=sc-quality]:checked')?.value") == 'still'); key('Escape')
p.js("scenequiet.matches=false;scenequiet.tell.forEach(f=>f());1"); p.turn(.2); check('switched off while it is open, it moves again', not still()); p.js("scenequiet.matches=true;scenequiet.tell.forEach(f=>f());1"); p.turn(.2)
check('and the other way round', still()); check('which is not kept as a choice', S.prefs.get('scene.quality') in (None, '', 'auto'), S.prefs.get('scene.quality')); p.js("scenequiet.matches=false;scenequiet.tell.forEach(f=>f());1"); press('close'); p.turn(.2)

# ---- a chat with a scene that is not saved is erased
click('#sceneopen'); p.turn(.1); named('#menu button', 'New 3D scene'); ready(); start_new('Empty scene'); p.say(away); p.turn(.4); check('the scene waits in its chat', note() and told[-1] == 1, told)
trash = json.loads(json.dumps(away)); next(r for r in trash['rooms'] if r[0] == room)[8] = 1; p.say(trash); p.turn(.3); check('also while that is in the Trash', note() and told[-1] == 1, told)
trash['rooms'] = [r for r in trash['rooms'] if r[0] != room]; p.say(trash); p.turn(.3); check('and is forgotten with it', not note() and told[-1] == 0, told); p.say(STATE); p.turn(.5)

# ---- a file that is lost, in a shape made of two shapes that is itself part of one
sha = hashlib.sha256(b'lost').hexdigest(); shape = lambda i, up, name, kind='mesh', **source: dict(id=i, name=name, kind=kind, parent=up, source=source); part = lambda i, up, name: shape(i, up, name, shape='box')
broken = dict(schema=1, name='Broken', units='m', next=9, materials={}, lights={}, links=[], camera=dict(eye=[.6, .4, .8], target=[0, .1, 0], up=[0, 1, 0], fov=35), anim=dict(length=2, fps=30, tracks=[]), assets=dict(a1=dict(type='model/x-denbox-mesh', sha256=sha)),
              objects={o['id']: o for o in (shape('o1', None, 'Outer', 'csg', op='union', a='o2', b='o3'), shape('o2', 'o1', 'Inner', 'csg', op='subtract', a='o4', b='o5'), part('o3', 'o1', 'Plate'), shape('o4', 'o2', 'Lost part', shape='asset', asset='a1', mats=[]), part('o5', 'o2', 'Peg'), part('o6', None, 'Whole box'))})
sid = C['create'](S.db, room, 'Broken', broken, None, {sha: base64.b64encode(b'lost').decode()}); S.db.execute('delete from scene_assets where scene=?', (sid,)); S.db.commit()
p.js("post('scene',{op:'list'});1"); p.turn(.3); click('#sceneopen'); p.turn(.1); named('#menu button', 'Broken'); ready(); check('the rest of a scene opens without it', all(n in text('.sc-left') for n in ('Outer', 'Plate', 'Whole box')) and 'is missing' in text('#notice'), (text('.sc-left'), text('#notice')))

# ---- the history of a scene is full
g = C['_keep'].__globals__; was_ = g['HISTORY']; pick('Whole box'); named('.sc-finish', 'Brass'); save(); n = len(head()); g['HISTORY'] = 50; press('import'); p.turn(.8); press('save'); p.turn(.4)
check('a new scene is offered when earlier states fill the space', 'as a new scene' in text('#modal') and len(head()) == n, text('#modal')); g['HISTORY'] = was_; named('#modal button', 'Save as a new scene'); p.turn(.6); check('and holds what is shown', len(head()) == n + 1 and 'Saved' in text('.sc-title'), text('.sc-title')); press('close')
check('no error and nothing refused by the policy of the page', p.js("faults.join(' | ')") == '', p.js("faults.join(' | ')"))
S.db.close()
if wrong: sys.exit('FAIL the page of the 3D workspace: ' + '; '.join(wrong))
print('PASS the page of the 3D workspace')
