"""Model hub: the installed-model registry, the Hugging Face catalog, verified downloads and compatibility.

Runs in the app (host side). Only documented Hugging Face HTTPS endpoints are used:
  GET https://huggingface.co/api/models?search=&filter=&sort=&limit=&expand=…        (catalog search; only what was typed, no token)
  GET https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true          (files, sizes, hashes)
  GET https://huggingface.co/{repo}/resolve/{commit}/{file}                         (file download)
Nothing here runs code from a model repository. Models that need custom code are refused, except an owner's
already-installed checkpoint that runs through their own oMLX installation (see `local_entries`).
"""
import errno, fcntl, hashlib, http.client, json, os, pathlib, random, re, shutil, socket, ssl, threading, time, traceback, urllib.error, urllib.parse, urllib.request

FLIGHT = __import__('runpy').run_path(str(pathlib.Path(__file__).with_name('flight.py')))['shared']()
ONLINE = __import__('runpy').run_path(str(pathlib.Path(__file__).with_name('online.py')))   # what to say when there is no internet
HUB = 'https://huggingface.co'
ENGINE = __import__('runpy').run_path(str(pathlib.Path(__file__).resolve().parent / 'backends.py'))   # engine IDs and what is wrong with one
SERVER = __import__('runpy').run_path(str(pathlib.Path(__file__).resolve().parent / 'servers.py'))     # other AI programs the owner connected
TESTED = __import__('runpy').run_path(str(pathlib.Path(__file__).resolve().parent / 'tested.py'))      # what was really tested
ROOT = pathlib.Path('models')                    # inside the per-user data folder, outside the signed app
REGISTRY = ROOT / 'registry.json'
KEPT = ROOT / 'registry-copy.json'               # the same rows once more, for when registry.json is damaged
STAGING = ROOT / '.partial'
ACTIVE = pathlib.Path('active-model.json')       # read by q4run (which interpreter) and backends.py (which engine)
REPO = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,95}/[A-Za-z0-9][A-Za-z0-9._-]{0,95}$')
COMMIT = re.compile(r'^[0-9a-f]{40}$')
SAFE_FILE = re.compile(r'^(?!.*(^|/)\.)[A-Za-z0-9_-][A-Za-z0-9._-]*(/[A-Za-z0-9_-][A-Za-z0-9._-]*)*$')  # no part may start with a dot: no '..', no hidden files
NEEDED = re.compile(r'(\.safetensors|\.json|\.jinja|tokenizer\.model|tiktoken\.model|\.tiktoken|merges\.txt|vocab\.txt)$')
UA = 'DENBOX-AI/1.0 (model hub)'

# Recommended picks: safetensors, no repository code, permissive licences. Measured only on the build Mac (docs/BENCHMARKS.md).
RECOMMENDED = [
    dict(tier='compact', repo='mlx-community/Qwen3-VL-4B-Instruct-4bit', min_gb=16, note='Reads text and pictures. For Macs with 16 GB or more.'),
    dict(tier='balanced', repo='mlx-community/Qwen3-8B-4bit', min_gb=24, note='Stronger writing and reasoning. Text only.'),
    dict(tier='small', repo='mlx-community/Qwen3-1.7B-4bit', min_gb=8, note='For Macs with 8 GB. Quick, but less capable.'),
]

# The models that DENBOX AI may choose by itself (FACTS in firstrun.py, those with a real run of ours), as they were tested: the exact revision, and for every
# file its size and its sum. A sum of 64 characters is the SHA-256. One of 40 is the git blob SHA-1, for three small files of Qwen3 1.7B: Hugging Face names no
# SHA-256 for them. From the site's own record of 2026-12-23. The files of Qwen3-VL 4B were on our Mac and gave the same sums; those of Qwen3 1.7B were not. Our
# tests ran with these revisions (tested.json, docs/CUSTOMER_INSTALL_TESTS.md).
PINS = {
    'mlx-community/Qwen3-VL-4B-Instruct-4bit': ('2fd8dacbdb8f1e54b8c005f081ec5bf79c56376b', '''
added_tokens.json 707 c0284b582e14987fbd3d5a2cb2bd139084371ed9acbae488829a1c900833c680
chat_template.jinja 5292 3636d0f0bd6bef02654cdffdc447b79cb2cef8ab02cc75267345946291a489e4
chat_template.json 5502 6f8a6a55027e3da5160105556cda5dd69f6423f1c32645f6730d32de7773d0c4
config.json 7137 07406d087dfb8a8849427a4da81bc9edd1dd942e518493629b5a983169b47820
generation_config.json 269 8469742d1fce0de951c8909b26a2c0c0d8490837ce476efb114da9e0cefc4d44
merges.txt 1671853 8831e4f1a044471340f7c0a83d7bd71306a5b867e95fd870f74d0c5308a904d5
model.safetensors 3093767283 90eeb02604181dbcccd0a30a1f550a4a8928ca7dcbee4aee1449239306cfdfca
model.safetensors.index.json 64742 58a7841d7bff2548dd91577d216274a83cf1b500bc6a534b809d6c1b1707cf2b
preprocessor_config.json 782 93585062a80db5e8ca038efc7726a3e6411d9db948472d81d63c6303993be8c5
special_tokens_map.json 613 76862e765266b85aa9459767e33cbaf13970f327a0e88d1c65846c2ddd3a1ecd
tokenizer.json 11422654 aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4
tokenizer_config.json 5445 81ec7bb9530159b326c0bef1d0b6c33d392090524014ea3f0123a3c1eb9c2af5
video_preprocessor_config.json 817 59c5c9eb52182eb14c06ffb10ca9effd29adce5f238a95de23ca14a38dbd2cb1
vocab.json 2776833 ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910'''),
    'mlx-community/Qwen3-1.7B-4bit': ('3b1b1768f8f8cf8351c712464f906e86c2b8269e', '''
added_tokens.json 707 c0284b582e14987fbd3d5a2cb2bd139084371ed9acbae488829a1c900833c680
config.json 937 0a78ffc3980b062021a450199988d0ed8537239d
merges.txt 1671853 8831e4f1a044471340f7c0a83d7bd71306a5b867e95fd870f74d0c5308a904d5
model.safetensors 968080210 0e86d9677e519323849eac1bc272caae88567a481ff188c431f70be543d9995f
model.safetensors.index.json 49731 8607d041b6549c15a4db85e7b4c5cf30d3ab890a
special_tokens_map.json 613 76862e765266b85aa9459767e33cbaf13970f327a0e88d1c65846c2ddd3a1ecd
tokenizer.json 11422654 aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4
tokenizer_config.json 9706 7345216a0785dc7086e8c245b2a9d3896ce2b756
vocab.json 2776833 ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910'''),
}


class HubError(Exception):
    def __init__(self, message, retry=False, status=None, wait=None, there=False, grounded=False):
        super().__init__(message); self.grounded = grounded; self.retry = retry; self.status = status; self.wait = wait   # wait: seconds the server asked for, if it said
        self.there = bool(there or status or message == UNSAFE)   # somebody answered, so there is a connection and the message says what is wrong


class NotTested(HubError):
    """Hugging Face no longer has the model as DENBOX AI knows it (PINS). Another version is never taken instead."""


UNSAFE = 'DENBOX cannot make sure that it is really huggingface.co that answers. Sign in if this network asks for it, or use another network. The date of this Mac must be right, too.'


def _context():
    return ssl.create_default_context()        # normal certificate checks; never disabled


