# DENBOX AI v0.22.0 — Developer Preview (Unsigned / Not Notarized)

**New: a panel that works in one of your apps, step by step, after you agree to its plan, and a flight mode that keeps DENBOX AI off the internet.** Both do nothing until you use them. Your chats, files, models and settings stay as they are.

This is a preview for people who like to try things. Apple has not checked this app, and macOS will probably say so. Please read "Install" first.

**Download:** [download page](https://openiteration.github.io/DENBOX-AI-Website/downloads/) or [releases on GitHub](https://github.com/OpenIteration/DENBOX-AI/releases). **[How to install](https://github.com/OpenIteration/DENBOX-AI/blob/v0.22.0/docs/RELEASE-0.22.0.md#install)**

## New

- **Computer use, a panel beside the message box (DENBOX CompControl).** Write what should be done, for example "Multiply 24 by 7 in Calculator", see which app and which model it takes, and press Start. You see the plan first. One yes covers the plain steps in it, once each, and the result is read from the window.
  Sending, deleting, saving and buying are asked about by themselves. Pause, Take over and Stop stay in sight, and ⌃⌥⌘. stops it from anywhere. In voice chat, "Computer use, …" opens the panel with your words; nothing starts by itself.
  It runs with a model on this Mac only: what a window shows is not sent to a cloud model. The small Qwen3-VL 4B can do it too. [How it works](https://github.com/OpenIteration/DENBOX-AI/blob/v0.22.0/docs/COMPCONTROL.md)
- **Flight mode.** The plane below the message box turns off every way in which DENBOX AI goes online. Chats with a model on this Mac, files, Knowledge and voice go on. It stays as you left it after a restart, also after a power cut. It also has single switches, for example only for web search. [What it covers](https://github.com/OpenIteration/DENBOX-AI/blob/v0.22.0/docs/FLIGHT.md)
- **Ready without internet?** (Preferences → Privacy) looks at what is on this Mac for a time without a connection: a model that answers, voice, Knowledge, your last backup.
- **Presets in Preferences.** Until now they could be made in the terminal only.

Please know:
- **Read the plan before you say yes.** DENBOX AI knows risky steps by the names of the buttons. A button with a name it does not know, such as "Convert", counts as a plain step.
- A small model can misread a window or give up. It was tried in Calculator, TextEdit and a made-up app only.
- **Flight mode is a switch for DENBOX AI, not for your Mac.** Other apps, macOS and iCloud go online as before.
- The first time, macOS asks you to allow DENBOX Control (Accessibility), and for "Dictate" the microphone and speech recognition. Everything else works without them.

The full list: https://github.com/OpenIteration/DENBOX-AI/blob/v0.22.0/docs/CHANGELOG.md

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

- Replacing the app does not touch your data. A backup beforehand is still wise.
- If PerfLimiter uses the models here, open DENBOX AI once after replacing it. PerfLimiter finds it only then.
- Do you want to go back to an older version one day? First choose a normal model in Preferences → Models: an older version cannot use what Model Lab trained, and the unchanged model would answer under the name of your version.
- From 0.18.1 or older: read also "If you update" in the notes of 0.19.0: https://github.com/OpenIteration/DENBOX-AI/blob/v0.22.0/docs/RELEASE-0.19.0.md

## Known faults

- Not signed and not notarized. DENBOX AI does not look for new versions by itself.
- Everything else we know: https://github.com/OpenIteration/DENBOX-AI/blob/v0.22.0/docs/KNOWN_ISSUES.md

**How it was tested:** by programs, on one Mac and on the computers of GitHub. Computer use was tried with one real small model (Qwen3-VL 4B) in Calculator, TextEdit and a made-up app, not in large or crowded windows. "Dictate" and hearing the result were not tried with a real voice. Flight mode was tested against made-up servers on one Mac; no real network was switched off. Nobody has yet used the new parts by hand from start to end, and VoiceOver was not listened to.

About DENBOX AI: https://github.com/OpenIteration/DENBOX-AI/blob/v0.22.0/README.md
Licence: the code is under the MIT License. Denbo's artwork is not: all rights reserved. Both: https://github.com/OpenIteration/DENBOX-AI/blob/v0.22.0/README.md#license
Parts by other people and their licences: https://github.com/OpenIteration/DENBOX-AI/blob/v0.22.0/THIRD_PARTY_NOTICES.md
