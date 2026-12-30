# DENBOX AI v0.20.0 — Developer Preview (Unsigned / Not Notarized)

**New: a team made of one model, resources for each answer, Model Lab, and a new look with glass and light.** An ordinary message goes the way it always went. Your chats, files, models and settings stay as they are.

This is a preview for people who like to try things. Apple has not checked this app, and macOS will probably say so. Please read "Install" first.

**Download:** [download page](https://openiteration.github.io/DENBOX-AI-Website/downloads/) or [releases on GitHub](https://github.com/OpenIteration/DENBOX-AI/releases). **[How to install](https://github.com/OpenIteration/DENBOX-AI/blob/v0.20.0/docs/RELEASE-0.20.0.md#install)**

## New

- **Team.** One model on this Mac works as Planner, Researcher, Writer and Reviewer, one after the other. You see the plan and its limits before it starts, and you can stop it at any time. Roles only read what you give them. DENBOX AI itself checks quotes and recalculates sums. "View run" shows which role has the model. You find it under Commands.
- **Compute**, the chip symbol beside Send. Choose how long the conversation and the answer may be, and for GGUF models how many threads and layers on the graphics chip. It counts for one answer, one chat or one model. "Auto" is as before.
- **Model Lab.** Collect examples that you add yourself, train a small addition (a LoRA adapter) for a text model, test it against the model before, use it, and go back with one press. Nothing is collected, trained or uploaded by itself.
- **Improve this answer** and **How this answer was made**, in the menu "…" below an answer, and a searchable list of what DENBOX AI can do.
- **A new look** for the ivory and graphite themes: glass and light on the message box, the chosen chat and the starter buttons, and a light under Denbo. With Battery saver it is off, with Reduce Motion it stands still, and with reduced transparency everything is solid.

Please know:
- **The model that comes by itself cannot be trained**, because it also reads pictures. Training needs a text model on the built-in MLX engine, of the kind qwen3, qwen2 or llama. It takes memory, time and battery.
- The reviewer in a team is the same model as the writer. Its yes is no proof. A small model can call a right answer "a part", and a proposal can follow an order that is hidden in a text. Read before you use it.
- macOS has no exact limit in percent for the processor or the graphics chip, so there is no such control.
- Examples and trained versions are not in a backup. Open a set and choose “Save as a file…” to keep one. They are removed together with the chats.

The full list: https://github.com/OpenIteration/DENBOX-AI/blob/v0.20.0/docs/CHANGELOG.md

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
- From 0.18.1 or older: read also "If you update" in the notes of 0.19.0: https://github.com/OpenIteration/DENBOX-AI/blob/v0.20.0/docs/RELEASE-0.19.0.md

## Known faults

- Not signed and not notarized. DENBOX AI does not look for new versions by itself.
- Everything else we know: https://github.com/OpenIteration/DENBOX-AI/blob/v0.20.0/docs/KNOWN_ISSUES.md

**How it was tested:** by programs, on one Mac and on the computers of GitHub. Team and "Improve this answer" were also tried with one real small model and made-up texts. Training was really done, but only with very small models made for the test: whether it makes a real model better is not known. Nobody has yet used the new parts by hand from start to end, and VoiceOver was not listened to.

About DENBOX AI: https://github.com/OpenIteration/DENBOX-AI/blob/v0.20.0/README.md
Licence: the code is under the MIT License. Denbo's artwork is not: all rights reserved. Both: https://github.com/OpenIteration/DENBOX-AI/blob/v0.20.0/README.md#license
Parts by other people and their licences: https://github.com/OpenIteration/DENBOX-AI/blob/v0.20.0/THIRD_PARTY_NOTICES.md
