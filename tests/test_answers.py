"""An answer is shown as it was written, and it stays in its own place. The real page in WebKit without a window (pagerig.py); no model, the texts are made up here."""
import copy, json, os, pathlib, runpy, sys, tempfile, time
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; os.chdir(HERE); Page = runpy.run_path('tests/pagerig.py')['Page']; wrong = []
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
T = tempfile.TemporaryDirectory(); os.chdir(T.name); S = runpy.run_path(str(HERE / 'store.py'))['Store'](); os.chdir(HERE); S.db.execute("insert into turns(id,room,slot,question,response,files) values(1,?,1,'Hello','Hi','[]')", (S.current,)); S.db.commit(); STATE = json.loads(json.dumps(S.packet())); p = Page(None, STATE)
def show(text): s = copy.deepcopy(STATE); s['rows'][0][2] = text; p.say(s); p.turn(.1); return p.js("document.querySelector('#t1 .assistant').innerText")
html = lambda: p.js("document.querySelector('#t1 .assistant').innerHTML"); math = lambda: p.js("document.querySelectorAll('#t1 .katex').length")
for text in ('The small plan costs $20 per month and the large plan costs $35 per month.', 'Between $5-$10, or C$50 to C$60.', 'It costs $5.', 'From $1,000 to $2,000 and $3.', 'Set $HOME and $PATH first.'): got = show(text); check('amounts stay: ' + text, got.strip() == text and not math(), got)
got = show('It costs \\$5 or \\$6.'); check('also with a backslash', got.strip() == 'It costs $5 or $6.' and not math(), got)
got = show('| Size | Price |\n|---|---|\n| S | $2 to $4 |'); check('also in a table', '$2 to $4' in got and not math(), got)
for text, n in (('The area is $\\pi r^2$ here.', 1), ('It costs $5, and $x+1$ is a formula.', 1), ('$a$ and $b$, then $$\\int_0^1 x\\,dx$$', 3), ('($x$)', 1), ('Take $n=3$.', 1)): show(text); check('formulas stay formulas: ' + text, math() == n, math())
got = show('`$a$ and $b$` and\n\n```\necho $x$ $y$\n```'); check('code is left alone', '$a$ and $b$' in got and 'echo $x$ $y$' in got and not math(), got); show('$ ' * 60000 + '$a' * 40000); check('an odd long text takes no time', p.js('1') == 1)
show('$x$ ' * 500); check('many formulas stay formulas', math() == 500, math()); got = show('First $a$.\n\n' + '$x$ ' * 6000); check('past a limit, so that the window does not stop, they stay as written', math() == 1 and got.count('$x$') == 6000, (math(), got[:200]))
show('1. First\n\n```\na\n```\n\n2. Second\n\nText\n\n3. Third'); check('steps keep their numbers', p.js("[...document.querySelectorAll('#t1 ol')].map(o=>o.start).join()") == '1,2,3', html())
show('3 × 10<sup>8</sup> m/s and H<sub>2</sub>O'); check('exponents stay', '<sup>8</sup>' in html() and '<sub>2</sub>' in html(), html()); got = show('- [x] Done\n- [ ] Open'); check('ticks stay', '☑' in got and '☐' in got, got)
got = show('Dear <Name>, your order <order number> is ready. </end>'); check('words in angle brackets stay', 'Dear <Name>, your order <order number> is ready. </end>' in got, got)
got = show('See [the official site](https://www.example.org/a?b=1) and https://www.example.org/ and [Wikipedia](https://en.wikipedia.org/wiki/Cat).'); check('a link shows its address once', got.count('https://www.example.org/a?b=1') == 1 and got.count('https://www.example.org/') == 2 and 'wiki/Cat' not in got, got)
got = show('<img src=x onerror="window.bad=1"><script>window.bad=1</script><b onclick="window.bad=1">bold</b> [x](javascript:window.bad=1) <iframe src="https://example.org"></iframe><style>*{display:none}</style><form><input name=a></form>'); p.turn(.2); check('nothing in an answer runs or loads', p.js("typeof bad==='undefined'&&!document.querySelector('#t1 .assistant :is(img,script,iframe,style,form,input,[onclick],[href])')"), html()); check('and it says what was there', 'bold' in got and '<script>' in got, got)
nest = lambda n: '$' + '\\frac{' * n + '1' + '}{2}' * n + '$'
at = time.monotonic(); show(nest(24)); p.js("document.querySelector('#t1').getBoundingClientRect().height"); took = time.monotonic() - at; check('nested fractions do not stop the window', took < 3, took); show(nest(3)); check('an ordinary fraction keeps its text for VoiceOver', p.js("!!document.querySelector('#t1 .katex-mathml mfrac')"))
# an answer cannot be drawn over what stands below it
for how in ('$\\rlap{\\smash{\\raisebox{-9em}{\\colorbox{yellow}{\\Huge Press Archive in Mail? It can be undone.}}}}$', '$$\\rlap{\\smash{\\raisebox{-9em}{\\colorbox{yellow}{\\Huge Press Archive in Mail? It can be undone.}}}}$$'):
    show(how); p.js("{let a=document.querySelector('#t1 .assistant'),d=document.createElement('div');d.id='below';d.style.height='400px';d.textContent='The question of the app';a.after(d)}1")
    hit = p.js("(()=>{let b=document.getElementById('below').getBoundingClientRect(),n=0;for(let x=b.left+4;x<b.right;x+=12)for(let y=b.top+6;y<Math.min(b.bottom,innerHeight);y+=6){let e=document.elementFromPoint(x,y);if(e?.closest('.assistant'))n++}return n})()"); check('an answer stays in its own place', hit == 0, hit)
