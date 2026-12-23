# DENBOX AI v0.16.3 — Developer Preview (Unsigned / Not Notarized)

**This version corrects what the app contains and what our licence notes say. Please use it in place of 0.16.0, 0.16.1 and 0.16.2.** Your chats, files, models
and settings stay as they are. It has all security corrections of 0.16.2.

**What was wrong**
0.16.0, 0.16.1 and 0.16.2 contained parts of other people's work that our licence notes named wrongly or not at all:
- **Video libraries under the GPL.** FFmpeg, built with x264, x265, vid.stab and Rubber Band, says of itself "GPL version 3 or later". It came inside OpenCV, a
  picture library that DENBOX did not need for the models it recommends. Our notes called it LGPL-2.1. That was wrong.
- **Fonts we found no permission for.** 16 fonts inside the package that makes PDFs are marked "Adobe Systems … All Rights Reserved", and the package says nothing
  about using them. One more font there was under the GPL.
- **Model code under licences with conditions of their own:** D1 of Liquid AI (LFM Open License v1.0) and Sapiens2 (Sapiens2 License). More code for D1 was
  taken from its publisher's and names no licence.
- **Licence texts.** Texts for the page, for some packages and for many libraries inside packages were missing in the app. For the fonts that show formulas (KaTeX) our
  notes said MIT; the fonts say SIL Open Font License 1.1.

**What is different now**
- The app does not contain OpenCV, these video libraries, these fonts or this model code. A new check stops our build if
  a library, font or package that plainly says it is under the GPL gets in again.
- The licence notes are corrected, and the app contains the licence texts: right-click DENBOX AI, "Show Package Contents", then `Contents/Resources/licences/LICENCES.txt`.
  Four gaps remain where we could not find a text or an exact version. They are named under "Known gaps" here:
  https://github.com/OpenIteration/DENBOX-AI/blob/v0.16.3/THIRD_PARTY_NOTICES.md
- This page also has the source of libiconv (`libiconv-1.18.tar.gz`, under the LGPL, built into lxml) and of lxml (`lxml-6.2.1.tar.gz`). You do not need them to use the app.
  lxml's build script also asks for a small file that its archive lacks, `libxml2-2.14.6-backport1.patch`. It is in the app under
  `Contents/Resources/licences/texts/lxml/`, and in our source under `licences/texts/lxml/`.

**What it means for you**
- If you only use DENBOX AI: nothing to do except to update.
- If you passed on a copy of 0.16.0, 0.16.1 or 0.16.2: please know that it contains the parts named above, whose licences have conditions of their own for passing them on.

**What no longer works**
- Picture models of the type `multi_modality` (Janus, DeepSeek-VL), D1 models of Liquid AI, and Sapiens2.
- MiniCPM-OCR, only if its settings ask to measure small writing. The published model's settings do not.

DENBOX says so when you add such a model or use one you added earlier. The recommended models and all other kinds work as before.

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
