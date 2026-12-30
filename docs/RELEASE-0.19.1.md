# DENBOX AI v0.19.1 — Developer Preview (Unsigned / Not Notarized)

**New: PerfLimiter's AI Assistant can use the models of DENBOX AI, if you connect it.** Otherwise it is 0.19.0. Your chats, files, models and settings stay as they are.

This is a preview for people who like to try things. Apple has not checked this app, and macOS will probably say so. Please read "Install" first.

**Download:** [download page](https://openiteration.github.io/DENBOX-AI-Website/downloads/) or [releases on GitHub](https://github.com/OpenIteration/DENBOX-AI/releases). **[How to install](https://github.com/OpenIteration/DENBOX-AI/blob/v0.19.1/docs/RELEASE-0.19.1.md#install)**

## New: a link for PerfLimiter

[PerfLimiter](https://github.com/OpenIteration/PerfLimiter) is a separate, free app that shows and limits what a Mac uses. A version of it with the page "AI Assistant" can ask the models that DENBOX AI has on this Mac.

- It is off until you press **Connect** in PerfLimiter. **Preferences → Performance** in DENBOX AI shows the permission and takes it away.
- Open this version of DENBOX AI once after installing, so that it can set itself up. After that it does not have to be open.
- PerfLimiter sends the text of your question with readings of your Mac. DENBOX AI answers with text. It gets no control over your Mac, and PerfLimiter does not get your chats.
- The model you chose in DENBOX AI stays, and its own answers go first.
- Models that run on this Mac are used, no cloud models. Only downloads and searches that you ask for go to Hugging Face.

Please know:
- DENBOX AI recognises PerfLimiter by the name in its signature. Neither app has a certificate from Apple, so another program that you run yourself could take that name. It would reach the models, not your chats.

## Corrected

- On macOS 27 the app's icon is shown at its full size in lists and other small places, no longer shrunk on a grey plate.

The full list: https://github.com/OpenIteration/DENBOX-AI/blob/v0.19.1/docs/CHANGELOG.md

## Install

You need a Mac with Apple silicon (M1 or later), macOS 14 or later, about 1.1 GB for the app and about 9 GB of free storage for the larger of the two models that can come by themselves.

This app has **no Developer ID signature** and is **not notarized by Apple**: Apple has not checked it. Do not go around the warning unless you
trust the source and have compared the checksum.

1. Download the disk image (the file that ends in `.dmg`) and `SHA256SUMS.txt` from the [releases page](https://github.com/OpenIteration/DENBOX-AI/releases). Then check the file. Open Terminal (press Command-Space, type `Terminal`, press Return).
   Type `shasum -a 256 ` with a space at the end, drag the disk image from Finder into the Terminal window (this stands for `<file>` in `shasum -a 256 <file>`), and press Return.
   The long number that appears must be the same as the one beside the name of the image in `SHA256SUMS.txt`. If it is not, do not open the image.
2. Quit DENBOX AI if it is running. Open the image and drag DENBOX AI to Applications. If you have an older one there, replace it.
3. Open DENBOX AI. **macOS will probably refuse**, because it cannot check who made the app or whether it is free of malicious software. That is expected for
   an app that is not notarized. Close that message, and do not turn off any protection of your Mac.
4. If you want to go on: System Settings → Privacy & Security, scroll down, and press **Open Anyway** beside DENBOX AI. macOS warns once more; press **Open** if you are sure.
   From then on it opens like any app. Apple's own guide: https://support.apple.com/en-us/102445
5. If macOS says that the app is **damaged** or contains **malware**, do not open it. Delete it, download it again and compare the checksum.

## If you update

- Open DENBOX AI once after replacing it. PerfLimiter finds it only then.
- Replacing the app does not touch your data. A backup beforehand is still wise.
- From 0.18.1 or older: read also "If you update" in the notes of 0.19.0: https://github.com/OpenIteration/DENBOX-AI/blob/v0.19.1/docs/RELEASE-0.19.0.md

## Known faults

- Not signed and not notarized. DENBOX AI does not look for new versions by itself.
- Everything else we know: https://github.com/OpenIteration/DENBOX-AI/blob/v0.19.1/docs/KNOWN_ISSUES.md

**How it was tested:** by programs, on one Mac and on the computers of GitHub. A real small model answered 50 questions over the real link, for a pretend Mac. Nobody has yet used the link by hand from start to end. A download or a search at Hugging Face through the link, and a useful answer from a GGUF model, were not tried.

About DENBOX AI: https://github.com/OpenIteration/DENBOX-AI/blob/v0.19.1/README.md
Licence: the code is under the MIT License. Denbo's artwork is not: all rights reserved. Both: https://github.com/OpenIteration/DENBOX-AI/blob/v0.19.1/README.md#license
Parts by other people and their licences: https://github.com/OpenIteration/DENBOX-AI/blob/v0.19.1/THIRD_PARTY_NOTICES.md
