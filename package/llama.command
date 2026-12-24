#!/bin/zsh
# Adds the GGUF engine to the runtime that ships inside DENBOX AI.app: llama-server with Metal, built here from the source of the official
# llama.cpp release, unchanged, with llama.cpp's own options. The published program holds llama.cpp's web page (about 300 files, with npm packages,
# fonts and brand files under licences of their own) and BoringSSL. DENBOX AI uses neither: it talks to the server on this Mac only.
# Called by package/runtime.command; can be run alone to add it to a finished runtime. Usage: package/llama.command [runtime folder]
# Both downloads are pinned here by size and SHA-256. To move to another release, change them together, then update GGUF_ARCHS and GGUF_TYPES in
# doctor.py, licences/index.json and docs/DEPENDENCIES.md (this script compares the first two with the engine).
set -eu
umask 022
cd "${0:A:h:h}"
VERSION=1.2.0; TAG=b13368; COMMIT=7b923e60af99239b876f33c192b736623ab573cf   # release v1.2.0 of 2026-12-16 publishes its programs as b13368: the same commit
NAME="llama.cpp-$VERSION.tar.gz"; SIZE=41286370
WANT=37b7738ab4410424bc0534720c39b9cfd0157f2ee99f971b2428f512c386f895
URL="https://codeload.github.com/ggml-org/llama.cpp/tar.gz/refs/tags/v$VERSION"
# Two sources that do not depend on each other. Size and SHA-256 are those that MacPorts pins for this archive (llm/llama.cpp/Portfile in
# github.com/macports/macports-ports, read on 2026-12-23); GitHub gives none. TREE is what git calls the files of this commit: GitHub (signed commit)
# and Software Heritage (archive.softwareheritage.org) both name it. package/engine.py computes it from the archive.
TREE=a9bae5759585c4ddb18a0978dbae7bb74018ecb4
# The build tool, from PyPI. Used on the build machine only and not part of the app.
CMAKE=cmake-4.5.1-py3-none-macosx_10_10_universal2.whl; CMAKE_SIZE=56761098
CMAKE_WANT=0186dbbe478778bf84be5285ae3ed7efdf16cd7956aa10b150b52d3d3846c853
C="$PWD/build/cache"; R="${1:-build/runtime}"; R="${R:A}"; D="$R/llama"; mkdir -p "$C"
[[ -d "$R" ]] || { echo "No runtime at $R: run package/runtime.command first"; exit 1 }
PY="$R/bin/python3"; [[ -x "$PY" ]] || PY="$PWD/build/runtime/bin/python3"
matches() { [[ -f "$1" && "$(stat -f %z "$1")" == "$2" && "$(shasum -a 256 "$1" | cut -d' ' -f1)" == "$3" ]] }
if ! matches "$C/$NAME" $SIZE $WANT; then
  curl -fsSL --proto '=https' -o "$C/$NAME.part" "$URL" && mv "$C/$NAME.part" "$C/$NAME"
  matches "$C/$NAME" $SIZE $WANT || { echo "The llama.cpp source is $(stat -f %z "$C/$NAME") bytes with SHA-256 $(shasum -a 256 "$C/$NAME" | cut -d' ' -f1), pinned are $SIZE and $WANT"; rm -f "$C/$NAME"; exit 1 }
fi
GOT=$("$PY" -I package/engine.py tree "$C/$NAME"); [[ "$GOT" == "$TREE" ]] || { echo "The files in the llama.cpp source are not those of commit $COMMIT: tree $GOT, not $TREE"; exit 1 }
echo "llama.cpp source: $SIZE bytes, SHA-256 $WANT (as MacPorts pins it), git tree $TREE (as GitHub and Software Heritage name it)"
if ! matches "$C/$CMAKE" $CMAKE_SIZE $CMAKE_WANT; then
  "$PY" -I -m pip download -q --disable-pip-version-check --no-deps --require-hashes --only-binary=:all: --platform macosx_11_0_universal2 -d "$C" -r =(print -r -- "cmake==${${CMAKE#cmake-}%%-*} --hash=sha256:$CMAKE_WANT")
  matches "$C/$CMAKE" $CMAKE_SIZE $CMAKE_WANT || { echo "The cmake download does not match its pinned size and checksum"; rm -f "$C/$CMAKE"; exit 1 }
