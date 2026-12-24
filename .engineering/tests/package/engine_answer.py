"""The engine for GGUF models in a finished disk image answers with a real model before anybody gets that image. The release run does this between building
and publishing; one point in red and nothing is published. The engine, the code that starts it and Python all come out of the image, not from the build folder.

    engine_answer.py fetch <folder>              downloads the one model below: pinned by revision, size and SHA-256
    engine_answer.py <image.dmg> <model.gguf>    needs no network; the app in /Applications and the owner's data are not touched

The questions are easy and few. They show that this file works, not that a model is good. Not part of the regression: it needs a built image."""
import importlib.util, json, os, pathlib, platform, re, runpy, shutil, signal, socket, subprocess, sys, tempfile, time

MODEL = {'Qwen3-1.7B-Q8_0.gguf': ('061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a', 1834426016, (
    'https://huggingface.co/Qwen/Qwen3-1.7B-GGUF/resolve/90862c4b9d2787eaed51d12237eafdfe7c5f6077/Qwen3-1.7B-Q8_0.gguf',))}   # Apache-2.0; the Windows engine is tried with the same file
COUNT = 'Count from 1 to 2000, one number per line.'
EASY = [('What is the capital of Japan? Answer in one word.', 'tokyo'), ('What is the capital of Canada? Answer in one word.', 'ottawa'), ('What is 17 + 25? Answer with the number only.', '42'),
        ('Which is larger, 9 or 12? Answer with the number only.', '12'), ('Was ist die Hauptstadt von Österreich? Antworte mit einem Wort.', 'wien'), ('Welcher Tag kommt nach Montag? Antworte mit einem Wort.', 'dienstag')]
ENOUGH = 4   # of six. An engine that computes wrongly gets none; a small model may miss one or two
MARKS = re.compile(r'<\|[^|<>]{1,30}\|>|</?think>|^\s*(system|user|assistant)\s*:?\s*$', re.I | re.M)   # what separates speakers and thoughts, and never belongs in an answer
bad = 0


def check(ok, name, got=''):
    global bad
    bad += not ok; print('%s  %s%s' % ('PASS' if ok else 'FAIL', name, '  %s' % (got,) if got != '' else ''), flush=True); return ok


def note(text): print('NOTE  ' + text, flush=True)


def alive(pid):
    r = subprocess.run(['/bin/ps', '-o', 'stat=', '-p', str(pid)], capture_output=True, text=True).stdout.strip(); return bool(r) and not r.startswith('Z')


def gone(pid, seconds):
    """Seconds until the process had ended, or None."""
    start = time.monotonic()
    while time.monotonic() - start < seconds:
        if not alive(pid): return time.monotonic() - start
        time.sleep(.02)


def closed(port):
    try: socket.create_connection(('127.0.0.1', port), 2).close(); return False
    except OSError: return True


# ---------- inside: run by the Python of the app, in a data folder of its own
def load(name):
    s = importlib.util.spec_from_file_location(name, pathlib.Path(os.environ['DENBOX_CODE'], name + '.py')); m = importlib.util.module_from_spec(s); sys.modules[name] = m; s.loader.exec_module(m); return m


def long():
    """An answer that the other side stops: says which server writes it, then one line for each step."""
    m = load('llamacpp').Model(json.loads(pathlib.Path('entry.json').read_text())); print(m.pid, m.port, flush=True)
    for s in m.stream([dict(role='user', content=COUNT)], 3500): print('step', flush=True)
    print('it ran to its end', flush=True)


