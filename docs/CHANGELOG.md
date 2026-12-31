# Changelog
## 0.23.1 (developer preview) — 2026-12-31

**Corrected.** Please update from 0.23.0.

- Before a message is looked up, everything of yours in the whole chat counts as private, not only what the last two messages hold: files, edited files, answers from Knowledge.
  That holds also when the message with the file was deleted or is shown in another version, in a copy, and for every chat that was read in from an export.
- A word of a search or a link that stands earlier in the chat, and neither in your message nor in what the web brought, is asked about first. Usual words, short dates, translations and other spellings are not checked in this way. A lookup made with this version is no reason to ask any more; one made with 0.23.0 still is.
- Known kinds of keys and long random words are not searched for, in a chat as in a task, and neither is what you clearly call a password, a PIN, a key or a recovery phrase.
- More ways of saying “do not go online” are understood, in English and German: a command to DENBOX counts, not what you say about yourself or a thing (“I never shop online”). Where it may be either, DENBOX asks before it looks, also with **Always**.

## 0.23.0 (developer preview) — 2026-12-30

**In short.** The message box is the only place to begin. A message can look something up, watch a page, work in an app, fill in a form or name files, and DENBOX asks inside that message.

**New**

- **Something current from an ordinary message**, with numbered sources, the words that were read and the time. Following messages use what is known. Preferences → Privacy: Ask first, Always or Never.
- **The weather** from Open-Meteo, for any place. “u check”, “look it up” and the like go back to the question before.
- **Watch a page** until a time, with its last look, gaps and its own Stop. It only looks.
- **Forms**: a draft in the message with the origin of each answer, typed after a yes, compared with the page, sent once after a last look. Passwords, cards, files and paying are left to the person.
- **Secure Folder**: encrypted details for forms and receipts, with its key in the Keychain, opened by Touch ID or password. Off until it is switched on.
- **Do the rest**: names files after one example, as copies, with one question where it could misunderstand.
- **The internet beside the plane**: speed now, the address at the bottom right, and a list.
- Tasks in apps press in the background where macOS allows it, and wait for a pause of yours before a real click.

**Changed**

- The button “Computer use” beside the message box and its panel are gone. Write the task as a message.
- Card numbers, security codes, PINs and passwords that DENBOX knows as such are left out of a message before it is stored.
- Without an internet connection DENBOX says so in plain words and goes on when it is back.

**Corrected**

- An answer that went round in circles ran on until it was stopped. It now ends by itself, and says so.
- A model could say that it had made, opened or sent something although nothing was done. DENBOX says below the answer that it was not, and no longer gives the model such sentences to read again.
- After the local API had ended by force, a new start could for a moment take a number that by then belonged to another program for its own.
- An answer that failed in its first moments could lose the sentence that says why.
- `denbox launch claude` could, rarely, stay behind after its terminal window was closed.
- After the app had closed in the middle of a task from a message, the message says what is known about it.

How to use it, and its limits: [CHAT_AGENT.md](CHAT_AGENT.md), [SECURE_FOLDER.md](SECURE_FOLDER.md), [DO_THE_REST.md](DO_THE_REST.md), [KNOWN_ISSUES.md](KNOWN_ISSUES.md).

## 0.22.0 (developer preview) — 2026-12-30

**In short.** A panel that does small tasks in one of your apps, after you agree to its plan, and a flight mode that keeps DENBOX AI off the internet. Without them the app works as it did.

**New**

- **Computer use as a panel beside the message box** (DENBOX CompControl): the app and the model are shown and can be chosen for one task, a plan comes before the first step, one yes covers its plain steps, and the result is read from the window. It also takes a smaller model that passed the test for one checked command at a time; Qwen3-VL 4B did. "Dictate" writes a spoken task down on this Mac. Parts of it are adapted from MiniSkydive (Apache License 2.0).
- **Flight mode**: one switch for every way in which DENBOX AI goes online, below the message box, in Preferences, in the menu and as `denbox flight`, with single switches for groups of them. It stays as it is after a restart.
- **Ready without internet?** looks at the model, voice, engines, Knowledge and the last backup on request.
- **Presets in Preferences**, not only in the terminal.
- Local API: `keep_alive` for one request, and Restart keeps the port and the settings of the running service.

How to use it, and its limits: [COMPCONTROL.md](COMPCONTROL.md), [FLIGHT.md](FLIGHT.md), [KNOWN_ISSUES.md](KNOWN_ISSUES.md).

## 0.21.0 (developer preview) — 2026-12-30

**In short.** Other programs on your Mac can use the models of DENBOX AI, if you start that, and there is a command, `denbox`, for the terminal. Without them the app works as it did.

**New**

- **Local API** (Preferences, Local API): text from your models in the forms of OpenAI, Anthropic and Ollama, with pictures, JSON of a given form, tools as proposals, plain completions, tokens and embeddings. Off until you start it, on this Mac only, and each program needs a key that you can take back. It never starts by itself.
- **`denbox` in the terminal**: find, download, test and delete models, ask one or talk with it, and control the local API. It asks before it downloads or deletes.
- **Claude Code with a model of this Mac**: `denbox launch claude`, for one run, without a change to its settings. Claude Code has to be installed already.
- **Presets**: a model with your instructions and settings under a name of its own, by hand or from a Modelfile of Ollama. In the terminal and the API only.
- **A record of runs**: which model answered when, for whom and how it ended. Never a word of what was said; temporary chats and legal cases leave no line.

**Corrected**

- The list of what DENBOX AI can do said that Compute sets how varied a model writes. It never could.

How to use it, and its limits: [LOCAL_API.md](LOCAL_API.md), [CLI.md](CLI.md), [KNOWN_ISSUES.md](KNOWN_ISSUES.md).

## 0.20.0 (developer preview) — 2026-12-29

**In short.** One model can work as a small team, you choose the resources for an answer, and Model Lab trains an adapter from examples you approve. The chat has a new look with glass and light. An ordinary message goes the way it always went.

**New**

- **Team.** One model works as Planner, Researcher, Writer and Reviewer, one after the other. You see the plan and its limits first. Roles only read. The program checks quotes and recalculates sums, and "View run" shows which role has the model.
- **Compute**, beside Send: length of the conversation and of the answer, and with GGUF models threads and layers on the graphics chip. For one answer, one chat or one model. "Auto" is as before.
- **Model Lab**: examples that only you add, training of a LoRA adapter for text models on the built-in MLX engine (qwen3, qwen2, llama), a test against the model before, and one press back. Nothing is collected or trained by itself.
- **"Improve this answer"**, "How this answer was made" and a searchable list of what DENBOX AI can do.
- **Glass, light and motion** in the ivory and graphite looks: the message box, the chosen chat, the starter buttons and a light under Denbo. Off with Battery saver, still with Reduce Motion, solid with reduced transparency. Other themes stay as they were.

Limits and what was not tested: [KNOWN_ISSUES.md](KNOWN_ISSUES.md), [MODEL_LAB.md](MODEL_LAB.md).

## 0.19.1 (developer preview) — 2026-12-29

**In short.** The assistant of PerfLimiter can ask the models here, if you connect it. Everything else is as in 0.19.0.

- **The assistant of PerfLimiter can use the models here**, if you connect it there. DENBOX does not have to be open, the model you chose for it stays, and its own answers go first. Preferences → Performance shows the permission and takes it away (docs/ASSISTANT_LINK.md).
- On macOS 27 the app's icon is shown at its full size in lists and small places, no longer shrunk on a grey plate.

## 0.19.0 (developer preview) — 2026-12-28

**In short.** DENBOX can make an invitation, a budget and slides from your files, which share the same facts, and it has a 3D workspace. Chats, files, models and settings stay as they are.

**New**

- **"Make something"** at the message box, for a gathering with a price per person. It reads a brief and a cost table, asks for what it cannot find, and makes an invitation, a budget and slides. A marked value shows its source. A fact is changed once, and you see beforehand what would change and choose what to apply. History keeps checkpoints, and "What if" tries other values beside the first ones. Files are saved as Word, Excel, PowerPoint, PDF or web page, without your source files or their names.
- **3D workspace**, on the page of a new chat. It opens with a desk lamp, and the list for a new scene holds 18. Turn the view, change finishes, sizes, places and light, cut things open, move through time, and undo. Graphs, budgets and pages of a project can lie in the scene. A model that runs on this Mac can suggest changes, and you decide which to keep; cloud models are not used for this. GLB, PLY, XYZ, PNG and JPG files can be imported, and pictures, GLB models, frames and whole scenes exported.
- Panels, dialogs, sources and changes move calmly from where they come from. With Reduce Motion or Quiet mode they appear at once.

