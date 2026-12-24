# Known issues and release blockers (2026-12-14)

**Status: NOT READY FOR PUBLIC RELEASE.**

Blockers (need the owner): see RELEASE_BLOCKERS.md (signing and notarization, other Macs, cloud token, payment
links, oMLX permission for Qwen4, licence acceptance, hosting). The 0.10.0 package no longer needs the Harbor runtime:
it carries its own and downloads a model from Hugging Face on first launch.

Limitations:
- Public build: speech (voice chat, transcription), picture and video engines are not shipped; those features say so.
  On the owner's Mac they keep working through the linked Harbor engines.
- The coding agent needs a local model that reads pictures (oMLX Qwen4 or a bundled vision model); with a text-only
  or cloud model it explains this instead of starting. Picture descriptions in dropped files likewise.
- Cloud answers are text only and never used in legal cases or voice.
- What a cloud model is not given (0.16.1): files, and every earlier message that was not asked with a cloud model in 0.16.1 or later. That
  includes harmless ones, because older messages carry no sign of where their text came from. Not caught: private text you type or paste
  yourself, notes you saved from a private answer, words from voice chat that you changed in the message box or sent after a restart, and the
  instructions of a chat from a legal case if all its earlier messages were deleted before a cloud model was asked.
- What 0.16.0 already sent to a cloud model cannot be called back.
- An answer can no longer take on the look of the app's own questions (0.16.1), but it can
  still say in plain words that DENBOX asks for something.
- After going back to 0.16.0 or 0.16.1, the problems corrected later are there again.
- A project whose Git data was changed by a command before 0.16.2 is not cleaned or recognised by the update. If you do not trust what ran there, get a fresh
  copy of the project.
- A command of the agent cannot make a new Git repository, change Git's settings or, since 0.16.2, commit in a submodule or a linked worktree. The Code page
  can commit there.
- In any folder of a project, a command of the agent cannot write a file named `info/attributes` or `objects/info/alternates`, because Git gives these names a meaning (0.16.2).
- The agent's sandbox closes files with passwords and keys by their usual names (`.env`, `.pem`, `id_rsa` and others). Under another name it cannot know them.
- "Remove data from this Mac" does not remove passwords of connections or your Hugging Face token from the Keychain. Remove the connections and the
  token in Preferences first, or delete them in the app Keychain Access ("DENBOX AI connection").
- The free memory an answer needs (0.16.1) is an estimate. It was measured on one Mac (M4 Max, 48 GB) with made-up models in the shape of small real
  ones, up to 32,768 tokens; there the estimate was at least 0.6 GB above what was used. No Mac with 8, 16, 24 or 32 GB was tried.
- With 8 GB, do not count on answers: the smallest recommended model needs about 4 GB of free memory for a chat of normal length, which macOS may not
  leave. Voice, tasks in Mac apps and legal cases ask for the longest conversation, about 6 GB with that model and 11 GB with the other two.
