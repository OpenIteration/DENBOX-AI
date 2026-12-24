# DENBOX AI v0.17.1 — Developer Preview (Unsigned / Not Notarized)

**A correction of 0.17.0. If you use 0.17.0 or 0.16, please update.** Your chats, files, models and settings stay as they are.

This is a preview for people who like to try things. Apple has not checked this app, and macOS will probably say so. Please read "Install" first.

**Download:** [download page](https://openiteration.github.io/DENBOX-AI-Website/downloads/) or [releases on GitHub](https://github.com/OpenIteration/DENBOX-AI/releases). **[How to install](https://github.com/OpenIteration/DENBOX-AI/blob/v0.17.1/docs/RELEASE-0.17.1.md#install)**

## What was corrected

- Connected programs and the commands you allow the agent are kept better apart from your other programs and from DENBOX AI's own data, with your chats.
  A few system tools no longer work inside them; the full list of changes names them.
  If you connected a program, or allowed the agent a command, that you do not fully trust: if another connection had a password while such a program ran, change that password.
- A file from a chat of a damaged history is exported only after you allow that chat, like the other exports.
- After DENBOX AI was closed during a task, a step that a pause had held back is explained in words for you.
- After a restore, a task no longer says that no file was changed when the backup did not hold its list of files.
- The question before a connected program starts says when it can also change the open project.
- More programs start as connections: Python programs that pipx installed in `~/.local/pipx`, and a program named by its full path finds one beside it that the usual folders lack.

The full list: https://github.com/OpenIteration/DENBOX-AI/blob/v0.17.1/docs/CHANGELOG.md

## What the small model cannot do

The model DENBOX picks is small enough for an ordinary Mac. It is good for simple questions, texts and simple pictures. Please know:
- **It can be wrong and sound certain.** Check what matters: numbers, names, law, health, money.
- **It does not do tasks in your Mac apps or on web pages.** Qwen3-VL-4B passed none of 25 rounds of our test for that. Sometimes it wrote
  "I pressed the button" and had not. DENBOX does not start such tasks with it.
- **It does small programming tasks only some of the time.** Qwen3-VL-4B did 8 of 12 very small ones right, each tried once. One change went round in circles until our test stopped it. DENBOX says so before such a task starts.
  A much smaller model did none of six and still reported success in three. Look at every change before you keep it.
- **It knows nothing newer than itself** unless you give it the text or let DENBOX search the web.
- A larger model can do better if your Mac has the memory: Preferences → Models.
- No Mac with 8 or 16 GB was available to us. The rules for them are calculated and tested with made-up figures. Please tell us how it goes.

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
- From 0.17.0: DENBOX Control, the helper for tasks in Mac apps, is the same as before.
- From 0.16: read also "If you update" in the notes of 0.17.0: https://github.com/OpenIteration/DENBOX-AI/blob/v0.17.1/docs/RELEASE-0.17.0.md
- From 0.16, also for what was corrected in 0.17.0: after the update, remove connections you do not know, and look through the settings of apps that behave differently than before.
  From 0.16.0 to 0.16.3 there can be more to look through. Who is affected and what to do, version by version: https://github.com/OpenIteration/DENBOX-AI/blob/v0.17.1/SECURITY.md
- If you may want to go back, keep a copy of the app you have now before you replace it.

## Remove it

Drag DENBOX AI to the Trash. Your chats and models stay, in case you come back. To remove them too, do this first: Preferences → Privacy → **Remove data from this Mac…**

## Known faults

- Connect only programs you trust, and read a command before you allow it. Open only the folder you want to work on, not your whole home folder.
- A server made of several files that lies in your home folder still cannot be connected. Servers started with npx or uvx and those that come as a plugin work.
- Not signed and not notarized. DENBOX AI does not look for new versions by itself.
- Tried on one Mac only (M4 Max, 48 GB, macOS 27), and without a real model on GitHub's Macs with macOS 15. Not tried on macOS 14.
- The engine for GGUF models is new. Before a release it is asked a few easy questions with a small real model on GitHub's Mac, which may use only its processor. It has not been tried on the graphics chip of a person's Mac.
- When memory is short, DENBOX also refuses answers of a cloud model or of another computer, although they need little here. Close other apps and try again.
- Text read from scans can miss or confuse single letters and digits without a warning.
- Voice chat, reading recordings and videos, and making pictures and videos need engines that are not in this download. The app says so.
- Everything else we know: https://github.com/OpenIteration/DENBOX-AI/blob/v0.17.1/docs/KNOWN_ISSUES.md

About DENBOX AI: https://github.com/OpenIteration/DENBOX-AI/blob/v0.17.1/README.md
Licence: the code is under the MIT License. Denbo's artwork is not: all rights reserved. Both: https://github.com/OpenIteration/DENBOX-AI/blob/v0.17.1/README.md#license
Parts by other people and their licences: https://github.com/OpenIteration/DENBOX-AI/blob/v0.17.1/THIRD_PARTY_NOTICES.md
