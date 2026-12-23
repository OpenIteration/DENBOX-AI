#!/bin/zsh
# Adds the GGUF engine to the runtime that ships inside DENBOX AI.app: llama-server with Metal, from the official
# llama.cpp release, as published. Called by package/runtime.command; can be run alone to add it to a finished runtime.
# Usage: package/llama.command [runtime folder]
# The tag, asset, size and SHA-256 are pinned here. To move to another release, change them together, then update
# GGUF_ARCHS and GGUF_TYPES in doctor.py and docs/DEPENDENCIES.md (this script compares both with the engine).
set -eu
cd "${0:A:h:h}"
VERSION=1.2.0; TAG=b13368   # release v1.2.0 of 2026-12-16 publishes its binaries as b13368: both are commit 7b923e60af99
NAME="llama-$TAG-bin-macos-arm64.tar.gz"; SIZE=17629551
WANT=615d610946ca893197d29d6fe4fced29db4a65aafc06c6883617902cdf8b066c   # as GitHub publishes it for this asset
URL="https://github.com/ggml-org/llama.cpp/releases/download/$TAG"
C="build/cache"; R="${1:-build/runtime}"; D="$R/llama"; mkdir -p "$C"
[[ -d "$R" ]] || { echo "No runtime at $R: run package/runtime.command first"; exit 1 }
[[ -f "$C/$NAME" ]] || { curl -fsSL --proto '=https' --max-filesize $SIZE -o "$C/$NAME.part" "$URL/$NAME" && mv "$C/$NAME.part" "$C/$NAME" }
GOT=$(shasum -a 256 "$C/$NAME" | cut -d' ' -f1)
[[ "$(stat -f %z "$C/$NAME")" == $SIZE && "$GOT" == $WANT ]] || { echo "The llama.cpp download does not match its pinned size and checksum"; rm -f "$C/$NAME"; exit 1 }
T=$(mktemp -d "${TMPDIR:-/tmp}/DenboxLlama.XXXXXXXX"); trap 'rm -rf "$T"' EXIT
tar -xzf "$C/$NAME" -C "$T" --strip-components 1
# Only the server and the libraries it links to, under the names they are linked by. The other programs stay out.
rm -rf "$D"; mkdir -p "$D"
for f in llama-server LICENSE libllama-server-impl.dylib lib{llama-common,mtmd,llama,ggml,ggml-base,ggml-cpu,ggml-blas,ggml-metal,ggml-rpc}.1.dylib; do cp -L "$T/$f" "$D/$f"; done
chmod 755 "$D/llama-server"
for f in "$D/llama-server" "$D"/*.dylib; do
  [[ "$(/usr/bin/lipo -archs "$f")" == arm64 ]] || { echo "Not an Apple silicon file: $f"; exit 1 }
  MIN=$(xcrun vtool -show-build "$f" | awk '/minos/{print $2}')
  [[ -n "$MIN" ]] && (( ${MIN%%.*} <= 14 )) || { echo "Built for a newer macOS than 14: $f ($MIN)"; exit 1 }
  # Everything it links to is either beside it or part of macOS.
  otool -L "$f" | awk 'NR>1{print $1}' | while IFS= read -r l; do
    [[ "$l" == /usr/lib/* || "$l" == /System/Library/* || -f "$D/${l#@rpath/}" ]] || { echo "$f needs $l, which is not in the release"; exit 1 }
  done
done
cmp -s "$D/LICENSE" vendor/llama.license || { echo "The licence of llama.cpp changed. Read it, then update vendor/llama.license."; exit 1 }
# It must start by itself, with an empty environment, and be the pinned build.
OUT=$(env -i "$D/llama-server" --version 2>&1)
[[ "$OUT" == *"build ${TAG#b},"* ]] || { echo "llama-server did not start or is another build: $OUT"; exit 1 }
# What doctor.py says this engine reads is asked from the engine itself: its number types, and the architectures it names.
PY="$R/bin/python3"; [[ -x "$PY" ]] || PY="$PWD/build/runtime/bin/python3"
"$PY" -I - "$D" <<'PYTHON'
import ctypes, pathlib, runpy, sys
doctor = runpy.run_path('doctor.py'); here = pathlib.Path(sys.argv[1]).resolve()
base = ctypes.CDLL(str(here / 'libggml-base.1.dylib')); base.ggml_blck_size.restype = ctypes.c_int64; base.ggml_type_size.restype = ctypes.c_size_t; base.ggml_type_name.restype = ctypes.c_char_p
real = {i: ((base.ggml_type_name(i) or b'').decode().upper(), base.ggml_blck_size(i), base.ggml_type_size(i)) for i in range(144) if base.ggml_type_size(i)}
named = (here / 'libllama.1.dylib').read_bytes()
gone = sorted(n for n in doctor['GGUF_ARCHS'] | doctor['GGUF_NOT_CHAT'] if b'\0' + n.encode() + b'\0' not in named)
if real != doctor['GGUF_TYPES'] or gone: sys.exit('doctor.py does not match this llama.cpp: %s %s' % (sorted(set(real.items()) ^ set(doctor['GGUF_TYPES'].items())), gone))
PYTHON
print -r -- "llama.cpp $VERSION ($TAG), $NAME, SHA-256 $WANT" >"$D/VERSION"
for f line in RUNTIME-VERSIONS.txt "llama.cpp==$VERSION ($TAG)" RUNTIME-LICENSES.txt $'llama.cpp=='"$VERSION ($TAG)"$'\tMIT (llama/LICENSE)'; do
  { grep -v '^llama.cpp==' "$R/$f" 2>/dev/null || true; print -r -- "$line" } >"$T/$f" && cp "$T/$f" "$R/$f"
done
echo "Added $D ($(du -sh "$D" | cut -f1)): llama.cpp $VERSION ($TAG), checksum $GOT"
