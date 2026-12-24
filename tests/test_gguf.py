"""The GGUF engine: its pinned release, and the worker around it, on made-up files and a stand-in
server. Offline; no model is loaded."""
import contextlib, http.client, json, os, pathlib, re, runpy, shutil, signal, struct, subprocess, sys, tempfile, time

here = pathlib.Path.cwd()
P = pathlib.Path

# The pin: the source and the build tool with an exact size and checksum, the same in the script and in the documentation, and the licence text.
pin = (here / 'package/llama.command').read_text(); docs = (here / 'docs/DEPENDENCIES.md').read_text()
get = lambda name: re.search(r'\b%s=([\w.]+)' % name, pin)[1]
tag, sha, commit, number = get('TAG'), get('WANT'), get('COMMIT'), re.search(r'^VERSION=([\d.]+);', pin, re.M)[1]
assert re.fullmatch(r'b\d+', tag) and re.fullmatch(r'[0-9a-f]{64}', sha) and re.fullmatch('[0-9a-f]{40}', commit) and re.fullmatch('[0-9a-f]{40}', get('TREE')) and 'URL="https://codeload.github.com/ggml-org/llama.cpp/tar.gz/refs/tags/v$VERSION"' in pin and pin.index('engine.py tree') < pin.index('tar -xzf')
assert all(x in docs for x in (sha, tag, commit, get('TREE'), get('CMAKE_WANT'), format(int(get('SIZE')), ','), format(int(get('CMAKE_SIZE')), ',')))
assert all('-D%s=OFF' % o in pin for o in ('LLAMA_BUILD_UI', 'LLAMA_USE_PREBUILT_UI', 'LLAMA_OPENSSL', 'LLAMA_BUILD_BORINGSSL', 'LLAMA_BUILD_LIBRESSL', 'LLAMA_SUBPROCESS', 'LLAMA_BUILD_IS_DEV', 'GGML_NATIVE')) and '(deny network*)' in pin   # no web page, no TLS, runs on every Apple silicon Mac, fetches nothing
assert 'package/llama.command "$R"' in (here / 'package/runtime.command').read_text() and 'llama/llama-server' in (here / 'package/build.command').read_text()
assert (here / 'vendor/llama.license').read_text().startswith('MIT License') and 'llama.license' in (here / 'THIRD_PARTY_NOTICES.md').read_text()
with tempfile.TemporaryDirectory() as t:
    B = runpy.run_path('package/sbom.py'); B['llama'].__globals__['sys'] = type('S', (), dict(prefix=t))
    assert B['llama']() == []   # a runtime without the engine lists nothing
    (P(t) / 'llama').mkdir(); (P(t) / 'llama/VERSION').write_text('llama.cpp 1.2.0 (%s), own build of llama.cpp-%s.tar.gz, SHA-256 %s, made with Apple clang version 17.0.0 (clang-1700.0.13.5), macOS SDK 15.5\n' % (tag, number, sha))
    c, = B['llama'](); assert c['version'] == '1.2.0 (%s)' % tag and c['hashes'][0]['content'] == sha and c['externalReferences'][0]['url'].endswith('/tar.gz/refs/tags/v' + number)
print('ok   the engine is pinned by commit, size and checksum, and listed with its licence')
# What package/engine.py says about a source and a build of our own: the same tree as git, and no foreign part without a text.
E = runpy.run_path('package/engine.py'); index = json.loads((here / 'licences/index.json').read_text())
with tempfile.TemporaryDirectory() as t:
    src, out = P(t) / 'llama.cpp-1.2.0', P(t) / 'out'; git = lambda *a: subprocess.run(['/usr/bin/git', '-c', 'core.autocrlf=false', *a], cwd=src, env=dict(PATH='/usr/bin:/bin', HOME=t), capture_output=True, text=True, check=True).stdout.strip()
    made = {'src/llama.cpp': '// plain\n', 'src/llama.h': 'int a;\r\n', 'src.txt': 'x', 'src-b/run.sh': '#!/bin/sh\n', '.gitignore': '*.o\n', 'kept.o': 'ignored, but in the commit', 'vendor/cpp-httplib/httplib.cpp': '//  Copyright (c) 2026 Yuji Hirose. All rights reserved.\n//  MIT License\n',
            'ggml/src/ggml-metal/kernels/rope.metal': '// MIT licensed. Copyright (c) 2023 Jeffrey Quesnelle and Bowen Peng.\n', 'vendor/unused/x.h': '// Copyright 2020 Nobody\n', 'common/base64.hpp': 'This is free and unencumbered software released into the public domain.\n', 'src/own.h': '// Copyright (c) 2023-2026 The ggml authors\n// based on an idea in https://example.org/x\n', 'src/llama-chat.cpp': '// Taken from the research: https://github.com/ggml-org/llama.cpp/issues/5527\n',
            'src/llama-vocab.cpp': '// adapted from https://github.com/cmp-nct/ggllm.cpp [MIT License]\n', 'src/llama-sampler.cpp': '// Ported from Koboldcpp, original PR: https://github.com/LostRuins/koboldcpp/pull/982 (Original author: pi6am)\n// The code below is adapted from the public domain implementation by the same author here:\n',
            'ggml/src/ggml-cpu/vec.h': '/* Below function was borrowed from the GitHub repository:\n// adapted from arm limited optimized routine\n'}
    for name, text in made.items(): (src / name).parent.mkdir(parents=True, exist_ok=True); (src / name).write_bytes(text.encode())
    (src / 'src-b/run.sh').chmod(0o755); git('init', '-q'); git('add', '-f', '.'); want = git('write-tree'); shutil.rmtree(src / '.git')
    subprocess.run(['/usr/bin/tar', '-czf', 'a.tar.gz', src.name], cwd=t, env=dict(PATH='/usr/bin:/bin', COPYFILE_DISABLE='1'), check=True); assert E['tree'](P(t) / 'a.tar.gz') == want
    (src / 'src/llama.h').write_text('int a;\n'); subprocess.run(['/usr/bin/tar', '-czf', 'b.tar.gz', src.name], cwd=t, env=dict(PATH='/usr/bin:/bin', COPYFILE_DISABLE='1'), check=True); assert E['tree'](P(t) / 'b.tar.gz') != want, 'one line end is another tree'
    note = out / 'src/CMakeFiles/llama.dir/llama.cpp.o.d'; note.parent.mkdir(parents=True)
    def built(*names): note.write_text('CMakeFiles/llama.dir/llama.cpp.o: \\\n ' + ' \\\n  '.join(str(src / n) for n in names) + ' /usr/include/stdio.h\n'); return E['parts'](src, out, index)
    lines, gaps = built('src/llama.cpp', 'src/own.h', 'src/llama-chat.cpp', 'src/llama-vocab.cpp', 'src/llama-sampler.cpp', 'ggml/src/ggml-cpu/vec.h', 'vendor/cpp-httplib/httplib.cpp', 'common/base64.hpp'); text = '\n'.join(lines); assert not gaps, gaps
    assert 'PART llama/cpp-httplib: 1 files, in llama;' in text and 'PART llama/yarn: 1 files, in metal text;' in text and 'PART llama/miniaudio: NOT compiled in' in text and 'LOOK src/own.h:2' in text and 'SETTLED src/llama-chat.cpp:1' in text, text
    assert all('PART llama/%s: 1 files' % p in text for p in ('ggllm', 'koboldcpp-dry', 'z-algorithm', 'openvino', 'arm-optimized-routines')), text
    (src / 'src/llama-chat.cpp').write_text('// copied from https://example.org/other\n'); _, gaps = built('src/llama-chat.cpp'); assert gaps == ['src/llama-chat.cpp:1: // copied from https://example.org/other'], gaps   # settled is the line, not the file
    (src / 'src/sly.h').write_text('int b;\n/* Copyright (c) 2019 Somebody Else */\n'); _, gaps = built('src/llama.cpp', 'src/sly.h', 'vendor/unused/x.h'); assert len(gaps) == 3 and any('src/sly.h:2: /* Copyright (c) 2019 Somebody Else */' in g for g in gaps) and any(g.startswith('vendor/unused/x.h: a foreign file') for g in gaps), gaps
    less = json.loads(json.dumps(index)); less['parts']['llama/base64.hpp']['texts'] = []; index, kept = less, index; assert built('common/base64.hpp')[1] == ['part llama/base64.hpp: no licence text']; index = kept
    assert all(set(e) & {'sources', 'says'} for k, e in index['parts'].items() if k.split('/')[0] == 'llama'), 'each part of the engine says which files or lines it is about'
