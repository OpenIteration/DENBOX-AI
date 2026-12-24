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
check('far below: a text box shows its text with its lines', 'First line.\n\nSecond line."' in text, repr(text))
check('far below: hidden words stay out of names and texts', 'not to be read' not in text and p.number(text, 'Hello there'), text)
LEFT = '(()=>{let f=document.getElementById("far"),g=document.getElementById("by-rule");return [f.style.contentVisibility,f.style.containIntrinsicSize,g.getAttribute("style")].join("|")})()'
check('far below: the page is left as it was', p.js(LEFT, None) == 'auto|auto 300px|', p.js(LEFT, None))
p = Page('<x-field><span>Card number</span></x-field><div id="w"></div><script>customElements.define("x-field",class extends HTMLElement{connectedCallback(){this.attachShadow({mode:"open"}).innerHTML=\'<label><slot></slot><input value="made-up words"></label>\'}})</script>'); text = p.read()
check('a label filled through a slot names its field', 'made-up words' not in text and 'private' in text, text)

check('the built browser carries the same script', (HERE / 'browser/DENBOX Browser.app/Contents/Resources/page.js').read_text() == SCRIPT)
if wrong: sys.exit('%d failed' % len(wrong))
print('PASS page script')
