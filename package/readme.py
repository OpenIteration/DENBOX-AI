"""The read-me of the disk image. package/READ ME FIRST.txt holds one paragraph about the signature for each kind of build; the image gets the one that is true.
readme.py write VERSION unsigned|signed|notarized FILE     writes the read-me for this kind of build
readme.py check VERSION APP FILE                           compares it with the signature the app really has; exit 1 if they differ"""
import pathlib, re, subprocess, sys

KINDS = ('unsigned', 'signed', 'notarized')
SOURCE = pathlib.Path(__file__).resolve().parent / 'READ ME FIRST.txt'


def text(version, kind, source=None):
    """The read-me with only the paragraph for this kind of build, under the heading SIGNING."""
    parts = (source or SOURCE.read_text()).split('\n\n'); found = [m[1] for p in parts if (m := re.match(r'SIGNING \((\w+)\)\n', p))]
    if kind not in KINDS or sorted(found) != sorted(KINDS): raise SystemExit('READ ME FIRST.txt needs one SIGNING paragraph each for %s; it has %s, asked for: %s' % (', '.join(KINDS), ', '.join(found) or 'none', kind))
    kept = [p for p in parts if not p.startswith('SIGNING (') or p.startswith('SIGNING (%s)\n' % kind)]
    return '\n\n'.join(kept).replace('SIGNING (%s)\n' % kind, 'SIGNING\n').replace('VERSION', version)


def actual(app):
    """What the app itself shows: an ad hoc signature, a Developer ID, or a Developer ID with Apple's ticket attached. Anything else is none of the three."""
    r = subprocess.run(['codesign', '-dvv', str(app)], capture_output=True, text=True); lines = r.stderr.splitlines()
    if r.returncode: return 'not readable: ' + r.stderr.strip()[-200:]
    if 'Signature=adhoc' in lines: return 'unsigned'
    if not any(l.startswith('Authority=Developer ID Application:') for l in lines): return 'signed by something else than a Developer ID'
    return 'notarized' if subprocess.run(['xcrun', 'stapler', 'validate', str(app)], capture_output=True).returncode == 0 else 'signed'


if __name__ == '__main__':
    if len(sys.argv) != 5 or sys.argv[1] not in ('write', 'check'): raise SystemExit(__doc__)
    if sys.argv[1] == 'write': pathlib.Path(sys.argv[4]).write_text(text(sys.argv[2], sys.argv[3]))
    else:
        kind = actual(sys.argv[3])
        if kind not in KINDS: raise SystemExit('The app is ' + kind)
        if pathlib.Path(sys.argv[4]).read_text() != text(sys.argv[2], kind): raise SystemExit('The app is %s, and the read-me says something else' % kind)
