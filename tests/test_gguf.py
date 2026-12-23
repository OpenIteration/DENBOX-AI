"""The GGUF engine: its pinned release, and (from here on, in this file) the worker around it, on made-up files and a stand-in
server. Offline; no model is loaded."""
import hashlib, json, pathlib, re, runpy, sys, tempfile

here = pathlib.Path.cwd()
P = pathlib.Path

# The pin: one asset with an exact size and checksum, the same in the script and in the documentation, and its licence text.
pin = (here / 'package/llama.command').read_text(); docs = (here / 'docs/DEPENDENCIES.md').read_text()
get = lambda name: re.search(r'\b%s=([\w.]+)' % name, pin)[1]
tag, sha = get('TAG'), get('WANT')
assert re.fullmatch(r'b\d+', tag) and re.fullmatch(r'[0-9a-f]{64}', sha) and 'github.com/ggml-org/llama.cpp/releases/download/$TAG' in pin
assert sha in docs and tag in docs and format(int(get('SIZE')), ',') in docs
assert 'package/llama.command "$R"' in (here / 'package/runtime.command').read_text() and 'llama/llama-server' in (here / 'package/build.command').read_text()
assert (here / 'vendor/llama.license').read_text().startswith('MIT License') and 'llama.license' in (here / 'THIRD_PARTY_NOTICES.md').read_text()
with tempfile.TemporaryDirectory() as t:
    B = runpy.run_path('package/sbom.py'); B['llama'].__globals__['sys'] = type('S', (), dict(prefix=t))
    assert B['llama']() == []   # a runtime without the engine lists nothing
    (P(t) / 'llama').mkdir(); (P(t) / 'llama/VERSION').write_text('llama.cpp 1.2.0 (%s), x.tar.gz, SHA-256 %s\n' % (tag, sha))
    c, = B['llama'](); assert c['version'] == '1.2.0 (%s)' % tag and c['hashes'][0]['content'] == sha and c['externalReferences'][0]['url'].endswith('/%s/x.tar.gz' % tag)
print('ok   the engine is pinned by tag, size and checksum, and listed with its licence')
print('PASS gguf')
