# DENBOX AI v0.17.0 — Developer Preview (Unsigned / Not Notarized)

**Open it, write, get an answer.** You no longer have to know what an AI model is or choose one. Your chats, files, models and settings from
earlier versions stay as they are.

This is a preview for people who like to try things. Apple has not checked this app, and macOS will probably say so. Please read "Install" first.

## What is new

**The start**
- Write your first message and send it. DENBOX picks a free AI model that suits your Mac, downloads it once from Hugging Face (about 1 to 3 GB), checks it,
  and then answers. The line above the message box tells you before you send: which model, how large, from where.
- Or press the one button, **Download and start chatting**. It does the same.
- You see the progress and can press **Pause** or **Cancel** at any time. After Cancel, or when you discard the download or delete your only model, nothing starts by itself any more; the button stays.
- It never starts by itself over a phone's hotspot, in Low Data Mode, or when your Mac has too little storage or memory. Then it tells you why.
- Your question waits in the chat and is answered when the model is ready, also after a lost connection or a restart.
- After that, chatting works without internet, and what you write is answered on your Mac.

**Denbo**
- A small yellow robot who lives on the start page. He unfolds from his cube, breathes, looks at the pointer, and answers a click, a stroke or the space bar.
- Now and then he says something short. These are fixed sentences; no AI model writes them, and nothing about you is kept for them.
- He learns only that a key was pressed, never which one, and how far your text goes, never what it says. He has no camera and no microphone.
- Too much? Preferences → Characters: Calm or Still, no sentences, or hidden. His small sounds are off until you switch them on. With Reduce motion or Battery saver he stands still.
- You can also chat with him and choose how he behaves and speaks.
- He is the app's icon now, in the Dock and in Finder. It is the same DENBOX AI as before, with everything it could do; only the picture is new.
- He changes the tone of the answers and nothing else. He is never used in legal cases.

**More models**
- DENBOX now also runs GGUF models, from the catalogue in the app or from a file you have. Ollama and LM Studio can be connected if you use them.
- For each model you see whether it should fit your Mac and what it really passed in a test here.
- DENBOX asks for the memory your model needs, and not for 25 GB before every answer.

**More say for you**
- Before anything goes to a cloud model, you see the exact text and decide, every time. Legal cases, Knowledge, agent reports and spoken words are never sent.
- In a task in other apps, click or type there, and the agent pauses until you say go on.
- Under a report of the agent stands what DENBOX itself recorded, because an AI model can claim things that did not happen.
- Help works without a model and without internet (⌘?). There is a new look by day and by night, and everything can be made larger, up to 200%.

## What was corrected

**If you use 0.16, please update.** Part of what was corrected concerns your data, and what may happen without your yes:
- Commands you allowed the agent, and the programs of connections, are kept away from what Git runs and from the settings of other apps. The programs of connections are also kept from more private files, from other disks and from the temporary files of other programs.
- What is left of a deleted chat, document or case no longer turns up in the next new one.
- A backup leaves out temporary chats, saves everything that can be read, and says what is missing. Cancel at Quit also calls off a restore or a removal.
- A page made by an AI model no longer starts by itself when you open a chat, and one that never stops no longer stops the app.
- On the Code page, the list for a commit shows everything that will be in it, and Discard keeps the earlier version before it changes anything.
- In legal cases, quotations, dates, places and names are compared with the words of the document, and what was not covered is named. Please still read the source yourself.

Also corrected:
- An answer could be lost when the disk was full, and text you had typed after Regenerate and a restart. Both stay now.
- If the app was ended by force, things it had started could go on. They now end within about two seconds.
- A restore that was cut off half way could leave an empty history. The next start now finishes it.
- Parts of scans and pictures were left out without a word. DENBOX looks again, says what it could not read, and reminds you to compare numbers.
- With the recommended model, some questions got "The reasoning budget was reached" in place of an answer.
- In a task in other apps, Stop now ends the step under way at once, and nothing is pressed if the button is not the one you agreed to. A click or key that has already begun can still go out.
- All corrections of 0.16.1 to 0.16.4 are in this version. The full list: https://github.com/OpenIteration/DENBOX-AI/blob/v0.17.0/docs/CHANGELOG.md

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

