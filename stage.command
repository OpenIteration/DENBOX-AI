#!/bin/zsh
set -eu
umask 077
cd "${0:A:h}"
[[ "${DENBOX_CHECKED:-}" == 1 ]] || ./check.command   # DENBOX_CHECKED=1: check.command has just passed on this very state, so the window does not have to wait for it
[[ "${1:-preview}" == preview ]] || export DENBOX_NO_KEYCHAIN=1   # tests use a throwaway keychain or none
H="$HOME/Library/Application Support/HarborLocal"
D=$(mktemp -d "${TMPDIR:-/tmp}/HarborDev.XXXXXXXX")
echo "Disposable development directory: $D"
mkdir "$D/fixtures" "$D/artifacts" "$D/hf-local"
cp -R donate shared "$D/"
cp -R samples "$D/samples"
cp -R microphone "$D/microphone"
cp -R browser "$D/browser"
cp -R control "$D/control"
cp fixtures/legal/* "$D/fixtures/"
cp *.py q4run q4.json tested.json built.html Harbor.icns tests/*(.) "$D/"   # files only: the fixtures in tests/linked are for the tests of linked documents, and tests/scene is for the workspace on its own; its code is in built.html
R="$PWD/build/runtime"; [[ -x "$R/bin/python3" ]] || { echo "Build the runtime first: package/runtime.command"; exit 1 }
ln -s "$R" "$D/denbox-runtime"
"$R/bin/python3" -I tests/make_tram_fixture.py "$D/fixtures/Harbor-31.pdf"
if [[ "${1:-}" == (fresh|newcomer|servers|firstrun|easyreal|workreal) ]]; then
  # A new customer: no Harbor runtime, no oMLX, no model, no optional engines. Only the app and its own runtime.
  rm -f "$D/q4.json"; : >"$D/gpu.lock"
else
  for asset in .venv image video speech oMLX.app flux ltx gemma whisper Qwen4-35B-A3B-Uncensored-MLX-oQ4e-MTP gpu.lock; do
    test -e "$H/$asset"
    ln -s "$H/$asset" "$D/$asset"
  done
fi
PY=./denbox-runtime/bin/python3
cd "$D"
case "${1:-preview}" in
 chats) "$PY" -I stage.py
        exec "$PY" -I verify_chats.py ;;
 tools) "$PY" -I stage.py
        exec "$PY" -I verify_tools.py ;;
 support) "$PY" -I stage.py
        exec "$PY" -I verify_support.py ;;
 health) "$PY" -I stage.py
        exec "$PY" -I verify_health.py ;;
 fresh) "$PY" -I stage.py
        exec "$PY" -I verify_fresh.py ;;
 newcomer) "$PY" -I stage.py
        exec "$PY" -I verify_fresh.py newcomer ;;
 firstrun) "$PY" -I stage.py
        exec "$PY" -I verify_firstrun.py ;;
 workreal) "$PY" -I stage.py
        exec "$PY" -I verify_workreal.py ;;
 easyreal) "$PY" -I stage.py
        exec "$PY" -I verify_easyreal.py ;;
 servers) "$PY" -I stage.py
        exec "$PY" -I verify_servers.py ;;
 attach) "$PY" -I stage.py
        exec "$PY" -I verify_attach.py ;;
 away) "$PY" -I stage.py
       exec "$PY" -I verify_away.py ;;
 voice) "$PY" -I stage.py
        exec "$PY" -I verify_voice.py ;;
 more) "$PY" -I stage.py
       exec "$PY" -I verify_more.py ;;
 agent) "$PY" -I stage.py
        exec "$PY" -I verify_agent.py ;;
 code) "$PY" -I stage.py
       exec "$PY" -I verify_code.py ;;
 knowledge) "$PY" -I stage.py
        exec "$PY" -I verify_knowledge.py ;;
 assistants) "$PY" -I stage.py
        exec "$PY" -I verify_assistants.py ;;
 compare) "$PY" -I stage.py
        exec "$PY" -I verify_compare.py ;;
 legal) "$PY" -I stage.py
        exec "$PY" -I verify_legal.py ;;
 picture) "$PY" -I stage.py
        exec "$PY" -I verify_makingreal.py ;;
 doctor) "$PY" -I stage.py
        exec "$PY" -I verify_doctor.py ;;
 erase) "$PY" -I stage.py
        exec "$PY" -I verify_erase.py ;;
 backup) "$PY" -I stage.py
        exec "$PY" -I verify_backup.py ;;
 verify) "$PY" -I stage.py
         exec "$PY" -I verify.py ;;
 preview) exec "$PY" -I release.py ;;
 smoke) "$PY" -I stage.py
        "$PY" -I stageapp.py keyboard.html x | tee smoke.log
        grep -Fxq '[true,true,true,true,true]' smoke.log ;;
 *) echo 'Use preview, newcomer (offline, downloads nothing), firstrun (the first start with stand-ins, downloads nothing), fresh (downloads a 3 GB model), smoke, verify, backup, chats, code, agent, more, voice, tools, away, knowledge, assistants, compare, servers or legal'; exit 2 ;;
esac
