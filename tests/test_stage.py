"""stage.py makes the app that the window tests run, by changing named places of the program. If one of these places looks different, no window test can start. No window is opened here."""
import pathlib, shutil, subprocess, sys, tempfile
here = pathlib.Path.cwd()
with tempfile.TemporaryDirectory() as t:
    for f in (*here.iterdir(), *(here / 'tests').iterdir()):
        if f.is_file() and f.suffix != '.command': shutil.copy(f, t)
    r = subprocess.run([sys.executable, '-I', 'stage.py'], cwd=t, capture_output=True, text=True, timeout=100); assert r.returncode == 0 and (pathlib.Path(t) / 'stageapp.py').is_file(), r.stderr[-900:]
    compile((pathlib.Path(t) / 'stageapp.py').read_text(), 'stageapp.py', 'exec')
print('PASS the window tests find every place they change')
