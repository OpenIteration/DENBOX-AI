"""Started by upgradewin.zsh in a staged folder: data written by 0.16.0 (tests/made_by_0.16.0.json) in the real window. First the first start is
ended by force at several moments, then the window is used with real key and mouse events, closed and opened again. The worker is a stand-in."""
import base64, json, os, pathlib, signal, sqlite3, subprocess, sys, time
P = pathlib.Path; made = json.loads(P('made_by_0.16.0.json').read_text()); ids = made['ids']; bad = 0
def report(name, ok, detail=''):
    global bad
    print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + str(detail)[:600]); bad += not ok
def lay():
    for n in ('history.db', 'history.db-journal', *map(str, P('.').glob('test.keychain*'))): P(n).unlink(missing_ok=True)   # the keychain only tests have can be half made when the start is cut off
    for n, raw in made['files'].items(): P(n).parent.mkdir(parents=True, exist_ok=True); P(n).write_bytes(base64.b64decode(raw))
    db = sqlite3.connect('history.db'); db.executescript(made['databases']['history.db']); db.close()
def told(stats):
    """An older task gets its record under the report after the update. That is added, and nothing else in there may change."""
    v = json.loads(stats or '{}'); return json.dumps({k: x for k, x in v.items() if k != 'noted'}) if 'noted' in v else stats
def content():
    """The chats and messages a start must bring: all but the temporary chat."""
    db = sqlite3.connect('history.db')
    try: return db.execute('select id,title,project,pin,archive,instructions,fav,trashed,updated,draft,parent,assistant from rooms where temp=0 order by id').fetchall(), [(*t[:7], told(t[7]), *t[8:]) for t in db.execute('select id,question,files,room,slot,active,kind,stats,attached,extract from turns where room<>? order by id', (ids['temp'],)).fetchall()], {n: P(n).read_bytes() for n in made['files'] if P(n).is_file()}
    finally: db.close()
P('coordinator.py').unlink(); P('coordinator.py').write_text("import json,os,time\ntime.sleep(.5);input();m=os.environ.get('HARBOR_MODEL');print(json.dumps(dict(answer='Asked '+(json.loads(m)['repo'] if m else 'the usual model')+'.')),flush=True)\n")
s = P('stageapp.py').read_text(); at = "   if x.get('type'):\n"; assert s.count(at) == 1
s = s.replace(at, """   if x.get('front'):app.activateIgnoringOtherApps_(True);window.makeKeyAndOrderFront_(None)
   if x.get('keys'):
    window.makeFirstResponder_(view)
    for c,code,flags in x['keys']:
     e=A.NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(A.NSEventTypeKeyDown,(0,0),flags,0,window.windowNumber(),None,c,c,False,code)
     if not (flags&A.NSEventModifierFlagCommand and app.mainMenu().performKeyEquivalent_(e)):window.sendEvent_(e)
     window.sendEvent_(A.NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(A.NSEventTypeKeyUp,(0,0),flags,0,window.windowNumber(),None,c,c,False,code))
   if x.get('mouse'):
    a,b=x['mouse'];spot=view.convertPoint_toView_((a,b if view.isFlipped() else view.bounds().size.height-b),None)
    for kind,down in ((A.NSEventTypeLeftMouseDown,1.0),(A.NSEventTypeLeftMouseUp,0.0)):window.sendEvent_(A.NSEvent.mouseEventWithType_location_modifierFlags_timestamp_windowNumber_context_eventNumber_clickCount_pressure_(kind,spot,0,A.NSProcessInfo.processInfo().systemUptime(),window.windowNumber(),None,0,1,down))
""" + at); P('stageapp.py').write_text(s)
P('waits.html').write_text('<script></script>')

lay(); want = content(); lost = []; early = 0
for wait in (.15, .3, .45, .6, .75, .9, 1.2, 1.8):
    lay(); p = subprocess.Popen([sys.executable, '-IB', 'stageapp.py', 'waits.html', ''], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True); time.sleep(wait); early += p.poll() is None; os.killpg(p.pid, signal.SIGKILL); p.wait()
    if any(a != b for a, b in zip(want[:2], content()[:2])) or any(content()[2].get(n) != v for n, v in want[2].items() if n != 'artifacts/Harbor-36.txt'): lost.append(wait)
report('the first start ended by force at 8 moments: every chat, message and file is there', early == 8 and not lost, (early, lost))
for part in ('first', 'second'):   # the first goes on with what the last forced end left
    r = subprocess.run([sys.executable, '-IB', 'stageapp.py', 'upgradewin.html', part], capture_output=True, text=True, timeout=100)
    for l in r.stdout.splitlines():
        if not l.startswith(('[[', 'snapshot')): print('PAGE', l[:300])
    for name, ok, detail in json.loads(next((l for l in r.stdout.splitlines() if l.startswith('[[')), '[["no result",false,""]]')): report(name, ok, detail)
    if bad: print(r.stderr[-1200:])
now = content(); old = {r[0]: r for r in want[1]}
report('after using it, every message of 0.16.0 still has its question, files, place and model', all(b[:5] + b[6:] == old[b[0]][:5] + old[b[0]][6:] for b in now[1] if b[0] in old) and set(old) <= {b[0] for b in now[1]})
report('and every file is the same', all(now[2].get(n) == v for n, v in want[2].items() if n != 'artifacts/Harbor-36.txt' and not n.startswith(('drafts/', 'models/registry', 'active'))), [n for n, v in want[2].items() if now[2].get(n) != v])
print('PASS chats of 0.16.0 in the window, simulated model' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))
