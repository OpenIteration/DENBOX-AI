"""What the agent reads of a web page (browser/page.js): what a person would see is there, also in web components and behind layout tricks.
The script runs as in DENBOX Browser, in its own world, in WebKit without a window. Made-up pages; nothing is contacted.
The copy inside the built browser must be the same file."""
import json, pathlib, re, sys, time
import objc, AppKit, WebKit
HERE = pathlib.Path(__file__).resolve().parents[1]; SCRIPT = (HERE / 'browser/page.js').read_text(); wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)


def turn(done, what, limit=10):
    end = time.monotonic() + limit
    while not done():
        assert time.monotonic() < end, 'timeout: ' + what; AppKit.NSRunLoop.currentRunLoop().runUntilDate_(AppKit.NSDate.dateWithTimeIntervalSinceNow_(.005))


class Page:
    def __init__(self, body, style=''):
        self.view = WebKit.WKWebView.alloc().initWithFrame_configuration_(AppKit.NSMakeRect(0, 0, 1100, 760), WebKit.WKWebViewConfiguration.new())
        self.view.loadHTMLString_baseURL_('<!doctype html><meta charset="utf-8"><style>%s</style>%s' % (style, body), AppKit.NSURL.URLWithString_('https://made-up.example/'))
        turn(lambda: not self.view.isLoading(), 'the page'); turn(lambda: self.js('document.readyState', None) == 'complete', 'ready')

    def js(self, code, world='denbox', **args):
        got = []; where = WebKit.WKContentWorld.worldWithName_(world) if world else WebKit.WKContentWorld.pageWorld()
        self.view.callAsyncJavaScript_arguments_inFrame_inContentWorld_completionHandler_(code if args else 'return ' + code, args or None, None, where, lambda v, e: got.append((v, e)))
        turn(lambda: got, code[:60]); assert got[0][1] is None, got[0][1]; return got[0][0]

    def ask(self, op, ref=0, value='', expect=''): return self.js(SCRIPT, op=op, ref=ref, value=value, expect=expect, secrets='')
    def read(self): return self.ask('read')['text']
    def number(self, text, label):
        m = re.search(r'\[(\d+) \w[\w ]* "%s"' % re.escape(label), text); return int(m[1]) if m else 0
    def click(self, n):
        d = self.ask('describe', ref=n)   # sent back as browse.py sends it: with the keys in the order in which the script makes them
        was = {k: list(d[k]) if k in ('options', 'fields') else d[k] for k in ('kind', 'label', 'href', 'secret', 'value', 'long', 'rich', 'options', 'submit', 'to', 'fields') if k in d}
        return self.ask('click', ref=n, expect=json.dumps(dict(at=d['at'], near=list(d['near']), was=was)))


# ---- web components: what stands in a slot is what the person sees
SHOP = '''<x-card><p>The price is 42 EUR.</p><a href="https://made-up.example/more">Read more</a><button onclick="document.title='second'">Second</button></x-card><x-btn>Buy now</x-btn><x-empty></x-empty>
<script>
const make=(name,inner)=>customElements.define(name,class extends HTMLElement{connectedCallback(){this.attachShadow({mode:'open'}).innerHTML=inner}})
make('x-card','<div>card chrome</div><slot></slot>'); make('x-btn','<button><slot></slot></button>'); make('x-empty','<p><slot>Nothing was put here.</slot></p>')
document.querySelector('x-btn').shadowRoot.querySelector('button').onclick=()=>document.title='bought'
</script>'''
p = Page(SHOP); text = p.read()
check('text in a slot is read', 'The price is 42 EUR.' in text and 'card chrome' in text, text)
check('links and buttons in a slot are listed', p.number(text, 'Read more') and p.number(text, 'Second'), text)
check('a button named by its slot has that name', p.number(text, 'Buy now'), text)
check('an empty slot shows what it holds itself', 'Nothing was put here.' in text, text)
n = p.number(text, 'Buy now')
if n:
    got = p.click(n); check('and it can be pressed', got.get('ok') and p.js('document.title', None) == 'bought', got)
else: check('and it can be pressed', False, 'not listed')

# ---- a wrapper that reacts to clicks does not swallow the page
for how, open_, close in (('onclick', '<div onclick="void 0">', '</div>'), ('role', '<div role="button">', '</div>'), ('body', '<body onclick="">', '</body>')):
    p = Page(open_ + '<h1>Offer</h1><p>' + 'A long description of the thing. ' * 10 + '</p><p>PRICE 42 EUR</p><a href="https://made-up.example/more">Read more</a>' + close); text = p.read()
    check('wrapper (%s): the content is still read' % how, 'PRICE 42 EUR' in text and '# Offer' in text, text)
    check('wrapper (%s): the link inside is listed' % how, p.number(text, 'Read more'), text)
