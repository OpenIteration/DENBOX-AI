"""Inspects a built disk image the way a customer receives it, then starts the app from a copy in a temporary
folder with its own empty data folder and the network denied. Nothing is installed; the real profile is not used.
Usage: inspect_image.py <image.dmg> [--launch]. Not part of the regression: it needs a built image."""
import hashlib, json, os, pathlib, plistlib, re, shutil, signal, sqlite3, subprocess, sys, tempfile, time
dmg = pathlib.Path(sys.argv[1]).resolve(); launch = '--launch' in sys.argv
results = []
def check(name, ok, detail=''):
    results.append((name, bool(ok), str(detail)[:500])); print(('PASS  ' if ok else 'FAIL  ') + name + ('' if ok else ' | ' + str(detail)[:500]), flush=True)
def note(text): print('NOTE  ' + text, flush=True)
def sh(*a, **k): return subprocess.run(a, capture_output=True, text=True, **k)
T = pathlib.Path(tempfile.mkdtemp(prefix='DENBOXImage.'))
mnt = T / 'mnt'; mnt.mkdir()
home = pathlib.Path.home()
try:
    # 1. the image file
    side = pathlib.Path(str(dmg) + '.sha256')
    digest = hashlib.sha256(dmg.read_bytes()).hexdigest()
    check('image: SHA-256 file beside it matches', side.is_file() and side.read_text().split()[0] == digest, digest)
    check('image: name carries version and architecture', re.fullmatch(r'DENBOX-AI-\d+\.\d+\.\d+-macOS-arm64\.dmg', dmg.name), dmg.name)
    version = dmg.name.split('-')[2]
    check('image: hdiutil verify', sh('hdiutil', 'verify', '-quiet', str(dmg)).returncode == 0)
    bom = pathlib.Path(str(dmg)[:-4] + '.cdx.json')
    check('image: bill of materials beside it parses and lists components', bom.is_file() and len(json.loads(bom.read_text()).get('components', [])) > 50)
    r = sh('hdiutil', 'attach', '-quiet', '-nobrowse', '-readonly', '-mountpoint', str(mnt), str(dmg))
    check('image: mounts read-only', r.returncode == 0, r.stderr)
    names = sorted(p.name for p in mnt.iterdir())
    apps = mnt / 'Applications'
    check('image: holds the app, an Applications shortcut and the read-me', 'DENBOX AI.app' in names and apps.is_symlink() and os.readlink(apps) == '/Applications' and any('READ ME' in n for n in names), names)
    check('image: has a background picture', any(n.startswith('.background') for n in names), names)
    stray = [n for n in names if n not in ('DENBOX AI.app', 'Applications', '.background', '.background.tiff', '.DS_Store', '.VolumeIcon.icns', '.fseventsd', '.Trashes') and 'READ ME' not in n]
    check('image: nothing unexpected at the top level', not stray, stray)
    place = T / 'Some Folder With Spaces'; place.mkdir()
    app = place / 'DENBOX AI.app'
    check('copy out of the image (as dragging would)', sh('ditto', str(mnt / 'DENBOX AI.app'), str(app)).returncode == 0)
    sh('hdiutil', 'detach', '-quiet', str(mnt))
    # 2. the bundle
    info = plistlib.loads((app / 'Contents/Info.plist').read_bytes())
    check('bundle: identifier, version and build number', info.get('CFBundleIdentifier') == 'local.denbox.ai' and info.get('CFBundleShortVersionString') == version and info.get('CFBundleVersion'), {k: info.get(k) for k in ('CFBundleIdentifier', 'CFBundleShortVersionString', 'CFBundleVersion')})
    check('bundle: minimum macOS 14 and Apple silicon only', str(info.get('LSMinimumSystemVersion', '')).startswith('14') and info.get('LSArchitecturePriority', ['arm64']) == ['arm64'], info.get('LSMinimumSystemVersion'))
    icon = app / 'Contents/Resources' / (info.get('CFBundleIconFile', '') + ('' if str(info.get('CFBundleIconFile', '')).endswith('.icns') else '.icns'))
    check('bundle: icon file present with a 1024-pixel picture', icon.is_file() and b'ic10' in icon.read_bytes(), icon.name)
    exe = app / 'Contents/MacOS' / info['CFBundleExecutable']
    check('bundle: main program is arm64', 'arm64' in sh('lipo', '-archs', str(exe)).stdout)
    closed = [str(f.relative_to(app)) for f in [app, *app.rglob('*')] if not f.is_symlink() and (f.stat().st_mode & (0o055 if f.is_dir() else 0o044)) != (0o055 if f.is_dir() else 0o044)]
    check('bundle: every account of the Mac can read all of it', not closed, '%d: %s' % (len(closed), closed[:5]))
    texts = {}
    for pl in [app / 'Contents/Info.plist'] + sorted((app / 'Contents/Resources/denbox').glob('*/*.app/Contents/Info.plist')):
        d = plistlib.loads(pl.read_bytes())
        for k in d:
            if k.endswith('UsageDescription'): texts[pl.parts[-3] + ': ' + k] = str(d[k])
    check('bundle: every permission text (main app and its helper apps) is a real sentence', texts and all(len(v) > 30 for v in texts.values()), texts)
    for k, v in sorted(texts.items()): note('permission text, ' + k + ': ' + v[:160])
    asked = {k.split(': ')[1] for k in texts}
    check('bundle: asks only for microphone, automation, accessibility-related or screen access, nothing else', asked <= {'NSMicrophoneUsageDescription', 'NSAppleEventsUsageDescription', 'NSSpeechRecognitionUsageDescription', 'NSScreenCaptureUsageDescription', 'NSCameraUsageDescription'}, asked)
    check('bundle: strict signature check passes (ad hoc or Developer ID)', sh('codesign', '--verify', '--strict', '--deep', str(app)).returncode == 0)
    sig = sh('codesign', '-dv', str(app)).stderr
    signed = 'Authority=Developer ID' in sh('codesign', '-dvv', str(app)).stderr
    note('signature: ' + ('Developer ID' if signed else 'ad hoc only (release blocker: needs the owner\'s Developer ID)'))
    gate = sh('spctl', '-a', '-t', 'exec', '-vv', str(app)); note('Gatekeeper assessment: ' + (gate.stderr.strip().splitlines() or ['?'])[0].split(': ')[-1])
    # every Mach-O file: architecture and what it links to
    macho, wrongarch, outside = 0, [], {}
    for f in app.rglob('*'):
        if f.is_symlink() or not f.is_file(): continue
        with open(f, 'rb') as h: magic = h.read(4)
        if magic not in (b'\xcf\xfa\xed\xfe', b'\xca\xfe\xba\xbe', b'\xca\xfe\xba\xbf'): continue
        macho += 1
        if 'arm64' not in sh('lipo', '-archs', str(f)).stdout: wrongarch.append(str(f.relative_to(app)))
        own = sh('otool', '-D', str(f)).stdout.splitlines()[1:]
        for line in sh('otool', '-L', str(f)).stdout.splitlines()[1:]:
            if not line.startswith('\t'): continue      # a per-architecture heading, not a library
            dep = line.strip().split(' (')[0]
            if dep in [o.strip() for o in own]: continue      # the library's own name, not something it needs
            if dep.startswith(('@rpath', '@loader_path', '@executable_path', '/usr/lib/', '/System/Library/')): continue
            outside.setdefault(dep, []).append(str(f.relative_to(app)))
    check('bundle: all %d compiled files include arm64' % macho, macho > 50 and not wrongarch, wrongarch[:5])
    # A library's own install name is listed first by otool; only names that point outside the app as a dependency matter.
    real = outside
    check('bundle: no compiled file needs a library from Homebrew, the developer folder or elsewhere', not real, {d: v[:2] for d, v in list(real.items())[:5]})
    # text files must not point at the developer's folders
    hits = {}
    needle = str(home).encode()
    for f in app.rglob('*'):
        if f.is_symlink() or not f.is_file() or f.stat().st_size > 30_000_000: continue
        if needle in f.read_bytes(): hits.setdefault(f.suffix or 'none', []).append(str(f.relative_to(app)))
    code = {k: v for k, v in hits.items() if k not in ('.pyc',)}
    check('bundle: no file names the developer\'s home folder', not hits, {k: (len(v), v[:2]) for k, v in hits.items()})
    den = app / 'Contents/Resources/denbox'
    devonly = [p.name for p in den.iterdir() if p.name in ('tests', '.engineering', '.git', 'context', 'CLAUDE.md', 'CONTINUITY.md', 'studio.py', 'stage.py') or p.name.startswith('test_')]
    check('bundle: no tests, notes or development-only files inside', not devonly, devonly)
    src = pathlib.Path(__file__).resolve().parents[3]
    same = all((den / n).read_bytes() == (src / n).read_bytes() for n in ('release.py', 'models.py', 'attachments.py', 'built.html', 'health.py'))
    check('bundle: program files equal this branch', same)
    py = app / 'Contents/Resources/runtime/bin/python3'
    r = sh(str(py), '-I', '-c', 'import sys,mlx.core,mlx_lm,huggingface_hub,PIL,pypdf,objc,WebKit;print(sys.prefix)', env={'PATH': '/usr/bin:/bin', 'HOME': str(T)})
    check('bundle: its own Python imports the main libraries with an empty environment, from inside the copy', r.returncode == 0 and str(app) in r.stdout, r.stderr[-300:] + r.stdout)
    if launch:
        # 3. start it: own data folder, no extras folder, network denied, no dialogs
        data = T / 'data'; none = T / 'no-extras'
        real_dirs = [home / 'Library/Application Support/DENBOX AI', home / 'Library/Application Support/HarborLocal']
        def stamp(): return {str(d): (d.exists(), d.stat().st_mtime if d.exists() else 0, sorted(os.listdir(d)) if d.exists() else []) for d in real_dirs}
        before = stamp()
        web = [home / 'Library/WebKit/local.denbox.ai', home / 'Library/Caches/local.denbox.ai', home / 'Library/HTTPStorages/local.denbox.ai', home / 'Library/Saved Application State/local.denbox.ai.savedState']
        web_before = {str(w): w.exists() for w in web}
        env = dict(os.environ, DENBOX_HOME=str(data), DENBOX_RUNTIME=str(none), DENBOX_HEADLESS='1')
        profile = '(version 1)(allow default)(deny network*)(allow network* (local unix))'
        def start():
            return subprocess.Popen(['/usr/bin/sandbox-exec', '-p', profile, str(exe)], env=env, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        def wait_up(p, seconds=40):
            t = time.time()
            while time.time() - t < seconds:
                if p.poll() is not None: return False
                if (data / 'app.log').exists() and list(data.glob('*.db')) + list(data.glob('*.sqlite*')): return True
                time.sleep(0.25)
            return False
        def stop(p):
            # Ends only the process group started here. A menu Quit cannot be sent without controlling the screen,
            # so this is the abrupt kind of ending (as "kill" or a forced log-out would be), not a clean quit.
            os.killpg(p.pid, signal.SIGTERM)
            try: p.wait(timeout=10); return 'terminated'
            except subprocess.TimeoutExpired: os.killpg(p.pid, signal.SIGKILL); p.wait(); return 'killed'
        t0 = time.time(); p = start(); up = wait_up(p); first = time.time() - t0
        check('launch: starts from the copied app with an empty data folder and no network (%.1f s to data created)' % first, up, (data / 'app.log').read_text()[-400:] if (data / 'app.log').exists() else 'no log')
        time.sleep(8)
        check('launch: still running after 8 more seconds', p.poll() is None, p.poll())
        log = (data / 'app.log').read_text() if (data / 'app.log').exists() else ''
        check('launch: log has no Python error', 'Traceback' not in log, log[-600:])
        links = {l.name: os.readlink(l) for l in data.iterdir() if l.is_symlink()}
        check('launch: every link in the data folder leads into the copied app (none to a development or Harbor folder)', links and all(os.path.realpath(v).startswith(os.path.realpath(app)) for v in links.values()), {k: v for k, v in links.items() if not os.path.realpath(v).startswith(os.path.realpath(app))})
        mode = oct(data.stat().st_mode & 0o777); check('launch: data folder is private to the user', mode == '0o700', mode)
        dbs = list(data.glob('*.db')) + list(data.glob('*.sqlite*'))
        how = stop(p)
        check('shutdown: the app ends within 10 s of a terminate signal', how == 'terminated', how)
        left = sh('pgrep', '-f', str(app)).stdout.split()
        check('shutdown: no process from the copy is left behind', not left, left)
        sess = data / 'session.json'
        check('shutdown: a terminate signal ends the packaged app cleanly (recorded as a clean end)', sess.exists() and json.loads(sess.read_text()).get('clean') is True, sess.read_text()[:200] if sess.exists() else 'no session.json')
        # put a chat in, start again, it must still be there
        if dbs:
            db = sqlite3.connect(dbs[0]); 
            try:
                db.execute("insert into rooms(title) values('Synthetic chat kept across restarts')"); db.commit(); planted = True
            except Exception as e: planted = False; note('could not plant a chat: %s' % e)
            db.close()
        p = start(); up2 = wait_up(p, 30); time.sleep(5)
        check('second start: runs again on the same data folder', up2 and p.poll() is None)
        ev = (data / 'health.jsonl').read_text() if (data / 'health.jsonl').exists() else ''
        check('second start: the clean ending is not counted as a crash', 'abnormal_end' not in ev, ev[-300:])
        os.killpg(p.pid, signal.SIGKILL); p.wait()      # the kind of ending nothing can prepare for
        check('forced kill: recorded as not clean', json.loads(sess.read_text()).get('clean') is False, sess.read_text()[:200])
        p = start(); up3 = wait_up(p, 30); time.sleep(4)
        ev = (data / 'health.jsonl').read_text() if (data / 'health.jsonl').exists() else ''
        check('third start: the forced kill was noticed and recorded, and the app runs', up3 and p.poll() is None and 'abnormal_end' in ev, ev[-300:])
        how2 = stop(p)
        if dbs and planted:
            db = sqlite3.connect(dbs[0]); n = db.execute("select count(*) from rooms where title='Synthetic chat kept across restarts'").fetchone()[0]; db.close()
            check('second start: the chat from before is still there', n == 1, n)
        log = (data / 'app.log').read_text()
        check('after three starts: log still has no Python error', 'Traceback' not in log, log[-600:])
        check('the real profile folders were not touched', stamp() == before, 'changed')
        made = [str(w) for w in web if w.exists() and not web_before[str(w)]]
        for w in made:
            shutil.rmtree(w, ignore_errors=True)
        note('macOS created and this tool removed: ' + (', '.join(made) if made else 'nothing outside the temporary folder'))
        note('log tail: ' + ' / '.join(log.strip().splitlines()[-4:])[:500])
finally:
    sh('hdiutil', 'detach', '-quiet', str(mnt))
    shutil.rmtree(T, ignore_errors=True)
bad = sum(1 for _, ok, _ in results if not ok)
print('\nimage inspection: %d passed, %d failed, %d total' % (len(results) - bad, bad, len(results)))
sys.exit(1 if bad else 0)
