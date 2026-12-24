"""Real runs of the agent that works by itself: the real model, made-up sites (tests/madeupweb.py). Not part of check.command.

    build/runtime/bin/python3 -I tests/work_real.py MODEL_FOLDER [--task FIRST or words] [--rounds HOW MANY] [--out FILE]

Prints what the model did, failures included. Hold the lock of the graphics chip while it runs."""
import argparse, json, os, pathlib, runpy, sys, tempfile, time
P = pathlib.Path; HERE = P(__file__).resolve().parents[1]
ap = argparse.ArgumentParser(); ap.add_argument('model'); ap.add_argument('--task', default='0'); ap.add_argument('--rounds', type=int, default=1); ap.add_argument('--out'); ap.add_argument('--quiet', action='store_true'); A = ap.parse_args()
TASKS = ['Find out which three cordless drills under 100 dollars are best and make me a table. Also tell me what the three cost together.',
         'What is the difference in weight between the Norvik D18 and the Brannock Pro 20 cordless drills?',
         'I need 4 Hallam Twist 12 drills and 2 Norvik D18 drills. What will that cost me altogether? Put it in a table.',
         'Who designed the Marrow Bridge and when was it opened?',
         'How much deeper is Lake Orrin than Lake Belmar?',
         'Compare the length of the Marrow Bridge and the Stenning Viaduct and save it as a CSV file.',
         'We are 5 people and want to rent city bikes in Luma for 3 days. What does the cheapest place cost us in total?',
         'Welche der Bohrmaschinen Norvik D18, Hallam Twist 12 und Ostby Mini ist am leichtesten? Bitte als Tabelle.',
         'When was the Quillfeather Tower in Easthaven built?',
         'Where can I buy the Marlo H2 headphones cheapest?',
         'Compare the prices of all shops for the Marlo H2 headphones and save them as a table.',
         'Which shop sells Brisa Dark coffee cheapest?',
         'How many people live in Easthaven now?',
         'What is the newest version of the Kestrel editor and when did it come out?',
         'I need 4 Lumo Globe 60 and 2 Lumo Strip 5. Which shop is cheapest for all of it together?',
         'Was kostet ein Lastenrad in Luma für 2 Tage beim günstigsten Anbieter?']
W = runpy.run_path(str(HERE / 'work.py')); T = runpy.run_path(str(HERE / 'tests/madeupweb.py'))


def home(folder, model):
    """A data folder as the app has it, with this code, the runtime of this copy and the model where it lies."""
    for f in [*HERE.glob('*.py'), HERE / 'q4run', HERE / 'tested.json']: (folder / f.name).symlink_to(f)
    (folder / 'denbox-runtime').symlink_to(HERE / 'build/runtime')
    (folder / 'active-model.json').write_text(json.dumps(dict(runtime='bundled', path=str(P(model).resolve()), kind='vision', repo='mlx-community/' + P(model).name, key='test')))
    return folder


if __name__ == '__main__':
    out = []
    with tempfile.TemporaryDirectory() as t:
        t = P(t).resolve(); (t / 'app').mkdir(); home(t / 'app', A.model)
        for n in range(A.rounds):
            town = T['Town'](T['WORLD']); task = TASKS[int(A.task) + n] if A.task.isdigit() else A.task; began = time.time()
            r = W['run'](task, folder=t / ('task%d' % n), answers=lambda q: q['kind'] == 'start', web=town.web(), model=dict(cwd=str(t / 'app')), tell=lambda **v: None if A.quiet else print('  %5.1f s  %s of %s  %s' % (time.time() - began, v['step'], v['of'], v['doing']), flush=True))
            r['got'] = town.got; r['texts'] = {P(f).name: P(f).read_text() for f in r['files']}; out.append(r); town.close()
            print(json.dumps({k: r[k] for k in ('state', 'aim', 'steps', 'searched', 'slips', 'open', 'remarks', 'sent', 'parts', 'used', 'got')}, indent=1, ensure_ascii=False)); print(r['answer']); print(r['texts'])
    if A.out: P(A.out).write_text(json.dumps(out, indent=1, ensure_ascii=False))