fi
T=$(mktemp -d "${TMPDIR:-/tmp}/DenboxLlama.XXXXXXXX"); T="${T:A}"; trap 'rm -rf "$T"' EXIT
mkdir "$T/llama.cpp" "$T/tool"; tar -xzf "$C/$NAME" -C "$T/llama.cpp" --strip-components 1; unzip -q "$C/$CMAKE" -d "$T/tool"
chmod -R u+rwX "$T/tool"; MAKE=$(print -r -- "$T"/tool/cmake/data/bin/cmake(N) "$T"/tool/cmake/data/CMake.app/Contents/bin/cmake(N)); chmod 755 "${MAKE%% *}"; MAKE="${MAKE%% *}"
# UI, PREBUILT_UI: no web page, neither built nor fetched. OPENSSL, BORINGSSL: no TLS. NATIVE off and the ARM level: what every Mac with Apple silicon has,
# whatever Mac builds it. RPC, CONNECT, APP: other programs of llama.cpp. SUBPROCESS off: the server cannot start programs. IS_DEV off: it is the release. EMBED: the Metal code goes in as text, and the Mac that runs it compiles it.
SAME="-ffile-prefix-map=$T=/build"   # the name of the folder it was built in stays out of the files
OPTIONS=(-DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_ARCHITECTURES=arm64 -DCMAKE_OSX_DEPLOYMENT_TARGET=14.0 -DCMAKE_INSTALL_RPATH=@loader_path -DCMAKE_BUILD_WITH_INSTALL_RPATH=ON
  -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF -DLLAMA_OPENSSL=OFF -DLLAMA_BUILD_BORINGSSL=OFF -DLLAMA_BUILD_LIBRESSL=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF
  -DLLAMA_BUILD_APP=OFF -DLLAMA_CONNECT=OFF -DLLAMA_SUBPROCESS=OFF -DLLAMA_BUILD_IS_DEV=OFF -DLLAMA_BUILD_NUMBER=${TAG#b} -DLLAMA_BUILD_COMMIT=${COMMIT[1,9]} -DGGML_METAL_EMBED_LIBRARY=ON -DGGML_NATIVE=OFF
  -DGGML_CPU_ARM_ARCH=armv8.2-a+dotprod+fp16 -DGGML_RPC=OFF -DGGML_CCACHE=OFF -DGGML_OPENMP=OFF)
for l in C CXX OBJC ASM; do OPTIONS+=("-DCMAKE_${l}_FLAGS=$SAME"); done
# An empty environment, so that nothing else on this Mac is found or used, and no network: whatever tried to fetch something would fail.
quiet() { env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$T" TMPDIR="$T" LC_ALL=C ZERO_AR_DATE=1 /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' "$@" >>"$T/build.log" 2>&1 || { tail -40 "$T/build.log"; echo "llama.cpp could not be built"; exit 1 } }
quiet "$MAKE" -S "$T/llama.cpp" -B "$T/out" -G "Unix Makefiles" "${OPTIONS[@]}"
quiet "$MAKE" --build "$T/out" --target llama-server -j "${DENBOX_JOBS:-$(sysctl -n hw.ncpu)}"
grep -q "building without an embedded UI" "$T/build.log" && ! grep -q "define LLAMA_UI_HAS_ASSETS" "$T/out/ui/apps/chat/ui.h" || { echo "The build took a web page in"; exit 1 }
# Every foreign part that was compiled in has its licence text here, or the build stops and names all that are missing.
"$PY" -I package/engine.py parts "$T/llama.cpp" "$T/out" >"$T/parts.txt" || { cat "$T/parts.txt"; exit 1 }
[[ -z "${DENBOX_TELL:-}" ]] || { print -r -- "cmake options: ${OPTIONS[*]//$T/<folder>}"; cat "$T/parts.txt" }
# Only the server and the libraries it links to, under the names they are linked by.
rm -rf "$D"; mkdir -p "$D"; cp "$T/llama.cpp/LICENSE" "$D/LICENSE"
for f in llama-server libllama-server-impl.dylib lib{llama-common,mtmd,llama,ggml,ggml-base,ggml-cpu,ggml-blas,ggml-metal}.1.dylib; do cp -L "$T/out/bin/$f" "$D/$f"; /usr/bin/strip -x "$D/$f" 2>/dev/null; codesign --force --sign - "$D/$f" 2>/dev/null; done
chmod 755 "$D/llama-server"
# Nothing of the page, of BoringSSL or of this folder is in the finished files. In the published program each of the first four is found.
for w in '_app/immutable' 'LlamaSans' 'LlamaMono' 'BoringSSL' 'llama-brand' 'CC-BY-NC' "$T" "$PWD"; do
  FOUND=$(/usr/bin/grep -lF -- "$w" "$D"/* || true); [[ -z "$FOUND" ]] || { echo "“$w” is in $FOUND"; exit 1 }
done
for f in "$D/llama-server" "$D"/*.dylib; do
  [[ "$(/usr/bin/lipo -archs "$f")" == arm64 ]] || { echo "Not an Apple silicon file: $f"; exit 1 }
  MIN=$(xcrun vtool -show-build "$f" | awk '/minos/{print $2}')
  [[ -n "$MIN" ]] && (( ${MIN%%.*} <= 14 )) || { echo "Built for a newer macOS than 14: $f ($MIN)"; exit 1 }
  # Everything it links to is either beside it or part of macOS.
  otool -L "$f" | awk 'NR>1{print $1}' | while IFS= read -r l; do
    [[ "$l" == /usr/lib/* || "$l" == /System/Library/* || -f "$D/${l#@rpath/}" ]] || { echo "$f needs $l, which is not beside it"; exit 1 }
  done
done
cmp -s "$D/LICENSE" vendor/llama.license || { echo "The licence of llama.cpp changed. Read it, then update vendor/llama.license."; exit 1 }
# It must start by itself, with an empty environment, and be the pinned build.
OUT=$(env -i "$D/llama-server" --version 2>&1)
[[ "$OUT" == *"build ${TAG#b},"* ]] || { echo "llama-server did not start or is another build: $OUT"; exit 1 }
# What doctor.py says this engine reads is asked from the engine itself: its number types, and the architectures it names.
"$PY" -I - "$D" <<'PYTHON'
import ctypes, pathlib, runpy, sys
doctor = runpy.run_path('doctor.py'); here = pathlib.Path(sys.argv[1]).resolve()
base = ctypes.CDLL(str(here / 'libggml-base.1.dylib')); base.ggml_blck_size.restype = ctypes.c_int64; base.ggml_type_size.restype = ctypes.c_size_t; base.ggml_type_name.restype = ctypes.c_char_p
real = {i: ((base.ggml_type_name(i) or b'').decode().upper(), base.ggml_blck_size(i), base.ggml_type_size(i)) for i in range(144) if base.ggml_type_size(i)}
named = (here / 'libllama.1.dylib').read_bytes()
gone = sorted(n for n in doctor['GGUF_ARCHS'] | doctor['GGUF_NOT_CHAT'] if b'\0' + n.encode() + b'\0' not in named)
if real != doctor['GGUF_TYPES'] or gone: sys.exit('doctor.py does not match this llama.cpp: %s %s' % (sorted(set(real.items()) ^ set(doctor['GGUF_TYPES'].items())), gone))
PYTHON
# The version names the tools too: a test result counts only for the build it was made with (tested.py), and another compiler makes another one.
print -r -- "llama.cpp $VERSION ($TAG), own build of $NAME, SHA-256 $WANT, made with $(xcrun clang --version | head -1), macOS SDK $(xcrun --show-sdk-version)" >"$D/VERSION"
"$PY" -I package/engine.py own "$D" || { echo "The engine folder is not what this script makes"; exit 1 }
for f line in RUNTIME-VERSIONS.txt "llama.cpp==$VERSION ($TAG)" RUNTIME-LICENSES.txt $'llama.cpp=='"$VERSION ($TAG)"$'\tMIT (llama/LICENSE)'; do
  { grep -v '^llama.cpp==' "$R/$f" 2>/dev/null || true; print -r -- "$line" } >"$T/$f" && cp "$T/$f" "$R/$f"
done
echo "Added $D ($(du -sh "$D" | cut -f1)): llama.cpp $VERSION ($TAG), built from $NAME without web page and TLS"