- A model whose need cannot be worked out, and your own oMLX, still ask for 25 GB. A very large model that 0.16.0 tried to load can now be refused.
- Open in 0.16.0 to 0.16.4: the test answer after a download is not preceded by a check of free memory.
- Open in 0.16.0 to 0.16.4: Quit and "Restart AI Engine" do not end a model test that is running; it goes on until it is done.
- Open in 0.16.0 to 0.16.4: if two apps with the same name are installed, a task can take the one that is open instead of the usual one. The question before each task shows where the app lies; decline if it is the wrong one.
- Open in 0.16.0 to 0.16.4: a model deleted while it is tested can show up again in the list. Delete it once more.
- Open in 0.16.0 to 0.16.4: a second click on "Check again" starts a second test after the first.
- Open in 0.16.0 to 0.16.4: a model test, or "Run now" of a scheduled task, during voice chat loads a second model beside the one of voice chat. End voice chat first.
- Open in 0.16.0 to 0.16.4: a file that a scheduled task makes for a chat you deleted for good meanwhile stays in `artifacts`, and the task is still announced as finished.
- Open in 0.16.0 to 0.16.4: the line above an answer says "Waiting for available memory" also while a model test runs, and "Loading Qwen4" for every model.
- The Code page pulls and pushes only over https or ssh, and it does not do a step of Git for which a project brings its own program (for example Git LFS set up in the project, or a check before a commit). Use the terminal for these.
- A backup made by a newer version than the one that restores it can be refused. Update first.
- A backup does not contain drafts of documents and the skills you wrote yourself (in 0.16.0 to 0.16.4). They stay in the data folder, in `drafts` and `skills`; copy these two folders if you want to keep them elsewhere, too.
- Browse tasks ask before opening an address that looks as if it did something. They go by words in English, German, French and Spanish and by what the address hands over. Not seen: an address without such a sign, one that leads on to another address by itself, a page that acts as soon as it is open, and an earlier page that "go back" loads again. Give a Browse task only sites you trust with it.
- The same check asks about some plain pages, for example an article on how to cancel an order.
- The settings of a project on the Code page can make a push send tags along with the branch.
- If the database of the legal cases is damaged for good and you restored a backup with an earlier version, connections, plugins, scheduled tasks and the trust in folders are switched off again at every start.
- Since 0.16.3 the app does not contain OpenCV and the parts for D1 and Sapiens2, because of their licences (docs/DEPENDENCIES.md). Models of the type
  `multi_modality` (Janus, DeepSeek-VL), D1 models, Sapiens2, and MiniCPM-OCR with settings that measure small writing are refused with the reason. One
  added earlier stays in the list as ready until it is used or checked again.
- A model that asks for its own program code stays in the list as ready until it is used or checked again; then it is refused with the reason.
- mlx-vlm's image-processor loader asks transformers for `trust_remote_code=True` internally; harmless here because
  repository code is never downloaded and models declaring `auto_map` are refused.
- If DENBOX was installed before Harbor on the same Mac, it keeps its own GPU lock file and the two apps would not
  share one lock (the launcher never replaces a real file with a link).
- Download speed depends on Hugging Face's CDN: 1.6–2 MB/s was observed here, so the 3.1 GB compact model took ~25 min.
- Memory estimates are formulas, labelled as estimates; they were checked against one measurement per model on one Mac.
- Crypto presets ($3–$50) apply to the card option only; the app fetches no prices, so it cannot convert dollars to crypto amounts.
- Microphone status is known only after a first voice chat.
- Window stalls are recorded but cannot be prevented; the app cannot promise zero crashes.
- Verify Model Files reads about 20 GB (a minute or two).
- Window tests write a Bitcoin address to the clipboard (support test).
- Review leftovers (low): a modal Open/Save panel held over 6 s may record a false "window did not respond" event; leaving the Export dialog open over 60 s shows an error although the report is still saved.
- Pre-existing: the compare feature logs a traceback when called without a file name (more suite still passes).
- The `away` suite needs an unlocked screen (it passes when unlocked).

