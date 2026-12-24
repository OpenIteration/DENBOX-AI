"""Model catalog regressions using in-memory HTTP and synthetic accounts."""
import email.message, http.client, importlib.util, io, json, os, pathlib, sys, tempfile, urllib.error, urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
results = []
KEYS = ['architecture', 'commit', 'custom_code', 'downloads', 'format', 'gated', 'library', 'license', 'likes', 'pipeline', 'repo', 'updated', 'weightBytes', 'weightCeiling']
TOKEN = 'hf_' + 'S' * 30                                              # made up; never leaves this process


def model(i, tag='text-generation', **more):
    """One made-up row as the hub lists it."""
    return dict(dict(id='org/model-%03d' % i, downloads=100000 - i, likes=5000 - i, lastModified='2026-01-01T00:00:00.000Z', pipeline_tag=tag,
                     gated=False, tags=['mlx', 'safetensors', 'license:mit'], library_name='mlx', siblings=[dict(rfilename='config.json')]), **more)


class Clock:
    """Stands in for the time module inside models.py."""
    def __init__(self): self.now, self.sleeps = 1_800_000_000.0, []
    def time(self): return self.now
    def sleep(self, s): assert s >= 0; self.sleeps.append(s); self.now += s


class _Socket:
    def __init__(self, raw): self.raw = raw
    def makefile(self, *a, **k): return io.BytesIO(self.raw)


def response(body, status=200, length=None):
    """A real http.client response built from bytes; `length` can lie about the size, as a dropped connection does."""
    head = 'HTTP/1.1 %d X\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n' % (status, len(body) if length is None else length)
    r = http.client.HTTPResponse(_Socket(head.encode() + body), method='GET')
    r.begin()
    return r


class FakeHub:
    """The hub, from memory. `listing` is what it has, best first; `script` holds answers to give first, one per request."""
    def __init__(self): self.listing, self.script, self.requests, self.before = [], [], [], None

    def open(self, req, timeout=None):
        url = req.full_url
        assert url.startswith('https://huggingface.co/'), 'asked for %s' % url
        self.requests.append(req)
        if self.before: self.before(self)
        step = self.script.pop(0) if self.script else None
        if step is None: return response(json.dumps(self.page(url)).encode())
        if isinstance(step, BaseException): raise step
        if isinstance(step, bytes): return response(step)
        if isinstance(step, int): step = (step, {})
        if isinstance(step, tuple):
            headers = email.message.Message()
            for k, v in step[1].items(): headers[k] = v
            raise urllib.error.HTTPError(url, step[0], 'synthetic', headers, io.BytesIO(b'{"error":"synthetic"}'))
        return step

    def page(self, url):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        # the search words are not interpreted: every row "matches". Only the kind filter is applied, as the hub would.
        rows = [m for m in self.listing if 'pipeline_tag' not in q or isinstance(m, dict) and m.get('pipeline_tag') == q['pipeline_tag']]
        skip = int(q.get('skip', 0))
        return rows[skip:skip + int(q['limit'])]

    def asked(self): return [dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(r.full_url).query)) for r in self.requests]