class _Redirect(urllib.request.HTTPRedirectHandler):
    """Downloads are redirected to Hugging Face's file servers. Only HTTPS is followed, and the access token is
    never sent to another host."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme != 'https': raise HubError('Refused a redirect that is not HTTPS.')
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and urllib.parse.urlsplit(newurl).hostname != urllib.parse.urlsplit(req.full_url).hostname:
            new.remove_header('Authorization')
        if new is not None and req.has_header('Range'): new.add_header('Range', req.get_header('Range'))
        return new


def _build(): return urllib.request.build_opener(_Redirect(), urllib.request.HTTPSHandler(context=_context()))


_proxies = urllib.request.getproxies()     # those that _opener goes through
_opener = _build()


def _through():
    """Makes the opener anew when this Mac was given another proxy, or none, since it was made."""
    global _opener, _proxies
    now = urllib.request.getproxies()
    if now != _proxies: _opener = _build(); _proxies = now


def _refusal(e):
    """What a proxy answered instead of making the connection, as an error that says so, or None."""
    m = re.match(r'Tunnel connection failed: (\d{3})', str(getattr(e, 'reason', e)))
    if not m: return None
    why = {'407': 'asks for a sign-in', '403': 'does not let this Mac reach huggingface.co'}.get(m[1], 'could not reach huggingface.co (it answered %s)' % m[1])
    return HubError('The proxy that this Mac uses %s. Check the proxy in the network settings of this Mac, ask who runs it, or use another network.' % why, retry=True, there=True)


def _ask(url, h, timeout):
    return _opener.open(urllib.request.Request(url, headers=h), timeout=timeout)


def _get(url, token=None, timeout=20, headers=None):
    u = urllib.parse.urlsplit(url)
    if u.scheme != 'https' or u.hostname != 'huggingface.co':
        raise HubError('Refused an address outside huggingface.co')
    h = {'User-Agent': UA, **(headers or {})}
    if token: h['Authorization'] = 'Bearer ' + token
    try: go = FLIGHT.out('D3' if '/resolve/' in u.path else 'D2', to=url)
    except FLIGHT.Grounded as e: raise HubError(str(e), grounded=True)
    r = None
    try:
        _through()
        r = _ask(url, h, timeout); go.check(); return FLIGHT.hold(go, r, lambda r: r.fp.raw._sock)
    except FLIGHT.Grounded as e:
        r.close(); raise HubError(str(e), grounded=True)
    except urllib.error.HTTPError as e:
        msg = {401: 'Hugging Face did not accept the access token.' if token or u.path == '/api/models' else 'This model is no longer on Hugging Face, or it is not public.', 403: 'This model needs access approval on Hugging Face.',
               404: 'That model or file was not found.', 429: 'Hugging Face is limiting requests. Trying again shortly.'}.get(e.code, 'Hugging Face answered %d.' % e.code)
        try: wait = float(e.headers.get('Retry-After'))
        except (TypeError, ValueError, AttributeError): wait = None
        raise HubError(msg, retry=e.code == 429 or e.code >= 500, status=e.code, wait=wait if wait is not None and 0 <= wait < 1e6 else None)
    except OSError as e:   # also "the network is down" and "no route to the host", which arrive as plain errors of the system
        if isinstance(getattr(e, 'reason', e), ssl.SSLCertVerificationError): raise HubError(UNSAFE, retry=True)   # a company network, a sign-in page, a security program, a wrong date: it may pass
        if (refused := _refusal(e)): raise refused
        raise HubError(ONLINE['why']('No connection to Hugging Face. Check your internet connection and try again.'), retry=True)
    finally:
        if getattr(r, 'flight', None) is not go: go.close()


def _limited(e):
    """The error for the end of the tries: nothing asks again by itself then."""
    return HubError('Hugging Face is limiting requests. ' + ('Wait %.0f seconds before retrying.' % e.wait if e.wait else 'Try again later.'), status=429, wait=e.wait)


def _json(url, token=None, tries=4, *, links=None, most=None):   # most: bytes that are read at most, for a file that anybody may have written
    for attempt in range(tries):
        try:
            try:
                with _get(url, token) as r:
                    text = r.read(most)
                    if most and len(text) < most and getattr(r, 'length', 0): raise http.client.IncompleteRead(text)   # with a limit, read() does not say that the connection dropped
                    value = json.loads(text)
                    if links is not None:
                        links.append(r.headers.get('Link', ''))
                    return value
            except (ValueError, RecursionError):   # not JSON: the sign-in page of a Wi-Fi network, an answer that was cut off, or lists inside each other without end
                raise HubError('Hugging Face sent an answer that could not be read. Try again.')
            except (OSError, http.client.HTTPException):   # the connection dropped while the answer was arriving
                raise HubError(ONLINE['why']('No connection to Hugging Face. Check your internet connection and try again.'), retry=True)
        except HubError as e:
            wait = min(30, 2 ** attempt) + random.random() if e.wait is None else e.wait
            if not e.retry or attempt == tries - 1 or wait > 30:   # asked to wait longer than that: asking again sooner only adds to it
                if e.status == 429: raise _limited(e)
                raise
            time.sleep(wait)


# ---------- catalog ----------
_cache = {}
_cache_lock = threading.Lock()


def _next_cursor(link):
    # Rebuild requests from our query and the opaque cursor. Never forward credentials to a supplied URL.
    for address, rel in re.findall(r'<([^>]+)>\s*;\s*rel="?([a-z]+)', link):
        if rel != 'next':
            continue
        try:
            url = urllib.parse.urlsplit(address)
            if url.netloc != 'huggingface.co' or url.scheme != 'https' or url.path != '/api/models':
                continue
            cursor = urllib.parse.parse_qs(url.query).get('cursor', [''])[0]
            if 0 < len(cursor) <= 4096:
                return cursor
        except ValueError:
            continue
    return None


# Asked for by name: the hub's list answer only carries parameter counts ("safetensors") when they are requested this way,
# and it never carries file sizes. Observed 2026-12-15; see .engineering/coordination/SUP-01/HANDOFF.md.
EXPAND = ('downloads', 'gated', 'gguf', 'lastModified', 'library_name', 'likes', 'pipeline_tag', 'safetensors', 'sha', 'siblings', 'tags')


def _weight_metadata(d):
    """Format, size of the weights in bytes, and the most they can be. Either number is None when it is not known.
    Runtime allocations and context are additional."""
    siblings = d.get('siblings')
    files = {f['rfilename']: f.get('size') for f in siblings
             if isinstance(f, dict) and isinstance(f.get('rfilename'), str)} if isinstance(siblings, list) else {}
    tensors = [size for name, size in files.items() if name.endswith('.safetensors') and '/' not in name]
    safe = d.get('safetensors')
    if tensors and all(type(n) is int and 0 < n < 2**53 for n in tensors):
        return 'Safetensors', sum(tensors), sum(tensors)
    if isinstance(safe, dict):
        params = safe.get('parameters')
        widths = {'F64':8, 'F32':4, 'F16':2, 'BF16':2, 'I64':8, 'U64':8, 'I32':4,
                  'U32':4, 'I16':2, 'U16':2, 'I8':1, 'U8':1, 'BOOL':1}
        if isinstance(params, dict) and params and all(k in widths and type(n) is int and 0 < n < 2**53 for k,n in params.items()):
            # Float counts are stored as counted. Integer counts belong to compressed weights, and the hub counts those in two ways
            # (stored numbers for some models, original weights for others: observed 15 GB on disk against 101 GB by this sum),
            # so with integers the sum is only the most the weights can be.
            most = sum(widths[k]*n for k,n in params.items())
            return 'Safetensors', most if all(k in ('F64', 'F32', 'F16', 'BF16') for k in params) else None, most
    if tensors or isinstance(safe, dict) or any(name.endswith('.safetensors') for name in files):
        return 'Safetensors', None, None
    if any(name.lower().endswith('.gguf') for name in files):
        return 'GGUF', None, None
    return None, None, None


def _row(d, form='mlx'):
    """One search result as a plain row, or None for anything that is not a chat model with a usable name."""
    repo = d.get('id') or d.get('modelId') if isinstance(d, dict) else None
    # Chat models only: speech, embedding and picture-making models cannot answer messages here
    if not isinstance(repo, str) or not REPO.fullmatch(repo) or d.get('pipeline_tag') not in ('text-generation', 'image-text-to-text', None): return None
    tags = d.get('tags') if isinstance(d.get('tags'), list) else []
    number = lambda v: v if type(v) in (int, float) else None
    fmt, size, most = _weight_metadata(d)
    if form == 'gguf': fmt, size, most = 'GGUF', None, None   # such a repository holds one model in many sizes, and the list does not say which
    gguf = d.get('gguf') if isinstance(d.get('gguf'), dict) else {}; word = lambda v: v if isinstance(v, str) and re.fullmatch(r'[\w.-]{1,60}', v) else None
    return dict(repo=repo, format=fmt, weightBytes=size, weightCeiling=most, downloads=number(d.get('downloads')), likes=number(d.get('likes')), updated=d.get('lastModified'),
                pipeline=d.get('pipeline_tag'), gated=d.get('gated'), license=next((t[8:] for t in tags if isinstance(t, str) and t.startswith('license:')), None),
                library=d.get('library_name'), commit=d.get('sha') if COMMIT.match(str(d.get('sha') or '')) else None, architecture=word(gguf.get('architecture')), custom_code='custom_code' in tags)


def search(text='', kind='', sort='downloads', page=0, limit=30, token=None, *, warnings=None, form='mlx', tries=4, when=None):
    """Searches MLX or GGUF models (form) on Hugging Face. when: gets the times at which the parts were fetched. Returns plain rows; unknown fields stay None.
    Pages do not overlap. A page shorter than `limit` means the list ended, or no more of it could be fetched."""
    page, limit = max(0, int(page)), max(1, min(100, int(limit)))
    q = dict(search=text.strip()[:80], filter='gguf' if form == 'gguf' else 'mlx', sort=sort if sort in ('downloads', 'likes', 'lastModified', 'trendingScore') else 'downloads',
             direction='-1', limit=str(limit), expand=list(EXPAND))
    if kind in ('text-generation', 'image-text-to-text'): q['pipeline_tag'] = kind
    base, who = HUB + '/api/models?' + urllib.parse.urlencode(q, doseq=True), hashlib.sha256((token or '').encode()).hexdigest()[:16]
    rows, seen, want = [], set(), (page + 1) * limit
    if page >= 64: raise HubError('Refine your search to see more models.')
    cursor, visited = None, set()
    for part in range(min(64, 3 * (page + 1))):   # the hub's own pages also hold other kinds of model, so one of ours may need a few of them
        suffix = '&' + urllib.parse.urlencode({'cursor': cursor}) if cursor else ('&skip=%d' % (part * limit) if part else '')
        key = (base + suffix, who)
        if key in visited: break
        visited.add(key)
        with _cache_lock:
            hit = _cache.get(key)
        if not hit or time.time() - hit[0] >= 600:
            try:
                links = []
                got = _json(key[0], token, tries, links=links)
                if not isinstance(got, list): raise HubError('Hugging Face sent an answer that could not be read. Try again.')
            except HubError as error:
                if len(rows) <= page * limit: raise
                if warnings is not None: warnings.append(str(error))
                break
            hit = (time.time(), [r for r in (_row(d, form) for d in got) if r], len(got), _next_cursor(links[0]))
            with _cache_lock:
                for k in list(_cache):
                    if time.time() - _cache[k][0] >= 600 or len(_cache) >= 64: _cache.pop(k, None)
                _cache[key] = hit
        was_cursor, cursor = cursor, hit[3]
        if when is not None: when.append(hit[0])
        for r in hit[1]:
            if r['repo'] not in seen: seen.add(r['repo']); rows.append(dict(r))
        if len(rows) >= want or (not cursor and (was_cursor or hit[2] < limit)): break
    return rows[page * limit:want]


CATALOG = ROOT / 'catalog.json'     # the last pages of the catalogue, for use without a connection. It stays on this Mac.
_saved_lock = threading.Lock()


def _saved():
    try: v = json.loads(CATALOG.read_text())
    except (OSError, ValueError, RecursionError): return []
    good = lambda r: isinstance(r, dict) and REPO.fullmatch(str(r.get('repo'))) and {'format', 'weightBytes', 'weightCeiling', 'pipeline', 'gated', 'commit', 'architecture', 'custom_code', 'downloads', 'likes', 'updated'} <= r.keys()
    return [p for p in v if isinstance(p, dict) and type(p.get('at')) in (int, float) and isinstance(p.get('name'), list) and isinstance(p.get('rows'), list) and all(map(good, p['rows']))] if isinstance(v, list) else []


def _save_page(page):
    with _saved_lock:
        try:
            ROOT.mkdir(mode=0o700, exist_ok=True); tmp = CATALOG.with_suffix('.tmp'); tmp.write_text(json.dumps([p for p in _saved() if p['name'] != page['name']][-39:] + [page])); tmp.replace(CATALOG)
        except OSError: pass   # a full disk: the page is shown, only not kept


def catalog(text='', kind='', sort='downloads', page=0, form='mlx', ceiling=None):
    """One page of the catalogue for the owner: dict(rows, more, at, saved, warning). form: mlx, gguf or both. No token is sent, so what is
    asked for is not tied to an account. If Hugging Face cannot be reached, the saved copy is given with its date; for words never searched
    before, what fits them in all saved pages. Each row says what is known about it here (_known)."""
    text = ' '.join(text.split())[:80]; page = max(0, int(page)); forms = [form] if form in ('mlx', 'gguf') else ['mlx', 'gguf']
    name = [text.lower(), kind, sort, page, form]; have = _saved(); old = next((p for p in have if p['name'] == name), None); warnings, when, rows, more, saved = [], [], {}, False, False
    order = {'likes': 'likes', 'lastModified': 'updated'}.get(sort, 'downloads'); by = lambda r: r[order] if isinstance(r[order], str if order == 'updated' else (int, float)) else '' if order == 'updated' else -1
    try:
        for f in forms:
            got = search(text, kind, sort, page, warnings=warnings, form=f, tries=1 if old else 2 if have else 4, when=when); more = more or len(got) == 30
            for r in got: rows.setdefault(r['repo'], r)
        rows = sorted(rows.values(), key=by, reverse=True) if len(forms) > 1 else list(rows.values()); at = min(when, default=time.time())
        if not warnings: _save_page(dict(name=name, at=at, more=more, rows=rows))
    except HubError as e:
        saved = True; warnings = [str(e)]
        if old: rows, more, at = old['rows'], old.get('more') is True, old['at']
        else:
            fits = lambda r: all(w in r['repo'].lower() for w in text.lower().split()) and kind in ('', r['pipeline']) and ('gguf' if r['format'] == 'GGUF' else 'mlx') in forms
            used = [(p['at'], r) for p in have[::-1] for r in p['rows'] if fits(r)] if not page else []
            if not used: raise
            for _, r in used: rows.setdefault(r['repo'], r)
            rows, at = sorted(rows.values(), key=by, reverse=True), min(t for t, _ in used)
    return dict(rows=_known(rows, ceiling), more=more, at=at, saved=saved, warning=warnings[0] if warnings else None)


def _known(rows, ceiling=None):
    """Adds to rows of the catalogue what this Mac knows: tested (passed, failed or untested: of exactly this commit, with the engine as it is
    now), fits (within, over or unknown) and blocked (why it cannot run here, or ''). What is not known is said to be unknown."""
    have = {e.get('commit'): (k, e) for k, e in installed().items() if e.get('commit') and e.get('runtime') != 'llama'}; known = {r['revision'] for f in (TESTED['FILE'], TESTED['SHIPPED']) for r in TESTED['_read'](f)['rows']}; out = []
    for r in rows:
        k, e = have.get(r['commit']) or (r['repo'], dict(runtime='bundled', repo=r['repo'], commit=r['commit'], kind='vision' if r['pipeline'] == 'image-text-to-text' else 'text'))
        look = TESTED['look'](k, e) if r['commit'] and r['format'] != 'GGUF' and 'commit ' + r['commit'] in known else dict(state='untested', text='')
        size, most, limit = r['weightBytes'], r['weightBytes'] or r['weightCeiling'], room(ceiling)
        if r['repo'] in seen: fits = dict(fits='within', over='over').get(fit(*seen[r['repo']], ceiling=ceiling)['verdict'], 'unknown')
        else: fits = 'over' if size and size > limit else 'within' if most and (bare(most) + brief()) * 2**30 <= limit else 'unknown'
        blocked = 'Needs access approval from its publisher.' if r['gated'] else 'Needs program code from the model repository, which DENBOX AI does not run.' if r['custom_code'] and r['format'] != 'GGUF' else \
            'The built-in llama.cpp engine does not support this kind of model (%s).' % r['architecture'] if r['format'] == 'GGUF' and r['architecture'] and r['architecture'] not in doctor()['GGUF_ARCHS'] else ''
        out.append(dict(r, tested=look['state'], testedText=look['text'], fits=fits, blocked=blocked))
    return out


def details(repo, revision='main', token=None):
    """Exact revision, files, sizes, hashes, licence and what the app can say about compatibility."""
    if not REPO.match(repo or ''): raise HubError('That is not a Hugging Face model name (owner/name).')
    d = _json('%s/api/models/%s/revision/%s?blobs=true' % (HUB, repo, urllib.parse.quote(revision, safe='')), token)
    if not isinstance(d, dict) or not COMMIT.match(str(d.get('sha') or '')): raise HubError('Hugging Face sent model details that could not be read.')
    if COMMIT.match(revision) and d['sha'] != revision: raise HubError('Hugging Face answered with another revision than the one that was asked for. Nothing was downloaded.')
    part = lambda v: v if isinstance(v, dict) else {}
    files = [dict(name=s['rfilename'], size=s['size'] if type(s.get('size')) is int and s['size'] >= 0 else None, sha256=part(s.get('lfs')).get('sha256'), blob=s.get('blobId'))
             for s in (d.get('siblings') if isinstance(d.get('siblings'), list) else []) if isinstance(s, dict) and isinstance(s.get('rfilename'), str)]
    card = part(d.get('cardData')); some = lambda v: [x for x in (v if isinstance(v, list) else [v]) if isinstance(x, str) and x.strip()]
    cfg = part(d.get('config')); gguf = part(d.get('gguf')); arch, context = gguf.get('architecture'), gguf.get('context_length')
    info = dict(repo=d.get('id', repo), commit=d.get('sha'), gated=d.get('gated') or False, private=d.get('private', False),
                license=', '.join(x[:80] for x in some(card.get('license_name') if card.get('license') == 'other' and some(card.get('license_name')) else card.get('license'))[:3]) or None, pipeline=d.get('pipeline_tag'), updated=d.get('lastModified'), downloads=d.get('downloads'),
                files=files, source='%s/%s/tree/%s' % (HUB, repo, d.get('sha')), model_type=cfg.get('model_type'),
                custom_code=bool(cfg.get('auto_map')) or any(f['name'].endswith('.py') for f in files))
    info['download'] = [f for f in files if NEEDED.search(f['name']) and SAFE_FILE.match(f['name']) and not f['name'].startswith('.')]
    info['size'] = sum(f['size'] or 0 for f in info['download'])
    info['gguf'] = [f for f in files if f['name'].lower().endswith('.gguf')]
    # Who made it, as the repository says: nobody has checked that
    info.update(publisher=info['repo'].split('/')[0], made_from=[x for x in some(card.get('base_model')) if REPO.fullmatch(x)][:3], context=context if type(context) is int and 0 < context < 10**9 else None,
                architecture=arch if isinstance(arch, str) and re.fullmatch(r'[\w.-]{1,60}', arch) else None)
    return info


def providers(repo, token=None):
    """The companies that run this model for Hugging Face Inference Providers now, by the name that goes behind the model name."""
    if not REPO.match(repo or ''): raise HubError('That is not a Hugging Face model name (owner/name).')
    d = _json('%s/api/models/%s?expand=inferenceProviderMapping' % (HUB, repo), token); found = d.get('inferenceProviderMapping') if isinstance(d, dict) else None
    rows = [dict(v, provider=k) for k, v in found.items() if isinstance(v, dict)] if isinstance(found, dict) else [v for v in found if isinstance(v, dict)] if isinstance(found, list) else []
    names = sorted({v['provider'] for v in rows if v.get('status') == 'live' and v.get('task') == 'conversational' and re.fullmatch('[a-z0-9-]{1,40}', str(v.get('provider')))})
    if not names: raise HubError('No company runs this model for Hugging Face at the moment. Choose another one.')
    return names


def loads(name, vision):
    """Whether the built-in runtime reads this weight file: from the top of the model folder only, model*.safetensors for text, and for pictures
    any .safetensors but the second copy that some publishers add as consolidated.safetensors."""
    return name.endswith('.safetensors') and '/' not in name and (not name.endswith('consolidated.safetensors') if vision else name.startswith('model'))


def trim(info, config):
    """info without the weight files that the runtime does not load, so they are neither downloaded nor counted. Unchanged if none would be left, or if config.json is not known."""
    vision = isinstance(config, dict) and isinstance(config.get('vision_config'), dict); have = info.get('download', info['files'])
    spare = [f for f in have if f['name'].endswith('.safetensors') and not loads(f['name'], vision)]
    if not isinstance(config, dict) or not spare or not any(loads(f['name'], vision) for f in have): return info
    return dict(info, download=[f for f in have if f not in spare], size=(info.get('size') or 0) - sum(f.get('size') or 0 for f in spare))


def config(info):
    """config.json of a model on Hugging Face, or None if it has none that can be read. A connection that fails says nothing about the model: that is an error."""
    try: return _json('%s/%s/resolve/%s/config.json' % (HUB, info['repo'], info['commit']), most=200000)
    except HubError as e:
        if e.retry or e.status == 429: raise


def tested(repo, commit=None, token=None, say='this model'):
    """details() of a model the app may choose by itself, of the revision in PINS and no other. commit: the revision a download began with, if one did."""
    if repo not in PINS or commit not in (None, PINS[repo][0]): return details(repo, commit or 'main', token)   # not chosen by the app, or begun with an earlier copy of it
    try: i = details(repo, PINS[repo][0], token)
    except HubError as e:
        if e.status == 404 or e.status == 401 and not token: raise NotTested('The tested version of %s is no longer on Hugging Face. Nothing was downloaded, and no other version is taken instead.' % say)
        raise
    rows = {n: (int(size), h) for n, size, h in (l.split() for l in PINS[repo][1].split('\n') if l)}; there = {f['name']: f for f in i['download']}
    if set(rows) != set(there) or any(there[n]['size'] != size or h != (there[n]['blob'] if len(h) == 40 else there[n]['sha256'] or h) for n, (size, h) in rows.items()):
        raise NotTested('Hugging Face now names other files for the tested version of %s. Nothing was downloaded.' % say)
    for n, f in there.items(): f['pin'] = rows[n][1]
    return i


LABEL = re.compile(r'(?:^|[-_.])((?:UD-|i1-)?(?:I?Q\d(?:_[A-Z0-9]+)*|TQ\d_\d|BF16|F16|F32|MXFP4))(?=$|[-_.])', re.I)   # how strongly a GGUF file is compressed, as its name says


def listed_gguf(name):
    """Whether a .gguf file is offered by its name: not one that cannot be saved, and not the imatrix data used to make variants. A model made with it says in its name how strongly it is compressed."""
    base = name.rsplit('/', 1)[-1]
    return bool(SAFE_FILE.match(name)) and ('imatrix' not in base.lower() or bool(LABEL.search(base[:-5])))


def variants(info, supported=None, ceiling=None, free=None):
    """The GGUF models a repository holds, smallest first. Each is one entry, also if it is split into parts: dict(id, label, files, parts,
    size (all files that would be downloaded), need (GB of memory without the conversation, an estimate), fits (within: also with a short
    conversation; tight: perhaps not with one; over; unknown), storage, picture (its picture part or None), pictureWhy, status supported |
    incompatible | unknown, reasons). info: from details(). Nothing is downloaded for this; whether the files are what they seem is checked
    once they are here."""
    D = doctor(); arch, sets, eyes, base = info.get('architecture'), {}, {}, lambda n: n.rsplit('/', 1)[-1]
    for f in info.get('gguf') or []:
        if not listed_gguf(f['name']): continue
        m = D['GGUF_SHARD'].match(f['name']); (eyes if 'mmproj' in base(f['name']).lower() else sets).setdefault((m[1], int(m[3])) if m else (f['name'][:-5], 0), {})[int(m[2]) if m else 1] = f
    label = lambda stem: ([m[1].upper() for m in LABEL.finditer(base(stem))] or [None])[-1]; plain = lambda stem: LABEL.sub('', base(stem)).lower().replace('mmproj', '').strip('-_.')
    # Which picture part belongs to a model is only certain where a repository holds one model and one part (in any number of formats)
    eye, why = None, None
    if arch in D['PROJECTORS'] or arch and eyes:
        if arch not in D['PROJECTORS']: why = 'Text only: DENBOX AI knows no picture part for models of type %s.' % arch
        elif not eyes: why = 'Text only: this kind of model can read pictures, but its picture part is not in this repository.'
        elif len({plain(s) for s, _ in sets}) > 1 or len({plain(s) for s, _ in eyes}) > 1: why = 'Text only: it is not certain which picture part belongs to which model here.'
        else:
            order = ['F16', 'BF16', 'F32']; good = sorted((order.index(label(s)) if label(s) in order else 9, x[1]['name'], x[1]) for (s, total), x in eyes.items() if not total and x[1]['size'] and x[1]['sha256'])
            if good: eye = good[0][2]
            else: why = 'Text only: its picture part has no size or checksum here, so it cannot be checked.'
    elif eyes: why = 'Whether its picture part belongs to it is not known.'
    common = ['Needs access approval from its publisher on Hugging Face.'] if info.get('gated') else []
    if (supported or {}).get('gguf') is False: common.append('This copy of DENBOX AI is missing the built-in llama.cpp engine. Download the app again.')
    if arch in D['GGUF_NOT_CHAT']: common.append('A model of type %s does not answer messages.' % arch)
    elif arch and arch not in D['GGUF_ARCHS']: common.append('The built-in llama.cpp engine does not support this kind of model (%s).' % arch)
    labels = [label(s) for s, _ in sets]; out = []
    for (stem, total), parts in sets.items():
        l, files, bad, doubt = label(stem), [parts[i] for i in sorted(parts)], list(common), [] if arch else ['The repository does not say what kind of model it is, so whether it runs here is not known.']
        gone = (total or 1) - len([i for i in parts if 1 <= i <= (total or 1)])
        if gone: bad.append('%d of its %d parts are not in the repository.' % (gone, total))
        if any(not 1 <= i <= (total or 1) for i in parts): bad.append('A part has a number that cannot be right.')
        if any(f['size'] == 0 for f in files): bad.append('One of its files is empty.')
        if any(f['size'] is None for f in files): doubt.append('Its size is not published.')
        if any(not re.fullmatch('[0-9a-f]{64}', str(f['sha256'])) for f in files): doubt.append('No checksum is published for it, so a download could not be checked.')
        size = sum(f['size'] for f in files) if files and not any(f['size'] is None for f in files) and not gone else None; whole = size + (eye['size'] if eye else 0) if size else None
        exact = bare(whole) + (llama()['PICTURE'] / 2**30 if eye else 0) if whole else 0; need = round(exact, 1) or None; limit = room(ceiling) / 2**30; most = max(memory_gb() * 0.8, limit)   # a limit that was lowered refuses nothing, because it can be raised again
        if need and need > most: bad.append('Needs about %.1f GB while answering, and more for the conversation; DENBOX plans with %.1f GB for a model.' % (need, most))
        name = l if l and labels.count(l) == 1 else '%s-%s' % (l or 'file', hashlib.sha256(stem.encode()).hexdigest()[:8])
        out.append(dict(id=name, label=l or base(stem), name=base(stem), files=[f['name'] for f in files], parts=total or 1, size=whole, need=need, fits='unknown' if not need else 'over' if need > limit else 'within' if exact + brief(arch, info.get('context')) <= limit else 'tight',
                        storage=download_space(whole, free) if whole and free is not None else None, picture=eye['name'] if eye else None, pictureWhy=why, status='incompatible' if bad else 'unknown' if doubt else 'supported', reasons=bad + doubt))
    return sorted(out, key=lambda v: (v['size'] is None, v['size'] or 0, v['name']))


def pick(info, name, supported=None, ceiling=None):
    """info for Download, with the files of one variant (its id) only. They are kept side by side, whatever folder they have in the repository."""
    v = next((v for v in variants(info, supported, ceiling) if v['id'] == name), None)
    if not v: raise HubError('That variant is not in this revision of the model.' if name else 'This model comes in several variants. Open it in the catalogue and choose one.')
    if v['status'] != 'supported': raise HubError(' '.join(v['reasons']))
    base = lambda n: n.rsplit('/', 1)[-1]; files = {f['name']: f for f in info['files']}
    return dict(info, variant=v['id'], label=v['label'], size=v['size'], kind='text', pictureWhy=v['pictureWhy'], download=[dict(files[n], name=base(n), at=n) for n in v['files'] + ([v['picture']] if v['picture'] else [])])


def readme(repo, commit, token=None, limit=60000):
    """The model card as plain text, for display only. Never treated as instructions."""
    if not (REPO.match(repo) and COMMIT.match(commit)): raise HubError('Bad model reference')
    with _get('%s/%s/resolve/%s/README.md' % (HUB, repo, commit), token) as r:
        return r.read(limit).decode('utf-8', 'replace')


def recommended_repo(rows, memory):
    """The first suitable catalog entry that is meant for a Mac with this much memory, or None. Minimum RAM is guidance, not an execution test."""
    fits = [r for r in rows if r.get('status') == 'supported' and not r['storage']['shortfall']]
    says = lambda r: (r.get('fit') or {}).get('verdict', 'fits')   # against the memory limit that applies now
    fits = [r for r in fits if says(r) == 'fits'] or [r for r in fits if says(r) != 'over']
    return next((r['repo'] for r in fits if memory >= r.get('min_gb', 0)), None)


KEEP = 6 * 10**9   # bytes that a download leaves free on the disk. With less than 5 GB of 2**30 bytes no model is started afterwards (resources.py)


def download_space(size, free, have=0):
    """Fresh download or resume, with what has to stay free (KEEP)."""
    required = max(0, size - have) + KEEP
    return dict(required=required, shortfall=max(0, required - free))


def memory_gb():
    return os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') / 2**30


def _shape(config):
    """The part of config.json about the text model, and a reader for it. A config can say anything; only plain positive numbers count."""
    c = config if isinstance(config, dict) else {}
    c = c['text_config'] if isinstance(c.get('text_config'), dict) and c['text_config'] else c
    return c, lambda k: c[k] if type(c.get(k)) is int and 0 < c[k] < 10**7 else 0


LARGE = 25   # GB: a model whose need is not known counts as a large one
# Working space of an answer besides weights and conversation, measured on an M4 Max for four shapes and five lengths (docs/BENCHMARKS.md):
# up to 0.8 GB for the steps in which the prompt is read, which hardly depends on the model, 0.1 GB that MLX may hold back (KEEP in
# mlxengine.py), up to 0.6 GB for the program with its tokenizer and picture reader, and 0.25 GB in reserve for what was not measured.
WORK, WORK_GGUF = 1.75 * 2**30, 1.5 * 2**30   # llama.cpp was measured apart


def estimate(info, config=None, context=8192):
    """One careful figure in GB, used to refuse a download: the upper end of fit(), as on the page and before an answer. All weights stay
    resident, also for mixture-of-experts models."""
    known = all(f.get('size') is not None for f in info.get('download') or [] if f['name'].endswith('.safetensors'))
    return round(_upper(fit(info.get('size') if known else None, config, context)), 1)


def _upper(f):
    """GB: the upper end of a fit(). With a part that is not known it is LARGE, or more if the known parts alone are more."""
    return f['high'] / 2**30 if f['high'] is not None else max(LARGE, sum(p['high'] or 0 for p in f['parts']) / 2**30)


# Text models for which the built-in runtime really keeps only a window of the conversation in their "sliding_attention" layers
# (read in mlx_lm 0.32.2: the ones that make a RotatingKVCache). For others the window only lowers the lower end of the range.
WINDOWED = {'cohere2', 'exaone4', 'gemma3_text', 'gemma3n_text', 'gemma4_text', 'gpt_oss', 'llama', 'ministral3', 'olmo3'}
PICTURE = 1024          # qwen.py makes a picture at most this many points wide and high before the model sees it
seen = {}               # repository → (size in bytes or None, config): models looked at in this session, so a new limit needs no new request


def look(info, config):
    """Remembers what fit() needs to know about a model on Hugging Face. The last 60 are enough."""
    if info.get('gguf') and not any(f['name'].endswith('.safetensors') for f in info['files']): return   # the size depends on which file is chosen
    known = all(f.get('size') is not None for f in info.get('download', []))
    seen.pop(info['repo'], None); seen[info['repo']] = (info['size'] if known else None, config)
    while len(seen) > 60: seen.pop(next(iter(seen)))


def cache_range(config, context):
    """Bytes the conversation of `context` tokens takes, as (least, most), or None when the config does not say enough: a key and a
    value for every layer, key-value head, unit of head width and token. What the config leaves open makes the range wider."""
    c, n = _shape(config)
    layers, heads, window = n('num_hidden_layers'), n('num_attention_heads'), n('sliding_window')
    head = n('head_dim') or (n('hidden_size') // heads if heads else 0)
    few, many = (n('num_key_value_heads'),) * 2 if n('num_key_value_heads') else (1, heads)   # not stated: anything from one shared head to one each
    if not (layers and head and many) or layers > 1000 or n('kv_lora_rank'): return None      # kv_lora_rank: a compressed cache this formula does not describe
    outer = config if isinstance(config, dict) else {}
    kind = next((d for d in (c.get('dtype'), c.get('torch_dtype'), outer.get('dtype'), outer.get('torch_dtype')) if isinstance(d, str)), None)
    small, large = {'bfloat16': (2, 2), 'float16': (2, 2), 'float32': (4, 4)}.get(kind, (2, 4))
    kinds, every, short = c.get('layer_types'), n('sliding_window_pattern'), min(window or context, context)
    if not isinstance(kinds, list) and window and every: kinds = ['full_attention' if (i + 1) % every == 0 else 'sliding_attention' for i in range(layers)]
    if isinstance(kinds, list) and len(kinds) == layers:
        full, slide = kinds.count('full_attention'), kinds.count('sliding_attention') if window else 0
        least = full * context + slide * short                                  # another kind of layer: from nothing to a full cache
        most = least + (layers - full - slide) * context if c.get('model_type') in WINDOWED else layers * context
    else:
        most = layers * context
        least = layers * short if window and c.get('use_sliding_window') is not False else most
    if n('num_kv_shared_layers'): least = 0                                     # some layers borrow the cache of others
    return 2 * few * head * small * least, 2 * many * head * large * most


def picture_range(config):
    """((least, most) bytes to look at one picture, most tokens it adds to the conversation); None if unknown, () for a text model."""
    v = config.get('vision_config') if isinstance(config, dict) else None
    if v is None: return ()
    v, n = _shape(v)
    patch, wide, heads, merge = n('patch_size'), n('hidden_size'), n('num_heads') or n('num_attention_heads'), n('spatial_merge_size')
    if not (patch and wide and heads and merge) or patch > PICTURE: return None
    parts = (PICTURE // patch) ** 2
    # Least: one layer of values at 16 bit. Most: 32 bit, four times as wide inside a layer, and the scores of every part with every other held at once.
    return (parts * wide * 2, parts * wide * 16 + heads * parts * parts * 4), parts // merge**2


def room(ceiling=None):
    """Bytes a model may use. ceiling: the GPU's limit for a program started now, in MiB, as PerfLimiter reports it. It is a limit and
    not a promise, so at least 4 GB or 10% of the memory stays with macOS and the other apps. Without it: 80% of the memory, the app's own rule."""
    total = memory_gb() * 2**30
    return total * 0.8 if not ceiling else min(ceiling * 2**20, total - max(4 * 2**30, total * 0.1))


