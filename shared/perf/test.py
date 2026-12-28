"""Tests the checker: a record that claims more than its runs show must be refused. Runs on every system, without an app."""
import copy, pathlib, runpy

C = runpy.run_path(str(pathlib.Path(__file__).resolve().parent / 'check.py'))
good, problems = C['load']('example.json'), C['problems']
assert problems(good) == [], problems(good)
assert good['data'] == 'example' and [r['n'] for r in good['runs'] if r['why']] == [7] and good['runs'][6]['why'] == ['other_load']


def spoiled(change, says):
    x = copy.deepcopy(good)
    change(x)
    assert any(says in p for p in problems(x)), (says, problems(x))


def judged(change, *why, run=None):
    """After an honest change, the record is in order again once it says itself what is wrong."""
    x = copy.deepcopy(good)
    change(x)
    for r in x['runs']: r['why'] = C['run_faults'](r)
    x['summary'], x['verdict'] = C['summary'](x), C['verdict'](x)
    assert problems(x) == [] and x['verdict'] == dict(valid=not why, why=list(why), not_measured=x['verdict']['not_measured']), (why, x['verdict'], problems(x))
    assert run is None or run in x['runs'][3]['why'], (run, x['runs'][3]['why'])


spoiled(lambda x: x['runs'].pop(6), 'numbered')                                        # a bad run was left out
spoiled(lambda x: x['runs'][6].update(why=[]), 'run 7: says good')
spoiled(lambda x: x['summary'][1]['write_tokens_per_s'].update(median=120), 'summary')
spoiled(lambda x: x['app'].update(changed=True), 'verdict')
spoiled(lambda x: x['prompt'].update(sha256='0' * 64), 'none of prompts.json')
spoiled(lambda x: x['runs'][0]['tokens_per_s'].update(read=900.0), 'reading speed')
spoiled(lambda x: x.update(note='Measured carefully.'), 'example data')
spoiled(lambda x: x['machine'].update(model='/Users/mirela'), 'names a person')
spoiled(lambda x: x['machine'].update(model='mirela@example.org'), 'names a person')
spoiled(lambda x: x['model']['files'][0].update(name='/Users/mirela/a.gguf'), 'names a person')
spoiled(lambda x: x['machine']['memory'].update(unit='Gb'), 'known words')
spoiled(lambda x: x['machine'].update(serial='1'), 'unknown fields')
warm = lambda **k: lambda x: x['runs'][3].update(k)
part = lambda name, **k: lambda x: x['runs'][3][name].update(k)
judged(lambda x: None)
judged(lambda x: x['model']['files'].extend(dict(name=n, bytes=b, sha256='0' * 64) for n, b in (('added.txt', 0), ('logo@2x.png', 9))))   # an empty file, and a name that only looks like an address
judged(part('before', cpu_percent=40), 'too_few', run='other_load')
judged(part('after', gpu_percent=60), 'too_few', run='other_load')
judged(part('after', swap_mb=300), 'too_few', run='memory')
judged(part('after', heat='hot'), 'too_few', run='heat')
judged(part('after', mains=False), 'too_few', run='power')
judged(part('before', cpu_percent=None), 'too_few', run='unmeasured')
judged(part('before', heat=None))                                                      # allowed, and named under not_measured
judged(part('tokens', answer=40), 'too_few', run='short')
judged(part('tokens_per_s', write=300.0), 'too_few', run='numbers')
judged(part('ms', first_text=900), 'too_few', run='numbers')
judged(part('ms', load=0), 'too_few', run='kind')
judged(warm(read_before=False), 'too_few', run='kind')
judged(warm(error='The engine stopped.'), 'too_few', run='failed')
judged(lambda x: x['app'].update(commit=None), 'incomplete')
judged(lambda x: x['model']['files'][0].update(sha256=None), 'incomplete')
judged(lambda x: x['power'].update(saving=True), 'saving_power')
judged(part('ms', first_token=1900, first_text=1920, total=5890), 'unsteady')


def quick(*at):   # following answers of a small model, whose first words come after a few hundredths of a second
    def change(x):
        for r, ms in zip([copy.deepcopy(r) for r in x['runs'] if r['kind'] == 'warm' and not r['why']], at):
            back = r['ms']['first_text'] - ms; r['ms'] = dict({k: v - back for k, v in r['ms'].items()}, load=0)
            x['runs'].append(dict(r, kind='kept', n=len(x['runs']) + 1))
    return change


judged(quick(54, 26, 35, 28, 42))                                                      # nobody notices a few hundredths of a second
judged(quick(54, 26, 35, 28, 142), 'unsteady')
print('PASS the check of performance records')