**Corrected**

- **Cloud models: choose yours again once.** The app now names the company that receives your text and stores it with your choice, so a choice from before no longer counts. Consent is checked before every request, and removing the key withdraws it.
- Knowledge: sources can be opened from an answer and say where the passage is, [1, 2] counts as two sources, and a number credited to the wrong passage is noticed.
- Models: downloads can be paused and stopped at once, also when the line stalls; a file in two forms is counted once; the memory limits of the hub, the import and the compatibility doctor agree; a damaged list of models or a damaged oMLX model no longer hides the others.
- Answers: a model that is still writing is no longer ended after five minutes in a task; the finished parts of a long answer are kept; Stop works while files are read and while a large file is checked.
- Chats: regenerating or editing an earlier message in a temporary chat asks before it erases the later ones; a waiting message is not lost; a chat that cannot be saved for want of space says so and goes on.
- Tasks: a command that was refused is never recorded as run, a test that did not run is not counted as passed, and "Undo these changes" also takes back the first of several changes to one file.
- Repair and backup: a repaired history keeps its projects, and names that a backup cannot hold are reported.
- Escape closes a menu wherever the keyboard focus is, and panels, colours and letters were corrected in several themes.

What is still wrong or untested: [KNOWN_ISSUES.md](KNOWN_ISSUES.md).

## 0.18.1 (developer preview) — 2026-12-25

**In short.** DENBOX can now work through a task by itself, and many faults of 0.17.1 are corrected. If you use 0.17.1 or older, please update. The task can be wrong: in our tests with the small model it was right about half to two thirds of the time, it was no better than the model alone on several kinds of task, and it does not reliably notice false information on pages ([AGENT.md](AGENT.md)). There was no release 0.18.0: its tag is public, but the release was stopped before any download of it was published. How to install, in plain words: [RELEASE-0.18.1.md](RELEASE-0.18.1.md).

**New**

- **"DENBOX does it alone"**, in the menu of the agent. It searches and reads the web, reads and writes files in the folder of the task, calculates, runs small programs where macOS allows it, and shows the result with its sources. One card says beforehand what it may do. It asks before anything else that matters. It can be paused, stopped, added to and taken up again. A web search service of your own can be entered in Preferences → Privacy.
- A task keeps the files its programs make, such as an Excel, Word, PDF, ZIP or picture file, as they were made, after asking you, and names what it could not keep. In a table, a cell that starts like a formula gets an apostrophe in front, and the task says so. It takes a web address that starts with https://, http:// or www., or a site with a path such as example.org/page, also in a later message. It says when a search in your files, a long output or the card before writing a file leaves something out. A program that fails counts as a failed step, and one that takes too much memory is stopped. “1200 + 19%” is 1428. A start that fails leaves the earlier task, its files and notes as they were.
- What you say no to in a task stays asked about, also after Stop, a restart or going on: the words of a declined search and their forms, the link and those above or below it, the file, and the words, addresses, sites and files in what you write under a question. What you forbid in the task itself or add later (“never search for …”, “do not open …”) is asked about too, when it is worded in a common way in English or German. A note that plainly asks for something, such as “search for … instead”, is no refusal. Names are recognised in several spellings (Jürgen, Juergen) and many short forms (Tim, Timothy). A page that sends on to a declined address is not followed. What you write there is for the AI model to read and never counts as your own search words, address or request. The very same step is refused without a new question.
- A task reads your own files as they are: only sentences that give orders to an AI, an assistant or a bot are left out of them, by a list of wordings, and the result says so. An amount with a minus in a bank statement backs the same amount without it; a calculated one does so only beside a word such as paid, short or loss. Figures in tables separated by commas, “1.200 €” and “1.2 million” are compared as they are meant, and names of files with spaces or in Hindi, Tamil, Bengali, Thai or Arabic are understood. Rows are sorted by date, month and weekday too, and by amounts such as 1 item and 2 items; columns that cannot be compared for certain, such as 900 MB beside 1.5 GB, are left alone. A result of the calculator or of a program keeps its decimal point also in a task in another language.
- The result of a task says when the AI model got only parts of a long file, when a file was shortened and which pictures were not read. A report that was cut off goes on, with its words apart, or says that it is cut off. Without a connection the result is “partly”. What you add meanwhile is kept on disk at once and taken in also while the answer is checked.

**Privacy and safety**

- A file read with "Read file or transcribe" that is a legal-case or Knowledge document keeps its chat on this Mac, like an attached one. Chats made before this version are not marked.
- The Code page shows a change in a project inside the folder by its commit line only.
- In a legal case, online research is switched on only by that command itself.
- More names of passwords and keys and long numbers are kept out of web searches, and more apps are left alone by tasks. Commands of the agent and connected programs share one list of secret file names.
- The question before a command says what the command can read.
- “Research online” searches the web only with a colon after it (“Research online: …”). Other sentences that begin with these words go to the model.
- In a legal case, a name from its papers stays out of online searches also when it is part of a mail address or a link. A task does not search for long numbers written with spaces or dashes.
- More ways of writing a password get their own tick before anything is sent, and are left out of reports.
- A chat that had a file of Knowledge or of a legal case stays on this Mac, also after that message is deleted or the chat is exported and imported.
- In browse mode, the name of a site is looked up only after your yes for that site.
- On the Code page, Git works only with the files of the open project; a setting that puts them elsewhere is named and refused. The privacy text says that in a partial clone, opening a commit or switching branch can fetch missing files.
- The screens where you review connections, plugins and pasted text write out invisible characters, and a long paste can be confirmed once its end was in sight. A link is drawn without its address only for the exact sites that open.
- When a connected tool was sent something and no answer came, the report says that it is not known whether it was done. The next call to that tool asks you again, also after “always”, and says why.
- In a legal case, only a message that is nothing but a lookup goes online, also the question whether a section exists or is still in force. Other questions that name a section of the CFR go to the documents and the AI model. A section fetched earlier is shown with its date when you are offline or online research is off.
- “Delete permanently” and “Empty Trash” name the older copies that can still hold a chat, such as backups, and where to remove what a restore set aside. Before, the text said that everything was erased from this Mac.

**Files, pages and answers**

- Documents are read whole: fields filled into PDF forms, scans that carry a stamp, empty cells in tables, speaker notes, footnotes and headers. Knowledge and legal cases name what was not read, and find Chinese and Japanese words.
- Untidy web pages are read whole, and pages built from open web components are seen as a person sees them.
- Transparent pictures are laid on white, photos of 48 megapixels are taken, and the preview of a large spreadsheet is limited and shows totals.
- A file is made only when a file is what you asked for. Formulas are drawn as written. Made web pages keep their drawings.
- In a cloud chat, a sum or a web search is answered by the app, without asking to send anything. A long recording is kept whole, and a part that is left out is said.
- “Save that as a PDF or Word file” writes the earlier answer itself, with its code as it is, also after a save that failed. A number of slides, words or pages that you name for the new file sets how much is written: up to 40 slides, or about 3,000 words (7 pages), in one go. A spreadsheet does not count a total row twice. A PDF is made only when its letters can be shown; otherwise Word is offered. Signs such as emoji are written as words in it. A game or quiz becomes a web page only when that is what you asked for.
- Word forms keep the values of their tables and the state of boxes and lists. What of an Office file was not read is said when it is added or read; in a chat the AI model is told. Grey pictures with 16 bits keep their picture.
- Screen recordings show the screen at the time that is printed, and every sound track is transcribed.
- An answer from Knowledge that writes the word “Sources” stays whole, documents with one name are told apart, and short words such as Q3, HR and EU are searched. Korean words are found with their particles, also names and numbers such as 2024 in front of them, and Hindi words whole.
- In legal cases, Chinese and Japanese questions find the passages. A draft declaration or memorandum marks a statement that may be only the end of a sentence, and names what it leaves out.
- Text files that are not UTF-8 are read by the character table that fits, in chats, Knowledge, legal cases and tasks, also Slovak ones, and a note names the table. A UTF-8 file with a few damaged bytes stays readable, and the note says that some signs are missing. UTF-16 files can be attached too. When no table fits, the file is refused with the advice to save it as UTF-8. A short file can be read by a wrong table, so check accented letters.
- A message in another language than English that names a file, or Word, Excel, PowerPoint or PDF, can get one. “Save that as PDF” or as Word works in eleven more languages.
- The search in a legal case finds words in Hindi, Nepali, Tamil and other scripts of India. “No current section” is said only when eCFR says so; otherwise the app says that the site could not be reached. A long document that was read whole is no longer called half read.
- A legal case can be deleted as a whole, under “Documents”. A new case with the name of a stored one says so first, and offers to open it or to use another name. The numbers of its documents (D1, D2) are not given to other documents in a later case of that name, because its chats can still name them.

