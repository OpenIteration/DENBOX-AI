# Signing and notarization (public distribution)

Status 2026-12-14: **not done.** This Mac has no Developer ID certificate (`security find-identity -v -p codesigning`
lists 0 identities) and no notary profile. The build script is ready; the steps below need you.

## What you need (one time)
1. An Apple Developer Program membership (paid, yearly, in your name or your company's). Joining means accepting
   Apple's agreement; only you can do that.
2. A **Developer ID Application** certificate: Xcode → Settings → Accounts → Manage Certificates → + →
   Developer ID Application (or developer.apple.com → Certificates). It must end up in your login keychain, with its
   private key. Check: `security find-identity -v -p codesigning` shows `"Developer ID Application: Your Name (TEAMID)"`.
3. A notary profile, stored in your keychain (it asks for an app-specific password you create at account.apple.com):
   `xcrun notarytool store-credentials denbox-notary --apple-id <your Apple ID> --team-id <TEAMID>`
   The password stays in the keychain; nothing goes into the project.

## Build
```zsh
DENBOX_SIGN_ID="Developer ID Application: Your Name (TEAMID)" DENBOX_NOTARY_PROFILE=denbox-notary package/build.command 0.10.0
```
The script, in order:
- refuses to start if the identity is not a valid "Developer ID Application" certificate in the keychain, or the
  notary profile cannot log in (tested: both refusals, exit 2, before anything is built);
- signs the three helper apps, then every native file in the runtime (about 460) with the hardened runtime and a
  secure timestamp, then the app; verifies strictly;
- sends the app (zipped) to Apple, accepts only an explicit `"status": "Accepted"`, keeps the answer and Apple's log
  in `dist/notary-app*.json`, staples the ticket to the app and runs Gatekeeper's assessment (`spctl -a -t exec`);
- builds the disk image, checks the app copied out of it, signs the image, notarizes it the same way
  (`dist/notary-disk-image*.json`), staples and validates the ticket and runs `spctl -a -t open`.
The read-me in the image has one of three texts about the signature: unsigned, signed, or signed and notarized
(`package/readme.py`). The build compares it with the signature of the app copied out of the image and stops if they differ.
Any refusal stops the build with a RELEASE BLOCKER line; a rejected image is deleted.

## Evidence so far (without a certificate)
| Check | Result | How |
|---|---|---|
| Python, ctypes callbacks, PyObjC subclasses, WebKit, HTTPS, sqlite, OpenCV under the hardened runtime | PASS | runtime re-signed with `--options runtime` |
| MLX models under the hardened runtime | PASS | Qwen3-1.7B 314 tokens/s, Qwen3-VL-4B 156 tokens/s, same as unhardened |
| Full app under the hardened runtime, real window, real answer | PASS | packaged app, customer test data, question answered |
| No exception entitlements needed | PASS | final runs used none except the stand-in below |
| Accept/reject decision for Apple's answer | PASS (mock) | a labeled stand-in for `notarytool`: Accepted → continue; Invalid or an authentication error → stop, exit 4 |
| Preflight refusals (unknown identity, wrong certificate type) | PASS | real build runs |
| Real Developer ID signature, Apple notarization, stapling, Gatekeeper on another Mac | **NOT DONE** | needs your certificate and account |

**Stand-in, stated plainly:** an ad hoc signature has no team, so with library validation on, macOS refused to load the
runtime's own libraries ("different Team IDs"). For the tests, the Python program alone was given
`com.apple.security.cs.disable-library-validation` as a stand-in for "everything signed by one team". A real Developer
ID signature should make that unnecessary, but this has not been proven until the first real signed build runs.
If that build fails to load libraries, the fallback is to add that entitlement to package/runtime.entitlements for the
Python program only (Apple notarizes apps with it; it weakens protection against injected libraries).

The previous entitlement `com.apple.security.cs.allow-unsigned-executable-memory` was removed: ctypes and PyObjC
callbacks worked without it.

## Not affected
The owner's installed Harbor app, oMLX and the Qwen4 checkpoint are not signed or changed by this script.
Gatekeeper, SIP and quarantine stay on; nothing in the build or app turns them off.
