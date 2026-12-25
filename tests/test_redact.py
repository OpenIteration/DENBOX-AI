"""Redaction of diagnostic text (FLEX-15-R01, VIS-04-T03): every made-up secret shape is removed, useful facts are kept,
and the diagnostic report and event journal both go through it. All values below are invented for this test."""
import json, os, pathlib, runpy, tempfile

here = pathlib.Path.cwd()
R = runpy.run_path(str(here / 'redact.py'))['redact']
HOME = '/Users/somebody'

import time
_at = time.monotonic(); M = runpy.run_path('redact.py')['secrets']; M('a_' * 20000); M('ab-' * 12000); assert time.monotonic() - _at < 2, 'a long line of joined words is looked through in a moment'
SECRETS = [  # (text, the part that must disappear)
    ('loaded with hf_' + 'A1b2C3d4E5f6G7h8I9j0K1l2', 'hf_A1b2'),
    ('key sk-' + 'proj-ABCDEFGHIJKLMNOPQRSTUV', 'sk-proj-ABC'),
    ('anthropic sk-ant-' + 'api03-abcdefghijkl', 'sk-ant-api03'),
    ('stripe sk_live_' + 'abcdefghijklmnop', 'sk_live_abc'),
    ('gh ghp_' + 'abcdefghijklmnopqrstuvwxyz0123', 'ghp_abc'),
    ('pat github_pat_' + '11ABCDEFG0123456789_abcdef', 'github_pat_11'),
    ('slack xoxb-' + '1234567890-abcdefghij', 'xoxb-123'),
    ('aws AKIA' + 'ABCDEFGHIJKLMNOP', 'AKIAABCD'),
    ('google AIza' + 'SyABCDEFGHIJKLMNOPQRSTUVWXYZ0123456', 'AIzaSyABC'),
    ('jwt eyJ' + 'hbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcDEF123', 'eyJhbGci'),
    ('Authorization: Bearer ' + 'abc.def-ghi_jkl123', 'abc.def-ghi_jkl123'),
    ('-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1rZXktdjEAAAA\n-----END OPENSSH PRIVATE KEY-----', 'b3BlbnNzaC1r'),
    ('proxy https://alice:' + 'hunter2pass@proxy.example.invalid/x', 'hunter2pass'),
    ('GET /v1?api_key=' + 'Zx81Qw77&page=2', 'Zx81Qw77'),
    ('password = "' + 'correct horse battery"', 'correct'),
    ('{"client_secret": "' + 'qqqq-rrrr-ssss"}', 'qqqq-rrrr'),
    ('wallet private_key=' + '0x4c0883a69102937d6231471b5dbb6204fe512961708279f5a6e5a8b1c3d4e5f6', '4c0883a6'),
    ('seed_phrase: ' + 'abandon ability able', 'abandon'),
    ('mail owner.person+x@example.invalid now', 'owner.person'),
    ('DB_PASSWORD=' + 'hunter2hunter', 'hunter2'),
    ('AWS_SECRET_ACCESS_KEY=' + 'abcd/EFGH+ijkl', 'abcd/EFGH'),
    ('aws_secret_access_key = ' + 'mnopQRSTuvwx', 'mnopQRST'),
    ('OPENAI_API_KEY=' + '9f8e7d6c5b4a', '9f8e7d'),
    ('POSTGRES_PASSWORD: ' + 'swordfish99', 'swordfish'),
    ('PGPASSWORD=' + 'swordfish99', 'swordfish'),
    ('{"db_password": "' + 'p4ssw0rd-x"}', 'p4ssw0rd'),
    ('{"refresh_token": "' + 'rt-1234567890"}', 'rt-12345'),
    ('GITHUB_TOKEN=' + 'zzzz1111yyyy', 'zzzz1111'),
    ('dbPassword: "' + 'Str0ng!Pass"', 'Str0ng'),
    ('password = "' + 'correct horse battery"', 'horse battery'),
    ('file ' + HOME + '/Documents/private case.pdf', 'somebody'),
    ('other /Users/someoneelse/Library/x', 'someoneelse'),
    ('temp /private/var/folders/sb/xq9AbCd0000gn/T/HarborDev.1', 'xq9AbCd'),
    ('DB_PASS=' + 'hunter2hunter', 'hunter2'),
    ('SMTP_PASS=' + 'hunter2hunter', 'hunter2'),
    ('SMTP-PASS: ' + 'hunter2hunter', 'hunter2'),
    ('DB_PW=' + 'hunter2hunter', 'hunter2'),
    ('redis://:' + 'hunter2pass@localhost:6379/0', 'hunter2pass'),
    ('redis://:' + 'hunter2pass@192.0.2.7', 'hunter2pass'),
    ('glpat-' + 'MadeUp0123456789abcdef', 'MadeUp0123'),
    ('AccountName=shop;AccountKey=' + 'bWFkZS11cC1rZXk0NzEx==;Suffix=example.invalid', 'bWFkZS11'),
    ('Passwort: ' + 'geheim4711x', 'geheim4711'),
    ('Kennwort=' + 'geheim4711x', 'geheim4711'),
    ('disk /Volumes/Alice Backup Drive/models', 'Alice'),
]
KEEP = [  # useful facts that must survive unchanged
    'sha256 3f2a9c1e8b7d6a5f4e3d2c1b0a998877665544332211ffeeddccbbaa99887766 matches',
    'Qwen4-35B-A3B-Uncensored-MLX-oQ4e-MTP loaded in 12.4 s, 38.2 tokens/s, max_tokens=512',
    'https://huggingface.co/mlx-community/Qwen3-8B-4bit/resolve/abc/config.json',
    'DENBOX AI 0.15.0 on macOS 26.2 (arm64), 64 GB',
    'tokenizer.json, model-00001-of-00007.safetensors, task-key: none',
    'eos_token: </s> and pad_token = <pad>, max_tokens=4096',
    '/Users/Shared/models and ~/Library/Application Support/DENBOX AI',
    'run(first_pass=True, by_pass: false); PASS=ok and BY-PASS road',
    'http://localhost:6379/0 and redis://cache:6379',
]

