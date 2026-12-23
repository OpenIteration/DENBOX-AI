"""Scans release material for secrets and personal data before anything is published.

    python3 -I package/scan_release.py <folder or file> [...]

Every file is read as bytes, including compiled files, so a key that slipped into a library or the
app's own code is found. A finding prints the file and the kind of secret, never the value itself.
Exit status: 0 clean, 1 something found, 2 a path could not be read.

ALLOWED lists findings that are known and public: a test fixture shipped inside an upstream
library, or the contact address in a bundled library's licence. Each entry names the rule and a
path ending, so the same text anywhere else still fails. The licence texts of other projects name their
authors' public addresses: an address is allowed in a text that licences/index.json lists with this
exact content, and nowhere else. "licences" is the folder at the top of the project, so run this from there, as the
release does. In that folder the text rules read every file, whatever its ending, and every other rule applies as well.
Which listed texts may hold an address is fixed in tests/test_licences.py, so a new line in the list is not enough.
"""
import hashlib
import json
import os
import pathlib
import re
import sys

RULES = {
    'GitHub token': rb'\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})',
    # A header alone is a constant that key parsers look for; a key has its encoded body after it.
    'private key': rb'-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY-----\s*[A-Za-z0-9+/=\r\n]{60,}',
    'AWS access key': rb'\b(?:AKIA|ASIA)[0-9A-Z]{16}\b',
    'Slack token': rb'\bxox[abposr]-[0-9A-Za-z-]{10,}',
    'Anthropic key': rb'\bsk-ant-[A-Za-z0-9_-]{20,}',
    'OpenAI key': rb'\bsk-(?:proj|svcacct|admin)-[A-Za-z0-9_-]{20,}',
    'Hugging Face token': rb'\bhf_[A-Za-z0-9]{30,}',
    'Google API key': rb'\bAIza[0-9A-Za-z_-]{35}\b',
    'Stripe live key': rb'\b(?:sk|rk)_live_[0-9A-Za-z]{20,}',
    'Apple app-specific password': rb'(?i)(?:app[-_ ]?specific|notary|altool)[^\n]{0,40}\b[a-z]{4}-[a-z]{4}-[a-z]{4}-[a-z]{4}\b',
}
# Text-only rules: binaries and data files are full of address-like strings that are not personal.
# Reserved test domains (RFC 2606, RFC 6761) and file names such as background@2x.png are not addresses.
TEXT_RULES = {
    'e-mail address': rb'\b[A-Za-z0-9._%+-]+@(?![^\s@]*\.(?:test|invalid|localhost|example|png|jpe?g|gif|tiff?|svg|webp|pdf)\b)'
                      rb'(?!example\.(?:com|org|net)\b)[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b',
    # A heuristic, so only for this project's own code: third-party documentation is full of examples.
    'password assignment': rb'(?i)\b(?:password|passwd|secret_key|api_key)\s*[:=]\s*["\'][^"\'\s<>]{12,}["\']',
}
TEXT_SUFFIXES = {'.py', '.js', '.html', '.css', '.md', '.txt', '.json', '.plist', '.command', '.zsh', '.sh', '.yml', '.yaml', '.c'}
# Text rules only look at the app's own code, never at third-party wheels, whose metadata lists authors.
OWN_CODE = ('/Contents/Resources/denbox/',)

