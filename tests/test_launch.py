"""denbox launch: a program gets a model of this Mac for one run. The program here is a stand-in that writes down what it was given, and the model one of random numbers. Claude Code itself with a
real model: .engineering/tests/real/clients.py."""
import json, os, pathlib, runpy, signal, socket, subprocess, sys, tempfile, time
here = pathlib.Path.cwd(); PY = sys.executable; os.environ['DENBOX_NO_KEYCHAIN'] = '1'; ok = lambda t: print('ok  ', t, flush=True)
room = tempfile.TemporaryDirectory(); top = pathlib.Path(room.name).resolve(); app, home, there, tools = (top / n for n in ('app', 'data', 'project', 'bin')); [p.mkdir() for p in (app, home, there, tools)]
for f in here.glob('*.py'): (app / f.name).symlink_to(f); (home / f.name).symlink_to(f)
(home / 'denbox-runtime').symlink_to(sys.prefix); (home / 'q4run').symlink_to(here / 'q4run')
for n in ('tested.json', 'help.json'): (home / n).symlink_to(here / n) if (here / n).exists() else None
subprocess.run([PY, '-I', str(here / 'tests/tinymodel.py'), str(home / 'models/tiny'), 'qwen3', '73'], check=True, capture_output=True); KEY = 'made-here/Tiny-Model@' + 'a' * 12
(home / 'models/registry.json').write_text(json.dumps({KEY: dict(repo='made-here/Tiny-Model', commit='a' * 40, path=str(home / 'models/tiny'), runtime='bundled', kind='text', state='READY', installed=time.time(), license='mit', size=1)}))
(tools / 'claude').write_text('#!' + PY + ''' -I
import http.client, json, os, pathlib, sys, time
E = os.environ; at = E['ANTHROPIC_BASE_URL'].rpartition('/')[2]; c = http.client.HTTPConnection(at, timeout=60)
c.request('POST', '/v1/messages', json.dumps(dict(model=E['ANTHROPIC_MODEL'], max_tokens=4, messages=[dict(role='user', content='hi')])), {'x-api-key': E['ANTHROPIC_API_KEY']}); r = c.getresponse()
pathlib.Path('made').write_text(json.dumps(dict(status=r.status, body=json.loads(r.read()), args=sys.argv[1:], env=dict(E), cwd=os.getcwd())))
if 'stay' in sys.argv: pathlib.Path('here').write_text(str(os.getpid())); time.sleep(60)
sys.exit(7)
'''); (tools / 'claude').chmod(0o755)
# The model of random numbers cannot call tools, so its ability is said here. Everything else is the command as it is.
(app / 'try.py').write_text('''
import pathlib, runpy, sys
g = runpy.run_path(str(pathlib.Path(__file__).with_name('cli.py')))['main'].__globals__; was, can = g['desk'], sys.argv[1]
def desk(**m): d = was(**m); d.can = lambda k, e: ['text', *(['tools'] if can == 'can' else [])]; return d
g['desk'] = desk
try: sys.exit(g['main'](sys.argv[2:]))
except g['Bad'] as e: g['note'](str(e)); sys.exit(e.code)
''')
env = {**os.environ, 'DENBOX_HOME': str(home), 'PATH': str(tools) + ':/usr/bin:/bin', 'ANTHROPIC_AUTH_TOKEN': 'of the owner', 'ANTHROPIC_MODEL': 'another', 'CLAUDE_CODE_USE_BEDROCK': '1', 'CLAUDE_CODE_OAUTH_TOKEN': 'of the owner', 'AWS_BEARER_TOKEN_BEDROCK': 'of the owner', 'HTTP_PROXY': 'http://127.0.0.1:9', 'NO_PROXY': 'example.org', 'KEPT': 'yes'}
with socket.socket() as s: s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]
def launch(*a, can='can', code=0, **more):
    r = subprocess.run([PY, '-I', str(app / 'try.py'), can, *a], cwd=there, env=env | more, capture_output=True, text=True, timeout=90, stdin=subprocess.DEVNULL, umask=0o022); assert r.returncode == code, (r.returncode, r.stdout, r.stderr); return r
