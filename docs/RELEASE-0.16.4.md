# DENBOX AI v0.16.4 — Developer Preview (Unsigned / Not Notarized)

**This version corrects three security problems. Please update.** Your chats, files, models and settings stay as they are. Nothing else is new.

**What was wrong**
All three are in 0.16.0, 0.16.1, 0.16.2 and 0.16.3. They are fixed. We found them in our own review.
1. **Backups.** Restoring a backup from somebody else could change more than your chats, up to running a program. Restore only backups that you made yourself.
2. **Pull and push on the Code page.** In a project from somebody else that you had trusted, they could run a program or hand your sign-in for the Git server to a stranger.
3. **Browse tasks** could open links and send some forms on a site you had allowed without asking you.

**What to do**
- Update, also if you never restored a backup.
- After the update, make a new backup once (Preferences, General). This version can restore it; a very old one may be refused.
  A backup does not contain drafts of documents and the skills you wrote yourself. They stay in the data folder, in `drafts` and `skills`.
- If you restored a backup from somebody else: look through your connections, plugins, scheduled tasks and the folders on the Code page after the update, and remove what
  you do not know. If you do not fully trust the person it came from, treat this Mac as possibly changed by a stranger's program.
- If you trusted a project from somebody you do not fully trust and pulled or pushed there: make a new token or password at your Git server, and treat this Mac the same way.

**What is different now**
- After a restore, these are off until you switch them on again: connections, plugins, scheduled tasks, cloud answers, online legal research and the trust in folders on the
  Code page. Your chats, files, legal cases, Knowledge and notes come back as they were. Earlier changes of the agent can no longer be undone after a restore.
- If you restored a backup with an earlier version, the same things are switched off once when you first open 0.16.4, and the app tells you. It recognises this by the folder
  with your data from before (`Backups/before-restore-…` in the data folder). If you deleted that folder, please check these things yourself.
- A restore that is interrupted goes on at the next start.
- The Code page is stricter: it pulls and pushes only over https or ssh, and leaves some steps of Git to the terminal, for example in projects with their own Git LFS settings.
  It says so when that happens.
- Browse tasks ask before opening links that look as if they could change something, and show you the whole address. They also ask before sending any form. DENBOX can only go by how an address looks: a site can do something at
  any address, also after it has sent the task on to another one. So give a Browse task only sites you trust with it, above all where you are signed in.

## Install

You need a Mac with Apple silicon and macOS 14 or later. This app has **no Developer ID signature** and is **not notarized by Apple**: Apple has not
checked it, and macOS will probably refuse to open it at first. Do not override that unless you trust the source and have checked the download.

1. Download the disk image and `SHA256SUMS.txt` from this release. In Terminal, `shasum -a 256 <file>` must show the same number as that file.
2. Quit DENBOX AI, open the image and drag DENBOX AI to Applications. Replace the old one.
3. If macOS does not open it, follow Apple's guide: https://support.apple.com/en-us/102445

The two source archives on this page (`libiconv`, `lxml`) are there because of their licences. You do not need them to use the app.

If you come from 0.16.0, 0.16.1 or 0.16.2, please read what was corrected before as well:
https://github.com/OpenIteration/DENBOX-AI/blob/v0.16.4/docs/RELEASE-0.16.3.md and https://github.com/OpenIteration/DENBOX-AI/blob/v0.16.4/docs/RELEASE-0.16.2.md

DENBOX AI does not look for new versions by itself. If you know somebody who uses an older one, please tell them.

Known limitations: https://github.com/OpenIteration/DENBOX-AI/blob/v0.16.4/docs/KNOWN_ISSUES.md
About DENBOX AI and its licence: https://github.com/OpenIteration/DENBOX-AI/blob/v0.16.4/docs/RELEASE-0.16.0.md