ALLOWED = [
    ('Hugging Face token', 'transformers/testing_utils.py'),     # public read-only token of Hugging Face's own test org
    ('e-mail address', 'vendor/highlight.min.js'),               # highlight.js licence header
    ('e-mail address', 'built.html'),                            # built.html embeds highlight.js
    ('e-mail address', 'denbox/vendor/highlight.min.js'),
    ('password assignment', 'tests/test_redact.py'),             # synthetic secrets that test the redactor
    ('password assignment', 'tests/test_extend.py'),
    ('private key', 'tests/test_redact.py'),
    ('GitHub token', 'tests/test_redact.py'),
    ('Anthropic key', 'tests/test_redact.py'),
    ('OpenAI key', 'tests/test_redact.py'),
    ('Hugging Face token', 'tests/test_redact.py'),
    ('e-mail address', 'tests/test_redact.py'),
]
# Public keys built into a library, allowed by the start of their encoded body so that any other key
# in the same file still fails. GnuTLS: lib/crypto-selftests-pk.c (rsa_2048_privkey, dsa_2048_privkey, ecdsa_*, eddsa_*, gost*:
# twelve keys, each checked against that file on 2026-12-16).
KNOWN_PUBLIC_KEYS = {
    'libgnutls': (b'MIIEogIBAAKCAQEA6yCv+BLrRP/dM', b'MIIDTQIBAAKCAQEAh60B6yPMRIT7u', b'MHcCAQEEIPAKWV7+pZe9c5EubMNfA',
                  b'MIGkAgEBBDDevshD6gb+4rZpC9vwF', b'MIHbAgEBBEGO2n7NN363qSCvJVdlQ', b'MF8CAQEEGLjezFcbgDMeApVrdtZHv',
                  b'MGgCAQEEHOKWJFdWdrR/CgVrUeTea', b'MC4CAQAwBQYDK2VwBCIEIH4WeqmZG', b'MEcCAQAwBQYDK2VxBDsEOcUwM3PlI',
                  b'MEUCAQAwHAYGKoUDAgITMBIGByqFA', b'MEgCAQAwHwYIKoUDBwEBAQEwEwYHK', b'MGoCAQAwIQYIKoUDBwEBAQIwFQYJK'),
}
SKIP_DIRS = {'.git', '__pycache__', 'node_modules'}


def allowed(rule, path):
    p = path.replace(os.sep, '/')
    return any(rule == r and p.endswith(end) for r, end in ALLOWED)


def public_key(path, match):
    body = match.split(b'-----', 2)[-1].strip()
    return any(lib in path and body.startswith(keys) for lib, keys in KNOWN_PUBLIC_KEYS.items())


def in_licences(path):
    """The name below the project's own licences folder, or None. The project is the current folder."""
    name = os.path.relpath(os.path.realpath(path), os.path.realpath(os.curdir)).replace(os.sep, '/')   # /tmp and /var are links on a Mac
    return name.removeprefix('licences/') if name.startswith('licences/') else None


def licence_text(path, data):
    """True for an unchanged text from the list of licences."""
    name = in_licences(path)
    if name is None or not name.startswith('texts/'):
        return False
    try:
        listed = json.loads(pathlib.Path('licences/index.json').read_text('utf-8'))['texts'][name.removeprefix('texts/')]['sha256']
    except (OSError, ValueError, KeyError, TypeError):
        return False
    return listed == hashlib.sha256(data).hexdigest()


def files(root):
    root = pathlib.Path(root)
    if root.is_file():
        yield root
        return
    for d, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        for n in names:
            p = pathlib.Path(d, n)
            if not p.is_symlink():
                yield p


def scan(paths):
    found, unreadable, count = [], [], 0
    for root in paths:
        for p in files(root):
            count += 1
            try:
                data = p.read_bytes()
            except OSError as e:
                unreadable.append(f'{p}: {e.strerror}')
                continue
            s = str(p)
            rules = dict(RULES)
            text = (p.suffix.lower() in TEXT_SUFFIXES or in_licences(s) is not None) and ('/Contents/' not in s or any(o in s for o in OWN_CODE))
            if text:
                rules.update(TEXT_RULES)
            for name, rx in rules.items():
                if allowed(name, s) or name == 'e-mail address' and licence_text(s, data):
                    continue
                for m in re.finditer(rx, data):
                    if name == 'private key' and public_key(s, m.group(0)):
                        continue
                    found.append((name, s))
                    break
    return count, found, unreadable


def main(argv):
    if not argv:
        print(__doc__.strip().splitlines()[2].strip())
        return 2
    count, found, unreadable = scan(argv)
    for name, path in found:
        print(f'FOUND  {name}  in  {path}')                      # the value itself is never printed
    for u in unreadable:
        print(f'UNREADABLE  {u}')
    print(f'release scan: {count} files, {len(found)} findings, {len(unreadable)} unreadable')
    return 1 if found else (2 if unreadable else 0)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
