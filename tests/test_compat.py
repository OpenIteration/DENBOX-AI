"""What docs/MCP_COMPATIBILITY.md says DENBOX AI does today, row by row, against the made-up server in tests/fakemcp.py.
`-v` prints what was seen. A row about something missing changes together with the table when cards M47 to M49 add it."""
import json, os, pathlib, runpy, shutil, sqlite3, subprocess, sys, tempfile, threading
M = runpy.run_path('extend.py'); P = pathlib.Path; here = P.cwd(); PY = os.path.realpath(sys.executable); go = threading.Event(); bad = 0


class Vault(dict):
    """Instead of the Keychain."""
    put = dict.__setitem__
    def drop(self, k): self.pop(k, None)
    def find(self, k): return (k in self, None)


def row(name, test, expect):
    """expect: a value, or words that must be in the message shown to the owner."""
    global bad
    try: got = test()
    except M['Trouble'] as e: got = 'REFUSED: ' + str(e)
    ok = expect in got if isinstance(expect, str) and isinstance(got, str) else got == expect
    bad += not ok
    if not ok or '-v' in sys.argv: print('%s %s\n       %s' % ('ok  ' if ok else 'FAIL', name, json.dumps(got, ensure_ascii=False)[:300]))


with tempfile.TemporaryDirectory() as t:
    t = P(t).resolve(); shutil.copy('webpage.py', t); shutil.copy('flight.py', t); shutil.copy('online.py', t); mcp = str(shutil.copy('tests/fakemcp.py', t / 'server.py')); os.chdir(t)   # a copy: test_extend.py counts the programs started from tests/
    db = sqlite3.connect('h.db'); vault = Vault(); x = M['Extend'](db, None, vault); n = [0]
    if x.vault is not vault: sys.exit('FAIL the empty test vault was replaced by the Keychain of this Mac')   # before anything is saved
    M['Vault'].__init__ = lambda *a, **k: sys.exit('FAIL a test reached for the Keychain of this Mac')
    def link(kind, target, **k): n[0] += 1; return x.save(dict(name='Link %d' % n[0], kind=kind, target=target, **k))
    def use(i, f):
        c = M['connect'](x.ready(i), go)
        try: return f(c)
        finally: c.way.close()
    def program(mode, f): return use(link('program', [PY, '-I', mcp, mode]), f)
    names = lambda c: [q['name'] for q in c.tools()]
    stock = lambda c: c.call('stock', dict(product='fern'))
    # versions
    row('V1 asks for this version', lambda: M['VERSION'], '2025-06-18')
    row('V2 accepts these versions', lambda: list(M['KNOWN']), ['2025-11-25', '2025-06-18', '2025-03-26', '2024-11-05'])
    row('V3 program that answers 2025-11-25', lambda: program('latest', names), ['stock', 'order'])
    row('V4 program with an unknown version', lambda: program('old', names), 'does not know')
    row('V5 program that only speaks 2026-07-28', lambda: program('modern', names), ['stock', 'order'])
    row('V6 program that only speaks a later version', lambda: program('modern-later', names), 'It only speaks versions of MCP this app does not know (2027-01-01).')
    # programs (stdio)
    row('T1 stdio: list in pages, call', lambda: program('good', lambda c: [names(c), stock(c)[0].split('.')[0]]), [['stock', 'order'], 'fern: 14 in stock on shelf None'])
    row('T2 stdio: lines that are not JSON are skipped, sampling is answered with -32601', lambda: program('good', lambda c: (c.tools(), 'went on')[1]), 'went on')
    row('T3 results: text is passed on, a picture is named', lambda: program('good', lambda c: stock(c)[0]), '[image left out: only text is passed on]')
    row('T4 a tool that reports an error', lambda: program('error', lambda c: stock(c)[1]), True)
    # web addresses
    def serve(mode):
        p = subprocess.Popen([sys.executable, '-I', mcp, '--http', '0'], stdout=-1, text=True, env=dict(os.environ, MODE=mode, TOLD=str(t / 'told'))); return p, 'http://127.0.0.1:%s' % p.stdout.readline().strip()
    (a, good), (b, new) = serve('good'), serve('modern'); key = dict(values=dict(TOKEN='sesame-123'))
    try:
        row('H1 Streamable HTTP with a session, JSON and an event stream', lambda: use(link('web', good + '/mcp', **key), lambda c: [names(c), stock(c)[0].split(' on')[0], c.way.version, c.way.session]), [['stock', 'order'], 'fern: 14 in stock', '2025-06-18', 's1'])
        row('H2 web server that only speaks 2026-07-28', lambda: use(link('web', new + '/mcp', **key), lambda c: [names(c), stock(c)[0].split(' on')[0], c.way.version, c.way.session]), [['stock', 'order'], 'fern: 14 in stock', '2026-07-28', None])
        row('H3 old HTTP+SSE address', lambda: use(link('web', good + '/sse', **key), names), 'error 405')
        row('H4 WebSocket address', lambda: link('web', 'ws://127.0.0.1:9/mcp'), 'Use an https address')
        row('H5 redirect', lambda: use(link('web', good + '/move', **key), names), 'redirects')
        row('A1 no token: no sign-in through a browser', lambda: use(link('web', good + '/mcp'), names), 'Signing in through a browser is not supported')
        row('A2 withdrawn token', lambda: use(link('web', good + '/mcp', values=dict(TOKEN='withdrawn')), names), 'refused access (401)')
    finally:
        for p in (a, b): p.terminate(); p.wait(); p.stdout.close()
    # a stand-in served over HTTP has the person's own HOME: without TOLD it writes nothing there
    (t / 'own-home').mkdir(); p = subprocess.Popen([sys.executable, '-I', mcp, '--http', '0'], stdout=-1, text=True, env=dict(os.environ, HOME=str(t / 'own-home'), MODE='good'))
    try: use(link('web', 'http://127.0.0.1:%s/mcp' % p.stdout.readline().strip(), values=dict(TOKEN='sesame-123')), names)
    finally: p.terminate(); p.wait(); p.stdout.close()
    if (t / 'own-home/told').exists(): sys.exit('FAIL the stand-in server wrote into the home folder')
    # plugins
    def plugin(files, folder=[0]):
        folder[0] += 1; g = t / ('plugin%d' % folder[0])
        for f, d in files.items(): (g / f).parent.mkdir(parents=True, exist_ok=True); (g / f).write_text(d if isinstance(d, str) else json.dumps(d))
        return M['inspect'](g)
    me = dict(name='garden', version='1.2', description='Helps'); C, D = '.claude-plugin/plugin.json', 'denbox-plugin.json'
    row('P1 .claude-plugin/plugin.json', lambda: [plugin({C: me})[k] for k in ('name', 'version', 'about')], ['garden', '1.2', 'Helps'])
    row('P2 denbox-plugin.json, the same fields; the Claude file wins', lambda: [plugin({D: me})['name'], plugin({D: me, C: dict(me, name='claude-one')})['name']], ['garden', 'claude-one'])
    row('P3 no manifest', lambda: plugin({'skills/a/SKILL.md': 'x'}), 'not a plugin')
    full = {C: dict(me, skills='./more/', commands='./c/', mcpServers={'s': dict(command='x')}, hooks={}, userConfig=dict(k={}), dependencies=['y'], experimental=dict(themes='./t/')), **{f: 'x' for f in ('hooks/hooks.json', 'agents/a.md', '.lsp.json', 'output-styles/o.md', 'workflows/w.js', 'monitors/monitors.json', 'bin/tool')}}
    row('P4 parts that are not used are named', lambda: plugin(full)['ignored'], ['hooks', 'agents', 'language servers', 'output styles', 'workflows', 'themes', 'monitors', 'programs in bin', 'connections named in plugin.json', 'skill folders named in plugin.json', 'prompts named in plugin.json', 'settings to fill in', 'other plugins it needs'])
    row('P5 a plugin with nothing unused', lambda: plugin({C: me, 'skills/a/SKILL.md': 'x'})['ignored'], [])
    skill = '---\nname: Seeds\ndescription: >\n  Sow\n  seeds\nallowed-tools: Bash(rm *)\ndisable-model-invocation: true\n---\nSow $ARGUMENTS in ${CLAUDE_SKILL_DIR}. !`date`'
    row('S1 SKILL.md: name and description', lambda: plugin({C: me, 'skills/seeds/SKILL.md': skill})['skills'], [['Seeds', 'Sow seeds']])
    row('S2 SKILL.md without a header takes the folder name', lambda: plugin({C: me, 'skills/seeds/SKILL.md': 'Sow.'})['skills'], [['seeds', '']])
    row('S3 one SKILL.md at the top of the plugin', lambda: plugin({C: me, 'SKILL.md': skill})['skills'], [])
    def own(): (P('skills/seeds')).mkdir(parents=True, exist_ok=True); P('skills/seeds/SKILL.md').write_text(skill); return x.skill('Seeds')['text']
    row('S4 SKILL.md: the text is given as it is, no command in it is run', own, 'Sow $ARGUMENTS in ${CLAUDE_SKILL_DIR}. !`date`')
    row('S5 commands/*.md become prompts', lambda: plugin({C: me, 'commands/plan.md': '---\ndescription: d\n---\nPlan $ARGUMENTS'})['prompts'], [['plan', 'd', 'Plan']])
    servers = lambda **s: plugin({C: me, '.mcp.json': dict(mcpServers=s)})['links']
    row('J1 .mcp.json: a program and its password', lambda: servers(a=dict(command='node', args=['${CLAUDE_PLUGIN_ROOT}/s.js'], env=dict(KEY='${BED_KEY}'))), [dict(name='a', kind='program', target=['node', '${CLAUDE_PLUGIN_ROOT}/s.js'], env=dict(KEY='${BED_KEY}'), secrets=['BED_KEY'])])
    row('J2 .mcp.json: a web address; the header keeps its name, the password is asked for as TOKEN', lambda: servers(a=dict(type='http', url='https://example.com/mcp', headers={'X-Key': '${K}'})), [dict(name='a', kind='web', target='https://example.com/mcp', env={'X-Key': '${TOKEN}'}, secrets=['TOKEN'])])
    row('J3 .mcp.json: ${NAME:-default} gives the default', lambda: [servers(a=dict(command='node', env=dict(LEVEL='${LEVEL:-info}')))[0][k] for k in ('secrets', 'env')], [[], dict(LEVEL='info')])
    row('J4 .mcp.json without the outer mcpServers', lambda: [l['name'] for l in plugin({C: me, '.mcp.json': dict(a=dict(command='node'))})['links']], ['a'])
    db.close(); os.chdir(here)
print('%s MCP versions, transports, access and plugin files as docs/MCP_COMPATIBILITY.md says' % ('PASS' if not bad else 'FAIL (%d)' % bad)); sys.exit(1 if bad else 0)
