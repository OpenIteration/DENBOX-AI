"""The Secure Folder (folder.py): opt-in, encrypted, closed by itself, and nothing to fall back on. The key store and Touch ID are stand-ins; the encryption is the real one.
The key store of macOS is tried with a key chain of its own in a temporary folder.    build/runtime/bin/python3 -I tests/test_folder.py"""
import base64, json, os, pathlib, runpy, tempfile, types
HERE = pathlib.Path(__file__).resolve().parents[1]; F = types.SimpleNamespace(**runpy.run_path(str(HERE / 'folder.py'))); NAMES = ('name', 'email', 'street')
class Keys:
    def __init__(self): self.v, self.down, self.gone = None, False, 0
    def _up(self):
        if self.down: raise OSError('locked')
    def get(self): self._up(); return self.v
    def set(self, t): self._up(); self.v = t
    def delete(self): self._up(); self.v = None; self.gone += 1
def no(f, says):
    try: f()
    except F.Closed as e: assert says in str(e), e
    else: raise AssertionError('allowed: ' + says)
with tempfile.TemporaryDirectory() as t:
    at, keys, clock, asked, ok = pathlib.Path(t) / 'secure', Keys(), [0], [], [True]; new = lambda: F.Folder(at, keys, lambda why: asked.append(why) or ok[0], clock=lambda: clock[0], now=lambda: 1e9)
    f = new(); no(f.open, 'switched off'); no(f.details, 'closed'); assert not at.exists() and not keys.v and not asked   # nothing is there before it is switched on
    keys.down = True; no(f.on, 'was not switched on'); assert not at.exists(); keys.down = False
    f.on(); f.keep(dict(name='Ada  Example', email='ada@example.org'), NAMES); assert f.details() == dict(name='Ada Example', email='ada@example.org'); raw = f.file.read_text()
    assert 'Ada' not in raw and 'example.org' not in raw and f.file.stat().st_mode & 0o777 == 0o600 and at.stat().st_mode & 0o777 == 0o700; print('ok   off until it is switched on; on the disk nothing can be read')
    nonces = {json.loads(raw)['nonce']}
    for n in range(20): f.keep(dict(street='Road %d' % n), NAMES); nonces.add(json.loads(f.file.read_text())['nonce'])
    assert len(nonces) == 21
    clock[0] = 299; f.details(); clock[0] = 500; assert f.opened; clock[0] = 900; assert not f.opened; no(f.details, 'closed')   # each use counts
    ok[0] = False; no(f.open, 'stays closed'); assert not f.opened; ok[0] = True; f.open(); assert f.details()['name'] == 'Ada Example' and len(asked) == 2; f.open(); assert len(asked) == 2; print('ok   it closes by itself and opens only for the person')
    for bad in ('4242 4242 4242 4242', '5555-5555-5555-4444', 'cvv: 123', 'password = hunter2'): no(lambda: f.keep(dict(name=bad), NAMES), 'no card numbers'); assert F.private(bad)
    for fine in ('+44 20 7946 0958', 'Order 1234 5678 9012 3456', 'ISBN 9783161484100', 'my pin is lost', 'pin board'): assert not F.private(fine), fine
    no(lambda: f.keep(dict(shoe='43'), NAMES), 'does not belong'); assert f.details() == dict(name='Ada Example', email='ada@example.org', street='Road 19')
    m = f.method('Test Till', 'pm_test_1', 'Blue card', 'Visa', '4242'); assert m['text'] == 'Blue card, Visa ending in 4242' and 'pm_test' not in json.dumps(m)
    no(lambda: f.method('Test Till', '4242424242424242', 'x', 'Visa', '4242'), 'no reference'); no(lambda: f.method('Test Till', 'pm_test_1', 'x', 'Visa', '42424'), 'no reference'); f.method('Test Till', 'pm_test_1', 'Blue', 'Visa', '4242'); assert len(f.view()['methods']) == 1
    r = f.receipt('pine.example', 'Thank you Ada, order HK-2231 goes to ada@example.org, call +44 20 7946 0958', 'HK-2231', '$87.40'); assert 'ada@' not in r['line'] and '7946' not in r['line'] and r['number'] == 'HK-2231'; f.receipt('pine.example', 'Thank you Ada, order HK-2231 goes to ada@example.org, call +44 20 7946 0958', 'HK-2231'); assert len(f.view()['receipts']) == 1
    f.forget('details', 'email'); f.forget('methods', f.view()['methods'][0]['id']); assert 'email' not in f.details() and not f.view()['methods']; print('ok   no card, code or password gets in; a way to pay is only a name and four digits; a receipt has no private details')
    good = f.file.read_text(); v = json.loads(good); d = bytearray(base64.b64decode(v['data'])); d[9] ^= 1
    for bad in (json.dumps(dict(v, data=base64.b64encode(d).decode())), good[:40], '', '{}', json.dumps(dict(v, v=2))):
        f.close(); f.file.write_text(bad); no(f.open, 'cannot be read'); assert f.file.read_text() == bad and not f.opened
    f.file.write_text(good); g = new(); keys.down = True; no(g.open, 'did not answer'); keys.down = False; was, keys.v = keys.v, None; no(g.open, 'not in the key store'); keys.v = base64.b64encode(b'x' * 32).decode(); no(g.open, 'cannot be read'); keys.v = was; g.open(); assert g.details()['name'] == 'Ada Example'
    keys.down = True; assert g.wipe() == dict(left=True) and not at.exists() and not g.opened; keys.down = False; g.on(); assert g.details() == {} and g.wipe() == dict(left=False) and not keys.v and not at.exists(); print('ok   damaged, a lost or locked key store: it stays closed, says so, and can always be removed')
    # the key store of macOS, with a key chain that belongs to this test
    X = runpy.run_path(str(HERE / 'extend.py')); V = type('V', (X['Vault'],), dict(SERVICE=b'DENBOX AI secure folder')); chain = V(path=str(pathlib.Path(t) / 'test.keychain')); other = X['Vault'](path=str(pathlib.Path(t) / 'test.keychain'))
    chain.put('key', 'abc'); assert chain.get('key') == 'abc' and not other.get('key'); chain.drop('key'); assert not chain.get('key'); print('ok   its key has a name of its own in the key store of macOS')
