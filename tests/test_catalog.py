"""The catalogue of models against a stand-in for Hugging Face: MLX and GGUF, pages, what is said to be known, and the saved copy.
No connection is made and no model is downloaded."""
import io, json, os, pathlib, runpy, shutil, tempfile, time, types, urllib.error, urllib.parse
here = pathlib.Path.cwd(); P = pathlib.Path; GB = 2**30; asked = []
SHA = lambda n: '%040x' % n


def made(n, form, **more):
    d = dict(id='maker%d/%s-%s-%03d' % (n % 3, 'Qwen' if n % 2 else 'Llama', form.upper(), n), sha=SHA(n + (5000 if form == 'gguf' else 1)), downloads=10000 - 10 * n - (5 if form == 'gguf' else 0), likes=n, lastModified='2026-0%d-01T00:00:00.000Z' % (1 + n % 9), pipeline_tag='image-text-to-text' if n % 5 == 0 else 'text-generation', gated=False,
             tags=[form, 'license:' + ('mit' if n % 2 else 'apache-2.0')], library_name=form)
    if form == 'mlx': d.update(safetensors=dict(parameters=dict(F16=GB // 2)), siblings=[dict(rfilename='model.safetensors'), dict(rfilename='config.json')])
    else: d.update(gguf=dict(architecture='llama', total=8 * 10**9, context_length=8192, chat_template='x' * 50), siblings=[dict(rfilename='m-Q4.gguf'), dict(rfilename='m-Q8.gguf')])
    return dict(d, **more)


LIST = dict(mlx=[made(n, 'mlx') for n in range(45)], gguf=[made(n, 'gguf') for n in range(70)])
LIST['mlx'][3].update(gated='manual'); LIST['mlx'][4]['tags'].append('custom_code'); LIST['mlx'][5].update(safetensors=dict(parameters=dict(F16=4096 * GB))); LIST['mlx'][6].update(safetensors=dict(parameters=dict(U32=4096 * GB))); LIST['mlx'][7].pop('safetensors')
LIST['gguf'][1]['gguf'].update(architecture='madeup'); LIST['gguf'][2].pop('gguf'); LIST['gguf'][3]['gguf'].update(architecture='<b>x</b>'); LIST['mlx'][8].update(sha='main')
away = []


class Hub:
    """Answers like huggingface.co/api: one tag, words, kind, order, pages by a cursor."""
    def open(self, req, timeout=None):
        u = urllib.parse.urlsplit(req.full_url); q = {k: v for k, v in urllib.parse.parse_qs(u.query, keep_blank_values=True).items()}; asked.append((u, q, dict(req.header_items()), req.data)); assert u.scheme == 'https' and u.netloc == 'huggingface.co'
        if away: raise away[0]
        head = {}
        if u.path == '/api/models':
            rows = [r for r in LIST[q['filter'][0]] if all(w in r['id'].lower() for w in q['search'][0].lower().split()) and q.get('pipeline_tag', [r['pipeline_tag']])[0] == r['pipeline_tag']]
            rows.sort(key=lambda r: r[q['sort'][0]], reverse=True); at = int(q.get('cursor', ['0'])[0]); n = int(q['limit'][0]); v = rows[at:at + n]
            if at + n < len(rows): head = dict(Link='<https://huggingface.co/api/models?cursor=%d>; rel="next"' % (at + n))
        else: v = next(dict(r, siblings=[dict(rfilename=s['rfilename'], size=(4 if 'Q4' in s['rfilename'] else 8) * GB, lfs=dict(sha256='f' * 64)) for s in r['siblings']]) for f in LIST for r in LIST[f] if u.path == '/api/models/%s/revision/main' % r['id'])
        r = io.BytesIO(json.dumps(v).encode()); r.headers = head; return r


with tempfile.TemporaryDirectory() as t:
    for f in ('models.py', 'flight.py', 'online.py', 'backends.py', 'servers.py', 'tested.py', 'tested.json', 'llamacpp.py', 'doctor.py'): shutil.copy(f, t)
    os.chdir(t); M = runpy.run_path('models.py'); G = M['catalog'].__globals__; G['_opener'] = Hub(); G['memory_gb'] = lambda: 32.0; clock = [1_800_000_000.0]; G['time'] = types.SimpleNamespace(time=lambda: clock[0], sleep=lambda s: None); catalog = M['catalog']; names = lambda v: [r['repo'] for r in v['rows']]
    assert not asked and not P('models').exists()   # loading the module asks nothing

    # Pages of both forms: nothing twice, nothing left out, in one order
    for form, total in (('mlx', 45), ('gguf', 70), ('both', 115)):
        got = []; page = 0
        while True:
            v = catalog(form=form, page=page); got += v['rows']; assert not v['saved'] and v['at'] == clock[0] and v['warning'] is None; page += 1
            if not v['more']: break
        want = LIST['mlx'] * (form != 'gguf') + LIST['gguf'] * (form != 'mlx'); assert len(got) == total == len({r['repo'] for r in got}) and {r['repo'] for r in got} == {r['id'] for r in want}, (form, len(got))
        assert all([r['downloads'] for r in got[a:b]] == sorted([r['downloads'] for r in got[a:b]], reverse=True) for a, b in ((0, 30), (30, 45)))
    assert {q['filter'][0] for _, q, _, _ in asked} == {'mlx', 'gguf'}
    v = catalog('  qwen   gguf ', 'image-text-to-text', 'likes', form='gguf'); assert names(v) and all('Qwen-GGUF' in n for n in names(v)) and all(r['pipeline'] == 'image-text-to-text' for r in v['rows']) and [r['likes'] for r in v['rows']] == sorted((r['likes'] for r in v['rows']), reverse=True)
    print('ok   MLX and GGUF models in pages: nothing twice, nothing left out, in the chosen order')

    # What a request holds: the words typed and fixed fields, no account, no address of this Mac, no other header
    for u, q, head, data in asked: assert set(q) <= {'search', 'filter', 'sort', 'direction', 'limit', 'expand', 'pipeline_tag', 'cursor', 'skip'} and data is None and {k.lower() for k in head} == {'user-agent'} and head['User-agent'] == M['UA'] and u.path == '/api/models'
    assert {q['search'][0] for _, q, _, _ in asked} == {'', 'qwen gguf'}
    print('ok   a request holds the words that were typed, and nothing about the owner or this Mac')

    # What is known, and what is not
    r = {n['repo'].split('-', 1)[1]: n for n in catalog(form='mlx')['rows']}; row = lambda n, form='MLX': r['%s-%03d' % (form, n)]
    assert row(0)['fits'] == 'within' and row(5)['fits'] == 'over' and row(6)['fits'] == row(7)['fits'] == 'unknown' and row(6)['weightCeiling'] and row(7)['weightBytes'] is None
    assert 'approval' in row(3)['blocked'] and 'program code' in row(4)['blocked'] and not row(0)['blocked'] and all(x['tested'] == 'untested' for x in r.values()) and row(8)['commit'] is None and row(0)['license'] == 'apache-2.0'
    r = {n['repo'].split('-', 1)[1]: n for n in catalog(form='gguf')['rows']}; g = lambda n: row(n, 'GGUF')
    assert all(x['format'] == 'GGUF' and x['fits'] == 'unknown' and x['tested'] == 'untested' and x['weightBytes'] is None for x in r.values()) and 'madeup' in g(1)['blocked'] and not g(0)['blocked'] and g(0)['architecture'] == 'llama' and g(2)['architecture'] is None and not g(2)['blocked'] and g(3)['architecture'] is None
    # A result counts for the revision it was made with, and for the engine as it is now
    T = M['TESTED']
    for n in ('mlx', 'mlx-lm', 'mlx-vlm', 'transformers'): d = P(T['SITE'], n.replace('-', '_') + '-1.0.dist-info'); d.mkdir(parents=True); (d / 'METADATA').write_text('Metadata-Version: 2.1\nName: %s\nVersion: 1.0\n' % n)
    for n, ok in ((1, True), (2, False)): x = LIST['mlx'][n]; e = dict(runtime='bundled', repo=x['id'], commit=x['sha'], kind='text'); assert T['record']('k%d' % n, e, T['identity']('k%d' % n, e), dict(ok=ok, load_s=1, peak_gb=1, tokens_per_s=1))
    r = {n['repo'].split('-', 1)[1]: n for n in catalog(form='mlx')['rows']}; assert (row(1)['tested'], row(2)['tested'], row(9)['tested']) == ('passed', 'failed', 'untested') and 'on this Mac' in row(1)['testedText'] and sum(x['tested'] != 'untested' for x in r.values()) == 2
    LIST['mlx'][1]['sha'] = SHA(999); clock[0] += 700; r = {n['repo'].split('-', 1)[1]: n for n in catalog(form='mlx')['rows']}; assert row(1)['tested'] == 'untested'   # the publisher changed it
    print('ok   tested, too large and blocked are said only where that is known; everything else is “unknown”')

    # Opened: a GGUF repository names its files and stays unknown; nothing here downloads it
    i = M['details'](LIST['gguf'][0]['id']); assert [f['size'] // GB for f in i['gguf']] == [4, 8]; state, why, _ = M['compatibility'](i, dict(lm={'llama'}, vlm=set()), None); assert state == 'unknown' and 'several variants' in why[0]
    assert M['compatibility'](dict(i, gated='auto'), dict(lm=set(), vlm=set()))[0] == 'incompatible'; M['look'](i, None); assert i['repo'] not in M['fits']()
    i = M['details'](LIST['mlx'][0]['id']); assert i['gguf'] == []

    # Without a connection: the saved copy with its date, also after a restart of the app
    first = catalog('llama', form='both'); then = clock[0]; clock[0] += 3 * 86400; away.append(urllib.error.URLError('offline')); n = len(asked)
    v = catalog('LLAMA', form='both'); assert v['saved'] and v['at'] == then and names(v) == names(first) and v['more'] == first['more'] and 'No connection' in v['warning'] and len(asked) == n + 1   # one try, no long wait
    M = runpy.run_path('models.py'); G = M['catalog'].__globals__; G['_opener'] = Hub(); G['time'] = types.SimpleNamespace(time=lambda: clock[0], sleep=lambda s: None); catalog = M['catalog']
    v = catalog('llama', form='both'); assert v['saved'] and v['at'] == then and names(v) == names(first)
    v = catalog('maker1 qwen', form='gguf'); assert v['saved'] and names(v) and all('maker1/Qwen-GGUF' in x for x in names(v)) and not v['more'] and v['at'] <= then   # never searched before: from all saved pages
    v = catalog('qwen', 'image-text-to-text', form='mlx'); assert names(v) and all(r['pipeline'] == 'image-text-to-text' and 'MLX' in r['repo'] for r in v['rows'])
    for words, page in (('nothing like this', 0), ('maker1 qwen', 1)):
        try: catalog(words, page=page); raise SystemExit('made up a result')
        except M['HubError'] as e: assert 'No connection' in str(e)
    away.clear(); v = catalog('llama', form='both'); assert not v['saved'] and v['at'] == clock[0]   # back: the present state again
    saved = json.loads(P('models/catalog.json').read_text()); assert all(set(p) == {'name', 'at', 'more', 'rows'} and not any(k in r for r in p['rows'] for k in ('tested', 'fits', 'blocked')) for p in saved)   # what is known is worked out anew each time
    for i in range(60): catalog('w%d' % i)
    assert len(json.loads(P('models/catalog.json').read_text())) == 40
    away.append(urllib.error.URLError('offline')); clock[0] += 700   # past the ten minutes a page is remembered without asking again
    for junk in ('', '{', '[1, {"at": 1}]', '[{"name": ["x"], "at": 5, "rows": [{"repo": "../x"}]}]', '[' * 100000):
        P('models/catalog.json').write_text(junk)
        try: catalog('llama', form='both'); raise SystemExit('read a damaged copy: ' + junk[:20])
        except M['HubError']: pass
    away.clear(); os.remove('models/catalog.json'); os.mkdir('models/catalog.json'); assert catalog('qwen')['rows']   # it cannot be saved: shown all the same
    print('ok   without a connection the saved copy is shown with its date; a damaged one is not used')
    os.chdir(here)

# The page: nothing before the owner opens the catalogue, and no token with a search
hub = P('hub.js').read_text(); page = hub[hub.index("PAGES['Model']=async()"):hub.index('function browseHub(')]; assert "hubAsk('recommend')" not in page and "hubAsk('search'" not in page and 'if(!hubOpen)' in page and hub.count('hubOpen=true') == 1
first = P('firstrun.js').read_text(); assert first.count('hubOpen=true') == 1 and "'Browse AI models',()=>{hubOpen=true" in first and "hubAsk('recommend'" not in first and "hubAsk('search'" not in first   # the first screen: only its button opens the catalogue
src = P('studio.py').read_text(); part = src[src.index("   elif op=='search':"):src.index("   elif op=='download':")]; assert 'hub.catalog(' in part and 'token()' not in part
print('PASS catalogue of models')