keys = lambda: json.loads((home / 'serve-keys.json').read_text())['keys'] if (home / 'serve-keys.json').exists() else []
cli = lambda *a: subprocess.run([PY, '-I', str(app / 'cli.py'), *a, '--json'], env=env, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
on = lambda: json.loads(cli('server', 'status').stdout)['running']; L = ('launch', 'claude', '--model', 'Tiny-Model', '--port', str(port))
try:
    r = launch(*L, '--show', '--json'); v = json.loads(r.stdout); assert v['line'] == ['claude', '--bare'] and v['environment']['ANTHROPIC_API_KEY'] == '…' and not keys() and not on() and not (there / 'made').exists(), v
    assert 'has not passed the tool test' in launch(*L, can='cannot', code=3).stderr and 'not installed' in launch(*L, code=4, PATH='/usr/bin:/bin').stderr and not keys() and not on()
    ok('what would be given is shown first; without tools or without the program nothing is started and no key is made')

    r = launch(*L, '--', '-p', 'a b', '--x', code=7); m = json.loads((there / 'made').read_text()); e = m['env']; assert m['status'] == 200 and m['body']['type'] == 'message' and m['args'] == ['--bare', '-p', 'a b', '--x'] and m['cwd'] == str(there), m
    assert 'of the owner' not in e.values() and 'CLAUDE_CODE_USE_BEDROCK' not in e and e['NO_PROXY'] == 'example.org,127.0.0.1,localhost' and e['no_proxy'] == '127.0.0.1,localhost' and e['KEPT'] == 'yes' and {e[k] for k in e if k.endswith('_MODEL')} == {KEY} and e['ANTHROPIC_BASE_URL'] == 'http://127.0.0.1:%d' % port and e['CLAUDE_CODE_MAX_CONTEXT_TOKENS'] == '32768', e
    assert (there / 'made').stat().st_mode & 0o777 == 0o644, 'files of the program get the usual rights of the owner, not those of the data folder'
    assert not keys() and not on() and e['ANTHROPIC_API_KEY'] not in r.stdout + r.stderr and all(e['ANTHROPIC_API_KEY'] not in p.read_text(errors='replace') for p in home.glob('*.json*'))
    ok('it gets the address, a key and one model under every name, none of the sign-ins of the owner; then its end, and key and service are gone')

    K = runpy.run_path(str(app / 'serve.py'))['Keys'](home / 'serve-keys.json'); asleep = subprocess.Popen(['/bin/sleep', '60']); lost = K.new('Launched Claude Code (1)', by=asleep.pid); assert K.who(lost['key']); asleep.kill(); asleep.wait(); assert not K.who(lost['key']) and len(keys()) == 1, 'a key counts only while its program lives'; live = K.new('Launched Claude Code (2)', by=os.getpid()); named = K.new('Launched by me'); mine = K.new('my own')
    assert cli('server', 'start', '--port', str(port), '--context', '4096').returncode == 0 and 'at least 8192' in launch(*L, code=3).stderr and cli('server', 'restart', '--context', '16384').returncode == 0
    launch(*L, code=7); m = json.loads((there / 'made').read_text()); assert m['status'] == 200 and m['env']['CLAUDE_CODE_MAX_CONTEXT_TOKENS'] == '16384' and on(), 'a service of the owner stays on'
    assert {k['id'] for k in keys()} == {live['id'], named['id'], mine['id']}, 'only the key of a run that is over is taken back'
    ok('a service that already runs is used and stays on, and the key of a run that was cut off is taken back')

    K.revoke('*'); cli('server', 'stop'); assert not on(); here_ = there / 'here'
    def begin(folder):
        folder.mkdir(exist_ok=True); p = subprocess.Popen([PY, '-I', str(app / 'try.py'), 'can', *L, '--', 'stay'], cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True); end = time.time() + 60
        while not (folder / 'here').exists(): assert p.poll() is None and time.time() < end, p.returncode; time.sleep(.05)
        return p, int((folder / 'here').read_text())
    def gone(pid):
        try: os.kill(pid, 0); return False
        except ProcessLookupError: return True
    def soon(c, why, s=15):
        end = time.time() + s
        while not c(): assert time.time() < end, why; time.sleep(.1)
    (a, pa), (b, pb) = begin(there / 'a'), begin(there / 'b'); assert len(keys()) == 2 and on()
    os.kill(a.pid, signal.SIGHUP); assert a.wait(20) == 129 and gone(pa) and not gone(pb) and len(keys()) == 1; time.sleep(1.5); assert on(), 'the other one still uses it'
    os.kill(b.pid, signal.SIGKILL); b.wait(); soon(lambda: not on(), 'a service that was launched ends with the last program, also when that was ended by force'); os.kill(pb, signal.SIGKILL)
    a, pa = begin(there / 'c'); os.kill(a.pid, signal.SIGTERM); assert a.wait(20) == 143 and gone(pa) and not on() and not [k for k in keys() if k['name'].endswith('(%d)' % a.pid)]
    with __import__('concurrent.futures').futures.ThreadPoolExecutor(2) as two: both = list(two.map(lambda n: begin(there / n), ('e', 'f')))
    for a, pa in both: os.kill(a.pid, signal.SIGTERM); assert a.wait(20) == 143 and gone(pa)
    soon(lambda: not on() and not [k for k in keys() if k['name'].startswith('Launched Claude')], 'two that begin at the same moment both work and leave nothing')
    a, pa = begin(there / 'd'); assert cli('server', 'restart').returncode == 0; os.kill(a.pid, signal.SIGTERM); assert a.wait(20) == 143 and on(), 'a service that the owner started meanwhile is not ended'
    ok('a closed terminal, an end by force and two at a time: no key and no service stays behind, and none that another one uses is ended')

    K.revoke('*'); cli('server', 'stop'); assert not on(); assert cli('flight', 'on').returncode == 0; assert 'Flight mode is on' in launch(*L, code=3).stderr and not keys() and not on(), 'nothing is started and no key is made'
    assert cli('flight', 'on', '--other-programs', 'yes').returncode == 0; a, pa = begin(there / 'g'); v = json.loads(cli('flight', 'on', '--other-programs', 'no').stdout); assert v['left'] == [], v; a.wait(20); assert gone(pa) and not on(); assert cli('flight', 'off').returncode == 0
    v = json.loads(cli('flight', 'stop', 'web').stdout); assert v['stopped'] == ['web'] and not v['on'] and json.loads(cli('flight', 'status').stdout)['stopped'] == ['web'] and cli('flight', 'stop').returncode == 2 == cli('flight', 'on', 'web').returncode and cli('flight', 'stop', 'all').returncode == 2; assert json.loads(cli('flight', 'allow', 'web').stdout)['stopped'] == []
    ok('flight mode: not started; with a yes for other programs it runs, and it is ended when that is taken back')
finally: cli('server', 'stop')
print('PASS launch')