# a card number in the message box: gone before the chat, the draft and the model have it. The app's own code, up to the program that holds the model
import sys; sys.path.insert(0, str(HERE / '.engineering/tests/stream')); import fakeworker; was = os.getcwd()
with tempfile.TemporaryDirectory() as t:
    os.chdir(t); b = fakeworker.Backend(HERE / 'release.py'); w = fakeworker.FakeWorker([{'answer': 'Fine.', 'stats': None}]); b.ask('Is 4242 4242 4242 4242 with cvv 123 a real card?', w); b.work(); b.ns['store'].db.commit()
    asked = b.ns['store'].db.execute('select question from turns').fetchall()[-1][0]; assert asked == 'Is [card number left out] with cvv [left out] a real card?', asked; assert any('card number' in str(m.get('notice')) for m in b.sent), b.sent
    b.close(); assert not [f for f in pathlib.Path(t).rglob('*') if f.is_file() and b'4242 4242' in f.read_bytes()]; os.chdir(was)
gone = lambda q, *left: (lambda t: not any(x in t for x in left))(F.out(q)[0])
for q in ('4242 4242 4242 4242 12/28 123', '1 4242 4242 4242 4242', '4242 4242 4242 4242 123', '4242  4242  4242  4242', '4242\u00a04242\u00a04242\u00a04242', '4242.4242.4242.4242', '3782 822463 10005 exp 01/29'): assert gone(q, '4242', '3782', '123', '12/28', '01/29') and F.card(q), (q, F.out(q))
for q in ('cvv code 123', 'PIN is: 4821', 'one time code 482913', 'the one-time code is 482 913', 'password "Tulips99!"', 'verification code: 771204'): assert gone(q, '123', '4821', '482', '913', 'Tulips', '7712'), (q, F.out(q))
for q in ('The PIN connector has 24 pins', '0.4142135623730951', '2.718281828459045', 'ISBN 978-3-16-148410-0', '2026-12-30 16:30:45', 'Call +49 170 1234567 or 030 1234567', 'IBAN DE89 3704 0044 0532 0130 00', 'timestamp 1735570800000', 'tan 45 degrees'): assert F.out(q) == (q, []), (q, F.out(q))
for q, want in (('```\npassword: tulips99\n```', 0), ('password: tulips99', 1), ('my password is Tulips99!', 1), ('the password is wrong', 0), ('PIN: 4821', 1), ('order 4242424242424241', 0), ('tracking 1Z999AA10123456784', 0)): assert len(F.out(q)[1]) == want, q
print('ok   a card number or code in a message is left out before anything keeps it or reads it')
import time; began = time.monotonic(); assert F.person('test', ended=True) is False and time.monotonic() - began < 5; no(lambda: F.person('test'), 'Not in a test'); print('ok   macOS answers a request for Touch ID through the real way in (one that was over already, so nothing was shown)')
for q, want in (('Open my Secure Folder', 1), ('please show me the secure folder.', 1), ('Close my secure folder', 1), ('What is a secure folder?', 0), ('Open my secure folder and tell me my address', 0)): assert bool(F.ASKED.fullmatch(q)) == bool(want), q
print('PASS the Secure Folder')
