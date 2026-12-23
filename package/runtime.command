#!/bin/zsh
# Builds the self-contained Python runtime that ships inside DENBOX AI.app, into build/runtime.
# Python comes from python-build-standalone (checked against its published SHA-256); packages are the exact
# versions in runtime-requirements.txt from PyPI over HTTPS; the GGUF engine is added by llama.command. Nothing here touches the installed Harbor.
set -eu
cd "${0:A:h:h}"
TAG=20261211; PY=3.12.16
NAME="cpython-$PY+$TAG-aarch64-apple-darwin-install_only.tar.gz"
URL="https://github.com/astral-sh/python-build-standalone/releases/download/$TAG"
C="build/cache"; R="build/runtime"; mkdir -p "$C"
[[ -f "$C/$NAME" ]] || curl -fsSL --proto '=https' -o "$C/$NAME.part" "$URL/$NAME" && [[ -f "$C/$NAME" ]] || mv "$C/$NAME.part" "$C/$NAME"
curl -fsSL --proto '=https' -o "$C/SHA256SUMS" "$URL/SHA256SUMS"
WANT=$(grep " $NAME\$" "$C/SHA256SUMS" | cut -d' ' -f1); GOT=$(shasum -a 256 "$C/$NAME" | cut -d' ' -f1)
[[ -n "$WANT" && "$WANT" == "$GOT" ]] || { echo "Python download does not match its published checksum"; rm -f "$C/$NAME"; exit 1 }
rm -rf "$R"; mkdir -p "$R"; tar -xzf "$C/$NAME" -C "$R" --strip-components 1
"$R/bin/python3" -I -m pip install --no-cache-dir --disable-pip-version-check --only-binary=:all: -q -r package/runtime-requirements.txt
# pip picks the MLX build for the macOS doing the build. Ship the macOS 14 build instead, so DENBOX AI runs on
# macOS 14 and later (the oldest version this app supports). Then refuse anything built for a newer macOS.
SP="$R/lib/python3.12/site-packages"
"$R/bin/python3" -I -m pip install --no-cache-dir --disable-pip-version-check -q --no-deps --only-binary=:all: --upgrade \
  --platform macosx_14_0_arm64 --python-version 3.12 --implementation cp --abi cp312 --target "$SP" mlx==0.32.5 mlx-metal==0.32.5
TOO_NEW=$(grep -l "macosx_1[5-9]\|macosx_2[0-9]" "$SP"/*.dist-info/WHEEL || true)
[[ -z "$TOO_NEW" ]] || { echo "Built for a newer macOS than 14: $TOO_NEW"; exit 1 }
# Remove what is only needed to build or test, never to run.
find "$R" -type d \( -name __pycache__ -o -name tests -o -name test \) -prune -exec rm -rf {} + 2>/dev/null || true
rm -rf "$R/include" "$R/share/man" "$R/lib/python3.12/idlelib" "$R/lib/python3.12/tkinter" "$R/lib/python3.12/turtledemo"
"$R/bin/python3" -I -m pip list --format=freeze >"$R/RUNTIME-VERSIONS.txt"
"$R/bin/python3" -I - <<'PY' >"$R/RUNTIME-LICENSES.txt"
import importlib.metadata as m
for d in sorted(m.distributions(), key=lambda d: d.metadata['Name'].lower()):
    md = d.metadata; lic = md.get('License-Expression') or md.get('License') or ''
    if not lic or len(lic) > 60: lic = next((c.split('::')[-1].strip() for c in md.get_all('Classifier') or [] if c.startswith('License ::')), lic[:60] or 'unknown')
    print(f"{md['Name']}=={d.version}\t{lic}")
PY
# The GGUF engine (llama.cpp with Metal), pinned the same way.
package/llama.command "$R"
echo "Built $R ($(du -sh "$R" | cut -f1)); Python $PY from $NAME, checksum $GOT"
