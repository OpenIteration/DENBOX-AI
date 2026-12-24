"""Measures the app's page in the states of shared/visual, with the made-up chats of shared/fixtures and no model.
   python tests/measure_visual.py <out.json> [folder for pictures]      needs node, and WEB_TOOLS=<folder with playwright>
Run bundle.py first: the page is built.html. Then: python shared/visual/compare.py <out.json>. Not part of check.command."""
import json, os, pathlib, runpy, shutil, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[1]
if len(sys.argv) not in (2, 3): sys.exit(__doc__)
out, *pictures = [str(pathlib.Path(a).resolve()) for a in sys.argv[1:]]
Store = runpy.run_path(str(ROOT / 'store.py'))['Store']; world = json.loads((ROOT / 'shared/fixtures/world.json').read_text('utf-8'))
with tempfile.TemporaryDirectory() as t:
    os.chdir(t); os.mkdir('artifacts'); s = Store(); chats = dict(empty=s.packet())
    s.load(next(c['data'] for c in world['chats'] if c['id'] == 'good'))
    s.manage(dict(action='select', id=next(r[0] for r in s.packet()['rooms'] if r[1] == 'Lamps for the quay'))); chats['lamps'] = s.packet(); s.db.close()
    os.mkdir('page'); pathlib.Path('page/chats.json').write_text(json.dumps(chats), 'utf-8'); shutil.copy(ROOT / 'built.html', 'page/page.html')
    code = subprocess.run(['node', str(ROOT / 'shared/visual/shoot.mjs'), 'app', 'page', out, *pictures]).returncode; os.chdir(ROOT)
sys.exit(code)
