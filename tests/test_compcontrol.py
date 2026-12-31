"""DENBOX CompControl beside the model (tests/test_skydive.py): which apps can be chosen, what one yes to a plan covers, that a task stays in its app, and a dictated task. No model, no real
window, no microphone.    build/runtime/bin/python3 -I tests/test_compcontrol.py"""
import json, os, pathlib, plistlib, queue, runpy, socket, struct, subprocess, sys, tempfile, threading, time, types
here = pathlib.Path(__file__).resolve().parents[1]; os.chdir(here); P = pathlib.Path
M, C, V = runpy.run_path('compcontrol.py'), runpy.run_path('control.py'), runpy.run_path('voice.py'); no_go = C['refusal']; Trouble = C['Trouble']

# ---- the apps
with tempfile.TemporaryDirectory() as t:
    for name, about in (('Garden', dict(CFBundleIdentifier='example.garden')), ('Helper', dict(CFBundleIdentifier='example.helper', LSUIElement=True)), ('Broken', None), ('Nameless', {}), ('Terminal', dict(CFBundleIdentifier='com.apple.Terminal'))):
        (P(t) / (name + '.app/Contents')).mkdir(parents=True); (P(t) / (name + '.app/Contents/Info.plist')).write_bytes(b'no list' if about is None else plistlib.dumps(about))
    have = M['installed']((t, t + '/nowhere')); assert [a['bundle'] for a in have] == ['example.garden', 'com.apple.Terminal'], have
    run = [dict(name='Zinnia', bundle='example.zinnia', path='/made-up/Zinnia.app', pid=5), dict(name='Garden\u202e', bundle='example.garden', path='/made-up/G.app', pid=6), dict(name='Passwords', bundle='com.apple.Passwords', path='/P.app', pid=7), dict(name='Nothing', bundle='', path='', pid=8)]
    assert M['choices'](run, no_go, have) == [dict(name='Garden', bundle='example.garden', open=True), dict(name='Zinnia', bundle='example.zinnia', open=True)]
    assert M['target']('example.garden', run, no_go, have)[0]['pid'] == 6 and M['target']('example.garden', [], no_go, have)[0] == dict(name='Garden', bundle='example.garden', path=have[0]['path'], pid=0)
    for gone, says in (('com.apple.Passwords', 'only for you'), ('com.apple.Terminal', 'Terminal'), ('example.nowhere', 'not on this Mac'), ('', 'no identity')): a, why = M['target'](gone, run, no_go, have); assert a is None and says in why, (gone, why)
print('ok   only apps that are there and never out of bounds can be chosen')

# ---- a plan: what one yes covers
class Things(C['Control']):
    """The real rules on made-up controls: {number: what the helper would say about it}."""
    things = {1: ('button', 'Seven'), 2: ('button', 'Send'), 3: ('text field', 'Title'), 4: ('text field', 'Note', 'old words'), 5: ('button', 'Seven', None, 'Other'), 6: ('button', ''), 7: ('link', 'More'), 8: ('text field', 'Code', '', 'Pad', True), 9: ('button', 'Twin'), 10: ('button', 'Twin'), 11: ('button', 'Delete all')}
    def on(self, op, ref=0, **k): kind, label, value, window, secret = (*self.things[int(ref)], *(None, 'Pad', False)[len(self.things[int(ref)]) - 2:]); return dict(thing=dict(kind=kind, label=label, value=value or '', window=window, secret=secret, enabled=True, hint=''))
    def where(self): return 'Pad'
def pad():
    c = Things(None, threading.Event(), None); c.app = c.target = dict(name='Pad', bundle='example.pad', path='/made-up/Pad.app', pid=1); c.gate = types.SimpleNamespace(doubtful=lambda *a: False, held=0)
    c.seen = '\n'.join('%s[%d %s "%s"]' % ({1: '## Window: Pad\n', 5: '## Window: Other\n', 6: '## Window: Pad\n'}.get(n, ''), n, x[0], x[1]) for n, x in c.things.items() if n != 5); c.given = c.seen; return c
c = pad(); lines, cover = c.outline([[1, None], [2, None], [3, 'Tea'], [4, 'New'], [7, None], [6, None], [8, 'x'], [9, None], [11, None]])
again = [bool('asks again' in l) for l in lines]; assert again == [False, True, False, True, True, True, True, True, True] and [x[1] for x in cover if x[4]] == ['Seven', 'Title'] and len(cover) == 9, (lines, cover)
thing = lambda n: c.on('describe', ref=n)['thing']; c.agree(cover); assert c.covered(thing(1), 'x') and not c.covered(thing(2), 'x') and c.covered(thing(3), 'x', 'Tea')   # in the order of the plan; what always asks keeps its place
c.agree(cover); assert c.covered(thing(1), 'x') and not c.covered(thing(1), 'x') and not c.covered(thing(2), 'x') and c.covered(thing(3), 'x', 'Tea')   # each yes counts once, and a second try does not end the plan
for n, text in ((5, None), (3, 'Tea'), (2, None), (4, 'New')): c.agree(cover); assert not c.covered(thing(n), 'x', text) and not c.covered(thing(1), 'x'), n   # anything else than the next step ends it
c.agree(cover); assert c.covered(thing(1), 'x') and not c.covered(thing(2), 'x') and not c.covered(thing(3), 'x', 'Coffee') and not c.covered(thing(3), 'x', 'Tea')   # another text
def fails(e):
    def does(name, args): raise e
    return does