print('ok   the source is known by its git tree, and a foreign part without a licence text stops the build')
# Only the engine that package/llama.command builds now goes into the app: not the program that llama.cpp publishes, not another release, and no file that an older engine left behind.
with tempfile.TemporaryDirectory() as t:
    d = P(t) / 'llama'; d.mkdir(); says = 'llama.cpp %s (%s), own build of llama.cpp-%s.tar.gz, SHA-256 %s, made with Apple clang version 17.0.0 (clang-1700.0.13.5), macOS SDK 15.5\n' % (number, tag, number, sha); (d / 'VERSION').write_text(says)
    made = ['llama-server', 'libllama-server-impl.dylib', *('lib%s.1.dylib' % n for n in ('llama-common', 'mtmd', 'llama', 'ggml', 'ggml-base', 'ggml-cpu', 'ggml-blas', 'ggml-metal')), 'LICENSE']
    for n in made: (d / n).touch()
    assert E['own'](d) == []; (d / 'libggml-rpc.1.dylib').touch(); assert E['own'](d) == ['not made by package/llama.command: libggml-rpc.1.dylib']; r = subprocess.run([sys.executable, '-I', 'package/engine.py', 'own', str(d)], capture_output=True, text=True); assert r.returncode == 1 and 'libggml-rpc.1.dylib' in r.stdout + r.stderr, r
    (d / 'libggml-rpc.1.dylib').unlink(); assert subprocess.run([sys.executable, '-I', 'package/engine.py', 'own', str(d)]).returncode == 0
    for other in ('llama.cpp %s (%s), llama-%s-bin-macos-arm64.tar.gz, SHA-256 %s\n' % (number, tag, tag, 'a' * 64), says.replace(sha, 'b' * 64), says.replace(tag, 'b1'), ''): (d / 'VERSION').write_text(other); assert len(E['own'](d)) == 1 and 'own build' in E['own'](d)[0], (other, E['own'](d))
    (d / 'VERSION').write_text(says); (d / 'libmtmd.1.dylib').unlink(); assert E['own'](d) == ['missing: libmtmd.1.dylib']; assert E['own'](P(t) / 'none')
build = (here / 'package/build.command').read_text(); call = 'package/engine.py own '
assert '-DGGML_RPC=OFF' in pin and pin.index('rm -rf "$D"; mkdir -p "$D"') < pin.index('cp -L') < pin.index(call + '"$D"') and build.index(call + '"$RT/llama"') < build.index('ditto "$RT"')   # an empty folder first; checked when it is made, and before it is packed
print('ok   only the engine built here from the pinned source goes into the app')
# The finished engine, where there is one: nothing of llama.cpp's web page and no TLS. Every one of these is found in the program that llama.cpp publishes.
real = here / 'build/runtime/llama'
if (real / 'llama-server').exists():
    inside = b''.join(f.read_bytes() for f in sorted(real.iterdir())); hit = [w for w in (b'_app/immutable', b'LlamaSans', b'LlamaMono', b'BoringSSL', b'SSL_CTX') if w in inside]; assert not hit, hit
    print('ok   the engine in build/runtime holds nothing of a web page and no TLS')
else: print('note no engine in build/runtime, so it was not read')