def fit(size, config=None, context=8192, ceiling=None, peak_gb=None, offload=False, held=None, seeing=None, pictures=1):
    """Whether a model fits, as a range with every part and where it comes from: measured, file (its size on disk), estimate or unknown.
    size: bytes of the weights. peak_gb: what the test answer on this Mac really used, in units of 1,000,000,000 bytes (modelcheck.py);
    it was a very short conversation, so the memory of a longer one is added. offload: the runtime leaves part of the model on disk.
    seeing: ((bytes from, to), tokens) for reading a picture, where config does not say it.
    pictures: how many it looks at, if it can. held: bytes the engine takes for `context` tokens when it loads the model, however short the conversation is (GGUF).
    verdict: fits (also the upper end), tight (only the lower end), over (not even that), unknown (the upper end is not known)."""
    G = 2**30; parts = []; c, n = _shape(config)
    add = lambda name, source, low, high: parts.append(dict(name=name, source=source, low=low, high=high))
    size = size if type(size) in (int, float) and size > 0 else None
    context = min(context, n('max_position_embeddings') or context)
    picture = (seeing or picture_range(config)) if pictures else ()
    if picture: picture = tuple(b * pictures for b in picture[0]), picture[1] * pictures
    if type(peak_gb) in (int, float) and peak_gb > 0:
        add('model', 'measured', (peak_gb - 0.05) * 1e9, (peak_gb + 0.05) * 1e9)    # written down with one decimal
        add('work', 'estimate', 0, WORK)
    elif size:
        add('model', 'file', 0 if offload else size, size)
        add('work', 'estimate', 0.2 * G, 0.15 * size + WORK_GGUF if held else 0.08 * size + WORK)                           # measured for two small models (docs/BENCHMARKS.md): 0.2 GB
    else: add('model', 'unknown', 0, None)
    talk, more = (held, held) if held else cache_range(config, context), (held, held) if held else cache_range(config, context + (picture[1] if picture else 0))
    add('talk', 'estimate', *talk) if talk else add('talk', 'unknown', 0, None)
    if picture: add('picture', 'estimate', picture[0][0], picture[0][1] + (more[1] - talk[1] if talk else 0))
    elif picture is None: add('picture', 'unknown', 0, None)
    low = sum(p['low'] for p in parts); high = None if any(p['high'] is None for p in parts) else sum(p['high'] for p in parts); free = room(ceiling)
    return dict(parts=parts, low=low, high=high, room=free, context=context, verdict='over' if low > free else 'unknown' if high is None else 'fits' if high <= free else 'tight')


