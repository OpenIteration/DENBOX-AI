#!/bin/zsh
# The corrections of 0.16.1 in the REAL window: a cloud model and what a chat gives it, a model folder with its own program code, and what
# "Remove data" names. SIMULATED: the token, the model and its answers. The app's network is cut off and the Keychain is not opened. Needs only build/runtime. DENBOX_SHOTS=folder keeps the pictures.
set -eu
umask 077
cd "${0:A:h:h:h}"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX"); D=${D:A}
echo "Synthetic profile $D"
mkdir "$D"/{fixtures,artifacts,hf-local}
cp -R donate microphone browser control "$D/"
cp *.py q4run built.html Harbor.icns tests/*(.) .engineering/tests/cloudwin.* "$D/"
ln -s "$PWD/build/runtime" "$D/denbox-runtime"; touch "$D/gpu.lock"
PY="$PWD/build/runtime/bin/python3"; cd "$D"; bad=0
"$PY" -I stage.py; "$PY" -IB cloudwin.py || bad=1
[[ -z "${DENBOX_SHOTS:-}" ]] || { mkdir -p "$DENBOX_SHOTS"; cp "$D"/*.png "$DENBOX_SHOTS/" }
exit $bad
