"""Writes a software bill of materials (CycloneDX 1.5 JSON) for the bundled runtime.
Run with the bundled interpreter:  build/runtime/bin/python3 -I package/sbom.py [output.json]
It reads only package metadata already on disk. No network."""
import hashlib, importlib.metadata as md, json, pathlib, platform, sys


def licence(m):
    expr = m.get('License-Expression')
    if expr: return expr.strip()
    named = [c.split(' :: ')[-1] for c in m.get_all('Classifier') or [] if c.startswith('License ::')]
    if named: return ' AND '.join(sorted(set(named)))
    text = (m.get('License') or '').strip()
    return text.splitlines()[0][:80] if text else None


def components():
    out = {}
    for d in md.distributions():
        m = d.metadata; name = m.get('Name')
        if not name: continue
        record = d.read_text('RECORD') or ''
        c = dict(type='library', name=name, version=d.version, purl='pkg:pypi/%s@%s' % (name.lower().replace('_', '-'), d.version))
        c['bom-ref'] = c['purl']
        lic = licence(m)
        c['licenses'] = [dict(license=dict(name=lic))] if lic else []
        if not lic: c['properties'] = [dict(name='denbox:licence', value='not declared in package metadata; check by hand')]
        if record: c['hashes'] = [dict(alg='SHA-256', content=hashlib.sha256(record.encode()).hexdigest())]   # of the package's own file list
        home = m.get('Home-page') or next((u.split(',', 1)[1].strip() for u in m.get_all('Project-URL') or [] if ',' in u), None)
        if home: c['externalReferences'] = [dict(type='website', url=home)]
        out[(name.lower(), d.version)] = c
    return [out[k] for k in sorted(out)]


def llama():
    """The GGUF engine beside the Python packages, as package/llama.command recorded it. Nothing if this runtime has none."""
    try: name, sha = (pathlib.Path(sys.prefix) / 'llama/VERSION').read_text().strip().split(', SHA-256 ')
    except (OSError, ValueError): return []
    version, asset = name.removeprefix('llama.cpp ').split(', '); number, tag = version.rstrip(')').split(' (')
    ref = 'pkg:github/ggml-org/llama.cpp@v' + number
    return [{'type': 'application', 'name': 'llama.cpp', 'version': '%s (%s)' % (number, tag), 'purl': ref, 'bom-ref': ref, 'licenses': [dict(license=dict(id='MIT'))],
             'hashes': [dict(alg='SHA-256', content=sha)],   # of the release file it was taken from
             'externalReferences': [dict(type='distribution', url='https://github.com/ggml-org/llama.cpp/releases/download/%s/%s' % (tag, asset))]}]


def build():
    comps = components() + llama()
    return dict(bomFormat='CycloneDX', specVersion='1.5', version=1,
                metadata=dict(component=dict(type='application', name='DENBOX AI bundled runtime', version=platform.python_version()),
                              properties=[dict(name='denbox:python', value=sys.version.split()[0]), dict(name='denbox:machine', value=platform.machine())]),
                components=comps)


if __name__ == '__main__':
    bom = build()
    target = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'dist/DENBOX-AI-runtime.cdx.json')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(bom, indent=1, sort_keys=True) + '\n')
    missing = [c['name'] for c in bom['components'] if not c['licenses']]
    print('%d components written to %s; licence not declared: %s' % (len(bom['components']), target, ', '.join(missing) or 'none'))