def config_of(entry):
    """config.json of an installed model, or {} when there is none that can be read."""
    try:
        with open(_folder(entry) / 'config.json', 'rb') as f: c = json.loads(f.read(2**21))
        return c if isinstance(c, dict) else {}
    except (OSError, ValueError, TypeError, RecursionError): return {}


def fits(context=8192, ceiling=None):
    """fit() for every model on this Mac, by key, and for every model looked at in this session, by repository."""
    context = context if type(context) is int and 256 <= context <= 2**20 else 8192
    out = {r: fit(size, cfg, context, ceiling) for r, (size, cfg) in list(seen.items())}
    for k, e in installed().items(): out[k] = _fit(k, e, context, ceiling)
    return out


def _fit(k, e, context, ceiling=None, pictures=1):
    """fit() for an installed model. What was measured counts only if the test was made with exactly this model, engine and version."""
    if e.get('runtime') == 'llama':    # it takes its whole context at once, so the length planned on the page changes nothing
        whole = llama()['window'](e); return fit(e.get('size'), None, whole, ceiling, held=(e.get('kv') or 0) * whole or None, seeing=((0, llama()['PICTURE']), 0) if e.get('mmproj') else None)
    return fit(e.get('size'), config_of(e), context, ceiling, TESTED['peak'](k, e), offload=e.get('runtime') == 'omlx', pictures=pictures)


