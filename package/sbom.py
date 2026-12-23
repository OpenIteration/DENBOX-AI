"""Writes a software bill of materials (CycloneDX 1.5 JSON) for the app: Python itself, its packages with the libraries inside them, and the parts of the page.
Run with the bundled interpreter:  build/runtime/bin/python3 -I package/sbom.py [output.json]
The packages come from their own metadata, everything else from licences/ (package/licences.py checks that list against the files). No network."""
import hashlib, importlib.metadata as md, json, pathlib, platform, runpy, sys
LICENCES = runpy.run_path(str(pathlib.Path(__file__).resolve().with_name('licences.py')))


def licence(m):
    expr = m.get('License-Expression')
    if expr: return expr.strip()
    named = [c.split(' :: ')[-1] for c in m.get_all('Classifier') or [] if c.startswith('License ::')]
    if named: return ' AND '.join(sorted(set(named)))
    text = (m.get('License') or '').strip()
    return text.splitlines()[0][:80] if text else None


def components():
    out = {}; known = LICENCES['load']()[0]['packages']; inside, apart = LICENCES['components']()
    for d in md.distributions():
        m = d.metadata; name = m.get('Name')
        if not name: continue
        record = d.read_text('RECORD') or ''
        c = dict(type='library', name=name, version=d.version, purl='pkg:pypi/%s@%s' % (name.lower().replace('_', '-'), d.version))
        c['bom-ref'] = c['purl']
        entry = known.get(LICENCES['plain'](name), {}); lic = entry.get('licence') or licence(m)
        c['licenses'] = [dict(license=dict(name=lic))] if lic else []
        if not lic: c['properties'] = [dict(name='denbox:licence', value='not declared in package metadata; check by hand')]
        if record: c['hashes'] = [dict(alg='SHA-256', content=hashlib.sha256(record.encode()).hexdigest())]   # of the package's own file list
        home = m.get('Home-page') or next((u.split(',', 1)[1].strip() for u in m.get_all('Project-URL') or [] if ',' in u), None)
        if home: c['externalReferences'] = [dict(type='website', url=home)]
        if inside.get(LICENCES['plain'](name)): c['components'] = inside[LICENCES['plain'](name)]
        out[(name.lower(), d.version)] = c
    return [out[k] for k in sorted(out)] + apart


def build():
    comps = components()
    return dict(bomFormat='CycloneDX', specVersion='1.5', version=1,
                metadata=dict(component=dict(type='application', name='DENBOX AI bundled runtime and page', version=platform.python_version()),
                              properties=[dict(name='denbox:python', value=sys.version.split()[0]), dict(name='denbox:machine', value=platform.machine())]),
                components=comps)


if __name__ == '__main__':
    bom = build()
    target = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'dist/DENBOX-AI-runtime.cdx.json')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(bom, indent=1, sort_keys=True) + '\n')
    missing = [c['name'] for c in bom['components'] if not c['licenses']]
    print('%d components, %d more inside them, written to %s; licence not declared: %s' % (len(bom['components']), sum(len(c.get('components', [])) for c in bom['components']), target, ', '.join(missing) or 'none'))
