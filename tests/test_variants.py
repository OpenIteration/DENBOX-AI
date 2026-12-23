"""The GGUF models inside a repository, against a stand-in for Hugging Face: each with its own size and estimate, a split one as one entry, a
picture part only where it is certain whose it is, and the reason where one cannot be used. No connection, no download."""
import io, json, os, pathlib, runpy, tempfile, types
M = runpy.run_path('models.py'); G = M['details'].__globals__; GB = 2**30; SHA = 'c' * 40; G['memory_gb'] = lambda: 32.0; asked = []


def repo(*files, **more):
    """details() of a made-up repository. files: name, or (name, GB), or (name, GB, checksum)"""
    row = lambda f: (lambda n, g=1, sha='a' * 64: dict(rfilename=n, **({} if g is None else dict(size=int(g * GB))), **({} if sha is None else dict(lfs=dict(sha256=sha)))))(*([f] if isinstance(f, str) else f))
    d = dict(dict(id='maker/Small-GGUF', sha=SHA, gated=False, cardData=dict(license='mit', base_model='origin/Small'), gguf=dict(architecture='llama', context_length=8192), siblings=[*map(row, files)]), **more)
    def answer(req, timeout=None): asked.append((req.full_url, dict(req.header_items()))); r = io.BytesIO(json.dumps(d).encode()); r.headers = {}; return r
    G['_opener'] = types.SimpleNamespace(open=answer); return M['details']('maker/Small-GGUF')
def seen(*files, supported=None, ceiling=None, free=100 * GB, **more): return {v['id']: v for v in M['variants'](repo(*files, **more), supported, ceiling, free)}


