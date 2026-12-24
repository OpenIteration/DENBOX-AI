"""Another copy of the app is opened while one is running, such as the new version straight from the disk image: it says so, brings the running one to the front and
changes nothing. The real launcher.zsh and the first lines of the real studio.py, in made-up app bundles and a made-up data folder; no window, no dialog, no real copy."""
import os, pathlib, shutil, signal, subprocess, sys, tempfile, time
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parents[1]; wrong = []; P = pathlib.Path
def check(name, ok, detail=''): print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| %s' % (detail,)); ok or wrong.append(name)
LINES = (HERE / 'studio.py').read_text().splitlines(); first = LINES[3:LINES.index('except BlockingIOError:sys.exit()') + 1]; assert any("open('instance'" in l for l in first)
PROGRAM = 'import fcntl,sys,time,runpy\n' + '\n'.join(first) + "\nprint('running '+runpy.run_path('coordinator.py')['WHO'],flush=True)\nfor _ in range(600):\n time.sleep(.05)\n if __import__('os').path.exists('quit'):break\n"
with tempfile.TemporaryDirectory() as t:
    t = P(t).resolve(); data = t / 'home/data'; (t / 'home').mkdir(); started = []
    def bundle(name):
        c = t / (name + '.app') / 'Contents'; (c / 'Resources/denbox').mkdir(parents=True); (c / 'Resources/runtime/bin').mkdir(parents=True); shutil.copy(HERE / 'package/launcher.zsh', c / 'Resources/launcher.zsh')
        run = c / 'Resources/runtime/bin/python3'; run.write_text('#!/bin/sh\nexec "%s" "$@"\n' % sys.executable); run.chmod(0o755); (c / 'Resources/denbox/release.py').write_text(PROGRAM); (c / 'Resources/denbox/coordinator.py').write_text('WHO=%r\n' % name); return c
    def start(c, ahead=''):
        p = subprocess.Popen(['/bin/zsh', '-f', str(c / 'Resources/launcher.zsh')], stdout=-1, stderr=-1, text=True, env=dict(PATH=ahead + '/usr/bin:/bin', HOME=str(t / 'home'), ZDOTDIR=str(t / 'home'), DENBOX_HOME=str(data), DENBOX_RUNTIME=str(t / 'none'), DENBOX_HEADLESS='1')); started.append(p); return p
    links = lambda: {f.name: os.readlink(f) for f in data.iterdir() if f.is_symlink()}
    def log(text, wait=8):
        end = time.monotonic() + wait
        while time.monotonic() < end and text not in ((data / 'app.log').read_text() if (data / 'app.log').exists() else ''): time.sleep(.05)
        return text in (data / 'app.log').read_text()
    old, new = bundle('Old'), bundle('New')
    try:
        one = start(old); check('the first copy runs', log('running Old')); was = links(); assert was
        two = start(new); out, err = two.communicate(timeout=20); check('the second copy ends', two.returncode != 0, two.returncode); check('it says that the app is open already, and what to do', 'already open' in err and 'quit' in err.lower(), err); check('it shows the running one', 'front: %s' % (t / 'Old.app') in err, err)
        check('nothing in the data folder points to the second copy', links() == was, {k: v for k, v in links().items() if was.get(k) != v}); check('the running copy goes on', one.poll() is None)
        again = start(old); out, err = again.communicate(timeout=20); check('the same copy once more: only to the front, without a question', 'already open' not in err and 'front: %s' % (t / 'Old.app') in err, err)
        three = start(new); time.sleep(.6); (data / 'quit').touch(); one.wait(5); (data / 'quit').unlink(); check('a copy that is opened while the other is just quitting waits for it and starts', log('running New') and three.poll() is None, three.poll()); check('and the folder points to it', '/New.app/' in links()['denbox-runtime'], links())
        three.send_signal(signal.SIGKILL); three.wait(); four = start(old); time.sleep(1.5); check('a copy that was ended by force does not stand in the way', four.poll() is None and '/Old.app/' in links()['denbox-runtime'], (four.poll(), links()))
        four.kill(); four.wait(); (data / 'instance').unlink(); five = start(new); time.sleep(1.5); check('nor does a missing lock', five.poll() is None, five.poll())
        five.kill(); five.wait(); (data / 'app.log').write_text('')
        (t / 'full').mkdir(); (t / 'full/ln').write_text('#!/bin/sh\nexit 1\n'); (t / 'full/ln').chmod(0o755)   # stands in for a full disk: no link can be made or replaced
        six = start(new, str(t / 'full') + ':'); check('a start whose links are right already needs no new one', log('running New') and six.poll() is None, (six.poll(), (data / 'app.log').read_text()))
        six.kill(); six.wait(); seven = start(old, str(t / 'full') + ':')
        try: out, err = seven.communicate(timeout=20)
        except subprocess.TimeoutExpired: seven.kill(); out, err = seven.communicate()
        check('where a link cannot be made, it says so', seven.returncode == 3 and 'could not prepare its data folder' in err, (seven.returncode, err))
    finally:
        for p in started:
            if p.poll() is None: p.kill(); p.wait()
print('PASS a second copy of the app' if not wrong else '%d FAILED' % len(wrong)); sys.exit(bool(wrong))