# ---- a stand-in for llama-server: same options, log line, key, streaming and errors; what it does depends on the last message
FAKE = r"""
import http.server, json, os, pathlib, signal, sys, time
a = sys.argv; model = a[a.index('--model') + 1]
pathlib.Path('seen.json').write_text(json.dumps(dict(argv=a, env=dict(os.environ), pid=os.getpid())))
if 'stubborn' in model: signal.signal(signal.SIGTERM, signal.SIG_IGN)
if 'huge' in model or 'eye-huge' in ' '.join(a): print('ggml_metal_buffer_init: error: failed to allocate buffer, size = 99999.00 MiB', file=sys.stderr); sys.exit(1)
if 'taken' in model: os.kill(os.getpid(), 9)   # as macOS does when memory runs out
if 'strange' in ' '.join(a): print('E srv load_model: mismatch between text model (n_embd = 64) and mmproj (n_embd = 65)', file=sys.stderr); sys.exit(1)
if 'broken' in model: print("E srv load_model: error loading model: unknown model architecture: 'x' in %s" % model, file=sys.stderr); sys.exit(1)
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *x): pass
    def say(self, code, v): b = json.dumps(v).encode(); self.send_response(code); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        if self.headers.get('Authorization') != 'Bearer ' + os.environ['LLAMA_API_KEY']: return self.say(401, dict(error=dict(message='Invalid API Key', type='authentication_error')))
        v = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path == '/apply-template': return self.say(200, dict(prompt=''.join('<%s>%s' % (m['role'], m['content']) for m in v['messages'])))   # how the real one counts: written out with the template, then cut into tokens
        if self.path == '/tokenize': return self.say(200, dict(tokens=[0] * (len(v['content']) // 4)))
        ask = v['messages'][-1]['content']; pathlib.Path('asked.json').write_text(json.dumps(v))
        if isinstance(ask, list):   # pictures come as data in the message, in front of its text; this stand-in looks at the middle of each
            import base64, io; from PIL import Image
            if '--mmproj' not in a: return self.say(500, dict(error=dict(message='image input is not supported', type='server_error')))
            assert ask[-1]['type'] == 'text' and all(x['image_url']['url'].startswith('data:image/png;base64,') for x in ask[:-1])
            def look(im):
                r, g, b = im.getpixel((im.width // 2, im.height // 2)); hue = 'Red' if r > 200 and g < 50 else 'Blue' if b > 200 else 'Green' if g > 100 and r < 50 else 'Yellow' if g > 200 else 'Black' if r + g + b == 0 else 'Purple'
                if im.width != 448: return hue
                at = lambda y: im.getpixel((95, y)) != (255, 255, 255); return hue + (' square' if at(95) else ' triangle' if at(355) else ' circle')
            seen = [look(Image.open(io.BytesIO(base64.b64decode(x['image_url']['url'].split(',')[1]))).convert('RGB')) for x in ask[:-1]]
            ask = ask[-1]['text']; words = ['Swirls and noise'] if 'noise' in a[a.index('--mmproj') + 1] else [' and '.join(seen)]
        elif v.get('tools') and 'dies-tools' in model: os._exit(9)
        elif v.get('tools'):   # as the real one: a call comes apart from the text, its arguments as a string
            if 'broken call' in ask: m = dict(content='', tool_calls=[dict(function=dict(name='x', arguments='{"a'))])
            elif v['messages'][-1]['role'] == 'tool': m = dict(content='It is on ' + ask + '.')
            elif any(w in ask for w in ('no form', 'no memory', 'crash')): m = {}
            else: m = dict(content=None, tool_calls=[dict(function=dict(name=next(t['function']['name'] for t in v['tools'] if 'shelf' in t['function']['description']), arguments=json.dumps(dict(number=ask.split('number ')[1].split('?')[0]))))])
            wrong = 'The model produced output that does not match the expected peg-native format' if 'no form' in ask else 'Compute error.' if 'no memory' in ask else None; wrong = wrong and dict(error=dict(code=500, message=wrong, type='server_error'))
            if not v.get('stream'): return self.say(500, wrong) if wrong else self.say(200, dict(choices=[dict(message=m)]))
            self.send_response(200); self.end_headers(); put = lambda d, end=None: (self.wfile.write(b'data: ' + json.dumps(dict(choices=[dict(delta=d, finish_reason=end)])).encode() + b'\n\n'), self.wfile.flush())
            put(dict(role='assistant', content=None))
            if 'crash' in ask: os._exit(9)
            if wrong: self.wfile.write(b'data: ' + json.dumps(wrong).encode() + b'\n\n'); return
            for w in m.get('content') or '': put(dict(content=w))
            for n, c in enumerate(m.get('tool_calls') or []):
                put(dict(tool_calls=[dict(index=n, id='x', type='function', function=dict(name=c['function']['name'], arguments=''))]))
                for w in c['function']['arguments']: put(dict(tool_calls=[dict(index=n, function=dict(arguments=w))]))
            put({}, 'tool_calls' if m.get('tool_calls') else 'stop'); self.wfile.write(b'data: [DONE]\n\n'); return
        else: words = [ask.split(': ')[1]] if 'exactly these words' in ask else ['Hel', 'lo ', 'there.']
        if 'dies-text' in model or 'dies-pictures' in model and isinstance(v['messages'][-1]['content'], list): os._exit(9)
        if 'too long' in ask: return self.say(400, dict(error=dict(message='exceeds', type='exceed_context_size_error')))
        if 'odd' in ask: return self.say(500, dict(error=dict(message='template failed', type='server_error')))
        self.send_response(200); self.end_headers(); n = 0
        def step(end=None, **d):
            nonlocal n; n += bool(d)
            self.wfile.write(b'data: ' + json.dumps(dict(choices=[dict(delta=d, finish_reason=end)], timings=dict(predicted_n=n * 2, predicted_per_second=50.0, prompt_n=7, cache_n=3))).encode() + b'\n\n'); self.wfile.flush()
        if v['chat_template_kwargs']['enable_thinking'] or 'always reasons' in ask: step(reasoning_content='Let me '); step(reasoning_content='see.')
        if 'only reasons' in ask: step(reasoning_content='hmm'); step('length'); return
        for w in words: step(content=w)
        if 'crash' in ask: os._exit(9)
        if 'no memory' in ask: self.wfile.write(b'data: ' + json.dumps(dict(error=dict(code=500, message='Compute error.', type='server_error'))).encode() + b'\n\n'); return   # as the real one when the graphics chip has no memory left
        if 'just ends' in ask: return
        while 'forever' in ask: step(content='.'); time.sleep(.02)
        step('length' if 'cut' in ask else 'stop'); self.wfile.write(b'data: [DONE]\n\n')
http.server.socket.getfqdn = str   # no name lookup when it starts: GitHub's Macs take 35 s for it
s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
if a[a.index('--log-verbosity') + 1] == '4': print('0.00.1 I load_tensors: offloaded 29/29 layers to GPU', file=sys.stderr)
print('I srv  llama_server: listening on http://127.0.0.1:%d' % s.server_port, file=sys.stderr, flush=True)
print('x' * 200000, file=sys.stderr, flush=True)   # more log than a pipe holds
s.serve_forever()
"""
# The worker starts as in the app; only the sandbox rules are opened, because the stand-in is a script. The rules are tested below.
OPEN = "import sys, runpy; sys.path.insert(0, '.'); import llamacpp; llamacpp.profile = lambda *a: '(version 1)(allow default)'\n"
doctor_test = (here / 'tests/test_doctor.py').read_text(); D = {}
exec(doctor_test[doctor_test.index('def gguf('):doctor_test.index('with tempfile.TemporaryDirectory() as t:')], dict(struct=struct), D); gguf = D['gguf']
NUMBERS = {'llama.block_count': 2, 'llama.embedding_length': 64, 'llama.attention.head_count': 8, 'llama.attention.head_count_kv': 4, 'llama.context_length': 8192}


