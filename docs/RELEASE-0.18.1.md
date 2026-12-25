# DENBOX AI v0.18.1 — Developer Preview (Unsigned / Not Notarized)

**New: DENBOX can work through a task by itself. Many faults of 0.17.1 are also corrected. If you use 0.17.1 or older, please update.** Your chats, files, models and settings stay as they are. There was no release 0.18.0: its tag is public, but the release was stopped before any download of it was published.

This is a preview for people who like to try things. Apple has not checked this app, and macOS will probably say so. Please read "Install" first.

**Download:** [download page](https://openiteration.github.io/DENBOX-AI-Website/downloads/) or [releases on GitHub](https://github.com/OpenIteration/DENBOX-AI/releases). **[How to install](https://github.com/OpenIteration/DENBOX-AI/blob/v0.18.1/docs/RELEASE-0.18.1.md#install)**

## New: "DENBOX does it alone"

You find it in the menu of the agent beside the message box. You write what you want done. DENBOX looks things up on the web, reads and writes files, calculates and hands over a result with its sources. Before the first step that leaves your Mac, writes a file or runs a program, one card says what it may do and who gets your search words.

Please know this before you rely on it:
- **It can be wrong.** In our tests with the small model it was right about half to two thirds of the time, and no better than the model alone on several kinds of task, such as sums with several conditions and plans.
- **It does not reliably notice false information on pages.** Compare each source with what the answer says.
- Without a web search service that you set up in Preferences → Privacy, it searches only Wikipedia and Crossref, and reads pages whose address you write into the task.
- The small programs it can run were tried on macOS 27 only. Where macOS does not know one of the rules they run under, such a program does not start.
- What you say no to stays asked about: the words of a declined search, the link and the file, what you write under a question, and what you forbid in the task or add later in a common English or German wording, also after the task was stopped or taken up again. A synonym or a translation of a declined word is not always recognised, so read each question.
- Of a long file, the AI model gets only parts, about 8,000 characters chosen by the words of your task. The result says so. Of long web pages, too, it gets parts.
- The files of a task are not in a backup, and leave the chat when a backup is restored. Copy what you want to keep.
- It does not use your Mac apps, does not sign in, send or buy, and does not overwrite or delete your files.

The full description, with the measurements: https://github.com/OpenIteration/DENBOX-AI/blob/v0.18.1/docs/AGENT.md

## What was corrected

- A legal-case or Knowledge document that you read with "Read file or transcribe" now stays on your Mac, like an attached one.
- Documents are read more completely: fields filled into PDF forms, scans with a stamp, empty cells of tables, speaker notes, footnotes. Untidy web pages are read whole.
- A full disk keeps what was there, and more places say what could not be done.
- Editing a message keeps its files, and asking again uses the same skill.
- Formulas in answers are drawn as written. A file is made only when a file is what you asked for.
- The window works better with the keyboard and VoiceOver and when it is small.
- The question before a command says what the command can read.
- “Research online” searches the web only with a colon after it (“Research online: …”). Other sentences that begin so go to the model.
- A chat that had a Knowledge or legal-case file stays on your Mac, also after that message is deleted. Names from a case’s papers and long numbers are kept out of web searches, and more ways of writing a password get their own tick before anything is sent.
- The app says when it could not do something with a file, and an edit is saved only into the chat that shows the file. A backup can be made after a write of a legal case was cut short.
- Legal cases, Knowledge, attached files and recordings keep more of what they read, and name what they did not read.
- The Code page works only with the files of the open project, Undo leaves a file alone that was changed between two of the agent’s edits, and Find and Replace are exact also with letters such as the Turkish İ.
- Browse mode reads more of a page, downloads in the agent’s browser replace a file only when complete, and app control leaves more apps, and what shows or copies a password or key, to you.
- A model download goes on as long as it makes progress, and more local servers and plugins connect as expected.
- Tasks keep the files their programs make (in a table, a cell that starts like a formula gets an apostrophe in front, and the task says so), take web addresses written with https://, http:// or www. or as a site with a path, and say what they left out.
- Text files that are not UTF-8, such as older ones from Windows, are read in their own script. When none fits, DENBOX says so. A short file can be read in the wrong script, so check accented letters: the note names the one that was used.
- Asking for an Excel, Word, PowerPoint or PDF file works in more languages than English, and so does “save that as PDF”.
- A whole legal case can be deleted, under “Documents” in the case. A new case with the name of a stored one says so first. A question about the law that only names a section of the CFR goes to your documents; only a plain lookup goes online, when you have switched that on. If the site cannot be reached, DENBOX no longer says that the section does not exist.
- When a connected tool was sent something and gave no answer, the report says that it is not known whether it was done, and the next call to that tool asks you again, also after “always”.
- “Delete permanently” and “Empty Trash” say which older copies can still hold a chat.
- The panel of a file shows only files of the open chat. The list of tasks keeps the keyboard where it was and tells VoiceOver how a task ended.
- A model folder on an exFAT disk can be added, and a download that goes on by itself waits when Hugging Face limits requests, and then continues.

The full list: https://github.com/OpenIteration/DENBOX-AI/blob/v0.18.1/docs/CHANGELOG.md

## What the small model cannot do

The model DENBOX picks is small enough for an ordinary Mac. It is good for simple questions, texts and simple pictures. Please know:
- **It can be wrong and sound certain.** Check what matters: numbers, names, law, health, money.
- **It does not do tasks in your Mac apps or on web pages that need clicks.** Qwen3-VL-4B passed none of 25 rounds of our test for that. DENBOX does not start such tasks with it.
- **It does small programming tasks only some of the time.** Qwen3-VL-4B did 8 of 12 very small ones right, each tried once. Look at every change before you keep it.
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
- Documents that you added to Knowledge or to a legal case before this version are not read again, and adding the same file again changes nothing. To have them read as this version reads them, remove them and add them again (in Knowledge, or with “Documents” in a case). Removing a document from a case also deletes the saved results of that case, and the document gets a new number when it is added again (D4 instead of D1). Saved case analyses are not made again by themselves. More: https://github.com/OpenIteration/DENBOX-AI/blob/v0.18.1/docs/KNOWN_ISSUES.md
- A chat in which you read a legal-case or Knowledge document with "Read file or transcribe" before this version is not marked. Start a new chat before you ask a cloud model or another program about such things.
- From 0.16: read also "If you update" in the notes of 0.17.0: https://github.com/OpenIteration/DENBOX-AI/blob/v0.18.1/docs/RELEASE-0.17.0.md
- Who is affected by the faults of earlier versions, and what to do, version by version: https://github.com/OpenIteration/DENBOX-AI/blob/v0.18.1/SECURITY.md
- If you may want to go back, keep a copy of the app you have now before you replace it. In 0.17.1 a task that DENBOX did alone stands as work “In Mac apps”, without its files, and deleting the chat there deletes them: copy the files elsewhere first. More: https://github.com/OpenIteration/DENBOX-AI/blob/v0.18.1/docs/INSTALL.md#go-back

## Remove it

Drag DENBOX AI to the Trash. Your chats and models stay, in case you come back. To remove them too, do this first: Preferences → Privacy → **Remove data from this Mac…**

## Known faults

- Connect only programs you trust, and read a command before you allow it. Open only the folder you want to work on, not your whole home folder.
- The changed window was not looked at by a person, and VoiceOver was not run; it was checked in a window that is not shown.
- Not signed and not notarized. DENBOX AI does not look for new versions by itself.
- Tried on one Mac only (M4 Max, 48 GB, macOS 27). Not tried on a person's Mac with macOS 14 or 15.
- Text read from scans can miss or confuse single letters and digits without a warning.
- Voice chat, reading recordings and videos, and making pictures and videos need engines that are not in this download. The app says so.
- Everything else we know: https://github.com/OpenIteration/DENBOX-AI/blob/v0.18.1/docs/KNOWN_ISSUES.md

About DENBOX AI: https://github.com/OpenIteration/DENBOX-AI/blob/v0.18.1/README.md
Licence: the code is under the MIT License. Denbo's artwork is not: all rights reserved. Both: https://github.com/OpenIteration/DENBOX-AI/blob/v0.18.1/README.md#license
Parts by other people and their licences: https://github.com/OpenIteration/DENBOX-AI/blob/v0.18.1/THIRD_PARTY_NOTICES.md
