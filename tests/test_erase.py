"""Removing data from this Mac, on synthetic data in a temporary folder: only the chosen groups move, only real items
(links and what they point to are never moved), nothing outside the data folder, damaged requests remove nothing,
a failed move is reported once, and a removal and a restore never wait together."""
import json, os, pathlib, runpy, tempfile

here = pathlib.Path.cwd()
B = runpy.run_path(str(here / 'backup.py'))


def tree():
    """A made-up data folder, plus an outside folder standing for the owner's own engines."""
    for d in ('artifacts', 'cases', 'knowledge', 'drafts', 'hf-local', 'Backups/before-restore-x'):
        pathlib.Path(d).mkdir(parents=True)
    for f, text in [('history.db', 'chats'), ('history.db-wal', 'w'), ('session.json', '{}'), ('artifacts/Harbor-1.png', 'p' * 3000),
                    ('cases/cases.db', 'c'), ('knowledge/k.txt', 'k'), ('drafts/d.txt', 'd'), ('hf-local/x', 'h' * 500),
                    ('app.log', 'log'), ('health.jsonl', '{}'), ('Backups/before-restore-x/history.db', 'old'),
                    ('safe-mode', ''), ('active-model.json', '{"key":"own"}')]:
        pathlib.Path(f).write_text(text)
    outside = pathlib.Path('../engines'); (outside / 'Qwen4').mkdir(parents=True); (outside / 'Qwen4' / 'weights').write_text('w' * 100)
    (outside / 'models').mkdir(); (outside / 'models' / 'kept').write_text('m')
    os.symlink((outside / 'Qwen4').resolve(), 'Qwen4-35B-A3B-Uncensored-MLX-oQ4e-MTP')
    os.symlink((outside / 'models').resolve(), 'models')       # a linked models folder: never moved, never emptied
    os.symlink((outside / 'Qwen4' / 'weights').resolve(), 'artifacts/link-out')


def mover(bin_):
    def trash(p):
        bin_.mkdir(exist_ok=True); os.replace(p, bin_ / ('%d-%s' % (len(os.listdir(bin_)), p.name)))
    return trash


def ok(name): print('ok  ', name)


