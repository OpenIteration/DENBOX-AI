"""Stops a build that holds a library, program or font which says that it is under the GPL, or that is known to be.

    python3 -I package/gpl.py <folder>          for example build/runtime or the finished app. Reads only.

0.16.0 to 0.16.2 contained such libraries inside opencv-python, and nothing in the build noticed (docs/DEPENDENCIES.md). It looks at the files themselves:
at what a library says in its own text (FFmpeg: "license: GPL version 3 or later", "--enable-gpl"), at names of libraries that say nothing (x264), at fonts,
and at the licence a Python package declares or brings along. The LGPL is not meant here. Not found: a library that says nothing and is not in KNOWN, what is packed
(.woff, .zip), and program code in Python. This is a net, not a review."""
import pathlib, re, sys
from email.parser import HeaderParser
MACHO = (b'\xcf\xfa\xed\xfe', b'\xce\xfa\xed\xfe', b'\xca\xfe\xba\xbe', b'\xca\xfe\xba\xbf'); FONTS = ('.pfb', '.afm', '.pfm', '.ttf', '.otf', '.ttc', '.woff', '.woff2'); CODE = ('.dylib', '.so', '.a', '.o', '.dll', '.exe')
KNOWN = re.compile(r'(?i)^lib(x264|x265|vidstab|rubberband|postproc|xvidcore|dvdcss|dvdread|dvdnav|cdio|fftw3?|gsl|readline)(?![a-z])')
SAYS = re.compile(rb'(?i)--enable-gpl|(?<![a-z])a?gpl ?v ?[23](?![0-9a-z])|(?<![a-z])a?gpl-[23]\.0(?![0-9])|(?<![a-z])(?:gnu )?a?gpl,? version [23]|(?<!lesser )(?<!library )general public licen[sc]e')
DECLARED = re.compile(r'(?i)(?<![a-z])a?gpl|(?<!lesser )(?<!library )general public licen[sc]e')

TITLE = re.compile(rb'(?i)\s*(?:gnu )?(?:affero )?general public licen[sc]e')   # how the text of the licence itself begins


def found(folder):
    """[(file, what it says)]"""
    folder, out = pathlib.Path(folder), []
    for p in sorted(folder.rglob('*')):
        if p.is_symlink() or not p.is_file(): continue
        name, rel = p.name.lower(), str(p.relative_to(folder))
        if name.endswith(('.dylib', '.so')) and KNOWN.match(name): out.append((rel, 'known to be under the GPL')); continue
        if name == 'metadata' and p.parent.name.endswith('.dist-info') or name == 'pkg-info':
            m = HeaderParser().parsestr(p.read_text('utf-8', 'replace')); says = [m.get('License-Expression') or '', *(m.get('License') or '').strip().splitlines()[:1], *(c for c in m.get_all('Classifier') or [] if c.startswith('License'))]
            out += [(rel, 'declares ' + s.strip()[:80]) for s in says if DECLARED.search(s)][:1]; continue
        if name.startswith(('licen', 'copying')) and '.dist-info/' in rel:
            if TITLE.match(p.read_bytes()[:400]): out.append((rel, 'is the text of the GPL'))
            continue
        with open(p, 'rb') as r:
            if not (name.endswith(CODE + FONTS) or r.read(4) in MACHO): continue
            r.seek(0); b = r.read(); b += b.replace(b'\0', b'') if name.endswith(FONTS) else b''; low = b.lower()   # names in fonts are often UTF-16
        hit = SAYS.search(re.sub(rb'\s+', b' ', b)) if b'gpl' in low or b'general' in low and b'licen' in low else None
        if hit: out.append((rel, 'says ' + hit.group().decode('latin1')))
    return out


if __name__ == '__main__':
    if len(sys.argv) != 2 or not pathlib.Path(sys.argv[1]).is_dir(): sys.exit('Usage: gpl.py <folder>')
    bad = found(sys.argv[1])
    for f, why in bad: print('GPL: %s (%s)' % (f, why))
    print('%d files under the GPL in %s' % (len(bad), sys.argv[1]) if bad else 'No library, font or package that says it is under the GPL'); sys.exit(bool(bad))
