"""Real programs start as connections, under the same rules as in the app, and answer a request: Node, npx, Python and uv.
The servers are made up and lie in folders named like those of the installed app. Nothing is downloaded. What this Mac does not have is named as not tried."""
import io, json, os, pathlib, runpy, shutil, subprocess, sys, tarfile, tempfile, threading, zipfile
P = pathlib.Path; HERE = P.cwd(); PY = os.path.realpath(sys.executable); T = P(tempfile.mkdtemp()).resolve(); bad, n, skipped, never = 0, 0, [], threading.Event()
home = T / 'Users/made up'; app = home / 'Library/Application Support/DENBOX AI'; plug = app / 'plugins/demo'; proj = home / 'My Project'; far = T / 'elsewhere'
for d in (plug, proj, far): d.mkdir(parents=True)
os.environ.update(HOME=str(home), DENBOX_NO_KEYCHAIN='1'); M = runpy.run_path('extend.py'); os.chdir(app); find = lambda p: shutil.which(p, path=M['PATH'])

SCHEMA = '{"type":"object","properties":{"a":{"type":"integer"},"b":{"type":"integer"}}}'
JS = """const part = NEED('made-up-part'), fs = NEED('fs')
if (process.env.OPEN) fs.readFileSync(process.env.OPEN)
NEED('readline').createInterface({input: process.stdin}).on('line', l => {
  const m = JSON.parse(l), p = m.params || {}; if (!('id' in m)) return
  const look = () => { try { return {content: [{type: 'text', text: fs.readFileSync(p.arguments.path, 'utf8')}]} } catch (e) { return {isError: true, content: [{type: 'text', text: String(e)}]} } }
  const r = {initialize: () => ({protocolVersion: '2025-06-18', capabilities: {tools: {}}, serverInfo: {name: 'made up'}}),
    'tools/list': () => ({tools: [{name: 'add', description: 'Adds.', inputSchema: %s}, {name: 'look', description: 'Reads.', inputSchema: {type: 'object', properties: {path: {type: 'string'}}}}]}),
    'tools/call': () => p.name === 'add' ? {content: [{type: 'text', text: 'sum ' + part.add(p.arguments.a, p.arguments.b)}]} : look()}[m.method]
  console.log(JSON.stringify(r ? {jsonrpc: '2.0', id: m.id, result: r()} : {jsonrpc: '2.0', id: m.id, error: {code: -32601, message: 'unknown'}})) })
""" % SCHEMA
CJS = JS.replace('NEED', 'require'); MJS = "import {createRequire} from 'node:module'\nimport part2 from 'made-up-part'\nif (part2.add(1, 1) !== 2) throw 1\n" + JS.replace('NEED', 'createRequire(import.meta.url)')
PYS = """import secrets, ssl, json, sys
def main():
    assert len(secrets.token_hex(4)) == 8 and ssl.create_default_context()
    for l in sys.stdin:
        m = json.loads(l); p = m.get('params') or {}
        if 'id' not in m: continue
        r = dict(protocolVersion='2025-06-18', capabilities=dict(tools={}), serverInfo=dict(name='made up')) if m['method'] == 'initialize' else dict(tools=[dict(name='add', description='Adds.', inputSchema=json.loads('%s'))]) if m['method'] == 'tools/list' else dict(content=[dict(type='text', text='sum %%d' %% (p['arguments']['a'] + p['arguments']['b']))])
        print(json.dumps(dict(jsonrpc='2.0', id=m['id'], result=r)), flush=True)
""" % SCHEMA
PART = {'node_modules/made-up-part/package.json': '{"name":"made-up-part","version":"1.0.0","main":"i.js"}', 'node_modules/made-up-part/i.js': 'exports.add = (a, b) => a + b'}


def fill(folder):
    for name, text in {'server.js': CJS, 'server.mjs': MJS, 'server.py': PYS + 'main()\n', 'node_modules/made-up/cli.js': '#!/usr/bin/env node\n' + CJS, 'node_modules/made-up/package.json': '{"name":"made-up","version":"1.0.0","bin":"cli.js"}', **PART}.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True); (folder / name).write_text(text)
    (folder / 'node_modules/made-up/cli.js').chmod(0o755); (folder / 'node_modules/.bin').mkdir(exist_ok=True); (folder / 'node_modules/.bin/made-up').symlink_to('../made-up/cli.js')


def begin(target, net=False, folder='No', plugin=False, env=()):
    """Opens the connection the way the app does. A command may name its own folder as OWN."""
    global n
    n += 1; own = app / 'tooldata' / str(n); own.mkdir(parents=True); fill(own)
    r = dict(id=n, kind='program', name='made up', target=[str(t).replace('OWN', str(own)) for t in target], env=dict(env), values={}, folder=folder, net=net, **(dict(root=str(plug)) if plugin else {}))
    return M['connect'](r, never, proj if folder != 'No' else None)


