#!/bin/zsh
# Builds "DENBOX AI.app" and a disk image in dist/ from this development copy.
# It changes nothing installed. Usage: package/build.command [version]
set -eu
umask 022
cd "${0:A:h:h}"
V="${1:-1.0.0}"
[[ "$V" =~ '^[0-9]+\.[0-9]+\.[0-9]+$' ]] || { echo "Version must look like 1.2.3"; exit 1 }
H="$HOME/Library/Application Support/HarborLocal"
RT="$PWD/build/runtime"; PY="$RT/bin/python3"
[[ -x "$PY" && -f "$RT/RUNTIME-VERSIONS.txt" ]] || { echo "No runtime: run package/runtime.command first"; exit 1 }
# Release signing preflight: fail before building, not after, if the identity or notary profile is unusable.
if [[ -n "${DENBOX_SIGN_ID:-}" ]]; then
  [[ "$DENBOX_SIGN_ID" == "Developer ID Application:"* ]] || { echo "DENBOX_SIGN_ID must be the full name of a \"Developer ID Application: …\" certificate"; exit 2 }
  security find-identity -v -p codesigning | grep -qF "\"$DENBOX_SIGN_ID\"" || { echo "No valid signing identity named: $DENBOX_SIGN_ID (security find-identity -v -p codesigning)"; exit 2 }
  if [[ -n "${DENBOX_NOTARY_PROFILE:-}" ]]; then
    xcrun notarytool history --keychain-profile "$DENBOX_NOTARY_PROFILE" >/dev/null || { echo "The notary keychain profile $DENBOX_NOTARY_PROFILE does not work (xcrun notarytool store-credentials)"; exit 2 }
  fi
