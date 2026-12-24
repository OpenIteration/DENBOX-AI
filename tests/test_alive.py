"""The robot on the start page: what he says, what the shared part may contain, what the page carries, and (tests/test_alive.mjs) how he behaves."""
import base64, json, pathlib, re, subprocess, sys
R = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R)); A = R/'alive'
import characters
JSC = '/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc'
show = subprocess.run([JSC, '-m', '-e', f"import('{A}/lines.mjs').then(m=>print(JSON.stringify(m.lines)))"], capture_output=True, text=True, timeout=60)
lines = json.loads(show.stdout); assert len(lines) >= 60, len(lines)
idle = [l for l in lines if not l.get('on')]; assert len(idle) >= 60, len(idle)
for l in lines:
    t = l['text']; site = l['where'] != 'app'; assert l['where'] in ('app', 'website', 'both') and set(l) <= {'where', 'act', 'on', 'text', 'ask', 'when', 'rare'}, l
    assert len(t) <= (60 if site else 64), (len(t), t); assert '"' not in t and "'" not in t and t == t.strip(), t
    if site: assert not l.get('ask') and not re.search(r'\b(chat|conversation|message box|model|Mac|Windows|PC)\b', t, re.I), t
    if l.get('ask'): assert len(l['ask']) <= 120 and l['where'] == 'app', l
seen = [(l['text'], w) for l in lines for w in (('app', 'website') if l['where'] == 'both' else (l['where'],))]; assert len(seen) == len(set(seen)), 'one sentence twice'
# No sentence guesses about somebody (feelings, body, religion, family, place), claims to see, hear or know, is sexual, or makes leaving hard
NEVER = r'''\b(sad|lonely|alone|tired|angry|depress\w*|stress\w*|anxious|happy you|you look|you seem|you sound|you are|you’re|your (body|weight|face|hair|skin|voice|wife|husband|mother|father|mum|mom|dad|kids?|child\w*|partner|family|boss|god|church|prayer|city|country|home|house|street|room)|fat|thin|diet|sexy|hot|kiss|naked|bed with|god|pray\w*|christmas|easter|ramadan|hanukkah|jesus|allah
|i (can )?(see|hear|know that you|watch|saw|heard|noticed)|listening|camera|microphone|don’t (go|leave)|stay( with me)?|miss(ed)? you|leaving|come back|without you|please|streak|points|score|reward|every day|again tomorrow)\b'''.replace('\n', '')
for l in lines:
    hit = re.search(NEVER, l['text'], re.I); assert not hit, (hit[0], l['text'])
fits = lambda l, where: l['where'] in (where, 'both') and not l.get('when') and not l.get('on') and not l.get('rare')
assert sum(fits(l, 'app') for l in lines) >= 30 and sum(fits(l, 'website') for l in lines) >= 20
# The shared part: no network, nothing stored, no text of anybody, no ties to this app
WORDS = r'\b(fetch|XMLHttpRequest|WebSocket|EventSource|sendBeacon|eval|Function|localStorage|sessionStorage|indexedDB|cookie|innerHTML|outerHTML|insertAdjacentHTML|write|open|location|Image)\b|\.src\b|https?:|console\.'
for f in sorted(A.glob('*.mjs')):
    s = f.read_text(); assert not re.search(WORDS, s), (f.name, re.search(WORDS, s)[0]); assert not re.search(r'e\.code\b|target\.value|textContent|innerText|DENBOX', s), f.name
    assert all(re.fullmatch(r"import \{ [\w, ]+ \} from '\./\w+\.mjs';", x) for x in s.splitlines() if x.startswith('import')), f.name
hands = (A/'hands.mjs').read_text(); assert re.findall(r'e\.key\b', hands) == ['e.key'] and 'kindOf(e.key)' in hands      # a key goes nowhere but into kindOf
glb = (A/'denbo.glb').read_bytes(); assert glb[:4] == b'glTF' and len(glb) < 700_000
head = json.loads(glb[20:20+int.from_bytes(glb[12:16], 'little')]); clips = {a['name'] for a in head['animations']}
assert {'unfold', 'wave', 'tilt', 'stretch', 'giggle', 'belly', 'brush', 'dance', 'doze', 'wake'} <= clips and 'uri' not in head['buffers'][0], clips
# The page: his model and sounds are data that is never run, and the rules for the page are as strict as before
page = (R/'built.html').read_text()
for i, n in (('denboModel', 'denbo.glb'), ('denboSounds', 'denbo-sounds.m4a')): assert f'<script type="application/octet-stream" id="{i}">'+base64.b64encode((A/n).read_bytes()).decode()+'</script>' in page, 'run bundle.py: '+n
rules = re.search(r'http-equiv="Content-Security-Policy" content="([^"]*)"', page)[1]; assert "'unsafe-eval'" not in rules and "'wasm-unsafe-eval'" not in rules and rules.startswith("default-src 'none'") and 'connect-src' not in rules and 'http' not in rules, rules[-200:]
c = characters.CHOICES; assert [c[k][2] for k in ('alive', 'chatter', 'sounds')] == ['Lively', 'On', 'Off'] and 'Still' in c['alive'][1]
run = subprocess.run([JSC, '-m', str(R/'tests/test_alive.mjs'), '--', str(R)], capture_output=True, text=True, timeout=300)
assert 'DONE alive' in run.stdout and 'FAIL' not in run.stdout, run.stdout[-3000:]+run.stderr[-2000:]
print(f'PASS alive: {len(lines)} lines keep the rules, {len(clips)} gestures, model {len(glb):,} bytes; growing pauses, no line twice in a row, dozing, keys only by kind, joints inside their limits, no motion in six quiet modes, when hidden, covered or without WebGL2')