with tempfile.TemporaryDirectory() as t:
    base = pathlib.Path(t, 'data'); base.mkdir(); os.chdir(base)
    tree()
    bin_ = pathlib.Path(t, 'Trash')

    # what the dialog shows: sizes of real items only, links listed apart
    info = {g['group']: g for g in B['removable']()}
    assert info['chats']['bytes'] >= 3000 and 'history.db' in info['chats']['items'], info['chats']
    assert info['models']['items'] == ['hf-local'] and info['models']['linked'] == ['models'], info['models']
    assert info['models']['bytes'] == 500, info['models']['bytes']           # the linked folder is not counted
    assert info['backups']['items'] == ['Backups']
    ok('the dialog lists real items with their size; linked folders are listed apart and not counted')

    # bad choices are refused and record nothing
    for bad in ([], None, ['chats', 'everything'], ['../x']):
        try: B['schedule_removal'](bad); raise AssertionError('accepted %r' % (bad,))
        except ValueError: pass
        assert not B['REMOVE'].exists()
    ok('an empty or unknown choice is refused and nothing is recorded')

    # a waiting restore is cancelled by a removal, and a confirmed restore cancels a waiting removal
    (B['PENDING']).mkdir(); (B['PENDING'] / 'checked.json').write_text('{}')
    B['schedule_removal'](['logs']); assert not B['PENDING'].exists() and B['REMOVE'].exists()
    B['PENDING'].mkdir(); (B['PENDING'] / 'checked.json').write_text('{}'); B['confirm']()
    assert not B['REMOVE'].exists() and (B['PENDING'] / 'ready.json').exists()
    B['discard']()
    ok('a removal and a restore never wait together')

    # nothing waiting: nothing happens
    assert B['apply_removal'](mover(bin_)) is None and not bin_.exists()

    # damaged requests remove nothing and are used up
    for damaged in ('not json', json.dumps(dict(format=1, groups=['chats', '../../x'])), json.dumps(dict(format=9, groups=['chats'])), json.dumps(dict(format=1, groups=[]))):
        B['REMOVE'].write_text(damaged)
        r = B['apply_removal'](mover(bin_))
        assert r and 'nothing was removed' in r['error'] and not bin_.exists() and not B['REMOVE'].exists(), r
    os.symlink('/etc/hosts', B['REMOVE']); r = B['apply_removal'](mover(bin_))
    assert 'nothing was removed' in r['error'] and not os.path.lexists(B['REMOVE']) and not bin_.exists()
    ok('damaged, foreign or linked requests remove nothing and are not retried')

    # chats and models chosen: their real items go to the Trash, everything else stays
    B['schedule_removal'](['chats', 'models'])
    r = B['apply_removal'](mover(bin_))
    gone = ('history.db', 'history.db-wal', 'session.json', 'artifacts', 'cases', 'knowledge', 'drafts', 'hf-local')
    assert all(not os.path.lexists(n) for n in gone), [n for n in gone if os.path.lexists(n)]
    assert sorted(r['moved']) == sorted(gone) and r['linked'] == ['models'] and not r['failed'], r
    assert r['bytes'] >= 3500 and r['groups'][0].startswith('Chats'), r
    for kept in ('app.log', 'health.jsonl', 'Backups', 'safe-mode', 'active-model.json'):
        assert os.path.lexists(kept), kept
    assert os.path.islink('models') and pathlib.Path(t, 'engines/models/kept').read_text() == 'm'
    assert os.path.islink('Qwen4-35B-A3B-Uncensored-MLX-oQ4e-MTP') and pathlib.Path(t, 'engines/Qwen4/weights').read_text() == 'w' * 100
    moved_names = sorted(p.name.split('-', 1)[1] for p in bin_.iterdir())
    assert moved_names == sorted(gone), moved_names                      # all of it can be put back from the Trash
    assert (bin_ / [p.name for p in bin_.iterdir() if p.name.endswith('artifacts')][0] / 'link-out').is_symlink()
    assert not B['REMOVE'].exists()
    ok('chosen groups go to the Trash whole; logs, backups, safe mode, the model choice, linked engines and their files stay')

    # what the agent, skills and plugins keep belongs to the owner's data as well
    kept = ('checkpoints/1/0', 'skills/mine/SKILL.md', 'plugins/shop/server.py', 'tooldata/1/notes', 'servers.json')
    for f in kept: pathlib.Path(f).parent.mkdir(parents=True, exist_ok=True); pathlib.Path(f).write_text('mine')
    os.symlink((pathlib.Path(t) / 'engines').resolve(), 'skills/link-out')
    B['schedule_removal'](['chats']); r = B['apply_removal'](mover(bin_)); left = [f.split('/')[0] for f in kept if os.path.lexists(f.split('/')[0])]
    assert not left and sorted(r['moved']) == ['checkpoints', 'plugins', 'servers.json', 'skills', 'tooldata'] and 'skills, plugins' in r['groups'][0], (left, r)
    ok("the agent's undo copies, skills, plugins and the folders of connections go to the Trash with the chats")

    # a damaged history that was kept holds chats too, whatever time or number stands in its name
    kept = ('history.damaged-20261201-101500.db', 'history.damaged-20261201-101500-2.db', 'history.damaged-20261201-101500.db-journal')
    for f in kept: pathlib.Path(f).write_text('old chats ' * 50)
    os.symlink((pathlib.Path(t) / 'engines/Qwen4/weights').resolve(), 'history.damaged-link.db')
    info = {g['group']: g for g in B['removable']()}['chats']; assert sorted(info['items']) == sorted(kept) and info['bytes'] == 1500 and 'history.damaged-link.db' in info['linked'], info
    B['schedule_removal'](['chats']); r = B['apply_removal'](mover(bin_)); assert sorted(r['moved']) == sorted(kept) and r['bytes'] == 1500 and 'history.damaged-link.db' in r['linked'] and not r['failed'], r
    assert [f for f in os.listdir('.') if f.startswith('history.')] == ['history.damaged-link.db'] and pathlib.Path(t, 'engines/Qwen4/weights').read_text() == 'w' * 100; os.unlink('history.damaged-link.db')
    ok('a damaged history that was kept goes to the Trash with the chats and is counted; a link of that name stays')

    # a failed move is reported once and the rest still moves
    B['schedule_removal'](['logs', 'backups'])
    def stubborn(p):
        if p.name == 'Backups': raise OSError('busy')
        mover(bin_)(p)
    r = B['apply_removal'](stubborn)
    assert r['failed'] == ['Backups'] and 'app.log' in r['moved'] and not os.path.lexists('app.log') and os.path.isdir('Backups'), r
    assert not B['REMOVE'].exists() and B['apply_removal'](stubborn) is None
    ok('a failed move is reported, the rest still moves, and it is not retried at every start')

    # the first start after a removal: the folders for files are there again before anything needs them
    import ast, traceback, types
    for f in ('studio.py', 'release.py'):
        body = ast.parse(pathlib.Path(here, f).read_text()).body; at = {getattr(n.targets[0], 'id', ''): k for k, n in enumerate(body) if isinstance(n, ast.Assign)}
        last = next(k for k, n in enumerate(body) if isinstance(n, ast.Assign) and 'opened' in ast.unparse(n) and 'store' in ast.unparse(n.targets[0]))
        first = next(k for k, n in enumerate(body) if isinstance(n, ast.Assign) and 'apply_removal' in ast.unparse(n)); pathlib.Path('artifacts').mkdir(exist_ok=True); pathlib.Path('hf-local').mkdir(exist_ok=True)
        B['schedule_removal'](['chats']); space = dict(os=os, traceback=traceback, runpy=runpy, backup=types.SimpleNamespace(**B), startup_trash=mover(bin_)); part = [n for n in body[first - (0 if 'hadmodels' not in at or at['hadmodels'] == first else 1):last] if 'attachments' not in ast.unparse(n)]
        exec(compile(ast.Module(part, []), f, 'exec'), space); assert space['removed'] and all(os.path.isdir(d) for d in ('artifacts', 'hf-local')), (f, space['removed'])
    ok('after a removal the folders for files are made again before the chats are opened')

    # nothing outside the data folder was ever touched
    assert sorted(os.listdir(pathlib.Path(t, 'engines'))) == ['Qwen4', 'models']
    ok('nothing outside the data folder was touched')

    # what the launcher had made and a removal or a restore took away is there again before the first file is attached
    os.path.lexists('artifacts') and mover(bin_)(pathlib.Path('artifacts')); B['folders'](); B['folders']()
    assert os.path.isdir('artifacts') and os.stat('artifacts').st_mode & 0o777 == 0o700 and os.path.isdir('hf-local')
    start = (here / 'release.py').read_text(); assert start.index('backup.apply_removal(') < start.index('backup.apply_pending()') < start.index('backup.folders()') < start.index("runpy.run_path('store.py')['opened']")
    ok('the folders for files are made again after a removal')
    os.chdir(here)
print('PASS remove data from this Mac: chosen groups only, real items only, to the Trash, damaged requests refused')
