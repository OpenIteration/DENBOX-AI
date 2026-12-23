# Changelog
## 0.16.3 (developer preview: ad hoc signed, not notarized, pre-release) — unreleased, DATE GOES HERE
A correction of what the app contains and of its licence notes. Nothing new. It has all security corrections of 0.16.2. Data of 0.16.0, 0.16.1 and 0.16.2 is used as it is.
- **0.16.0, 0.16.1 and 0.16.2 contained video libraries under the GPL, and our notes named the wrong licence.** They came inside OpenCV (`opencv-python`), a picture library that one of the libraries for models asks for. Our notes said LGPL-2.1. The eight FFmpeg libraries themselves say "GPL version 3 or later", and they were built with x264, x265, vid.stab and Rubber Band, which were inside as well. This version does not contain OpenCV or any of them.
- **They also contained fonts we found no permission for.** 16 fonts inside the package that makes PDFs (`reportlab`) are marked "Adobe Systems … All Rights Reserved", and the package says nothing about using them. One more font there was under the GPL. All of them are gone; documents use the fonts of macOS.
- **Some program code for models had licences with conditions of their own,** which our notes did not name: D1 of Liquid AI (LFM Open License v1.0) and Sapiens2 (Sapiens2 License). That code is gone as well.
- What no longer works: picture models of the type `multi_modality` (Janus, DeepSeek-VL), MiniCPM-OCR if its settings ask to measure small writing (the published model's do not), D1 models of Liquid AI, and Sapiens2. DENBOX says so in the catalog, when you add a folder and before it loads a model you added earlier. The recommended models and all other kinds are as before; pictures, screenshots, PDFs and videos are read in the same way.
- Also left out, because nothing uses them: Windows files of the sound library, a web page of `mlx-audio`, and one part of `scipy` (`scipy.odr`) with the GCC libraries that only it needed.
- The versions of all packages are now fixed for the build. In 0.16.2 three of them (`httpcore2`, `httpx2`, `regex`) differed between the image that was tested and the one that was published.
- The build stops if a library, font or package that says it is under the GPL gets into the app again (`package/gpl.py`). Tried on the 0.16.2 image, it finds 15 files.
## 0.16.2 (developer preview: ad hoc signed, not notarized, pre-release) — 2026-12-23
Corrections only, nothing new. Data of 0.16.0 and 0.16.1 is used as it is.
- **A command could get out of its limits.** A command of the agent that you approved, or a connected program that may change a project, could replace Git's own data in the project. DENBOX's Code page, which runs Git without those limits, could then start a program from there. Both can no longer rename, replace or redirect a `.git` folder, and DENBOX's Git no longer accepts a folder made to look like a repository. Two more files that steer Git (`info/attributes` and `objects/info/alternates`) are closed to them as well; nothing is known that needed this. A project changed before the update is not cleaned by it.
- Files with passwords and keys (such as `.env` and `.pem`) could be read by such a command after it had renamed them. It can no longer rename them.
- **A dropped file could take the place of the window.** A web page file let go on a preview at an unlucky moment opened in place of DENBOX and could ask the app for everything. The window now keeps the page it started with.
- **A page made in a chat could send something out** through WebRTC, which browsers use for calls. That is switched off in the window. Where macOS cannot switch it off, such a page is shown without its script.
- **The Stop button did not end a moving slider in another app at once** (Computer mode). In 30 stops with a made-up app the slider still moved 236 times, the last time 1.07 seconds after Stop; in 30 stops now there was no new movement, only 2 that were already on their way. A click that has already begun can still go out.
- Browse asks before it opens an address the agent put together itself, also on a site you allowed. Addresses from your task or from a page it read need no question.
- A command with invisible characters is refused. In the inputs of a connected tool and in the change of a file they are written out.
- Web lookups in a legal case also hold back names written in capitals or at the start of a sentence, and names of three letters.
- Web search and law lookup ignore the settings file of `curl`, as reading a web page already did.
- Changed on purpose: a command of the agent can no longer commit in a submodule or a linked worktree of Git. The Code page still can.
- The release workflow waits until GitHub lists a new draft. For 0.16.1 it stopped there once and had to be run again.
## 0.16.1 (developer preview: ad hoc signed, not notarized, pre-release) — 2026-12-23
Corrections only, nothing new. Data of 0.16.0 is used as it is.
- **A model folder could run its own program code.** If you added a model from a folder yourself, and it is a picture model whose `config.json` names a `model_file`, the library that loads it ran that Python file. For two kinds of model (`got`, `inkling`), `auto_map` did the same when it was put into the folder after the model was added. DENBOX now refuses such models when you add them and again before every load, also those added earlier, and says what to do. Models downloaded inside DENBOX were not affected, because their Python files are never downloaded.
- **Private text could reach a cloud model.** If you chose a cloud model and went on in an older chat, its earlier messages were sent along. They could come from a legal case the chat was moved, copied or branched out of, from Knowledge, from an agent report, from voice chat or from files. Now a cloud model gets only what a cloud model was asked in the same chat since this version. Everything else stays on this Mac, and the answer says how much was left out.
- Files are no longer sent to a cloud model, and a message from an older chat cannot be asked again there. Both say why and keep your text. This is stricter than needed; a later version will show you the text before it is sent.
- **Every answer asked for 25 GB of free memory, whatever the model**, so a Mac with 8, 16 or 24 GB could not get an answer from a model on it. Now it asks for what the chosen model needs, by the same estimate as in Preferences, Models, and always leaves a part to macOS. If it is not enough, the message says how much is needed, how much is free and what helps. The estimate itself was too low and is higher now. Not tried on a Mac with less than 48 GB.
- **"Remove data from this Mac" left things behind.** The agent's undo copies of your files, your skills, plugins and the private folders of connections stayed in the data folder. They now go to the Trash with your chats.
- Your saved notes still go along to a cloud model. The place where you choose one now says so.
- **An answer could imitate a question of the app**, because text of a model could take on the look of DENBOX's own cards; now it always looks like text, and code keeps its colours.
- Now and then a task in a Mac app ended with "That app is no longer running" although the app was open. DENBOX now asks again before it says so.
- **Fixed:** stopping voice chat at the moment the speech helper ended could leave voice chat busy until restart (macOS answered "operation not permitted" to the stop signal, which was not handled). Found by CI on the v0.16.0 tag.
- Releases are published by `.github/workflows/release.yml` from a version tag: build, secret and privacy scan,
  checksums, upload with retries, anonymous download check and automatic withdrawal (docs/RELEASING.md).
## 0.16.0 (developer preview: ad hoc signed, not notarized, pre-release) — 2026-12-16
- Safer diagnostic reports: Hugging Face and other access tokens, passwords written in settings or addresses, e-mail addresses and personal folder names are removed from the event log and from saved diagnostic reports, including from entries written by earlier versions.
- Check a model folder: Preferences → Models → "Check a model folder…" reads any model folder (MLX, safetensors, GGUF) without running anything and lists every problem at once (missing shards, tokenizer or picture processor, unknown architecture, damaged files, code it asks for, too little memory), each with what to do. Using a folder that cannot work now shows that report instead of one line. Python files that nothing asks for no longer block an import; they are still never run.
- Remove data from this Mac: Preferences → Privacy lets you choose chats, downloaded models, logs or earlier restores and moves them to the Trash, where you can get them back. Uninstalling the app (dragging it to the Trash) keeps your data; docs/INSTALL.md explains both.
- **Back up and restore.** Preferences → General has "Back up chats, files and cases…", which saves one .zip with your chats, notes and settings, files made in chats, legal cases and knowledge documents, plus a list of every file with its checksum. AI models (large; download again) and passwords and tokens (they stay in the Keychain) are not included. "Restore from a backup…" checks every file against that list, shows what the backup holds and asks before anything happens. DENBOX AI then closes and opens again with the backup. Nothing is deleted: the data in use is moved to Backups/before-restore-<time> in the data folder. Damaged, altered or unsafe backups are refused with nothing changed, and a backup that was checked but not confirmed is never applied.
- **Watch your picture being made.** While DENBOX AI is really making a picture or video, the answer shows a moving card in the picture's shape: a field of fine dots with slow bands of light passing over it and a faint shimmer of colour, fading softly at the edges. Above it, what is happening ("Making your picture · FLUX.2 Klein", then "Generating motion · LTX 2.3" for videos). It shows no percentage, because none is known. It scales with the window, works in light and dark themes, stays still with Reduce Motion, pauses when the window is hidden or the card is scrolled away, and disappears when the answer arrives.
- **Keyboard focus is always visible.** Text boxes for notes, prompts and scheduled tasks, and the date of a scheduled task, now show the focus ring when you reach them with Tab, like every other control.
- **Better with VoiceOver.** Notices such as "Chat moved to Trash" or "Backup saved" are now read out. The command list's search field, the name and address boxes and the Hugging Face token field now have names; every other control in 35 screens already had one.
## 0.15.0 (development, not signed for distribution; installed on the owner's Mac 2026-12-16) — 2026-12-16
- **Support button comes alive.** The sidebar's support button now takes turns, every 12 seconds: a golden beer whose foam erupts out of the glass and runs down its sides ("Buy me a beer"), a bitten chocolate-chip cookie that rolls in and drops crumbs ("Share me some cookies"), and a cup of hot coffee with rising steam ("Buy me a hot coffee"). Each opens the same support page, titled after the state clicked; nothing opens it by itself. With Motion set to Reduced, or macOS Reduce Motion, it stays a still beer. The nine crypto options, their checked QR codes and Bitcoin as the default are unchanged.
- **Tests brought up to date** with deliberate wording and layout changes of 0.11–0.14 (temporary chat notice, Preferences search box, agent busy notice); the chats test also records anything that opens the support page.
## 0.14.0 (development, not signed for distribution, not installed) — 2026-12-15
- **Compare models.** In an answer's menu, **Answer again with another model…** asks another model on this Mac for a new version of that answer. The model chosen in Preferences stays as it is. The version pager names the model that wrote each version, and **Side by side** shows all versions together with tokens, speed and load time. **Use this version** shows the one you pick.
- **Games and small tools are real pages.** "Make me a snake game I can play" now makes an HTML page with working code that opens beside the chat. Before, it made a page of text about a game, or code in the chat, depending on the model's guess. Text the model writes around the page is left out. The chat model is told the app shows and runs such pages.
- **Fixed:** after a refused Regenerate, Try again or Answer again with, the message box turned into an edit of the earlier message, so the next message replaced it. Only a genuine edit is given back now.
## 0.13.0 (development, not signed for distribution, not installed) — 2026-12-15
- **Assistants.** Set up a helper once: a name, your instructions (up to 4,000 characters), and if you like, documents from Knowledge. Start chats with it from **Assistants** in the sidebar or from the command list (⌘K). Every answer in its chats follows its instructions. With documents, it answers only from them, names the file and page, and says when they do not cover a question.
- Deleting an assistant keeps its chats and messages as ordinary chats. Copies and branches of its chats keep it.
- If an assistant's documents are removed from Knowledge, or its saved list is damaged, it says so instead of answering from elsewhere.
- The "cites no passage" note names each file once.
- Knowledge adds long documents about 3.5 times faster (a 200-page PDF: 37 s instead of 133 s): one call to the macOS model per passage, and its numbers are read in one step. Search finds the right passage first slightly more often (16 of 18 test questions instead of 15).
## 0.12.0 (development, not signed for distribution, not installed) — 2026-12-15
Compared with 0.11.0:
- **Knowledge: answers from your own documents, with sources.** Preferences → Knowledge: add PDF, Word, PowerPoint, Excel, text, Markdown, CSV and pictures with text. Switch on **Knowledge** below the message box, and answers come only from those files. Every statement carries a number, and a Sources list under the answer names each file and page.
- Search works on this Mac with the language model built into macOS (no download), by meaning and by words together. When the documents do not cover a question, the answer says so instead of answering from general knowledge.
- Each answer is checked before you see it: the sources it cites are listed; numbers and quotations the cited passages do not contain are named; a passage number that does not exist is flagged.
- Files are copied into the DENBOX data folder (your originals are never changed), added in the background with progress and a Stop button, and removed with one click (the copy goes to the Trash).
- Knowledge is never used with a cloud model, and not inside legal cases (they have their own documents).
## 0.11.0 (development image, not signed for distribution, not installed) — 2026-12-15
Compared with 0.10.13:
- **Agent tasks from the chat box and by voice.** Choose "Mac apps" or "the web" for one message, or say "Computer, …" or "Browser, …" in voice chat. Steps, questions, Pause, Stop and the report are in the chat.
- **Every step goes through one door** (`gate.py`): a single-use permission, a record on disk before it is sent, and a result read from the window. No third try of a press that nobody can confirm.
- **New reach in Mac apps:** scrolling, sliders and steppers, controls without a name, text found in the picture of a window, and marked places for what has no name at all. The last two show you the exact place and ask every time.
- **Emergency stop inside the helper:** after ⌃⌥⌘. the helper itself refuses every further step, even if DENBOX hangs.
- **A separate check of the result** under each report, from the record and the window. After a refusal it never says that all is done.
- **Continue this task** for a stopped, failed or interrupted task. It looks at the window again and asks about every step again.
- **Videos and recordings:** the whole length is searched for scenes; up to 108 pictures instead of 3; speech with times, up to 3 hours instead of 10 minutes; files up to 4 GB; long ones are read in parts. Each answer says what was covered.
- **Performance page:** Balanced, Maximum performance, Battery saver; live readings of this Mac; speed of the last answers.
- Fixed: the same button could be pressed many times when an app gave no sign of success.
- Fixed: speech to text could hang for ever on a long recording. It now has time limits, tries again in short pieces and names what it could not hear.
- Fixed after an independent review: "press" on a text field acted like Return without its own question; a panel that came up above an approved place could take the press; the second question of one step was not shown; repeating kept steps could block the agent until a restart; receipts said "confirmed" when an app had quit or a field held something else; coverage of several or very long recordings was overstated; a spoken task replaced an unsent draft.
- The question about a key says which field and window it goes to, and which button Return would press there.
- After this update macOS asks again for Accessibility and Screen Recording, because the app-control helper is a new version (1.1).
## 0.10.0 (development, not installed) — 2026-12-14
- One disk image with everything: a built-in Python 3.12 + MLX runtime (macOS 14+), no other software to install.
- First launch: Get started with recommended local AI, Browse AI models, or cloud AI (opt-in, own token).
- Preferences → Models: installed models, recommendations by memory, Hugging Face search and details (model card as
  text), downloads pinned to a commit with SHA-256 checks, pause/resume/cancel, test answer before use, import a folder.
- Refuses gated models without approval, repository code, pickle-only weights, unsupported types, too little memory.
- The owner's Qwen4 checkpoint keeps running through an existing oMLX, unchanged; never offered to others.
- Health checks follow the chosen model; voice and transcription say when their engine is absent.
- Disk image with background and icon layout; the build checks the app copied out of the image.
## 0.9.1 (development, not installed) — 2026-12-14
- Attachments stage in the draft and are sent with the text only on Send; pictures go to Qwen4 vision; file text is labelled untrusted and can no longer steer which files the app makes.
- Composer state machine; Send disabled unless ready; duplicate-send guard; Reduce Motion.
- Preferences → Diagnostics (8 working controls) and Setup & permissions; first-run Setup in the packaged app.
- Crash and crash-loop detection, AI-engine breaker, watchdog, safe mode, safe repair, redacted local report.
- Buy me a beer: QR decode-back verification, verified copy, card/Apple Pay and PayPal via owner links (off until supplied).
- Build: MANIFEST.sha256, Developer ID / notarization path (blocked without credentials).
