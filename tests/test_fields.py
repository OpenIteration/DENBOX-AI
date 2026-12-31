"""Typing replaces all that stands in a field. So it happens only where the whole text was read and is nothing but plain text, and the question says what is
replaced. SIMULATED: the Mac app is a stand-in that answers as DENBOX Control does. The web pages are made up and open in the real browser program."""
import http.server, os, pathlib, re, runpy, tempfile, threading, time
C, B = runpy.run_path('control.py'), runpy.run_path('browse.py'); Trouble = B['Trouble'], C['Trouble']; P = pathlib.Path
stop, YES, EVER = threading.Event(), (True, False, ''), (True, True, '')
class Desk:
    """An app with one window. Lines of text and fields, each a dict of label, value and look."""
    life, lock, most = 1, threading.RLock(), 10**9
    def __init__(self, *rows): self.rows, self.did, self.refs, self.n = rows, [], {}, 0
    def alive(self): return True
    def open(self): pass
    def ask(self, op, stop, **k):
        r = self.refs.get(k.get('ref'))
        if op == 'apps': return dict(apps=[dict(name='Notes', bundle='example.notes', path='/Applications/Notes.app', pid=os.getpid())])
        if op == 'focus': return dict(thing=dict(window='Notes', sheets=0))
        if op == 'read':
            self.refs, out = {}, ['## Window: Notes']
            for r in self.rows:
                if isinstance(r, dict): self.n += 1; self.refs[self.n] = r; v = r['value']; r = '[%d text field "%s" = "%s"%s]' % (self.n, r['label'], v[:4000], ', cut here: the field holds %d more characters' % (len(v) - 4000) if len(v) > 4000 else '')
                out.append(r)
            return dict(windows=1, text='\n'.join(out))
        if op == 'describe': return dict(thing=dict(kind='text field', label=r['label'], secret=False, value=' '.join(r['value'].split()), window='Notes', enabled=True, **(dict(long=True) if len(r['value']) > 4000 else {}), **(dict(rich=True) if '\ufffc' in r['value'] else {}))) if r else dict(gone=True)
        if op == 'fill': self.did.append(k['value']); r['value'] = k['value'][:self.most]
        return dict(ok=True)
def desk(*rows, answer=YES):
    d, says = Desk(*rows), []; c = C['Control'](d, stop, lambda **q: says.append(q) or (YES if q['title'].startswith('Let the agent') else answer), find=lambda name: None); text = c.act('use_app', dict(app='Notes'))[0]; says.clear(); return d, c, says, text
def number(text, label): return re.search(r'\[(\d+) (?:text field|list) "%s"' % label, text)[1]
def no(f, says):
    try: r = f()
    except Trouble as e: assert says in str(e) and e.nothing, str(e); return e
    raise AssertionError('typed: ' + str(r)[:200])
LONG = '\n'.join('%d. A line of a long note, with something in it that matters.' % n for n in range(160))
# not read whole, or more than plain text: refused, without a question
for name, value in (('long', LONG), ('blanks', 'Milk' + ' ' * 4200 + 'and the rest of it'), ('picture', 'Our garden \ufffc in May')):
    d, c, says, text = desk(dict(label='Note', value=value)); e = no(lambda: c.act('type_text', dict(number=number(text, 'Note'), text='Something new')), 'nothing was typed'); assert not d.did and not says and d.rows[0]['value'] == value, name
    assert ('pictures' if name == 'picture' else 'more text than') in str(e), (name, str(e))
