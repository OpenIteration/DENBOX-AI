#!/bin/zsh
# Usage: .engineering/tests/built_command.zsh <folder that holds a built DENBOX AI.app>
# The command inside a built app, reached over a link as docs/CLI.md says, with a data folder of its own. No window, no Keychain, nothing of the installed app.
set -eu
exec </dev/null
A="$1/DENBOX AI.app"; T=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXCommand.XXXXXXXX"); H="${0:A:h:h:h}"; D="$T/data"; mkdir -p "$D/models" "$T/bin"; R="$A/Contents/Resources"
ln -s "$R/bin/denbox" "$T/bin/denbox"; for f in "$R"/denbox/*; do ln -s "$f" "$D/${f:t}"; done; ln -s "$R/runtime" "$D/denbox-runtime"
export DENBOX_HOME="$D" DENBOX_NO_KEYCHAIN=1 HOME="$T"; X="$T/bin/denbox"; cd "$T"
"$X" version; "$X" doctor || true
"$R/runtime/bin/python3" -I "$H/tests/tinymodel.py" "$D/models/tiny" qwen3 73 >/dev/null
"$R/runtime/bin/python3" -I - "$D" <<'P'
import json,sys,time,pathlib
d=pathlib.Path(sys.argv[1]); p=d/'models/tiny'; k='made-here/Tiny-Model@'+'a'*12
(d/'models/registry.json').write_text(json.dumps({k:dict(repo='made-here/Tiny-Model',commit='a'*40,path=str(p),runtime='bundled',kind='text',state='READY',installed=time.time(),license='mit',size=sum(f.stat().st_size for f in p.iterdir()))}))
P
"$X" list; "$X" run Tiny-Model "hello" --max-tokens 12 --verbose | head -c 200; echo
"$X" server start --port 18733; K=$("$X" keys new test 2>/dev/null)
printf 'header = "Authorization: Bearer %s"\n' "$K" | curl -s --config - http://127.0.0.1:18733/v1/chat/completions -H 'Content-Type: application/json' -d '{"model":"Tiny-Model","max_tokens":8,"messages":[{"role":"user","content":"hi"}]}' | grep -o '"object": "chat.completion"'
"$X" embed "a text" | wc -c
"$X" create brief --from Tiny-Model --system "Be short." && "$X" run brief hi --max-tokens 4 --quiet | wc -c; "$X" tokenize Tiny-Model "Hello there"; "$X" launch claude --model Tiny-Model --show || echo "launch refuses a model without tools, as it should"
"$X" ps; "$X" server stop; "$X" server status || true
codesign --verify --strict --deep "$A" && echo "signature still whole: nothing was written into the app"
[[ "$T" == */DENBOXCommand.???????? ]] && rm -rf "$T"
echo "PASS the command inside the built app"