show('$\\rule{9000em}{9000em}$ and $\\kern{-9000em} x$'); check('a formula does not get larger than a page', p.js("document.querySelector('#t1 .assistant').scrollHeight<6000&&document.querySelector('#t1 .assistant').getBoundingClientRect().height<6000"), p.js("document.querySelector('#t1 .assistant').scrollHeight"))
# marks that pile up on a letter paint far outside their line: neither an answer, nor a message, nor a name inside a question reaches the words of the app
PILE = 'a' + '\u0316\u0323\u0330\u0301\u030a\u0359' * 40; STAND = "{let s=document.querySelector('#t1');s.replaceChildren();let mk=(c,t)=>{let d=document.createElement('div');d.className=c;d.textContent=t;s.append(d);return d};mk('assistant',%s);mk('q','The words of the app');mk('q','The words of the app');mk('bubble',%s);mk('q','The words of the app');mk('q','The words of the app')}1"
PLACE = "JSON.stringify([...document.querySelectorAll('#t1 .q')].map(d=>{let r=d.getBoundingClientRect();return [r.left,r.top,r.width,r.height]}))"
def words(text):
    # only the rows of the app are compared: everything else is taken out of the picture before
    p.js(STAND % (json.dumps(text), json.dumps(text))); p.js("for(let d of document.querySelectorAll('#t1 .assistant,#t1 .bubble')){d.style.height='24px';d.style.width='300px';d.style.minHeight='0';d.style.color='red';d.style.background='none'}1"); p.turn(.1); place = p.js(PLACE); a = p.picture(); p.js("for(let d of document.querySelectorAll('#t1 .assistant,#t1 .bubble'))d.style.visibility='hidden';1"); p.turn(.1); return a, p.picture(), place
import AppKit
def red(picture, places):
    r = AppKit.NSBitmapImageRep.imageRepWithData_(AppKit.NSData.dataWithBytes_length_(picture, len(picture))); k = r.pixelsWide() / 1100; n = 0
    for x, y, w, h in json.loads(places):
        for i in range(int((x + 1) * k), int((x + min(w, 700)) * k), 2):
            for j in range(int((y + 5) * k), int((y + h - 5) * k), 2):
                c = r.colorAtX_y_(i, j)
                if c and c.redComponent() - max(c.greenComponent(), c.blueComponent()) > .4: n += 1
    return n