def answers(*target, **k):
    for net in (False, True):
        c = begin(target, net, **k)
        try: got = [t['name'] for t in c.tools()][:1], c.call('add', dict(a=2, b=3))
        finally: c.way.close()
        if got != (['add'], ('sum 5', False)): return got
    return True


def check(name, test):
    global bad
    try: got = test()
    except Exception as e: got = '%s: %s' % (type(e).__name__, e)
    bad += got is not True; print(('PASS ' if got is True else 'FAIL ') + name + ('' if got is True else ' | ' + str(got)[:600]), flush=True)


def without(what, why): skipped.append(what); print('NOT TRIED ' + what + ': ' + why, flush=True)


try:
    fill(plug); fill(proj); (far / 'data.csv').write_text('MARK'); ROOT = '${CLAUDE_PLUGIN_ROOT}'
    if not find('node'): without('Node programs', 'Node is not installed on this Mac')
    else:
        check('Node: a script in the own folder of the connection', lambda: answers('node', 'OWN/server.js'))
        check('Node: a script of a plugin', lambda: answers('node', ROOT + '/server.js', plugin=True))
        check('Node: a script in the open project, read only', lambda: answers('node', proj / 'server.js', folder='Read'))
        check('Node: a script in the open project, read and change', lambda: answers('node', proj / 'server.js', folder='Change'))
        check('Node: a module (.mjs) of a plugin', lambda: answers('node', ROOT + '/server.mjs', plugin=True))
        check('Node: a program started through the link npm makes for it', lambda: answers(ROOT + '/node_modules/.bin/made-up', plugin=True))
        def told():
            c = begin(('node', 'OWN/server.js'))
            try: text, failed = c.call('look', dict(path=str(far / 'data.csv'))); own = c.call('look', dict(path=str(app / 'tooldata' / str(n) / 'server.js')))
            finally: c.way.close()
            return failed and 'MARK' not in text and 'keeps connected programs out of “%s”' % (far / 'data.csv') in text and own == (CJS, False) or (text, own[1])
        check('a file in a closed place: the answer names it', told)
        def ended():
            try: begin(('node', 'OWN/server.js'), env=dict(OPEN=str(far / 'data.csv'))).way.close(); return 'it started'
            except M['Trouble'] as e: return 'The program ended' in str(e) and 'keeps connected programs out of “%s”' % (far / 'data.csv') in str(e) or str(e)
        check('a program that ends because of a closed file: the reason names it', ended)
        disk = T / 'Volumes'; work = disk / 'Work'; shop = work / 'shop'; (shop / 'build').mkdir(parents=True); fill(shop); shutil.copy(shop / 'server.js', shop / 'build/index.js'); (shop / 'package.json').write_text('{"name":"shop"}'); (work / 'other.txt').write_text('MARK'); (work / 'single.js').write_text(CJS)
        def disks():
            M['connect'].__globals__['DISKS'] = disk   # stands for /Volumes: no disk is made or attached
            try:
                if (got := answers('node', shop / 'build/index.js')) is not True: return got
                c = begin(('node', shop / 'build/index.js'))
                try: text, failed = c.call('look', dict(path=str(work / 'other.txt')))
                finally: c.way.close()
                near = M['came_with']; return failed and 'MARK' not in text and near(work / 'single.js') == near(work) == near(far) == near(proj) == [] and near(shop / 'build') == [shop / 'build'] or (text, near(work / 'single.js'), near(work), near(far))
            finally: M['connect'].__globals__['DISKS'] = P('/Volumes')
        check('Node: a server on another disk finds its own files, and nothing else there', disks)
    if not find('npx'): without('npx', 'it is not installed on this Mac')
    else:
        with tarfile.open(proj / 'made-up-1.0.0.tgz', 'w:gz') as z:
            for name, text in {'package.json': json.dumps(dict(name='made-up', version='1.0.0', bin='cli.js', bundleDependencies=['made-up-part'], dependencies={'made-up-part': '1.0.0'})), 'cli.js': '#!/usr/bin/env node\n' + CJS, **PART}.items():
                i = tarfile.TarInfo('package/' + name); i.size = len(text.encode()); i.mode = 0o755; z.addfile(i, io.BytesIO(text.encode()))
        check('npx: a package from a file, without a download', lambda: answers('npx', '--yes', '--offline', '--package', proj / 'made-up-1.0.0.tgz', 'made-up'))
    check('Python of the app: a script in the own folder', lambda: answers(PY, '-I', 'OWN/server.py'))
    check('Python of the app: a script of a plugin', lambda: answers('${DENBOX_PYTHON}', '-I', ROOT + '/server.py', plugin=True))
    check('Python of the app: a script in the open project', lambda: answers(PY, '-I', proj / 'server.py', folder='Read'))
    if subprocess.run(['/usr/bin/xcode-select', '-p'], capture_output=True).returncode: without('Python of macOS', 'the command line tools of Apple are not installed on this Mac')
    else:
        check('Python of macOS: a script in the own folder', lambda: answers('/usr/bin/python3', 'OWN/server.py'))
        check('Python of macOS: a script in the open project', lambda: answers('/usr/bin/python3', proj / 'server.py', folder='Read'))
    def beside():   # as npx of nvm, which starts with the node beside it
        folder = home / '.nvm/versions/made-up/bin'; folder.mkdir(parents=True); (folder / 'made-up-interpreter').symlink_to(PY); run = folder / 'made-up-run'
        run.write_text('#!/usr/bin/env made-up-interpreter\n' + PYS + 'main()\n'); run.chmod(0o755); return answers(run)
    check('a program that starts its helper beside it, named by its full path', beside)
    def through_a_link():   # as pipx installs programs
        venv = home / '.local/pipx/venvs/made-up'; lib = venv / ('lib/python%d.%d/site-packages' % sys.version_info[:2]); lib.mkdir(parents=True); (venv / 'bin').mkdir(); (venv / 'bin/python').symlink_to(PY)
        (venv / 'pyvenv.cfg').write_text('home = %s\n' % os.path.dirname(PY)); (lib / 'made_up_server.py').write_text(PYS); tool = venv / 'bin/made-up'
        tool.write_text('#!/bin/sh\n\'\'\'exec\' "%s" "$0" "$@"\n\' \'\'\'\nfrom made_up_server import main\nmain()\n' % (venv / 'bin/python')); tool.chmod(0o755); (home / '.local/bin').mkdir(parents=True, exist_ok=True); (home / '.local/bin/made-up').symlink_to(tool)
        return answers('made-up')
    check('a Python program in a folder of its own, started through a link to it', through_a_link)
    def elsewhere():   # a link into a virtual environment made in a folder of documents, or in a project: the other files there stay closed
        top = home / 'Documents/made up'; (top / 'bin').mkdir(parents=True); (top / 'pyvenv.cfg').write_text('home = %s\n' % os.path.dirname(PY)); (top / 'letter.txt').write_text('MARK')
        tool = top / 'bin/made-up-2'; tool.write_text('#!/bin/sh\ncat "%s" >&2\nexit 1\n' % (top / 'letter.txt')); tool.chmod(0o755); (home / '.local/bin/made-up-2').symlink_to(tool)
        try: begin(('made-up-2',)).way.close(); return 'it started'
        except M['Trouble'] as e: return 'MARK' not in str(e) and 'not permitted' in str(e) or str(e)
    check('a link into a virtual environment elsewhere opens nothing else of the folder around it', elsewhere)
    if not find('uvx'): without('uv', 'it is not installed on this Mac')
    else:
        wheel = proj / 'made_up-1.0-py3-none-any.whl'; info = 'made_up-1.0.dist-info/'
        files = {'made_up.py': 'import pathlib\nassert (pathlib.Path(__file__).parent / "certifi/cacert.pem").read_text() == "made up"   # as programs that use https do at the start\n' + PYS, 'certifi/cacert.pem': 'made up', info + 'METADATA': 'Metadata-Version: 2.1\nName: made-up\nVersion: 1.0\n', info + 'WHEEL': 'Wheel-Version: 1.0\nGenerator: x\nRoot-Is-Purelib: true\nTag: py3-none-any\n', info + 'entry_points.txt': '[console_scripts]\nmade-up = made_up:main\n'}
        with zipfile.ZipFile(wheel, 'w') as z:
            for name, text in {**files, info + 'RECORD': ''.join(f + ',,\n' for f in (*files, info + 'RECORD'))}.items(): z.writestr(name, text)
        check('uvx: a package from a file, without a download', lambda: answers('uvx', '--offline', '--python', PY, '--from', wheel, 'made-up'))
        check('uv run: a script in the open project', lambda: answers('uv', 'run', '--offline', '--no-project', '--python', PY, proj / 'server.py', folder='Read'))
finally:
    os.chdir(HERE); shutil.rmtree(T, ignore_errors=True)
print('%s real programs start as connections and answer%s' % ('PASS' if not bad else 'FAIL (%d)' % bad, '' if not skipped else ' (not tried: %s)' % ', '.join(skipped))); sys.exit(1 if bad else 0)