# Each variant by itself, smallest first; a split one is one entry; other files are not models
v = seen(('Small-Q8_0.gguf', 8), ('Small-Q4_K_M.gguf', 4), ('Q6/Small-UD-Q6_K_XL-00002-of-00002.gguf', 2), ('Q6/Small-UD-Q6_K_XL-00001-of-00002.gguf', 4), 'Small.imatrix.gguf', ('README.md', 0), ('../x-Q2_K.gguf', 1), ('.hidden-Q2_K.gguf', 1))
assert list(v) == ['Q4_K_M', 'UD-Q6_K_XL', 'Q8_0'] and [x['size'] // GB for x in v.values()] == [4, 6, 8] and all(x['status'] == 'supported' and not x['reasons'] for x in v.values()), v
assert v['UD-Q6_K_XL']['parts'] == 2 and v['UD-Q6_K_XL']['files'] == ['Q6/Small-UD-Q6_K_XL-0000%d-of-00002.gguf' % i for i in (1, 2)] and v['Q8_0']['parts'] == 1
assert [x['need'] for x in v.values()] == [6.1, 8.4, 10.7] and all(x['fits'] == 'within' for x in v.values()) and v['Q4_K_M']['storage'] == dict(required=6 * GB, shortfall=0)
v = seen(('a-Q4_0.gguf', 4), ('b-Q4_0.gguf', 5), 'plain.gguf'); assert len(v) == 3 and all(k.startswith(('Q4_0-', 'file-')) for k in v) and {x['name'] for x in v.values()} == {'a-Q4_0', 'b-Q4_0', 'plain'}   # the same label twice: still apart
print('ok   each variant has its own size, memory and disk needs, and a split model is one entry')

# Where it is from
i = repo('a-Q4_0.gguf'); assert (i['publisher'], i['made_from'], i['commit'], i['license'], i['context'], i['architecture']) == ('maker', ['origin/Small'], SHA, 'mit', 8192, 'llama')
assert repo('a.gguf', cardData=dict(license='other', license_name='small-licence'))['license'] == 'small-licence' and repo('a.gguf', cardData=dict(license=['mit', 'gemma']))['license'] == 'mit, gemma' and repo('a.gguf', cardData={})['license'] is None
i = repo('a.gguf', cardData=dict(base_model=['x/y', '<b>', 5]), gguf=dict(architecture='<b>', context_length='9')); assert i['made_from'] == ['x/y'] and i['architecture'] is None and i['context'] is None
print('ok   publisher, origin, licence and exact revision come from the repository, and what it does not say stays unknown')

# Why one cannot be used, or is not known; the others are not touched by it
why = lambda x, state, *words: (x['status'] == state and all(any(w in r for r in x['reasons']) for w in words)) or (_ for _ in ()).throw(AssertionError((x, state, words)))
v = seen('s-Q4_0.gguf', ('s-Q8_0-00001-of-00003.gguf', 2), ('s-Q8_0-00003-of-00003.gguf', 2), ('s-F16.gguf', 500), ('s-Q5_0.gguf', None), ('s-Q6_K.gguf', 1, None), ('s-Q2_K.gguf', 0), ('s-Q3_K-00005-of-00002.gguf', 1))
assert v['Q4_0']['status'] == 'supported' and v['Q8_0']['size'] is None and v['Q8_0']['need'] is None and v['F16']['fits'] == 'over' and v['F16']['storage']['shortfall'] == 402 * GB and v['Q5_0']['storage'] is None
why(v['Q8_0'], 'incompatible', '1 of its 3 parts are not in the repository'); why(v['F16'], 'incompatible', 'Needs about 576.5 GB'); why(v['Q5_0'], 'unknown', 'size is not published'); why(v['Q6_K'], 'unknown', 'No checksum'); why(v['Q2_K'], 'incompatible', 'empty'); why(v['Q3_K'], 'incompatible', 'cannot be right')
for x in seen('s-Q4_0.gguf', 's-Q8_0.gguf', gated='manual').values(): why(x, 'incompatible', 'access approval')
why(seen('s-Q4_0.gguf', gguf=dict(architecture='future'))['Q4_0'], 'incompatible', 'does not support this kind of model (future)'); why(seen('s-Q4_0.gguf', gguf=dict(architecture='bert'))['Q4_0'], 'incompatible', 'does not answer messages'); why(seen('s-Q4_0.gguf', gguf=None)['Q4_0'], 'unknown', 'does not say what kind of model')
why(seen('s-Q4_0.gguf', supported=dict(gguf=False))['Q4_0'], 'incompatible', 'missing the built-in llama.cpp engine')
v = seen(('s-Q4_0.gguf', 20), ceiling=8 * 1024)['Q4_0']; assert v['fits'] == 'over' and v['status'] == 'supported'   # a lowered limit says so, but can be raised again
print('ok   gated, missing, damaged, too large and unknown are each said for the variant they concern')

# A picture part: only where one model and one part are there, and the engine pairs that kind
sees = dict(gguf=dict(architecture='qwen3vl')); two = ['s-Q4_K_M.gguf', 's-Q8_0.gguf']
v = seen(*two, ('mmproj-s-f32.gguf', 2), ('mmproj-s-F16.gguf', 1), **sees); assert all(x['picture'] == 'mmproj-s-F16.gguf' and x['pictureWhy'] is None and x['size'] == 2 * GB and x['need'] == 4.8 for x in v.values()) and len(v) == 2, v
for files, more, said in (([*two], sees, 'is not in this repository'), ([*two, 'mmproj-s-F16.gguf'], dict(gguf=dict(architecture='llama')), 'knows no picture part'), ([*two, 'other-9B-Q4_0.gguf', 'mmproj-s-F16.gguf'], sees, 'not certain which picture part'),
                          ([*two, 'mmproj-s-F16.gguf', 'mmproj-other-F16.gguf'], sees, 'not certain which picture part'), ([*two, ('mmproj-s-F16.gguf', 1, None)], sees, 'no size or checksum'), ([*two, 'mmproj-s-F16.gguf'], dict(gguf=None), 'is not known')):
    for x in seen(*files, **more).values(): assert x['picture'] is None and said in x['pictureWhy'] and x['size'] == GB, (said, x)
assert seen(*two)['Q8_0']['pictureWhy'] is None   # an ordinary text model says nothing about pictures
print('ok   a picture part goes only with the model it certainly belongs to')

assert all(u.startswith('https://huggingface.co/api/models/maker/Small-GGUF/revision/main?') and {k.lower() for k in h} == {'user-agent'} for u, h in asked)
print('PASS variants')
