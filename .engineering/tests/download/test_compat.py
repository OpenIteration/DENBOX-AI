"""Offline model compatibility with synthetic configs and weights."""
import importlib.util, json, os, pathlib, struct, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
results = []
GB = 2**30
SUP = dict(lm={'qwen3', 'llama'}, vlm={'qwen3_vl'})                    # what the runtime is said to load, made up
CFG = dict(model_type='qwen3', num_hidden_layers=36, num_key_value_heads=8, head_dim=128)
VCFG = dict(model_type='qwen3_vl', vision_config={}, text_config=dict(num_hidden_layers=36, num_key_value_heads=8, head_dim=128))
SHA = 'a' * 40


def f(name, size='usual'):
    size = (4 * GB if name.endswith('.safetensors') else 1000) if size == 'usual' else size      # weights 4 GB, other files small
    return dict(name=name, size=size, sha256=None if size is None else 'b' * 64, blob=None)


def info(files, **more):
    """What details() hands on for a made-up model: every file listed, and the ones that would be downloaded."""
    files = [f(x) if isinstance(x, str) else x for x in files]
    out = dict(repo='org/synthetic', commit=SHA, gated=False, custom_code=False, model_type='qwen3', files=files,
               download=[x for x in files if x['name'].endswith(('.safetensors', '.json'))], size=sum(x['size'] or 0 for x in files if x['name'].endswith(('.safetensors', '.json'))))
    out.update(more)
    return out