**Your work**

- A full disk keeps what was there: restore, export, saving a file and the start of the app. A damaged history keeps the newer messages.
- Editing a message keeps its files, and Regenerate, Try again and Continue use the same skill.
- A chat does not keep the title of a message that you deleted. A send that fails puts back only words you typed.
- A lost network during the first download is retried, a slow line shows progress, and a busy service is not reported as a missing connection.
- The app says what it could not do with a file: moving it to the Trash, a restore, adding it, attaching it, or taking it into a legal case. A message shows when one of its files is in the Trash.
- An edit of a file is saved only into the chat that shows it. A message that waits for your yes to a cloud model leaves the message box.
- A backup can be made after a write of a legal case was cut short, and the copy from the first upgrade is kept.
- On the Code page, Undo leaves a file alone that was changed between two of the agent’s edits, Unstage works in a project without commits, saving keeps Finder tags and the download mark, and Find and Replace are exact also with letters such as the Turkish İ.
- A copy that fails on a full disk leaves no half file, for attached and pasted files and in legal cases, and a backup on a nearly full Mac says how much room it needs.
- Files can be attached and made right after data was removed or a backup was restored.
- The notice after a backup says that the files of tasks that DENBOX did alone are not in it.
- “Read a web page” is not started while a task runs, and the app says to try again when it has finished. The question before quitting names the kind of task that is running.

**The window**

- Keyboard and VoiceOver: the Code page works without a mouse, the keyboard stays where it was, and buttons and lists say their names and states. VoiceOver itself was not run.
- Small windows keep their file list and editor usable, tables sort everywhere, code keeps its colours, and a notice with a button stays until you close it.
- A chat that is answered behind another one can be left. Search names the folders it did not look into. A file that cannot be shown says so.
- Denbo recognises more plain words of danger and stands still under a waiting question; where its words speak of danger to life, the page says where to get help.
- The menu bar has Hide and Window menus.
- The choice of a task ends when you open another chat or edit a message. The card of a task takes less room.
- The help line appears also for a text about danger to life that is not sent, and for an edit or a new try of an earlier message. Games and slang are left alone.
- A model that cannot be deleted or discarded, and a file that cannot be moved just now, are said.
- The list of tasks keeps the keyboard where it was while a task runs, goes to the report when it ends, and tells VoiceOver whether the task finished, stopped, failed or was interrupted. Long text of a step can be scrolled with the keyboard.
- The panel of a file is cleared when you open another chat, also while the file is still loading, unless it holds edits that are not saved or the Code page is open.

**Browse mode and app control**

- More of a page is read: tick boxes and radio buttons that a page draws itself, drop-down lists, panels that scroll by themselves and parts that fade in. When a long page was not read whole, the agent is told. Links with the same name that lead to different places are separate steps, and a page inside a one-page site keeps its address. Closing the browser window ends the task.
- In the agent’s browser, a download takes the place of an older file only when it is complete, the window says how it ended, and closing or quitting during a download asks first. Files that a secure page makes itself can be saved. When a site answers with an error instead of the file, nothing is saved, and the window says so.
- In app control, the Apple menu stays unavailable, what shows or copies a password or key is left to you, and more AI apps, terminals, editors, password apps and remote-control apps are never used. When an app is not found, the answer says that a closed app is found by its English name.

**Models and connections**

- A download goes on as long as it makes progress, more model files are listed, and the message about memory names the figure it compares.
- A connection without a token keeps its tools after a restore, a server on ::1 can be connected, the form says when a password has to be entered again, and a plugin whose name differs from an installed one only in capitals is not added.
- A model folder on an exFAT disk can be added: the hidden files that macOS puts beside the real ones are left out. A download that goes on by itself waits when Hugging Face limits requests, as long as the site asks and at most an hour, and then continues.

## 0.17.1 (developer preview) — 2026-12-24

**In short.** A correction of 0.17.0. If you use 0.17.0, please update. How to install it, and the most important points in plain words: [RELEASE-0.17.1.md](RELEASE-0.17.1.md).

- A connected program and a command of the agent can no longer see what other programs that run at the same moment were started with, for example a password you gave to another connection. With that, `pgrep` and `pkill` no longer work in them, nor do the tools that look into another program's memory (`leaks`, `heap`, `vmmap`, `sample`, `malloc_history`, `stringdups`, `gcore`). Other tools that read a running program, such as `atos -p`, work only on programs that the same command or connection started.
- DENBOX AI's own folder, with your chats, stays closed to them also when the open project contains it, for example when it is your home folder. A connected program in such a project also changes nothing in your Library folder or in the files of your home folder that start with a dot. A dot file that is a link to a visible file elsewhere can still be changed.
- The question before a connected program starts says when it can also change the open project. A program named by its full path also finds a program beside it, as npx from nvm finds its node, when the usual folders have none of that name. Python programs that pipx installed in its folder `~/.local/pipx` start.
- A command the agent runs keeps its own note of where Apple's developer tools are, and no longer writes to the one your other programs use.
- After DENBOX AI was closed during a task, a step that a pause had held back is told in words for you, not in those for the model.
- After a restore, a task no longer says that no file was changed when the backup did not hold its list of files.
- “Export” of a file from a chat of a damaged history, and “Save a copy” in the Files list, wait until you allow the chat, like the other exports. If another chat holds the file, it is named, and nothing is allowed from the chat you look at.
- The list of licences names MLX, not mlx-lm, for code in two files of mlx-vlm.

## 0.17.0 (developer preview) — 2026-12-24

**In short.** Open DENBOX, write, get an answer: it picks and downloads a free AI model for your Mac by itself and tells you before it does. Denbo, a small robot, lives on the start page and can chat with you.
More kinds of models run (GGUF, and Ollama or LM Studio if you have them). You see and decide what goes to a cloud model, every time. Many places where text, answers or parts of scans
could be lost are corrected. The model that comes by itself is small: it can be wrong, and it does no tasks in your Mac apps. The app is not signed by Apple; how to install it, and
the most important points in plain words: [RELEASE-0.17.0.md](RELEASE-0.17.0.md). Every single change follows.

