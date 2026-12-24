#!/bin/zsh
# Builds the agent's browser window from main.swift, saving.swift and page.js with Apple's own tools.
set -eu
cd "${0:A:h}"
B="DENBOX Browser.app"; T=$(mktemp -d); mkdir -p "$T/$B/Contents/MacOS" "$T/$B/Contents/Resources"
cp Info.plist "$T/$B/Contents/Info.plist"; cp page.js "$T/$B/Contents/Resources/page.js"; cp ../Harbor.icns "$T/$B/Contents/Resources/Harbor.icns"
/usr/libexec/PlistBuddy -c 'Add :CFBundleIconFile string Harbor' "$T/$B/Contents/Info.plist"
swiftc -O -swift-version 5 -target arm64-apple-macos14.0 main.swift saving.swift -o "$T/$B/Contents/MacOS/DENBOX Browser"
codesign --force --sign - "$T/$B"; codesign --verify --strict "$T/$B"
[[ -d "$B" ]] && mv "$B" "$T/old.app"; mv "$T/$B" "$B"; rm -r "$T"
echo "Built browser/$B"
