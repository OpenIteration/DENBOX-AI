"""A model that DENBOX AI may choose by itself, fetched as the app fetches it: the revision in PINS (models.py), every size and sum. DOWNLOADS GIGABYTES
from huggingface.co, into a folder that is removed at the end. Not part of check.command: meant for a machine that is thrown away afterwards.

    build/runtime/bin/python3 -I tests/verify_pins.py mlx-community/Qwen3-1.7B-4bit --ask
    … --from FOLDER        takes the files from a folder on this Mac instead; then nothing is asked of any site

It prints the SHA-256 of files for which PINS has only the git sum. --ask: the real tests of text in tests/qualify_mlx.py with these files, once each, with the
engine and the program that ship. Ends with 1 if anything differs or fails."""
import argparse, hashlib, io, json, os, pathlib, runpy, subprocess, sys, tempfile
ap = argparse.ArgumentParser(); ap.add_argument('repo'); ap.add_argument('--ask', action='store_true'); ap.add_argument('--from', dest='folder'); A = ap.parse_args()
P = pathlib.Path; HERE = P(__file__).resolve().parents[1]; SRC = P(A.folder).resolve() if A.folder else None; sys.dont_write_bytecode = True


def digest(p, h=None):
    h = h or hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(1 << 24), b''): h.update(b)
    return h.hexdigest()


with tempfile.TemporaryDirectory() as t:
    os.chdir(HERE); hub = runpy.run_path('models.py'); g = hub['details'].__globals__
    if A.repo not in g['PINS']: sys.exit('Not a model that the app chooses by itself: ' + A.repo)
    commit, rows = g['PINS'][A.repo]; rows = [l.split() for l in rows.split('\n') if l]
    if SRC:
        class Answer:
            def __init__(s, b): s.read, s.close, s.status, s.headers = b.read, b.close, 200, {}
            def __enter__(s): return s
            def __exit__(s, *a): s.close()
        def get(url, token=None, timeout=20, headers=None):
            if '/api/models/' not in url: return Answer(open(SRC / url.split('/resolve/%s/' % commit)[1], 'rb'))
            assert '/revision/%s?' % commit in url, 'another revision was asked for'
            return Answer(io.BytesIO(json.dumps(dict(id=A.repo, sha=commit, siblings=[dict(rfilename=p.name, size=p.stat().st_size, blobId=digest(p, hashlib.sha1(b'blob %d\0' % p.stat().st_size))) for p in sorted(SRC.iterdir()) if p.is_file()])).encode()))
        g['_get'] = get
    os.chdir(t); told = []
    try: d = hub['Download'](hub['tested'](A.repo), told.append)
    except hub['HubError'] as e: sys.exit('FAIL ' + str(e))
    d.run(); last = told[-1]; print(A.repo, commit, last['state'], last.get('message', ''))
    if last['state'] != 'INSTALLED': sys.exit('FAIL the files are not the ones in PINS')
    for name, size, h in rows:
        p = d.final / name; assert p.stat().st_size == int(size)
        if len(h) == 40: print('sha256', digest(p), size, name)
    print('PASS %d files, each with the size and the sum that is written in the app' % len(rows)); sys.stdout.flush()
    if A.ask: sys.exit(subprocess.run([sys.executable, '-I', str(HERE / 'tests/qualify_mlx.py'), '--text', str(d.final.resolve()), '--rounds', '1'], cwd=HERE).returncode)