p = Page('<x-card role="button"><a href="https://made-up.example/more">Read more</a></x-card><script>customElements.define("x-card",class extends HTMLElement{connectedCallback(){this.attachShadow({mode:"open"}).innerHTML="<slot></slot>"}})</script>'); text = p.read()
check('wrapper (web component): the link put into it is listed', p.number(text, 'Read more'), text)
p = Page('<div onclick="void 0"><div>Save</div></div><div role="button"><span>Send</span></div>'); text = p.read()
check('a small button made of parts stays one button', len(re.findall(r' button "', text)) == 2 and text.count('Save') == 1 and text.count('Send') == 1, text)

# ---- layout tricks do not hide what is shown
p = Page('<div style="font-size:0"><p style="font-size:16px">Opening hours 9 to 5</p><span style="font-size:1px">tiny words</span></div>'); text = p.read()
check('text in a wrapper with no font size is read at its own size', 'Opening hours 9 to 5' in text, text); check('text too small to see is not', 'tiny words' not in text, text)
p = Page('<div id="root"><div style="position:absolute;top:20px;left:20px">The whole app is here<br><button>Start</button></div></div>', 'body{margin:0}'); text = p.read()
check('a root with an empty box is entered', 'The whole app is here' in text and p.number(text, 'Start'), repr(text))
p = Page('<div style="position:absolute;left:-9999px">parked off the screen</div><div style="display:none">not shown</div><div style="opacity:0">see through</div><p>Shown</p>'); text = p.read()
check('what is off the screen or not shown stays out', text == 'Shown', repr(text))
p = Page('<p>Top</p><div style="height:3000px"></div><section style="content-visibility:auto;contain-intrinsic-size:auto 300px"><p>Terms of delivery</p><button onclick="document.title=\'ordered\'">Order</button></section>'); turn(lambda: True, ''); text = p.read()
check('a part far below that the browser has not drawn yet is read', 'Terms of delivery' in text and p.number(text, 'Order'), text)
n = p.number(text, 'Order')
if n:
    got = p.click(n); check('and its button can be pressed', got.get('ok') and p.js('document.title', None) == 'ordered', got)
else: check('and its button can be pressed', False, 'not listed')

# ---- what the browser has skipped because it is far away is read as it will be shown: labels name their fields, hidden words stay out
p = Page('<p>Top</p><div style="height:4000px"></div><section id="far" style="content-visibility:auto;contain-intrinsic-size:auto 300px">'
         '<label for="c">Card number</label><input id="c" value="made-up words"><span id="l">Passport</span><input aria-labelledby="l" value="made-up number">'
         '<div contenteditable><p>First line.</p><p>Second line.<span style="display:none">not to be read</span></p></div>'
         '<div role="button">Hello <span style="display:none">not to be read</span> there</div></section><section id="by-rule" class="later">Later.</section>', '.later{content-visibility:auto}'); turn(lambda: True, ''); text = p.read()
check('far below: a field named by its label is private', 'made-up words' not in text and '"Card number", private' in text, text)
check('far below: also one named by another part', 'made-up number' not in text and '"Passport", private' in text, text)
check('far below: a text box shows its text with its lines', re.search(r'"First line\.\n\nSecond line\.\n?"', text), repr(text))   # macOS 15 ends it with a line break of its own when something follows the box
check('far below: hidden words stay out of names and texts', 'not to be read' not in text and p.number(text, 'Hello there'), text)
LEFT = '(()=>{let f=document.getElementById("far"),g=document.getElementById("by-rule");return [f.style.contentVisibility,f.style.containIntrinsicSize,g.getAttribute("style")].join("|")})()'
check('far below: the page is left as it was', p.js(LEFT, None) == 'auto|auto 300px|', p.js(LEFT, None))
p = Page('<x-field><span>Card number</span></x-field><div id="w"></div><script>customElements.define("x-field",class extends HTMLElement{connectedCallback(){this.attachShadow({mode:"open"}).innerHTML=\'<label><slot></slot><input value="made-up words"></label>\'}})</script>'); text = p.read()
check('a label filled through a slot names its field', 'made-up words' not in text and 'private' in text, text)

