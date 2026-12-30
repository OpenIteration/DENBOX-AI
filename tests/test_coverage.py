"""The index of what other local AI programs can do (.engineering/coverage) is whole, and its audit notices what it is for: a feature without an answer, an exclusion without a
reason, a claim without evidence, a file that is gone, and an address, command or flag of our own that nobody wrote down."""
import copy, pathlib, runpy
A = runpy.run_path('.engineering/coverage/audit.py'); up, own, rules = A['load'](); check = lambda u=up, o=own, r=rules: A['problems'](u, o, r)
assert not check(), check()[:9]
assert A['page'](up, own, rules) == pathlib.Path('.engineering/coverage/COVERAGE.md').read_text(), 'run python3 .engineering/coverage/audit.py --write'
def notices(words, change):
    u, o, r = copy.deepcopy((up, own, rules)); change(u, o, r); got = check(u, o, r); assert any(words in g for g in got), (words, got[:5])
row = lambda o, i: next(r for r in o['rows'] if r['id'] == i)
notices('no line of map.tsv for new.feature', lambda u, o, r: u['rows'].append(dict(up['rows'][0], id='new.feature')))
notices('no fixed link', lambda u, o, r: u['rows'][0].update(link='https://github.com/ollama/ollama/blob/main/cmd/cmd.go'))
notices('fits nothing', lambda u, o, r: r.append(dict(pattern='nobody', result='gap', rows='', note='', line=9999)))
notices('excludes without a reason', lambda u, o, r: next(q for q in r if q['result'] == 'no').update(note=''))
notices('says yes without one of our rows', lambda u, o, r: next(q for q in r if q['result'] == 'have').update(rows=''))
notices('which is not in denbox.json', lambda u, o, r: next(q for q in r if q['result'] == 'have').update(rows='mac.magic'))
notices('without evidence', lambda u, o, r: row(o, 'mac.api')['mac'].update(evidence='', tests=[]))
notices('verified without a test', lambda u, o, r: row(o, 'mac.api')['mac'].update(tests=[]))
notices('is gone', lambda u, o, r: row(o, 'mac.api')['mac'].update(files=['nowhere.py']))
notices('not in the index: /v1/chat/completions', lambda u, o, r: row(o, 'mac.api')['mac']['outside'].remove('/v1/chat/completions'))
notices('not in the index: --temperature', lambda u, o, r: row(o, 'mac.cli')['mac']['outside'].remove('--temperature'))
notices('which the code does not have', lambda u, o, r: row(o, 'mac.api')['mac']['outside'].append('/v1/magic'))
mine = {r['id']: r for r in own['rows']}; fake = dict(a=dict(mac=dict(status='verified')), b=dict(mac=dict(status='untested'))); side = A['side']
assert side(dict(result='have', rows='a'), fake, 'mac') == 'verified' and side(dict(result='have', rows='a b'), fake, 'mac') == 'untested' and side(dict(result='part', rows='a'), fake, 'mac') == 'partial' and side(dict(result='gap', rows='a'), fake, 'mac') == 'unbuilt'   # never more than the weakest
print('PASS coverage index: %d features of others, %d of ours, each assigned, and twelve kinds of fault are noticed' % (len(up['rows']), len(own['rows'])))
