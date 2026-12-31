"""A form from an ordinary message, and the Secure Folder in Preferences: the real page in WebKit without a window, the real turnroom.py, webforms.py, folder.py, gate.py and the real DENBOX Browser on made-up
forms (formtown.py), with the lines of studio.py that join them. Touch ID, the key store and the AI model are played here. Nothing leaves this Mac.
    build/runtime/bin/python3 -I tests/test_formpage.py [folder for pictures]"""
import ast, json, os, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import formtown
body = ast.parse(open(pathlib.Path(__file__).with_name('test_turnpage.py')).read()).body; body = body[:next(n for n, x in enumerate(body) if isinstance(x, ast.ClassDef) and x.name == 'App') + 1]
exec(compile(ast.Module(body[1:], []), 'test_turnpage.py', 'exec')); F = runpy.run_path('folder.py'); W = runpy.run_path('webforms.py')
runpy_work = runpy.run_path('work.py'); rooms = tempfile.TemporaryDirectory(); a = App(rooms.name); forms = formtown.Town(); held, asked = {}, []
class keys: get = staticmethod(lambda: held.get('k')); set = staticmethod(lambda t: held.update(k=t)); delete = staticmethod(lambda: held.clear())
safe = a.turns.folder = F['Folder'](P(rooms.name) / 'secure', keys, lambda why: asked.append(why) or True)
# the real branch of studio.py for Preferences, and the real answer to “Open my Secure Folder”
branch = next(n for n in ast.walk(ast.parse(STUDIO)) if isinstance(n, ast.If) and ast.unparse(n.test) == "op == 'folder'").body; room = dict(safe=safe, webnames=W['DETAILS'], folders=F, send=a.say)
for n in ast.parse(STUDIO).body:
    if isinstance(n, ast.FunctionDef) and n.name in ('folderview', 'folderword'): exec(compile(ast.get_source_segment(STUDIO, n), 'studio.py', 'exec'), room)
make = ast.parse('def branch(x, reply, fail, op="folder"): pass'); make.body[0].body = branch; exec(compile(ast.fix_missing_locations(make), 'studio.py', 'exec'), room); was = a.hear
def hear(page, x):
    if x['action'] == 'health' and x.get('op') == 'folder':
        say = lambda **v: a.later(a.say, dict(dev=dict(id=x['id'], **v)))
        try: room['branch'](x, lambda v: say(ok=v), lambda e: say(error=str(e)))
        except Exception as e: say(error=str(e))
    elif x['action'] == 'agent' and x.get('op') == 'searching': a.later(a.say, dict(dev=dict(id=x['id'], ok=dict(kind='', name='', standard=['Wikipedia'], offers=[]))))   # another part of that page
    else: was(page, x)
a.page.app = a.hear = hear
class Person(Player):
    """The model: which words belong to which question."""
    def __init__(self, **words): super().__init__(); self.words = words
    def __call__(self, messages, limit, form, images=()):
        d = json.loads(messages[1]['content']); self.data.append(messages)
        return json.dumps(dict(fill=[dict(question=x['id'], words=w) for x in d['questions'] for k, w in self.words.items() if x['asks'].lower().startswith(k)])) if 'fill' in form.get('properties', {}) else super().__call__(messages, limit, form, images)
js = a.page.js; field = lambda label: "[...document.querySelectorAll('#thread .turnfield')].find(f=>f.querySelector('label').innerText.startsWith(%s)).querySelector('input,select,textarea')" % json.dumps(label)
def write(label, v): js("(()=>{let i=%s;if(i.type==='checkbox')i.checked=%s;else i.value=%s;i.dispatchEvent(new Event('input',{bubbles:true}));return 1})()" % (field(label), 'true' if v is True else 'false', json.dumps(v)))
def folderpicture(name):
    """A picture leaves out what stands above the page, so the dialog is drawn in the page for it."""
    if shots: js("modal.close();modal.setAttribute('open','');modal.style.cssText='position:fixed;inset:20px;z-index:99;max-height:none;animation:none;transition:none;opacity:1;transform:none;display:block';1"); js("document.querySelector('.safebox').scrollIntoView();1"); a.picture(name); js("modal.removeAttribute('open');modal.style.cssText='';modal.showModal();1")
