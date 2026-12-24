"""Started by alivewin.zsh. Everything made up comes from tests/verify_firstrun.py; only the page and the measuring are different."""
import re, sys, time, os, pathlib, subprocess, json, threading, shutil
what = sys.argv[1]; P = pathlib.Path; src = P('verify_firstrun.py').read_text(); src = src[:src.index('def part(name)')]
if what == 'prepare':       # once, before the window is needed
    exec(src)
    s = P('stageapp.py').read_text(); a = 'window.orderBack_(None)'; assert s.count(a)
    s = s.replace(a, "window.makeKeyAndOrderFront_(None);app.activateIgnoringOtherApps_(True)")
    a = "  if action=='harness':\n"; assert s.count(a) == 1
    s = s.replace(a, a + """   if x.get('window')=='hide':app.hide_(None)
   if x.get('window')=='show':app.unhide_(None);app.activateIgnoringOtherApps_(True);window.makeKeyAndOrderFront_(None)
   if x.get('window')=='small':window.miniaturize_(None)
   if x.get('window')=='big':window.deminiaturize_(None);app.activateIgnoringOtherApps_(True);window.makeKeyAndOrderFront_(None)
   if x.get('ids'):print('IDS',os.getpid(),view._webProcessIdentifier(),view._gpuProcessIdentifier(),flush=True)
""")
    P('stageapp.py').write_text(s)
    compile(s, 'stageapp.py', 'exec'); sys.exit()
rows, asked, places, trees = [], lambda: [], [], {}; os.environ['DENBOX_AUTOSTART'] = '1'
def cpu(pid):
    t = subprocess.run(['ps', '-o', 'time=', '-p', str(pid)], capture_output=True, text=True).stdout.strip(); v = 0
    for x in t.split(':'): v = v * 60 + float(x or 0)
    return v
def memory(pid):
    t = subprocess.run(['footprint', '-p', str(pid)], capture_output=True, text=True).stdout; m = re.search(r'Footprint: ([\d.]+) (KB|MB|GB)', t); return float(m[1]) * dict(KB=1/1024, MB=1, GB=1024)[m[2]] if m else -1
def gpu(pids):      # what macOS counts for each program that uses the graphics chip, in seconds
    t = subprocess.run(['ioreg', '-r', '-c', 'AGXDeviceUserClient', '-d', '1', '-w', '0'], capture_output=True, text=True).stdout; total = 0
    for b in t.split('+-o ')[1:]:
        m = re.search(r'"IOUserClientCreator" = "pid (\d+),', b)
        if m and int(m[1]) in pids: total += sum(int(x) for x in re.findall(r'"accumulatedGPUTime"=(\d+)', b))
    return total / 1e9
def part(name, page='alivewin.html', limit=300):
    p = subprocess.Popen([sys.executable, '-I', 'stageapp.py', page, name], stdout=-1, text=True); lines = []; ids = []; end = threading.Timer(limit, p.kill); end.start()
    for l in p.stdout:
        l = l.rstrip('\n'); lines.append(l)
        if l.startswith('IDS '): ids = [int(x) for x in l.split()[1:]]
        if l.startswith('READ '): trees[l[5:]] = axread.read(p.pid)
        if l.startswith('PLACE '): places.append(json.loads(l[6:]))
        if l.startswith('MEASURE '):
            _, scene, sec = l.split(); time.sleep(1); a = [cpu(i) for i in ids], gpu(ids), time.time(); time.sleep(float(sec) - 2); b = [cpu(i) for i in ids], gpu(ids), time.time(); d = b[2] - a[2]
            print('COST %-22s' % scene, 'processor: app %.1f%%  page %.1f%%  graphics process %.1f%%   graphics chip %.1f%%   memory: page %.0f MB, graphics process %.0f MB' % (*[(y - x) / d * 100 for x, y in zip(a[0], b[0])], (b[1] - a[1]) / d * 100, memory(ids[1]), memory(ids[2])), flush=True)
    end.cancel(); p.wait(); got = json.loads(next((l for l in lines if l.startswith('[[')), '[["no result",false,""]]')); rows.extend([name + ': ' + n, ok, d] for n, ok, d in got)
    for l in dict.fromkeys(lines):
        if not l.startswith(('[[', 'snapshot', 'TEST MARK', 'IDS', 'MEASURE', 'PLACE', 'READ')): print('PAGE', l[:400])