fi
# Submits a file to Apple and accepts only an explicit "Accepted"; the log is kept for any other answer.
notarize() {
  local out
  out=$(xcrun notarytool submit "$1" --keychain-profile "$DENBOX_NOTARY_PROFILE" --wait --output-format json) || true
  print -r -- "$out" >"dist/notary-${2// /-}.json"
  local id=$("$PY" -I -c 'import json,sys;d=json.loads(sys.stdin.read() or "{}");print(d.get("id",""))' <<<"$out" 2>/dev/null)
  local st=$("$PY" -I -c 'import json,sys;d=json.loads(sys.stdin.read() or "{}");print(d.get("status",""))' <<<"$out" 2>/dev/null)
  [[ -n "$id" ]] && xcrun notarytool log "$id" --keychain-profile "$DENBOX_NOTARY_PROFILE" "dist/notary-${2// /-}-log.json" >/dev/null 2>&1 || true
  [[ "$st" == "Accepted" ]] || { echo "RELEASE BLOCKER: Apple did not accept the $2 (status: ${st:-no answer}); see dist/notary-${2// /-}-log.json"; return 4 }
  echo "Apple accepted the $2 (submission $id)"
}
[[ -x "$RT/llama/llama-server" && -f "$RT/llama/VERSION" ]] || { echo "The runtime has no GGUF engine: run package/llama.command first"; exit 1 }
"$PY" -I package/engine.py own "$RT/llama" || { echo "Only the engine that package/llama.command builds from the pinned source goes into the app. Run it again: it empties the folder first."; exit 1 }
TOO_NEW=$(grep -l "macosx_1[5-9]\|macosx_2[0-9]" "$RT"/lib/python3.12/site-packages/*.dist-info/WHEEL || true)
[[ -z "$TOO_NEW" ]] || { echo "The runtime holds packages built for a macOS newer than 14: $TOO_NEW. Run package/runtime.command again."; exit 1 }
"$PY" -I package/lock.py runtime || { echo "Run package/runtime.command again."; exit 1 }
# What the checks print is long and is kept aside. After a failure its last lines are shown; after a pass, the parts that could not be checked here.
L=$(mktemp "${TMPDIR:-/tmp}/DenboxCheck.XXXXXXXX")
./check.command >"$L" 2>&1 || { tail -n 20 "$L"; echo "check.command failed; nothing built. All it printed: $L"; exit 1 }
grep -aE '^NOT CHECKED|PARTIAL|SKIPPED' "$L" || true
rm -f "$L"
T=$(mktemp -d "${TMPDIR:-/tmp}/DenboxBuild.XXXXXXXX")
A="$T/DENBOX AI.app"; R="$A/Contents/Resources/denbox"
mkdir -p "$A/Contents/MacOS" "$R"
sed "s/VERSION/$V/g" package/Info.plist >"$A/Contents/Info.plist"
plutil -lint "$A/Contents/Info.plist" >/dev/null
/usr/bin/clang -arch arm64 -mmacosx-version-min=14.0 -std=c11 -O2 -Wall -Wextra -Wpedantic -Werror -fstack-protector-strong -o "$A/Contents/MacOS/DENBOX AI" package/launcher.c
cp package/launcher.zsh "$A/Contents/Resources/launcher.zsh"
chmod 644 "$A/Contents/Resources/launcher.zsh"
mkdir "$A/Contents/Resources/bin"; install -m 755 package/denbox "$A/Contents/Resources/bin/denbox"   # docs/CLI.md
cp Harbor.icns "$A/Contents/Resources/Harbor.icns"
# Program files only: no tests, build tools, records, rollbacks or private data.
# studio.py is the development twin of release.py and bundle.py builds the page; neither runs in the app.
for f in *.py; do [[ "$f" == bundle.py || "$f" == studio.py ]] || cp -p "$f" "$R/"; done
cp -p q4run q4.json tested.json built.html Harbor.icns "$R/"
# The app's own Python runtime: models answer on this Mac without installing anything else.
ditto "$RT" "$A/Contents/Resources/runtime"
# The runtime's command scripts (pip, mlx_lm.server and so on) start with the absolute path of the folder they were
# installed in, so they would carry this Mac's folder names into the public image and could not run elsewhere.
# The app starts only python3 itself, so everything else in bin is left out.
for f in "$A/Contents/Resources/runtime/bin"/*; do
  case "${f:t}" in python|python3|python3.12) ;; *) rm -f "$f" ;; esac
done
rm -rf "$A/Contents/Resources/runtime/lib/python3.12/site-packages/bin"   # two more such scripts (mlx.launch, mlx.distributed_config)
cp -Rp donate "$R/donate"
mkdir -p "$R/shared/perf"; cp -p shared/schema.py "$R/shared/"; cp -p shared/perf/{check.py,schema.json,prompts.json} "$R/shared/perf/"   # the rules bench.py measures by
cp -Rp samples "$R/samples"
for h in browser control microphone; do
  mkdir "$R/$h"; ditto "$h/DENBOX ${(C)h}.app" "$R/$h/DENBOX ${(C)h}.app"
  codesign --verify --strict "$R/$h/DENBOX ${(C)h}.app"
done
# The parts package/runtime.command leaves out must not come back, for example from a runtime that was built before 0.17.0.
[[ -z "$(print -r -- "$A"/Contents/Resources/runtime/lib/python3.12/site-packages/{cv2,opencv*,reportlab/fonts,mlx_audio/{ui,v2a,sts,stt,tts,codec},scipy/odr,scipy/.dylibs,mlx_vlm/models/{d1*,yolo11*,sam3*,indic_ocr,fastvlm,depth_pro_2,moondream*,jina_vlm,kimi_k*},*/models/sapiens2,*/models/tipsv2_dpt,transformers/models/[b-z]*/modeling_*}(N))" ]] || { echo "The runtime holds a part that is left out since 0.17.0. Run package/runtime.command again."; exit 1 }
# Every licence text goes into the app. A package, native file or text that licences/ does not list stops the build here.
"$PY" -I package/licences.py fill "$A/Contents/Resources/runtime" "$A/Contents/Resources/licences" || { echo "The licence texts are not complete (above); nothing built"; exit 1 }
"$PY" -I package/gpl.py "$A" || { echo "The app would hold something under the GPL (above); nothing built"; exit 1 }
# Compile everything ahead of time so Python never writes inside the signed app.
# -f: compiled files copied from the build runtime record that folder's full path, so all are made again here;
# -s: and the temporary build folder is left out of the recorded names.
"$PY" -I -m compileall -q -f -s "$T" -j 1 --invalidation-mode unchecked-hash "$R" "$A/Contents/Resources/runtime/lib" >/dev/null || echo "note: a few runtime files do not compile (package test data); they are never imported"
# An existing oMLX (optional, for the owner's Qwen4 checkpoint) runs the model workers with its own Python 3.11.
[[ -x "$H/oMLX.app/Contents/MacOS/omlx-cluster-python" ]] && { "$H/oMLX.app/Contents/MacOS/omlx-cluster-python" -I -m compileall -q -f -s "$T" --invalidation-mode unchecked-hash "$R" >/dev/null || true }
# Nothing in the app may name this Mac's home folder (it would publish the folder names and break on other Macs).
# The source folder is checked too: on a CI runner HOME is a fresh folder, because the shared runner home
# (/Users/runner) is inside upstream wheels that were themselves built on such runners.
LEAK=$( { grep -rlF "$HOME" "$A/Contents"; grep -rlF "$PWD" "$A/Contents"; } 2>/dev/null | sort -u | head -5 || true)
[[ -z "$LEAK" ]] || { echo "The app would contain this Mac's home or source folder path in: $LEAK"; exit 1 }
rm -rf "$R"/samples/*/__pycache__(N)   # the samples are readable source and nothing else
# File list for Preferences > Diagnostics > Check Application Integrity (helper apps carry their own signatures).
( cd "$R" && find . -type f ! -name MANIFEST.sha256 ! -path './browser/*' ! -path './control/*' ! -path './microphone/*' | sed 's#^\./##' | LC_ALL=C sort | while IFS= read -r f; do print -r -- "$(shasum -a 256 "$f" | cut -d' ' -f1)  $f"; done ) >"$R/MANIFEST.sha256"
# Native code inside the runtime, deepest first, so each signature is made before what contains it.
machos() { find "$A/Contents/Resources/runtime" -type f \( -name '*.so' -o -name '*.dylib' -o -perm -u+x \) -print0 |
  xargs -0 /usr/bin/file --no-pad -F $'\t' | awk -F $'\t' '/Mach-O/{sub(/ \(for architecture [^)]*\):?$/,"",$1); print $1}' | sort -u |
  awk '{print gsub("/","/"), $0}' | sort -rn | cut -d' ' -f2- }
chmod -R go+rX,go-w "$A"
xattr -cr "$A"
# Public distribution needs the owner's Apple Developer ID and notarization. Without them this is a development build.
if [[ -n "${DENBOX_SIGN_ID:-}" ]]; then
  # Helpers first, keeping their own identifiers and entitlements (the microphone helper needs audio input).
  for h in browser control; do codesign --force --options runtime --timestamp --preserve-metadata=identifier,entitlements --sign "$DENBOX_SIGN_ID" "$R/$h/DENBOX ${(C)h}.app"; done
  # With the hardened runtime a program gets the microphone only if it is signed as one that records.
  codesign --force --options runtime --timestamp --preserve-metadata=identifier --entitlements package/microphone.entitlements --sign "$DENBOX_SIGN_ID" "$R/microphone/DENBOX Microphone.app"
  # Every native library and program in the runtime, inside out, hardened. Library validation stays on: every
  # library is signed by the same team. No exception entitlements are needed (tested: docs/SIGNING.md).
  machos | while IFS= read -r f; do codesign --force --options runtime --timestamp --entitlements package/runtime.entitlements --sign "$DENBOX_SIGN_ID" "$f" || { echo "Could not sign $f"; exit 1 }; done
  codesign --force --options runtime --timestamp --entitlements package/runtime.entitlements --sign "$DENBOX_SIGN_ID" --identifier local.denbox.ai "$A"
else
  machos | while IFS= read -r f; do codesign --force --sign - "$f" 2>/dev/null || { echo "Could not sign $f"; exit 1 }; done
  codesign --force --sign - --identifier local.denbox.ai "$A"
  echo "RELEASE BLOCKER: signed ad hoc only. Set DENBOX_SIGN_ID to a Developer ID Application identity for public distribution."
fi
codesign --verify --strict --deep "$A"
"$PY" -I tests/test_icon.py "$A" || { echo "The app does not show its icon (above); nothing built"; exit 1 }
mkdir -p dist
if [[ -n "${DENBOX_SIGN_ID:-}" && -n "${DENBOX_NOTARY_PROFILE:-}" ]]; then
  # The app gets its own ticket so a copy dragged out of the image opens without a network check.
  ditto -c -k --keepParent "$A" "$T/app.zip"
  notarize "$T/app.zip" app || exit 4
  xcrun stapler staple "$A" && xcrun stapler validate "$A" || { echo "RELEASE BLOCKER: stapling the app failed"; exit 4 }
  codesign --verify --strict --deep "$A"
  spctl -a -t exec -vv "$A" || { echo "RELEASE BLOCKER: Gatekeeper does not accept the app"; exit 4 }
fi
D="dist/DENBOX-AI-$V-macOS-arm64.dmg"
# What the read-me says about the signature follows the same conditions as the signing above. The finished image is compared with it below.
SIGNED=unsigned
[[ -z "${DENBOX_SIGN_ID:-}" ]] || SIGNED=signed
[[ -z "${DENBOX_SIGN_ID:-}" || -z "${DENBOX_NOTARY_PROFILE:-}" ]] || SIGNED=notarized
"$PY" -I package/readme.py write "$V" "$SIGNED" "$T/READ ME FIRST.txt"
"$PY" -I package/background.py "$V" "$T"
# The disk image layout (window, background, icon places) is written by dmgbuild, a build-only tool kept out of the app.
TOOLS="$PWD/build/tools"
cmp -s package/dmgbuild.lock "$TOOLS/dmgbuild.lock" || { rm -rf "$TOOLS"; "$PY" -I -m venv "$TOOLS" && "$TOOLS/bin/python" -I -m pip install -q --disable-pip-version-check --require-hashes --no-deps --only-binary=:all: -r package/dmgbuild.lock && cp package/dmgbuild.lock "$TOOLS/" }
rm -f "$D"
"$TOOLS/bin/dmgbuild" -s package/dmg-settings.py -D app="$A" -D readme="$T/READ ME FIRST.txt" -D background="$T/background.png" "DENBOX AI $V" "$D" >/dev/null
hdiutil verify -quiet "$D"
# Check the app as a customer gets it: copied out of the image, then verified strictly (no Finder flags or other detritus).
CHECK="$T/check"; mkdir "$CHECK"; MNT="$T/mnt"; mkdir "$MNT"
hdiutil attach -quiet -nobrowse -readonly -mountpoint "$MNT" "$D"
ditto "$MNT/DENBOX AI.app" "$CHECK/DENBOX AI.app"; cp "$MNT/READ ME FIRST.txt" "$CHECK/"; hdiutil detach -quiet "$MNT"
codesign --verify --strict --deep "$CHECK/DENBOX AI.app" || { echo "The app copied out of the disk image fails signature checks"; rm -f "$D"; exit 1 }
"$PY" -I package/readme.py check "$V" "$CHECK/DENBOX AI.app" "$CHECK/READ ME FIRST.txt" || { echo "The read-me in the disk image does not fit the app's signature (above)"; rm -f "$D"; exit 1 }
if [[ -n "${DENBOX_SIGN_ID:-}" && -n "${DENBOX_NOTARY_PROFILE:-}" ]]; then
  codesign --sign "$DENBOX_SIGN_ID" --timestamp "$D"
  # Only Apple's explicit "Accepted" counts.
  notarize "$D" "disk image" || { rm -f "$D"; exit 4 }
  xcrun stapler staple "$D" && xcrun stapler validate "$D" || { echo "RELEASE BLOCKER: stapling the image failed"; exit 4 }
  spctl -a -t open --context context:primary-signature -v "$D" || { echo "RELEASE BLOCKER: Gatekeeper does not accept the image"; exit 4 }
else
  echo "RELEASE BLOCKER: not notarized. Gatekeeper will warn on other Macs. Set DENBOX_SIGN_ID and DENBOX_NOTARY_PROFILE (a notarytool keychain profile) to notarize."
fi
rm -rf "dist/DENBOX AI.app"; ditto "$A" "dist/DENBOX AI.app"
shasum -a 256 "$D" | sed "s#dist/##" >"$D.sha256"
# Bill of materials for the bundled runtime, beside the image (CycloneDX JSON; see docs/DEPENDENCIES.md).
"$PY" -I package/sbom.py "${D%.dmg}.cdx.json" >/dev/null
rm -rf "$T"
echo "Built dist/DENBOX AI.app and $D ($(du -h "$D" | cut -f1))"
