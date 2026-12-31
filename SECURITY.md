# Security

## Reporting a problem

Please report security problems privately. When **Report a vulnerability** appears on this repository's Security
tab, use it. Until then, open an issue titled "Security contact" that contains no details, and you will be given a
private way to send them. Please do not describe a security problem in a public issue. Include the
version (Preferences → About), what you did, and what happened. Please do not include real chats, documents,
tokens or other private data.

## Supported versions

DENBOX AI is in development, and only the newest version on `main` receives fixes. There is no signed public release yet.

## Corrected in 0.23.1

These problems are in 0.23.0 only. Please update.

- **Looking things up from a chat with your files.** Affected: Preferences → Privacy lets DENBOX AI always look things up, and there was a file, an edited file or an answer from Knowledge in the same chat.
  Words from it could go out with a search without the question that is asked for private things, also after the message with the file was deleted. What was sent cannot be called back.
- **Access keys in a message.** Affected: you wrote or pasted one into a message that was looked up. It could go out with the search, and so could a password that you wrote there. Make a new one where it came from. Known kinds of keys, long random words, and what you clearly call a password, a PIN or a key are not searched for now.
- **“Do not go online.”** Affected: you wrote this in a message and DENBOX AI looked something up all the same. More wordings are understood now, and where a message may only speak of the internet, DENBOX AI asks before it looks. Other languages and unusual wordings can still be missed; **Never** in Preferences → Privacy is the sure way.
- **What can still be missed.** A password or a PIN that nothing clearly calls one, also in another language or an unusual wording, a short random password, and a word that the model translated, spelled or wrote in another way.

## Corrected in 0.18.1

These problems are in 0.17.1 and earlier. Please update. There was no release 0.18.0: its tag is public, but the release was stopped before any download of it was published.

- **Files read with "Read file or transcribe".** Affected: you read a legal-case or Knowledge document this way in an ordinary chat, and then asked a cloud model, Ollama or LM Studio in that chat.
  The text could be given to it. Chats made before the update are not marked: start a new chat before you ask such a model about these things.
- **Code page.** Affected: you trusted a folder that came from somebody else as a copy or an archive. Looking at a change or an earlier commit there could run a program you had not agreed to.
  If you do not trust where the folder came from, get a fresh copy of the project.
- **Legal cases.** Affected: you wrote about online research in a case. It could be switched on although you did not give that command. Look whether it is on for your cases.
- **Names in legal cases.** Affected: you used online research in a case, and a name in its papers also stands in a mail or web address there.
  The name could go out with a search, to the public law websites that DENBOX AI asks. What was sent cannot be called back; the update leaves such names out.
- **Chats with a legal-case or Knowledge document.** Affected: you attached such a document to an ordinary chat, then deleted that message, removed the document from the case or from Knowledge, or exported and imported the chat, and asked a cloud model, Ollama or LM Studio in that chat afterwards.
  Later answers that repeat the document could be given to it. Chats where this was done before the update are not marked: start a new chat before you ask such a model about these things.
- **Chats deleted for good.** Affected: you chose “Delete permanently” or “Empty Trash” and relied on the words that everything is erased from this Mac. Backups that you made, and data that an earlier restore set aside, can still hold such chats.
  The question now says so; the update does not delete these copies. Delete backups you no longer want, and remove what was set aside with Preferences → Privacy → **Remove data from this Mac…**
- **Connected tools that gave no answer.** Affected: a tool that sends or changes something was called, and no answer came. The report said that the call had failed, although it may have been done.
  If it mattered, look at the service itself before you repeat it.

## Corrected in 0.17.1

These problems are in 0.17.0 and earlier. Please update.

- **Connected programs and allowed commands.** Affected: you connected a program, or allowed the agent a command, that you do not fully trust. It could learn more about other
  programs on this Mac than it should, or get past other limits set for it, and in some projects it could reach DENBOX AI's own data, with your chats. If another connection had a password while such a program ran,
  change that password.

## Corrected in 0.17.0

These problems are in 0.16.0 to 0.16.4. Please update.

- **Connected programs and allowed commands.** Affected: you connected a program, or allowed the agent a command, that you do not fully trust. It could change settings of other
  apps on this Mac, and a connected program could read more files outside your home folder than you would expect. After the update, remove connections you do not know, and look
  through the settings of apps that behave differently than before.