# ---- tick boxes and radio buttons that a label or wrapper draws over a see-through input are listed and can be ticked
CLEAR = 'input{position:absolute;opacity:0;margin:0;width:18px;height:18px} .box{display:inline-block;width:18px;height:18px;border:1px solid}'
p = Page('<p><label><input type="checkbox" id="a"><span class="box"></span> I accept the terms</label></p>'
         '<p><input type="radio" name="s" id="m"><label for="m">Medium</label> <input type="radio" name="s" id="l"><label for="l">Large</label></p>'
         '<p><span style="position:relative;display:inline-block;width:20px;height:20px"><input type="checkbox" id="bare" aria-label="Gift wrap" style="z-index:1;top:0;left:0"><span class="box"></span></span></p>'
         '<p><label><input type="checkbox" id="sw" aria-label="Dark mode" style="width:0;height:0"><span class="box"></span></label></p>'
         '<form><p>A form</p><input type="checkbox" name="trap" aria-label="Leave this empty"><label><input type="checkbox" aria-label="Trap two"></label>'
         '<div style="opacity:0"><label><input type="checkbox"> Faded away</label></div><p><label style="display:none" for="h">Gone</label><input type="checkbox" id="h" aria-label="Trap three"></p></form>', CLEAR); text = p.read()
for label in ('I accept the terms', 'Medium', 'Large', 'Gift wrap', 'Dark mode'): check('a drawn tick box is listed: ' + label, p.number(text, label), text)
for label in ('Leave this empty', 'Trap two', 'Faded away', 'Trap three'): check('one that nothing draws is not: ' + label, not p.number(text, label), text)
for label, ident in (('I accept the terms', 'a'), ('Large', 'l'), ('Gift wrap', 'bare'), ('Dark mode', 'sw')):
    n = p.number(text, label); got = p.click(n) if n else {}; check('and it can be ticked: ' + label, got.get('ok') and p.js('document.getElementById("%s").checked' % ident, None), got)

# ---- what a panel that scrolls by itself has moved out of sight is still part of the page
LINES = ''.join('<p>Line %d</p>' % i for i in range(80))
for how, style, move in (('down', 'main{height:500px;overflow:auto}', 'document.querySelector("main").scrollTop = 1e6'), ('sideways', 'main{width:300px;height:500px;overflow:auto} main>div{width:3000px}', 'document.querySelector("main").scrollLeft = 1e6'),
                         ('from the end', 'main{height:500px;overflow:auto;display:flex;flex-direction:column-reverse}', 'document.querySelector("main").scrollTop = 0')):
    p = Page('<main><div><b>Total: 420</b> <button>Edit</button>%s</div></main>' % LINES + '<div style="position:absolute;left:-9999px">parked off the screen</div>', 'body{margin:0} ' + style); p.js(move + ', 1', None); text = p.read()
    check('scrolled panel (%s): all of it is read' % how, 'Total: 420' in text and 'Line 0' in text and 'Line 79' in text and p.number(text, 'Edit'), text[:300])
    check('scrolled panel (%s): what is parked off the screen stays out' % how, 'parked' not in text, text[-300:])
p = Page('<main style="height:300px;overflow:auto"><div style="position:absolute;top:-500px">parked above</div><div style="position:fixed;left:-900px">parked aside</div>%s</main>' % LINES); p.js('document.querySelector("main").scrollTop = 1e6, 1', None); text = p.read()
check('scrolled panel: what it does not move stays out', 'parked' not in text and 'Line 0' in text, text[:300])

# ---- a part that fades in once it is scrolled to is read, and the page is put back where it was
p = Page('<h1>Plans</h1><p>Welcome</p><div style="height:1500px"></div><section id="s" style="opacity:0"><p>PRICE 42 EUR</p><a href="https://made-up.example/more">Order here</a></section><div style="height:900px"></div>'
         '<script>new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) e.target.style.opacity = 1 })).observe(document.getElementById("s"))</script>'); text = p.read()
check('a part that fades in on scroll is read', 'PRICE 42 EUR' in text and p.number(text, 'Order here'), text)
check('and the page is where it was', p.js('scrollY', None) == 0, p.js('scrollY', None))

# ---- also a part that fades out again once it is left, at once or slowly, as often as the page is read; its link and button can be used
for how, speed in (('at once', ''), ('slowly', 'transition: opacity .6s;')):
    p = Page('<h1>Plans</h1><p>Welcome</p><div style="height:1500px"></div><section class="r" id="s"><p>PRICE 42 EUR</p><a href="https://made-up.example/more">Order here</a><button onclick="document.title=\'chosen\'">Choose</button></section>'
             '<div style="height:1500px"></div><p class="never">Kept see-through</p><div style="height:900px"></div>'
             '<script>const o = new IntersectionObserver(es => es.forEach(e => e.target.classList.toggle("show", e.isIntersecting))); o.observe(document.getElementById("s"))</script>', '.r{opacity:0;%s} .r.show{opacity:1} .never{opacity:0}' % speed)
    first, text = p.read(), p.read()
    check('a part that fades out again when left is read (%s)' % how, all('PRICE 42 EUR' in t and p.number(t, 'Order here') and p.number(t, 'Choose') for t in (first, text)), (first, text))
    check('what stays see-through stays out (%s)' % how, 'Kept see-through' not in text, text)
    LEFT = 'JSON.stringify([scrollY, document.getElementById("s").getAttribute("style"), getComputedStyle(document.getElementById("s")).opacity])'
    turn(lambda: p.js(LEFT, None) == '[0,null,"0"]', 'it has faded out', 5); check('and the page is left as it was (%s)' % how, True)
    n = p.number(text, 'Choose'); got = p.click(n) if n else {}; check('and its button can be pressed (%s)' % how, got.get('ok') and p.js('document.title', None) == 'chosen', got)

