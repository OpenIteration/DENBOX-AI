#!/bin/zsh
# Builds the self-contained Python runtime that ships inside DENBOX AI.app, into build/runtime.
# Python comes from python-build-standalone, pinned here by its SHA-256. The packages are exactly the files in runtime.lock and
# runtime-macos14.lock (package/lock.py), from PyPI over HTTPS; the GGUF engine is added by llama.command. Nothing here touches the installed Harbor.
set -eu
cd "${0:A:h:h}"
TAG=20261211; PY=3.12.16
NAME="cpython-$PY+$TAG-aarch64-apple-darwin-install_only.tar.gz"
WANT=d23c2f686408b109ed02e3ad3aa23cbd7dcc2da2cc98b52a7992f1b368a74d97   # from the release's SHA256SUMS and the digest GitHub gives for this file, the same on 2026-12-23
URL="https://github.com/astral-sh/python-build-standalone/releases/download/$TAG"
C="build/cache"; R="build/runtime"; mkdir -p "$C"
[[ -f "$C/$NAME" ]] || curl -fsSL --proto '=https' -o "$C/$NAME.part" "$URL/$NAME" && [[ -f "$C/$NAME" ]] || mv "$C/$NAME.part" "$C/$NAME"
GOT=$(shasum -a 256 "$C/$NAME" | cut -d' ' -f1)
[[ "$WANT" == "$GOT" ]] || { echo "The Python download does not match its pinned checksum"; rm -f "$C/$NAME"; exit 1 }
rm -rf "$R"; mkdir -p "$R"; tar -xzf "$C/$NAME" -C "$R" --strip-components 1
# Only the listed files: another file, or a package without a hash, is refused. Nothing is brought along (--no-deps) and nothing is built here.
SP="$R/lib/python3.12/site-packages"
PIP=("$R/bin/python3" -I -m pip install --no-cache-dir --disable-pip-version-check -q --require-hashes --no-deps --only-binary=:all:)
"${PIP[@]}" -r package/runtime.lock
# MLX is offered for several macOS versions. The app takes the files for macOS 14, the oldest version it supports, whatever macOS builds it.
"${PIP[@]}" --platform macosx_14_0_arm64 --python-version 3.12 --implementation cp --abi cp312 --target "$SP" -r package/runtime-macos14.lock
"$R/bin/python3" -I package/lock.py runtime
TOO_NEW=$(grep -l "macosx_1[5-9]\|macosx_2[0-9]" "$SP"/*.dist-info/WHEEL || true)
[[ -z "$TOO_NEW" ]] || { echo "Built for a newer macOS than 14: $TOO_NEW"; exit 1 }
# Remove what is only needed to build or test, never to run.
find "$R" -type d \( -name __pycache__ -o -name tests -o -name test \) -prune -exec rm -rf {} + 2>/dev/null || true
rm -rf "$R/include" "$R/share/man" "$R/lib/python3.12/idlelib" "$R/lib/python3.12/tkinter" "$R/lib/python3.12/turtledemo"
# Left out on purpose: licences/index.json ("left_out") names each part and why, docs/DEPENDENCIES.md explains it. OpenCV is not installed at all (LEFT_OUT in package/lock.py).
# Then the build stops at any program code whose origin and licence nobody has looked at (licences/origins.json).
"$R/bin/python3" -I package/origins.py remove "$R"
[[ -z "$(print -r -- "$SP"/{cv2,opencv*,reportlab/fonts,mlx_audio/{ui,v2a,sts,stt,tts,codec},scipy/odr,scipy/.dylibs,mlx_vlm/models/{d1*,yolo11*,sam3*,indic_ocr,fastvlm,depth_pro_2,moondream*,jina_vlm,kimi_k*},*/models/sapiens2,*/models/tipsv2_dpt,transformers/models/[b-z]*/modeling_*}(N))" ]] || { echo "A part that must be left out is still in the runtime"; exit 1 }
"$R/bin/python3" -I package/origins.py check "$R" || { echo "The runtime holds program code of unknown origin (above). Nothing may ship with it."; exit 1 }
"$R/bin/python3" -I package/gpl.py "$R" || { echo "The runtime holds something under the GPL (above). Nothing may ship with it."; exit 1 }
"$R/bin/python3" -I -m pip list --format=freeze >"$R/RUNTIME-VERSIONS.txt"
{ "$R/bin/python3" -I package/lock.py licences; "$R/bin/python3" -I -c 'import importlib.metadata as m; print("pip==%s\tMIT" % m.version("pip"))' } >"$R/RUNTIME-LICENSES.txt"
# The GGUF engine (llama.cpp with Metal), pinned the same way.
package/llama.command "$R"
echo "Built $R ($(du -sh "$R" | cut -f1)); Python $PY from $NAME, checksum $GOT"
