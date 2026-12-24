#!/bin/zsh
# Measures the way a question takes through the REAL app: start of the window, Send to first text, whole answer, memory of the engine, Stop. With the
# real llama.cpp engine and a real model, so take the GPU lock first. DENBOX_GGUF=<a small .gguf file on this Mac>. DENBOX_TRACE=<new .json file>.
# DENBOX_ROUNDS (6), DENBOX_PATIENCE (seconds to wait for a quiet Mac before each run, 20). Not a pass/fail test of speed: trace.py says what counts.
set -eu
umask 077
: "${DENBOX_GGUF:?}" "${DENBOX_TRACE:?}"
export DENBOX_NO_KEYCHAIN=1 DENBOX_COMMIT=$(git -C "${0:A:h}" rev-parse HEAD) DENBOX_CHANGED=$(git -C "${0:A:h}" status --porcelain | wc -l | tr -d ' ')
cd "${0:A:h:h:h}"
D=$(mktemp -d "${TMPDIR:-/tmp}/DENBOXReview.XXXXXXXX"); D=${D:A}
echo "Synthetic profile $D"
mkdir -p "$D"/{fixtures,artifacts,hf-local,A,models}
cp -R donate microphone browser control shared "$D/"
cp *.py q4run built.html Harbor.icns tests/*(.) .engineering/tests/trace.* "$D/"
ln -s "$PWD/build/runtime" "$D/denbox-runtime"; touch "$D/gpu.lock"
cp -c "$DENBOX_GGUF" "$D/A/"
PY="$PWD/build/runtime/bin/python3"; cd "$D"
"$PY" -I stage.py; "$PY" -IB trace.py "$DENBOX_TRACE"