# ---- the same in a panel that scrolls by itself, in a web component and far down a long page; and what stays see-through is not looked for each time
FADES = '<script>new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) e.target.style.opacity = 1 })).observe((document.querySelector("x-s")?.shadowRoot || document).getElementById("s"))</script>'
PART = '<section id="s" style="opacity:0"><p>PRICE 42 EUR</p></section>'
for how, body in (('a panel', '<main style="height:100vh;overflow:auto"><p>Top</p><div style="height:1500px"></div>%s<div style="height:900px"></div></main>' % PART),
                  ('a low panel', '<main style="height:300px;overflow:auto"><div style="height:400px"></div>%s</main><p>Below</p>' % PART),
                  ('a web component', '<x-s></x-s><script>customElements.define("x-s",class extends HTMLElement{connectedCallback(){this.attachShadow({mode:"open"}).innerHTML=%s}})</script>' % json.dumps('<div style="height:1500px"></div>' + PART).replace('</', '<\\/')),
                  ('a long page', '<div style="height:19000px"></div>%s<div style="height:4000px"></div>' % PART)):
    p = Page(body + FADES); text = p.read(); check('a part that fades in is read in ' + how, 'PRICE 42 EUR' in text, text)
    check('and all is back where it was in ' + how, p.js('scrollY + (document.querySelector("main")?.scrollTop || 0)', None) == 0)
p = Page('<div style="height:24000px"></div><p style="opacity:0">Kept see-through</p>'); p.read(); began = time.monotonic(); got = p.ask('read'); took = time.monotonic() - began
check('a part that stays see-through is not looked for again', took < .5 and 'Kept' not in got['text'] and not got['short'], took)
p = Page('<div style="height:1500px"></div>'.join('<p style="opacity:0">Kept %d</p>' % n for n in range(300))); began = time.monotonic(); got = p.ask('read'); took = time.monotonic() - began
check('one reading ends in good time and says that it left something out', took < 9 and got['short'], took)

# ---- a drop-down that the page makes itself
p = Page('<span id="n">Country</span><div role="combobox" tabindex="0" aria-labelledby="n" id="c">Choose a country</div><button>Next</button>'
         '<script>document.getElementById("c").addEventListener("mousedown", () => document.title = "open")</script>'); text = p.read(); n = p.number(text, 'Country')
check('a drop-down of the page\'s own is listed with what it shows', n and '= "Choose a country"' in text, text)
got = p.click(n) if n else {}; check('and it opens', got.get('ok') and p.js('document.title', None) == 'open', got)

# ---- a name that is cut inside an emoji can still be passed on
CUT = 'x' * 159 + '\U0001F600'
p = Page('<a href="https://made-up.example/a">%s</a><input aria-label="Note" value="%s"><textarea aria-label="Long">%s</textarea>' % (CUT, 'y' * 199 + '\U0001F600', 'z' * 3999 + '\U0001F600'))
text = p.read(); lone = [hex(ord(c)) for c in text if '\ud800' <= c <= '\udfff']
check('a cut emoji leaves no half behind', not lone and 'x' * 159 in text, lone)
ok = p.js(SCRIPT.replace("if (op === 'read') { let short = await reveal(); return { ...laidOut(read), short } }", "if (op === 'read') return JSON.stringify(laidOut(read)).search(/\\\\ud[89a-f]/i)"), op='read', ref=0, value='', expect='', secrets='')
check('nowhere in what is read', ok == -1, ok)

# ---- parts side by side in one line stay apart, as they are on the screen, and a name in the page does not get in the way of the script
p = Page('<p id="denbox">Releases</p><ol><li><span class="c">3.16</span> <span class="c">pre-release</span> <a href="https://made-up.example/a">Download</a></li><li><span class="c">3.15</span> <span class="c">bug fixes</span></li></ol><p>4<b>2</b> EUR</p>', '.c{display:inline-block;width:120px}'); text = p.read()
check('words side by side stay apart', '3.16 pre-release' in text and '3.15 bug fixes' in text and '42 EUR' in text and p.number(text, 'Download'), text)

check('the built browser carries the same script', (HERE / 'browser/DENBOX Browser.app/Contents/Resources/page.js').read_text() == SCRIPT)
if wrong: sys.exit('%d failed' % len(wrong))
print('PASS page script')