stale = Trouble('moved'); stale.stale = True
for e, left in ((Trouble('gone'), 0), (stale, len(cover))):
    c = pad(); c.agree(cover); c.does = fails(e)
    try: c.act('press', dict(number='1')); raise SystemExit('no error')
    except Trouble: assert len(c.agreed) == left, (e, c.agreed)   # a plan that breaks off is over; a control that only moved is looked for once more
c = pad(); c.agree(cover); c.does = lambda name, args: ('Typed. SENT, RESULT NOT SEEN: x', '', {}); c.act('press', {}); assert c.agreed; c.act('type_text', {}); assert not c.agreed
c = pad(); c.agree(cover); c.does = lambda name, args: ('ok', '', {}); c.act('read_app', {}); assert c.agreed; c.act('press_key', {}); assert not c.agreed
# what stands in the window cannot make two controls look like one, or one line look like two
c = pad(); c.things = {1: ('button', 'Say "go" now'), 2: ('button', 'Say "go" now', None, 'Pad'), 3: ('text field', 'Title')}; c.seen = '## Window: Pad\n[1 button "Say "go" now"]\n## Window: Z\n[2 button "Say "go" now"]\n[3 text field "Title"]'
assert 'asks again' in (lambda c: setattr(c, 'seen', c.seen + '\n## Window: Other\n[5 button "Seven"]') or c.outline([[1, None]])[0][0])(pad())   # the same name in another window: the plan does not say which one is meant
lines, cover2 = c.outline([[1, None], [3, 'a\n2. Press “Send”']]); assert 'asks again' in lines[0] and '\n' not in lines[1] and '⏎' in lines[1] and cover2[1][3] == 'a\n2. Press “Send”', (lines, cover2)
c = pad(); c.agree(cover)
c.agree(cover); c.lapse(); assert not c.covered(thing(1), 'Press “Seven”')   # after a pause or a crash the yes is over
c.agree(cover); c.gate.doubtful = lambda *a: True; assert not c.covered(thing(1), 'Press “Seven”')   # a step whose first try nobody knows about is asked about
c = pad(); c.find = lambda n: dict(name=n, bundle='example.' + n.lower(), path='/made-up/%s.app' % n, pid=0); c.running = lambda: []
try: c.act('use_app', dict(app='Garden')); raise SystemExit('another app was opened')
except Trouble as e: assert 'Pad' in str(e), e
# the app is the one that was picked, not another one of the same name, and it is found where it lies
c = pad(); c.target = dict(name='Pad', bundle='example.pad', path='/elsewhere/Pad.app', pid=9); c.app = None; c.good = {}; c.made = []; c.find = lambda n: dict(name='Pad', bundle='example.other', path='/Applications/Pad.app', pid=0); c.busy = lambda t: None; c.page = lambda *a: ('page', '1')
c.running = lambda: [dict(name='Pad', bundle='example.other', path='/Applications/Pad.app', pid=4), dict(name='Pad', bundle='example.pad', path='/elsewhere/Pad.app', pid=5)]; c.act('use_app', dict(app='pad')); assert (c.app['bundle'], c.app['pid']) == ('example.pad', 5), c.app
# the question about the plan: a pause is no answer, "each" and "no" leave nothing agreed, and an earlier yes is over when a new plan comes
AG = runpy.run_path('agent.py')['Agent']
for reply, says, left in (((True, False, ''), 'all', 9), ((True, True, ''), 'each', 0), ((False, False, ''), 'no', 0), (None, 'again', 0)):
    c = pad(); c.agree([('button', 'Old', 'Pad', None, True)]); c.gate = types.SimpleNamespace(held=0, doubtful=lambda *a: False, owner=__import__('contextlib').nullcontext, check=lambda: None); run = dict(hand=c, steps=[])
    me = types.SimpleNamespace(push=lambda r: None, note=lambda r: None, stopping=threading.Event(), question=lambda *a, **k: reply)
    assert AG.planned(me, run, [[1, None], [2, None], [3, 'Tea'], [4, 'New'], [7, None], [6, None], [8, 'x'], [9, None], [11, None]]) == says and len(c.agreed) == left, (reply, c.agreed)
