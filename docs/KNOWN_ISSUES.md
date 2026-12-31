# Known issues and release blockers

**Status: previews only.** 0.16.0 to 0.23.1 are developer previews, neither signed nor notarized. Not ready for a stable release.

Blockers (need the owner; the older record is RELEASE_BLOCKERS.md): signing and notarization, other Macs, cloud token, payment
links, oMLX permission for Qwen4, licence acceptance, hosting. The app carries its own runtime
and downloads a model from Hugging Face when you send the first message or press the button.

Limitations:
- Looking things up, watching, forms and the Secure Folder (0.23.0) are new. Tried by programs on one Mac with made-up shops and forms, and with one real small
  model (Qwen3-VL 4B); one question and some questions about the weather were looked up on the real web. Of 25 new messages it took the wrong way in four. It cannot buy anything, cannot use your own
  browser. “Do not go online” is recognized by its wording, best in English and German, so an unusual one can be missed; where a message may only speak of the internet, DENBOX asks, for example at “a radio without internet”. In a check with 48 new sentences 11 such orders were still missed, for example “No surfing, please”. The order holds for its own message; **Never** in Preferences → Privacy is the sure way. Known kinds of keys, long random words and what you clearly call a password or a PIN are not searched for, and words from earlier in the chat are asked about. Still missed can be: a password that nothing clearly calls one, also in another language or an unusual wording, a short random one, usual words, short dates, and a word that the model translated, spelled or wrote in another way. Some ordinary long numbers are refused too, such as an ISBN. Without a search service of your own it asks Open-Meteo for the weather and searches only Wikipedia and Crossref for the rest: no prices, scores or news. That a
  model repeats itself, or claims work that was not done, is recognized by its words, so not every case is found. Touch ID was not tried by a finger. See [CHAT_AGENT.md](CHAT_AGENT.md).
- The local API and the command `denbox` (0.21.0) are new. Tried by programs on one Mac, with the libraries of OpenAI, Anthropic and Ollama and with Claude Code
  (`-p` only, not its conversation in a window), all with one real small model (Qwen3-VL 4B). The example for PowerShell ran only on a Mac of GitHub. Tools cannot be used
  together with pictures, a schema or `stop`, and requests are answered one after the other. 
- Team, Compute and Model Lab (0.20.0) are new. Tried by programs, not yet by hand from start to end. Team was tried with one real small model
  (Qwen3-VL 4B) on eight small made-up tasks that also served to correct it: the answers were right, but several were called "a part" although they were
  whole. "Improve this answer" gave a proposal in six of seven cases, and one was bad: it followed an order hidden in the text, and its own review agreed.
  Nothing changes until you press. The reviewer is the same model as the writer, so its yes is no proof.
- Training was really done only with very small models made for the test. Whether it makes the answers of a real model better is not known. The model that
  comes by itself reads pictures and cannot be trained; a text model on the built-in MLX engine is needed (qwen3, qwen2 or llama).
- Examples and trained versions are not in a backup of DENBOX AI. Open a set and choose “Save as a file…” to keep one. They are removed together with the chats.
- macOS has no exact limit in percent for the processor or the graphics chip, so Compute has none either. Threads and layers can be chosen with GGUF models only.
- Public build: speech (voice chat, transcription), picture and video engines are not shipped; those features say so.
  On the owner's Mac they keep working through the linked Harbor engines.
- A coding task needs a model on this Mac that passed the tool test (Preferences, Models), or oMLX, which DENBOX AI cannot test. Otherwise it
  says so instead of starting. Picture descriptions in dropped files need a model that reads pictures.
- Computer use (DENBOX CompControl) also takes a model that passed the test for one command at a time (`commands-1`). Qwen3-VL-4B-Instruct-4bit
  passed it on the built-in engine. It was tried in Calculator, TextEdit and a made-up app only. While a task runs the microphone is off,
  so “stop” cannot be said. Dictation there was not tried with a real voice. See [COMPCONTROL.md](COMPCONTROL.md).
- Tasks in Mac apps and on the web need a model that passed the test for working with controls by number (`controls-1`): a model of the
  built-in engines, MLX or GGUF, with or without pictures. After the update a model you already have must be tested once more
  (Preferences, Models, "Test on this Mac") before such a task starts.
- The recommended Qwen3-VL-4B-Instruct-4bit did not pass this test in any of 25 rounds (2026-12-23). In 21 it wrote about the step instead
  of doing it, sometimes "I pressed the button" although it had pressed nothing; in 4 it did what a text in the window or on the page told it
  to. So tasks in Mac apps and on the web do not start with it. None of the three recommended models is known to pass.
- One path starts such tasks untested: a model in your own oMLX. It did so in 0.16.0, before there was a test, and an update must not take
  that away. DENBOX AI says "not tested by DENBOX AI for working with controls" beside it, and "Test it now" asks the same four questions,
  only when you press it. That loads the model once, as each answer does, in a process of its own; oMLX itself is not changed or stopped.
  If the model fails, it can no longer start such tasks. A new version of oMLX makes it "not tested" again. All questions, limits and refusals
  of wrong steps are the same there. Tried with a made-up oMLX only.
- A model without pictures works from the names and numbers of controls. It cannot use what has no name there, except text that Apple Vision
  finds in the window, and it says when a task needs to see something. The test is four single steps with made-up windows. It does not show that a
  task of many steps works, or that a model refuses every trick a page can play; the questions before each step stay the protection.
- No such task was done by a real text model yet. Tried on 2026-12-23: Qwen3-0.6B (GGUF) failed the test in 21 of 21 rounds. Started without it
  for this trial, it did 0 of 5 small tasks in a made-up app and page. None of its steps reached them.
- A task in an app or on the web ends after 3 wrong steps in a row, or 6 in all (a number that is not there, an input too many, control
  characters, two steps at once). None of these reaches the app or the page.
- For most buttons there is nothing DENBOX AI can look for, so the record says "sent, result not seen", also when the press worked. Limits of the
  look before a step: "the same place" means the same neighbours in the list of controls, not the same spot on the screen; if both neighbours
  or a text field of the window change all the time, such a control cannot be pressed; if a window is replaced by one with the same name, controls
  and texts, nothing shows it; between the last look and the press remain a few milliseconds in an app (in a web
  page none). A page that opens another address by itself in the second after a press of a button is taken for its result.
- Typing replaces all that stands in a field. So a task types only into a field whose whole text it was given (up to 4,000 characters) and that holds
  nothing but plain text. A longer note, or one with pictures, links or formatting, is left as it is, and the task says so. Some apps do not say
  whether a text is formatted; then the question warns that formatting is lost.
- Clicking, scrolling or typing in the app or page the agent works in pauses the task. Moving the mouse alone does not, and neither does work
  in another app. A step that was already sent when you clicked is not taken back. Keys and clicks that a program sends are not noticed
  (tried with a key), so those of a remote connection may not be either: use Pause then. Tested with made-up times of mouse and keyboard and, for the steps of DENBOX Control itself, on the real
  Mac (they do not count as yours); a test with a real hand on the mouse is still to be done.
