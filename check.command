#!/bin/zsh
set -eu
umask 077
cd "${0:A:h}"
H="$HOME/Library/Application Support/HarborLocal"
P="${DENBOX_PY:-$PWD/build/runtime/bin/python3}"; [[ -x "$P" ]] || P="$H/.venv/bin/python"
"$P" -I - <<'PY'
from pathlib import Path
for path in [*Path('.').glob('*.py'), *Path('tests').glob('*.py')]:
    compile(path.read_bytes(),str(path),'exec')
assert Path('studio.py').read_bytes()==Path('release.py').read_bytes(), "Keep studio.py and release.py synchronized"
assert not Path('built.html').is_symlink(), "Refusing a linked output"
PY
"$P" -I tests/test_names.py
"$P" -I tests/test_store.py
"$P" -I tests/test_attachments.py
"$P" -I tests/test_health.py
"$P" -I tests/test_models.py
"$P" -I tests/test_memory.py
"$P" -I tests/test_chats.py
"$P" -I tests/test_donate.py
"$P" -I tests/test_backup.py
"$P" -I tests/test_erase.py
"$P" -I tests/test_doctor.py
"$P" -I tests/test_own_code.py
"$P" -I tests/test_left_out.py
"$P" -I tests/test_redact.py
"$P" -I tests/test_scan_release.py
"$P" -I tests/test_gpl.py
"$P" -I tests/test_licences.py
"$P" -I tests/test_sources.py
"$P" -I tests/test_cases.py
"$P" -I tests/test_knowledge.py
"$P" -I tests/test_assistants.py
"$P" -I tests/test_compare.py
"$P" -I tests/test_private.py
"$P" -I tests/test_devspace.py
"$P" -I tests/test_agent.py
"$P" -I tests/test_gate.py
"$P" -I tests/test_stop.py
"$P" -I tests/test_goal.py
"$P" -I tests/test_video.py
"$P" -I tests/test_perf.py
"$P" -I tests/test_pages.py
"$P" -I tests/test_voice.py
"$P" -I tests/test_extend.py
"$P" -I tests/test_boundaries.py
"$P" -I tests/test_browse.py
"$P" -I tests/test_control.py
/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc terminal.js tests/test_terminal.js
/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc tests/test_answer_style.js
"$P" -I bundle.py
echo 'Built the development copy only.'
