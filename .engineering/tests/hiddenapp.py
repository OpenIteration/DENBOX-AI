"""The whole app as it is (release.py with its real page, history, workers, gate and browser), without anything to be seen: a window that is never put on the screen, a program that is not in the Dock.
Real: everything else, also the model and, for what is looked up, the public web. Made up: the data folder, and the person, who types into the message box and presses the buttons of the page.
    hiddenapp.py <folder of an MLX model> <folder for pictures> message ...     a message “click:Look it up” presses that button, “wait:5” waits"""
import json, os, pathlib, runpy, shutil, subprocess, sys, tempfile, threading, time
P = pathlib.Path
if os.environ.get('HIDDEN_HOME') is None:
    HERE = P.cwd(); home = P(tempfile.mkdtemp(prefix='denbox-hidden-')).resolve()
    for n in os.listdir(HERE):
        if not n.startswith('.') and n not in ('flight', 'journal', 'checkpoints', 'models', 'active-model.json', 'release.py', 'build', 'dist') and not n.endswith('.db'): (home / n).symlink_to(HERE / n)
    if not (home / 'denbox-runtime').exists(): (home / 'denbox-runtime').symlink_to(HERE / 'build/runtime')
    model = str(P(sys.argv[1]).resolve()); shutil.copy(HERE / 'release.py', home); (home / 'models').mkdir(); (home / 'models/trial').symlink_to(model)
    entry = dict(repo='mlx-community/' + P(model).name, commit='0' * 40, path='models/trial', kind='vision', runtime='bundled', state='READY', size=3100000000, installed=True)
    subprocess.run([str(HERE / 'build/runtime/bin/python3'), '-I', '-c', 'import runpy,sys,json;m=runpy.run_path("models.py");m["update"]("trial",**json.loads(sys.argv[1]));m["set_active"]("trial")', json.dumps(entry)], cwd=home, check=True, env={**os.environ, 'DENBOX_NO_KEYCHAIN': '1'})
    env = {**os.environ, 'HIDDEN_HOME': str(home), 'DENBOX_NO_KEYCHAIN': '1', 'DENBOX_HEADLESS': '1', 'DENBOX_HOME': str(home), 'DENBOX_RUNTIME': str(home / 'none')}
    r = subprocess.run([sys.executable, '-u', str(P(__file__).resolve()), *sys.argv[1:]], cwd=home, env=env, timeout=560); print('data folder', home); sys.exit(r.returncode)
text = P('release.py').read_text(); sys.path.insert(0, os.getcwd())
for a, b, n in (('app.setActivationPolicy_(0)', 'app.setActivationPolicy_(2)', 1), ('window.makeKeyAndOrderFront_(None)', 'None', 2), ('app.activateIgnoringOtherApps_(True)', 'None', 2), ('AppHelper.runEventLoop()', 'exec(DRIVER);AppHelper.runEventLoop(installInterrupt=False)', 1)):
    assert text.count(a) >= 1, a; text = text.replace(a, b)
DRIVER = r'''
def _driver(steps, pics):
    def js(code, wait=20):
        got, done = [], threading.Event()
        def back(v, e): got.append((v, str(e) if e else None)); done.set()
        def go(): view.evaluateJavaScript_completionHandler_(code, back)
        AppHelper.callAfter(go); done.wait(wait); return got[0] if got else (None, 'no answer')
    shown = "(()=>{let r=[...document.querySelectorAll('#thread .assistant, #thread .turnlive, #thread .turnask')];return r.slice(-1).map(e=>e.innerText).join('')})()"
    try:
        for _ in range(200):
            if js("document.readyState==='complete'&&typeof receive==='function'&&!!document.querySelector('#q')")[0]: break
            time.sleep(.1)
        time.sleep(2)
        for n, s in enumerate(steps):
            began = time.monotonic()
            if s.startswith('wait:'): time.sleep(float(s[5:])); continue
            if s.startswith('click:'): print('PRESS', s[6:], js("(()=>{let b=[...document.querySelectorAll('button')].filter(b=>b.offsetParent&&b.innerText.trim()===%s).at(-1);if(!b)return 'no such button: '+[...document.querySelectorAll('#thread button')].filter(b=>b.offsetParent).map(b=>b.innerText.trim()).slice(-12).join(' | ');b.click();return 'pressed'})()" % json.dumps(s[6:])))
            else: print('YOU', s, js("(()=>{let b=document.querySelector('#q');b.focus();b.value=%s;b.dispatchEvent(new Event('input',{bubbles:true}));b.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}));return b.value})()" % json.dumps(s)))
            time.sleep(1.5)
            for _ in range(900):   # until it is done or waits for the person
                if job is None and agent.run is None or agent.run and agent.run.get('waiting'): break
                time.sleep(.1)
            time.sleep(1); rows = []; AppHelper.callAfter(lambda: rows.append(db.execute('select question,response from turns order by id desc limit 1').fetchone())); time.sleep(.3)
            print('  %.1f s  waits: %s' % (time.monotonic() - began, (agent.run.get('waiting') or {}).get('title') if agent.run else None), '\n  STORED', str(rows and rows[0] and rows[0][1])[:700], '\n  SEEN', str(js("document.querySelector('#thread').innerText.slice(-900)")[0]).replace('\n', ' / '))
            if pics != '-':
                def shot():
                    def have(img, e):
                        if img: A.NSBitmapImageRep.imageRepWithData_(img.TIFFRepresentation()).representationUsingType_properties_(4, None).writeToFile_atomically_(pics + '/hidden-%d.png' % n, True)
                    view.takeSnapshotWithConfiguration_completionHandler_(None, have)
                AppHelper.callAfter(shot); time.sleep(1)
        print('ERRORS', js("JSON.stringify(window.hiddenErrors||[])"))
    except BaseException: traceback.print_exc()
    finally: AppHelper.callAfter(ended_by_signal, 15)
AppHelper.callAfter(lambda: view.evaluateJavaScript_completionHandler_("window.hiddenErrors=[];addEventListener('error',e=>hiddenErrors.push(e.message));addEventListener('unhandledrejection',e=>hiddenErrors.push(String(e.reason)))", None))
threading.Thread(target=_driver, args=(sys.argv[3:], sys.argv[2]), daemon=True).start()
'''
exec(compile(text, 'release.py', 'exec'), dict(__name__='__main__', __file__=str(P('release.py').resolve()), DRIVER=DRIVER))
