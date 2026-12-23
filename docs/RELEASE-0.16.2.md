# DENBOX AI v0.16.2 — Developer Preview (Unsigned / Not Notarized)

**A security update for 0.16.0 and 0.16.1. Please replace them with it.** Your chats, files, models and settings stay as they are.

**1. A command could get out of its limits.**
Who is affected: you approved commands of the agent in a project, or let a connected program change the files of a project, and the project, a document
or that program came from somebody you do not fully trust. The command was meant to stay inside the project, without the internet and without your
private files. It could prepare the project so that DENBOX itself started a program with your full rights the next time it looked at the project. It could also
read files with passwords and keys in the project (such as `.env` or `.pem`), which are closed to it.
What to do: the update does not clean a project that was changed before. If the description fits, do not go on in that folder. Get a fresh copy from its
source, take over only your own files, and change passwords and keys that were in it. If you saw something you cannot explain, check this Mac too.

**2. A dropped file could take the place of the DENBOX window.**
Who is affected: you dragged a web page file (`.html`) from somebody else onto the preview beside a chat. Most of the time DENBOX took it as an
attachment. If you let go at an unlucky moment, the page opened in place of DENBOX and could then do what DENBOX can do: read your chats and files, for example.
What to do: remember whether the window ever showed a strange page or stayed empty after you dropped a file. If so, and you do not trust the file,
check this Mac and change important passwords. Now nothing can replace the DENBOX window.

**3. A page made in a chat could send something out.**
Who is affected: you opened a page or small tool that a model had made in a chat, after the model had read a text from somebody else. Such pages have no
internet, but one way was open: the one browsers use for calls. A page could send what is written in it or typed into it. It could not read your other chats or files.
What to do: nothing on this Mac. If such a page held something private, count it as possibly seen. Now this way is closed too.

**4. The Stop button did not end a moving slider in another app at once.**
Who is affected: you pressed Stop in DENBOX during a task in Computer mode, while the agent was moving a slider in another app. The slider could go on for
about a second. It was the rest of the step you had allowed, nothing new.
What to do: nothing. Now Stop cuts the movement off. A click that has already begun can still go out.

These problems were found in the project's own review. We know of no case in which somebody used them. We could not see it either: DENBOX AI sends us no reports.

**Smaller corrections**
- Browse asks you before it opens an address that the agent put together itself, also on a site you allowed.
- A command with invisible characters is refused. In other questions such characters are written out, so what you read is what happens.
- Web lookups in a legal case also hold back names from the case written in capitals or at the start of a sentence, and short names.
- Web search and law lookup no longer use the settings file of the Mac's download tool `curl`.

**What is different for you:** a command of the agent can no longer commit in a submodule or in a linked worktree of Git. In an ordinary project it can, and you can
commit everywhere on the Code page. Nothing else changed in the app.

## Install

You need a Mac with Apple silicon and macOS 14 or later. This app has **no Developer ID signature** and is **not notarized by Apple**: Apple has not
checked it, and macOS will probably refuse to open it at first. Do not override that unless you trust the source and have checked the download.

1. Download the disk image and `SHA256SUMS.txt` from this release. In Terminal, `shasum -a 256 <file>` must show the same number as that file.
2. Quit DENBOX AI, open the image and drag DENBOX AI to Applications. Replace the old one.
3. If macOS does not open it, follow Apple's guide: https://support.apple.com/en-us/102445

If you come from 0.16.0, please read what 0.16.1 corrected as well: https://github.com/OpenIteration/DENBOX-AI/blob/v0.16.2/docs/RELEASE-0.16.1.md

DENBOX AI does not look for new versions by itself. If you know somebody who uses 0.16.0 or 0.16.1, please tell them.

Known limitations: https://github.com/OpenIteration/DENBOX-AI/blob/v0.16.2/docs/KNOWN_ISSUES.md
About DENBOX AI and its licence: https://github.com/OpenIteration/DENBOX-AI/blob/v0.16.2/docs/RELEASE-0.16.0.md