- **The app's icon is Denbo now.**
- **Denbo is alive.** On the start page he breathes, looks at the pointer and at what you type, waves, stretches, dances, and says something silly now and then when nothing happens. Click him, stroke him, carry him, press the space bar. After too many clicks he is offended; petting helps. He learns only that a key was pressed, never which one; he has no camera and no microphone, and stores nothing. In his profile under Look: Lively, Calm or Still, a switch for the talking, and one for small sounds, which are off at first. With Reduce Motion and in Battery saver he stays the drawing he was, and while DENBOX is not in front nothing is drawn.
- **One button to the first answer.** A new user sees one sentence and one button with the size of the download, "Download and start chatting". DENBOX picks a model for the memory and the disk of this Mac, downloads it, checks it, tries a test answer and uses it. Purposes, other models, a folder from a disk, cloud and Ollama are behind "More choices". Opening the app or typing asks nobody and downloads nothing; in 0.16 this screen asked by itself.
- **Or just write.** Send a message while there is no model, and DENBOX downloads the one it chose for this Mac by itself, then answers. The line above the message box says so before you send: which model, how large, from Hugging Face. Under your question you see why this one, the progress, Pause and Cancel. After Cancel, or Discard in Preferences → Models, nothing starts by itself any more, only with the button. It never starts by itself over a phone or in Low Data Mode, with too little storage or memory, in a temporary chat, after you deleted your only model, or when a model you have only needs to be chosen or connected.
- **Only the files we know.** The model that comes by itself, or with the button, is taken in exactly the version we tested. Its size and checksums are in the app; a file that differs is refused and not used. Models you pick from the catalog are compared with the checksums huggingface.co publishes, as before.
- **The first question can wait.** Send it before there is a model: it stands in the chat, can be edited or taken back, survives a restart, and is answered once by itself when the model is ready. It is never sent to a cloud model that way.
- **A download that was begun goes on** after a lost connection, sleep or a restart, unless you pressed Pause or Cancel. Over a phone's hotspot or in Low Data Mode it waits and says so. The line above the message box shows percent and a time left that is measured.
- **Cancel shows at once.** The line says that the download is being canceled, and then the button to begin again is there. Before, it could go on saying “Downloading” for up to a minute, or stand empty.
- **Fixed:** when huggingface.co did not send one small file of a model at once, DENBOX said that the model cannot be used on this Mac. It asks again now, and names the connection if that is what is missing.
- **Fixed:** “Details” of the model you use had a Download button. It took the model away, and after Cancel or Pause the model was in no list any more, while its files stayed on the disk. A model that is here is not downloaded again now. One that was lost this way is in the list again: press Check again.
- **Fixed:** with little free storage a model was downloaded that could then not be started. DENBOX needs 6 GB to stay free after a download now, instead of 2, and says before the download how much is missing.
- **Fixed:** on a full disk, Discard and Cancel of a download did not free the space it had taken.
- **Fixed:** in a network where something else answers in the place of huggingface.co, such as the sign-in page of a hotel or a filter in a company, DENBOX said that there is no internet. It says what it is now, and what helps. For a model that is no longer public it blamed your access token, also when you had none.
- **Fixed:** voice chat with a large MLX model could end without an answer. The MLX library writes a warning for a model that nearly fills the memory of the graphics chip, and DENBOX took it for the end of the answer.
- **What you write right after “New chat” belongs to the new chat.** When DENBOX was busy for a moment, the first words went into the draft of the chat before, also words for a temporary chat, and a message sent that fast was lost.
- **Without a model the app says so above the message box**, with the same button, also when the chosen model was removed or its disk is gone. If a model does not pass its test on this Mac, the next smaller one is one press away.
- Download sizes and free storage are written the way macOS writes them (1 GB is 1,000,000,000 bytes).
- **What you typed is not lost.** It stays when a model cannot be loaded, after a restart, and on a full disk, where DENBOX now asks before it closes. **Fixed:** after Regenerate, saving a file or reading evidence, text waiting in the message box was gone when DENBOX was closed and opened again.
- **Nothing goes on without the app.** If DENBOX is ended by force, or crashes, what it had started now ends within about two seconds: engines, reading aloud, commands of the agent, connected programs. Until now some went on until they were done.
- **Fixed:** an answer with many thousands of formulas, such as one that a model repeats without end, stopped the window for seconds each time its chat was shown. Past a limit, the formulas stay as written.
- **Fixed:** in a terminal that runs bash, a new size of the window could be lost when a command ended at that moment, and lines then broke in the wrong place.
- **An engine that ends because memory is short** no longer looks like Stop. The chat says what happened and what helps, and keeps what was written. The same when an MLX model finds no memory in the middle of an answer; before, the chat showed a line of its library with numbers of bytes.
- **Fixed:** if the disk was full at the moment an answer was ready, the answer was lost and the chat stayed busy. Now it is shown, and saved as soon as there is room.
- **Fixed:** the notice about a damaged chat history went away as soon as another notice came. What you have to know now stays until you press OK.
- **Fixed:** a removed document or a deleted chat left its number to the next new one. An assistant could then answer from a file it was never given, and a scheduled task could write into another chat, even one of a legal case. 0.16.0 to 0.16.4 do this too. Now a number is used once. An assistant or a task that points to a foreign one already lets go of it at the first start: the assistant says that its documents are gone, and the task makes a chat of its own.
- **Fixed:** with a new or older chat history in the data folder (after damage, or an older copy put back by hand), new files took the names of earlier ones and replaced them.
- **Fixed:** in a chat with more than about 1,000 messages every click froze the window for a moment, with 5,000 for about ten seconds. Now it is as quick as in a short one.
- **Fixed:** "Plan for conversations of …" in Preferences → Models was back at the usual length after the next start.
- **Fixed:** a backup that was cut short left a copy of the chats in the data folder. The next start removes it and names the half file.
- **Fixed: a temporary chat that was open while you made a backup was written into the backup file, with its files.** 0.16.0 to 0.16.4 do this too. Now no temporary chat is in a backup. If you made a backup while one was open, make a new backup and delete the old file.
- **Fixed:** quitting ended a running backup without a word. DENBOX asks first now, and names a half backup at the next start in any case. While a backup is being written, no second one starts, and no data is removed or replaced.
- **Fixed:** one damaged part, such as the database of the legal cases, could keep you from backing up anything, or made a backup that could not be restored. Now everything that can be read is in the backup, and the message says what is not. It is said again before you restore that backup.
- **Fixed:** Knowledge deleted its copies of your documents when its list of them was gone. They are set aside now, and DENBOX says where they are.
- **Fixed:** a damaged session file could keep the app from opening.
- **Fixed:** Cancel in the question “Quit DENBOX AI?” now also calls off a restore or a removal of data that you had just confirmed. Before, it happened the next time you opened the app.
- **Fixed:** backup, restore, import and export did nothing without a word while a task was answering in another chat. Now DENBOX says which one to wait for.
- **Fixed:** a picture stayed on this Mac when you stopped DENBOX while it was reading it.
- **Fixed:** after a restore every file had the date of that day. It keeps its own date now. A restore also no longer counts as a crash.
- **Fixed:** from the second question on, the model had only the beginning of a text you had pasted, so it could say that something was not in it. It also had only the beginning of a long answer, so Continue went on from the wrong place. Now it gets both whole. Only a very long chat is shortened, and then a line below the answer says so.
- **Fixed:** a long chat ended with “Request too long” with an MLX model, and on a Mac with little free memory it was refused although a new chat was not. Now the oldest part is left out.
- **Fixed:** an answer that took longer than eight minutes was ended while it was still being written, with the untrue reason that the engine did not answer. With Deep nothing of it was left. Now only an engine that is silent for that long is ended; a slow one may finish. The same for spoken answers.
- **Fixed:** with an MLX model that cannot think, such as the recommended Qwen3-VL-4B-Instruct, a question asked with Deep, or with words like "solve" or "analyze", got "The reasoning budget was reached" instead of its answer. The same with every cloud model.
- **Fixed:** an answer of a cloud model that broke off, because the connection was lost or the provider reported an error, stood in the chat like a finished one. Now the chat says what happened, keeps what was written and offers Continue.
- **Fixed:** MLX models of some kinds that DENBOX can load, such as Mistral, were refused as not supported.
- **Said before you try:** the recommended Qwen3-VL-4B-Instruct did not pass our test for tasks in Mac apps and on the web (0 of 25 rounds). DENBOX now says so at the first start, in Help and beside the model, and starts no such task with it unless it passes on your Mac. It passed the tests for text, pictures, data and tools.
- **Fixed:** "Use a model folder already on this Mac" called the recommended Qwen3-VL-4B-Instruct incomplete, because of a list in it that belongs to another packing of the model.
- **Fixed:** a very narrow picture (a strip of more than 200 to 1) ended with an error of the picture library, and a conversation that is too long is now refused with a picture too.
- **Fixed:** in tasks in Mac apps and on the web, typing into a long note replaced all of it with the part the AI had read, and pictures, links and formatting in the field were lost. Now such a field is left as it is and the task says so. For a short plain text the question says that it is replaced, each time.
- **The agent asks about more buttons.** In web pages and Mac apps, “Allow showing, hiding and sorting” covers only buttons that do just that. DENBOX knows the words for buying, sending, deleting, signing in, agreeing and the like in 34 languages and asks about them every single time, and it asks every time about a button whose name it does not understand. A button such as “Add to basket” can be allowed by itself. A question holds only words of DENBOX; the name of the button, the site, the app and the window stand beside it. Links in Mac apps are asked about each time, with their address. Passwords, card numbers and codes are recognised in these languages too, and a button that shows or copies a password is only for you.
- **What you send by hand in the browser window arrives once.** The answer to a payment or a sign-in is waited for, however long the site takes. When a page is stopped, the window says so. A form is not sent a second time by loading its answer again, unless you say so.
- **More apps are off limits for the agent:** more of the common password apps, terminals, browsers and AI apps. Any app that opens web addresses and shows web pages counts as a browser, whatever it is called.
- **macOS asks for Accessibility and Screen Recording once more** when you next use tasks in Mac apps, because this version has a new DENBOX Control. If a switch is already on in System Settings but does nothing, remove the old entry there with the minus button and allow it again.
- **Fixed:** in tasks in Mac apps, the step under way went on for up to about a second after the Stop button, such as the small moves of a slider. Now it ends at once. A click or a key that has begun is finished. Help and Preferences → Computer use now say so; before, they promised that you can stop at any time.
- **Fixed:** when you stopped a task in the middle of an action in an app or on a page, the record under the report counted that one action twice, as sent and as failed. Now it is only “sent, result not seen”.
- **Fixed:** in a task in Mac apps the blue banner named the wrong stop key (⌘.) until you allowed the first app. It is ⌃⌥⌘. from the start.
- **Fixed:** while a scanned page was read, its picture lay in a temporary file, and it stayed there when you pressed Stop or quit. It is only in memory now.
- **Fixed:** long documents needed more and more memory while they were added to Knowledge. A made-up text of 900 passages took 4,451 MB and takes 151 MB now; 12 scanned pages took 1,284 MB and take 746 MB.
- **Fixed:** a document that you removed from Knowledge while it was being read again was stored again without showing up in the list. It stays removed now.
- **When macOS refuses to read a picture**, which happens now and then for seconds or minutes, DENBOX tries again, also with a new process of its own. If that fails too, it says that macOS could not read the picture just now, keeps the file and offers to read it again: Regenerate in a chat, "Read again" in Preferences → Knowledge, importing the same file again in a legal case. Before, Knowledge turned such a file away as having no text, and a case never read it again.
- All corrections of 0.16.2 and 0.16.3 (below) are in this version too. The next lines describe those of 0.16.2 that both share.
- **Fixed:** a command you allowed an agent, or a connected program with access to the project, could prepare the project's Git folder so that Git later ran something outside the sandbox, or could read a `.env` or key file under another name. Both are refused now. An agent can therefore no longer commit inside a submodule or a linked worktree; do that yourself in Code.
- **A connected program stays within its own folder and the project.** It no longer reaches other disks, other accounts, or another program's temporary files, and more kinds of private file (every `.env`, keys and certificates, `credentials` and `secrets` files) are kept from it, while ordinary source files of those names still open. A server you started from another disk still finds the files in its own folder there. When a program reports that it could not open such a file, DENBOX adds that it keeps the file closed. A program that may not use the internet cannot look up internet names either. The question before a program starts says only what is kept from it.
- **Fixed:** the window keeps its own page. A web page file dropped on a preview at the wrong moment could take its place.
- **Fixed:** a page made in a chat could reach the network through the browser technique for calls (WebRTC). It is switched off.
- **Browse asks about addresses the agent made up.** On a site you allowed, an address that is neither in your task nor on a page it read is shown to you first, because an address can carry text to the site.
- **What you approve is what happens.** Invisible characters in a command are refused; in the inputs of a connected tool and in the changes of a file they are written out.
- **Legal cases: please read this if you made a draft, a review or an answer in a case with an earlier version.** It could call dates, quotations and court decisions checked or sourced that stand in none of your documents, compare only some of the documents and still say "0 discrepancies", and take an imported paper that only names a law for the law itself. Do not sign or file such a result. DENBOX marks them in the chat; ask again for a new one. What is different now:
  - A draft declaration repeats the sentences of the applicant's own document, word for word. The AI model rewords nothing and adds nothing.
  - What the model writes in a review or an answer is compared with the passages it cites, letter by letter: dates, numbers, names, quotations and laws. What is not there is marked beside the sentence, also in the Word, PDF and Excel files. A law, a court decision or a quotation that stands in none of the documents is taken out, and a line says so. Whether a sentence means the same as the document is not checked; that is for people.
  - Every document is compared with every other one. What could not be compared is named, and the same request goes on from there. An old report is no longer shown as a new one.
  - Only a regulation that DENBOX fetched itself is called "retrieved".
  - "Documents" below the message box lists the papers of the case. Say there what each one is, or take one out again. "Draft the declaration from D1" uses exactly that document.
  - "Verify the quotations" looks at every quotation, in all usual kinds of quotation marks, and says when the reference beside it is wrong. A request to verify a court decision always gets the answer "unverified": this version cannot check one.
  - **Fixed:** a search for regulations gave away names that stand only at the start of a sentence, in capitals or in another spelling in your documents, and dates, file numbers and mail addresses. Such a search is refused now, with nothing sent.
