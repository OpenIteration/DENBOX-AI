"""Checks performance records: the form (schema.json) and whether the record itself says honestly what counts.
   python check.py [record.json ...]     without a file: example.json and the prompts

The rules are those of docs/PERFORMANCE_PROTOCOL.md. A record of a bad measurement is fine as long as it says so."""
import hashlib, pathlib, re, runpy, statistics, sys

HERE = pathlib.Path(__file__).resolve().parent
S = runpy.run_path(str(HERE.parent / 'schema.py'))
load = lambda name: S['strict']((HERE / name).read_text('utf-8'))
SCHEMA = load('schema.json')
BUSY, SWAP_MB, TOKENS, SPREAD = 10, 64, 128, .2     # percent of others, growth, shortest answer, (highest - lowest) / median
NOTICED = 100                                       # ms: a first text that comes less than this earlier or later makes no difference to anybody
REPEATS = dict(cold=3, warm=5, kept=5)
READ_FROM = 512                                     # shorter prompts say nothing about reading speed


def run_faults(r):
    """Why a run does not count. The words are the same in every app."""
    a, b, t, made, out = r['before'], r['after'], r['ms'], r['tokens']['reasoning'] + r['tokens']['answer'], []
    if r['error'] is not None or None in t.values() or r['tokens_per_s']['write'] is None: return ['failed']
    if any(s[k] is None for s in (a, b) for k in ('cpu_percent', 'memory_pressure', 'swap_mb', 'mains')): return ['unmeasured']
    if any(s['cpu_percent'] > BUSY or (s['gpu_percent'] or 0) > BUSY for s in (a, b)): out.append('other_load')
    if a['memory_pressure'] != 'normal' or b['memory_pressure'] != 'normal' or b['swap_mb'] - a['swap_mb'] > SWAP_MB: out.append('memory')
    if {a['heat'], b['heat']} - {'normal', None}: out.append('heat')
    if a['mains'] != b['mains']: out.append('power')
    if made < TOKENS: out.append('short')
    if r['read_before'] == (r['kind'] == 'cold') or (t['load'] == 0) != (r['kind'] == 'kept'): out.append('kind')
    speed = (made - 1) * 1000 / max(1, t['total'] - t['first_token'])
    if not t['load'] <= t['first_token'] <= t['first_text'] <= t['total'] or made >= TOKENS and abs(r['tokens_per_s']['write'] / speed - 1) > .1: out.append('numbers')
    return out


def summary(x):
    spread = lambda v: dict(median=round(statistics.median(v), 1), lowest=min(v), highest=max(v))
    out = []
    for kind in REPEATS:
        good = [r for r in x['runs'] if r['kind'] == kind and not run_faults(r)]
        if good: out.append(dict(kind=kind, runs=len(good), first_text_ms=spread([r['ms']['first_text'] for r in good]), total_ms=spread([r['ms']['total'] for r in good]), write_tokens_per_s=spread([r['tokens_per_s']['write'] for r in good])))
    return out


def verdict(x):
    why, short = [], {s['kind']: s for s in summary(x)}
    known = [x['app']['commit'], x['os']['build'], x['power']['source'], x['power']['saving'], x['runtime']['version'], *[f['sha256'] for f in x['model']['files']]]
    if x['model']['repository'] is not None: known.append(x['model']['revision'])
    if None in known: why.append('incomplete')
    if x['app']['changed']: why.append('changed_app')
    if x['power']['saving'] or x['power']['source'] == 'battery': why.append('saving_power')
    if any(k not in short or short[k]['runs'] < REPEATS[k] for k in {r['kind'] for r in x['runs']}): why.append('too_few')
    if any((s[k]['highest'] - s[k]['lowest']) > max(SPREAD * s[k]['median'], least) for s in short.values() for k, least in (('first_text_ms', NOTICED), ('write_tokens_per_s', 0))): why.append('unsteady')
    missing = [k for k in ('gpu_percent', 'heat') if any(r[s][k] is None for r in x['runs'] for s in ('before', 'after'))]
    return dict(valid=not why, why=why, not_measured=missing)


def message(p):
    """The whole text of a prompt, with its document."""
    if not p['document']: return p['text']
    fixtures = runpy.run_path(str(HERE.parent / 'fixtures' / 'make.py'))
    return fixtures['files'](fixtures['world']())[p['document']].decode('utf-8')[:p['characters']] + '\n\n' + p['text']


def problems(x):
    out = S['errors'](x, SCHEMA)
    if out: return out
    if [r['n'] for r in x['runs']] != list(range(1, len(x['runs']) + 1)): out.append('the runs are not numbered 1, 2, 3 …: all runs have to be in the record, bad ones too')
    out += ['run %d: says %s, but it is %s' % (r['n'], r['why'] or 'good', run_faults(r) or 'good') for r in x['runs'] if r['why'] != run_faults(r)]
    if x['summary'] != summary(x): out.append('the summary does not follow from the good runs')
    if x['verdict'] != verdict(x): out.append('the verdict should be %s' % verdict(x))
    known = {p['id']: p['sha256'] for p in load('prompts.json')['prompts']}
    if known.get(x['prompt']['id']) != x['prompt']['sha256']: out.append('the prompt is none of prompts.json')
    if any((r['tokens_per_s']['read'] is not None) and x['prompt']['tokens'] < READ_FROM for r in x['runs']): out.append('a reading speed from a prompt under %d tokens' % READ_FROM)
    if x['data'] == 'example' and not x['note'].startswith('EXAMPLE'): out.append('example data has to say so at the start of its note')
    text = str(x); spoken = str(dict(x, model=dict(x['model'], files=[])))   # a file name such as logo@2x.png is no address
    if re.search(r'/Users/|/home/|[A-Za-z]:\\+Users', text) or re.search(r'@[\w-]+\.\w', spoken): out.append('it names a person or a private folder')
    return out


def main():
    files = [pathlib.Path(f) for f in sys.argv[1:]] or [HERE / 'example.json']
    bad = ['%s: %s' % (f.name, p) for f in files for p in problems(S['strict'](f.read_text('utf-8')))]
    if not sys.argv[1:]: bad += ['prompt %s: the text gives another SHA-256' % p['id'] for p in load('prompts.json')['prompts'] if hashlib.sha256(message(p).encode('utf-8')).hexdigest() != p['sha256']]
    print('\n'.join(bad) or 'PASS performance records: %d in order' % len(files))
    return bool(bad)


if __name__ == '__main__': sys.exit(main())