- **Questions that did not show everything.** Affected: you agreed to a long command, tool call or change of a file. The question could leave out a part without saying so.
  If the project, page or tool came from somebody you do not fully trust, look through what was changed there.
- **Tasks in web pages and Mac apps.** Affected: you allowed the agent all ordinary buttons for the rest of a task. It could press some buttons without asking although they do more
  than show something. If you were signed in there, look through what was sent, ordered, changed or deleted.
- **What is left of something deleted.** Affected: you deleted a chat, a document or a legal case. The next new one could get what belonged to it, and an assistant could answer from
  a document that it was never given.

## Corrected in 0.16.4

These problems are in 0.16.0, 0.16.1, 0.16.2 and 0.16.3. Please update.

- **A backup from somebody else.** Affected: you restored a backup that you did not make yourself. It could change more than your chats, up to running
  a program with your rights. Restore only backups that you made yourself. If you restored one from somebody you do not fully trust, look through your
  connections, plugins, scheduled tasks and the folders on the Code page after the update, and treat this Mac as possibly changed by a stranger's program.
- **Pull and push in a project from somebody else.** Affected: you trusted such a project on the Code page and pulled or pushed there. It could run a program
  with your rights or hand your sign-in for the Git server to a stranger. If you do not fully trust the person the project came from, make a new token or
  password at your Git server, and treat this Mac as possibly changed by a stranger's program.
- **Browse tasks.** Affected: you allowed a site in a Browse task. The task could open links and send some forms there without asking you. If you were signed in there,
  look through what was ordered, confirmed or changed.

## Corrected in 0.16.2

These problems are in 0.16.0 and 0.16.1. Please update.

- **A command out of its limits.** Affected: you approved commands of the agent in a project, or let a connected program change a project, and the
  project, a document or that program came from somebody you do not fully trust. Git's own data in the project could be changed so that DENBOX started
  a program with your rights. Files with passwords and keys in the project could be read. The update does not clean such a project: get a fresh copy
  from its source, and change passwords and keys that were in it.
- **A dropped file in place of the window.** Affected: you dropped a web page file (`.html`) from somebody else on the preview beside a chat, and the window
  then showed a strange page or stayed empty. That page could ask the app for everything it can do.
- **A page made in a chat could send out what is written in it or typed into it.** Affected: you opened such a page after the model had read a text from somebody else. The page
  could not read other chats or files.

## Corrected in 0.16.1

These problems are in 0.16.0. Please update. The version in development does not have them either.

- **Program code from a model folder.** Affected: you added a picture model from a folder you got from someone else. Its `config.json` could name a
  Python file (`model_file`) that then ran with your rights as soon as the model was added. If you find `model_file` in the `config.json` of such
  a folder and do not know the source, do not use the folder, and treat this Mac as possibly changed by a stranger's program.
- **Private text sent to a cloud model.** Affected: you used a cloud model in a chat that earlier held a legal case, Knowledge answers, agent
  reports, spoken words or text from files. That text could be sent to Hugging Face and the provider that ran the model.
- **Data left behind.** Affected: you used "Remove data from this Mac" for your chats. The agent's undo copies of your files (`checkpoints`), `skills`,
  `plugins` and `tooldata` stayed in the data folder. Choose it again in 0.16.1, or delete these folders in Finder.

## What the app is designed to do

- Language models run on your Mac. Cloud models are off until you choose one, and you see the exact text and agree before each answer. Older messages from 0.16.0 and 0.16.1 stay on this Mac, unless 0.16.1 asked a cloud model.
- Code shipped inside a model folder is never run: a model that asks for it is refused when it is added and before every load. Model downloads are checked against their published checksums; for the models DENBOX AI may choose by itself, revision and checksums are inside the app.
- A command of the agent runs only after your yes, in a sandbox: it can change files in the project, but not Git's settings there, and has no network and
  no access to files whose names show that they hold passwords or keys (the [known issues](docs/KNOWN_ISSUES.md) say which it cannot know). DENBOX runs Git for the Code page outside of this sandbox.
- A page made in a chat has no network and cannot call the app. The window never shows another page than its own.
- A restored backup switches nothing on. Even so, restore only backups that you made yourself: the app cannot see who made one.
- Tokens are kept in the macOS Keychain. Diagnostic reports remove tokens, keys, e-mail addresses and private paths.
- The app does not turn off Gatekeeper, quarantine or any other macOS protection.

The details are in [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) and [docs/PERMISSIONS.md](docs/PERMISSIONS.md).
