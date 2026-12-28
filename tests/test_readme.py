"""The read-me in the disk image says of the signature what is true of the app beside it. The lines of package/build.command that write and compare it are run
as they stand, with a real app that is signed ad hoc and stand-ins for codesign and xcrun where a Developer ID would be needed. A real one was not tried."""
import os, pathlib, plistlib, re, shutil, subprocess, sys, tempfile
here = pathlib.Path(__file__).resolve().parents[1]; build = (here / 'package/build.command').read_text(); failed = 0
def check(name, ok, why=''):
    global failed; failed += not ok; print('ok  ' if ok else 'FAIL', name, '' if ok else '| %s' % str(why)[:400])
NAME = 'Developer ID Application: Example (TEAM000000)'; HEAD = 'DENBOX AI 9.8.7 for Apple silicon Macs'
SAYS = {'unsigned': 'not signed with an Apple Developer ID and not notarized', 'signed': 'signed with an Apple Developer ID, but not notarized', 'notarized': 'signed with an Apple Developer ID and notarized by Apple'}
def shell(lines, cwd=here, path=None, **env):
    """Lines of the build, in zsh with the build's own settings."""
    e = {'PATH': (str(path) + ':' if path else '') + '/usr/bin:/bin', 'HOME': str(t), 'TMPDIR': str(t), **env}
    return subprocess.run(['/bin/zsh', '-f', '-c', 'set -eu\nPY=$1; T=$2; V=9.8.7; D=$T/image.dmg; CHECK=$T/check\n' + lines, 'build', sys.executable, str(t)], cwd=cwd, env=e, capture_output=True, text=True)
with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t).resolve(); out = t / 'READ ME FIRST.txt'; image = t / 'image.dmg'; app = t / 'check/DENBOX AI.app'
    a = build.index('D="dist/DENBOX-AI-$V'); a = build.index('\n', a) + 1; writes = build[a:build.index('"$PY" -I package/background.py', a)]; made = {}
    for kind, env in (('unsigned', {}), ('unsigned', {'DENBOX_NOTARY_PROFILE': 'example'}), ('signed', {'DENBOX_SIGN_ID': NAME}), ('notarized', {'DENBOX_SIGN_ID': NAME, 'DENBOX_NOTARY_PROFILE': 'example'})):
        out.unlink(missing_ok=True); r = shell(writes, **env); made[kind] = got = out.read_text() if out.exists() else ''; flat = ' '.join(got.split())
        check('%s, with %s: the read-me says so and nothing else' % (kind, ' and '.join(env) or 'neither variable'), r.returncode == 0 and [k for k, s in SAYS.items() if s in flat] == [kind], (r.stderr, re.findall(r'SIGNING.*\n.*', got)))
        check('  one heading, the version, and the other parts are there', re.findall(r'^SIGNING.*$', got, re.M) == ['SIGNING'] and got.startswith(HEAD) and all('\n\n%s\n' % h in got for h in ('INSTALL', 'YOUR DATA', 'PROBLEMS')) and max(map(len, got.splitlines())) <= 105, got[:300])
        check('  Open Anyway is named only where macOS refuses the app', ('Open Anyway' in flat) == (kind != 'notarized'), flat)
    # the comparison with the app copied out of the image
    after = [l for l in build.splitlines() if l.startswith('"$PY" -I package/readme.py check ')]
    check('the finished image is compared before the build goes on', len(after) == 1 and build.index('hdiutil attach') < build.index(after[0]) < build.index('echo "Built dist/'), after)
    if after:
        (app / 'Contents/MacOS').mkdir(parents=True); shutil.copy('/usr/bin/true', app / 'Contents/MacOS/x'); (app / 'Contents/Info.plist').write_bytes(plistlib.dumps({'CFBundleExecutable': 'x', 'CFBundleIdentifier': 'local.example', 'CFBundlePackageType': 'APPL'}))
        subprocess.run(['/usr/bin/codesign', '--force', '--sign', '-', str(app)], check=True, capture_output=True)
        def compare(text, path=None):
            image.write_text('image'); (t / 'check/READ ME FIRST.txt').write_text(text); r = shell(after[0] + '\necho goes on\n', path=path); return r.returncode == 0 and 'goes on' in r.stdout and image.exists(), r.returncode == 1 and 'goes on' not in r.stdout and not image.exists(), r
        def tools(signature, ticket):
            d = pathlib.Path(tempfile.mkdtemp(dir=t))
            for n, body in (('codesign', 'echo "%s" >&2' % signature), ('xcrun', '[ "$1 $2" = "stapler validate" ] && exit %d; exit 9' % (not ticket))): (d / n).write_text('#!/bin/sh\n%s\n' % body); (d / n).chmod(0o755)
            return d
        for real, path in (('unsigned', None), ('signed', tools('Authority=' + NAME, False)), ('notarized', tools('Authority=' + NAME, True))):
            for kind, text in made.items(): goes, stops, r = compare(text, path); check('an app that is %s, a read-me for %s: %s' % (real, kind, 'goes on' if real == kind else 'stops, and the image is removed'), goes if real == kind else stops, r)
        check('another certificate stops the build', compare(made['signed'], tools('Authority=Apple Development: Example', False))[1]); shutil.rmtree(app / 'Contents/_CodeSignature'); (app / 'Contents/MacOS/x').write_bytes(b'x')
        check('an app without a signature stops the build', compare(made['unsigned'])[1])
print('PASS the read-me says what the signature is' if not failed else '%d FAILED' % failed); sys.exit(bool(failed))
