#!/bin/zsh
# The robot on the start page in the real window, in front: beside a waiting question, during the download, afterwards, without internet; or what he costs.
# order: hidden, shown, lost WebGL2 and other chats in every order; busy: the scenes with a page that hardly gets a turn.
# read: what VoiceOver gets of each page.
# alivewin.zsh scenes|order|read|busy|cost   Models, Hugging Face and answers are made up, the network is shut. DENBOX_RT: runtime with bin/python3. The window comes to the front: nobody should be working on this Mac.
set -eu
umask 077
cd "${0:A:h:h:h}"
export DENBOX_NO_KEYCHAIN=1; RT="${DENBOX_RT:-$PWD/build/runtime}"; D=$(mktemp -d "${TMPDIR:-/tmp}/HarborDev.XXXXXXXX")
echo "Synthetic profile $D"
mkdir "$D"/{fixtures,artifacts,hf-local}
cp -R donate shared samples microphone browser control "$D/"
cp *.py q4run tested.json built.html Harbor.icns tests/* .engineering/tests/alivewin.* .engineering/tests/axread.py "$D/"
[[ -n "${BEFORE:-}" ]] && cp "$BEFORE" "$D/before.html"
ln -s "$RT" "$D/denbox-runtime"; : > "$D/gpu.lock"
cd "$D"; PY=./denbox-runtime/bin/python3
"$PY" -I stage.py
"$PY" -I alivewin.py prepare
[[ "${1:-scenes}" == prepare ]] && exit
exec "$PY" -I alivewin.py "${1:-scenes}"