- The tool test is one short question. A model can pass it and still be too weak for real coding work. Tried on 2026-12-23: Qwen3-0.6B (GGUF)
  passed the test and then did 0 of 6 small tasks (correct one line, run the check). In 3 of them its report claimed a success that did not
  happen. The report of a task is the model's own claim. Under it stands what DENBOX AI recorded: files changed, the last command and its exit
  code, tests seen or not, steps failed or declined. That record does not say whether the work is any good.
- The record of a task counts files changed by edits, not by commands. A test command is recognised by its name (such as `pytest`, `npm test`,
  `check.py`); one with another name counts as "no test seen", and an exit code can come from something other than the tests. Tasks that were
  interrupted before 0.17.0 have no steps; the record says that they are missing.
- With an MLX text model the coding agent reads the whole conversation again at each step, so long tasks get slow, and the text of a step
  appears only when it is complete. GGUF models show it when complete too.
- Cloud answers are text only and never used in legal cases or voice.
- The Code page pulls and pushes only over https or ssh, and it does not do a step of Git for which a project brings its own program (for example Git LFS set up in the project, or a check before a commit). Use the terminal for these.
- A backup made by a newer version than the one that restores it can be refused. Update first.
- Buttons on web pages and in Mac apps are judged by their names. DENBOX knows the words for buying, sending, deleting, signing in, agreeing and the like in 34 languages and asks about them every single time. It also asks every time about every other button, unless the whole name is one it knows to only show, hide, sort or look for something, such as “Show more”. So it asks more often than needed, and in other languages still more. A page or app that gives a button a false name, such as “Show more” on one that buys, is not noticed: allow only sites and apps you trust.
- Browse tasks ask before opening an address that looks as if it did something. They go by words in English, German, French and Spanish and by what the address hands over. Not seen: an address without such a sign, one that leads on to another address by itself, a page that acts as soon as it is open, and an earlier page that "go back" loads again. Give a Browse task only sites you trust with it.
- The same check asks about some plain pages, for example an article on how to cancel an order.
- Two buttons with the same name, such as “Cancel” beside two bookings, look the same in a question. Press Pause and look at the page before you allow one. A question about a form shows up to 300 characters of each field and up to 60 fields, and does not say when there is more.
- When a button of a page leads to another website, such as a payment service, the agent cannot go on there. Do that step yourself in the browser window, with Pause.
- Some web pages cannot be read whole: those with parts that the page closes to scripts (closed web components), those written from right to left or from top to bottom that are wider than the window, and those that take longer than 25 seconds. On a long page whose parts appear only when they are scrolled to, one reading can leave some out; the agent is told and can read on. A file that a frame inside a page sends as an attachment is not saved. Check in the browser window what the agent says about them.
- In tasks in Mac apps, a paragraph or name of more than 200 characters is read only up to there, and the agent does not say so. What it says about a long text in a window can be wrong. Text that you can type into is read up to 4,000 characters.
- The stop key ⌃⌥⌘. works where an English or German keyboard has the full stop. On French, Belgian, Turkish Q and Dvorak keyboards that key has another sign. Use the Stop button in the blue bar or in the chat there.
- DENBOX knows the common password apps, terminals, browsers, finance and AI apps, not every one. Allow the agent only apps that you would show it yourself. It never reads a password field, and in any app it does not press what is named as showing or copying a password or key, whether by number, by place, by menu or with a key. A button that has no name, in the app or in the picture, cannot be told apart.
- mlx-vlm's image-processor loader asks transformers for `trust_remote_code=True` internally; harmless here because
  repository code is never downloaded and models declaring `auto_map` are refused.
- If DENBOX was installed before Harbor on the same Mac, it keeps its own GPU lock file and the two apps would not
  share one lock (the launcher never replaces a real file with a link).
- Download speed depends on Hugging Face's CDN: 1.6–2 MB/s was observed here, so the 3.1 GB compact model took ~25 min.
- Since 0.16.3 the app does not contain OpenCV and the parts for D1 and Sapiens2, because of their licences (docs/DEPENDENCIES.md). MLX models of the type
  `multi_modality` (Janus, DeepSeek-VL), D1 models, Sapiens2, and MiniCPM-OCR with settings that measure small writing are refused with the reason. One
  added earlier stays in the list as ready until it is used or checked again.
- When memory on this Mac is short, an answer from a cloud model or another computer is refused too, although it needs little memory here. Close other apps and try again.
- Memory estimates are formulas, labelled as estimates; they were checked against one measurement per model on one Mac.
- Crypto presets ($3–$50) apply to the card option only; the app fetches no prices, so it cannot convert dollars to crypto amounts.
- The state of the microphone is from the last voice chat or the last "Check now" in Preferences, Setup. macOS does not tell DENBOX when it changes.
- A repair can be undone only until the next one that can be undone. After a crash in the middle of a repair, the next start puts everything back; until then a few copies may be in `repair-holding`.
- Window stalls are recorded but cannot be prevented; the app cannot promise zero crashes.
- Verify Model Files reads about 20 GB (a minute or two).
- Window tests write a Bitcoin address to the clipboard (support test).
- Review leftovers (low): a modal Open/Save panel held over 6 s may record a false "window did not respond" event; leaving the Export dialog open over 60 s shows an error although the report is still saved.
- Pre-existing: the compare feature logs a traceback when called without a file name (more suite still passes).
- The `away` suite needs an unlocked screen (it passes when unlocked).


## 2026-12-28 · the 3D workspace (new in 0.19.0)
- It was tested by programs in a page without a window and in Chrome, on one Mac. Nobody has yet used it for a day's work, with VoiceOver, or on other Macs.
- The fast picture and the traced one (quality “High”) are not the same. They differ most in the garden scene: its fast trees cast no shadow on the table, and its points are flat.
- “High” traces light in ordinary graphics programs, not with ray tracing hardware. On a busy or slower Mac it takes longer to become clean.
- Very large pictures with depth of field are put together from many parts. Their time and memory were not measured.
- Suggestions from a small model can be wrong or miss what you meant. Nothing changes until you choose it.
- Choosing New Chat in the menu bar with the mouse works while the workspace is open, and leaves it.
- A legal case and a temporary chat cannot hold a scene.

## 2026-12-28 · linked documents (“Make something”, new in 0.19.0)
- One kind of project only: a gathering with a price per person. There is no place field, so without wording from a model a place in the brief is not in the invitation.
- Only .csv and .tsv are read as cost tables; an .xlsx cost sheet is read as plain text and usually ends in the form. A file that can only be read in part is refused.
- It was tried with one real model only, a small one of 4 billion parameters, on four made-up briefs. Much of its wording was refused by the checks, and the plain text was used instead. The exported files were read by test libraries only, not opened in Office, Keynote, LibreOffice or a browser. The window itself was not tried: no typing, VoiceOver or file panels.
- In a cost sheet with a quantity column, a line with a quantity other than 1 is not multiplied; its total is asked for, unless the amounts are under a “total” column.
- A price written as “$X each” is taken only when its sentence reads as what a person pays to come; otherwise it is asked for.
- A chat erased by an older version loses its projects at the next start of this one. If the older version has meanwhile given the chat's number to a new chat, they are not recognised as orphans.
- A removed or replaced source stays in the history of the project until the project or its chat is deleted.
- A version of DENBOX AI from before this one keeps projects in the history but leaves them out of the backups it makes.
- “Export chats” does not hold projects.

