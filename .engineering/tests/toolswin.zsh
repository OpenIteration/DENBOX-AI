#!/bin/zsh
# Connections, skills, plugins and their versions in the REAL window. SIMULATED: the model (tests/standin.py), the servers and the plugins.
# Needs only build/runtime. Uses no Keychain, network, model or data of this Mac. DENBOX_SHOTS=folder keeps the pictures.
set -eu
umask 077
export DENBOX_NO_KEYCHAIN=1
cd "${0:A:h:h:h}"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX"); D=${D:A}
echo "Synthetic profile $D"
PY="$PWD/build/runtime/bin/python3"
for n in tools plugins; do
  mkdir -p "$D/$n"/{fixtures,artifacts,hf-local}
  cp -R donate microphone browser control "$D/$n/"; [[ ! -d samples ]] || cp -R samples "$D/$n/"
  cp *.py q4run built.html Harbor.icns tests/*(.) .engineering/tests/pluginswin.* "$D/$n/"
  ln -s "$PWD/build/runtime" "$D/$n/denbox-runtime"; touch "$D/$n/gpu.lock"
done
bad=0
( cd "$D/tools"; "$PY" -I stage.py; "$PY" -IB verify_tools.py simulated ) || bad=1
( cd "$D/plugins"; "$PY" -I stage.py; "$PY" -IB pluginswin.py ) || bad=1
[[ -z "${DENBOX_SHOTS:-}" ]] || { mkdir -p "$DENBOX_SHOTS"; cp "$D"/*/*.png "$DENBOX_SHOTS/" }
exit $bad
