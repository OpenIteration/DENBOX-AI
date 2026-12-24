"""What VoiceOver gets: the accessibility tree of one program, in reading order. Reads only the program with this number, asks macOS for no permission."""
import ctypes, objc, sys, time
_g = {}
_b = objc.loadBundle('HIServices', _g, bundle_path='/System/Library/Frameworks/ApplicationServices.framework')
objc.loadBundleFunctions(_b, _g, [('AXUIElementCreateApplication', b'@i'), ('AXUIElementCopyAttributeValue', b'i@@o^@'), ('AXIsProcessTrusted', b'Z')])
def get(e, name):
    err, v = _g['AXUIElementCopyAttributeValue'](e, name, None); return v if not err else None
def walk(e, depth=0, out=None):
    out = [] if out is None else out; role = str(get(e, 'AXRole') or '')
    if role == 'AXMenuBar': return out
    name = str(get(e, 'AXTitle') or get(e, 'AXDescription') or ''); value = get(e, 'AXValue'); value = '' if value is None or role in ('AXGroup', 'AXWebArea') else str(value)
    out.append(dict(depth=depth, role=role, kind=str(get(e, 'AXSubrole') or ''), name=name, value=value[:200], help=str(get(e, 'AXHelp') or ''), enabled=get(e, 'AXEnabled')))
    for c in get(e, 'AXChildren') or []: walk(c, depth + 1, out)
    return out
def read(pid):
    assert _g['AXIsProcessTrusted'](), 'This program may not read other programs. Nothing is asked.'
    app = _g['AXUIElementCreateApplication'](pid); tree = []
    for i in range(40):       # WebKit makes the tree when somebody asks for it the first time
        tree = [x for w in get(app, 'AXWindows') or [] for x in walk(w)]
        if any(x['role'] == 'AXWebArea' for x in tree) and len(tree) > 40: break
        time.sleep(.25)
    f = get(app, 'AXFocusedUIElement'); return tree, (str(get(f, 'AXRole')), str(get(f, 'AXTitle') or get(f, 'AXDescription') or '')) if f is not None else None
if __name__ == '__main__':
    t, f = read(int(sys.argv[1])); print(f); [print('  ' * x['depth'], x['role'], repr(x['name']), repr(x['value'])) for x in t]
