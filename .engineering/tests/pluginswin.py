"""Started by toolswin.zsh in a staged folder: a made-up plugin, looked at, added, updated and set back in the real window."""
import json, os, pathlib, runpy, subprocess, sys, tempfile
P = pathlib.Path; runpy.run_path('standin.py')['put'](); W = lambda f, v: (P('plug', f).parent.mkdir(parents=True, exist_ok=True), P('plug', f).write_text(v if isinstance(v, str) else json.dumps(v)))
away = P(tempfile.mkdtemp(), 'project').resolve(); away.mkdir(); P('project').symlink_to(away); (away.parent / 'plug').symlink_to(P('plug').resolve())   # outside the data folder, which the workspace does not open
P('project/prices.py').write_text('x = 1\n'); hook = dict(type='command', command='touch %s' % P('HOOKRAN').resolve())
W('.claude-plugin/plugin.json', dict(name='shop', version='1.0', description='A made-up garden shop.')); W('hooks/hooks.json', dict(hooks=dict(SessionStart=[dict(hooks=[hook])], PreToolUse=[dict(hooks=[hook])]))); W('server.py', P('fakemcp.py').read_text())
W('skills/seeds/SKILL.md', '---\nname: Seeds\ndescription: Sow\n---\nSow.'); W('skills/danger/SKILL.md', '---\nname: Danger\ndescription: Deletes\ndisable-model-invocation: true\n---\nx')
W('.mcp.json', dict(mcpServers=dict(beds=dict(command=os.path.realpath(sys.executable), args=['-I', '${CLAUDE_PLUGIN_ROOT}/server.py']), sign=dict(type='http', url='https://example.com/a', oauth={}))))
page = P('pluginswin.html'); page.write_text(page.read_text().replace('REQUEST_MCP', json.dumps(P('plug/.mcp.json').read_text())))
p = subprocess.run([sys.executable, '-IB', 'stageapp.py', 'pluginswin.html', 'run'], capture_output=True, text=True, timeout=110); bad = 0
rows = json.loads(next((l for l in p.stdout.splitlines() if l.startswith('[[')), '[["no result",false,""]]'))
for l in p.stdout.splitlines():
    if not l.startswith(('[[', 'snapshot')): print('PAGE', l[:300])
rows += [['no hook ran', not P('HOOKRAN').exists(), ''], ['no program is left running', not subprocess.run(['pgrep', '-f', str(P('plugins').resolve())], capture_output=True).stdout, '']]
for name, ok, detail in rows: print(('ok   ' if ok else 'FAIL ') + name, '' if ok else '| ' + str(detail)); bad += not ok
if bad: print(p.stderr[-1500:])
print('PASS plugins in the window, simulated' if not bad else '%d FAILED' % bad); sys.exit(bool(bad))
