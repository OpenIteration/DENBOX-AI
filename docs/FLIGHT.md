# Flight mode

One switch that keeps DENBOX AI off the internet. New in 0.22.0.

**It is a switch for DENBOX AI, not for this Mac.** Other apps, macOS, iCloud and the browser go online as before. To cut off the whole Mac, use Control Center.

## Where it is

- The plane below the message box, beside the name of the model.
- Preferences, Privacy: the same switch, what is still connected, and whether other programs on this Mac may be used meanwhile.
- The menu DENBOX AI, and Commands (⌘K).
- `denbox flight on`, `denbox flight off`, `denbox flight status`. `on` ends with code 1 if something is still connected.

All of them turn the same switch, for the app, the command line, the local API and the assistant of PerfLimiter. It stays as it is when the app or the Mac restarts, also after a power cut.
Only the owner turns it: no model, task, connection or program that uses the local API can.

## What it says

| Words | When |
|---|---|
| Turning on… | Pressed. Nothing new goes online, and what is connected is being closed |
| Flight mode | Nothing that DENBOX AI knows of is connected any more |
| Not complete | Something could not be ended, and it is named. That is an open terminal: DENBOX AI does not close it by itself, because work may be running in it |

## Single switches

Under the main switch, “Switch off single ways online”: cloud models, models from Hugging Face, web search and pages, law lookup, browser tasks, connections, Git, links into your browser, terminal. In a terminal: `denbox flight stop web`, `denbox flight allow web`.
They are in the same file and are asked in the same place. What is switched off is refused, and ended if it was connected. Flight mode counts before them and leaves them as they are. Ollama, LM Studio, Claude Code and services on this Mac belong to flight mode only.

## The sign beside the plane

New in 0.23.0. The Wi-Fi sign beside the plane shows how fast DENBOX AI is using the internet right now, in kbps or Mbps, and at the bottom right stands the address it is connected with, as in a browser. Pressed, it lists with whom, now and before, and how much was received and sent since the app was opened.

- Only what DENBOX AI does: the app, its browser and the programs it started. Not other apps, and not work inside this Mac.
- The figures come from macOS, once a second while something is connected. A connection that is over in less than a second or two can be missing in them; its address is still listed. Names that macOS looks up for DENBOX AI are not counted.
- What stands behind “?” in an address is never shown or written down, because it can hold your words or a key.
- The addresses are forgotten when the app is closed. A terminal, Git or a connected program is shown by its name, because DENBOX AI does not know its addresses.
- An address in the list says that DENBOX AI connected with it, not that anything there was true or safe.

## Ready without internet?

Preferences, Privacy, the button Check now (`ready.py`). It looks at six things and says yes, no or not known for each: a model that answers, voice that listens and speaks, the engines for pictures and videos, Knowledge, and the last backup.
A model counts only with whole files and a passed test answer. In Knowledge a search is really tried. The date of a backup is kept since this version; whether the file is still there is not known.

If this Mac loses its connection by itself, DENBOX AI says once that everything on this Mac still works. It does not turn flight mode on. macOS tells the page about the connection; nothing is sent to find out. That was tried with a made-up loss, not by switching off a network.

## What it does to each way out

[DATA_PATHS.md](DATA_PATHS.md) says it row by row in its last column, and `tests/test_datapaths.py` fails if a way out does not ask. In short:

- Refused, and ended if it was running: cloud models, the catalogue, downloads, web searches, web pages, law lookups, the browser of a task, Pull and Push, connections that use the internet, links into the browser.
- Goes on: chats with a model on this Mac, files, Knowledge, voice, the local API, Git inside a folder, connections without a right to the internet.
- A new terminal and the programs that make pictures and videos run in a sandbox of macOS that lets nothing out.
- Ollama, LM Studio, Claude Code and services at 127.0.0.1 are refused, because DENBOX AI cannot see what they send on. One tick in Preferences allows them (`denbox flight on --other-programs yes`).

Nothing goes on by itself afterwards. A download that was paused by it waits for Resume, and a question that waited for a first model waits for the button.

## How it works

`flight.py`. The state is one small file in the data folder (`flight/state.json`), written whole or not at all. No file means off, a file that cannot be read means on.
Each way out asks right before it connects and holds a lock on a file of its own while it is connected. Programs that it starts inherit the lock, so macOS keeps it until the last of them is gone, however they end.
Turning on writes the state first and then looks at the locks. A program that is connected hears of the change from macOS, without a clock that runs all the time.

A restored backup does not change the switch, and removing the data of DENBOX AI does not turn it off.

## What it does not prove

- It covers what DENBOX AI does and starts. An app that a computer task works in goes online by itself if it wants to.
- ⌘C belongs to macOS, and Universal Clipboard can carry it to your other devices. The Copy buttons mark their text for this Mac only.
- The data folder is an ordinary folder. If iCloud Drive or a backup program copies it, that goes on.
- Whisper, ffmpeg and MLX work on files of this Mac and get offline settings, but no sandbox.
- A file that is damaged while DENBOX AI runs is noticed at the next connection, not at once.

Tests: `tests/test_flight.py` (the switch, over several programs), `tests/test_flightways.py` (each way out), `tests/test_flightpage.py` (the page), `tests/test_netuse.py` (the sign beside the plane), `tests/test_pull.py` (a download), `tests/test_ready.py` (ready without internet), `tests/test_launch.py` (Claude Code). They use servers on this Mac; nothing outside is contacted.
