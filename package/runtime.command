#!/bin/zsh
# Builds the self-contained Python runtime that ships inside DENBOX AI.app, into build/runtime.
# Python comes from python-build-standalone (checked against its published SHA-256); packages are the exact
# versions in runtime-requirements.txt from PyPI over HTTPS. Nothing here touches the installed Harbor.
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
"$R/bin/python3" -I -m pip install --no-cache-dir --disable-pip-version-check --only-binary=:all: -q -r package/runtime-requirements.txt -c package/runtime-constraints.txt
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
# Left out on purpose, with the reasons in docs/DEPENDENCIES.md: OpenCV (its video libraries are under the GPL; mlx-vlm asks for it, but only a few
# kinds of model use it, see left_out in doctor.py), reportlab's own fonts (one is under the GPL, 16 are marked "All Rights Reserved"; the app uses the fonts of
# macOS), Windows files, the web page of mlx-audio, scipy.odr with the GCC libraries that only it needs, and the code for D1 of Liquid AI and for
# Sapiens2 (licences of their own, or none named), with what works only with it: mlx_vlm/decide.py and tipsv2_dpt.
"$R/bin/python3" -I -m pip uninstall -y -q --disable-pip-version-check opencv-python
rm -rf "$SP/reportlab/fonts" "$SP/mlx_audio/ui" "$SP/scipy/odr" "$SP/scipy/.dylibs" "$SP"/mlx_vlm/{decide.py,models/{d1,d1_omni,d1_lfm3_vl,d1_lfm3_omni,sapiens2}} "$SP"/transformers/models/{sapiens2,tipsv2_dpt}; rm -f "$SP"/_sounddevice_data/portaudio-binaries/*.dll(N)
[[ -z "$(print -r -- "$SP"/{cv2,opencv*,reportlab/fonts,mlx_audio/ui,scipy/odr,scipy/.dylibs,mlx_vlm/models/d1*,*/models/sapiens2,*/models/tipsv2_dpt}(N))" ]] || { echo "A part that must be left out is still in the runtime"; exit 1 }
"$R/bin/python3" -I package/gpl.py "$R" || { echo "The runtime holds something under the GPL (above). Nothing may ship with it."; exit 1 }
"$R/bin/python3" -I -m pip list --format=freeze >"$R/RUNTIME-VERSIONS.txt"
OTHER=$(grep -vxF -f package/runtime-constraints.txt "$R/RUNTIME-VERSIONS.txt" | grep -v '^pip==' || true)
[[ -z "$OTHER" ]] || { echo "The runtime holds packages that package/runtime-constraints.txt does not name in this version: $OTHER"; exit 1 }
"$R/bin/python3" -I - <<'PY' >"$R/RUNTIME-LICENSES.txt"
import importlib.metadata as m
for d in sorted(m.distributions(), key=lambda d: d.metadata['Name'].lower()):
    md = d.metadata; lic = md.get('License-Expression') or md.get('License') or ''
    if not lic or len(lic) > 60: lic = next((c.split('::')[-1].strip() for c in md.get_all('Classifier') or [] if c.startswith('License ::')), lic[:60] or 'unknown')
    print(f"{md['Name']}=={d.version}\t{lic}")
PY
echo "Built $R ($(du -sh "$R" | cut -f1)); Python $PY from $NAME, checksum $GOT"
