# DENBOX AI v0.16.1 — Developer Preview (Unsigned / Not Notarized)

**A security update for 0.16.0. Please replace 0.16.0 with it.** Your chats, files, models and settings stay as they are.

**1. A model folder could run its own program code.**
Who is affected: you added a picture model from a folder that you got from someone else. Models downloaded inside DENBOX are not affected.
What to do: open `config.json` in that folder. If it contains `model_file` and you do not trust the source, delete the folder. Its program may
already have run with your rights, so check this Mac and change important passwords. 0.16.1 refuses such models and says why.

**2. Private text could be sent to a cloud model.**
Who is affected: you chose a cloud model (off by default) and used it in a chat that earlier held a legal case, Knowledge answers, agent reports,
spoken words or files. That text may have gone to Hugging Face and the provider that ran the model. It cannot be called back.
What to do: if that matters for you or your clients, look at those chats and ask Hugging Face and the provider about deletion. From 0.16.1 on, a
cloud model gets only what a cloud model was asked in the same chat, and no files. Your saved notes (Preferences, Memory) still go along; switch
off the ones you do not want to send.

**3. "Remove data from this Mac" left things behind.**
Who is affected: you removed your chats with it. The agent's undo copies of your files, skills, plugins and the folders of connections stayed.
What to do: choose it once more in 0.16.1.

**4. Every answer asked for 25 GB of free memory, whatever the model.**
Who is affected: with 8, 16 or 24 GB of memory a model on the Mac could not answer at all; with 32 GB often only after closing other apps.
Now DENBOX asks for what the chosen model needs. For a chat of normal length that is about 4 GB of free memory with Qwen3-1.7B, and about 8 GB with
Qwen3-VL-4B or Qwen3-8B. If there is less, the message says how much is needed and how much is free. The need was measured on a Mac with 48 GB
only. No smaller Mac was tried, and with 8 GB there may not be enough free memory even for the smallest model.

Three smaller corrections: an answer of a model can no longer be made to look like a question or card of DENBOX itself; a task in a Mac app no
longer ends now and then because DENBOX took the open app for closed; and voice chat no longer stays busy when it is stopped at the moment its
speech helper ends. Nothing else changed in the app.

## Install

You need a Mac with Apple silicon and macOS 14 or later. This app has **no Developer ID signature** and is **not notarized by Apple**: Apple has not
checked it, and macOS will probably refuse to open it at first. Do not override that unless you trust the source and have checked the download.

1. Download the disk image and `SHA256SUMS.txt` from this release. In Terminal, `shasum -a 256 <file>` must show the same number as that file.
2. Quit DENBOX AI, open the image and drag DENBOX AI to Applications. Replace the old one.
3. If macOS does not open it, follow Apple's guide: https://support.apple.com/en-us/102445

DENBOX AI does not look for new versions by itself. If you know somebody who uses 0.16.0, please tell them.

Known limitations: https://github.com/OpenIteration/DENBOX-AI/blob/v0.16.1/docs/KNOWN_ISSUES.md
About DENBOX AI and its licence: https://github.com/OpenIteration/DENBOX-AI/blob/v0.16.1/docs/RELEASE-0.16.0.md
