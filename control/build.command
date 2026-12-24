#!/bin/zsh
# Builds the app-control helper from main.swift with Apple's own tools.
# A rebuilt helper counts as a new program to macOS, so Accessibility has to be allowed again after this. The same goes for
# another icon: its signature is ad hoc, so macOS knows it by the sum of its contents. The same source gives the same program again.
set -eu
cd "${0:A:h}"
B="DENBOX Control.app"; T=$(mktemp -d); mkdir -p "$T/$B/Contents/MacOS" "$T/$B/Contents/Resources"
cp Info.plist "$T/$B/Contents/Info.plist"; cp ../Harbor.icns "$T/$B/Contents/Resources/Harbor.icns"
/usr/libexec/PlistBuddy -c 'Add :CFBundleIconFile string Harbor' "$T/$B/Contents/Info.plist"
swiftc -O -swift-version 5 -target arm64-apple-macos14.0 main.swift -o "$T/$B/Contents/MacOS/DENBOX Control"
codesign --force --sign - "$T/$B"; codesign --verify --strict "$T/$B"
[[ -d "$B" ]] && mv "$B" "$T/old.app"; mv "$T/$B" "$B"; rm -r "$T"
echo "Built control/$B"
