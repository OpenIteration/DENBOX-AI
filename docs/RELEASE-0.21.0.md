# DENBOX AI v0.21.0 — Developer Preview (Unsigned / Not Notarized)

**New: other programs on your Mac can use your models, if you start that, and there is a command for the terminal.** Both are off until you use them. Your chats, files, models and settings stay as they are.

This is a preview for people who like to try things. Apple has not checked this app, and macOS will probably say so. Please read "Install" first.

**Download:** [download page](https://openiteration.github.io/DENBOX-AI-Website/downloads/) or [releases on GitHub](https://github.com/OpenIteration/DENBOX-AI/releases). **[How to install](https://github.com/OpenIteration/DENBOX-AI/blob/v0.21.0/docs/RELEASE-0.21.0.md#install)**

## New

- **Local API** (Preferences → Local API). Programs that know the forms of OpenAI, Anthropic or Ollama can ask the models on this Mac. It is off until you press Start, it listens on this Mac only, and each program needs a key that you make and can take back.
  A program gets text and nothing else: no files, chats, microphone or screen of yours. If it offers tools, the model can only propose to use one.
- **`denbox` for the terminal.** Find, download, test and delete models, ask one a question, talk with it, and start or stop the local API. It asks before it downloads or deletes. [How to set it up](https://github.com/OpenIteration/DENBOX-AI/blob/v0.21.0/docs/CLI.md)
- **Claude Code with a model of this Mac:** `denbox launch claude`. It counts for one run and changes none of its settings. Claude Code has to be installed already.
- **Presets.** A model with your instructions and settings under a name of its own, made by hand or from a Modelfile of Ollama. In the terminal and the API; the app does not show them yet.
- **A record of runs:** which model answered when, for whom and how it ended. It never holds a word of a question or an answer, and temporary chats and legal cases leave no line in it.

Please know:
- **A key lets a program use your models and your Mac's power.** Give each program its own, and take it back when you no longer need it.
- What a program does with an answer is up to that program. Claude Code can change files and run commands under its own rules; DENBOX AI does not see or limit that.
- Small models make many more mistakes than the large ones such programs are made for.
- There is one engine: requests are answered one after the other, and the app comes first.

The full list: https://github.com/OpenIteration/DENBOX-AI/blob/v0.21.0/docs/CHANGELOG.md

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
- From 0.18.1 or older: read also "If you update" in the notes of 0.19.0: https://github.com/OpenIteration/DENBOX-AI/blob/v0.21.0/docs/RELEASE-0.19.0.md

## Known faults

- Not signed and not notarized. DENBOX AI does not look for new versions by itself.
- Everything else we know: https://github.com/OpenIteration/DENBOX-AI/blob/v0.21.0/docs/KNOWN_ISSUES.md

**How it was tested:** by programs, on one Mac and on the computers of GitHub. The local API was also tried with the libraries of OpenAI, Anthropic and Ollama, and with Claude Code in single commands, all with one real small model (Qwen3-VL 4B). Claude Code's conversation in a window was not tried. The example for PowerShell ran only on a Mac of GitHub, not on Windows. Nobody has yet used the new parts by hand from start to end, and VoiceOver was not listened to.

About DENBOX AI: https://github.com/OpenIteration/DENBOX-AI/blob/v0.21.0/README.md
Licence: the code is under the MIT License. Denbo's artwork is not: all rights reserved. Both: https://github.com/OpenIteration/DENBOX-AI/blob/v0.21.0/README.md#license
Parts by other people and their licences: https://github.com/OpenIteration/DENBOX-AI/blob/v0.21.0/THIRD_PARTY_NOTICES.md
