# DENBOX AI v0.16.3 — Developer Preview (Unsigned / Not Notarized)

**This version corrects what the app contains and what our licence notes say. Please use it in place of 0.16.0, 0.16.1 and 0.16.2.** Your chats, files, models
and settings stay as they are.

**What was wrong**
0.16.0, 0.16.1 and 0.16.2 contained video libraries (FFmpeg, with x264, x265, vid.stab and Rubber Band) that are under the GNU General Public License, version 3
or later. They came inside OpenCV, a picture library that DENBOX did not need for the models it recommends. Our licence notes called them LGPL-2.1. That was wrong.
One font inside another package was under the GPL too, and texts of other licences were missing.

**What is different now**
- The app does not contain OpenCV, these video libraries or that font. A new check stops our build if a file that says it is under the GPL gets in again.
- The licence notes are corrected.

**What it means for you**
- If you only use DENBOX AI: nothing to do except to update.
- If you passed on a copy of 0.16.0, 0.16.1 or 0.16.2: please know that it contains software under the GPL, which has conditions of its own for passing it on.

**What no longer works**
- Picture models of the type `multi_modality` (Janus, DeepSeek-VL), D1 models of Liquid AI, and Sapiens2.
- MiniCPM-OCR, only if its settings ask to measure small writing. The published model's settings do not.

DENBOX says so when you look at such a model, add it or use one you added earlier. The recommended models and all other kinds work as before.

## Install

You need a Mac with Apple silicon and macOS 14 or later. This app has **no Developer ID signature** and is **not notarized by Apple**: Apple has not
checked it, and macOS will probably refuse to open it at first. Do not override that unless you trust the source and have checked the download.

1. Download the disk image and `SHA256SUMS.txt` from this release. In Terminal, `shasum -a 256 <file>` must show the same number as that file.
2. Quit DENBOX AI, open the image and drag DENBOX AI to Applications. Replace the old one.
3. If macOS does not open it, follow Apple's guide: https://support.apple.com/en-us/102445

If you come from 0.16.0 or 0.16.1, please read what 0.16.2 corrected as well, because it is about your safety: https://github.com/OpenIteration/DENBOX-AI/blob/v0.16.3/docs/RELEASE-0.16.2.md

DENBOX AI does not look for new versions by itself. If you know somebody who uses an older one, please tell them.

Known limitations: https://github.com/OpenIteration/DENBOX-AI/blob/v0.16.3/docs/KNOWN_ISSUES.md
About DENBOX AI and its licence: https://github.com/OpenIteration/DENBOX-AI/blob/v0.16.3/docs/RELEASE-0.16.0.md
