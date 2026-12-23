"""Prints today's numbers for the three improvements in docs/research/ONBOARDING.md. It judges nothing and is not part of check.command.
   python tests/onboarding_facts.py      the presses are measured only with node and WEB_TOOLS=<folder with playwright>; run bundle.py first"""
import json, os, pathlib, runpy, subprocess, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[1]; os.chdir(ROOT)
if os.environ.get('WEB_TOOLS'):
    with tempfile.TemporaryDirectory() as t:
        Store = runpy.run_path('store.py')['Store']; os.chdir(t); os.mkdir('artifacts'); s = Store(); pathlib.Path('chats.json').write_text(json.dumps(s.packet())); s.db.close(); os.chdir(ROOT)
        r = json.loads(subprocess.run(['node', 'tests/firstanswer.mjs', 'built.html', t + '/chats.json'], check=True, capture_output=True, text=True).stdout)
    print('1. Presses from the first window to the first question: %d (%s)' % (len(r['presses']), ', '.join(r['presses']))); print('   Said while no model is there yet: ' + r['said_during_the_download'])
else: print('1. Presses from the first window to the first question: not measured, WEB_TOOLS is not set')
rows = json.loads(pathlib.Path('tested.json').read_text('utf-8'))['rows']; names = [m['repo'].split('/')[-1] for m in runpy.run_path('models.py')['RECOMMENDED']]
good = [n for n in names if any(r['ok'] and n in r['name'] for r in rows)]; macs = {r['mac'] for r in rows}
print('2. Recommended models with a passed test in tested.json: %d of %d. Tested on: %s' % (len(good), len(names), '; '.join(sorted(macs))))
schema = json.loads(pathlib.Path('shared/perf/schema.json').read_text('utf-8')); kinds = schema['$defs']['kind']['enum']
print('3. Kinds of run that shared/perf can record: %s. A first start is %s.' % (', '.join(kinds), 'one of them' if 'first' in kinds else 'not one of them'))
