"""The app's icon is Denbo, everywhere the same. test_icon.py: the files here and the page. test_icon.py APP: a finished app as well, and what macOS shows for it (package/build.command does this)."""
import base64, pathlib, plistlib, subprocess, sys, tempfile
import numpy
from PIL import Image
R = pathlib.Path(__file__).resolve().parents[1]; SIZES = (16, 32, 128, 256, 512)
def inside(icns):       # every picture of an .icns file, by name
    with tempfile.TemporaryDirectory() as t:
        d = pathlib.Path(t, 'x.iconset'); subprocess.run(['/usr/bin/iconutil', '-c', 'iconset', '-o', d, icns], check=True, capture_output=True); return {f.name: Image.open(f).convert('RGBA').copy() for f in d.glob('*.png')}
def far(a, b):          # how different two pictures look, 0 to 255, where both are solid: at the soft edge iconutil itself rounds the small ones
    a, b = (numpy.asarray(i.convert('RGBA')).astype(float) for i in (a, b))
    if a.shape != b.shape or numpy.abs(a[..., 3] - b[..., 3]).max() > 3: return 255
    on = a[..., 3] > 250; return numpy.abs(a - b)[on].mean()
def him(i):             # his yellow, his cyan eye, the graphite ground and nothing of the blue one before, clear corners
    p = numpy.asarray(i.convert('RGBA')).astype(int); r, g, b, a = (p[..., k] for k in range(4)); on = a > 200
    return ((r > 170) & (g > 110) & (b < 110) & on).mean() > .05 and ((r < 110) & (g > 130) & (b > 170) & on).any() and (on & (p[..., :3].max(-1) < 95) & (p[..., :3].max(-1) - p[..., :3].min(-1) < 32)).mean() > .15 and ((b > r + 60) & (b > g + 30) & (g < 130) & on).mean() < .03 and a[0, 0] == a[-1, -1] == 0
want = {}
for n in SIZES:
    for s in (1, 2): f = 'icon_%dx%d%s.png' % (n, n, '@2x' if s == 2 else ''); want[f] = Image.open(R/'Harbor.iconset'/f).convert('RGBA'); assert want[f].size == (n * s, n * s) and him(want[f]), f
# macOS 27 puts an icon that brings its own 16 or 32 pixel picture on a grey plate, smaller. Without these three it scales the next one, and he looks right at every size.
# The two helpers were signed with all ten and keep them: a new signature would cost the person the permission given to DENBOX Control.
PLATE = {'icon_16x16.png', 'icon_16x16@2x.png', 'icon_32x32.png'}
def same(icns, where, without=(PLATE,)):
    got = inside(icns); assert set(want) - set(got) in without and not set(got) - set(want), (where, set(want) ^ set(got)); bad = {f: round(far(got[f], want[f]), 2) for f in got if far(got[f], want[f]) > .6}; assert not bad, (where, bad)
same(R/'Harbor.icns', 'Harbor.icns')
assert 'data:image/png;base64,' + base64.b64encode((R/'Harbor.iconset/icon_128x128.png').read_bytes()).decode() in (R/'built.html').read_text(), 'run bundle.py'
for h in ('browser/DENBOX Browser', 'control/DENBOX Control'): same(R/(h + '.app/Contents/Resources/Harbor.icns'), h, (set(), PLATE))
for f in ('package/Info.plist', 'launcher/Info.plist'): assert '<string>Harbor.icns</string>' in (R/f).read_text(), f
said = 'the ten pictures, the seven of the app, the page, the browser window of the agent and DENBOX Control'
if len(sys.argv) > 1:
    app = pathlib.Path(sys.argv[1]).resolve(); info = plistlib.loads((app/'Contents/Info.plist').read_bytes()); assert info['CFBundleIconFile'] == 'Harbor.icns', info.get('CFBundleIconFile')
    for f in ('Contents/Resources/Harbor.icns', 'Contents/Resources/denbox/Harbor.icns'): assert (app/f).read_bytes() == (R/'Harbor.icns').read_bytes(), f
    import AppKit as A      # what Finder, the Dock and notifications are given
    icon = A.NSWorkspace.sharedWorkspace().iconForFile_(str(app)); shown = {}
    for n in (16, 32, 128, 512):
        rep = A.NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(None, n, n, 8, 4, True, False, A.NSDeviceRGBColorSpace, 0, 0)
        A.NSGraphicsContext.saveGraphicsState(); A.NSGraphicsContext.setCurrentContext_(A.NSGraphicsContext.graphicsContextWithBitmapImageRep_(rep)); icon.drawInRect_fromRect_operation_fraction_(((0, 0), (n, n)), ((0, 0), (0, 0)), A.NSCompositingOperationCopy, 1); A.NSGraphicsContext.restoreGraphicsState()
        with tempfile.NamedTemporaryFile(suffix='.png') as t: t.write(bytes(rep.representationUsingType_properties_(A.NSBitmapImageFileTypePNG, {}))); t.flush(); shown[n] = Image.open(t.name).convert('RGBA').copy()
        if len(sys.argv) > 2: shown[n].save(pathlib.Path(sys.argv[2], 'shown-%d.png' % n))
        assert him(shown[n]), ('macOS shows something else at', n)
    said += ', the finished app, and what macOS shows for it at 16, 32, 128 and 512'
print('PASS icon: Denbo in ' + said)