1. Download the disk image and `SHA256SUMS.txt` from this page. In Terminal, `shasum -a 256 <file>` must show the same number as that file.
2. Quit DENBOX AI if it is running. Open the image and drag DENBOX AI to Applications. If you have an older one there, replace it.
3. Open DENBOX AI. **macOS will probably refuse**, because it cannot check who made the app or whether it is free of malicious software. That is expected for
   an app that is not notarized. Close that message, and do not turn off any protection of your Mac.
4. If you want to go on: System Settings → Privacy & Security, scroll down, and press **Open Anyway** beside DENBOX AI. macOS warns once more; press **Open** if you are sure.
   From then on it opens like any app. Apple's own guide: https://support.apple.com/en-us/102445
5. If macOS says that the app is **damaged** or contains **malware**, do not open it. Delete it, download it again and compare the checksum.

## If you update

- Replacing the app does not touch your data. A backup beforehand is still wise. One made by 0.16.4 leaves out your skills and files that still wait at the message box.
- After the update, make a new backup once. It holds those, too. Backups made by older versions can still be restored.
- If a temporary chat was open while you made a backup with 0.16, it is in that file. Delete such a file when you have made the new backup.
- After you restore a backup, some things are off until you switch them on again: connections, plugins, skills, scheduled tasks, cloud answers, online legal research and the trust in folders on the Code page.
  If you restored a backup with 0.16 at some time, the same is switched off once at the first start of this version, and the app says so.
  A question that still waited for an answer is asked only when you press the button beside it.
- About twenty kinds of picture models no longer run, for example Moondream, Kimi-VL and Molmo Point, because the code for them comes with limits on its use. DENBOX says so and deletes nothing. The models it recommends are not affected.
- Models you already have need one short test before tasks in Mac apps and on the web: Preferences → Models → Test on this Mac.
- In chats from before 0.17.0, a cloud model, Ollama or LM Studio gets only what such a model was asked itself, and not the instructions of the chat. Older versions did not note where a text came from. Start a new chat if it should know more.
- macOS will ask again for Accessibility and Screen Recording (only for tasks in Mac apps), because this version has a new DENBOX Control. If a switch is already on but does nothing, remove the old entry with the minus button and allow it again.
- Older versions are no longer offered for download. If you may want to go back, keep a copy of the app you have now before you replace it, best 0.16.4: versions before it have faults that 0.16.4 corrects.
  To go back, drag that copy over this one. Before that, choose an MLX model that DENBOX downloaded: 0.16.4 does not know GGUF, Ollama or LM Studio.
  If you have just restored a backup, open this version once more and let it finish first. Otherwise the restored chats are missing in 0.16.4; the data is then in the folder `Backups`.

## Remove it

Drag DENBOX AI to the Trash. Your chats and models stay, in case you come back. To remove them too, do this first: Preferences → Privacy → **Remove data from this Mac…**

## Known faults

- Connected programs run in a sandbox, but they can still see the start settings of other programs that run at the same moment, which may include a password you gave to another connection. Connect only programs you trust.
- Not signed and not notarized. DENBOX AI does not look for new versions by itself.
- Tried on one Mac only (M4 Max, 48 GB, macOS 27), and without a real model on GitHub's Macs with macOS 15. Not tried on macOS 14.
- The engine for GGUF models is new. Before a release it is asked a few easy questions with a small real model on GitHub's Mac, which may use only its processor. It has not been tried on the graphics chip of a person's Mac.
- When memory is short, DENBOX also refuses answers of a cloud model or of another computer, although they need little here. Close other apps and try again.
- Text read from scans can miss or confuse single letters and digits without a warning.
- Voice chat, reading recordings and videos, and making pictures and videos need engines that are not in this download. The app says so.
- Everything else we know: https://github.com/OpenIteration/DENBOX-AI/blob/v0.17.0/docs/KNOWN_ISSUES.md

About DENBOX AI: https://github.com/OpenIteration/DENBOX-AI/blob/v0.17.0/README.md
Licence: the code is under the MIT License. Denbo's artwork is not: all rights reserved. Both: https://github.com/OpenIteration/DENBOX-AI/blob/v0.17.0/README.md#license
Parts by other people and their licences: https://github.com/OpenIteration/DENBOX-AI/blob/v0.17.0/THIRD_PARTY_NOTICES.md