try:
    model = Person(your='Ada Example', day='9 January', time='6:00 pm', tickets='1')
    a.send('Fill in the form at %stour for Ada Example, ada@example.org, on 9 January at 6:00 pm, 1 ticket. Let me check before you send it.' % forms.base, 'form', model); a.until("document.querySelector('#thread .turnask')"); text = a.last('.turnask'); check('before a site is opened it asks', '/tour' in text and not forms.got, (text, forms.got)); a.press('Look it up'); a.until("document.querySelector('#thread .turnform .turnfield')"); text = a.last('.turnform'); a.store.setting('chat.web', 'Always')
    check('the draft stands in the message itself, with where each answer comes from', js("document.querySelectorAll('#thread>section').length") == 1 and js(field('Your name') + '.value') == 'Ada Example' and js(field('Day') + '.value') == '2027-01-09' and 'from your message' in text and 'Nothing has been typed there or sent yet' in text, text); a.picture('form-1-draft')
    check('what only a person can say is left to them', js(field('I accept') + '.checked') is False and 'Yours to decide.' in text and js(field('Send me') + '.checked') is False); check('the site has got nothing yet', not forms.saved() and not forms.records, forms.got)
    check('each field has a name for VoiceOver', js("[...document.querySelectorAll('#thread .turnfield input,#thread .turnfield select')].every(i=>i.labels.length&&document.getElementById(i.getAttribute('aria-describedby')))"))
    inside = "(()=>{let f=document.querySelector('#thread .turnform'),b=f.getBoundingClientRect();return [...f.querySelectorAll('button,input,select')].every(x=>{let r=x.getBoundingClientRect();return r.left>=b.left&&r.right<=b.right})})()"; check('all of it is inside the card', js(inside))
    write('Phone', '+44 20 7946 0958'); write('Day', '10/1/2027'); a.press('Fill in the page'); a.until("/does not fit/.test(document.querySelector('#thread .turnnote')?.innerText)"); check('a day that can be read in two ways is asked about, and nothing was typed', 'Which of the two numbers is the month?' in a.last('.turnform') and not forms.saved(), a.last('.turnform'))
    write('Day', '2027-01-10'); write('I accept', True); a.press('Fill in the page'); a.until("document.querySelector('.turnreview')"); text = a.last('.turnform'); check('the last look is inside the card too', js(inside)); check('one more look before it goes out: to whom, what, which button', all(w in text for w in ('127.0.0.1', '2027-01-10', '+44 20 7946 0958', 'Book the tour', 'once')) and not forms.records, text); a.picture('form-2-review')
    a.press('Press “Book the tour”'); a.end(); text = a.last('.assistant'); check('sent once, and the answer is what the page says', len(forms.records) == 1 and 'HT-4471' in text and 'The page says' in text, (text, forms.records)); a.picture('form-3-sent')
    # nothing that was only typed in the card is kept anywhere
    found = [str(f) for f in P(rooms.name).rglob('*') if f.is_file() and not f.is_symlink() and 'browser' not in f.parts and any(m in f.read_bytes() for m in (b'7946 0958', b'2027-01-10'))]; check('what was typed in the card is in no chat, journal or note of a task', not found, found)
    # Stop at the last look, by the button of the message box
    a.send('Fill in the form at %scard for Ada Example' % forms.base, 'form', Person(full='Ada Example')); a.until("document.querySelector('.turnform .turnfield')"); n = len(forms.records); a.press('Fill in the page'); a.until("document.querySelector('.turnreview')"); js("post('stop');1"); a.until('!agentUI.live&&!busy'); a.turn(1); check('Stop at the last look sends nothing', len(forms.records) == n and 'was not sent' in a.last('.assistant'), a.last('.assistant'))
    a.send('Fill in the form at %snone' % forms.base, 'form', Person()); a.end(); check('a page without a form is said to have none', 'no form on that page' in a.last('.assistant'), a.last('.assistant'))
    a.send('Fill in the form at %sgone' % forms.base, 'form', Person()); a.end(); check('a page that is gone is said to be gone', 'not there any more' in a.last('.assistant'), a.last('.assistant'))
    a.line[0] = False; a.send('Fill in the form at %scard for Ada Example' % forms.base, 'form', Person(full='Ada Example')); a.until("document.querySelector('#thread>section:last-of-type .turnask')"); check('without internet it says so', 'There is no internet connection' in a.last('.turnask'), a.last('.turnask')); a.line[0] = True; a.until("document.querySelector('#thread .turnform .turnfield')"); check('and goes on by itself with the form', 'Ada Example' in js(field('Full name') + '.value')); a.press('Do not fill it in'); a.end(); check('No before anything is typed: the site has seen nothing', 'seen none of your answers' in a.last('.assistant'), a.last('.assistant'))
    # the Secure Folder
    check('a message opens the page of Preferences, and nothing of the folder stands in the chat', 'Preferences, Privacy' in room['folderword']('Open my Secure Folder') and not room['folderword']('What is a secure folder?') and not room['folderword']('Open my Secure Folder and read it to me')); a.until("document.querySelector('.safebox button')"); text = js("document.querySelector('.safebox').innerText")
    check('it is off until somebody switches it on', 'Switch on the Secure Folder' in text and not safe.exists and not held, text); go = lambda label: js("(()=>{let b=[...document.querySelectorAll('.safebox button,dialog button')].filter(b=>b.innerText.trim()===%s).at(-1);b?.click();return !!b})()" % json.dumps(label))
    check('Preferences is open', js('modal.open')); folderpicture('folder-1-off'); go('Switch on the Secure Folder'); a.until("document.querySelector('.safelist input')"); js("(()=>{let i=[...document.querySelectorAll('.safelist label')].find(l=>l.innerText.startsWith('Full name')).querySelector('input');i.value='Ada Kept';return 1})()"); go('Save'); a.until("/Saved/.test(document.querySelector('.safebox').innerText)"); check('details are kept', safe.details() == dict(name='Ada Kept')); folderpicture('folder-2-open')
    js("(()=>{let i=[...document.querySelectorAll('.safelist label')].find(l=>l.innerText.startsWith('Company')).querySelector('input');i.value='4242 4242 4242 4242';return 1})()"); go('Save'); a.until("/no card numbers/.test(document.querySelector('.safebox').innerText)"); check('a card number is refused', safe.details() == dict(name='Ada Kept'))
    js("modal.close();1"); a.send('Fill in the form at %scard, use my saved details' % forms.base, 'form', Person()); a.until("document.querySelector('.turnform .turnfield')"); check('a form takes a kept detail, and says so', js(field('Full name') + '.value') == 'Ada Kept' and 'from your Secure Folder' in a.last('.turnform')); a.press('Fill in the page'); a.until("document.querySelector('.turnreview')"); a.press('Press “Send request”'); a.end()
    check('the confirmation becomes a receipt', [r['number'] for r in safe.view()['receipts']] == ['HT-%d' % (4470 + len(forms.records))], safe.view()['receipts']); model = a.player; check('no kept detail went to the model', model.data == [] or 'Ada Kept' not in json.dumps(model.data), model.data)
    js("safeShow();1"); a.until("document.querySelector('.safelist')"); check('the receipt stands there', 'HT-' in js("document.querySelector('.safebox').innerText")); go('Close now'); a.until("/It is closed/.test(document.querySelector('.safebox').innerText)"); check('closed, nothing of it is on the page', 'Ada Kept' not in js("document.querySelector('.safebox').innerText") and not js("!!document.querySelector('.safelist')")); go('Open'); a.until("document.querySelector('.safelist')"); check('macOS is asked who is there', len(asked) >= 1, asked)
    check('“Close my Secure Folder” works as a message', 'is closed' in room['folderword']('Close my secure folder') and not safe.opened); js("safeShow();1"); a.until("/It is closed/.test(document.querySelector('.safebox').innerText)"); go('Remove…'); a.turn(.2); go('Remove it'); a.until("/Switch on/.test(document.querySelector('.safebox')?.innerText)"); check('removed for good, with its key', not (P(rooms.name) / 'secure').exists() and not held)
    e = js('JSON.stringify(errors)'); check('no error on the page', e == '[]', e)
finally:
    a.agent.stop(); a.turns.close(); a.town.close(); os.chdir(HERE); rooms.cleanup()
print('FORMPAGE ' + ('FAIL: ' + '; '.join(wrong) if wrong else 'PASS')); sys.stdout.flush(); os._exit(bool(wrong))