for text, gone in SECRETS:
    out = R(text, HOME)
    assert gone not in out and ('[removed]' in out or '[e-mail removed]' in out or '[user]' in out or '~' in out or '[temporary folder]' in out or '[disk]' in out), (text, out)
print('ok   %d made-up secret and personal-detail shapes are removed' % len(SECRETS))
for text in KEEP:
    assert R(text, HOME) == text, (text, R(text, HOME))
print('ok   checksums, model names, speeds, versions, ordinary addresses and shared paths are kept')
assert R(R(SECRETS[0][0], HOME), HOME) == R(SECRETS[0][0], HOME)
print('ok   redacting twice changes nothing more')
# the ways in which people write one down
F = runpy.run_path('redact.py'); key = '9f86d081884c7d65'
for said, value in [(a % key, key) for a in ('API key: %s', 'secret key: %s', 'api keys = %s', '**API key:** `%s`')] + [('Passcode: 482913', '482913'), ('PIN: 48291', '48291'), ('**PIN:** 48291', '48291'), ('Passwords: hunter22', 'hunter22'), ('**Password:** hunter22', 'hunter22'), ('`password`: hunter22', 'hunter22'), ('password: [Kx9!abcd', '[Kx9!abcd')]:
    assert value not in F['redact'](said) and F['secrets'](said) and value not in str(F['secrets'](said)), (said, F['redact'](said), F['secrets'](said))
    assert F['secrets'](F['redact'](said)) == [], (said, F['secrets'](F['redact'](said)))
for said, value in (('passphrase: correct horse battery staple', 'correct horse battery staple'), ('seed phrase: "abandon ability able about"', 'abandon ability able about')):   # several words are one secret
    assert not any(w in F['redact'](said) for w in value.split()) and len(F['secrets'](said)) == 1 and F['secrets'](F['redact'](said)) == [], (F['redact'](said), F['secrets'](said))
assert F['redact']('mnemonic: apple bee cat\nnext line') == 'mnemonic: [removed]\nnext line'
for said in ('my api key is ' + key, 'Passwort ist geheim99', 'mein Kennwort lautet geheim99'): assert F['secrets'](said), said
for said in ('eos_token: </s>', 'run(first_pass=True)', 'pin: left', 'spin: 48291', 'the api key is missing', 'keys: 12345'): assert F['secrets'](said) == [] and F['redact'](said) == said, (said, F['secrets'](said))
import time; t = time.time(); F['redact']('password:' + ' ' * 50000); F['redact']('api key ' * 20000); F['secrets']('api key is ' + 'a' * 100000 + ' api key is' * 20000); assert time.time() - t < 10
print('ok   common ways to write down a key or a password are found')

# The diagnostic report and the event journal use it
with tempfile.TemporaryDirectory() as d:
    os.chdir(d)
    import shutil
    for f in ('health.py', 'redact.py'): shutil.copy(here / f, f)
    H = runpy.run_path('health.py')
    fake = 'hf_' + 'Z' * 30
    H['record']('cloud', 'answer failed with ' + fake + ' for owner@example.invalid at ' + str(pathlib.Path.home()) + '/x')
    stored = pathlib.Path('health.jsonl').read_text()
    assert fake not in stored and 'owner@example.invalid' not in stored and str(pathlib.Path.home()) not in stored, stored
    print('ok   the event journal never stores the secret, address or home path')
    with open('health.jsonl', 'a') as f: f.write(json.dumps(dict(t=1, kind='old', detail='old line with ' + fake + ' Bearer abcdefghijk')) + '\n')
    assert all(fake not in str(e) for e in H['events']())
    print('ok   the Diagnostics page list shows old lines redacted too')
    text = H['report']('t', [], 'HEALTHY')
    assert fake not in text and 'abcdefghijk' not in text and '[removed]' in text
    print('ok   the diagnostic report removes secrets even from lines written before this change')
    os.chdir(here)
print('PASS redaction: secrets and personal details removed from diagnostics, useful facts kept')
