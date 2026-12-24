"""Builds the made-up Garden Notes app into a folder."""
import pathlib, plistlib, secrets, subprocess, sys
def make(folder, source='tests/fakeapp.swift'):
    app = pathlib.Path(folder).resolve() / 'Garden Notes.app'; (app / 'Contents/MacOS').mkdir(parents=True)
    bundle = 'example.garden.notes.r' + secrets.token_hex(4)   # its own for each run: two test runs at once would otherwise use each other's window
    (app / 'Contents/Info.plist').write_bytes(plistlib.dumps(dict(CFBundleExecutable='Garden Notes', CFBundleIdentifier=bundle, CFBundleName='Garden Notes', CFBundlePackageType='APPL', LSMinimumSystemVersion='14.0')))
    subprocess.run(['swiftc', '-swift-version', '5', source, '-o', app / 'Contents/MacOS/Garden Notes'], check=True, stderr=subprocess.DEVNULL); subprocess.run(['codesign', '--force', '--sign', '-', app], check=True, capture_output=True)
    return dict(name='Garden Notes', bundle=bundle, path=str(app), pid=0)
