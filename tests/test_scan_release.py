"""The release secret scan, on made-up files in a temporary folder: each kind of secret is found, the value is never
printed, header-only key constants and reserved test addresses pass, a known public library key passes only in that
library and only by its own body, and an unreadable file is reported rather than skipped."""
import contextlib, hashlib, io, json, os, pathlib, random, runpy, string, tempfile

S = runpy.run_path(str(pathlib.Path.cwd() / 'package' / 'scan_release.py'))
rnd = random.Random(11)
word = lambda n: ''.join(rnd.choice(string.ascii_letters + string.digits) for _ in range(n))
# Secrets are assembled at run time, so this file itself never contains one.
SECRETS = {
    'GitHub token': 'gh' + 'p_' + word(36),
    'Anthropic key': 'sk-' + 'ant-' + word(40),
    'OpenAI key': 'sk-' + 'proj-' + word(40),
    'AWS access key': 'AK' + 'IA' + ''.join(rnd.choice(string.ascii_uppercase + string.digits) for _ in range(16)),
    'Hugging Face token': 'h' + 'f_' + word(34),
    'Stripe live key': 'sk' + '_live_' + word(24),
    'private key': '-----BEGIN ' + 'RSA PRIVATE KEY-----\n' + word(64) + '\n',
}


def run(*paths):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = S['main']([str(p) for p in paths])
    return code, out.getvalue()


with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t)
    for kind, value in SECRETS.items():
        f = t / 'found' / (kind.replace(' ', '_') + '.bin'); f.parent.mkdir(exist_ok=True); f.write_text(f'x = "{value}"\n')
    (t / 'found' / 'notes.md').write_text('write to ' + 'jane' + '@' + 'mailbox.org' + '\n')
    (t / 'found' / 'settings.py').write_text('api_key = "' + word(20) + '"\n')
    code, out = run(t / 'found')
    assert code == 1, out
    for kind in [*SECRETS, 'e-mail address', 'password assignment']:
        assert f'FOUND  {kind}  in' in out, (kind, out)
    for value in SECRETS.values():
        assert value.strip() not in out and value.split('\n')[-2 if '\n' in value else 0] not in out, 'a secret value was printed'
    assert 'jane' not in out.split('in  ')[0]

    clean = t / 'clean'; clean.mkdir()
    (clean / 'parser.bin').write_bytes(b'\x00-----BEGIN ' + b'RSA PRIVATE KEY-----\x00-----END RSA PRIVATE KEY-----\x00')
    (clean / 'test.py').write_text('who = "a@b.test"; also = "owner@host.invalid"; pic = "background@2x.png"\n')
    (clean / 'Contents' / 'Resources' / 'runtime').mkdir(parents=True)
    (clean / 'Contents' / 'Resources' / 'runtime' / 'doc.py').write_text('client(api_key="' + word(20) + '")  # library documentation\n')
    lib = clean / 'cv2' / '.dylibs'; lib.mkdir(parents=True)
    known = S['KNOWN_PUBLIC_KEYS']['libgnutls'][0]
    (lib / 'libgnutls.30.dylib').write_bytes(b'\x00-----BEGIN ' + b'RSA PRIVATE KEY-----\n' + known + word(60).encode() + b'\n')
    code, out = run(clean)
    assert code == 0, out

    (lib / 'libgnutls.30.dylib').write_bytes(b'-----BEGIN ' + b'PRIVATE KEY-----\n' + word(80).encode() + b'\n')
    (t / 'other').mkdir(); (t / 'other' / 'libother.dylib').write_bytes(b'-----BEGIN ' + b'RSA PRIVATE KEY-----\n' + known + word(60).encode() + b'\n')
    code, out = run(lib, t / 'other')
    assert code == 1 and out.count('FOUND  private key') == 2, out

    # Licence texts name their authors' addresses. Only a listed text with exactly this content may, only addresses, and only in the project's own folder.
    texts = t / 'repo' / 'licences' / 'texts'; texts.mkdir(parents=True); start = os.getcwd(); os.chdir(t / 'repo'); address = 'Written by ' + 'jane' + '@' + 'mailbox.org' + '\n'
    def listed(**names): (texts.parent / 'index.json').write_text(json.dumps(dict(texts={n + '.txt': dict(sha256=hashlib.sha256(v.encode()).hexdigest()) for n, v in names.items()})))
    (texts / 'a.txt').write_text(address); listed(a=address)
    (t / 'link').symlink_to(t / 'repo')
    for way in ('.', 'licences/texts/a.txt', t / 'repo', t / 'link' / 'licences'): code, out = run(way); assert code == 0, (way, out)
    (texts / 'a.txt').write_text(address + 'changed\n'); code, out = run(t / 'repo'); assert code == 1 and out.count('FOUND  e-mail address') == 1, out
    (texts / 'a.txt').write_text(address); (texts / 'b.txt').write_text(address); code, out = run(t / 'repo'); assert code == 1 and out.count('FOUND') == 1 and 'b.txt' in out, out
    (texts / 'b.txt').unlink(); (texts.parent / 'note.txt').write_text(address); code, out = run(t / 'repo'); assert code == 1 and 'note.txt' in out, out
    (texts.parent / 'note.txt').unlink(); leak = address + SECRETS['GitHub token']; (texts / 'a.txt').write_text(leak); listed(a=leak)
    code, out = run(t / 'repo'); assert code == 1 and 'FOUND  GitHub token' in out and 'e-mail' not in out, 'a secret in a listed text must still be found: ' + out
    (texts / 'a.txt').write_text(address); listed(a=address); (texts / 'LICENSE').write_text(address); code, out = run('.'); assert code == 1 and out.count('FOUND') == 1 and 'LICENSE' in out, 'a text without a known ending must be read: ' + out
    (texts / 'LICENSE').unlink(); second = t / 'repo' / 'docs' / 'licences'; (second / 'texts').mkdir(parents=True); (second / 'index.json').write_bytes((texts.parent / 'index.json').read_bytes()); (second / 'texts' / 'a.txt').write_text(address)
    code, out = run('.'); assert code == 1 and out.count('FOUND') == 1 and 'docs/licences/texts/a.txt' in out, 'a second folder with a list of its own allows nothing: ' + out
    (second / 'texts' / 'a.txt').unlink(); os.chdir(t); code, out = run('repo'); assert code == 1 and 'a.txt' in out, 'from another folder nothing is allowed: ' + out
    os.chdir(t / 'repo'); (texts.parent / 'index.json').write_text('{'); code, out = run(t / 'repo'); assert code == 1 and 'e-mail address' in out, out
    os.chdir(start)

    if os.geteuid() != 0:
        locked = t / 'locked.txt'; locked.write_text('x'); locked.chmod(0)
        code, out = run(locked)
        assert code == 2 and 'UNREADABLE' in out, out
        locked.chmod(0o600)

print('scan_release: secrets found and never printed, known look-alikes pass, unreadable files reported')
