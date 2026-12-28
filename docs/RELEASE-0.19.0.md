# DENBOX AI v0.19.0 — Developer Preview (Unsigned / Not Notarized)

**New: make an invitation, a budget and slides from your files, and look at and change 3D scenes.** Your chats, files, models and settings stay as they are.

This is a preview for people who like to try things. Apple has not checked this app, and macOS will probably say so. Please read "Install" first.

**Download:** [download page](https://openiteration.github.io/DENBOX-AI-Website/downloads/) or [releases on GitHub](https://github.com/OpenIteration/DENBOX-AI/releases). **[How to install](https://github.com/OpenIteration/DENBOX-AI/blob/v0.19.0/docs/RELEASE-0.19.0.md#install)**

## New: "Make something"

Attach your files, for example a brief and a cost table, and press **Make something** at the message box. DENBOX makes an invitation, a budget and slides that share the same facts.

- Press a marked value to see where it comes from.
- Change a fact once. You see what would change in each document, and choose what to apply.
- History keeps checkpoints, and "What if" tries other values beside the first ones.
- Save the invitation as Word, PDF or web page, the budget as Excel or PDF, and the slides as PowerPoint or PDF. Saved files do not hold your source files or their names.

Please know:
- It makes one kind of project: a gathering with a price per person.
- Cost tables are read from .csv and .tsv files. An Excel cost sheet is read as plain text and usually ends in a form that you fill in.
- What DENBOX cannot find, it asks for in a form.

## New: 3D workspace

Choose **Open 3D workspace** on the page of a new chat, beside **Project**, or in the options of the chat.

- It opens with a desk lamp. The list for a new scene holds 18.
- Turn the view, change finishes, places, sizes and light, and play the movement. Undo and History are there.
- The pages of a project in the same chat can lie in the scene.
- Describe a change in words, and a model that DENBOX runs on this Mac suggests edits. You decide which to keep. Cloud models are not used for this.
- Import GLB, PLY, XYZ, PNG and JPG files, or a whole scene that you exported. Export a picture, a GLB model, a series of frames, or the whole scene.

Please know:
- A legal case and a temporary chat cannot hold a scene.
- The "High" quality traces light in ordinary graphics programs. It does not use ray tracing hardware.
- Without WebGL a simple picture is shown, and everything can still be edited.

The full list: https://github.com/OpenIteration/DENBOX-AI/blob/v0.19.0/docs/CHANGELOG.md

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

- **If you use a cloud model, choose it again once.** The app now names the company that receives your text, and a choice from before does not count any more.
- Replacing the app does not touch your data. A backup beforehand is still wise.
- If you go back to an older version, it leaves projects out of the backups it makes. Make your backup with this version first.
- From 0.17.1 or older: read also "If you update" in the notes of 0.18.1: https://github.com/OpenIteration/DENBOX-AI/blob/v0.19.0/docs/RELEASE-0.18.1.md

## Known faults

- Not signed and not notarized. DENBOX AI does not look for new versions by itself.
- "Export chats" does not hold projects.
- A removed source stays in the history of a project until the project or its chat is deleted.
- Everything else we know: https://github.com/OpenIteration/DENBOX-AI/blob/v0.19.0/docs/KNOWN_ISSUES.md

**How it was tested:** by programs, on one Mac and on the computers of GitHub: in pages without a window, in Chrome, and with test libraries that read the saved files. Nobody has yet used the new parts for a day's work. Saved files were not opened in Office, Keynote or LibreOffice.

About DENBOX AI: https://github.com/OpenIteration/DENBOX-AI/blob/v0.19.0/README.md
Licence: the code is under the MIT License. Denbo's artwork is not: all rights reserved. Both: https://github.com/OpenIteration/DENBOX-AI/blob/v0.19.0/README.md#license
Parts by other people and their licences: https://github.com/OpenIteration/DENBOX-AI/blob/v0.19.0/THIRD_PARTY_NOTICES.md