G = runpy.run_path('agent.py')['guided']; own = dict(runtime='bundled')
assert [bool(G(own, x)) for x in ({}, dict(tools=True), dict(controls=False), dict(commands=False), dict(commands=True), dict(controls=False, commands=True), dict(controls=True, tools=True), dict(controls=True, tools=False), dict(commands=None))] == [True, True, True, True, False, False, False, True, True]
assert all('not sent' in G(dict(runtime=r), dict(commands=True, controls=True, tools=True)) for r in ('cloud', 'ollama', 'lmstudio', None))
print('ok   one yes covers the plain steps that were shown, once, in that window; a task stays in its app; only a tested model on this Mac may do one')

# ---- a dictated task: the helper is a stand-in that says what microphone/main.swift says
def say(*words, after=None):
    out, got, ended = queue.Queue(), [], {}
    def helper(path, *more):
        assert more == ('write',); s = socket.socket(socket.AF_UNIX); s.connect(path)
        def talk():
            for w in words:
                if callable(w): w(s); continue
                b = w if isinstance(w, bytes) else json.dumps(w).encode(); s.sendall(b'J' + struct.pack('>I', len(b)) + b)
            s.close() if after is None else after(s, ended)
        threading.Thread(target=talk, daemon=True).start()
    d = V['Dictation'](out.put, helper); return d, out, got
def all_(out):
    got = []
    while True:
        got.append(out.get(timeout=10))
        if 'ended' in got[-1]: return got
S = lambda s: dict(status=s)
d, out, _ = say(S('listening'), S('hearing'), dict(partial='multiply'), dict(partial='multiply 24 by'), S('writing'), dict(final=' Multiply 24 by 7 in Calculator ')); e = all_(out); assert e == [dict(state='listening'), dict(state='hearing'), dict(partial='multiply'), dict(partial='multiply 24 by'), dict(state='writing'), dict(heard='Multiply 24 by 7 in Calculator'), dict(ended='ended')], e
for word in ('denied', 'restricted', 'nodevice', 'changed', 'nospeech', 'speechdenied', 'nothing'): assert all_(say(S(word))[1]) == [dict(ended=word)]
assert all_(say(dict(final='  '))[1]) == [dict(ended='nothing')] and all_(say(S('dance'))[1]) == [dict(ended='broken')] and all_(say(b'{')[1]) == [dict(ended='broken')] and all_(say(S('listening'))[1])[-1] == dict(ended='lost')
d, out, _ = say(S('listening'), after=lambda s, e: time.sleep(5)); out.get(timeout=5); began = time.monotonic(); d.stop(); assert all_(out) == [dict(ended='ended')] and time.monotonic() - began < 1 and not os.path.exists(d.folder)   # stopped: no words, and at once
def finish(s, e): assert s.recv(1) == b'D'; b = json.dumps(dict(final='Press Bold')).encode(); s.sendall(b'J' + struct.pack('>I', len(b)) + b)
d, out, _ = say(S('listening'), after=finish); out.get(timeout=5); d.done(); assert dict(heard='Press Bold') in all_(out)
def nobody(*a): raise OSError
out = queue.Queue(); V['Dictation'](out.put, nobody); assert all_(out) == [dict(ended='nohelper')]
swift = (here / 'microphone/main.swift').read_text(); assert 'request.requiresOnDeviceRecognition = true' in swift and swift.count('supportsOnDeviceRecognition') >= 3 and 'URLSession' not in swift
app = here / 'microphone/DENBOX Microphone.app'; info = plistlib.loads((app / 'Contents/Info.plist').read_bytes()); assert info['NSSpeechRecognitionUsageDescription'] and subprocess.run(['codesign', '--verify', '--strict', app], capture_output=True).returncode == 0
src = (here / 'studio.py').read_text(); part = src[src.index('def dictate():'):src.index('def talkheard(')]; assert 'agent.start' not in part and 'compdraft' in part   # words become a draft and nothing else
print('ok   a dictated task: words as they come, one text, every way it can end, and nothing starts by itself')
order = lambda t: V_['order'](t, lambda: [dict(name=n, bundle=n) for n in ('Calculator', 'Notes', 'Numbers', 'Logic Pro', 'Xcode', 'Slack')]); V_ = runpy.run_path(str(here / 'compcontrol.py'))
for t in ('Multiply 24 by 7 in Calculator', 'Open Notes and write “Hi”', 'In Notes, write a list', 'Type “Hi” in Notes', 'Write “Hi” in Notes', 'Click Bold in Notes', 'What is 24 times 7 in Calculator'): assert order(t) and V_['certain'](t), t
for t in ('Write a cover letter that mentions my experience with Logic Pro', 'Make a list of the pros and cons of tracking work in Slack', 'Create a plan for learning to sort in Numbers', 'Find me arguments against using Slack'): assert not order(t) or not V_['certain'](t), t   # asked first: nothing is opened or read before
for t in ('Show me how to sort a column in Numbers', 'Do I need a licence to develop in Xcode?', 'Do formulas work the same way in Numbers?'): assert not order(t), t
body = src[src.index('def compturn('):src.index('def compgo(')]; assert body.index("task.get('sure') is False") < body.index('compstart(')
print('ok   a sentence that could also be a message is asked about before any app is opened or read')
print('PASS compcontrol')