def bare(size):
    """GB a GGUF model takes before its conversation is counted, with the same reserve as in fit(). For lists, where only the size is known."""
    return (size * 1.15 + WORK_GGUF) / 2**30


# KiB of memory one token of conversation takes at most with the usual models of a kind, from their published numbers. Kinds that are not here take 256 or less
WIDE = {**dict.fromkeys(('gemma', 'gemma2', 'gemma3', 'gemma4'), 512), **dict.fromkeys(('phi2', 'phi3', 'minicpm', 'stablelm'), 384), **dict.fromkeys(('olmo', 'olmo2', 'qwen', 'baichuan', 'orion', 'xverse', 'mpt', 'gptneox', 'gptj', 'bloom', 'plamo'), 800), 'command-r': 1280}


def shorter(rec):
    """The record of a GGUF model with a window that holds every test of probes.py (the largest takes less than 5,000 tokens), for when its whole one is not free now."""
    return dict(rec, context=min(8192, rec.get('context') or 8192)) if rec.get('runtime') == 'llama' else rec


def brief(arch=None, context=None):
    """GB the shortest conversation may take with a GGUF model: 4,096 tokens, the least its engine reserves (window() in llamacpp.py). How much a token takes stands
    only in the file itself, so before the download this is an estimate, and rather too high: a model that should fit must not be refused once it is here."""
    each = WIDE.get(arch, 800 if arch == 'llama' and context and context <= 4096 else 256)   # Llama 2 and what was made from it
    return min(context or 4096, 4096) * each / 2**20


UNKNOWN = 'How much memory '   # how need() begins when it does not know


def need(entry, context, pictures=0):
    """(who, GB) for admit(): the upper end of fit(), for the length and the pictures of this answer. entry: the record a worker has."""
    k = entry.get('key'); row = registry().get(k); same = isinstance(row, dict) and all(row.get(x) == entry.get(x) for x in ('path', 'commit', 'runtime'))
    e = dict(entry, size=entry.get('size') or (row.get('size') if same else None)); folder = _folder(e); size = e['size']   # the record of an MLX model does not hold it
    if type(size) not in (int, float) or size <= 0:
        vision = isinstance(config_of(e).get('vision_config'), dict)
        try: e['size'] = sum(p.stat().st_size for p in folder.glob('*.safetensors') if not p.name.startswith('.') and loads(p.name, vision)) if folder else None
        except OSError: e['size'] = None
    name = (str(e.get('repo') or '').split('/')[-1] or 'The chosen model') + (' · ' + str(e['variant']) if e.get('variant') else ''); f = _fit(k, e, context, None, pictures)
    if f['high'] is None: return UNKNOWN + '%s takes is not known, so it counts as a large model and' % name, _upper(f)
    return name, _upper(f)


SHARD = re.compile(r'^(.*)-(\d{5})-of-(\d{5})\.safetensors$')


def compatibility(info, supported, config=None, ceiling=None):
    """supported: {'lm': set(model_types), 'vlm': set(model_types)} from the bundled runtime.
    Returns (status, reasons, kind) with status supported | incompatible | unknown. "supported" is only said when the files
    that would be installed are ones the runtime reads, and their size and config are known. A raised memory limit (see room()) lets a
    larger model through; a lowered one never refuses one, because it can be raised again: the page then says that it does not fit."""
    reasons, doubts = [], []
    if info.get('gguf') and not any(f['name'].endswith('.safetensors') for f in info['files']):   # variants() says it for each; the doctor decides once a file is here
        blocked = ['Needs access approval from its publisher on Hugging Face.'] if info.get('gated') else []
        if not any(listed_gguf(f['name']) and 'mmproj' not in f['name'].rsplit('/', 1)[-1].lower() for f in info['gguf']):
            return 'incompatible', blocked + ['None of its .gguf files is a model with a file name DENBOX AI can use (letters, digits, dots, hyphens and underscores).'], 'text'
        return 'incompatible' if blocked else 'unknown', blocked + ['This model comes in several variants. Open it in the catalogue and choose one.'], 'text'
    cfg = config if isinstance(config, dict) else {}
    if info.get('gated'): reasons.append('Needs access approval from its publisher on Hugging Face.')
    if info.get('custom_code') or cfg.get('auto_map') or cfg.get('model_file'): reasons.append('Needs program code from the model repository, which DENBOX AI does not run.')
    mt = cfg.get('model_type') or info.get('model_type')
    vision = isinstance(cfg.get('vision_config'), dict)   # as in doctor.py and modelcheck.py; some text models carry an empty note
    kind = 'vision' if vision else 'text'; info = trim(info, config)
    top = [f for f in info.get('download', info['files']) if loads(f['name'], vision)]
    sets = {}
    for f in top:
        if f['name'].startswith('model'):
            m = SHARD.match(f['name'])
            if m and not 1 <= int(m.group(2)) <= int(m.group(3)):
                reasons.append('Invalid weight shard number.')
            sets.setdefault((m.group(1), int(m.group(3))) if m else (f['name'], 0), []).append(f)
    if not any(f['name'].endswith('.safetensors') for f in info['files']): reasons.append('No safetensors weights (other formats are not loaded).')
    elif not top: reasons.append('Its safetensors files are not where the built-in runtime looks for model weights.')
    elif len({f['name'] for f in top}) != len(top): reasons.append('Duplicate weight file names.')
    elif any(f.get('size') == 0 for f in top): reasons.append('An empty weight file cannot be loaded.')
    elif len(sets) > 1: reasons.append('Holds more than one set of weights, so which one would be loaded is not clear.')
    elif any(total and len(found) != total for (_, total), found in sets.items()): reasons.append('Some of its weight files are missing.')
    if any(f['name'].endswith(('.bin', '.pt', '.pkl', '.pth')) and not any(g['name'].endswith('.safetensors') for g in info['files']) for f in info['files']):
        reasons.append('Only pickle-based weights, which are unsafe to load.')
    if not isinstance(mt, str) or not mt.strip(): return ('unknown' if not reasons else 'incompatible'), reasons + ['Model type unknown.'], kind
    why = doctor()['left_out'](dict(cfg, model_type=mt))   # the type may come from the catalogue alone
    if why: reasons.append(why)
    elif not supported['lm'] and not supported['vlm']: doubts.append('The built-in runtime did not say which models it can load.')
    elif vision and mt not in supported['vlm']: reasons.append('Picture models of type %s are not supported by the built-in runtime.' % mt)
    elif not vision and mt not in supported['lm'] and mt not in supported['vlm']: reasons.append('Model type %s is not supported by the built-in runtime.' % mt)
    if not isinstance(config, dict): doubts.append('Its config.json could not be read.')
    if any(f.get('size') is None for f in top): doubts.append('The size of its weights is not published, so the memory it needs is not known.')
    else:
        need, f, most = estimate(info, config), fit(info.get('size'), config), max(memory_gb() * 0.8, room(ceiling) / 2**30); known = f['high'] is not None or need > LARGE
        if not known and LARGE > most: doubts.append('How much memory it needs is not known, so it counts as a large model (%d GB), more than this Mac can give.' % LARGE)
        if known and need > most: reasons.append('Needs about %.1f GB while answering; DENBOX AI plans with %.1f GB for a model on this Mac.' % (need, most))
    return ('incompatible' if reasons else 'unknown' if doubts else 'supported'), reasons + doubts, kind


# ---------- registry ----------
class _Gate:
    """One change of the list at a time: of this program, and of another one that uses the same models (assistantlink.py)."""
    def __init__(self): self._own, self._file = threading.Lock(), None

    def __enter__(self):
        self._own.acquire()
        try: self._file = open(ROOT / '.registry-lock', 'a'); fcntl.flock(self._file, fcntl.LOCK_EX)
        except OSError: pass   # no folder yet, or one that cannot be written: then the change itself says so

    def __exit__(self, *_):
        if self._file: self._file.close(); self._file = None
        self._own.release()


_reg_lock = _Gate()


def _key(repo, commit, variant=None): return repo.replace('/', '__') + ('--' + variant if variant else '') + '@' + commit[:12]   # Hugging Face allows no -- in a name


def _rows(path):
    """The rows in a registry file. ValueError when there is something else in it."""
    try: reg = json.loads(path.read_text())
    except RecursionError: raise ValueError('damaged') from None
    if not isinstance(reg, dict): raise ValueError('damaged')
    return reg


def registry():
    try: return _rows(REGISTRY)
    except OSError: return {}
    except ValueError: pass
    try: return _rows(KEPT)   # damaged: the copy made with the last change
    except (OSError, ValueError): return {}


def _write(path, text):
    """Replaces a file only when the new one is wholly on the disk."""
    tmp = path.with_suffix('.tmp')
    with open(tmp, 'w') as f: f.write(text); f.flush(); os.fsync(f.fileno())
    tmp.replace(path)


def _save(reg):
    ROOT.mkdir(mode=0o700, exist_ok=True); text = json.dumps(reg, indent=1)
    try: _rows(REGISTRY)
    except OSError: pass
    except ValueError:   # set aside, not lost. A second name for the file, so that there is always one under the first
        try: (ROOT / 'registry-damaged.json').unlink(missing_ok=True); os.link(REGISTRY, ROOT / 'registry-damaged.json')
        except OSError: pass
    _write(REGISTRY, text)
    try: _write(KEPT, text)
    except OSError: pass   # a full disk: the copy from before stays