def main(base):
    models_py = PROJECT / 'models.py'
    def case(name, fn):
        os.chdir(tempfile.mkdtemp(prefix='profile-', dir=str(base)))
        spec = importlib.util.spec_from_file_location('models_under_test', str(models_py))
        M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
        hub, clock = FakeHub(), Clock()
        M._opener, M.time = hub, clock                                # no connection can be made, no real wait happens
        try:
            fn(M, hub, clock)
            results.append(('PASS', name, ''))
        except AssertionError as e:
            results.append(('FAIL', name, str(e) or 'assertion failed'))
        except Exception as e:
            results.append(('FAIL', name, '%s: %s' % (type(e).__name__, str(e)[:200])))

    def names(rows): return [r['repo'] for r in rows]

    def hub_error(M, call, *words):
        """The call must fail with the app's own error, in words a person can act on."""
        try:
            got = call()
        except M.HubError as e:
            assert all(w in str(e) for w in words), 'said %r' % str(e)
            return e
        except Exception as e:
            raise AssertionError('%s reached the app instead of a readable message: %s' % (type(e).__name__, str(e)[:90]))
        raise AssertionError('no error; returned %r' % (got if not isinstance(got, list) else names(got)[:3],))

    # ---- defects ------------------------------------------------------------------------------------------------
    def chat_models_behind_others(M, hub, clock):
        hub.listing = [model(i, 'automatic-speech-recognition') for i in range(40)] + [model(i) for i in range(40, 75)]
        first = M.search()
        assert first, 'the first page is empty although 35 chat models are listed after 40 speech models'
        assert names(first) == ['org/model-%03d' % i for i in range(40, 70)], 'first page: %d rows, %r…' % (len(first), names(first)[:2])
        assert names(M.search(page=1)) == ['org/model-%03d' % i for i in range(70, 75)] and M.search(page=2) == []
        hub.listing = [model(i, 'text-to-speech') for i in range(25)] + [model(i) for i in range(25, 60)]
        got = M.search('model')
        assert len(got) == 30, 'a search with %d results on its first page although 35 match' % len(got)

    def repeat_when_ranking_shifts(M, hub, clock):
        hub.listing = [model(i) for i in range(60)]
        first = names(M.search(sort='likes'))
        hub.listing.insert(0, model(999))                             # a model overtakes the others between the two requests
        second = names(M.search(sort='likes', page=1))
        again = sorted(set(first) & set(second))
        assert not again, 'shown on both pages: %r' % again
        assert first == ['org/model-%03d' % i for i in range(30)] and second == ['org/model-%03d' % i for i in range(30, 60)], second[:2]

    def malformed_rows(M, hub, clock):
        hub.listing = [model(1), None, 'a row that is text', 5, [], {}, dict(id=None), dict(id=123), dict(id='../../etc/passwd'), dict(id='a/b/c'), dict(id='no-owner'),
                       dict(modelId='org/old-style-name'), model(2, tags='license:mit'), model(3, tags=[None, 5, ['x'], 'license:apache-2.0']), model(4, tags=None),
                       model(1, likes=1), model(5, downloads='many', likes=None), model(6, pipeline_tag=['text-generation']), model(7, pipeline_tag=None), model(8, 'image-text-to-text'), model(9, tags=5)]
        rows = M.search()
        assert names(rows) == ['org/model-001', 'org/old-style-name', 'org/model-002', 'org/model-003', 'org/model-004', 'org/model-005', 'org/model-007', 'org/model-008', 'org/model-009'], names(rows)
        assert [r['license'] for r in rows] == ['mit', None, None, 'apache-2.0', None, 'mit', 'mit', 'mit', None]
        assert all(sorted(r) == KEYS for r in rows) and rows[5]['downloads'] is None and rows[0]['likes'] == 4999 and rows[6]['pipeline'] is None

    def answer_is_not_a_list(M, hub, clock):
        for body in (b'{"error": "Invalid search"}', b'"just text"', b'5', b'null', b'true', b'{}'):
            hub.script = [body]
            hub_error(M, lambda: M.search('q' + body.decode()[:3]), 'could not be read')
        hub.listing = [model(1)]
        assert not hub.script and names(M.search('q{"e')) == ['org/model-001'], 'the unreadable answer was remembered as a result'

    def answer_is_not_json(M, hub, clock):
        portal = b'<!doctype html><html><title>Hotel Wi-Fi</title><body>Please sign in to continue</body></html>'
        for n, body in enumerate((portal, b'', b'[{"id": "org/model-001", "downl', b'\xff\xfe\x00[', b'[1,]')):
            hub.script = [body]
            e = hub_error(M, lambda: M.search('x%d' % n), 'could not be read')
            assert 'html' not in str(e).lower() and 'Expecting' not in str(e)
        hub.script = [portal]
        hub_error(M, lambda: M.details('org/model-001'), 'could not be read')
        assert clock.sleeps == [], 'waited %r for an answer that will not change' % clock.sleeps

    def connection_drops_mid_answer(M, hub, clock):
        hub.listing = [model(i) for i in range(3)]
        whole = json.dumps(hub.listing).encode()

        class Reset:                                                  # the connection is reset while the answer is being read
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self, *a): raise ConnectionResetError(54, 'Connection reset by peer')
        hub.script = [response(whole[:40], length=len(whole)), Reset()]
        try:
            rows = M.search('drops')
        except M.HubError as e:
            raise AssertionError('gave up at once: %s' % e)
        except Exception as e:
            raise AssertionError('%s reached the app instead of a retry: %s' % (type(e).__name__, str(e)[:80]))
        assert names(rows) == ['org/model-000', 'org/model-001', 'org/model-002'] and len(hub.requests) == 3 and len(clock.sleeps) == 2
        hub.script = [Reset(), Reset(), Reset(), Reset()]
        hub_error(M, lambda: M.search('still dropping'), 'No connection')
        assert len(hub.requests) == 7

    def rate_limits(M, hub, clock):
        hub.script = [429, 429, 429, 429]
        e = hub_error(M, lambda: M.search('busy'), 'limiting requests')
        assert 'Trying again' not in str(e), 'after giving up it still says %r' % str(e)
        assert e.status == 429 and len(hub.requests) == 4 and len(clock.sleeps) == 3
        hub.requests.clear(); clock.sleeps.clear()
        hub.script = [(429, {'Retry-After': '600'}), 429, 429, 429]   # asked to wait ten minutes
        e = hub_error(M, lambda: M.search('very busy'), 'limiting requests')
        assert len(hub.requests) == 1 and clock.sleeps == [], 'asked to wait 600 s, it asked again %d more time(s) after %r s' % (len(hub.requests) - 1, [round(s, 1) for s in clock.sleeps])
        hub.requests.clear(); clock.sleeps.clear()
        hub.listing = [model(1)]
        hub.script = [(429, {'Retry-After': '7'}), (503, {'Retry-After': '3'})]
        assert names(M.search('briefly busy')) == ['org/model-001'] and clock.sleeps == [7.0, 3.0], 'waited %r, asked to wait 7 then 3' % [round(s, 1) for s in clock.sleeps]
        for odd in ('soon', '-5', 'nan', '', 'Wed, 21 Oct 2026 07:28:00 GMT', '1e9999'):
            hub.requests.clear(); clock.sleeps.clear()
            hub.script = [(429, {'Retry-After': odd})]
            assert names(M.search('odd ' + odd)) == ['org/model-001'] and len(clock.sleeps) == 1 and 1 <= clock.sleeps[0] < 2, (odd, clock.sleeps)

    def cache_faults(M, hub, clock):
        hub.listing = [model(i) for i in range(5)]
        with_token = M.search('same words', token=TOKEN)
        M.search('same words')                                        # signed out: must not be answered from what the signed-in search saw
        assert len(hub.requests) == 2, 'a search without a token was answered from the results fetched with one'
        assert hub.requests[0].get_header('Authorization') == 'Bearer ' + TOKEN and not hub.requests[1].has_header('Authorization')
        assert TOKEN not in repr(list(M._cache)), 'the token is kept in the cache'
        with_token.clear(); M.search('same words')[0]['repo'] = 'changed/by-caller'
        assert names(M.search('same words', token=TOKEN)) == names(M.search('same words')) == ['org/model-%03d' % i for i in range(5)], 'a caller changed the remembered results'
        assert len(hub.requests) == 2
        for i in range(300):                                          # one per keystroke, as the page searches
            M.search('query %d' % i)
        assert len(M._cache) <= 64, '%d searches are remembered' % len(M._cache)

    def odd_page_numbers(M, hub, clock):
        hub.listing = [model(i) for i in range(40)]
        got = names(M.search(page=-1))
        assert got == ['org/model-%03d' % i for i in range(30)], 'page -1 gave %d rows after asking the hub for skip=%s' % (len(got), hub.asked()[-1].get('skip'))
        assert names(M.search(page='1')) == ['org/model-%03d' % i for i in range(30, 40)]
        assert names(M.search(limit=0))[:1] == ['org/model-000']
        bad = [q for q in hub.asked() if int(q.get('skip', 0)) < 0 or not 1 <= int(q['limit']) <= 100]
        assert not bad, 'asked the hub for skip=%s limit=%s' % (bad[0].get('skip'), bad[0]['limit'])

    # ---- behaviour to preserve ----------------------------------------------------------------------------------
    def ordinary_search(M, hub, clock):
        hub.listing = [model(i, 'image-text-to-text' if i % 3 == 0 else 'text-generation', gated='auto' if i == 4 else False) for i in range(45)]
        rows = M.search('  Model  ', 'image-text-to-text', 'likes', token=TOKEN)
        assert len(hub.requests) == 1 and hub.asked()[0] == dict(search='Model', filter='mlx', sort='likes', direction='-1', limit='30', expand='tags', pipeline_tag='image-text-to-text'), hub.asked()[0]
        asked = urllib.parse.parse_qs(urllib.parse.urlsplit(hub.requests[0].full_url).query)
        assert asked['expand'] == sorted(asked['expand']) and set(asked['expand']) == {'downloads', 'gated', 'gguf', 'lastModified', 'library_name', 'likes', 'pipeline_tag', 'safetensors', 'sha', 'siblings', 'tags'} and 'full' not in asked
        req = hub.requests[0]
        assert req.get_header('User-agent') == M.UA and req.get_header('Authorization') == 'Bearer ' + TOKEN and req.get_method() == 'GET' and req.data is None
        assert names(rows) == ['org/model-%03d' % i for i in range(0, 45, 3)]
        assert rows[0] == dict(repo='org/model-000', format=None, weightBytes=None, weightCeiling=None, downloads=100000, likes=5000, updated='2026-01-01T00:00:00.000Z', pipeline='image-text-to-text', gated=False, license='mit', library='mlx', commit=None, architecture=None, custom_code=False)
        hub.requests.clear()
        full = M.search()
        assert len(full) == 30 and len(hub.requests) == 1 and 'skip' not in hub.asked()[0] and 'pipeline_tag' not in hub.asked()[0] and full[4]['gated'] == 'auto'
        assert not hub.requests[0].has_header('Authorization')
        hub.requests.clear()
        M.search('x' * 200, 'speech', 'price; drop')
        assert hub.asked()[0]['search'] == 'x' * 80 and hub.asked()[0]['sort'] == 'downloads' and 'pipeline_tag' not in hub.asked()[0]
        hub.listing = [model(1), model(2, 'text-to-image'), model(3, 'feature-extraction'), model(4, None)]
        assert names(M.search('only chat')) == ['org/model-001', 'org/model-004']
        assert all(urllib.parse.urlsplit(r.full_url)[:3] == ('https', 'huggingface.co', '/api/models') for r in hub.requests)

    def stable_pages(M, hub, clock):
        hub.listing = [model(i) for i in range(75)]
        pages = [names(M.search(sort='likes', page=p)) for p in range(4)]
        assert [len(p) for p in pages] == [30, 30, 15, 0] and sum(pages, []) == ['org/model-%03d' % i for i in range(75)]
        assert len(hub.requests) <= 4, '%d requests for four pages' % len(hub.requests)
        hub.requests.clear()
        assert [names(M.search(sort='likes', page=p)) for p in (2, 0, 1)] == [pages[2], pages[0], pages[1]] and hub.requests == []
        hub.listing = [model(i, 'text-to-speech') for i in range(400)]
        hub.requests.clear()
        assert M.search('nothing to show') == [] and 1 <= len(hub.requests) <= 3, 'a page cost %d requests' % len(hub.requests)

    def remembered_for_ten_minutes(M, hub, clock):
        hub.listing = [model(i) for i in range(3)]
        a = M.search('qwen'); clock.now += 599; b = M.search('qwen')
        assert names(a) == names(b) and len(hub.requests) == 1
        hub.listing.append(model(3)); clock.now += 2
        assert len(M.search('qwen')) == 4 and len(hub.requests) == 2
        assert len(M.search('Qwen')) == 4 and len(M.search('qwen', sort='likes')) == 4 and len(hub.requests) == 4
        hub.requests.clear()
        hub.script = [404]
        hub_error(M, lambda: M.search('fails once'), 'not found')
        assert len(M.search('fails once')) == 4 and len(hub.requests) == 2, 'a failed search was remembered'

    def errors_and_retries(M, hub, clock):
        offline = urllib.error.URLError(OSError(8, 'nodename nor servname provided'))
        hub.script = [offline, offline, offline, offline]
        e = hub_error(M, lambda: M.search('offline'), 'No connection', 'internet')
        assert e.retry and len(hub.requests) == 4 and len(clock.sleeps) == 3 and all(a <= s < a + 1 for a, s in zip((1, 2, 4), clock.sleeps)), clock.sleeps
        hub.requests.clear(); clock.sleeps.clear()
        hub.listing = [model(1)]
        hub.script = [TimeoutError('timed out'), 500, 429]
        assert names(M.search('recovers')) == ['org/model-001'] and len(hub.requests) == 4 and len(clock.sleeps) == 3
        for status, words in ((401, 'access token'), (403, 'access approval'), (404, 'not found'), (400, 'answered 400')):
            hub.requests.clear(); clock.sleeps.clear()
            hub.script = [status]
            e = hub_error(M, lambda: M.search('status %d' % status), words)
            assert e.status == status and not e.retry and len(hub.requests) == 1 and clock.sleeps == []
        hub.requests.clear()
        hub.listing = [model(i, 'text-to-speech') for i in range(25)] + [model(i) for i in range(25, 90)]
        hub.script = [None, offline, offline, offline, offline]      # the first answer arrives, then the connection goes
        assert names(M.search('partly')) == ['org/model-%03d' % i for i in range(25, 30)], 'rows already found were thrown away'

    def cursors(M, hub, clock):
        first = response(json.dumps([model(0),model(1)]).encode())
        first.headers['Link'] = '<https://huggingface.co/api/models?cursor=opaque%2Bvalue&search=other>; rel="next"'
        second = response(json.dumps([model(2),model(3)]).encode())
        second.headers['Link'] = first.headers['Link']
        hub.script = [first, second]
        assert names(M.search('mine', limit=2, page=1)) == ['org/model-002','org/model-003']
        assert hub.asked()[1]['cursor'] == 'opaque+value' and hub.asked()[1]['search'] == 'mine'
        assert M.search('mine', limit=2, page=2) == [] and len(hub.requests)==2
        assert not M._next_cursor('<https://example.invalid/api/models?cursor=bad>; rel="next"')

    def partial_retry(M, hub, clock):
        hub.listing = [model(0),model(1,'text-to-image'),model(2)]
        hub.script = [None, (429, {'Retry-After':'600'})]
        warnings = []
        assert names(M.search(limit=2,warnings=warnings)) == ['org/model-000']
        assert '600' in warnings[0] and not clock.sleeps
        assert names(M.search(limit=2)) == ['org/model-000','org/model-002']

    def weight_metadata(M, hub, clock):
        big = dict(rfilename='model.safetensors', size=8*2**30)
        hub.listing = [model(1, siblings=[big]),model(2,siblings=[big,dict(rfilename='model2.safetensors')]),
                       model(3,siblings=[dict(rfilename='model.gguf', size=100)]),
                       model(4,safetensors=dict(parameters={'F16':1024,'U32':2048})),
                       model(5,safetensors=dict(parameters={'odd':678})),
                       model(6,siblings=[dict(rfilename='model.safetensors',size=True)]),
                       model(7,siblings=[None,{},'x',dict(rfilename=7)]),
                       # the shape the hub really sends: file names without sizes, parameter counts beside them
                       model(8,siblings=[dict(rfilename='config.json'),dict(rfilename='model.safetensors')],safetensors=dict(parameters={'U32':1000,'F16':50},total=1050)),
                       model(9,siblings=[dict(rfilename='model.safetensors')]),
                       model(10,siblings=[dict(rfilename='model.safetensors')],safetensors=dict(parameters={'F16':-1})),
                       model(11,siblings=[dict(rfilename='model.safetensors')],safetensors=dict(parameters={'F16':True})),
                       model(12,siblings=[dict(rfilename='model.safetensors')],safetensors=dict(parameters={'BF16':500}))]
        rows=M.search()
        assert [r['format'] for r in rows]==['Safetensors','Safetensors','GGUF','Safetensors','Safetensors','Safetensors',None]+['Safetensors']*5
        assert [r['weightBytes'] for r in rows]==[8*2**30,None,None,None,None,None,None,None,None,None,None,1000]
        assert [r['weightCeiling'] for r in rows]==[8*2**30,None,None,10240,None,None,None,4100,None,None,None,1000]
        assert len(hub.requests)==1

    case('Catalog format and conservative weight metadata require no additional requests', weight_metadata)
    case('Opaque cursor paging and loop protection', cursors)
    case('A partial page explains the interruption and recovers', partial_retry)
    case('D1 chat models listed after other kinds are found: the first page is filled, later pages continue, a short page means the end', chat_models_behind_others)
    case('D2 a model that overtakes others between two page requests does not make a result appear on both pages', repeat_when_ranking_shifts)
    case('D3 malformed rows (not objects, no name, impossible names, odd tags and numbers, a duplicate) are left out and the good rows shown', malformed_rows)
    case('D4 an answer that is JSON but not a list gives a readable error and is not remembered', answer_is_not_a_list)
    case('D5 an answer that is not JSON (a Wi-Fi sign-in page, empty, cut off, bad bytes) gives a readable error at once, for search and for details', answer_is_not_json)
    case('D6 a connection that drops while the answer is arriving is tried again, then reported as no connection', connection_drops_mid_answer)
    case('D7 rate limits: the final message does not promise another try; Retry-After is honoured up to 30 s and a longer one stops the asking', rate_limits)
    case('D8 remembered results: kept apart for signed-in and signed-out searches, not changeable by the caller, at most 64 searches kept', cache_faults)
    case('D9 a negative page, a page given as text and a zero limit never reach the hub as a negative skip or an impossible limit', odd_page_numbers)
    case('P1 an ordinary search: the request sent, the token only as a header, the row shape, the order, chat models only, huggingface.co only', ordinary_search)
    case('P2 a stable list pages without gaps or repeats, pages already fetched cost no request, and a page costs at most three requests', stable_pages)
    case('P3 results are remembered for ten minutes per search and sort; a failed search is not remembered', remembered_for_ten_minutes)
    case('P4 offline, time-out, 500 and 429 are retried with growing waits; 400, 401, 403 and 404 are not; rows already found survive a later failure', errors_and_retries)

    failed = [r for r in results if r[0] == 'FAIL']
    for kind, name, why in results:
        print('%-5s %s%s' % (kind, name, '' if not why else '\n      ' + why[:300]))
    print('\n%s: %d passed, %d failed, %d total' % ('catalog', len(results) - len(failed), len(failed), len(results)))
    return 1 if failed else 0


if __name__ == '__main__':
    start = os.getcwd()
    with tempfile.TemporaryDirectory(prefix='model01a-') as temp:
        try:
            code = main(pathlib.Path(temp).resolve())
        finally:
            os.chdir(start)
    sys.exit(code)