def main(base):
    models_py = PROJECT / 'models.py'
    def case(name, fn):
        os.chdir(tempfile.mkdtemp(prefix='profile-', dir=str(base)))
        spec = importlib.util.spec_from_file_location('models_under_test', str(models_py))
        M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
        M._opener = None                                              # no connection can be made
        M.memory_gb = lambda: 64.0                                    # the Mac, made up
        try:
            fn(M)
            results.append(('PASS', name, ''))
        except AssertionError as e:
            results.append(('FAIL', name, str(e) or 'assertion failed'))
        except Exception as e:
            results.append(('FAIL', name, '%s: %s' % (type(e).__name__, str(e)[:200])))

    def verdict(M, i, config=CFG, sup=SUP, what=''):
        try:
            status, reasons, kind = M.compatibility(i, sup, config)
        except Exception as e:
            raise AssertionError('%s: %s instead of a verdict: %s' % (what, type(e).__name__, str(e)[:80]))
        assert status in ('supported', 'incompatible', 'unknown') and isinstance(reasons, list) and all(isinstance(r, str) and r for r in reasons) and kind in ('text', 'vision')
        assert (status == 'supported') == (not reasons), '%s: %s with reasons %r' % (what, status, reasons)
        return status, ' '.join(reasons), kind

    def expect(M, what, i, status, *words, config=CFG, sup=SUP, kind=None):
        got, why, k = verdict(M, i, config, sup, what)
        assert got == status, '%s: said %s%s, expected %s' % (what, got, ' (%s)' % why if why else '', status)
        assert all(w in why for w in words), '%s: reasons %r lack %r' % (what, why, words)
        assert kind is None or k == kind, '%s: kind %s' % (what, k)

    def details_of(M, answer, repo='org/synthetic'):
        asked = []
        M._json = lambda url, token=None, tries=4: asked.append(url) or json.loads(json.dumps(answer))
        got = M.details(repo)
        assert asked == ['https://huggingface.co/api/models/%s/revision/main?blobs=true' % repo]
        return got

    def hub_answer(files, **more):
        return dict(dict(id='org/synthetic', sha=SHA, gated=False, private=False, pipeline_tag='text-generation', lastModified='2026-01-01T00:00:00.000Z', downloads=7,
                         cardData=dict(license='mit'), config=dict(model_type='qwen3'),
                         siblings=[dict(rfilename=n, size=s, blobId='c' * 40, lfs=dict(sha256='d' * 64) if n.endswith('.safetensors') else None) for n, s in files]), **more)

    # ---- defects ------------------------------------------------------------------------------------------------
    def size_not_published(M):
        M.memory_gb = lambda: 16.0
        i = info(['config.json', f('model.safetensors', None)])
        assert M.estimate(i, CFG) == 25                               # nothing to go on: it counts as a large model
        expect(M, 'weights without a published size on a 16 GB Mac', i, 'unknown', 'size')
        shards = info(['config.json', 'model-00001-of-00002.safetensors', f('model-00002-of-00002.safetensors', None)])
        expect(M, 'one of two weight files without a size', shards, 'unknown', 'size')
        from_hub = details_of(M, hub_answer([('config.json', 600), ('model.safetensors', None), ('tokenizer.json', 9000)]))
        assert from_hub['size'] == 9600
        expect(M, 'details() of a model whose weights have no size', from_hub, 'unknown', 'size')
        expect(M, 'the same with sizes', info(['config.json', f('model.safetensors', 4 * GB)]), 'supported')

    def weights_not_where_the_runtime_reads(M):
        expect(M, 'weights only in a subfolder', info(['config.json', 'onnx/model.safetensors', 'tokenizer.json']), 'incompatible', 'not where')
        expect(M, 'only an adapter file', info(['config.json', 'adapter_config.json', 'adapters.safetensors']), 'incompatible', 'not where')
        expect(M, 'weights named differently', info(['config.json', 'weights.safetensors']), 'incompatible', 'not where')
        expect(M, 'a picture model with weights only in a subfolder', info(['config.json', 'unet/weights.safetensors'], model_type='qwen3_vl'), 'incompatible', 'not where', config=VCFG)
        hidden = details_of(M, hub_answer([('config.json', 600), ('.cache/model.safetensors', 4 * GB), ('model v2.safetensors', 4 * GB), ('tokenizer.json', 9000)]))
        assert [x['name'] for x in hidden['download']] == ['config.json', 'tokenizer.json'], 'the download list holds %r' % [x['name'] for x in hidden['download']]
        expect(M, 'weights whose names the downloader refuses', hidden, 'incompatible', 'not where')
        folder = pathlib.Path('local-model'); (folder / 'unet').mkdir(parents=True)
        (folder / 'config.json').write_text(json.dumps(CFG))
        header = json.dumps({'w': dict(dtype='F32', shape=[4], data_offsets=[0, 16])}).encode()
        (folder / 'unet' / 'model.safetensors').write_bytes(struct.pack('<Q', len(header)) + header + b'\0' * 16)
        try:
            key = M.import_folder(str(folder), SUP)
        except M.HubError as e:
            assert 'not where' in str(e), str(e)
        else:
            raise AssertionError('a folder with weights only in a subfolder was installed as %s' % M.registry()[key]['state'])

    def ambiguous_or_incomplete_weights(M):
        expect(M, 'two versions of the weights side by side', info(['config.json', 'model.safetensors', 'model-q8.safetensors']), 'incompatible', 'more than one set')
        expect(M, 'a whole file next to a sharded set', info(['config.json', 'model.safetensors', 'model-00001-of-00002.safetensors', 'model-00002-of-00002.safetensors']), 'incompatible', 'more than one set')
        expect(M, 'two sharded sets', info(['config.json'] + ['model-%05d-of-00002.safetensors' % n for n in (1, 2)] + ['model-%05d-of-00003.safetensors' % n for n in (1, 2, 3)]), 'incompatible', 'more than one set')
        expect(M, 'shard 2 of 3 missing', info(['config.json', 'model-00001-of-00003.safetensors', 'model-00003-of-00003.safetensors']), 'incompatible', 'missing')
        expect(M, 'only shard 1 of 4', info(['config.json', f('model-00001-of-00004.safetensors', GB)]), 'incompatible', 'missing')
        expect(M, 'all three shards', info(['config.json'] + ['model-%05d-of-00003.safetensors' % n for n in (1, 2, 3)]), 'supported')

    def config_not_usable(M):
        vlm = info(['config.json', 'model.safetensors'], model_type='qwen3_vl')
        expect(M, 'config.json could not be fetched (a picture model by its files)', vlm, 'unknown', 'config.json', config=None)
        expect(M, 'config.json could not be fetched', info(['config.json', 'model.safetensors']), 'unknown', 'config.json', config=None)
        for odd in ([], ['qwen3'], 'qwen3', 5, True):
            expect(M, 'config.json holds %r' % (odd,), info(['config.json', 'model.safetensors']), 'unknown', 'config.json', config=odd)
        code = dict(CFG, auto_map={'AutoModelForCausalLM': 'someone/else--modeling.Model'})
        expect(M, 'config.json points at program code in another repository', info(['config.json', 'model.safetensors']), 'incompatible', 'program code', config=code)

    def runtime_did_not_answer(M):
        i = info(['config.json', 'model.safetensors'])
        nothing = dict(lm=set(), vlm=set())
        got, why, _ = verdict(M, i, CFG, nothing, 'the runtime listed nothing')
        assert got == 'unknown' and 'runtime' in why and 'not supported' not in why, 'the runtime listed nothing: said %s (%s)' % (got, why)
        got, why, _ = verdict(M, info(['config.json', 'model.safetensors'], model_type='qwen3_vl'), VCFG, nothing, 'picture model, runtime listed nothing')
        assert got == 'unknown' and 'not supported' not in why, (got, why)
        expect(M, 'gated, runtime listed nothing', dict(i, gated=True), 'incompatible', 'approval', sup=nothing)

    def memory_with_odd_numbers(M):
        big = info(['config.json', f('model.safetensors', 50 * GB)])
        expect(M, '50 GB of weights on a 64 GB Mac', big, 'incompatible', 'GB while answering', 'this Mac has 64 GB')
        for label, odd in (('a negative layer count', dict(CFG, num_hidden_layers=-100000)), ('negative heads', dict(CFG, num_key_value_heads=-8, num_hidden_layers=100000)),
                           ('numbers as text', dict(model_type='qwen3', num_hidden_layers='36', num_key_value_heads='8', hidden_size='4096', num_attention_heads=32)),
                           ('a list for a number', dict(CFG, head_dim=[128])), ('text_config as text', dict(CFG, text_config='see above')),
                           ('true for numbers', dict(model_type='qwen3', num_hidden_layers=True, num_key_value_heads=True, head_dim=True)),
                           ('zero heads', dict(model_type='qwen3', num_hidden_layers=36, num_key_value_heads=8, hidden_size=4096, num_attention_heads=0))):
            expect(M, '50 GB of weights, config with ' + label, big, 'incompatible', 'GB while answering', config=odd)
            need = M.estimate(big, odd)
            assert 55 <= need < 70, 'config with %s: estimate %r GB for 50 GB of weights' % (label, need)
        for label, size in (('text', '50000000000'), ('negative', -5 * GB), ('a list', [GB]), ('none', None)):
            got = M.estimate(dict(size=size), CFG)
            assert got == 25, 'size given as %s: estimate %r' % (label, got)
        huge = dict(CFG, num_hidden_layers=10**12)
        assert M.estimate(info(['config.json', f('model.safetensors', GB)]), huge) == 25, 'an impossible layer count was believed'

    def details_with_holes(M):
        got = details_of(M, hub_answer([('config.json', 600), ('model.safetensors', GB)], cardData='mit', config=['qwen3'],
                                       siblings=[dict(rfilename='config.json', size=600), dict(size=5), None, 'model.safetensors', dict(rfilename=7), dict(rfilename='model.safetensors', size=GB, lfs='yes'),
                                                 dict(rfilename='tokenizer.json', size='big'), dict(rfilename='vocab.txt', size=-4), dict(rfilename='merges.txt', size=True)]))
        assert [(x['name'], x['size']) for x in got['files']] == [('config.json', 600), ('model.safetensors', GB), ('tokenizer.json', None), ('vocab.txt', None), ('merges.txt', None)], got['files']
        assert got['license'] is None and got['model_type'] is None and got['size'] == 600 + GB and got['files'][1]['sha256'] is None
        for label, answer in (('no revision', hub_answer([('config.json', 600)], sha=None)), ('a revision that is not a commit', hub_answer([('config.json', 600)], sha='main')),
                              ('a list', []), ('text', 'not found'), ('nothing', None)):
            try:
                got = details_of(M, answer)
            except M.HubError as e:
                assert 'could not be read' in str(e), str(e)
            except Exception as e:
                raise AssertionError('details answered with %s: %s reached the app: %s' % (label, type(e).__name__, str(e)[:70]))
            else:
                raise AssertionError('details answered with %s was accepted, as revision %r from %s' % (label, got['commit'], got['source']))
        for label, sib in (('files as text', 'config.json'), ('files as a number', 5), ('files as an object', dict(rfilename='config.json')), ('no file list', None)):
            assert details_of(M, hub_answer([], siblings=sib))['files'] == [], label

    # ---- behaviour to preserve ----------------------------------------------------------------------------------
    def ordinary_verdicts(M):
        base = info(['config.json', 'model.safetensors', 'tokenizer.json'])
        expect(M, 'an ordinary text model', base, 'supported', kind='text')
        expect(M, 'an ordinary picture model', dict(base, model_type='qwen3_vl'), 'supported', config=VCFG, kind='vision')
        expect(M, 'a picture model with separate vision weights', info(['config.json', 'model.safetensors', 'vision_tower.safetensors']), 'supported', config=VCFG, kind='vision')
        expect(M, 'a picture model whose weights are not named model', info(['config.json', 'weights.safetensors']), 'supported', config=VCFG, kind='vision')
        expect(M, 'the project test\'s own shape (no download list)', dict(files=[dict(name='model.safetensors', size=2 * GB)], size=2 * GB, gated=False, custom_code=False, model_type='qwen3'), 'supported', config={'model_type': 'qwen3'})
        expect(M, 'pickle files beside safetensors', info(['config.json', 'model.safetensors', 'pytorch_model.bin']), 'supported')
        expect(M, 'adapters beside the model', info(['config.json', 'model.safetensors', 'adapters.safetensors', 'onnx/model.safetensors']), 'supported')
        expect(M, 'gated', dict(base, gated='manual'), 'incompatible', 'approval')
        expect(M, 'program code in the repository', dict(base, custom_code=True), 'incompatible', 'program code')
        expect(M, 'only pickle weights', info(['config.json', 'pytorch_model.bin']), 'incompatible', 'No safetensors', 'pickle')
        for name in ('model.gguf', 'model.onnx', 'weights.npz', 'model.ckpt', 'tf_model.h5', 'flax_model.msgpack', 'model.mlmodel'):
            expect(M, 'only ' + name, info(['config.json', name]), 'incompatible', 'No safetensors')
        expect(M, 'no weights at all', info(['config.json', 'README.md']), 'incompatible', 'No safetensors')
        expect(M, 'a type the runtime does not load', base, 'incompatible', 'mamba9', 'not supported', config=dict(CFG, model_type='mamba9'))
        expect(M, 'a picture model of a text-only type', base, 'incompatible', 'Picture models of type qwen3', config=dict(VCFG, model_type='qwen3'))
        expect(M, 'no type anywhere', dict(base, model_type=None), 'unknown', 'Model type unknown', config=None)
        expect(M, 'no type, and gated', dict(base, model_type=None, gated=True), 'incompatible', 'approval', 'Model type unknown', config={})
        expect(M, 'several faults at once', info(['config.json', 'pytorch_model.bin'], gated=True, custom_code=True), 'incompatible', 'approval', 'program code', 'pickle', config=dict(CFG, model_type='mamba9'))

    def memory_limits(M):
        def at(gb, size):
            M.memory_gb = lambda: float(gb)
            return verdict(M, info(['config.json', f('model.safetensors', size)]), CFG16)[:2]
        CFG16 = dict(CFG, torch_dtype='bfloat16'); WORK = 1.75
        kv = 2 * 36 * 8 * 128 * 2 * 8192 / GB                         # the attention cache for 8,192 tokens, by the documented formula
        assert abs(kv - 1.125) < 1e-9
        assert M.estimate(dict(size=10 * GB), CFG16) == round(10 * 1.08 + kv + WORK, 1) == 13.7 and M.estimate(dict(size=10 * GB), CFG) == round(10.8 + 2 * kv + WORK, 1)   # precision not stated: up to 32 bit
        assert M.estimate(dict(size=10 * GB), None) == 25 and M.estimate(dict(size=10 * GB), CFG16, 32768) == round(10.8 + 4 * kv + WORK, 1)
        assert M.estimate(dict(size=10 * GB), VCFG) == 25 == M.estimate({}, None)      # an undescribed picture part, or nothing at all, counts as large
        assert M.estimate(dict(size=10 * GB), dict(num_hidden_layers=36, num_key_value_heads=8, hidden_size=4096, num_attention_heads=32, torch_dtype='bfloat16')) == 13.7
        assert at(16, 4 * GB)[0] == 'supported' and at(8, 5 * GB)[0] == 'incompatible' and at(8, 2 * GB)[0] == 'supported'
        status, why = at(16, 12 * GB)
        assert status == 'incompatible' and why == 'Needs about 16 GB while answering; this Mac has 16 GB.', why
        assert at(64, 44 * GB)[0] == 'supported' and at(64, 45 * GB)[0] == 'incompatible'       # the line is 80% of memory: 51.2 GB
        assert at(512, 300 * GB)[0] == 'supported' and at(1, 1)[0] == 'incompatible'

    def ordinary_details(M):
        got = details_of(M, hub_answer([('config.json', 600), ('model.safetensors', 4 * GB), ('tokenizer.json', 9000), ('README.md', 3000), ('.gitattributes', 100),
                                        ('chat_template.jinja', 50), ('images/demo.png', 70000), ('sub/../escape.json', 5)]))
        assert sorted(got) == sorted(['repo', 'commit', 'gated', 'private', 'license', 'pipeline', 'updated', 'downloads', 'files', 'source', 'model_type', 'custom_code', 'download', 'size', 'gguf', 'publisher', 'made_from', 'context', 'architecture']) and got['gguf'] == []
        assert (got['repo'], got['commit'], got['gated'], got['private'], got['license'], got['pipeline'], got['downloads'], got['model_type'], got['custom_code']) == ('org/synthetic', SHA, False, False, 'mit', 'text-generation', 7, 'qwen3', False)
        assert got['source'] == 'https://huggingface.co/org/synthetic/tree/' + SHA and len(got['files']) == 8
        assert [x['name'] for x in got['download']] == ['config.json', 'model.safetensors', 'tokenizer.json', 'chat_template.jinja'] and got['size'] == 600 + 4 * GB + 9000 + 50
        assert got['files'][1] == dict(name='model.safetensors', size=4 * GB, sha256='d' * 64, blob='c' * 40) and got['files'][0]['sha256'] is None
        expect(M, 'details() of an ordinary model', got, 'supported')
        assert details_of(M, hub_answer([('config.json', 600), ('modeling.py', 900), ('model.safetensors', GB)]))['custom_code'] is True
        assert details_of(M, hub_answer([('config.json', 600)], config=dict(model_type='x', auto_map={'AutoModel': 'm.M'})))['custom_code'] is True
        assert details_of(M, hub_answer([('config.json', 600)], gated='auto'))['gated'] == 'auto'
        for name in ('../etc', 'a/b/c', 'a', 'a/..', '', None):
            try:
                M.details(name)
            except M.HubError:
                continue
            raise AssertionError('accepted the name %r' % (name,))

    def ordinary_import(M):
        header = json.dumps({'w': dict(dtype='F32', shape=[4], data_offsets=[0, 16])}).encode()
        tensors = struct.pack('<Q', len(header)) + header + b'\0' * 16
        good = pathlib.Path('good-model'); good.mkdir()
        (good / 'config.json').write_text(json.dumps(CFG)); (good / 'model.safetensors').write_bytes(tensors); (good / 'tokenizer.json').write_text('{}')
        key = M.import_folder(str(good), SUP)
        entry = M.registry()[key]
        assert entry['state'] == 'INSTALLED' and entry['kind'] == 'text' and entry['imported'] is True and entry['path'] == str(good.resolve()) and entry['size'] == len(tensors)
        other = pathlib.Path('other-type'); other.mkdir()
        (other / 'config.json').write_text(json.dumps(dict(CFG, model_type='mamba9'))); (other / 'model.safetensors').write_bytes(tensors)
        for folder, words in ((other, 'not supported'), (pathlib.Path('.'), 'config.json')):
            try:
                M.import_folder(str(folder), SUP)
            except M.HubError as e:
                assert words in str(e), str(e)
            else:
                raise AssertionError('imported %s' % folder)
        assert list(M.registry()) == [key] and sorted(p.name for p in good.iterdir()) == ['config.json', 'model.safetensors', 'tokenizer.json']

    def broken_shards(M):
        for pair in ((0,2), (1,1), (2,3)):
            weights = ['model-%05d-of-00002.safetensors' % n for n in pair]
            assert M.compatibility(info(weights), SUP, CFG)[0] == 'incompatible'
        assert M.compatibility(info([f('model.safetensors',0)]), SUP, CFG)[0] == 'incompatible'
        assert M.compatibility(info(['model.safetensors']), SUP, dict(model_type=['invalid']))[0] == 'unknown'

    case('Duplicate, out of range and empty shards, malformed model type', broken_shards)
    case('D1 missing sizes: weights without a published size are not called supported; the memory they need is unknown', size_not_published)
    case('D2 weights the runtime would not read (a subfolder, an adapter only, another name, names the downloader refuses) are not called supported, nor imported', weights_not_where_the_runtime_reads)
    case('D3 ambiguous weights: two sets side by side, or a sharded set with files missing, are not called supported; a complete set is', ambiguous_or_incomplete_weights)
    case('D4 config: a config.json that could not be fetched or is not an object gives "unknown"; one that points at program code elsewhere is refused', config_not_usable)
    case('D5 when the runtime listed no model types the verdict is "unknown", not "this type is not supported"', runtime_did_not_answer)
    case('D6 memory: negative, text, list or impossible numbers in a config or size cannot lower the estimate or crash the verdict', memory_with_odd_numbers)
    case('D7 details with holes: file rows without a name, odd sizes and odd fields are tolerated; an answer without a revision is refused', details_with_holes)
    case('P1 ordinary verdicts: text and picture models, gated, program code, pickle only, seven other formats, unsupported and unknown types, several faults', ordinary_verdicts)
    case('P2 memory limits on mocked Macs of 1 to 512 GB: the estimate by its formula, the 80% line, the message', memory_limits)
    case('P3 details of a well-formed answer: every field, the download list, the size, program-code and gated flags, name checks', ordinary_details)
    case('P4 importing a folder: a good one is linked and registered; an unsupported type and a folder without config.json are refused', ordinary_import)

    failed = [r for r in results if r[0] == 'FAIL']
    for kind, name, why in results:
        print('%-5s %s%s' % (kind, name, '' if not why else '\n      ' + why[:330]))
    print('\n%s: %d passed, %d failed, %d total' % ('compatibility', len(results) - len(failed), len(failed), len(results)))
    return 1 if failed else 0


if __name__ == '__main__':
    start = os.getcwd()
    with tempfile.TemporaryDirectory(prefix='model02a-') as temp:
        try:
            code = main(pathlib.Path(temp).resolve())
        finally:
            os.chdir(start)
    sys.exit(code)
