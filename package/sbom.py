"""Writes a software bill of materials (CycloneDX 1.5 JSON) for the app: Python itself, its packages, the GGUF engine, the libraries inside each of them, and the parts of the page.
Run with the bundled interpreter:  build/runtime/bin/python3 -I package/sbom.py [output.json]
The packages, versions and SHA-256 are those of package/*.lock, and it refuses a runtime that differs from them. The licences and everything inside a
package come from licences/ (package/licences.py checks that list against the files). No network."""
import importlib.metadata as md, json, pathlib, platform, re, runpy, sys


HERE = pathlib.Path(__file__).resolve().parent
LOCK, LICENCES = (runpy.run_path(str(HERE / f)) for f in ('lock.py', 'licences.py'))


def packages(inside={}, known={}):
    """Python itself, the packages of the lists with the SHA-256 of the file each one was installed from, and pip, which came with Python."""
    script = (HERE / 'runtime.command').read_text(); tag, py, sha = (re.search(p, script)[1] for p in (r'\bTAG=(\S+);', r'\bPY=(\S+)', r'\bWANT=([0-9a-f]{64})\b')); url = 'https://github.com/astral-sh/python-build-standalone/releases/download/%s/cpython-%s+%s-aarch64-apple-darwin-install_only.tar.gz' % (tag, py, tag)
    out = [{'type': 'application', 'name': 'CPython (python-build-standalone %s)' % tag, 'version': py, 'bom-ref': 'cpython', 'licenses': [dict(license=dict(name='PSF-2.0'))], 'hashes': [dict(alg='SHA-256', content=sha)], 'externalReferences': [dict(type='distribution', url=url)]}]
    here = {LOCK['plain'](d.metadata['Name']): d for d in md.distributions()}; rows = {n: (p['version'], p['licence'], p) for n, p in LOCK['lists']()[0].items()}
    rows.update({n: (here[n].version, LOCK['licence'](here[n].metadata) or 'not declared', None) for n in LOCK['BROUGHT'] if n in here})
    for name, (version, lic, p) in sorted(rows.items()):
        lic = known.get(name, {}).get('licence') or lic; c = dict(type='library', name=name, version=version, purl='pkg:pypi/%s@%s' % (name, version)); c['bom-ref'] = c['purl']; c['licenses'] = [] if lic == 'not declared' else [dict(license=dict(name=lic))]
        c['properties'] = ([dict(name='denbox:file', value=p['file'])] if p else [dict(name='denbox:source', value='inside the Python archive')]) + ([] if c['licenses'] else [dict(name='denbox:licence', value='not declared in package metadata; check by hand')])
        if p: c['hashes'] = [dict(alg='SHA-256', content=p['sha256'])]
        home = here[name].metadata.get('Home-page') or next((u.split(',', 1)[1].strip() for u in here[name].metadata.get_all('Project-URL') or [] if ',' in u), None) if name in here else None
        if home: c['externalReferences'] = [dict(type='website', url=home)]
        if inside.get(name): c['components'] = inside[name]
        out.append(c)
    return out


def llama():
    """The GGUF engine beside the Python packages, as package/llama.command recorded it. Nothing if this runtime has none."""
    try: name, sha = (pathlib.Path(sys.prefix) / 'llama/VERSION').read_text().strip().split(', made with ')[0].split(', SHA-256 ')
    except (OSError, ValueError): return []
    version, number = re.fullmatch(r'llama\.cpp (.+\)), own build of llama\.cpp-([0-9.]+)\.tar\.gz', name).groups(); number, tag = version.rstrip(')').split(' (')
    ref = 'pkg:github/ggml-org/llama.cpp@v' + number
    return [{'type': 'application', 'name': 'llama.cpp', 'version': '%s (%s)' % (number, tag), 'purl': ref, 'bom-ref': ref, 'licenses': [dict(license=dict(id='MIT'))],
             'hashes': [dict(alg='SHA-256', content=sha)],   # of the source it was built from
             'externalReferences': [dict(type='source-distribution', url='https://codeload.github.com/ggml-org/llama.cpp/tar.gz/refs/tags/v' + number)],
             'properties': [dict(name='denbox:build', value='built by package/llama.command without web page and TLS')]}]


def components():
    inside, apart = LICENCES['components'](); python, *rest = packages(inside, LICENCES['load']()[0]['packages']); engine = llama()
    for c, ref in ((python, 'python'), *((e, 'llama') for e in engine)): c['components'] = [a for a in apart if a['bom-ref'].startswith('denbox:%s/' % ref)]
    return [python, *rest, *engine] + [a for a in apart if a['bom-ref'].split('/')[0] not in ('denbox:python', 'denbox:llama')]


def build():
    comps = components()
    return dict(bomFormat='CycloneDX', specVersion='1.5', version=1,
                metadata=dict(component=dict(type='application', name='DENBOX AI bundled runtime and page', version=platform.python_version()),
                              properties=[dict(name='denbox:python', value=sys.version.split()[0]), dict(name='denbox:machine', value=platform.machine())]),
                components=comps)


if __name__ == '__main__':
    wrong = LOCK['differences'](LOCK['lists']()[0])
    if wrong: raise SystemExit('No list written, because this runtime is not what package/runtime.lock says:\n' + '\n'.join(wrong))
    bom = build()
    target = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'dist/DENBOX-AI-runtime.cdx.json')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(bom, indent=1, sort_keys=True) + '\n')
    missing = [c['name'] for c in bom['components'] if not c['licenses']]
    print('%d components, %d more inside them, written to %s; licence not declared: %s' % (len(bom['components']), sum(len(c.get('components', [])) for c in bom['components']), target, ', '.join(missing) or 'none'))