def _kept(reg):
    """Whether both files hold these rows."""
    try: return _rows(REGISTRY) == reg == _rows(KEPT)
    except (OSError, ValueError): return False


def update(key, **fields):
    with _reg_lock:
        reg = registry(); reg.setdefault(key, {}).update(fields); _save(reg); return reg[key]


def local_entries(omlx_python=ENGINE['OMLX']):
    """An already-installed checkpoint described by q4.json and an existing oMLX installation: the owner's model.
    It keeps running through their oMLX exactly as before; it is never downloaded or offered to others."""
    try:
        m = json.loads(pathlib.Path('q4.json').read_text()); path = pathlib.Path(m['id'].split('/')[-1])
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return {}
    if not ((path / 'config.json').exists() and pathlib.Path(omlx_python).exists()): return {}
    try: cfg = json.loads((path / 'config.json').read_text())
    except (OSError, ValueError, RecursionError): cfg = None
    bad = {} if isinstance(cfg, dict) else dict(state='FAILED', error='The file config.json in the folder of this model is damaged, so the model is not used. Put a sound copy of it there.')   # the other models still work
    size = sum(s.get('size') or 0 for s in m.get('siblings', []))
    return {'local:' + m['id']: dict(dict(repo=m['id'], commit=m.get('sha'), path=str(path), runtime='omlx', kind='vision' if 'vision_config' in (cfg or {}) else 'text',
                                         size=size, state='READY', license=(m.get('cardData') or {}).get('license'), note='Your installed checkpoint, run by oMLX'), **bad)}


def installed():
    out = dict(local_entries())
    for k, v in registry().items():
        if not isinstance(v, dict) or not _folder(v) or not _folder(v).is_dir(): continue
        if v.get('installed') and v.get('state') in ('PAUSED', 'CANCELED'):   # a second download of it was ended; until that is complete, the files from before stay as they are
            out[k] = dict(v, state='FAILED', error='A new download of this model was ended. The copy from before is still here: press Check again.')
        elif v.get('state') in ('READY', 'INSTALLED', 'FAILED', 'LOADING', 'SMOKE TEST'):
            bad = ENGINE['fault'](v)   # an unknown engine is shown as a failed model, whose Check again repairs it
            out[k] = dict(v, state='FAILED', error='It is not recorded which engine runs this model. Press Check again.') if bad else v
    return out


def _adopt():
    """Migration: an installation from before the hub has the owner's checkpoint and no record of a choice. The choice is written
    down once, by name, so no worker has to guess. A record that is there but damaged is never replaced."""
    if ACTIVE.exists() or ACTIVE.is_symlink(): return
    for k, e in local_entries().items():
        if e['state'] == 'READY': return _write_active(_record(k, e))   # damaged now: chosen as soon as it can be read


RECORD = ('runtime', 'path', 'kind', 'repo', 'commit', 'blind', 'file', 'size', 'context', 'kv', 'mmproj', 'variant')   # the last six are for GGUF models


def _record(key, e):
    """What the workers are told about a model."""
    return dict(key=key, **{k: e.get(k) for k in (RECORD if e.get('runtime') == 'llama' else RECORD[:6])}, **({'adapter': e['adapter']} if e.get('adapter') else {}))   # adapter: a personal version (lab.py)


def _choice():
    """(the chosen model or None, what is wrong with the record or '')."""
    try: _adopt()
    except OSError: pass   # a folder that cannot be written: reported by the checks in Diagnostics
    try: a = json.loads(ACTIVE.read_text())
    except FileNotFoundError: return None, ''
    except (OSError, ValueError, RecursionError): return None, ENGINE['DAMAGED']
    bad = ENGINE['fault'](a)
    if bad: return None, '' if isinstance(a, dict) and a.get('runtime') == 'none' else bad
    if a['runtime'] == 'cloud': return a, ''
    if a['runtime'] in SERVER['KINDS']:
        bad = SERVER['trouble'](a) or ('' if isinstance(a.get('model'), str) and a['model'] else ENGINE['DAMAGED']); return (None, bad) if bad else (a, '')
    e = installed().get(a.get('key')) if isinstance(a.get('key'), str) else None
    if not e and a['runtime'] == 'omlx' and not ENGINE['present']('omlx'): return None, ENGINE['NO_OMLX']   # the program is missing, whatever became of the files
    if not e: return None, 'The model that was chosen is no longer on this Mac.' + ENGINE['REPAIR']
    if e.get('runtime') == 'omlx' and e.get('state') == 'FAILED': return None, e['error']   # it is in no registry, so no check could repair it
    if e.get('runtime') != a['runtime']: return None, ENGINE['DAMAGED']   # the workers read this file, so it must agree with the list
    return dict(e, key=a['key']), ''


def active():
    """The model that answers, or None. Never replaced by another one: trouble() says why there is none."""
    return _choice()[0]


def trouble(): return _choice()[1]


def chosen():
    """The key written down as the choice, whether or not that model can answer."""
    try: return json.loads(ACTIVE.read_text()).get('key')
    except (OSError, ValueError, AttributeError): return None


def repair(key):
    """Gives a model whose record names no known engine the engine its own files need."""
    e = registry().get(key)
    if isinstance(e, dict) and ENGINE['fault'](e) and _folder(e):
        found = 'llama' if e.get('file') else engine_of(_folder(e))
        if found: update(key, runtime=found)


def engine_of(folder):
    """The engine for the files in a model folder, or None. Never the owner's oMLX: that is not for imported models."""
    return 'bundled' if any(not p.name.startswith('.') for p in folder.glob('*.safetensors')) else None


def set_active(key=None, cloud=None, server=None):
    """Chooses the model used for new messages. Never switches by itself. server: a record made by servers.choose()."""
    if server: return _write_active(server)
    if cloud:
            _write_active(dict(runtime='cloud', key='cloud:' + cloud['model'], **cloud)); return
    e = installed().get(key)
    if not e or e.get('state') != 'READY': raise HubError('That model is not ready.')
    _write_active(_record(key, e))


def _write_active(v):
    tmp = ACTIVE.with_name('.active-model.tmp'); tmp.write_text(json.dumps(v)); tmp.replace(ACTIVE)


def forget_server(kind):
    """Removes the connection to another program. If it was answering, no model is chosen now."""
    a = active(); SERVER['forget'](kind)
    if a and a.get('runtime') == kind: _write_active(dict(runtime='none', key=None)); return True
    return False


def _holding(name):
    """Whether another program is at work on models now: assistantlink.py (assistant.lock), or denbox pull or test in a terminal (cli.lock)."""
    try:
        with open(name) as f: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return False
    except BlockingIOError: return True
    except OSError: return False


def recover(who=None):
    """At start: a download cut off by quitting becomes PAUSED, or CANCELED if that was pressed before (ends). A test cut off becomes INSTALLED (check again).
    who: 'assistant' for assistantlink.py, which puts only its own rows right. Such rows are left alone while that program, or a denbox command, is at work on them."""
    beside = _holding('cli.lock') or who is None and _holding('assistant.lock')
    with _reg_lock:
        reg = registry(); changed = False
        for k, v in reg.items():
            if not isinstance(v, dict) or who and v.get('by') != who or beside and v.get('by') == 'assistant': continue
            if v.get('by') and v.get('state') in ('DOWNLOADING', 'VERIFYING', 'LOADING', 'SMOKE TEST'): v['by'] = None
            if v.get('state') in ('DOWNLOADING', 'VERIFYING'): v['state'] = 'CANCELED' if v.get('ends') else 'PAUSED'; changed = True
            elif v.get('state') in ('LOADING', 'SMOKE TEST'): v.update(state='INSTALLED', cut=(v.get('cut') or 0) + 1); changed = True
            if v.get('state') in ('CANCELED', 'READY') and KEY.match(k): shutil.rmtree(STAGING / k, ignore_errors=True)   # nobody goes on with these. First, because the list below needs room on the disk
        try:
            if changed or reg and not _kept(reg): _save(reg)
        except OSError: pass   # a full disk does not keep the app from opening
    if who: return
    try:
        _adopt(); a = active()
        if a and (a['runtime'] == 'llama' or a.get('adapter')) and json.loads(ACTIVE.read_text()) != _record(a['key'], a): _write_active(_record(a['key'], a))   # chosen in 0.16.0, which notes less than the engine needs, or in a version before 0.20.0, which knows no adapter
    except (OSError, ValueError): pass


KEY = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]*@[0-9a-f]{12}$')   # what _key() makes: one folder name, never a path


def _folder(e):
    """The folder a registry row names, or None when the row does not name one."""
    return pathlib.Path(e['path']) if isinstance(e, dict) and isinstance(e.get('path'), str) and e['path'] else None


def discard(key):
    """Forgets a paused, failed or canceled download and frees its partial files. Installed models use remove()."""
    with _reg_lock:
        reg = registry(); e = reg.get(key)
        if not isinstance(e, dict) or e.get('state') not in ('PAUSED', 'FAILED', 'CANCELED') or (_folder(e) and _folder(e).is_dir()):
            raise HubError('Nothing to discard.')   # an installed model is deleted with remove(), after confirmation
        if KEY.match(key): shutil.rmtree(STAGING / key, ignore_errors=True)   # first: on a full disk the list below finds room only then
        reg.pop(key); _save(reg)


# ---------- downloads ----------
CHANGED = 'The files on Hugging Face are no longer the ones this download began with, so it was stopped and nothing was installed. Discard it and download the model again.'
FULL = 'The disk is almost full. Your progress is kept: free some space, then resume.'