def inside(model):
    hub, L = load('models'), load('llamacpp'); key = hub.import_folder(model, dict(lm=[], vlm=[], gguf=True)); e = hub.registry()[key]; pathlib.Path('entry.json').write_text(json.dumps(e))
    check(e['runtime'] == 'llama' and L.SERVER.resolve().is_file(), 'the app reads the model file and has the engine for it', pathlib.Path('denbox-runtime/llama/VERSION').read_text().strip())
    m = L.Model(e, measure=True); layers, pid = m.layers, m.pid; m.close(); shown = subprocess.run(['/usr/sbin/system_profiler', 'SPDisplaysDataType'], capture_output=True, text=True).stdout
    chip = ', '.join(re.findall(r'Chipset Model: (.+)', shown)) or 'macOS names no graphics chip'
    note('RAN ON: ' + ('the graphics chip (%s), %d of %d layers' % (chip, *layers) if layers and layers[0] else 'the processor. The way over the graphics chip is NOT TESTED here (%s; layers on it: %s)' % (chip, layers)))
    check(gone(pid, 5) is not None, 'closing the model ends the engine')
    start = time.monotonic(); m = L.Model(e); note('loaded in %.1f s, with room for %d tokens' % (time.monotonic() - start, m.context))
    said = lambda messages, limit=512: (steps := list(m.stream(messages, limit)), ''.join(s.text for s in steps))
    right, wrong, whole = 0, [], True
    for question, answer in EASY:
        steps, text = said([dict(role='user', content=question)], 64); hit = bool(re.search(r'\b%s\b' % answer, text.lower())); right += hit
        if not hit: wrong.append((question, text))
        whole = whole and bool(text.strip()) and not steps[-1].cut and not MARKS.search(text)
    check(right >= ENOUGH, 'easy questions: %d of %d right, at least %d are needed' % (right, len(EASY), ENOUGH), wrong or '')
    check(whole, 'each of these answers ends by itself and shows no marks')
    _, text = said([dict(role='user', content='My name is Tamsin.'), dict(role='assistant', content='Nice to meet you, Tamsin.'), dict(role='user', content='What is my name? Answer with the name only.')]); check('Tamsin' in text, 'it knows what was said before', json.dumps(text))
    steps, text = said([dict(role='user', content='Say in two sentences what a tide is.')]); check(len(steps) > 10 and bool(text.strip()) and '\ufffd' not in text, 'an answer comes step by step', '%.1f tokens per second: %s' % (steps[-1].generation_tps, json.dumps(text, ensure_ascii=False)))
    s = m.stream([dict(role='user', content=COUNT)], 3500); [next(s) for _ in range(10)]; start = time.monotonic(); s.close(); _, text = said([dict(role='user', content=EASY[0][0])], 64)
    check(bool(text.strip()) and time.monotonic() - start < 30, 'an answer that is given up does not hold up the next question', '%.1f s' % (time.monotonic() - start))
    pid, port = m.pid, m.port; start = time.monotonic(); m.close(); check(gone(pid, 5) is not None and closed(port), 'the engine ends cleanly and its port is closed', '%.2f s' % (time.monotonic() - start))
    # Stop, as studio.py does it: the whole group of the answer is ended
    p = subprocess.Popen([sys.executable, '-I', __file__, 'long'], stdout=subprocess.PIPE, text=True, start_new_session=True)
    try:
        pid, port = map(int, p.stdout.readline().split()); steps = [p.stdout.readline().strip() for _ in range(10)]; running = p.poll() is None and alive(pid); os.killpg(p.pid, signal.SIGTERM); took = gone(pid, 5)
        check(steps == ['step'] * 10 and running and took is not None and took < 2 and closed(port), 'Stop in the middle of an answer ends the engine', 'after %.2f s' % took if took is not None else 'still there after 5 s')
    finally:
        try: os.killpg(p.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError): pass
        p.wait()
    sys.exit(bool(bad))


# ---------- outside
def main(image, model):
    T = pathlib.Path(tempfile.mkdtemp(prefix='DENBOXEngine.')).resolve(); mnt = T / 'mnt'; mnt.mkdir(); app = T / 'DENBOX AI.app'; code = 1
    try:
        note('%s, macOS %s, %s' % (subprocess.run(['/usr/sbin/sysctl', '-n', 'machdep.cpu.brand_string'], capture_output=True, text=True).stdout.strip(), platform.mac_ver()[0], image.name))
        subprocess.run(['/usr/bin/hdiutil', 'attach', '-quiet', '-nobrowse', '-noautoopen', '-readonly', '-mountpoint', str(mnt), str(image)], check=True)
        try: subprocess.run(['/usr/bin/ditto', str(mnt / 'DENBOX AI.app'), str(app)], check=True)
        finally: subprocess.run(['/usr/bin/hdiutil', 'detach', '-quiet', str(mnt)])
        data, home = T / 'data', T / 'home'; data.mkdir(mode=0o700); home.mkdir(mode=0o700); (data / 'denbox-runtime').symlink_to(app / 'Contents/Resources/runtime')
        env = dict(PATH='/usr/bin:/bin:/usr/sbin:/sbin', HOME=str(home), TMPDIR=str(T), LANG='en_US.UTF-8', DENBOX_NO_KEYCHAIN='1', PYTHONDONTWRITEBYTECODE='1', DENBOX_CODE=str(app / 'Contents/Resources/denbox'))
        code = subprocess.run([str(data / 'denbox-runtime/bin/python3'), '-I', str(pathlib.Path(__file__).resolve()), 'inside', str(model)], cwd=data, env=env, timeout=2400).returncode
        left = subprocess.run(['/usr/bin/pgrep', '-f', str(app)], capture_output=True, text=True).stdout.split(); check(not left, 'nothing of the app is left running', left or '')
    finally: shutil.rmtree(T, ignore_errors=True)
    ok = not code and not bad; print('engine answer: ' + ('all points passed' if ok else 'FAILED'), flush=True); sys.exit(not ok)


if __name__ == '__main__':
    a = sys.argv[1:]
    if a == ['long']: long()
    elif len(a) == 2 and a[0] == 'inside': inside(pathlib.Path(a[1]))
    elif len(a) == 2 and a[0] == 'fetch':
        S = runpy.run_path(str(pathlib.Path(__file__).resolve().parents[3] / 'package/sources.py'))
        S['fetch'](a[1], MODEL, lambda url, to, size: subprocess.run(['curl', '-fsSL', '--proto', '=https', '--proto-redir', '=https', '--connect-timeout', '20', '-m', '1500', '--retry', '4', '--max-filesize', str(size), '-o', str(to), url]).returncode == 0)
    elif len(a) == 2: main(pathlib.Path(a[0]).resolve(), pathlib.Path(a[1]).resolve())
    else: sys.exit(__doc__)
