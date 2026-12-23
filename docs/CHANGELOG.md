# Changelog
## 0.16.1 (development) — unreleased

- **GGUF models.** Preferences → Models → "Use a model folder already on this Mac" also takes a GGUF file, or a folder with all parts of a split one. It runs with a packaged llama.cpp on the graphics chip, in a sandbox without internet access. Text only for now; coding tasks still need an MLX model that reads pictures.
- **Pictures with GGUF models**, for models that come with a picture part (an `mmproj` file) in the same folder. The part must fit the model, and the model must recognise two test pictures on your Mac; otherwise it stays a text model and the page says why. Not yet tested with a real GGUF picture model.
- All engines now sit behind one interface inside the app. What MLX models read and how they are asked is unchanged.
- **What was really tested.** Preferences → Models says for each model whether it gave a test answer with exactly these files, this engine version and these settings. After a change it says "Not tested as it is now" and why, and you can test again. A test answer proves text only.
- **Ollama and LM Studio.** If you already use one of them, connect it in Preferences → Models and one of its models can answer. Off until you press Connect; only the address you enter is contacted. Not yet tested with the real programs. Not used for legal cases, Knowledge, voice or coding tasks.
- "Check a model folder…" checks GGUF files completely: cut-off downloads, missing or mixed-up parts, architecture, chat template.
- **Fixed:** when the record of the chosen model was missing or damaged, an answer could start the owner's own oMLX instead. Now nothing is loaded, and the app says how to choose a model again.
- **Tolly, a companion.** Preferences → Characters has a small lantern robot who used to keep a lighthouse. Start a chat with him, let him answer in a chat you already have, or use him for new chats. He has ten behaviours (chosen by you or picked from the topic), five ways to communicate from silent text to voice and bells, a portrait that shows his mood, and settings for personality, humour, length, language, voice, volume, size and place. He changes the tone, never what the app may do. The usual assistant stays the default, and Tolly is never used in legal cases. (docs/CHARACTERS.md)
- **Small window on top** and an optional menu bar entry for Tolly. Both are off until you choose them.
- **New look: Lighthouse**, copper and deep teal, light or dark with your Mac. It replaces System as the look for people who never chose one; every earlier theme is still in Preferences → General. **High Contrast** is new.
- **Does it fit?** Preferences → Models shows for every model how much memory it needs, as a range, for the length of conversation you choose, and whether that fits this Mac. Open the line to see the parts and which of them are measured or estimated. What a model does not state is shown as not known.
- **Connect PerfLimiter** (Preferences → Performance, off until you choose it). If you use the separate app PerfLimiter, DENBOX can read its memory limit for AI models and plan with it. When the limit changes, the estimates follow while DENBOX is open, and a model that was loaded under the earlier limit can be loaded again with one button. Answers being written are never interrupted, and DENBOX never changes a setting of your Mac. (docs/PERFLIMITER.md)
- **Let DENBOX adapt** (Preferences → Performance, off until you choose it). While this Mac is hot, memory is short, the battery is low or Low Power Mode is on, DENBOX saves power and lets scheduled tasks wait. It waits before it changes back, tells you every change with its reason, and leaves a mode you choose by hand alone until you give it back. It only changes how DENBOX works. (docs/PERFORMANCE.md)
- **Fixed:** when two open programs had the same name, a task in Mac apps asked about the first one it found. Now it asks about the installed one. The question showed the right place of the app before, too.
- **Fixed:** scans and pictures with a lot of small print lost lines without a word: on a made-up page 38 of 200 lines were read correctly, now at least 180. Large pages with small letters take about a second longer.
- **Fixed:** a right answer that names its page ("Page 3 moved the deadline") or its file was marked "Not found in the cited passages". A wrong page number is still reported.
- A model that is not offered because of its size now says so in the same words as its memory estimate.
- The memory used by a model's test answer is now shown in the same GB as the memory of the Mac; it read about 7% too high before.
- Memory: export all notes as a file, or delete all of them at once.
- Releases are published by `.github/workflows/release.yml` from a version tag: build, secret and privacy scan,
  checksums, upload with retries, anonymous download check and automatic withdrawal (docs/RELEASING.md).
- **Fixed:** stopping voice chat at the moment the speech helper ended could leave voice chat busy until restart (macOS answered "operation not permitted" to the stop signal, which was not handled). Found by CI on the v0.16.0 tag.
- **Documents are cited by the right place.** A PowerPoint slide is named by its number in the presentation (slide 10 used to count as slide 2), Excel rows are no longer lost when a program wrote a wrong sheet size, CSV rows stay apart, and words in two styles stay one word. Text marked as deleted in Word is not read.
- **Lost or replaced originals are reported, not cited**, in Knowledge, in legal cases and for files attached to a message. Adding the same file again puts it back.
- **Text recognition reads Chinese and Japanese** and pages that hold only a stamped number beside a scan. Up to 20 scanned pages of an attached PDF are read (6 before), and every text that is cut off now says so.
- A quotation that comes from another passage than the one cited beside it is named under the answer, with the right page.
- **Fixed: a restore ended half way could leave the app with an empty history.** If the Mac switched off or the app was killed while a backup was taking the place of your data, the next start moved the restored history away as well (nothing was deleted; it was in Backups). The exchange now follows a written plan and the next start finishes it.
- Backups also hold files waiting in the message box and your own skills. DENBOX AI 0.16.0 refuses such a backup and says it is from a newer version; it still restores backups without them.
- A file that changes while a backup is written no longer makes the backup unusable; damaged archives and a full disk are always reported in plain words; restored originals of cases and Knowledge are read-only again.
- Connections also work with servers of MCP 2025-11-25 and, for tools, of the current 2026-07-28 (tested against a made-up server only). What is supported and what is not, such as signing in through a browser: docs/MCP_COMPATIBILITY.md.
- **Adding a plugin shows what is not taken over, and why**: hooks (how many commands, and when they would run; DENBOX AI never runs them), programs, connections that cannot work here. One connection that cannot be used no longer stops the whole plugin.
- **Connections for chosen projects.** A new connection may be used only in the projects you allow (Preferences → Tools). Connections you already have stay as they are.
- Before each call of an outside tool DENBOX checks again that the plugin is unchanged and that plugin, connection, tool and project are still allowed, also after you pressed "Use once" and in a task you allowed as a whole.
- Skills marked `disable-model-invocation` are used only when you choose them. A skill that is too long says that its end was left out.
- **Stop now really ends a call to a connected tool.** The program or service is told, and helpers a program left running are ended too. Before, such helpers stayed, and Stop did nothing for some web services.
- A password of a connection is given only to the program or address it was entered for, also after an older backup was restored, and is removed from everything a connected tool sends back or prints. Tools that cannot be used are named.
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
