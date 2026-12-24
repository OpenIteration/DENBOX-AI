# First start

Someone new without a model sees one sentence and one button: "To chat, DENBOX needs an AI model on this Mac. It is free, and works without
internet afterwards." and **Download and start chatting, 3.1 GB**. DENBOX picks the model (`firstrun.py`, `easy`): of three recommended ones the first that suits
the memory, the limit from PerfLimiter and the free storage without a doubt. This is made from what the app knows by itself. Nobody is asked and
nothing is downloaded before the press. The button names the size, because a download can cost money on some connections; the line under it
names the model, its licence, and what huggingface.co sees.

The same button stands above the message box whenever no model can answer, for example in an old chat after the chosen model was removed or its disk is gone. Then the
line says that first. If another model on this Mac is ready, it offers that one instead of a download.

**More choices** holds everything else:

1. **What for?** Everyday questions, My documents, Coding, or I have a model already. For each of the first three there is one suggestion with
   its reason, what it needs of the memory of this Mac (an estimate), the size of the download, its licence, and whether we have a passed test for it. The other
   two models are listed below it with their reasons. A model that does not suit this Mac is never the suggestion while another one suits, and says why.
2. **Download and set up** does the same as the one button, for the model chosen there. If the download is more than a fifth larger than the figure shown, both ask again first.
3. **No internet:** a model folder or GGUF file on this Mac or on a disk. It is checked, tested and used without any connection.
4. **Browse AI models**, **Set up cloud**, **Help me choose** and **Close**. The first asks huggingface.co. Help needs no connection. The cloud needs an own token and asks before each message.

## From the press to the first answer

A line above the message box shows the download, the check of the files and the test answer. Percent are the bytes received; the time left is said only after
five seconds of measuring, from the speed of the last half minute.

The line below the message box and the model chip follow: "Getting your AI model, 11%", "Almost ready", then the short name of the model with the full one in its tip. Without a model they lead to the button.

A question can be sent at any time. Without a model it stands in the chat (`rooms.waiting` in `store.py`) with "Will be answered as soon as the model is ready",
can be edited or taken back, and survives a restart. When a model on this Mac can answer, it is asked once by itself (`answerwaiting` in `studio.py`). It is never sent to a cloud model or
another program that way: then it says so and offers **Send now**. In an archived chat or one in the Trash it waits until the chat is back; a temporary chat takes it with it. One question can wait in each chat; the text of a second one stays in the message box.

When the test answer has passed and no model was chosen, this model answers from then on; a choice made by hand is never replaced, and a model chosen for a project or a kind of task still answers there. So it takes
two presses: Download and start chatting, then Send, in any order. The tests of answers as data and of tools come after it. They end when a question is asked and run again after the answer.

| What happens | What the line says and offers |
|---|---|
| The connection is lost, or this Mac slept | It says so and goes on by itself, however long it takes, at most a minute after the connection is back |
| The Mac is now online through a phone, or Low Data Mode is on (`netcost.py` asks macOS) | It says so, waits, and goes on by itself on another network; Go on anyway. Whoever presses the button while on a phone has decided, and the text beside the button says it |
| The model is here, but there is not enough free memory (or disk space) for its test answer | It says how much it needs and how much is free, looks again every minute and goes on by itself; Try again, or the smaller model with one press |
| DENBOX was closed or ended | The download, or the test answer, goes on by itself at the next start. If DENBOX ended twice during the test answer, it waits for Go on, in case the load was what ended it |
| Pause was pressed | Go on (from the bytes received), More choices. It stays paused, also after a restart |
| A file is damaged, the disk is almost full | The reason, Go on, More choices. A download stops while 1 GB is left, so that chats and typed text can still be saved |
| The model cannot be loaded or gives no usable test answer | The reason, the next smaller model with its size, Try again (without a new download), More choices |
| The model does not fit this Mac | The reason before anything is downloaded, and the next smaller one |

What was typed stays in the message box in every row, and a waiting question in its chat, also after a restart. If the model fails
while it answers, the question is in the chat (Regenerate) and the next text stays in the box. On a full disk the text stays, and closing the app asks first.

An installation with the owner's Qwen4 checkpoint skips the first screen. In the packaged app the Setup page (permissions) opens instead when a model is
there already; otherwise it is in Preferences.

Tests: `tests/test_firstrun.py`, `./stage.command firstrun` (the real window from one press to the answer, with stand-ins), `./stage.command newcomer` (no connection),
`./stage.command fresh` (a real download of about 3 GB), `python tests/onboarding_facts.py` (counts the presses).