## 2026-12-15 · found on branch claude/sup-01
- Idle processor use with the window on screen is about 4.2 to 4.4% of one core (target 2%). Cause not found.
- A forced kill can lose up to the last half second of typing. A terminate signal no longer does.
- While an answer streams, a half-received table shows as raw text until its row completes.
- On first launch the recommended model's description sits directly against its Download button.
- Images 0.9.0 to 0.10.0 contain the build Mac's folder path and must not be published.
- Fixed 2026-12-15 on claude/sup-01: a password-protected or damaged PDF was accepted as ready and failed only after sending. It is now refused when attached.
- Fixed 2026-12-15 on claude/sup-01: a damaged or password-protected Word, Excel or PowerPoint file was accepted as ready or refused with an unclear reason. It is now refused when attached, with the reason.
- Fixed 2026-12-15 on claude/sup-01: the app did not open when its history file or its "current chat" setting was damaged, and one unreadable attachment record blanked its chat. See `docs/CRASH_RECOVERY.md`.
- Fixed 2026-12-15 on claude/sup-01: Tab reached only text boxes unless macOS keyboard navigation was switched on. Tab now reaches every button.
- Open: the keyboard focus ring was not measured in a test (the test window is not the active window). Sound and video attachments were not sent through the window.
- Fixed 2026-12-15 on claude/sup-01: answers about attachments ended with a stray `Files: [...]` line. While an answer streams the line can still flash before it is removed.
- Fixed 2026-12-15 on claude/sup-01: an attached recording could not be transcribed when the engine ran under oMLX (decoder not found).
- A video is not watched as a film: the model gets still pictures (12, 36 or 108, chosen where the picture changes and spread over the rest) and a transcript with times (15 minutes, 1 hour or 3 hours). What was covered is stated under each answer. Very short events on which nothing much changes can still be missed.
- Fixed 2026-12-15 on claude/sup-01: the copied `Files: [...]` line no longer shows while an answer is written or after Stop.
- Fixed 2026-12-15 on claude/sup-01: a long document was cut at 18,000 characters (PDF: 40 pages) without the model being told. The limits remain; the model is now told what it was and was not given, and says so.
- Fixed 2026-12-15 on claude/sup-01: over long silence the speech engine wrote sentences nobody said. Silence longer than one second is removed before transcription. Not tried: music, loud background noise, several speakers.
- Limits that remain: 18,000 characters per document, 40,000 for all attachments of a message, the sound and picture limits chosen in Preferences, Performance. Files near 4 GB were not tried.
- A new customer cannot have videos or recordings read: the app ships no decoder (ffmpeg) and no speech engine. It says so. On the owner's Mac both exist.
- Knowledge (0.12.0): meaning search uses Apple's built-in model for 20 languages written in the Latin alphabet; other scripts (Chinese, Arabic, Cyrillic …) are found by their words only. Tested with 7 small made-up files, not with hundreds of documents; speed and quality on a large collection are not measured. The check of an answer covers numbers, quotations and passage numbers, not whether a sentence means what its passage says. Adding long files takes time: a made-up 200-page PDF (2,800 sentences) takes 37 s on the M4 Max (133 s in 0.12.0); it runs in the background with progress and Stop. A search then took 15 ms (0.85 s the first time after a start). Scanned PDFs are read by text recognition up to 60 pages.
- Assistants (0.13.0): chat exports do not include assistants or which chat belongs to one, so an imported chat is an ordinary chat. An assistant cannot choose its own model, starter questions or picture. Following instructions was observed for made-up instructions with Qwen4, not measured over many.
- Comparing models (0.14.0): only models listed in Preferences, Models are offered. Each version loads its model afresh (Qwen4 about 5 s, Gemma 3 about 2–3 s here). Nothing judges which answer is better.
- Pages the model writes (games, quizzes) are the model's code: the snake game made in testing played but left its title drawn over the board.
- Not available: routing between models by task, GGUF models, fine-tuning, dragging in other apps. The app does not claim them.
- Fixed 2026-12-15 on claude/sup-01: a save into a folder that cannot be written was not handled (answer, diagnostic report, made file). Each now says it could not save.
- Fixed 2026-12-15 on claude/sup-01: Open Logs did nothing when there was no log file yet. It now shows the data folder and says so.
- Open: the Diagnostics "Export Diagnostic Report" button waits 60 seconds for the save panel; a slower choice shows "The app did not respond in time" although the file is still saved.
- Not automatable: pressing Save on the macOS save panel. Tests show the real panel and simulate only that click.
- A chat window shows its latest 36 turns; earlier ones load with "Load earlier messages". Intended.
- Fixed 2026-12-15 on claude/sup-01: a plain writing request ("Write about 500 words on …") was sometimes delivered as a text file instead of an answer in the chat.
- After the engine dies in the middle of an answer the partial answer says "Stopped before this answer was finished", the same words as after pressing Stop.
- Fixed 2026-12-15 on claude/sup-01 (tests only): test windows opened at the size the last test window was left at. At 960 points the sidebar is hidden by design, and two search suites failed. Test copies now always open at the standard size.
- Browse mode cannot be tested with the network blocked by `sandbox-exec`: WebKit does not run inside it. It needs a person to switch the network off.
- A click in the picture of a window that has already begun when you press the Stop button can still go out. The stop key and the banner stop the helper itself.
