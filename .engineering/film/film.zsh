#!/bin/zsh
# film.zsh OUTFOLDER RECORDER [STOP_AFTER_MS]: one take of DENBOX's window and the made-up app Garden Notes, side by side.
# REAL: the window, Help, the questions, the helper DENBOX Control, what happens in the made-up app, what DENBOX saw afterwards, and Stop.
# SIMULATED: the AI model. A fixed script asks for the steps. The person is a script too, which presses the page's own buttons.
# FILM_APP=/a/new/folder: where the made-up app is put for the take, because the first question shows its place. Afterwards it moves to the throwaway folder.
# Throwaway profile, its own HOME, no Keychain. The helper has the macOS permissions of the program that starts this.
set -eu
umask 077
OUT="${1:A}"; REC="${2:A}"; STOP="${3:-550}"
cd "${0:A:h:h:h}"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX")
mkdir "$D"/{fixtures,artifacts,hf-local,saved,appbox}
cp -R donate microphone browser control "$D/"
cp *.py q4run built.html Harbor.icns tests/* .engineering/film/* "$D/"
ln -s "$PWD/build/runtime" "$D/denbox-runtime"
PY="$PWD/build/runtime/bin/python3"
cd "$D"
touch gpu.lock
"$PY" -I stage.py
exec "$PY" -IB film.py "$OUT" "$REC" "$STOP"
