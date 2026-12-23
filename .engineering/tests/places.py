"""Places in a picture, windows and monitors.
REAL: the helper presses drawn buttons of the MADE-UP app at many positions and sizes of its window on the monitor that is there, also partly outside it.
SIMULATED: other scale factors and a second monitor. For that the functions of control/main.swift that cut and mark the picture are taken from the source
as they are and get pictures and window frames made here. No display setting is changed, and nothing here proves how macOS itself behaves there.
Usage: places.py [rounds]"""
import contextlib, json, os, pathlib, re, runpy, subprocess, sys, tempfile, threading, time
os.chdir(pathlib.Path(__file__).resolve().parents[2]); P = pathlib.Path; ROUNDS = int(sys.argv[1]) if len(sys.argv) > 1 else 2; bad = 0
def check(name, ok, detail=''):
    global bad; print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' | ' + str(detail)[:900]), flush=True); bad += not ok
src = P('control/main.swift').read_text(); take = lambda name: re.search(r'^func %s\((?:[^\n]*\}$|.*?^\}$)' % name, src, re.M | re.S)[0]
SIM = 'import AppKit\n' + '\n'.join(take(n) for n in ('small', 'unlike', 'crop', 'shown')) + r'''
// A window of w x h points: grey, 1-point lines, a red place and a blue one 40 points to the right, drawn as a screen of k pixels per point would.
func window(_ w: Double, _ h: Double, _ k: Double, _ x: Double, _ y: Double, _ swapped: Bool = false) -> CGImage {
    let c = CGContext(data: nil, width: Int(w * k), height: Int(h * k), bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    c.scaleBy(x: Double(Int(w * k)) / w, y: Double(Int(h * k)) / h); c.setFillColor(CGColor(gray: 0.9, alpha: 1)); c.fill(CGRect(x: 0, y: 0, width: w, height: h)); c.setFillColor(CGColor(gray: 0.4, alpha: 1))
    for n in stride(from: 0.0, to: w, by: 50) { c.fill(CGRect(x: n, y: 0, width: 1, height: h)) }
    for (dx, red) in [(0.0, !swapped), (40.0, swapped)] { c.setFillColor(CGColor(red: red ? 1 : 0, green: 0, blue: red ? 0 : 1, alpha: 1)); c.fill(CGRect(x: x * w - 8 + dx, y: h - y * h - 8, width: 16, height: 16)) }
    return c.makeImage()!
}
func colour(_ i: CGImage, _ x: Int, _ y: Int) -> [Int] {   // from the top left
    var p = [UInt8](repeating: 0, count: 4); let c = CGContext(data: &p, width: 1, height: 1, bitsPerComponent: 8, bytesPerRow: 4, space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    c.draw(i, in: CGRect(x: -x, y: y - i.height + 1, width: i.width, height: i.height)); return p.prefix(3).map(Int.init)
}
var out: [[String: Any]] = []
let sizes = [(460.0, 540.0), (1728.0, 1117.0), (3008.0, 1692.0)], places = [(0.5, 0.5), (0.06, 0.05), (0.9, 0.95)]
for (w, h) in sizes { for want in [1.0, 1.25, 1.5, 2.0, 3.0] { for (x, y) in places {
    let k = min(want, 3200 / max(w, h)), f = CGRect(x: 0, y: 0, width: w, height: h), i = window(w, h, k, x, y), near = crop(i, x, y, f, 60, 40)!, pic = shown(i, x, y, f)!
    // the small cut has the place in its middle, whatever the scale; the picture for the owner has the ring around it and the place untouched in it
    let left = max(0, x * w - 160), top = max(0, y * h - 90), cx = Int((x * w - left) * Double(i.width) / w), cy = Int((y * h - top) * Double(i.height) / h), ring = colour(pic, cx - Int(17 * k), cy)
    let c = colour(near, near.width / 2, near.height / 2), m = colour(pic, cx, cy)
    let two = window(w, h, min(want == 1 ? 2 : 1, 3200 / max(w, h)), x, y), other = window(w, h, k, x, y, true)
    out.append(["w": w, "scale": want, "used": k, "x": x, "red": c[0] > 200 && c[2] < 60, "middle": m[0] > 200 && m[2] < 60, "ring": ring[0] > 150 && ring[1] < 90 && ring[2] < 90,
                "same": unlike(small(near), small(crop(two, x, y, f, 60, 40)!)), "changed": unlike(small(near), small(crop(other, x, y, f, 60, 40)!))])
} } }
print(String(data: try! JSONSerialization.data(withJSONObject: out), encoding: .utf8)!)
'''
with tempfile.TemporaryDirectory() as t:
    P(t, 'sim.swift').write_text(SIM); subprocess.run(['swiftc', '-swift-version', '5', t + '/sim.swift', '-o', t + '/sim'], check=True); v = json.loads(subprocess.run([t + '/sim'], check=True, capture_output=True, text=True).stdout); n = len(v)
    check('SIMULATED: at 1, 1.25, 1.5, 2 and 3 pixels per point, %d pictures: the cut has the place in its middle' % n, all(r['red'] for r in v), [r for r in v if not r['red']])
    check('SIMULATED: the picture for the owner shows the place in its ring', all(r['middle'] and r['ring'] for r in v), [r for r in v if not (r['middle'] and r['ring'])])
    check('SIMULATED: another thing at the place is noticed at every scale (limit 48)', all(r['changed'] >= 48 for r in v), sorted(r['changed'] for r in v)[:5])
    print('INFO SIMULATED: a window that goes to a monitor of another scale between the question and the press looks different by %d to %d of 255; from 48 on nothing is pressed. That was so in %d of %d' % (min(r['same'] for r in v), max(r['same'] for r in v), sum(r['same'] >= 48 for r in v), n))
    # ---- the real app on the real monitor
    import AppKit
    s = AppKit.NSScreen.screens(); size = s[0].frame().size; W, H = size.width, size.height; print('INFO monitors: ' + ', '.join('%d x %d points at %.1f' % (x.frame().size.width, x.frame().size.height, x.backingScaleFactor()) for x in s))
    C = runpy.run_path('control.py'); G = C['SHARED']['GATE']; made = runpy.run_path('tests/makeapp.py')['make'](t); log = P(t, 'app.log'); kids = []; stop = threading.Event(); pid = 0; lines = lambda: log.read_text().splitlines() if log.exists() else []
    w = C['Window'](lambda e: None, lambda path: kids.append(subprocess.Popen(['control/DENBOX Control.app/Contents/MacOS/DENBOX Control', path])))
    try:
        can = w.ask('status', stop)
        if not (can['access'] and can['screen']): raise SystemExit('BLOCKED: this program has no Accessibility or Screen Recording permission')
        c = C['Control'](w, stop, lambda **q: (True, False, ''), find=lambda n: dict(made)); c.gate = G['Gate'](stop, None, 1, actions=10 ** 6, seconds=10 ** 6); c.act('use_app', dict(app='Garden Notes')); pid = c.app['pid']; c.act('choose_menu', dict(menu='Plants > Open shed'))
        SPOTS = {'top left': (0, H - 480, 520, 440), 'top right': (W - 520, H - 480, 520, 440), 'bottom left': (0, 0, 520, 440), 'bottom right': (W - 520, 0, 520, 440), 'middle, wide': (200, 200, 1100, 620), 'middle, small': (W / 2 - 220, H / 2 - 200, 450, 400),
                 'half outside on the left': (-260, 300, 520, 440), 'half outside on the right': (W - 260, 300, 520, 440), 'partly below the lower edge': (500, -60, 520, 440), 'odd place and size': (333.5, 217.5, 611, 433)}
        good = wrong = none = 0; why = []
        for r in range(ROUNDS):
            for name, (x, y, a, b) in SPOTS.items():
                P(str(log) + '.new').write_text('%s %s %s %s' % (x, y, a, b)); os.replace(str(log) + '.new', str(log) + '.at'); time.sleep(.6)
                for what in ('Water', 'Harvest'):
                    c.gate.tried.clear(); c.gate.doubts.clear(); had = len(lines())
                    try: m = re.search(r'\[(\d+) spot "%s"' % what, c.act('read_picture', {})[0]); told = c.act('press', dict(number=m[1]))[0] if m else ''; e = '' if m else 'not found in the picture'
                    except C['Trouble'] as x_: e = str(x_)
                    did = lines()[had:]
                    if not did and not e: time.sleep(1.5); e = 'DENBOX said: ' + told.split('\n')[0][:200] + (' (it came later: %s)' % lines()[had:] if lines()[had:] else '')
                    good += did == ['drawn ' + what]; none += not did; wrong += bool(did) and did != ['drawn ' + what]
                    if did != ['drawn ' + what]: why.append((name, what, did, e))
        total = ROUNDS * len(SPOTS) * 2; print('INFO REAL: %d of %d presses reached the right drawn button, %d reached nothing, %d a wrong one; %s' % (good, total, none, wrong, why[:12]))
        check('REAL: no press reached another place than the one approved', wrong == 0, why); check('REAL: where nothing was pressed, a reason was given', all(e for *_, e in why), why); check('REAL: at every place that is on the monitor the right button was pressed', all(n.startswith(('half', 'partly')) for n, *_ in why), why)
    finally:
        w.close()
        for k in kids:
            with contextlib.suppress(OSError): k.kill()
        if pid:
            with contextlib.suppress(OSError): os.kill(pid, 15)
print(('FAIL' if bad else 'PASS') + ' places: positions and sizes on this monitor real; other scales simulated; a second monitor not tested'); sys.exit(bool(bad))