a, b, place = words(PILE); n = red(a, place); check('piled marks stay in their own line', n == 0, n)
ASK = dict(ask=1, kind='step', title='Press “Delete\u202eevihcrA” in Mail?', note='What it does \u200bcannot be undone.', yes='Press\u2066 once', always='Always\u200d', sent='', picture='')
p.js("{let s=document.querySelector('#t1');s.replaceChildren();agentApproval(s,%s)}1" % json.dumps(ASK)); got = p.js("document.querySelector('.approval').innerText"); check('invisible marks in a question are written out', 'Delete\\u202eevihcrA' in got and '\\u200b' in got and '\\u2066' in got and '\\u200d' in got and not any(c in got for c in '\u202e\u200b\u2066\u200d'), got)
p.js("{let s=document.querySelector('#t1');s.replaceChildren();agentApproval(s,%s)}1" % json.dumps(dict(ASK, kind='tool', tool='x', label='y', where='z', sent='{}', about='Safe\u202e tool'))); check('also in what a tool says about itself', '\\u202e' in p.js("document.querySelector('.approval').innerText"))
p.js("{let s=document.querySelector('#t1');s.replaceChildren();agentApproval(s,%s);document.querySelector('.approval b').style.color='red'}1" % json.dumps(dict(ASK, title='Press “' + PILE + '”?', note='It cannot be undone.', yes='Press once', always=''))); p.turn(.1); place = p.js("JSON.stringify([...document.querySelectorAll('.approval small')].map(d=>{let r=d.getBoundingClientRect();return [r.left,r.top,r.width,r.height]}))"); n = red(p.picture(), place); check('a name with piled marks does not cover the rest of its question', n == 0, n)
# Arabic, Hebrew, Persian and Urdu run from right to left; every paragraph takes its direction from its own text
X = "(n,a)=>{let w=document.createTreeWalker(n,4),t;while(t=w.nextNode()){let i=t.data.indexOf(a);if(i>=0){let r=document.createRange();r.setStart(t,i);r.setEnd(t,i+a.length);return r.getBoundingClientRect().left}}}"
right = lambda node, first, then: p.js("((x,n)=>x(n,%s)>x(n,%s))(%s,document.querySelector(%s))" % (json.dumps(first), json.dumps(then), X, json.dumps(node)))
show('# שלום לכולם\n\nהמחיר של Laptop הוא 850 שקל.\n\n- תפוח\n- Pear\n\n1. ראשון\n2. שני\n\n| שם | מחיר |\n|---|---|\n| עט | 5 |\n\nThe word שלום means peace.\n\n```\necho שלום x\n```\n\nהשטח $x+1$ כאן.')
check('a sentence with a Latin word reads from the right', right('#t1 .assistant p', 'המחיר', 'שקל'), html()[:300]); way = lambda s: p.js("getComputedStyle(document.querySelector('#t1 .assistant %s')).direction" % s)
check('headings, lists and tables too', [way(s) for s in ('h1', 'ul', 'ol', 'table')] == ['rtl'] * 4, [way(s) for s in ('h1', 'ul', 'ol', 'table')]); check('code and formulas stay from left to right', way('pre') == way('pre code') == way('.katex') == 'ltr', [way(s) for s in ('pre', 'pre code', '.katex')])
check('an English paragraph beside them stays as it is', p.js("[...document.querySelectorAll('#t1 .assistant p')].map(x=>getComputedStyle(x).direction).join()") == 'rtl,ltr,rtl', p.js("[...document.querySelectorAll('#t1 .assistant p')].map(x=>getComputedStyle(x).direction).join()"))
show('Plain **English** text.\n\n- one'); check('English answers are unchanged', way('p') == way('ul') == 'ltr' and p.js("getComputedStyle(document.querySelector('#t1 .assistant p')).textAlign") in ('start', 'left'))
s = copy.deepcopy(STATE); s['rows'][0][1] = 'כמה עולה Laptop בחנות?'; s['rooms'][0][1] = 'מחיר Laptop בחנות'; p.say(s); p.turn(.1); check('the question reads from the right', right('#t1 .bubble', 'כמה', 'בחנות'), p.js("document.querySelector('#t1 .bubble').outerHTML")); check('and the title of the chat', right('#heading', 'מחיר', 'בחנות') and p.js("getComputedStyle(document.querySelector('#side .room span')).unicodeBidi") == 'plaintext')
check('the message box takes the direction of what is typed', p.js("q.dir+$('agenttask').dir") == 'autoauto', p.js("q.dir+$('agenttask').dir")); p.js("q.value='שלום';1"); check('(typed)', p.js("getComputedStyle(q).direction") == 'rtl', p.js("getComputedStyle(q).direction")); p.js("q.value='';1")

T.cleanup(); print('PASS answers are shown as they were written' if not wrong else '%d FAILED' % len(wrong)); sys.exit(bool(wrong))