class Download:
    """One model download: an MLX model, or one variant of a GGUF model (info from pick()). Pause keeps the files and the partial file;
    resume continues with an HTTP Range request, only for the revision and files it began with, and re-checks every byte against the
    published SHA-256. A GGUF model is read by the doctor before it is installed. States go to `emit`."""

    def __init__(self, info, emit, token=None, patient=False, dear=None):   # patient: a lost connection is waited for, however long it takes. dear() says why the next one should not be used
        self.info, self.emit, self.token, self.patient, self.dear, self.marks = info, emit, token, patient, dear, []
        self.key = _key(info['repo'], info['commit'], info.get('variant'))
        self.stage = STAGING / self.key
        self.final = ROOT / self.key
        self.stop = threading.Event(); self.reason = self.over = None   # over: how it ended, told by run()
        self.done = self.base = 0; self.total = info['size']   # base: what was already here when it began
        self.answer = None   # what is being received now

    def pause(self, reason='paused'):
        if self.reason != 'canceled': self.reason = reason   # Cancel is final
        self.stop.set(); self._hang_up()

    def _hang_up(self):
        """Ends a read that waits for bytes: on a line that has gone silent it would take a minute."""
        try: socket.socket.shutdown(self.answer.fp.raw._sock, socket.SHUT_RDWR)   # not the shutdown of an SSL socket: after that, a read would give the bytes as they came, still encrypted
        except (AttributeError, OSError, TypeError): pass   # nothing is being received, or it has just ended

    def _ask(self, url, headers):
        """_get() for a file, or None as soon as Pause or Cancel is pressed: an answer that comes after that is closed unread."""
        got, left = [], []; shut = lambda: [r.close() for r in got if not isinstance(r, BaseException)]
        def ask():
            try: got.append(_get(url, self.token, timeout=60, headers=headers))
            except BaseException as e: got.append(e)
            if left: shut()
        t = threading.Thread(target=ask, daemon=True); t.start(); t.join(0.2)
        while t.is_alive():
            if self.stop.is_set(): left.append(1); shut(); return None   # whichever comes last closes it
            t.join(0.2)
        if isinstance(got[0], BaseException): raise got[0]
        return got[0]

    def run(self):
        self._work()
        if self.over: self.emit(self.over)   # last, when the folder is tidy and the lock is free: somebody may begin again in that moment

    def _work(self):
        try:
            ROOT.mkdir(mode=0o700, exist_ok=True)
            self.stage.mkdir(parents=True, exist_ok=True)
            lockf = open(ROOT / '.lock', 'a')
        except OSError as e:
            # The registry may itself be unwritable. Always release the UI slot.
            return self.emit(dict(key=self.key, state='FAILED', done=self.done, total=self.total,
                                  message='Could not prepare the model folder: %s.' % (e.strerror or e)))
        try:
            fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            lockf.close()
            return self.emit(dict(key=self.key, state='BUSY', message='Another download is running. Wait for it to finish.'))
        try:
            if not COMMIT.match(self.info.get('commit') or ''): raise HubError('No exact revision for this model.')
            want = [[f['name'], f['size'], f['sha256'] or f['blob']] for f in self.info['download']]; had = registry().get(self.key)
            was = had.get('want') or want if isinstance(had, dict) else want
            if was != want and [w for w in was if w in want or not str(w[0]).endswith('.safetensors') or loads(w[0], self.info.get('kind') == 'vision')] != want: raise HubError(CHANGED)   # an earlier version also asked for weights that are never loaded
            free = shutil.disk_usage(ROOT).free
            have = sum((self.stage / f['name']).stat().st_size for f in self.info['download'] if (self.stage / f['name']).exists())
            space = download_space(self.total, free, have)
            if space['shortfall']: raise HubError('Not enough free disk space: %.1f GB needed, with %d GB in reserve, and %.1f GB are free.' % (space['required'] / 1e9, KEEP / 1e9, max(0, min(free // 1e8 / 10, round(space['required'] / 1e9, 1) - .1))))   # disk sizes as macOS writes them; what is free never reads as enough
            update(self.key, repo=self.info['repo'], commit=self.info['commit'], state='DOWNLOADING', size=self.total, license=self.info.get('license'),
                   runtime='llama' if self.info.get('variant') else 'bundled', kind=self.info.get('kind', 'text'), variant=self.info.get('variant'), label=self.info.get('label'), want=want,
                   source=self.info.get('source'), path=str(self.final), ends=self.reason == 'canceled' or None)
            self.done = self.base = have
            for f in self.info['download']:
                if self.stop.is_set(): break
                self._file(f)
            if self.stop.is_set():
                return self._end('PAUSED' if self.reason == 'paused' else 'CANCELED', 'Paused. Files already received are kept.' if self.reason == 'paused' else 'Canceled.')
            self.emit(dict(key=self.key, state='VERIFYING', done=self.total, total=self.total))
            for f in self.info['download']: self._verify(f)
            if self.stop.is_set():
                return self._end('PAUSED' if self.reason == 'paused' else 'CANCELED', 'Paused. Files already received are kept.' if self.reason == 'paused' else 'Canceled.')
            known = {f['name'] for f in self.info['download']}
            for p in [p for p in self.stage.rglob('*') if (p.is_symlink() or not p.is_dir()) and str(p.relative_to(self.stage)) not in known]: p.unlink()   # only files that were checked are installed
            more = self._gguf() if self.info.get('variant') else {}
            if self.final.exists(): shutil.rmtree(self.final)    # same exact revision only; other models are untouched
            os.replace(self.stage, self.final)                    # atomic promotion
            update(self.key, state='INSTALLED', path=str(self.final), installed=time.time(), error=None,
                   want=None, **{**dict(files=[dict(name=f['name'], size=f['size'], sha256=f['sha256']) for f in self.info['download']]), **more})
            self._end('INSTALLED', 'Downloaded and verified.')
        except HubError as e:
            self._end('FAILED', str(e))
        except OSError as e:
            self._end('FAILED', FULL if e.errno in (errno.ENOSPC, errno.EDQUOT) else 'Could not write the model files: %s.' % (e.strerror or e))
        except Exception as e:   # whatever it is: without an end no other download could begin
            traceback.print_exception(e); self._end('FAILED', 'The download ended with an error that was not expected (%s). Try again.' % type(e).__name__)
        finally:
            try:
                if self.stop.is_set() and self.reason == 'canceled': shutil.rmtree(self.stage, ignore_errors=True)
            finally:
                fcntl.flock(lockf, fcntl.LOCK_UN); lockf.close()

    def _end(self, state, message):
        if state == 'CANCELED': shutil.rmtree(self.stage, ignore_errors=True)   # first: on a full disk the list below finds room only then
        if state in ('FAILED', 'PAUSED', 'CANCELED'):
            try:
                update(self.key, state=state, error=message if state == 'FAILED' else None)
            except OSError as e:
                state = 'FAILED'
                message = 'Could not save download status: %s.' % (e.strerror or e)
        self.over = dict(key=self.key, state=state, message=message, done=self.done, total=self.total)

    def _gguf(self):
        """What the doctor reads in the verified files, for the record. A model it refuses is not installed; a picture part that does not fit is left out."""
        report = doctor()['inspect'](self.stage, dict(lm=[], vlm=[], gguf=True))   # whether it fits this Mac was decided before the download
        if report['verdict'] == 'blocked': raise HubError('The files are as published, but this model cannot be used: ' + next(f['text'] for f in report['findings'] if f['level'] == 'blocker'))
        r = _gguf_record(self.stage, report); left = [f for f in self.info['download'] if f['name'] not in {x['name'] for x in r['files']}]
        for f in left: (self.stage / f['name']).unlink()
        self.info['download'] = [f for f in self.info['download'] if f not in left]
        sums = {f['name']: f['sha256'] for f in self.info['download']}
        return dict(r, files=[dict(x, sha256=sums[x['name']]) for x in r['files']], unpaired=r['unpaired'] or (None if r['mmproj'] else self.info.get('pictureWhy')))

    def _begins(self, r, start, size):
        """Whether the answer is the file of this revision, from the byte asked for. Returns where to write from."""
        if start and r.status == 206:
            m = re.fullmatch(r'bytes (\d+)-\d+/(\d+|\*)', r.headers.get('Content-Range') or '')
            if m and m[2] not in ('*', str(size)): raise HubError(CHANGED)
            if not m or int(m[1]) != start: raise HubError('Hugging Face sent another part of the file than the one asked for. Your progress is kept; try again later.', retry=True)
            return start
        whole = r.headers.get('Content-Length')
        if whole and whole.isdigit() and int(whole) != size: raise HubError(CHANGED)
        return 0

    def _costs(self):
        """Whether this Mac went over to a phone, say, after an interruption. That is for the owner to decide, so the download stops there and keeps what it has."""
        if not (self.dear and self.dear()): return False
        self.pause(); return True

    def _file(self, f):
        target = self.stage / f['name']; target.parent.mkdir(parents=True, exist_ok=True)
        if f['size'] is None: raise HubError('Hugging Face did not publish the size of %s, so it cannot be checked.' % f['name'])
        if target.exists() and target.stat().st_size == f['size']: return
        if target.exists() and target.stat().st_size > f['size']: self.done -= target.stat().st_size; target.unlink()
        url = '%s/%s/resolve/%s/%s' % (HUB, self.info['repo'], self.info['commit'], urllib.parse.quote(f.get('at') or f['name']))
        attempt = -1
        while True:
            attempt += 1; had = self.done; lost = True; asked = 0   # lost: or the sentence why. asked: seconds that Hugging Face wants to be left alone
            if self.stop.is_set(): return
            start = target.stat().st_size if target.exists() else 0
            try:
                r = self._ask(url, {'Range': 'bytes=%d-' % start} if start else None)
                if r is None: return
                with r:
                    self.answer = r   # before the question in the loop: pause() either finds it or is found there
                    if attempt and self._costs(): return   # it came between the question below and this request
                    begin = self._begins(r, start, f['size'])
                    if begin != start: self.done -= start; start = begin   # server ignored the range: start this file again
                    with open(target, 'r+b' if start else 'wb') as out:
                        out.seek(start); out.truncate()
                        while not self.stop.is_set():
                            try: chunk = r.read1(1 << 20)   # what has arrived: on a slow line a full megabyte takes long, with nothing shown and no Pause
                            except OSError as e: raise ConnectionError(e) from e   # the network failed, not the disk
                            if not chunk: break
                            if out.tell() + len(chunk) > f['size']: raise HubError(CHANGED)   # more than this file has
                            out.write(chunk); self.done += len(chunk); self._progress()
                # A connection can close early without any error. Only a stop or the whole file ends this file;
                # anything less is an interruption like the ones below and continues from the bytes received.
                if self.stop.is_set() or target.stat().st_size >= f['size']: return
                if attempt >= 5 and not self.patient and self.done <= had: raise HubError('The connection kept dropping. Your progress is kept; try again later.')
            except HubError as e:
                if e.grounded:   # the owner turned flight mode on. It goes on when they say so, not by itself
                    update(self.key, held=True); self.pause(); return
                if e.there: lost = str(e)   # busy or broken is an answer: there is a connection
                if self.stop.is_set(): return
                if e.status == 416: raise HubError(CHANGED)   # it has no such part: a shorter file
                asked = min(e.wait or 0, 3600); over = attempt >= 5 and self.done <= had or asked > 60
                if e.retry and e.status == 429 and over and not self.patient: raise _limited(e)
                if not e.retry or over and not self.patient: raise
                if e.status == 429 and asked: lost = 'Hugging Face is limiting requests. The download goes on in %.0f seconds.' % asked
            except (TimeoutError, ConnectionError, ssl.SSLError, urllib.error.URLError, http.client.HTTPException):
                if self.stop.is_set(): return
                if attempt >= 5 and not self.patient and self.done <= had: raise HubError('The connection kept dropping. Your progress is kept; try again later.')
            finally: self.answer = None
            if self.done > had: attempt = 0   # it came further: the tries are counted anew, and the waiting starts small again
            if self.stop.is_set(): return
            if self._costs(): return
            self.emit(dict(key=self.key, state='DOWNLOADING', note='Connection interrupted, retrying…' if lost is True else lost, lost=lost, done=self.done, total=self.total)); self.marks.clear()
            if self.stop.wait(max(asked, min(60, 2 ** min(attempt, 6))) + random.random()): return   # pause or cancel ends the wait at once
            if self._costs(): return   # until now there was perhaps no connection at all, and nothing to ask macOS about

    def _progress(self):
        if time.time() - getattr(self, '_shown', 0.0) < 0.4: return
        if shutil.disk_usage(ROOT).free < 2**30: raise HubError(FULL)   # leaves macOS some room, and the chats and typed text that are saved on the same disk
        # Speed and time left are measured over the last half minute. Nothing is said about them before there is enough to measure.
        now = self._shown = time.time()
        if self.marks and (now - self.marks[-1][0] > 10 or self.done < self.marks[-1][1]): self.marks.clear()   # the Mac slept, or a file began again
        self.marks = [m for m in self.marks if now - m[0] < 30] + [(now, self.done)]; took = now - self.marks[0][0]
        speed = (self.done - self.marks[0][1]) / took if took >= 5 else 0
        self.emit(dict(key=self.key, state='DOWNLOADING', done=self.done, total=self.total, speed=speed or None,
                       eta=(self.total - self.done) / speed if speed > 0 else None))

    def _verify(self, f):
        p = self.stage / f['name']
        if not (f['sha256'] or f['blob']): raise HubError('Hugging Face did not publish a checksum for %s, so it cannot be checked.' % f['name'])
        if not p.exists() or f['size'] is None or p.stat().st_size != f['size']:
            raise HubError('%s is incomplete.' % f['name'])
        want = f.get('pin') or f['sha256'] or f['blob']; h = hashlib.sha256() if len(want) == 64 else hashlib.sha1(b'blob %d\0' % p.stat().st_size)
        with open(p, 'rb') as r:
            for chunk in iter(lambda: r.read(1 << 22), b''):
                if self.stop.is_set(): return   # pause or cancel: nothing is installed, and a later run checks again
                h.update(chunk)
        if h.hexdigest() != want:
            p.unlink(missing_ok=True)
            if f.get('pin'): raise HubError('%s is not the file that DENBOX AI was tested with. It was removed and is not used.' % f['name'])
            raise HubError('%s does not match the checksum Hugging Face publishes. It was removed; try again.' % f['name'])
        if f['name'].endswith('.safetensors'): _check_safetensors(p)
        if f['name'].endswith('.json'):
            try: json.loads(p.read_text())
            except (ValueError, RecursionError): raise HubError('%s is not valid JSON.' % f['name'])


def _check_safetensors(p):
    """Header sanity: an 8-byte length, a JSON header and tensor offsets inside the file."""
    size = p.stat().st_size
    with open(p, 'rb') as r:
        n = int.from_bytes(r.read(8), 'little')
        if n <= 0 or n > min(size - 8, 100 * 2**20): raise HubError('%s is not a valid safetensors file.' % p.name)
        try: header = json.loads(r.read(n))
        except (ValueError, RecursionError): raise HubError('%s has a damaged header.' % p.name)
    at = [v.get('data_offsets') if isinstance(v, dict) else None for k, v in header.items() if k != '__metadata__'] if isinstance(header, dict) else [None]
    if any(not isinstance(a, list) or len(a) != 2 or any(type(x) is not int for x in a) or not 0 <= a[0] <= a[1] for a in at): raise HubError('%s has a damaged header.' % p.name)
    end = max((a[1] for a in at), default=0)
    if 8 + n + end != size: raise HubError('%s is truncated or padded.' % p.name)


def remove(key):
    """Deletes one downloaded model after the owner confirmed. Chats are not touched. The owner's oMLX model is never removed here.
    Returns whether the model in use was removed. Nothing is forgotten unless its files are really gone."""
    if key.startswith('local:'): raise HubError('Your installed checkpoint is managed outside DENBOX AI and is not deleted here.')
    reg = registry(); e = reg.get(key)
    if not isinstance(e, dict): raise HubError('Unknown model.')
    a = active(); in_use = a.get('key') if a else None
    if e.get('imported'):   # your own folder: DENBOX only forgets it and never deletes it
        with _reg_lock:
            reg = registry(); reg.pop(key, None); _save(reg)
        if in_use == key: _write_active(dict(runtime='none', key=None))
        return in_use == key
    if e.get('state') in ('DOWNLOADING', 'VERIFYING'): raise HubError('This model is still downloading. Cancel the download first.')
    path = _folder(e)
    # only ever the folder this key owns: models/<key>. A row that names anything else is not acted on.
    if not KEY.match(key) or not path or path.resolve() != (ROOT.resolve() / key): raise HubError('Refused: that folder is not in the DENBOX models folder.')
    same = [k for k, v in reg.items() if k != key and _folder(v) and _folder(v).resolve() == path.resolve()]   # the same folder listed again
    for target in (path, STAGING / key):
        if target.is_symlink(): target.unlink()
        else: shutil.rmtree(target, ignore_errors=True)
        if target.exists() or target.is_symlink(): raise HubError('Could not delete the model files. Nothing was removed from the list; check the folder and try again.')
    was_active = in_use == key or in_use in same
    with _reg_lock:
        reg = registry()
        for k in [key] + same: reg.pop(k, None)
        _save(reg)
    if was_active: _write_active(dict(runtime='none', key=None))   # no silent switch to another model
    return was_active


def cleanup_partials():
    """Removes staging folders that no registry entry is paused on. Returns how many bytes were freed."""
    freed = 0; reg = registry()
    for d in STAGING.glob('*') if STAGING.exists() else []:
        row = reg.get(d.name)
        if (row.get('state') if isinstance(row, dict) else None) not in ('PAUSED', 'DOWNLOADING', 'VERIFYING'):
            if d.is_symlink() or not d.is_dir(): d.unlink(missing_ok=True); continue
            freed += sum(f.lstat().st_size for f in d.rglob('*') if f.is_file() and not f.is_symlink()); shutil.rmtree(d, ignore_errors=True)
    return freed


_HERE = pathlib.Path(__file__).resolve().parent   # the app's code folder (the data folder holds links to it)
_doctor_cache = {}


def doctor():
    """The compatibility doctor (doctor.py), loaded the first time a folder is checked."""
    if not _doctor_cache: _doctor_cache.update(__import__('runpy').run_path(str(_HERE / 'doctor.py')))
    return _doctor_cache


_llama_cache = {}


def llama():
    """The GGUF engine's own rules (llamacpp.py), loaded the first time a model of that kind is looked at."""
    if not _llama_cache: _llama_cache.update(__import__('runpy').run_path(str(_HERE / 'llamacpp.py')))
    return _llama_cache


class DoctorBlocked(HubError):
    """An import the compatibility doctor refused; carries its full report for the page."""
    def __init__(self, text, report): super().__init__(text); self.report = report


def _gguf_record(folder, report):
    """What the engine must know about a GGUF model the doctor passed: its files, context, memory for a token, picture part."""
    f = report['facts']; n = f['gguf']; first = f['file']
    eye = f.get('projector'); parts = [folder / x for x in doctor()['_parts'](first)] + ([folder / eye['file']] if eye else [])   # with its picture part, if that fits
    # memory of one token of context: a key and a value for every layer, 16-bit numbers. None if the file does not say.
    kv = 4 * n['layers'] * n['kv_heads'] * n['head_size'] if n.get('layers') and n.get('kv_heads') and n.get('head_size') else None
    return dict(file=first, runtime='llama', kind='text',
           size=sum(p.stat().st_size for p in parts), files=[dict(name=p.name, size=p.stat().st_size, sha256=None) for p in parts], context=n.get('context'), kv=kv, mmproj=eye['file'] if eye else None, spare=None, unpaired=None if eye else report['capabilities'].get('pictures', {}).get('why'))


def _import_gguf(at, report):
    """Links a GGUF file, or all parts of a split one, that the doctor passed. at: the folder or the file that was chosen."""
    folder = at if at.is_dir() else at.parent; r = _gguf_record(folder, report); first = r['file']
    key = 'import:' + hashlib.sha256(str(folder / first).encode()).hexdigest()[:12]
    update(key, repo='local/' + re.sub(r'[^A-Za-z0-9._-]', '-', re.sub(r'(-00001-of-\d{5})?\.gguf$', '', first, flags=re.I))[:90], commit=None, path=str(folder), **r, state='INSTALLED', imported=True)
    return key


def unpair(key, why):
    """The picture test was not passed: the model goes on for text, and the reason is kept. A GGUF model runs without its picture part
    from now on. An MLX model is one piece: it is loaded as before, but is given no pictures (blind)."""
    e = registry()[key]
    if e['runtime'] != 'llama': return update(key, kind='text', blind=True, unpaired='Pictures are switched off for this model. ' + why)
    keep = [f for f in e['files'] if f['name'] != e['mmproj']]
    update(key, kind='text', mmproj=None, spare=next((f for f in e['files'] if f not in keep), None), files=keep, size=sum(f['size'] for f in keep), unpaired='The picture part %s is not used. %s' % (e['mmproj'], why))


def pair(key):
    """Before a test that somebody asked for: the picture part that an earlier test left out (unpair) is tried once more, if it is still there."""
    e = registry().get(key); f = e.get('spare') if isinstance(e, dict) else None
    if isinstance(f, dict) and not e.get('mmproj') and _folder(e) and (_folder(e) / str(f.get('name'))).is_file(): update(key, mmproj=f['name'], files=e['files'] + [f], size=e['size'] + f['size'], spare=None, unpaired=None)


def _still(folder, before, report):
    """The last look before a folder is added: its files are still the ones that were checked."""
    if doctor()['mark'](folder) != before: report['findings'].insert(0, doctor()['changed']()); report['verdict'] = 'blocked'; raise DoctorBlocked(report['findings'][0]['text'], report)


def import_folder(folder, supported, ceiling=None):
    """Uses a model folder (or one .gguf file) already on this Mac without copying or downloading it again (it is linked). ceiling: as in room()."""
    folder = pathlib.Path(folder); folder = folder.parent.resolve() / folder.name if folder.suffix.lower() == '.gguf' and folder.is_file() else folder.resolve()   # a link in a download cache points to a file without a name
    # The compatibility doctor reads the whole folder first (bounded, nothing run) and reports every problem at once.
    D = doctor(); before = D['mark'](folder); report = D['inspect'](folder, supported, memory_gb(), shutil.disk_usage('.').free, room(ceiling) / 2**30)
    if report['verdict'] == 'blocked':
        raise DoctorBlocked(next(f['text'] for f in report['findings'] if f['level'] == 'blocker'), report)
    if report['facts']['format'] == 'GGUF': return _still(folder, before, report) or _import_gguf(folder, report)
    cfg = json.loads((folder / 'config.json').read_text())
    tcfg = {}
    if (folder / 'tokenizer_config.json').is_file():
        try: tcfg = json.loads((folder / 'tokenizer_config.json').read_text())
        except (ValueError, RecursionError): pass
    files = [dict(name=str(p.relative_to(folder)), size=p.stat().st_size, sha256=None, blob=None) for p in folder.rglob('*') if p.is_file() and not any(n.startswith('.') for n in p.relative_to(folder).parts)]   # as the doctor: macOS puts a hidden ._ file beside each one on some disks
    info = dict(repo='local/' + re.sub(r'[^A-Za-z0-9._-]', '-', folder.name)[:90], files=files, model_type=cfg.get('model_type'),
                custom_code=bool(cfg.get('auto_map')) or bool(isinstance(tcfg, dict) and tcfg.get('auto_map')), gated=False,
                size=sum(f['size'] for f in files if f['name'].endswith('.safetensors')))
    for f in files:
        if f['name'].endswith('.safetensors'): _check_safetensors(folder / f['name'])
    info = trim(info, cfg); status, reasons, kind = compatibility(info, supported, cfg, ceiling)
    if status != 'supported': raise HubError(' '.join(reasons))
    _still(folder, before, report); key = 'import:' + hashlib.sha256(str(folder).encode()).hexdigest()[:12]
    update(key, repo=info['repo'], commit=None, path=str(folder), runtime='bundled', kind=kind, size=info['size'], state='INSTALLED', imported=True)
    return key