- **Fixed:** web search and law lookup used the settings file of your own `curl`, if there was one. They ignore it now, as reading a web page already did.
- **Fixed:** a GGUF model that states an impossible context length is refused with that reason. Until now it was added, and its test answer failed as if memory were short.
- **Repairs show first what they change.** In Preferences → Diagnostics each repair says what changes, where, what stays and whether it can be undone, before anything happens. Afterwards the same check runs again: solved, still there, or not known. New: "Undo the last repair", "Give up the restore…" and "Keep the data…" for a restore or removal that waits for the next start, and "Check now" for the microphone.
- **Fixed:** a repair that failed in the middle, for example on a full disk, left part of the old copies moved. Now everything is put back, also after a crash.
- **Fixed:** "Remove data from this Mac" left old copies of attached files that an earlier repair had set aside. They now go to the Trash with your chats.
- **Fixed:** one damaged place in the file with your chats could hide every chat, or put the whole history aside. DENBOX AI now puts everything that can be read into a new file, marks what is missing at its place, and tells you once. The damaged file is kept. A text can stand in the wrong message after that, or be back after you deleted it. So no chat from such a file is sent to a cloud model or another AI program, or exported, until you allow it in that chat. Connections, plugins, skills, scheduled tasks, cloud answers and the trust in folders are off until you switch them on again.
- **Fixed:** "Remove data from this Mac" left a damaged chat history that DENBOX AI had kept (`history.damaged-…`), with the chats in it. It now goes to the Trash with your chats.
- **Fixed:** Duplicate or Branch, in a chat that was just being answered, took over the open question, and the window counted as busy until DENBOX AI was opened again. The copy now holds only finished messages.
- **Search finds words in quotation marks**, of whatever kind (macOS changes "these" to “these” while you type, so nothing was found), and words across the end of a line.
- **Fixed:** Undo after Move to Trash, and Restore, bring a pinned chat back pinned. A new chat in a project whose name is longer than 50 characters is made in that project, not in a second one with a shorter name.
- **Fixed:** if the first start after the update from 0.16.0 was ended by force at a certain moment, skills of plugins you already had were no longer used until you allowed them again.
- Data of 0.16.0 was opened with this version and compared field by field; see docs/TEST_MATRIX.md.
- After a download the model shows Ready while DENBOX still tests answers as data and tools. A question no longer waits for these tests: they end, and run again after the answer.
- A model download stops before it takes the last free space, which your chats need.
- **What the agent really did stands under its report.** The report is written by the AI model and can be wrong. Under it, in a frame of its own, DENBOX now lists what it recorded: files changed, the last command and its exit code, whether a test was seen, steps that failed or were declined, or that the task stopped before the end. It goes along when you copy, read aloud, save or export a report, and is there after a crash. The model cannot write into it.
- **Tasks in Mac apps and on the web with more models.** Any MLX or GGUF model that runs in DENBOX can do them, also one without pictures, once it has passed a test for exactly this: naming a control by its number, in a correct form, and not following instructions that stand in a window or page. Every question before a step stays as it was. **Models you already have need this test once** (Preferences → Models → Test on this Mac). A model in your own oMLX starts them as before; DENBOX says that it is not tested, and tests it when you press "Test it now".
- In such tasks a step with a wrong number, wrong or additional inputs, control characters or two actions at once is refused before the app or page notices anything. After a few of them the task ends and says so.
- **The right button, or none.** Before each step in an app or on a page, also in the moment after your yes, DENBOX looks again: same window, same control, same name and place, still switched on, nothing in front of it. Otherwise it presses nothing and reads the window again.
- **Take over at any time.** Click, scroll or type in the app or page the agent is working in, and it pauses. Nothing more is done until you press Continue. A question that was open is withdrawn, and what you allowed before a pause or a crash is asked again; only the app or site you are in stays allowed.
- The steps of the agent say more clearly what did not happen: declined, not done with the reason, not run. The keyboard stays where it is while steps are added, and a screen reader says each question and each pause.
- **"Done" only when it was seen.** The record of a task says "Done" if the text stands in the field, the box is ticked, the window closed or the page opened. Everything else is "Sent, result not seen". Until now any change of the window counted, even a clock.
- Before a coding task, DENBOX says so if the chosen model has not done such tasks reliably in our tests. You can start it anyway.
- **Some kinds of picture models no longer run**, because the program code for them comes with limits on its use or without a clear licence: Falcon Perception, FastVLM, IndicOCR, Jina VLM, Kimi-VL, Kimi K2.5 and K3, LFM3 Audio and Omni, LocateAnything, Mage-VL, MiMo-V2 with pictures, MolmoPoint, Moondream 2 and 3, Nemotron 3 Nano Omni, Nemotron Parse, PLaMo 2.1 VL, SoMark OXR and Youtu-VL. DENBOX says so when you add or use one, and deletes nothing. Text models and the recommended models run as before. The notes of 0.16.3 and 0.16.4 said that such code had been left out; that was not complete (THIRD_PARTY_NOTICES.md, "Correction for 0.16.0 to 0.16.4").
- **GGUF models.** Preferences → Models → "Use a model folder already on this Mac" also takes a GGUF file, or a folder with all parts of a split one. It runs with a packaged llama.cpp on the graphics chip, in a sandbox without internet access. We build that engine from the published source, without its web page and without network encryption, which DENBOX does not use; its licence texts are in the app. For coding tasks see “Coding tasks with text models” below.
- **Cloud answers ask first, every time.** Before anything is sent you see the exact text (message, earlier messages, instructions, notes, text from files), the model and the provider, and decide. Things that look like keys or passwords are named and need their own yes.
- **What stays on this Mac:** a chat with a legal case, answers from Knowledge, an agent report or spoken words is never used with a cloud model, Ollama or LM Studio, also after it was copied, moved, branched or imported.
- **Reports of older tasks keep their record.** Under a report that 0.16 wrote into a chat stands what DENBOX recorded about that task, if the task is still there.
- **Chats from before 0.17.0 keep their protection.** Older versions do not note where a text came from. So in a chat that holds messages of theirs, a cloud model, Ollama or LM Studio gets only what such a model was asked itself, and not the instructions of the chat. The question before sending and the answer say how much stayed on this Mac. This also holds after a copy, a branch, an export, or when you use an older version in between. If you still use 0.16.0 with a cloud model, read the entry for 0.16.1 below.
- Every way something can leave the app is listed in docs/DATA_PATHS.md, and a test compares the list with the code.
- **Pictures with GGUF models**, for models that come with a picture part (an `mmproj` file) in the same folder. The part must fit the model, and the model must recognise test pictures on your Mac; otherwise it stays a text model, the page says why, and you can test it again there. Not yet tested with a real GGUF picture model.
- **The model catalogue finds GGUF too.** Choose MLX, GGUF or both, and filter by size, licence, what should fit this Mac and what was tested on it. What is not known is called not known. The last results are kept on this Mac with their date, for use without a connection. Preferences → Models asks huggingface.co only after you open the catalogue, and no longer sends your access token with a search.
- **Download GGUF models in the app.** Each variant has its own button, with its licence above it. Pause, resume and cancel work as for MLX models. Every file is compared with the published checksum, and a download is only resumed for the revision and files it began with. A full disk stops it without losing what arrived.
- **Every variant of a GGUF model by itself.** A model's page lists each compressed version with its own download size, disk space and memory estimate, says before the download when it may not fit together with even a short conversation, shows a split one as one entry, and says why one cannot run here. It also names publisher, origin, licence and exact revision before anything is downloaded.
- All engines now sit behind one interface inside the app. What MLX models read and how they are asked is unchanged.
- **What was really tested.** Preferences → Models says for each model what it proved with exactly these files, this engine version and these settings. Text, pictures, answers as data (JSON) and tools are tested apart, with questions made up anew each time. A failed test takes away that ability only: without pictures a model goes on with text, and one that failed the tool test gets no coding, app or web tasks. After a change it says "Not tested as it is now" and why, and you can test again.
- **Measure two models.** Preferences → Models → "Measure two models…" asks two models on this Mac the same question with the same limits, in turns, and shows loading, first word, writing speed and highest memory use. Disturbed runs are marked and do not count. It ranks nothing and says nothing about how good the answers are. While it runs, no model answers in a chat.
- The result of a model test now says how many questions it stands on (one to three), so a small model can pass or fail by chance.
- **Ollama and LM Studio.** If you already use one of them, connect it in Preferences → Models and one of its models can answer. Off until you press Connect; only the address you enter is contacted. Not yet tested with the real programs. Not used for legal cases, Knowledge, voice or coding tasks, nor in a chat that holds any of them. The line below the message box says where your text goes; if the address is not on this Mac, you see the exact text and decide before each answer.
- **Security: no program code from a model folder.** A model that asks for its own Python code (`model_file` or `auto_map`, in any settings file, also nested) is refused when it is added and before every load, whatever loads it: chat, voice, agent, legal cases, scheduled tasks or a test. For 0.16.0 see the entry for 0.16.1 below.
- **Adding a model from a folder guides you.** Missing, cut or wrong files, links that lead out of the folder, a full disk and files that change during the check are each named with what to do next. Put the missing file there and press Check again; the folder is not chosen again. A folder that was only checked can be used from the report.
- **Plugins:** the question before an update says where the new version comes from, if that is another place than last time.
- "Check a model folder…" checks GGUF files from their header: cut-off downloads, missing or mixed-up parts, architecture, chat template. Whether everything the model needs is inside shows the test that follows.
- **Fixed:** a GGUF model that could not be loaded said only "(error)". Now it gives the reason of the engine, for example a missing part.
- **Fixed:** the catalogue could show an MLX model as tested because the GGUF variant of the same repository had passed.
- **Fixed:** the check of a model folder broke off at some damaged tokenizer files, believed a wrong label for the compression, and passed folders whose name or number format MLX cannot read. A text model with an empty note about pictures was taken for a picture model.
- **Fixed:** when the record of the chosen model was missing or damaged, an answer could start the owner's own oMLX instead. Now nothing is loaded, and the app says how to choose a model again.
- **Denbo, the DENBOX robot, a companion.** Preferences → Characters has a small yellow robot who unfolds from a cube. Beside a chat he moves only when something changes. Start a chat with him, let him answer in a chat you already have, or use him for new chats. He has ten behaviours (chosen by you or picked from the topic), five ways to communicate from silent text to voice and tones, a portrait that shows his mood, and settings for personality, humour, length, language, voice, volume, size and place. He changes the tone, never what the app may do. The usual assistant stays the default, and he is never used in legal cases. (docs/CHARACTERS.md)
- **Small window on top** and an optional menu bar entry for Denbo. Both are off until you choose them.
- **New look: warm ivory by day, graphite by night.** Yellow marks the one main action and always carries dark text; a dark cyan ring shows the keyboard focus, and small cyan signals show what is live. It is called DENBOX in Preferences → General and is the look for people who never chose one. A look you chose stays. Text, code colours, focus rings and state colours are checked for contrast.
- **Lighthouse** (copper and deep teal) and **High Contrast** are new too, and every earlier look is still there. "Usual" next to the accent colours goes back to the accent of the look.
- The focus ring has a small gap, so it is easier to see, and is lighter in the dark looks. In a narrow window the message box keeps its symbols and drops their labels, so the send button always fits.
- **Memory for answers.** A button at the message box shows how much memory the chosen model may take, and opens a slider for the longest conversation: 4, 8, 16 or 32 thousand tokens, or no limit (as before, and the default). It shows only steps that change the memory needed, says whether the model fits, what is in use now and how old that reading is, and offers a smaller model on this Mac when memory is short. When a chat is longer than the choice, its oldest messages are left out and the answer says so. It is about the model that will answer, also when a project, a kind of task or one message has its own, and it counts attached pictures. The check before the model is loaded asks for this same amount at most. Not for legal cases, live voice, agent tasks, cloud models or other AI programs. It never changes a setting of macOS or of PerfLimiter.
- **Fixed:** the red border of a message box or an attachment with an error was missing in the new look, and red texts were too dark in the older dark looks.
- **Small windows and large text.** Preferences → General → "Size of everything in the window" goes up to 200 % (⌘+, ⌘− and ⌘0). In a low window the buttons of the side list fold into rows of symbols, so the chats keep their room; in a narrow one the list lies over the chat and closes after a choice, and the file panel takes the whole width. What is still too tall scrolls.
- Commands: the entry that Return runs is marked, the arrow keys move the mark, words can be in any order, and it says when nothing matches. The width of the file panel can be changed with the arrow keys. Wide tables and long lines of code can be reached and scrolled with the keyboard. Text files in the file panel follow the look of the app.
- **His figure:** one upright cyan eye in a dark window with a cut corner, ivory arms and base. His eye, brow and fins move once when his state changes, then he stands still.
- **Denbo's artwork has a notice of its own.** The code stays under the MIT License; his drawings, pictures and model do not (docs/ARTWORK-LICENSE.md, also in the app beside the other licence texts).
- **He unfolds from his cube** once after the app was opened, and with a button on his profile page. Not with Reduce motion, in Battery saver, while you type, or when he is set to Still, Small or Hidden.
- **How he appears:** Full, Still, Small or Hidden, under Preferences → Characters. Hidden leaves his name and what he is doing as words.
- The start page shows Denbo while he is switched on and not hidden, otherwise the app icon as before.
- **Fixed:** opening the Code workspace without an open file left the keyboard in the hidden chat, so Tab did nothing.
- **Does it fit?** Preferences → Models shows for every model how much memory it needs, as a range, for the length of conversation you choose, and whether that fits this Mac. Open the line to see the parts and which of them are measured or estimated. What a model does not state is shown as not known.
- **Connect PerfLimiter** (Preferences → Performance, off until you choose it). If you use the separate app PerfLimiter, DENBOX can read its memory limit for AI models and plan with it. When the limit changes, the estimates follow while DENBOX is open, and a model that was loaded under the earlier limit can be loaded again with one button. Answers being written are never interrupted, and DENBOX never changes a setting of your Mac. (docs/PERFLIMITER.md)
- **Let DENBOX adapt** (Preferences → Performance, off until you choose it). While this Mac is hot, memory is short, the battery is low or Low Power Mode is on, DENBOX saves power and lets scheduled tasks wait. It waits before it changes back, tells you every change with its reason, and leaves a mode you choose by hand alone until you give it back. It only changes how DENBOX works. (docs/PERFORMANCE.md)
- **Help that works without a model and without the internet.** ⌘? or Preferences → Help: 35 short articles with a search, and "What DENBOX sees now", which names what needs attention on this Mac and leads to the steps. "Show me" opens the right page and points at the control; it never presses it. The articles are fixed texts for this version; no AI model writes or changes them. (docs/HELP.md)
- **Coding tasks with text models.** A GGUF model or an MLX text model can do tasks in a project folder once it has passed the tool test. You get the same questions, limits, undo and record as before. A model that failed the test, or was never tested, says so before the start; until now an MLX picture model could start untested. What we really tried: Qwen3-VL-4B-Instruct, which reads pictures, did 8 of 12 small tasks right, each once, in made-up projects of three files. Of the text models only the very small Qwen3-0.6B was tried: none of six small tasks, and it still reported success in three. Tasks in Mac apps and on the web need the test with controls as well; a model without pictures can pass it.
- **Readings in Help.** Help shows what DENBOX knows about this Mac, where each number comes from and how old it is, and "Not known" where there is none. Estimates are marked. "Report to copy…" shows a report without names, folders, addresses or keys before you copy it.
- The Performance page says plainly that Balanced saves power by itself while the Mac is hot or runs on battery at 20% or less, also when "Let DENBOX adapt" is off. Nothing about this has changed.
- **Fixed:** when two open programs had the same name, a task in Mac apps asked about the first one it found. Now it asks about the installed one. The question showed the right place of the app before, too.
- **Fixed:** scans and pictures with a lot of small print lost lines without a word: on a made-up page 38 of 200 lines were read correctly, now at least 180. Large pages with small letters take about a second longer. If Apple's text recognition is unsure, for example because it takes short table cells for another language, the page is read once more.
- **Fixed: parts of scans and pictures were left out without a word.** Apple's text recognition can skip whole blocks of a page, mostly in tables with short cells: on macOS 15 a test page lost 102 of 300 cells, on macOS 27 a page with one narrow column lost half of it. DENBOX now looks in the picture for print that was not read and reads those places again, also where a line only seems to cover it: one line over several cells, a cell read upside down, a reading the recognition is unsure of, or a line that ends in the middle of the print ("107" of "Berth 107"). Short numbers standing alone in a row of a table are looked for too. If something still cannot be read, it says so, for example “Parts of page 3 could not be read”: below the answer, in the citation, in Preferences → Knowledge, in legal cases and to the AI model. A page takes about 0.3 seconds longer, one with gaps a few seconds. A photo without text is now and then reported too. If the recognition ends with an error, DENBOX waits a moment and asks again, for up to about 22 seconds; if it gives nothing for a page that shows letters, it is asked once more.
- **Text read from a picture says so.** Below an answer that uses a scan or picture, DENBOX names the file and pages and adds: "This text was read from a picture. Single letters or digits can be wrong or missing, even without a warning. Compare important numbers with the original." The same stands in Preferences → Knowledge, in legal cases and in the Word, PDF and Excel files made from them, and the AI model is told not to present such numbers as certain. Text that a PDF contains as text carries no such note.
- **Fixed:** when an answer from attached files was a finished file (Word, PDF …), the remarks about parts that could not be read were missing below it.
- **Fixed:** a right answer that names its page ("Page 3 moved the deadline") or its file was marked "Not found in the cited passages". A wrong page number is still reported.
- A model that is not offered because of its size now says so in the same words as its memory estimate.
- **One rule for memory.** Since 0.16.1 DENBOX no longer wants 25 GB of free memory before every answer. It asks for what the chosen model needs for this answer: the upper end of the estimate in Preferences → Models, for the length of this conversation and its pictures. The same rule holds for the test of a model, coding and app tasks, voice, legal cases, scheduled tasks and descriptions of pictures. It stays a safety limit that cannot be switched off, and a refusal now names the model, what it needs, what is free and what helps. If memory is short during a model's test, the model is no longer shown as failed.
- **Less memory for long conversations.** MLX kept nearly a second copy of a long conversation in memory. It no longer does, at the same speed; at 32,768 tokens a small model took 5.4 GB in place of 8.2 GB. The memory estimates are 0.75 GB higher than before, because they now cover the whole program.
- The memory used by a model's test answer is now shown in the same GB as the memory of the Mac; it read about 7% too high before.
- Memory: export all notes as a file, or delete all of them at once.
- **Documents are cited by the right place.** A PowerPoint slide is named by its number in the presentation (slide 10 used to count as slide 2), Excel rows are no longer lost when a program wrote a wrong sheet size, CSV rows stay apart, and words in two styles stay one word. Text marked as deleted in Word is not read.
- **Lost or replaced originals are reported, not cited**, in Knowledge, in legal cases and for files attached to a message. Adding the same file again puts it back.
- **Text recognition reads Chinese and Japanese** and pages that hold only a stamped number beside a scan. Up to 20 scanned pages of an attached PDF are read (6 before), and every text that is cut off now says so.
- A quotation that comes from another passage than the one cited beside it is named under the answer, with the right page.
- **Fixed:** when a question found nothing in Knowledge, the answer could say that Knowledge has no documents yet, or that an assistant's documents are gone, although they were there. This happened mostly on Macs without the language model of macOS that finds similar meanings. Now it says that nothing was found, and what can help.
- **Fixed:** the app did not open when its history was damaged in one special way (a name in it that is not text). It is now treated like other damage: the file is kept, and a new history begins.
- **Fixed: a restore ended half way could leave the app with an empty history.** If the Mac switched off or the app was killed while a backup was taking the place of your data, the next start moved the restored history away as well (nothing was deleted; it was in Backups). The exchange now follows a written plan and the next start finishes it.
- Backups also hold files waiting in the message box and your own skills. DENBOX AI 0.16.0 refuses such a backup and says it is from a newer version; it still restores backups without them. After a restore no skill is on: the agent uses one only after you allow it in Preferences, Skills.
- A file that changes while a backup is written no longer makes the backup unusable; damaged archives and a full disk are always reported in plain words; restored originals of cases and Knowledge are read-only again.
- Connections also work with servers of MCP 2025-11-25 and, for tools, of the current 2026-07-28 (tested against a made-up server only). What is supported and what is not, such as signing in through a browser: docs/MCP_COMPATIBILITY.md.
- **Adding a plugin shows what is not taken over, and why**: hooks (how many commands, and when they would run; DENBOX AI never runs them), programs, connections that cannot work here. One connection that cannot be used no longer stops the whole plugin.
- **Connections for chosen projects.** A new connection may be used only in the projects you allow (Preferences → Tools). Connections you already have stay as they are.
- Before each call of an outside tool DENBOX checks again that the plugin is unchanged and that plugin, connection, tool and project are still allowed, also after you pressed "Use once" and in a task you allowed as a whole.
- Skills marked `disable-model-invocation` are used only when you choose them. A skill that is too long says that its end was left out.
- **Update a plugin and go back.** Choose its new folder: DENBOX shows which files differ, what it wants more and what stays allowed. The earlier version is kept beside the new one, with its permissions, passwords and data, and can be used again with one button. What you took away in the meantime stays taken away.
- **Skills for chosen projects.** Preferences → Skills shows where the agent may use a skill by itself. Skills you already have stay as they are.
- **Two sample plugins** (Preferences → Plugins → Samples), as readable source: notes in a private folder, and a look into one git repository on this Mac, without GitHub. samples/README.md lists what each can read and send.
- **Stop now really ends a call to a connected tool.** The program or service is told, and helpers a program left running are ended too. Before, such helpers stayed, and Stop did nothing for some web services.
- A password of a connection is given only to the program or address it was entered for, also after an older backup was restored, and is removed from everything a connected tool sends back or prints. Tools that cannot be used are named.
- **A model for a project or a kind of task.** Preferences → Models → "Models for projects and tasks": choose one of the models on this Mac for chats, for messages with documents, and for coding and agent tasks, everywhere or in one project. The button at the message box shows which model will answer and lets you pick another one for one message only; Regenerate, Edit and branches keep that pick. Scheduled tasks and voice chat follow the same choice.
- If a model you chose there is gone, not ready or does not fit now, DENBOX AI says so and asks you. It never uses another model or the cloud instead. If another model would answer than the one on the screen, nothing is asked.
- **Fixed:** quitting during a model test left the test running for a while, with the model in memory. Deleting a model during its test left a failed entry in the list, and a second click on "Check again" tested it twice.
- **Fixed:** the line under an answer always said "Loading Qwen4", whatever model was used. It names the model now, also in a legal case, and says so when an answer waits for a model test instead of blaming the memory.
- **Fixed:** a file made by a scheduled task whose chat was deleted for good in the meantime stayed on the disk.