def gone(pid, seconds=3):
    """Whether a process ends in time (one that ended and was not collected yet counts as ended)."""
    end = time.time() + seconds
    while time.time() < end:
        s = subprocess.run(['/bin/ps', '-o', 'stat=', '-p', str(pid)], capture_output=True, text=True).stdout.strip()
        if not s or s.startswith('Z'): return True
        time.sleep(.02)
    return False


def wait(test, seconds=60, seen=lambda: ''):   # long, because GitHub's Macs are slow
    end = time.time() + seconds
    while not test():
        assert time.time() < end, 'waited too long: %s' % (seen(),)
        time.sleep(.02)


t = tempfile.mkdtemp(prefix='gguf-'); data = P(t).resolve() / 'data'; home = P(t).resolve() / 'home'; data.mkdir(); home.mkdir(); started = []
try:
    os.chdir(data); os.environ['HOME'] = str(home)
    for f in here.glob('*.py'): (data / f.name).symlink_to(f)
    (data / 'q4run').symlink_to(here / 'q4run')
    (data / 'denbox-runtime/llama').mkdir(parents=True); (data / 'denbox-runtime/bin').mkdir(); (data / 'denbox-runtime/bin/python3').symlink_to(sys.executable)
    (data / 'bin').mkdir(); (data / 'bin/sysctl').write_text('#!/bin/sh\necho 1\n'); (data / 'bin/sysctl').chmod(0o755); os.environ['PATH'] = str(data / 'bin') + ':/usr/bin:/bin:/usr/sbin:/sbin'   # worker4.py asks whether memory is short: here never, whatever this Mac says
    (data / 'fake.py').write_text(FAKE); server = data / 'denbox-runtime/llama/llama-server'
    server.write_text('#!/bin/sh\nexec "%s" -I "%s" "$@"\n' % (sys.executable, data / 'fake.py')); server.chmod(0o755)
    (data / 'mlx').mkdir(); (data / 'mlx/__init__.py').write_text(''); (data / 'mlx/core.py').write_text('class random:\n seed = staticmethod(lambda n: None)\ndef clear_cache(): pass\n')
    sys.path.insert(0, str(data)); import llamacpp, models as hub
    llamacpp.profile = lambda *a: '(version 1)(allow default)'
    mine = home / 'My models'; mine.mkdir(); gguf(mine / 'tiny-Q4_K_M.gguf', more=NUMBERS); (mine / 'tax return.pdf').write_text('private')

    # ---- import, from the same place as an MLX folder: a file, a folder, a split model, a link in a download cache
    SUP = dict(lm=[], vlm=[], gguf=True)
    key = hub.import_folder(mine / 'tiny-Q4_K_M.gguf', SUP); e = hub.registry()[key]
    assert (e['runtime'], e['file'], e['path'], e['context'], e['kv'], e['repo']) == ('llama', 'tiny-Q4_K_M.gguf', str(mine), 8192, 4 * 2 * 4 * 8, 'local/tiny-Q4_K_M') and e['size'] == (mine / e['file']).stat().st_size, e
    assert hub.import_folder(mine, SUP) == key and len(hub.registry()) == 1   # its folder is the same model
    split = home / 'split'; split.mkdir()
    for i in (1, 2): gguf(split / ('big-%05d-of-00002.gguf' % i), names=['p%d' % i], more={'split.no': i - 1, 'split.count': 2, 'split.tensors.count': 2, **(NUMBERS if i == 1 else {})}, drop=[] if i == 1 else ['general.architecture', 'tokenizer.ggml.model'])
    two = hub.import_folder(split / 'big-00002-of-00002.gguf', SUP); v = hub.registry()[two]
    assert v['file'] == 'big-00001-of-00002.gguf' and len(v['files']) == 2 and v['repo'] == 'local/big' and [p.name for p in llamacpp.files(v)] == [f['name'] for f in v['files']] and hub.import_folder(split, SUP) == two
    blobs = home / 'blobs'; blobs.mkdir(); shutil.copy(mine / e['file'], blobs / 'abc123'); (home / 'snap').mkdir(); (home / 'snap/linked.gguf').symlink_to('../blobs/abc123')
    third = hub.import_folder(home / 'snap/linked.gguf', SUP); assert hub.registry()[third]['file'] == 'linked.gguf'
    before = len(hub.registry())
    for sup, at in ((dict(SUP, gguf=False), mine), (SUP, home / 'blobs')):
        try: hub.import_folder(at, sup); raise SystemExit('imported')
        except hub.DoctorBlocked as x: assert x.report['verdict'] == 'blocked'
    assert len(hub.registry()) == before
    print('ok   a GGUF file, a folder and all parts of a split model are linked from the same place; without the engine it is refused')

    # ---- the choice reaches the workers, and nothing private-by-engine opens up
    hub.update(key, state='READY'); hub.set_active(key); B = runpy.run_path('backends.py'); entry = B['chosen']()
    assert entry == hub._record(key, hub.registry()[key]) and entry['file'] == e['file'] and hub.active()['runtime'] == 'llama' and not hub.trouble()
    for bad in (dict(entry, file=None), dict(entry, file='../x.gguf'), dict(entry, path='')):
        os.environ['HARBOR_MODEL'] = json.dumps(bad)
        try: B['chosen'](); raise SystemExit('accepted')
        except ValueError as x: assert str(x) == B['DAMAGED']
    del os.environ['HARBOR_MODEL']
    hub.update(key, runtime='gone'); hub.repair(key); assert hub.registry()[key]['runtime'] == 'llama'
    H = runpy.run_path('health.py'); label, root, listed, kind = H['model_root'](); assert [n for n, *_ in listed] == [e['file']] and H['model_quick']()['status'] == 'OK'   # other files in that folder are not listed
    # Unloading, limits: the context is what is set, never more than the model's own, and less when memory is short
    real = llamacpp.window; w = llamacpp.window = lambda e, total=48 * 2**30: real(e, total)   # a Mac with 48 GB, whatever this one has
    big = dict(entry, context=131072, kv=100_000, size=4 * 2**30)
    assert w(entry) == 8192 and w(dict(entry, context=None)) == 32768 and w(big, 64 * 2**30) == 32768 and 4096 <= w(big, 8 * 2**30) < 15000
    for name, value, want in (('HARBOR_CONTEXT', '4096', 4096), ('HARBOR_BENCH_LIMIT', '2048', 2048), ('HARBOR_CONTEXT', 'x', 8192), ('HARBOR_CONTEXT', '999999', 8192)):
        os.environ[name] = value; assert w(entry) == want, (name, value, w(entry)); del os.environ[name]
    need = lambda e: B['need'](e)[1]; pages = os.sysconf; mac = lambda gb: setattr(os, 'sysconf', lambda n: gb * 2**30 // pages('SC_PAGE_SIZE') if n == 'SC_PHYS_PAGES' else pages(n)); large = dict(entry, size=8 * 2**30, kv=2**17, context=32768)
    try: mac(48); assert 1.5 < need(entry) < 1.6 and round(need(large), 1) == 14.7; mac(16); assert 1.5 < need(entry) < 1.6 and need(large) < 14   # a smaller Mac reserves less for the conversation
    finally: os.sysconf = pages
    print('ok   the record reaches every worker, damaged ones load nothing, and the context follows the setting, the model and the memory')

    llamacpp.window = real

    # ---- answers
    ask = lambda text: [dict(role='system', content='Be brief.'), dict(role='user', content=text)]
    m = llamacpp.Model(entry); seen = json.loads(P('seen.json').read_text()); argv = seen['argv']
    assert argv[argv.index('--host') + 1] == '127.0.0.1' and argv[argv.index('--port') + 1] == '0' and {'--no-ui', '--no-slots', '--offline'} <= set(argv) and argv[argv.index('--ctx-size') + 1] == '8192'
    assert len(m.key) >= 40 and m.key not in ' '.join(argv) and seen['env']['LLAMA_API_KEY'] == m.key and not {k for k in seen['env'] if k.startswith('HARBOR')}
    r = list(m.stream(ask('PRIVATE-WORDS'), 300)); assert ''.join(x.text for x in r) == 'Hello there.' and (r[-1].count, r[-1].generation_tps, r[-1].prompt_tokens, r[-1].cut) == (6, 50.0, 10, False)
    assert [x.count for x in r] == sorted(x.count for x in r); v = json.loads(P('asked.json').read_text()); assert v['max_tokens'] == 300 and v['temperature'] == 0 and v['messages'][-1]['content'] == 'PRIVATE-WORDS'
    assert 'PRIVATE-WORDS' not in subprocess.run(['/bin/ps', '-axo', 'command'], capture_output=True, text=True).stdout
    assert ''.join(x.text for x in m.stream(ask('x'), 300, 0.9, True)) == 'Let me see.</think>Hello there.' and json.loads(P('asked.json').read_text())['temperature'] == 0.9
    assert ''.join(x.text for x in m.stream(ask('always reasons'), 300)) == 'Hello there.' and list(m.stream(ask('cut'), 300))[-1].cut
    c = http.client.HTTPConnection('127.0.0.1', m.port); c.request('POST', '/v1/chat/completions', b'{}', {'Authorization': 'Bearer wrong'}); assert c.getresponse().status == 401; c.close()

    # For measuring (bench.py): nothing of the question before is kept, and the engine says how much of the model is on the graphics chip
    assert 'cache_prompt' not in v and m.layers is None and argv[argv.index('--log-verbosity') + 1] == '3'
    k = llamacpp.Model(entry, measure=True); r = list(k.stream(ask('x'), 300)); a2 = json.loads(P('seen.json').read_text())['argv']; assert json.loads(P('asked.json').read_text())['cache_prompt'] is False and k.layers == [29, 29] and r[-1].cached == 3 and a2[a2.index('--log-verbosity') + 1] == '4' and [x for i, x in enumerate(a2) if a2[i - 1] != '--log-verbosity' and a2[i - 1] != '--model'] == [x for i, x in enumerate(argv) if argv[i - 1] != '--log-verbosity' and argv[i - 1] != '--model']; k.close()
    thinks = [x.thought for x in m.stream(ask('always reasons'), 300)]; assert thinks[:2] == [True, True] and not any(thinks[2:])

    def says(words, text, limit=3072, **kw):
        try: list(m.stream(ask(text), limit, **kw)); raise SystemExit('no error for ' + text)
        except ValueError as x: assert words in str(x) and len(str(x)) < 200, x; return getattr(x, 'broke', 0)
    assert not says('too long for the model', 'too long') and not says('template failed', 'odd') and not says('whole answer for its reasoning', 'only reasons')
    for how in ('no memory', 'just ends'): assert says('stopped in the middle of the answer. This Mac may be short of memory', how), how   # the engine itself could not go on: that is told apart, and says what helps
    assert says('stopped in the middle', 'crash') and gone(seen['pid']) and says('short of memory', 'x'); m.close(); assert m.guard.returncode == 0
    m = llamacpp.Model(entry); assert m.key != seen['env']['LLAMA_API_KEY']; pid = m.pid
    half = m.stream(ask('forever'), 300); next(half); half.close()   # not read to the end
    m.close(); m.close(); assert gone(pid) and gone(m.guard.pid)
    print('ok   streaming, reasoning, numbers, cut-off, a key for each start, plain errors, and unloading; no word of the chat on a command line')

    # ---- what does not start says why, and leaves nothing behind
    def refused(words, entry):
        try: llamacpp.Model(entry); raise SystemExit('started')
        except ValueError as x: assert words in str(x) and str(home) not in str(x), x; return getattr(x, 'broke', 0)
    gguf(mine / 'broken.gguf'); assert not refused('does not support this kind of model', dict(entry, file='broken.gguf', size=None)) and gone(json.loads(P('seen.json').read_text())['pid'])
    for name in ('huge.gguf', 'taken.gguf'): gguf(mine / name); assert refused('not enough free memory for this model', dict(entry, file=name, size=None)), name   # it says nothing about the model
    refused('changed since they were checked', dict(entry, size=1)); refused('not where they were', dict(entry, file='moved.gguf'))
    server.rename('away'); refused('missing the built-in llama.cpp engine', entry); P('away').rename(server)
    print('ok   a model that cannot start, changed files and a missing engine are explained without private paths')

    # ---- a picture part: linked with its model, counted, tried, and only then used
    from PIL import Image
    def pair(name, eye='mmproj.gguf', **more):
        d = home / name; d.mkdir(); gguf(d / 'see.gguf', arch='qwen3vl', more={k.replace('llama.', 'qwen3vl.'): v for k, v in NUMBERS.items()}); gguf(d / eye, arch='clip', more={'general.type': 'mmproj', 'clip.has_vision_encoder': True, 'clip.projector_type': 'qwen3vl_merger', 'clip.vision.projection_dim': 64, **more}, drop=['tokenizer.ggml.model', 'tokenizer.chat_template'])
        k = hub.import_folder(d, SUP); return k, hub.registry()[k], d
    k, v, d = pair('sees'); one, two = (d / 'see.gguf').stat().st_size, (d / 'mmproj.gguf').stat().st_size
    assert v['mmproj'] == 'mmproj.gguf' and v['kind'] == 'text' and v['size'] == one + two and [f['name'] for f in v['files']] == ['see.gguf', 'mmproj.gguf'] and not v['unpaired']   # not a picture model before its test
    rec = hub._record(k, v); assert round(need(rec) - need(dict(rec, mmproj=None)), 2) == 1.0 and next(x for x in hub.fits()[k]['parts'] if x['name'] == 'picture')['high'] == llamacpp.PICTURE
    for bad in ('../x.gguf', 7):
        os.environ['HARBOR_MODEL'] = json.dumps(dict(rec, mmproj=bad))
        try: B['chosen'](); raise SystemExit('accepted')
        except ValueError as x: assert str(x) == B['DAMAGED']
    del os.environ['HARBOR_MODEL']
    m = llamacpp.Model(rec); argv = json.loads(P('seen.json').read_text())['argv']; assert m.sees and argv[argv.index('--mmproj') + 1] == str(d / 'mmproj.gguf') and '--media-path' not in argv
    pics = [Image.new('RGB', (30, 20), c) for c in ('red', 'blue')]; assert ''.join(x.text for x in m.stream(ask('What is there?'), 300, images=pics)) == 'Red and Blue'
    got = json.loads(P('asked.json').read_text())['messages']; assert got[0] == dict(role='system', content='Be brief.') and [x['type'] for x in got[1]['content']] == ['image_url', 'image_url', 'text'] and got[1]['content'][2]['text'] == 'What is there?'
    assert ''.join(x.text for x in m.stream(ask('x'), 300)) == 'Hello there.' and json.loads(P('asked.json').read_text())['messages'][-1]['content'] == 'x'; m.close()   # without a picture: as before
    C = runpy.run_path('modelcheck.py'); C['probe'].__globals__['runpy'] = type('R', (), dict(run_path=staticmethod(lambda p: vars(llamacpp))))   # the opened sandbox rules, as above
    run = runpy.run_path; C['probe'].__globals__['runpy'].run_path = staticmethod(lambda p: vars(llamacpp) if p.endswith('llamacpp.py') else run(p)); plain = hub._record(key, hub.registry()[key])
    for r, kind in ((rec, 'vision'), (plain, 'text')):
        for what in ('text', 'tools', 'picture'): v = C['probe'](what, r['path'], r); assert v['kind'] == kind and v['ok'] is (what != 'picture' or kind == 'vision') and v['peak_gb'] >= 0, (what, v)
    assert C['probe']('picture', plain['path'], plain)['why'] == 'The model reads text only.'
    m = llamacpp.Model(plain); got = m.call(ask('On which shelf is box number 12345? x'), [dict(type='function', function=dict(name='find', description='the shelf'))], 99); assert got == ('', [('find', dict(number='12345'))])
    m.call([dict(role='user', content='x'), dict(role='assistant', content='', tool_calls=[dict(id='a', type='function', function=dict(name='find', arguments=dict(number='1')))]), dict(role='tool', tool_call_id='a', content='y')], [dict(function=dict(name='find', description='shelf'))], 99)
    assert json.loads(P('asked.json').read_text())['messages'][1]['tool_calls'][0]['function']['arguments'] == '{"number": "1"}'   # as text, which is what the server reads
    came = []; got = m.call(ask('On which shelf is box number 12345? x'), [dict(type='function', function=dict(name='find', description='the shelf'))], 99, alive=lambda: came.append(1)); assert got == ('', [('find', dict(number='12345'))]) and len(came) > 15, len(came)   # who waits is told of every piece
    for what, kind, words in (('broken call', 'Unreadable', 'cannot be read'), ('no form', 'Unreadable', 'cannot be read'), ('no memory', 'Broke', 'short of memory'), ('crash', 'Broke', 'stopped in the middle')):   # a call that nobody can read is asked for again by who called; anything else is not
        try: m.call(ask(what), [dict(function=dict(name='find', description='shelf'))], 99); raise SystemExit('accepted')
        except llamacpp.EngineError as x: assert type(x).__name__ == kind and words in str(x), (what, type(x).__name__, x)
    m.close()
    def tests(what, e):   # as the app starts them: (lines with a result, the last line, how it ended)
        r = subprocess.run([sys.executable, '-c', OPEN + "import modelcheck, probes; R = runpy.run_path; runpy.run_path = lambda p, *a, **k: vars(llamacpp) if p.endswith('llamacpp.py') else R(p, *a, **k); sys.argv = ['modelcheck.py', 'probe', %r, '', %r]; R('modelcheck.py', run_name='__main__')" % (what, json.dumps(e))], capture_output=True, text=True, timeout=60); out = [json.loads(l) for l in r.stdout.splitlines()]; return [v for v in out if 'what' in v], out[-1], r.returncode
    got, end, code = tests('text,picture', rec); assert [v['ok'] for v in got] == [True, True] and code == 0, (got, end)
    for name, what, n in (('dies-text.gguf', 'text,picture', 0), ('dies-pictures.gguf', 'text,picture', 1), ('dies-tools.gguf', 'tools,controls', 0)):
        shutil.copy(d / 'see.gguf', d / name); got, end, code = tests(what, dict(rec, file=name)); assert len(got) == n and all(v['ok'] for v in got) and end['broke'] == 1 and end['error'].startswith('The GGUF engine stopped in the middle') and code == 1, (name, got, end, code)
    shutil.copy(d / 'mmproj.gguf', d / 'eye-huge.gguf'); got, end, code = tests('text,picture', dict(rec, mmproj='eye-huge.gguf')); assert got == [end] and end['broke'] == 1 and 'not enough free memory' in end['unpaired'], (got, end)
    for name, eye, why in (('noisy', 'mmproj-noise.gguf', 'did not recognise plain test pictures'), ('odd', 'mmproj-strange.gguf', 'does not belong to this model')):   # right on paper, wrong in truth
        k2, v2, d2 = pair(name, eye); r = C['probe']('picture', '', hub._record(k2, v2)); assert not r['ok'] and why in (r.get('unpaired') or r['why']), r
        hub.unpair(k2, r.get('unpaired') or r['why']); v2 = hub.registry()[k2]; assert v2['mmproj'] is None and v2['kind'] == 'text' and v2['size'] == one and eye in v2['unpaired'] and why in v2['unpaired']
        r = C['probe']('text', '', hub._record(k2, v2)); assert r['ok'] and r['kind'] == 'text' and hub.import_folder(d2, SUP) == k2 and hub.registry()[k2]['mmproj'] == eye and not hub.registry()[k2]['unpaired']   # added again: tried again
    k3, v3, _ = pair('other', **{'clip.vision.projection_dim': 65}); assert v3['mmproj'] is None and v3['size'] == one and 'another size' in v3['unpaired'] and hub.registry()[key]['unpaired'] is None   # refused by the doctor
    before = hub.TESTED['identity'](k, rec, True, 'picture'); assert before['probe'] == 'picture-2' and before['config']['kind'] == 'vision' and before['revision'] != hub.TESTED['identity'](k + 'x', dict(rec, mmproj=None), True)['revision']
    print('ok   a picture part is linked, counted and tried with pictures; one that fails is left out with the reason, and text goes on')

    # ---- the real worker, started as the app starts it: a group of its own, reached through one leader
    (data / 'go.py').write_text(OPEN + 'sys.path.append(%r)\n' % str(P(__import__('PIL').__file__).parents[1]) + "sys.argv = ['worker4.py']; runpy.run_path('worker4.py', run_name='__main__')")
    (data / 'lead.py').write_text("import subprocess, sys\nwith subprocess.Popen(['./q4run', 'go.py'], stdin=-1, stdout=-1, text=True) as p:\n p.stdin.write(sys.stdin.readline()); p.stdin.close()\n print(p.pid, flush=True)\n for l in p.stdout: print(l.strip(), flush=True)\n")

    def answer(text, **env):
        P('seen.json').unlink(missing_ok=True)
        p = subprocess.Popen([sys.executable, '-I', 'lead.py'], stdin=-1, stdout=-1, stderr=subprocess.DEVNULL, text=True, start_new_session=True, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', **env}); started.append(p)
        p.stdin.write(json.dumps([5, text, []]) + '\n'); p.stdin.close(); return p, int(p.stdout.readline())
    p, _ = answer('Hello?'); lines = [json.loads(l) for l in p.stdout]; p.wait(10); last = lines[-1]
    assert last['answer'] == 'Hello there.' and last['stats']['tokens'] == 6 and last['stats']['speed'] == 50.0 and last['stats']['read'] == 10 and last['stats']['cut'] is False and [l for l in lines if 'stream' in l], lines
    assert gone(json.loads(P('seen.json').read_text())['pid'])
    p, _ = answer('this one is cut', HARBOR_DEPTH='Deep'); last = [json.loads(l) for l in p.stdout][-1]; assert last['answer'] == 'Hello there.' and last['stats']['cut'] is True and json.loads(P('asked.json').read_text())['chat_template_kwargs'] == dict(enable_thinking=True)
    (data / 'red.png').write_bytes(b''); Image.new('RGB', (1500, 900), 'red').save(data / 'red.png')
    p, _ = answer('Which colour?', HARBOR_MODEL=json.dumps(dict(rec, kind='vision')), HARBOR_IMAGES='["red.png"]'); last = [json.loads(l) for l in p.stdout][-1]; assert last['answer'] == 'Red', last
    p, _ = answer('Which colour?', HARBOR_IMAGES='["red.png"]'); assert 'reads text only' in [json.loads(l) for l in p.stdout][-1]['answer']
    for text, broke in (('crash now', 1), ('no memory now', 1), ('too long now', None), ('odd now', None)):   # the app counts only what is the engine's own fault
        p, _ = answer(text); last = [json.loads(l) for l in p.stdout][-1]; p.wait(10); assert last.get('broke') == broke and last['answer'].startswith('Could not finish: The GGUF engine stopped in the middle' if broke else 'Could not finish: '), (text, last)
    print('ok   the worker streams, counts and ends as with an MLX model')

    # ---- nothing outlives the answer: Stop (also when the server ignores it), and a crash of any part
    gguf(mine / 'stubborn.gguf', more=NUMBERS); hard = json.dumps(dict(entry, file='stubborn.gguf', size=(mine / 'stubborn.gguf').stat().st_size))
    group = lambda g: [int(x.split()[0]) for x in subprocess.run(['/bin/ps', '-axo', 'pid=,pgid=,stat='], capture_output=True, text=True).stdout.splitlines() if x.split()[1] == str(g) and not x.split()[2].startswith('Z')]
    for how in ('stop', 'stubborn stop', 'worker killed', 'leader killed', 'guard killed'):
        P('asked.json').unlink(missing_ok=True); p, worker = answer('forever', HARBOR_MODEL=hard)
        wait(lambda: P('asked.json').exists() and len(group(p.pid)) == 4, seen=lambda: (how, P('asked.json').exists(), subprocess.run(['/bin/ps', '-axo', 'pid,ppid,pgid,stat,command'], capture_output=True, text=True).stdout[-3000:] if not P('asked.json').exists() else group(p.pid))); pid = json.loads(P('seen.json').read_text())['pid']; other = set(group(p.pid)) - {p.pid, worker, pid}
        began = time.time()
        if how == 'stop': os.killpg(p.pid, signal.SIGTERM); p.wait(2)
        elif how == 'stubborn stop': os.kill(other.pop(), signal.SIGTERM)
        elif how == 'worker killed': os.kill(worker, signal.SIGKILL)
        elif how == 'leader killed': os.kill(p.pid, signal.SIGKILL)
        else: os.kill(other.pop(), signal.SIGKILL)
        assert gone(pid), how; wait(lambda: not group(p.pid), 5); p.stdout.close(); p.wait(5)
    print('ok   Stop, and kill -9 of the worker, of what started it or of the guard, leave no process')

    # ---- the sandbox itself, with ordinary programs in the place of the server
    M = runpy.run_path(str(here / 'llamacpp.py')); model = mine / e['file']; M['profile'].__globals__['shaders'] = lambda: data / 'shaders'; (data / 'shaders').mkdir()
    def boxed(*command): return subprocess.run(['/usr/bin/sandbox-exec', '-p', M['profile'](P(command[0]), [model]), *map(str, command)], capture_output=True, text=True, timeout=20)
    assert boxed('/bin/cat', '/etc/hosts').returncode == 0 and boxed('/usr/bin/wc', '-c', model).returncode == 0
    denied = lambda r: r.returncode != 0 and 'not permitted' in r.stderr
    assert denied(boxed('/bin/cat', mine / 'tax return.pdf')) and denied(boxed('/bin/ls', home)) and denied(boxed('/usr/bin/touch', data / 'new')) and not (data / 'new').exists()
    assert boxed('/usr/bin/touch', data / 'shaders/x').returncode == 0 and denied(boxed('/usr/bin/env', '/bin/echo', 'x'))
    # The network, tried by Python in the place of the server, and once without the sandbox, so that a refusal means something. The Python of
    # python.org and of GitHub's Macs starts a second program, which the sandbox forbids; so the one that really runs is asked for, not sys.executable.
    import ctypes, socket
    b = ctypes.create_string_buffer(4096); assert ctypes.CDLL('/usr/lib/libproc.dylib').proc_pidpath(os.getpid(), b, 4096) > 0; real = P(os.fsdecode(b.value)).resolve()
    tcp, udp = socket.create_server(('127.0.0.1', 0)), socket.socket(type=socket.SOCK_DGRAM); udp.bind(('127.0.0.1', 0)); tcp.settimeout(.2); udp.settimeout(.2)
    dial = "import socket\ns = socket.socket(%s); s.settimeout(3)\ntry: s.%s; print('open')\nexcept OSError as e: print(type(e).__name__)"
    tries = {'another Mac': ('', "connect(('192.0.2.1', 443))"), 'a program on this Mac': ('', "connect(('127.0.0.1', %d))" % tcp.getsockname()[1]), 'the same without a connection': ('type=socket.SOCK_DGRAM', "sendto(b'x', ('127.0.0.1', %d))" % udp.getsockname()[1]),
             'looking up names': ('socket.AF_UNIX', "connect('/var/run/mDNSResponder')"), 'listening on this Mac': ('', "bind(('127.0.0.1', 0))")}
    def net(name, *box):
        r = subprocess.run([*box, str(real), '-I', '-c', dial % tries[name]], capture_output=True, text=True, timeout=20); return r.stdout.strip() or 'did not run: exit %d, %s' % (r.returncode, r.stderr.strip()[-300:])
    def came():   # whether anything arrived here
        n = 0
        with contextlib.suppress(TimeoutError): tcp.accept()[0].close(); n += 1
        with contextlib.suppress(TimeoutError): udp.recv(9); n += 1
        return n
    rules = M['profile'](real, [model]) + '\n(allow file-read-data (subpath %s))' % json.dumps(str(P(sys.base_prefix).resolve())); inside = {n: net(n, '/usr/bin/sandbox-exec', '-p', rules) for n in tries}; arrived = came()
    print('     from inside the sandbox:', inside, '%d arrived' % arrived); outside = {n: net(n) for n in tries if n != 'another Mac'}; reached = came(); tcp.close(); udp.close()
    assert inside == {n: 'open' if n == 'listening on this Mac' else 'PermissionError' for n in tries} and arrived == 0, (inside, arrived, str(real))
    assert set(outside.values()) == {'open'} and reached == 2, ('without the sandbox', outside, reached, str(real))
    print('ok   the sandbox: only the model is read, nothing is written, no other program, no connection out')
finally:
    for p in started:
        with contextlib.suppress(OSError): os.killpg(p.pid, signal.SIGKILL)
    os.chdir(here); shutil.rmtree(t, ignore_errors=True)
print('PASS gguf: pinned engine, import, answers, Stop, crashes and sandbox')