def fresh():
    for f in ('history.db', 'active-model.json', 'asked.log'): P(f).unlink(missing_ok=True)
    shutil.rmtree('models', ignore_errors=True)
def pictures():     # in every picture there must be something yellow in his place
    from PIL import Image; import numpy
    least = []
    for x in places:
        try: i = Image.open(x['file'] + '.png').convert('RGB')
        except OSError: least.append((0, x)); continue
        k = i.width / x['wide']; a = numpy.asarray(i.crop([round(v * k) for v in x['at']])).astype(int); r, g, b = a[..., 0], a[..., 1], a[..., 2]; least.append((float(((r > 170) & (g > 100) & (b < 110) & (r - b > 90)).mean()), x))
    least.sort(key=lambda x: x[0]); rows.append(['he or the drawing is in all %d pictures' % len(least), bool(least) and least[0][0] > .08, 'least yellow: ' + ', '.join('%.0f%% %s (%s, %s)' % (100 * v, x['file'], x['state'], x['did']) for v, x in least[:4])])
def reading():
    CONTROL = ('AXButton', 'AXTextArea', 'AXTextField', 'AXPopUpButton', 'AXCheckBox', 'AXRadioButton', 'AXLink', 'AXSlider', 'AXMenuButton', 'AXDisclosureTriangle')
    for name, (tree, focus) in trees.items():
        k = next((i for i, x in enumerate(tree) if x['role'] == 'AXWebArea'), None)
        if k is None: rows.append([name + ': the page can be read', False, len(tree)]); continue
        page = [x for i, x in enumerate(tree) if i > k and x['depth'] > tree[k]['depth']]; P('read-' + name + '.txt').write_text('keyboard: %s\n' % (focus,) + '\n'.join('  ' * (x['depth'] - tree[k]['depth']) + ' '.join(filter(None, [x['role'], repr(x['name']) if x['name'] else '', '= ' + repr(x['value']) if x['value'] else '', '' if x['enabled'] in (None, True) else '(off)'])) for x in page) + '\n')
        words = ' | '.join(x['name'] or x['value'] for x in page if x['name'] or x['value']); none = [x for x in page if x['role'] in CONTROL and not (x['name'] or x['help'])]
        rows.append([name + ': every control has a name (%d)' % sum(x['role'] in CONTROL for x in page), not none and len(page) > 20, none[:5]])
        rows.append([name + ': no picture without a name', not [x for x in page if x['role'] in ('AXImage', 'AXCanvas') and not x['name']], ''])
        rows.append([name + ': his bubble is not read out', 'fold or unfold' not in words, ''])
        order = dict(start=['Welcome to DENBOX AI', 'Download and start chatting', 'More choices', 'huggingface.co', 'Message', 'Attach'], waiting=['Why is there a tide', 'answered', 'Edit', 'Take back', 'No internet', 'Message'], download=['Why is there a tide', 'Edit', 'Download progress', 'Pause', 'Cancel', 'Message'], answered=['Why is there a tide', 'Message']).get(name)
        if order:
            at, good = 0, []
            for w in order: n = words.find(w, at); good.append(n >= 0); at = n + 1 if n >= 0 else at
            rows.append([name + ': read in the order in which it stands: ' + ', '.join(order), all(good), str([w for w, g in zip(order, good) if not g]) + words[:600]])
if what == 'scenes': part('scenes')
elif what == 'read':
    sys.path.insert(0, '.'); import axread
    part('read', limit=400); reading()
elif what == 'busy': part('busy', limit=600)
elif what == 'order': part('scenes'); part('order', limit=600); part('first'); pictures()
else:
    if P('before.html').exists(): P('built.html').rename('now.html')
    for turn in range(3):
        for f in ('now.html', 'before.html'):
            if P(f).exists(): shutil.copyfile(f, 'built.html'); fresh(); print('START', f, end=' '); part('start')
    if P('now.html').exists(): shutil.copyfile('now.html', 'built.html')
    fresh(); part('cost')
rows.append(['no other connection was tried', not P('network-attempt').exists(), ''])
bad = 0
for n, ok, d in rows: print(('ok   ' if ok else 'FAIL ') + n, '| ' + str(d) if d and (not ok or what != 'scenes' or 'ms' in str(d) or 'yellow' in str(d)) else ''); bad += not ok
print('PASS alive in the window: ' + what if not bad else '%d FAILED' % bad); sys.exit(bool(bad))