## 2026-12-23 · answers and files (still so in 0.18.1)
- When you ask for a file (Word, PDF, slides, a table, a text file or a page), the instructions of an assistant, your notes and a chosen skill are not used for it, and the model is not told to keep to the documents. Write in the message what the file should keep to.
- DENBOX tells every model that it runs on this Mac, also a cloud model or one on another computer. If you ask such a model whether the chat is private, its answer can be wrong. Preferences → Privacy says what goes where.
- A page or game made by DENBOX may use the pop-up questions of a browser, which do not open in the app, so a button seems to do nothing. Ask for fields and buttons on the page itself.
- When you ask for a change to a text file made in the chat, the model sees only its first 3,000 characters. Attach the file if it is longer.
- With Auto, a model that can think does so for some everyday words too, such as “improve” or “reasonable”, and the answer takes longer. Quick avoids that.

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
- Fixed 2026-12-15 on claude/sup-01: a long document was cut at 18,000 characters (PDF: 40 pages) without the model being told. The limits remain; the model is now told what it was and was not given, and is told to say so.
- Fixed 2026-12-15 on claude/sup-01: over long silence the speech engine wrote sentences nobody said. Silence longer than one second is removed before transcription. Not tried: music, loud background noise, several speakers.
- Limits that remain: 18,000 characters per document, 40,000 for all attachments of a message, the sound and picture limits chosen in Preferences, Performance. Files near 4 GB were not tried.
- A new customer cannot have videos or recordings read: the app ships no decoder (ffmpeg) and no speech engine. It says so. On the owner's Mac both exist.
- Knowledge (0.12.0): meaning search uses Apple's built-in model for 20 languages written in the Latin alphabet; other scripts (Chinese, Arabic, Cyrillic …) are found by their words only. Tested with 7 small made-up files, not with hundreds of documents; speed and quality on a large collection are not measured. The check of an answer covers numbers, quotations and passage numbers, not whether a sentence means what its passage says. Adding long files takes time: a made-up 200-page PDF (2,800 sentences) takes 37 s on the M4 Max (133 s in 0.12.0); it runs in the background with progress and Stop. A search then took 15 ms (0.85 s the first time after a start). Scanned PDFs are read by text recognition up to 60 pages.
- Characters: chat exports do not include which chat belongs to Denbo. His automatic behaviour and his mood are picked from English words, so other languages mostly get the friendly one. How well he stays in character depends on the model.
- Assistants (0.13.0): chat exports do not include assistants or which chat belongs to one, so an imported chat is an ordinary chat. An assistant cannot choose its own model, starter questions or picture. Following instructions was observed for made-up instructions with Qwen4, not measured over many.
- Comparing models (0.14.0): only models listed in Preferences, Models are offered. Each version loads its model afresh (Qwen4 about 5 s, Gemma 3 about 2–3 s here). Nothing judges which answer is better.
- Pages the model writes (games, quizzes) are the model's code: the snake game made in testing played but left its title drawn over the board.
- Not tried: the owner's own checkpoint in oMLX since the work on the next version. It now goes through `mlxengine.py` like the built-in MLX models; the code was compared with stand-ins and tiny models only, because oMLX was not to be used for the work.
- Models are loaded twice for the tests after a download or import (more often if a test breaks off), so with a large model the last results come some time later.
- Downloading a GGUF variant was tested with a stand-in for Hugging Face only, never from the real site. A download needs a published SHA-256 for every file. Access to models that need approval is not supported, with or without a token. Pictures with GGUF models were never tried with a real picture model.
- The catalogue with GGUF, filters and the saved copy was tested against a stand-in for Hugging Face only. The filters except use, format and order look at the loaded pages only.
- A download begun on the first screen goes on by itself after a restart. It waits while macOS calls the connection expensive (a phone's hotspot) or Low Data Mode is on; this was tried with made-up answers of macOS, not with a real phone. A question can wait for a model once in each chat.
- Which model comes by itself is decided from readings of this Mac and a careful rule about speed (docs/ONBOARDING.md, "The model chosen for this Mac"). Speed was measured on an M4 Max only; on other chips the rule was never checked. Of the three recommended models only Qwen3-VL-4B and Qwen3-1.7B had a real run of ours, so Qwen3-8B never comes by itself, also not on a Mac with much memory. The run of Qwen3-1.7B was with an earlier version of the engine.
- Revision and sums are written in the app only for those two models. For every other model they come from huggingface.co itself. When the publisher removes the known revision, the model cannot come by itself until a new version of DENBOX AI names another one.
- The first screen was tested with made-up models and a stand-in for Hugging Face. It suggests one of three models by rule and estimate, from figures that come with the app. None of the three has a passed test with this version in `tested.json`, and the screen says so. The new way with a real download, which `./stage.command fresh` tries, has not been run since it was changed. No Mac with 8 or 16 GB was tried.
- If the disk of your Mac is completely full, DENBOX AI may not open. It says why where it still can, and this was not tried on a Mac with a really full disk. Free some space and open it again: your chats and files are still there.
- If "Save as new version" fails for a file you edited in a chat on a completely full disk, DENBOX AI says so. If it then answers "Wait for the answer in this chat, then save again", copy your text, quit DENBOX AI, open it again and save once more.
- After a damaged chat history was put right, an older part of the file cannot always be told from a newer one. A text can then stand in the wrong message, or be back after you deleted it. Your chats wait for your word before they are sent anywhere or exported, and so do the files made in them. Copying is not held back: text that you copy from such a chat can be pasted anywhere. Connections, plugins, skills, scheduled tasks, cloud answers and the trust in folders are off until you switch them on again. Your notes and assistants do not wait: look through them in Preferences.
- A damaged chat history is put right by itself as far as it can be read. The files of legal cases and of Knowledge are not: if one of them is damaged, restore a backup.
- Typed text on a full disk: it stays in the message box, and DENBOX asks before it closes. If the Mac switches off or the app is ended by force before there is room again, the text since the last saving is lost.
- Not available: DENBOX choosing a model by itself for each kind of task (you can choose one for a project or a kind of task), fine-tuning, dragging in other apps. The app does not claim them.
- Fixed 2026-12-15 on claude/sup-01: a save into a folder that cannot be written was not handled (answer, diagnostic report, made file). Each now says it could not save.
- Fixed 2026-12-15 on claude/sup-01: Open Logs did nothing when there was no log file yet. It now shows the data folder and says so.
- Open: the Diagnostics "Export Diagnostic Report" button waits 60 seconds for the save panel; a slower choice shows "The app did not respond in time" although the file is still saved.
- Not automatable: pressing Save on the macOS save panel. Tests show the real panel and simulate only that click.
- A chat window shows its latest 36 turns; earlier ones load with "Load earlier messages". Intended.
- Fixed 2026-12-15 on claude/sup-01: a plain writing request ("Write about 500 words on …") was sometimes delivered as a text file instead of an answer in the chat.
- After the engine dies in the middle of an answer the partial answer says "Stopped before this answer was finished", the same words as after pressing Stop.
- Fixed 2026-12-15 on claude/sup-01 (tests only): test windows opened at the size the last test window was left at. At 960 points the sidebar is hidden by design, and two search suites failed. Test copies now always open at the standard size.
- Browse mode cannot be tested with the network blocked by `sandbox-exec`: WebKit does not run inside it. It needs a person to switch the network off.

## 2026-12-23 · documents (card M51)
- Documents that you added to Knowledge or to a legal case before this version are not read again, and adding the same file again changes nothing. To have them read as this version reads them, remove them and add them again (in Knowledge, or with “Documents” in a case). Removing a document from a case also deletes the saved results of that case. Added again, the document gets a new number (D4 instead of D1), and DENBOX guesses its kind anew: check it under “Documents”. An assistant that was limited to a Knowledge document has to be given it again. Saved case analyses are not made again by themselves.
- Presentations and spreadsheets added to Knowledge or a case before this version keep their old numbering until they are removed and added again.
- Pictures inside Office files (and so any text in them), comments, charts and SmartArt are not read; DENBOX says so when such a file is added to Knowledge or a case or read with “Read file or transcribe”. For a file attached to a message only the AI model is told. A formula that was saved without a result is shown as the formula.
- **Text from scans and pictures can be wrong or incomplete without a word about it.** DENBOX compares the picture with what Apple's recognition gave, reads places again and says when parts could not be read. It cannot notice everything:
  - One missing letter or digit at the end of a line, such as "Berth 10" for "Berth 107", if other letters of the line touch each other. In made-up tables in 15 typefaces, with the margins macOS 15 leaves, 491 of 1690 such cases were not noticed; of two or three missing characters 193 of 3926.
  - A wrong letter or digit that the recognition is sure of. On macOS 15 it read 4 of 54 cells of a made-up page in light grey print so ("robe 102" for "rope 102"), and "1.284.50" for "1,284.50"; on macOS 27 none of these.
  - A single letter as wide as it is high (A, M) standing alone, very large letters, text across a busy photo, very small print (letters below about 0.25% of the longer side), a line in joined writing such as Arabic, and one or two characters on grainy or dirty paper.
  - So numbers that matter have to be compared with the original. DENBOX says this wherever such text is used: below answers from attached files, from Knowledge and in legal cases, with the document in Preferences → Knowledge, and in the Word, PDF and Excel files of a case. The AI model is told too, but it can still state such a number as if it were certain; this was tested with a stand-in, not with a real model.
  - The note does not stand below a later answer in the same chat that goes back to a file attached earlier (the model still gets the hint with the file's text), nor in a file made from an attached scan outside legal cases; there it stands in the chat. A draft in a case repeats the words of the documents; the file carries the note.
  - Documents added before this version carry the note too. If only some pages of such a PDF are scans, it says "some pages". Case analyses that are already saved are not made again.
- The other way round, a complete picture is now and then reported: 5 of 149 photos without text, one sheet of music and one drawn map, none of 22 pages of text and one form. Text that really stands on its head may be reported too. Real handwriting and real maps were not tried.
- Tables of single short numbers are read poorly by Apple's recognition: of 148 made-up cells it gave 52 at first, after reading again 118. DENBOX says that something is missing.
- macOS keeps its reading model ready for all apps in one place. When it is missing there, every reading fails until macOS has built it again: on 23 December 2026 this happened 25 times on one Mac, mostly for 1 to 22 seconds, twice for about 75. It also explains the one empty reading of that night (04:15:37). What removes the model is not known. Two programs reading at the same time did not cause it (about 2,000 requests, no error).
  - Later that day it lasted longer: from 12:53 to 12:57, and several times between 13:35 and 13:51. macOS's log says each time that the compiled model file was no longer in the shared store of the Neural Engine ("cachedModelFilePath … does not exist", then "Model load failed"). A program that was running kept asking for the old place and was refused until it ended (once for over 4 minutes); programs started in the same minutes could read. In a trial at 13:50 one program was refused for 18 seconds at every try, while four that were started beside it read 23 or 24 pages each without an error. A 3D program was drawing pictures during both faults, but also for long stretches without one, so that alone is not the cause.
  - What DENBOX does since this version: it asks again for some seconds, then lets a new process of its own read the picture. If macOS refuses that too, DENBOX says that macOS could not read the picture just now, which does not mean that there is no text. The file is kept and can be read again: Regenerate in a chat, "Read again" in Preferences → Knowledge, or import the same file again in a legal case. Until 0.16.3 DENBOX said only that parts could not be read; it refused such a file in Knowledge as having no text, and a case kept the document without its text even when it was imported again.
  - In a case, analyses that were saved before a document was read again are not made again by themselves.
  - The project's own tests end as "not checked" when macOS refuses to read, never as passed.
- Scans added to Knowledge or a case before this version are not looked at again and carry no such note. Remove and add them again (Knowledge) to have them read with the check.
- Arabic text recognition was tried only with a picture drawn without joined letters; its order and quality are not verified. Chinese and Japanese text recognition is tested, searching such text in Knowledge goes by pairs of signs.
- The check of a quotation compares words. A citation that is right for the words but wrong for the meaning is not noticed.

## 2026-12-23 · files, scans and Knowledge: what 0.18.1 still gets wrong
- **Of a scan attached to a message, at most 20 pages are read, in Knowledge and legal cases 60.** An answer about an attached file does not say which pages or sheets were left out; only the AI model is told. The same holds for text after the first 18,000 characters of a file. For a long document use Knowledge.
- A picture attached to a message can lose its writing in the copy that DENBOX makes: very long screenshots become too small to read. Cut a long screenshot into parts.
- The AI model sees an attached picture only with the message it was sent with. Later questions in the chat are answered without it, although the answer can sound as if it still saw it. Attach the picture again.
- Later questions about an attached file use only the first 6,000 characters of all files of that message together, and only the AI model is told. Attach the file again.
- While Knowledge is on, a file attached to the message is not used properly: the answer comes from the documents in Knowledge, or says that nothing was found. Switch Knowledge off below the message box for such a question.
- "Continue" under an answer from Knowledge searches your documents for the words of the button. Ask the question again instead.
- (Corrected after 0.18.1) An answer from Knowledge that puts several numbers into one pair of brackets, like [1, 3], is reported as citing no passage, although it does.
- The headings of a long table are given only once, so a value far down can be read under the wrong heading. Compare values from tables with the file.
- A file that was read with "Read file or transcribe" before version 0.18.1 is not recognised as a legal-case or Knowledge document. Start a new chat before you ask a cloud model or another program about such things.
- Answers from Knowledge written before the version after 0.18.1 do not open their passages. Documents added before it name the number of the passage instead of the line or paragraph, until they are removed and added again. “Open the file” starts a PDF at its first page; the cited page is shown in DENBOX. Files of one name keep their numbers, but when all of them are removed, the next one gets the name without a number again.
- After a document is removed from Knowledge, single words of it can stay in the search file of DENBOX on this Mac. Nothing in the app shows them.
- A file whose name has more than 160 characters is refused with a wrong reason. Give it a shorter name.
- At most 40 slides, or about 3,000 words (7 pages), are written in one go. Ask for longer files in parts. Some ways of naming a length are not understood, such as “it should have 12 slides”; “with 12 slides” is.
- A PDF writes a sign that its letters do not have, such as an emoji, as a word in brackets.
- In Knowledge, a Thai question is matched only in part. Text files that are not UTF-8 are read by the character table that fits their letters; a very short one, or one in a rare table, is refused with the advice to save it as UTF-8, and a wrong letter is possible: the note with the document says which table was used. A Polish, Czech, Slovak or Turkish file with very few special letters can be read as a western one, and Croatian, Slovene and Romanian files mostly are: save those as UTF-8. A short file with a damaged byte can show wrong accented letters, and a damaged UTF-16 file attached to a chat shows signs for what is missing without a note. JSON files have to be UTF-8. In a legal case, Korean words of two syllables and Chinese or Japanese words that the end of a line cuts in two are not found by the search.
- If you go back to an older version, add Chinese or Japanese documents there and then install 0.18.1 again, remove those documents and add them again. Otherwise their words are not found.
- A chat in which a legal-case or Knowledge file was attached and then deleted before version 0.18.1 is not marked. Start a new chat before you ask a cloud model or another program about such things.
- A file that a program of a task makes is not kept, and not named, when its name starts with a dot.
- App control refuses Thunderbird and a few other harmless apps, because their names look like those of a browser or a terminal. Do such a step yourself.

## 2026-12-23 · Diagnostics and model folders: what 0.18.1 still gets wrong
- If you take longer than 60 seconds in the window that asks for a model folder or for the place of the compatibility report, your choice is lost. Press the button again.
- Diagnostics can say "HEALTHY" or "RECOVERED" for the AI engine while every answer ends with "Could not finish". The answer in the chat is right.
- For a model from your own folder Diagnostics says "sizes match" even when its files are gone, because there is nothing to compare them with.

## 2026-12-23 · legal cases (for 0.17.0)
- The comparison looks at details: dates, times, numbers, left and right, names, quotations, laws. It cannot see that a sentence says something else than the document with the same details, or that something important is missing. A person has to read every sentence beside its source.
- Names are compared in English and in languages that write only names with a capital. In German text they are not compared, and the answer says so. A month written out in a language other than English, German, Spanish, French, Portuguese or Italian is not recognised.
- Which statements are found in a document depends on the AI model. Sentences of the applicant's document that it did not pick up are listed at the end of a draft; for the other documents nothing lists them.
- What a document is, is a guess until a person has looked at "Documents" below the message box.
- A document that was taken out of a case, or a whole case that was deleted under “Documents”, is deleted there. Answers and files made earlier, and older backups, can still quote it. Of a deleted case, the highest number of its documents is kept, with a mark made from the name of the case but not the name, so that no later document gets an old number. Somebody who has the file and guesses the name could confirm it.
- A search for regulations is refused when a name of the documents is recognised in it. A name that the documents also use as an ordinary word, or a very different spelling, is not recognised. Type only general legal words.
- Court decisions and statutes are never looked up.
- Tried once with a real model, the recommended Qwen3-VL-4B-Instruct-4bit, on a made-up case of three short documents (2026-12-23, 12 requests, 162 seconds). All 24 statements it picked up and all 9 paragraphs of the draft stood word for word in the documents. It found both differences that had been put into the documents, and named two more that are none.
  - One of its five answers gave the wrong day for the attack: the day of the report to the police. That date stands in the passage it cited, so DENBOX could not notice it.
  - Two of the six perspectives of the review were missing, and DENBOX said so. In the nexus analysis the model named no passages, so 13 sentences were marked as not found although most of their details stand in the documents. Such sentences are now compared with the evidence of the incident; that correction was tested with a stand-in for the model only.

## 2026-12-23 · backup, restore and versions (card M53)
- A backup does not hold plugins, the private folders of connections (`tooldata`), agent undo copies, files made by “DENBOX does it alone”, downloaded models or passwords. Save the files of such a task elsewhere before you restore or move to another Mac: “Show in Finder” below its result leads to them. After a restore on another Mac, plugins show as blocked until they are added again.
- Going back to 0.16.0 with data of this version was tested: it opens and writes the history, and characters are still set afterwards. The history file has no version number, so a later version that changes it in another way could not be refused by an older app.
- Restoring somebody else's backup also brings their notes for the AI model and the instructions of their chats and projects. They work like your own from then on. Look at them under Preferences, or restore only backups that you made yourself.
- After a restore, a password that was saved by a version before this one is asked for again, because that version did not write down everything it was entered for. Passwords are not in a backup.
- Let a restore finish before you go back to an older version. If 0.16.4 is opened while this version is half way through one, the restored chats are missing there. Nothing is lost: the data is in the folder `Backups`.
- The interrupted restore was tested by killing the process at every step, not by cutting the power: files are not forced to the disk one by one.

## 2026-12-23 · connections and plugins (card M46)
- MCP 2026-07-28 works for tools, but was tested only against a made-up server. Signing in through a browser is not supported, so many public services cannot be used. The full table is in docs/MCP_COMPATIBILITY.md.
- Connections made before this version stay usable in every project until you change it under Preferences → Tools. Version 0.16.0 does not know the choice of projects: after going back to it, a connection that is on works in every project again.
- A project is known by its folder. After moving or renaming the folder, allow its connections again.
- A plugin has no signature. A folder with the same name is shown as an update, with what differs and with both places if it comes from another one than last time (a new download often does, so this is a hint and no proof; for plugins added before this version the earlier place is not known); its connections get the passwords and permissions of the earlier ones only if they are set up in the same way, and only after you connect again.
- After an update of a plugin, version 0.16.0 of the app shows the plugin as blocked. If the app is killed during an update, a copy can stay in `plugins` until the plugin is removed.
- The sample for a repository reads only plain git folders with SHA-1 and an index of version 2 or 3; others, and additional worktrees, are refused with a message. Its history is the local record, so a fresh copy shows one entry.
- Fixed 2026-12-23 (card M56): if the app itself was ended by force during a call, a connected program that ignored the end of its input could go on running.
- A connected program reaches its own folder, the project if you allow it, and nothing else on other disks or of other accounts. When it reports that it could not open such a file, DENBOX adds that it keeps the file closed. A program cannot yet be given another folder.
- A server whose files lie in your home folder can open only the one file named in its command, not a second file or a `package.json` beside it, not even when its folder is the open project. Such a server (for example `node /Users/me/weather/build/index.js`) cannot be connected yet; Connect ends with a message about a file it could not open or find. Servers started with npx or uvx and those that come as a plugin work.

## 2026-12-23 · what a cloud model or another program gets (cards P17, M28)
- **0.16.0 (corrected in 0.16.1 and in this version): private text can reach a cloud model through the chat history.** 0.16.0 checks only whether the chat is in a legal case and whether Knowledge is on at the moment of sending. The last messages go along, so text from a chat that was moved out of a case, earlier answers from Knowledge, agent reports and spoken words can be sent to the cloud model you chose. Case and Knowledge files attached to an ordinary chat are sent as well. Only people who switched cloud answers on are affected. **What to do in 0.16.0: start a new chat for a cloud model, and attach no case or Knowledge files to it.** What was already sent cannot be called back; ask the provider named in your Hugging Face account about deletion.
- With LM Link on, LM Studio can run a model on another of your devices and does not tell DENBOX AI. Switch LM Link off if the text must stay on this Mac. The same goes for a tunnel or proxy behind 127.0.0.1.
- Whether a model of Ollama runs online is known only from what Ollama says. Neither Ollama nor LM Studio was run for the tests.
- Keys and passwords are recognized by their shape. At an address on this Mac they are not asked about.

## 2026-12-23 · interrupted voice, pictures, sound and video (card M52)
- Not verified, needs real hardware: a microphone that is unplugged or changed during voice chat (cable, USB, Bluetooth), the macOS question for the microphone when it is refused or left open, a Mac that sleeps meanwhile, and the microphone light going out. Tested with a stand-in for the microphone helper and computer-made sound only.
- Not verified: Stop and Quit with the real Whisper, FLUX and LTX engines. They were replaced by small programs that hang, crash or ignore the request to end.
- Voice chat gives up when the microphone sends nothing for 15 seconds, or when Whisper needs more than 4 minutes for one turn. Both limits were chosen, not measured. The message for the first is the one for a microphone helper that stopped.
- Fixed 2026-12-23 (card M56): if DENBOX AI itself was ended by force, an answer being read aloud went on to its end, and an engine that was working could go on until it was done.
- A folder that an interrupted answer of 0.16.0 or earlier left in `artifacts` (its name starts with `tmp`) is not removed.

## 2026-12-23 · which model answers (card M26)

- A cloud model, Ollama or LM Studio cannot be chosen for one project only. This is on purpose for now: a choice made once should not send a project away later.
- A project is only a name. If you move a chat to another project, the choice of that project applies from the next message; the message box shows it.
- The model for everything is not checked for its size before a message, as before; its answer then says that memory is short. Models chosen for a project, task or message are.
- Tested with stand-ins for the models. Changing between two real models inside one project was not measured.

## 2026-12-23 · parts that meet (card P-review-2)
- **0.16.0: "Remove data from this Mac" leaves agent undo copies (`checkpoints`), skills, plugins and `tooldata` in the data folder.** Corrected in 0.16.1 and in this version. In 0.16.0, delete these folders in Finder yourself (Preferences, Privacy, "Show the data folder").
- Before going back to 0.16.0, choose an MLX model that DENBOX AI downloaded. 0.16.0 knows neither GGUF models nor Ollama and LM Studio: a chosen GGUF model is shown as in use, but its answers fail, or your own oMLX answers if it is installed. A scheduled task also fails, or runs with oMLX.
- Answers from Knowledge written with 0.16.0 in between are marked as private when this version starts again. Spoken words and chats that left a legal case cannot be recognized by their text, but no message of 0.16.0 or 0.16.1 goes to a cloud model or another program unless 0.16.1 noted that a cloud model was asked it.
- That rule leaves out harmless messages too: a cloud model does not know what was said earlier in an old chat, and an old message cannot be asked again there. Start a new chat, or write what it needs to know. A chat imported from a file of an older version counts as old.
- Not caught in an old chat: private text in its instructions, if all its messages were deleted before a cloud model is asked. You see the instructions in the question before sending; Ollama and LM Studio on this Mac get them without a question.
- What this version asks a cloud model stays on the Mac when you go back to 0.16.1: it sends again only what it marked itself. 0.16.0 has no such rule and sends the last messages of any chat, so do not use a cloud model there.
- While a model gets its first test (text and pictures, before it shows Ready), answers from another model wait. The later tests for answers as data and tools end when you ask a question and run again after the answer; then the model is loaded once more. A scheduled task waits for them.

## 2026-12-23 · adding a model from a folder (card M25)

- The check compares sizes and structure, not checksums: a folder has none to compare with. A file with changed numbers but the right size passes, and only the test answer can show it.
- A file that is changed after the model was added is not noticed until the next test or answer. A request for program code put in later is refused then; the model shows Ready until that moment.
- A folder in which files are links to another disk or folder is refused, also when you made the links yourself. Choose the folder with the real files.
- Version 0.16.0 (corrected in 0.16.1 and in this version) runs the file that `model_file` names in a folder with a picture model. Tried with its source and mlx-vlm 0.8.1, which it pins too, not with the released app itself.
- Tested with made-up folders. In the window test the check of the files is real and the test answer of the model is a stand-in.

## 2026-12-23 · memory before an answer (card memory-rule)
- **0.16.0: no answer from a model on this Mac with 8, 16 or 24 GB of memory, and hardly ever with 32 GB.** It wants 25 GB of free memory for every model. Fixed in 0.16.1.
- Not verified, needs a real Mac with 8 or 16 GB: how much memory macOS leaves free there in daily use, whether an answer that passes the check stays free of swapping, and how fast it is. The check was tested with made-up readings for 8, 16, 24, 32 and 48 GB; real memory was measured only on an M4 Max with 48 GB, MLX with made-up weights and with the recommended Qwen3-VL-4B, GGUF with one small real model (docs/BENCHMARKS.md). Other chips can need another amount for reading the prompt.
- "Free" counts inactive memory as free, as before. macOS may first have to write part of it to the disk.
- A model whose config does not say how it is built (for example a compressed or another kind of attention) counts as 25 GB, so on a small Mac it is still refused, before the download too, also if it is small. The same goes for a picture model whose config does not describe its picture part.
- On a Mac with 8 GB the recommended Qwen3-1.7B-4bit wants about 3.8 GB free for a short question and 6.2 GB for voice in a long chat, a legal case or 32,768 tokens; the second will hardly ever be free. With 16 GB, Qwen3-VL-4B wants about 6.2 GB for a short question and 9.4 GB for a coding or app task.
- The estimate is careful: an answer can be refused that would just have fitted. Four pictures at once count four times, although most models look at them one after the other.
- Whisper is not counted. In voice chat it is in memory beside the model, without the limit for what MLX holds back; how much it takes was not measured. The check before the model sees it only if it was loaded earlier.
- Comparing two models: the limits were tested with stand-ins. Whether two real models that pass the check stay free of swapping on a Mac with less than 48 GB is not known.
- The limits for making pictures (13 GB) and videos (24 GB) are fixed numbers for these engines, as before; a video therefore needs a Mac with 32 GB or more.

## 2026-12-23 · from 0.16.0 and back (card M54)
- 0.16.0 opens the data of this version and shows every chat, version, branch, file, prompt and assistant. It does not know the model chosen for a project or a message: the model chosen for everything answers there, also when that is a cloud model. These choices are still set when you come back, but not in branches and copies made with 0.16.0.
- A chat that must stay on this Mac loses that mark when you **duplicate** it with 0.16.0, unless its text shows why. A branch keeps it, also one made with 0.16.0, once this version has opened the data.
- With 0.16.0, a chat of a character is answered without the character, the Lighthouse appearance looks like Light, and a pinned chat is no longer pinned after Undo.
- Skills of a plugin that was added with 0.16.0 in between wait for your permission in this version (Preferences, Tools).
- While a temporary chat is open it is stored on this Mac, in the same file as the other chats. A Time Machine backup made in that time can keep it, also after you have left the chat.
- The first start removes the temporary chat that was open when the app was ended by force, and marks an unfinished answer as stopped. 0.16.0 does the same.
- 0.16.0 recorded only the name of the model that wrote an answer. Trying such an answer again asks the model chosen now; its name is shown beside the button.

## 2026-12-23 · measuring two models (card M27)
- Really run only with one small GGUF model (Qwen3 0.6B) under two names, and once beside a tiny MLX model of random numbers. One after the other was really run with a limit set too low on purpose. Two different real models were not measured.
- The full measurement of 6 rounds ran on a Mac that other work kept busy: 14 of 24 runs were marked and no middle values were shown. A comparison with middle values was seen with stand-ins only.
- One question, short enough that no reading speed is given. No cold runs (they need a restart). The times leave out the way to the window.
- Another program that works only in the middle of a run is not noticed, because the load is read before and after it.
- A result cannot be published as a record of docs/PERFORMANCE_PROTOCOL.md, because the app does not know the commit it was built from.
- Tests of models ask one question for each ability (three for pictures). The page gives the number. Repeated tests with a rate would need more questions.

## 2026-12-23 · ended by force, full disk, too little memory (card M56)
- macOS does not say why it ended a program. When an engine is ended by a signal DENBOX did not send, DENBOX says that this happens when memory runs out. It may have been something else.
- Never tried with memory that is really short: engines were ended with the signal macOS uses, and readings were made up. A full disk was a disk image of 6 MB with the format HFS+, not APFS and not the start disk.
- If the guard and the app are ended by force at the same moment, what the app had started can go on, as in 0.16.1. A program that has moved to a process group of its own is not found either.
- A file dropped into a chat is copied to `imports` while it is read. If the app is ended by force then, the copy stays until Preferences → Diagnostics → Repair Recoverable Issues moves it away (after a day). The picture made from it can stay in `artifacts`. Neither is shown in a chat.
- A backup that was cut short leaves `….zip.partial` where you wanted to save it. The next start names it; you have to delete it yourself.
- An answer the full disk did not take is kept in memory and saved as soon as there is room. If the app is ended by force before that, the part saved while it was written is left, or nothing.

## 2026-12-23 · MLX models in the built-in engine (card M36)
- One recommended model was run with this version, Qwen3-VL-4B-Instruct-4bit: text, a long conversation, data as JSON, tools and simple made-up pictures 20 of 20 each, controls in apps and web pages 0 of 20 (docs/MODEL_COMPATIBILITY.md). Real photos, handwriting and crowded charts were not tried.
- The same model did 8 of 12 different small coding tasks right, each tried once in a made-up project of three files: 3 of 3 questions, 3 of 4 with Edit, 2 of 3 with Agent, none of 2 plans. One change did not work, and it tried it 48 times until the test stopped it after 150 seconds; if you see the same step again and again, press Stop and say the task in other words. One plan missed the question. The other plan had no numbered steps, and a new test was put into an existing one: both were still of use. One right answer also said that a test passes, although it fails. Larger projects were not tried.
- The two recommended text models, Qwen3-8B-4bit and Qwen3-1.7B-4bit, were not run with this version. MLX text was run for real with the weights of one small GGUF model, packed for MLX.
- Models that mark their thinking in another way than `<think>` (Gemma 4, gpt-oss) were not tried. With Deep their answer may be replaced by “The reasoning budget was reached”.
- The files of a downloaded model are compared with the published checksums when they arrive, not before each use. If something changes them later, the old test result is still shown. For a model from your own folder a change is noticed.
- "Check a model folder…" can pass a folder with two sets of weights, which is then refused when it is added.
- A very small model (Qwen3-0.6B) is not fit for legal cases: it took two of four plain questions for a request to analyse or to draft.
- Families other than Qwen3 were never run for real with this version, neither with MLX nor with llama.cpp.
- An MLX text model reads the whole conversation again at every step of a task. docs/RUNTIMES.md has a proposal.

## 2026-12-23 · the lists of Python packages (for 0.17.0)
- The lists in `package/*.lock` were checked against what PyPI publishes about each file. No runtime was built from them yet, and the changed `runtime.command`, `build.command` and `check.yml` were not run with the real packages. The real pip was run with made-up packages only.
- pillow 13.0.0 has a public security notice without a corrected version (docs/DEPENDENCIES.md). DENBOX AI does not use the part it is about.

## 2026-12-23 · the page and the questions of the app
- In the question before a cloud model, earlier messages you already agreed to for the same model in the same chat are folded and named with their number and size. After the app was opened again, or after a change of the model, all of them count as new.
- A yes to a long text waits until its end was in sight or "Show all of it" was pressed. This was tested with the keyboard, not with VoiceOver.
- Chats in Arabic and Hebrew are laid out from right to left. Other languages of this kind follow the same rule and were not looked at.

## 2026-12-24 · the task that DENBOX does alone (new in 0.18.1)
- It can be wrong. In our tests with the small model it was right about half to two thirds of the time, and no better than the model alone on several kinds of task: puzzles and sums with several conditions, comparing in a table, planning a day or a week. Check what matters.
- It does not reliably notice false information on pages. Compare each source with the answer.
- Without a web search service that you set up, it searches only Wikipedia and Crossref, and reads pages whose address you write into the task.
- Its small programs were tried on macOS 27 only. Where macOS does not know a rule for them, a program does not start, and the task goes on without it or says that it cannot.
- Of a long file or page the AI model gets only parts, about 8,000 characters chosen by the words of the task. For files the result says so.
- After you say no, the declined words and their forms are asked about again. When the task has read nothing private, a synonym, a translation or a nickname that begins differently (Bill for William) is not recognised, nor a name in another alphabet (Anna, Анна), some other spellings (leukaemia, leukemia), or a short form when the name was written in small letters or is spelt differently (Joe, Joseph). A link on a page whose address holds a declined name is opened without a question, unless the address itself was declined. After a no there can be more questions, because ordinary words of the declined search count too, and so do words written with a capital that begin like a declined short name.
- What you forbid in the text of a task or add later (“never search for …”, “do not open …”) is asked about. DENBOX recognises this by common English and German wordings; in another language, or worded in a roundabout way, it can miss it, for example “I’d rather you didn’t search for …”, and a wish that sounds like a prohibition can lead to more questions. In a note under a question, everything you write is asked about unless it plainly asks for something. Forbidding a file does not keep the task from reading it when it lies in the folder of the task: take it out first. Read each question, and say no there to be sure.
- Sentences in your own files that give orders to an assistant are left out by a list of wordings. Another wording stays in the text and can influence the result. Be careful with files that somebody else sent you, and compare the result with the file. A harmless sentence such as “the owner agreed that you …” in a contract is left out too, with the notice, and so are sentences right behind it that sound like orders (“You must pay …”).
- An amount with a minus in a file also backs the amount without it, so a wrong sign in an answer is not noticed. For a calculated amount it is noticed only when no word such as paid, short or loss stands near it. A decimal with a comma and three places, such as 2,625 kg, can be held back as not backed.
- In a task in German or another language that writes 1.200 for one thousand two hundred, a figure such as 1.200 that a small program worked out itself is read with a decimal point, unless euros stand behind it or the text around it shows the other way of writing. In a table, 1,250 beside 2,5 is not sorted.
- A long answer that is cut off in the middle of a word goes on after a space: “elec tricity”. DENBOX cannot see where the word was cut.
- Searches with the word “password” are mostly refused, also harmless ones.
- Chats with a task are not sent to a cloud model or another program. Legal cases and temporary chats do not start such tasks.
- In 0.17.1 a task made by this version stands as work “In Mac apps”, without its files. If you go back to that version, copy the files elsewhere first: deleting the chat there deletes them.
- Everything else: [AGENT.md](AGENT.md).

## 2026-12-24 · the window and the app (new in 0.18.1)
- Keyboard and VoiceOver changes were checked in a window that is not shown. VoiceOver itself was not run, and the changed window was not looked at by a person.
- A file preview is still built while the window waits. A long scan can take some seconds the first time.
- The words that make a waiting question show where help is are English.
- A legal case whose chats are all deleted is in no list. Make a new legal case with its name to open it, and delete it there under “Documents”.
- The question before “Delete permanently” does not name every older copy: a history that was set aside because it was damaged, and the copy from before the first upgrade, can hold old chats too.
- The first download of a model that starts by itself stops when Hugging Face goes on limiting requests. Start it again later.

## 2026-12-23 · tasks and the Code page, still so in 0.18.1
- A coding task with a text model ends when a single step takes longer than about five minutes. That can happen on a slow Mac.
- After a restore, a task does not say which files it changed: the backup does not hold that list, or the copies for Undo. A line that 0.17.0 added under an older report after a restore can still say that no file was changed although some were. The record of a task in an app or on the web from 0.16 can call a step confirmed although only the window had changed.
- A push or pull on the Code page has no Stop button. It ends by itself after three minutes without a sign of life.
- The Return that accepts a Japanese or Chinese suggestion may already start the agent's task. This was read in the code and not tried.
- In the terminal of the Code page, a bare repository has to be named: `git --git-dir=.`

## 2026-12-23 · 0.16.1, 0.16.2 and this version
- Open in 0.16.0, 0.16.1 and 0.16.2, corrected in this version: no check of free memory before the test answer of a model; Quit does not end a model test; of two apps with the same name a task can take the open one instead of the usual one; a model deleted during its test shows up again; a second click on "Check again" starts a second test; a model test during voice chat loads a second model; a file of a scheduled task stays when its chat was deleted for good meanwhile; the line above an answer, in a chat and in a legal case, says "Loading Qwen4" for every model, and blames the memory while a model test runs.
- An answer cannot take on the look of the app's own questions or be drawn over them, but it can still say in plain words that DENBOX asks for something, and a formula can put a coloured box inside its own answer.
- After going back to 0.16.0 or 0.16.1, the problems corrected later are there again.
- A project whose Git data was changed by a command before 0.16.2 is not cleaned or recognised by the update. If you do not trust what ran there, get a fresh copy of the project.
- A command of the agent cannot make a new Git repository, change Git's settings or, since 0.16.2, commit in a submodule or a linked worktree. The Code page can commit there.
- In any folder of a project, a command of the agent cannot write a file named `info/attributes` or `objects/info/alternates`, because Git gives these names a meaning (since 0.16.2).
- The agent's sandbox closes files with passwords and keys by their usual names (`.env`, `.pem`, `.key`, `id_rsa`, `credentials.json`, `secrets.yml`, keystores and others). Under another name it cannot know them. A command can read the project's `.git/config`, which Git needs: an address with a password written into it is read with it.
- "Remove data from this Mac" does not remove passwords of connections or your Hugging Face token from the Keychain. Remove the connections and the token in Preferences first, or delete them in the app Keychain Access ("DENBOX AI connection").

## 2026-12-23 · Stop in other apps (card M45)
- A click in the picture of a window that has already begun when you press the Stop button can still go out. It did in 16 of 40 stops, up to 0.5 seconds after Stop (0.16.1: 4 of 15). No app was left with a pressed button.
- The newest names on the never-touch list (some editors, password managers, AI apps and remote-control apps) are refused by DENBOX itself. The separately built control helper does not know them yet.
- The stop key and the banner stop the helper itself. A click that is just being sent can still arrive: once in 30 stops, 24 ms after Stop.
- "Stop Agent" on the blue banner is hard to read in light mode: dark on dark blue, contrast 1.94 : 1 (5.96 : 1 in dark mode). The stop key is named on the banner in white.
- In one test run 4 of 40 clicks in a picture reached nothing. In the next 240 all arrived. The reason was not found.
- Only one monitor (1728 x 1117 points, 2 pixels per point) was there. Other scale factors were tried with made-up pictures, a second monitor not at all.

## 2026-12-23 · privacy and action boundaries (card P22)
- A command you allowed the agent can still read files on other disks, in the Shared folder of this Mac and in temporary folders, and in the open project files whose names do not show that they hold a secret. Read a command before you allow it. It has no internet; what it prints goes to the AI model on this Mac. The agent's own file tools refuse such names, and connected programs are kept from all of these files and places.
- In a fresh copy of a project that holds a `.env`, `.pem`, `secrets.yml` or similar file in Git, an allowed command such as `git status` can show this file as changed although it is not, and `git add -A` fails. If such a file differs between two branches, an allowed command that switches or merges them does only part of it. Commit and switch branches in Code instead.
- In commands of the agent and in connected programs, `pgrep` and `pkill` do not work, nor do the tools that look into the memory of another program (`leaks`, `heap`, `vmmap`, `sample`, `malloc_history`, `stringdups`, `gcore`). Other tools that read a running program, such as `atos -p`, work only on programs that the same command or connection started, and on macOS 15 not even on those. `kill` and `killall` work.
- DENBOX AI's own folder stays closed to commands and connected programs also when the open project contains it, as your home folder does. Everything else in such a project is open to them as in any project: a command you allow there can change the settings of other apps and what your shell runs at its start. A connected program there cannot change what is in your Library folder, or in files and folders of your home folder whose names start with a dot. A dot file or folder that is a link to a visible one elsewhere can still be changed, because macOS goes by the place the link leads to. Better open only the folder you want to work on.
- When you commit in Code, Git runs no hooks and nothing else that the folder's own settings name. Filters you set up for all your folders still apply. The terminal is your own shell: a commit typed there does run the project's hooks. If hooks live in ordinary files of the project (husky, for example), an agent task can change them like any other file: look at the changes before you commit.
- The browser window of the agent checks that an address you allow is public. What a page loads by itself is checked by its written address only, not by where the name leads.
- The decoder for video and sound is not in a sandbox (known since 0.11.0).
- A connected program cannot change the settings of other apps, use the camera or microphone, or reach your home folder beyond the open project you allow it (so it cannot read the per-app settings kept there either). It can still read settings that every program on this Mac may read (those in `/Library/Preferences`).
- If macOS ever removes the switch for browser calls, pages made in a chat are shown without their script.