## 0.16.4 (developer preview: ad hoc signed, not notarized, pre-release) — 2026-12-23
Security corrections, nothing new. Data of 0.16.0 to 0.16.3 is used as it is. Please update.
- **Restoring a backup from somebody else could change more than your chats, up to running a program.** This is in 0.16.0, 0.16.1, 0.16.2 and 0.16.3. Fixed. Restore only backups that you made yourself.
- Restoring backups is checked more strictly. After every restore, connections, plugins, scheduled tasks, cloud answers, online legal research and the trust in folders on the Code page are off until you switch them on again; the restore window says so. Chats, files, legal cases, Knowledge, notes and other settings come back as they were. Earlier changes of the agent can no longer be undone after a restore.
- If you restored a backup with an earlier version, the same things are switched off once when you first open this one, and the app tells you.
- A restore that is interrupted goes on at the next start.
- A new backup can be restored whatever versions your data has gone through. After the update, make a new backup once. If an old one is refused, the message says what you can do.
- The Code page is stricter, too. It pulls and pushes only over https or ssh, and it leaves a step to the terminal, or tells you what it did not run, when a project brings its own programs for Git (for example Git LFS set up in the project, or a check before a commit). It does not open folders inside DENBOX's own data.
- **Browse tasks could open links and send some forms on an allowed site without asking.** This is in the same versions. They now ask before opening links that look as if they could change something, and before every form. You see the whole address each time, also on a site you allowed. DENBOX goes by the words in an address and by what it hands over, so some plain pages ask, too.
- **Pull and push on the Code page, in a project from somebody else that you had trusted, could run a program or hand your sign-in for the Git server to a stranger.** This is in the same versions. The settings of a project can no longer change how the connection is made or checked, and a branch always goes to the branch with the same name. If this can have happened to you, make a new token or password at your Git server.
- If a backup leaves out a part that this version does not know, the app names it.
- An unreadable record in a temporary chat no longer keeps the app from opening.
## 0.16.3 (developer preview: ad hoc signed, not notarized, pre-release) — 2026-12-23
A correction of what the app contains and of its licence notes. Nothing new. It has all security corrections of 0.16.2. Data of 0.16.0, 0.16.1 and 0.16.2 is used as it is.
- **0.16.0, 0.16.1 and 0.16.2 contained video libraries under the GPL, and our notes named the wrong licence.** They came inside OpenCV (`opencv-python`), a picture library that one of the libraries for models asks for. Our notes said LGPL-2.1. The eight FFmpeg libraries themselves say "GPL version 3 or later", and they were built with x264, x265, vid.stab and Rubber Band, which were inside as well. This version does not contain OpenCV or any of them.
- **They also contained fonts we found no permission for.** 16 fonts inside the package that makes PDFs (`reportlab`) are marked "Adobe Systems … All Rights Reserved", and the package says nothing about using them. One more font there was under the GPL. All of them are gone; documents use the fonts of macOS.
- **Some program code for models had licences with conditions of their own,** which our notes did not name: D1 of Liquid AI (LFM Open License v1.0) and Sapiens2 (Sapiens2 License). More code for D1 says that it was taken from its publisher's and names no licence. All of it is gone as well.
- **Licence texts were missing, and one more licence was named wrongly.** Our notes said that every text was in the app. Texts for the page, for some packages and for many libraries inside packages were not. The fonts of KaTeX, which show formulas, are under the SIL Open Font License 1.1, not MIT. The app now has the texts in `Contents/Resources/licences`, with a list of every part in `LICENCES.txt`, and the build stops when one is missing. Four gaps remain and are named in THIRD_PARTY_NOTICES.md.
- The release page now also has the source of libiconv, which is under the LGPL and is built into `lxml`, and of `lxml` itself. The one file that lxml's archive lacks for building is in `licences/texts/lxml/`.
- What no longer works: picture models of the type `multi_modality` (Janus, DeepSeek-VL), MiniCPM-OCR if its settings ask to measure small writing (the published model's do not), D1 models of Liquid AI, and Sapiens2. DENBOX says so when you add such a folder and before it loads a model you added earlier, and for all but MiniCPM-OCR in the catalog too. The recommended models and all other kinds are as before; pictures, screenshots and PDFs are read in the same way, and for videos nothing changes.
- Also left out, because nothing uses them: Windows files of the sound library, a web page of `mlx-audio`, and one part of `scipy` (`scipy.odr`) with the GCC libraries that only it needed.
- The versions of all packages are now fixed for the build. In 0.16.2 three of them (`httpcore2`, `httpx2`, `regex`) differed between the image that was tested and the one that was published.
- The build stops if a library, font or package that plainly says it is under the GPL gets into the app again (`package/gpl.py`). This is a net, not a full review. Tried on the 0.16.2 image, it finds 15 files.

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
