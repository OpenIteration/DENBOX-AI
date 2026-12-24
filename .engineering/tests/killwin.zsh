#!/bin/zsh
# The app ended by force in the middle of its work, in the REAL window. SIMULATED: the engines (killwin.py). Needs only build/runtime. DENBOX_SHOTS=folder keeps the pictures.
set -eu
umask 077
export DENBOX_NO_KEYCHAIN=1
cd "${0:A:h:h:h}"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX"); D=${D:A}
echo "Synthetic profile $D"
mkdir -p "$D"/{fixtures,artifacts,hf-local}
cp -R donate microphone browser control shared "$D/"
cp *.py q4run built.html Harbor.icns tests/*(.) .engineering/tests/killwin.* "$D/"
ln -s "$PWD/build/runtime" "$D/denbox-runtime"; touch "$D/gpu.lock"
PY="$PWD/build/runtime/bin/python3"; cd "$D"; bad=0
"$PY" -I stage.py; "$PY" -IB killwin.py || bad=1
[[ -z "${DENBOX_SHOTS:-}" ]] || { mkdir -p "$DENBOX_SHOTS"; cp "$D"/*.png "$DENBOX_SHOTS/" }
exit $bad
