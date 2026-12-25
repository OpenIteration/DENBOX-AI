# Release blockers (2026-12-14): history

> **This page is history, not the state today.** It is the maintainer's working record, begun on 2026-12-14 about development images up to 0.15.0, which are not offered.
> For the version that is offered, read [RELEASE-0.18.1.md](RELEASE-0.18.1.md), [KNOWN_ISSUES.md](KNOWN_ISSUES.md) and [SECURITY.md](../SECURITY.md).

Verdict for dist/DENBOX-AI-0.10.0-macOS-arm64.dmg: **NOT READY FOR PUBLIC RELEASE.**
Everything below needs something only the owner (or a third party) can provide. All independent work is done.

| # | Blocker | Why it blocks | What is needed from the owner |
|---|---|---|---|
| 1 | Developer ID signing and Apple notarization | Without them, macOS refuses to open the app on other Macs; customers would have to override Gatekeeper | An Apple Developer Program membership, a "Developer ID Application" certificate in the Keychain, and a notarytool keychain profile. Then `DENBOX_SIGN_ID=… DENBOX_NOTARY_PROFILE=… package/build.command 1.0.0`. Step-by-step: docs/SIGNING.md. Done without a certificate: the full app ran and answered under the hardened runtime with no exception entitlements (library validation simulated, see SIGNING.md); the build now refuses an unusable identity or profile up front, notarizes and staples both the app and the image, and accepts only Apple's explicit "Accepted". Not done: a real signature, Apple's acceptance, a Gatekeeper check on another Mac |
| 2 | Testing on other Macs | Only one Mac (M4 Max, 48 GB, macOS 27) was available. macOS 14–26, 8/16 GB machines and a fresh user account are untested | Access to at least one older-macOS Mac and one 16 GB Mac, or a tester willing to run docs/CUSTOMER_INSTALL_TESTS.md |
| 3 | Cloud AI end-to-end | Built and wired, but never run against Hugging Face Inference Providers. Attempted 2026-12-14 with the owner on the packaged app; postponed because the token never reached the app. That attempt found and fixed four setup defects (errors shown out of view, empty Save silently removed the token, consent box detached from its text, page jumping away after ticking it); consent and the empty/invalid-token paths now verified in the packaged app and a window test | A Hugging Face token of the owner's (used only on this Mac, never shipped) to run one cloud answer, plus a decision on whether to offer cloud at all |
| 4 | Card / Apple Pay / PayPal donations | Built but off | The owner's own Stripe Payment Link and PayPal donate link (test mode first) |
| 5 | The owner's Qwen4 checkpoint for customers | It needs oMLX (no public source or redistribution licence found; "All rights reserved") and repository code | Written redistribution permission and source for oMLX, or keep Qwen4 owner-only (current design) |
| 6 | Licence review | Since 0.16.3 the parts under the GPL are left out, and the app contains the licence texts. 0.16.3 and 0.16.4 still held model code with limits on use; since 0.17.0 only model code whose origin and licence are on a list is in the app, and the build stops at anything else (docs/DEPENDENCIES.md, "Licences"). Weak copyleft remains: LGPL-2.1 or later for libiconv inside lxml, MPL-2.0 for certifi, tqdm and two smaller parts. Known gaps are named in THIRD_PARTY_NOTICES.md. The model licences shown come from each repository | The owner's (or counsel's) acceptance of docs/DEPENDENCIES.md before distribution |
| 7 | Hosting and a support/privacy page | A public download needs a place to host the 330 MB image and its SHA-256, and a privacy statement matching Preferences → Privacy | A website or GitHub release the owner controls |

Not blockers but known limits (docs/KNOWN_ISSUES.md): speech, transcription, picture and video engines are not shipped
in the public build; the coding agent needs a picture-reading local model; voice is local only.

## 2026-12-15 · earlier images name the build Mac's folders
Images 0.9.0, 0.9.1 and 0.10.0 contain the home folder path of the Mac they were built on (63 files in 0.10.0). Fixed in the build script on branch `claude/sup-01`; images built from it are checked for this. Do not publish the earlier images.

## 2026-12-15 · 0.11.0
The seven blockers above are unchanged. Current image and report: `docs/RELEASE-0.11.0.md`. Not ready for public release.

## 2026-12-16 · 0.15.0 (final development image)
Current image: dist/DENBOX-AI-0.15.0-macOS-arm64.dmg, sha256 d6c83ea197f2bc42b52cb2dc45088a649a4e0bb1d6bf37afc8242c7202abc506. Report: docs/RELEASE-0.15.0.md.
The seven blockers above are unchanged; none can be cleared without the owner (rechecked 2026-12-16: still no
Developer ID identity and no notary profile on this Mac). Verdict: **NOT READY FOR PUBLIC RELEASE**; installed for the
owner's own use only. Images older than 0.11.0 in any dist/ folder must not be published (see 2026-12-15 above).
