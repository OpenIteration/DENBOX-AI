# Samples

Two small plugins that come with DENBOX AI. Read them to see how a connection works, try them, or copy a folder and change it. Each one is a single Python file without other parts. DENBOX AI runs it with its own Python, so nothing has to be installed.

Add one under Preferences → Plugins → Samples. Like every plugin it starts switched off, with no tool allowed and in no project.

## What each one can read and send

| | `notes` | `repository` |
| - | - | - |
| Reads | Only the notes it wrote itself, in its own private folder | Only the folder of the open project, if you set "Files of the open project" to "Read only" under Preferences → Tools → Edit, and in it only files that git keeps track of. Also the name of the branch and the local record of commits (`.git/HEAD`, `.git/index`, `.git/logs/HEAD`) |
| Never reads | Your files, chats, other notes | Files that git does not track, files that usually hold passwords or keys (such as `.env` and `*.pem`), links, `.git/config`, other folders |
| Writes | New notes in its own folder. It cannot change or delete one | Nothing |
| Gives to the AI model on this Mac | The titles, and the text of a note that is asked for | File names, the lines that are asked for, the messages and dates of commits. No names or mail addresses of people |
| Sends over the network | Nothing | Nothing. It knows no GitHub account and no token |
| Passwords | None | None |

The first five rows say what the source does. DENBOX AI does not take that on trust: the sandbox keeps each program away from the network (unless you allow it), from your home folder and from the data of DENBOX AI, and lets it write only to its own folder. Files outside your home folder that every program on this Mac may read are not blocked by the sandbox; the samples do not open them.

Every call is shown to you before it is made, with everything that is sent to the program. Text that a tool returns becomes part of the task, and tasks use a model on this Mac. If you start a task from a chat, later messages of that chat know what the agent reported. If you chose a cloud model for the chat, the report goes there with them.

Removing the plugin `notes` deletes its notes.
