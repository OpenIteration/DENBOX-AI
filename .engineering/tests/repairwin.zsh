#!/bin/zsh
# Repairs in the REAL window with real key presses sent to this window only: preview, Cancel, repair, undo, a full disk, the app ended by force
# in the middle, twice in a row. SIMULATED: the model worker, and what macOS says about permissions (repairwin.py). Nothing of macOS is asked or
# changed. Needs only build/runtime. DENBOX_SHOTS=folder keeps the pictures.
set -eu
umask 077
export DENBOX_NO_KEYCHAIN=1
cd "${0:A:h:h:h}"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX"); D=${D:A}
echo "Synthetic profile $D"
mkdir -p "$D"/{fixtures,artifacts,hf-local}
cp -R donate microphone browser control "$D/"
cp *.py q4run built.html Harbor.icns tests/*(.) .engineering/tests/repairwin.* "$D/"
ln -s "$PWD/build/runtime" "$D/denbox-runtime"; touch "$D/gpu.lock"
PY="$PWD/build/runtime/bin/python3"; cd "$D"; bad=0
"$PY" -I stage.py; "$PY" -IB repairwin.py || bad=1
[[ -z "${DENBOX_SHOTS:-}" ]] || { mkdir -p "$DENBOX_SHOTS"; cp "$D"/repair-*.png(N) "$DENBOX_SHOTS/" }
exit $bad