# a field is never cut in two between two parts, and one that was not given is not typed into
d, c, says, text = desk('x' * 7600, dict(label='Note', value=LONG[:1500]), 'y' * 500); assert 'text field "Note"' not in text and 'Part 1 of 2' in text
no(lambda: c.act('type_text', dict(number=str(d.n), text='Something new')), 'nothing was typed'); assert not d.did and not says
text = c.act('read_app', dict(part='2'))[0]; assert LONG[:1500] in text; c.act('type_text', dict(number=number(text, 'Note'), text=LONG[:1500] + '\nMilk')); assert d.did == [LONG[:1500] + '\nMilk'] and len(says) == 1
# odd text of a page cannot keep the app busy: it is cut in linear time, nothing is lost, and a real field in it stays whole
portions = B['portions']; real = '[7 text field "Note" = "%s"] ' % ('A “line”]\n' * 420)[:4000]
for unit in ('[1 text field "', '[1 text field "a" = "', '[1 text field "a", ', '[1 text field "a" = "b"] ', '[' * 40, '[1', '"] ', '[1 text field "a" = "' + 'b' * 300):
    for size in (20000, 200000):
        odd = (unit * (size // len(unit) + 1))[:size]; took = []
        for _ in range(3): at = time.perf_counter(); parts = portions(odd); took.append(time.perf_counter() - at)
        assert min(took) < size / 200000, (unit, size, took); assert ''.join(parts) == odd and max(map(len, parts)) <= B['PART'], unit
for before in range(0, 9000, 37): text = 'x' * before + real + 'y' * 9000; assert any(real[:4022] in x for x in portions(text)) and ''.join(portions(text)) == text, before
d, c, says, text = desk(dict(label='Note', value='x')); d.rows[0]['value'] = '[1 text field "a" = "' * 200; e = no(lambda: c.act('type_text', dict(number=number(text, 'Note'), text='Milk')), 'nothing was typed'); assert 'more text than' in str(e) and not says
# other text than was read stands there now
d, c, says, text = desk(dict(label='Note', value='Bread')); d.rows[0]['value'] = 'Bread\nand a line that came from the phone'; e = no(lambda: c.act('type_text', dict(number=number(text, 'Note'), text='Bread\nMilk')), 'nothing was typed'); assert e.stale and not d.did and not says
# a short plain text: asked about each time, with what is lost
d, c, says, text = desk(dict(label='Note', value='Bread\n\nButter'), dict(label='Title', value=''), dict(label='Tag', value=''), answer=EVER); r = c.act('type_text', dict(number=number(text, 'Note'), text='Bread\n\nButter\nMilk'))[0]
assert d.rows[0]['value'] == 'Bread\n\nButter\nMilk' and 'replaces all the text that is there now (12 characters)' in says[0]['note'] and not says[0]['always'], says
r = c.act('type_text', dict(number=number(r, 'Title'), text='List'))[0]; assert len(says) == 2 and says[1]['always'] and 'replaces' not in says[1]['note']; r = c.act('type_text', dict(number=number(r, 'Tag'), text='Home'))[0]; assert len(says) == 2; c.act('type_text', dict(number=number(r, 'Title'), text='Lists')); assert len(says) == 3 and not says[2]['always']
# "the field now holds the text" is said only of the whole text
d, c, says, text = desk(dict(label='Note', value='')); c.act('type_text', dict(number=number(text, 'Note'), text=LONG)); assert c.gate.receipt['state'] == 'verified' and d.rows[0]['value'] == LONG
d, c, says, text = desk(dict(label='Note', value='')); d.most = 5000; c.act('type_text', dict(number=number(text, 'Note'), text=LONG)); assert c.gate.receipt['state'] == 'failed', c.gate.receipt

# the same on web pages
PAGE = '''<!doctype html><meta charset=utf-8><title>Draft</title><h1>Draft</h1><textarea aria-label=Long>%s</textarea><textarea aria-label=Story>One.

Two,
three.</textarea><input aria-label=Line value="%s"><input aria-label=Empty><input aria-label=Other>
<div contenteditable aria-label=Styled><p>Dear <b>Ada</b>,</p><p>see you.</p></div><div contenteditable aria-label=Pictured><img src="data:image/gif;base64,R0lGODlhAQABAAAAACw=" width=40 height=40></div><div contenteditable aria-label=Linked>See <a href="/x">this</a></div>
<div contenteditable aria-label=Simple><p>First</p><p>Second</p></div><select aria-label=Size><option>Small<option>Large</select>''' % (LONG, 'word ' * 60)
PAY = '''<!doctype html><meta charset=utf-8><title>Pay</title><h1>Pay</h1><form>%s<input type=password id=w aria-label="Secret word" value=geheim><button type=button onclick="w.type='text';w.setAttribute('aria-label','Secret word');this.remove()">Show</button><input name=cc_number aria-label=Card>
%s<input name=code aria-label=Country value=DE></form><a href="#" onclick="1">Script link</a> <button type=button aria-expanded=false>Menü</button> <a href="/x">Real link</a>''' % (''.join('<input aria-label="%s" value="%s">' % x for x in (('Kartennummer', '5'), ('TAN', '7'), ('Prüfziffer', '1'), ('Mot de passe', 'tulipe'), ('Contraseña', 'x'), ('Hasło', 'x'), ('Код из СМС', '1'), ('パスワード', 'x'), ('Code', '12'),
    ('Feld 7', '4111 1111 1111 1111'), ('Konto', 'DE89 3704 0044 0532 0130 00'), ('Name', 'Ada'), ('Search tan colours', 'beige'))), ''.join('<input maxlength=1 aria-label="Digit %d" value=%d>' % (n, n) for n in (1, 2, 3, 4)))
http.server.socket.getfqdn = str   # no name lookup when it starts: GitHub's Macs take 35 s for it
class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self): b = (PAY if self.path == '/pay' else PAGE).encode(); self.send_response(200); self.send_header('Content-Type', 'text/html'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass
with tempfile.TemporaryDirectory() as t:
    site = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Site); threading.Thread(target=site.serve_forever, daemon=True).start(); U = 'http://127.0.0.1:%d/' % site.server_port
    w, says = B['Window'](lambda e: None, t), []; b = B['Browse'](w, stop, lambda **q: says.append(q) or EVER, local=True); b.task = U
    try:
        text = b.act('open_page', dict(address=U))[0]; says.clear()
        assert '"Story" = "One.\n\nTwo,\nthree."' in text and '"Line" = "%s"' % ('word ' * 60) in text and '159. A line' not in text and 'cut here' in text, text
        for label, why in (('Long', 'more text than'), ('Styled', 'formatted'), ('Pictured', 'pictures'), ('Linked', 'formatted')): assert why in str(no(lambda: b.act('type_text', dict(number=number(text, label), text='New')), 'nothing was typed')), label
        assert not says
        text = b.act('type_text', dict(number=number(text, 'Story'), text='One.\n\nTwo.'))[0]; assert '"Story" = "One.\n\nTwo."' in text and 'replaces all the text that is there now' in says[-1]['note'] and not says[-1]['always'], says
        text = b.act('type_text', dict(number=number(text, 'Empty'), text='a'))[0]; assert says[-1]['always'] and len(says) == 2; text = b.act('type_text', dict(number=number(text, 'Other'), text='b'))[0]; assert len(says) == 2; text = b.act('type_text', dict(number=number(text, 'Size'), text='Large'))[0]; assert len(says) == 2 and '"Size" = "Large"' in text
        text = b.act('type_text', dict(number=number(text, 'Other'), text='c'))[0]; assert len(says) == 3 and not says[-1]['always'], 'text was replaced without a question'
        text = b.act('type_text', dict(number=number(text, 'Simple'), text='First\nSecond\nThird'))[0]; assert '"Simple" = "First\nSecond\nThird"' in text, text
        # private: by its name in any language, by what the page says, by the look of what stands in it, and what was a password before the page showed it
        L = runpy.run_path('labels.py'); had = [' '.join(x.split()[i:i + 30]) for x in L['BEYOND'].values() for i in range(0, len(x.split()), 30)] + ['deleteAccount', 'B\u200buy', 'Ｂｕｙ', 'B\u0332uy', 'ΟΔΟΣ', 'İptal', 'STRASSE ẞ', 'e\u0301te\u0301', '', ' ', '⭐ 5', 'a_b-c.d', '4111 1111 1111 1111', 'DE89 3704 0044 0532 0130 00', 'DE89 3704 0044 0532 0130 01', '378282246310005', '4444444444444444']
        for x in had: v = w.ask('words', stop, value=x); assert (v['words'], v['private']) == (L['words'](x), L['looks_private'](x)), (x, v)   # the page reads names as labels.py does
        text = b.act('open_page', dict(address=U + 'pay'))[0]
        for x in ('Kartennummer', 'TAN', 'Prüfziffer', 'Mot de passe', 'Contraseña', 'Hasło', 'Код из СМС', 'パスワード', 'Code', 'Feld 7', 'Konto', 'Secret word', 'Digit 1', 'Digit 4', 'Card'): assert '"%s", private: only the owner fills it' % x in text, (x, text)
        assert not any(x in text for x in ('4111', 'DE89', 'geheim', 'tulipe')) and '"Name" = "Ada"' in text and '"Search tan colours" = "beige"' in text and '"Country" = "DE"' in text, text
        says.clear(); n = re.search(r'\[(\d+) button "Show"', text)[1]; text = b.act('click', dict(number=n))[0]; assert len(says) == 1 and '"Secret word", private' in text and 'geheim' not in text, text
        for x, kind in (('Script link', 'button'), ('Menü', 'button'), ('Real link', 'link')): assert '%s "%s"' % (kind, x) in text, (x, text)
        for x in ('Script link', 'Menü'): assert set(b.send('describe', ref=int(re.search(r'\[(\d+) button "%s"' % x, text)[1]))) <= {'kind', 'label', 'at', 'near', 'url', 'title', 'blocked', 'notes', 'failed', 'status', 'id'}, x   # what a button claims to do does not count
    finally: w.close(); site.shutdown()
print('PASS fields: what was not read whole or is more than plain text is not replaced, and the question says what is')
