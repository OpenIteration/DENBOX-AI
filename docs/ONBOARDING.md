# First start

Someone new without a model sees one sentence and one button: "To chat, DENBOX needs an AI model on this Mac. It is free, and works without
internet afterwards." and **Download and start chatting, 3.1 GB**. DENBOX picks the model by itself (below). Opening the app and typing
ask nobody and download nothing. The button names the size, because a download can cost money on some connections; the line under it names the model, its licence, and what huggingface.co sees.

## Or just write

A message sent while no model can answer starts the same download by itself (`autostart` in `studio.py`). The line above the message box says so before: "Sending a message
starts the download of Qwen3-VL 4B, 3.1 GB, from Hugging Face. It is free. Then DENBOX answers." The question stands in the chat. Under it: which model is coming and why, the progress,
percent, time left, Pause and Cancel. When the model is ready, the question is answered without a press and the model stays chosen. Two messages start one download.

**Cancel is respected,** and so is Discard in Preferences, Models. The question stays, and nothing starts by itself any more, not for this question, the next ones, or after a restart (setting `auto.off`), also when DENBOX was closed before the download had stopped. The line says so and has the button. Pressing it takes the "no" back.

It never starts by itself, and the line says why:

| When | Then |
|---|---|
| A model is here and only needs to be chosen or tried | The button uses that one |
| Another download is running, or one was paused | That one goes on, or waits for Go on |
| Expensive connection or Low Data Mode, also when it comes while huggingface.co is asked | The size, and one press. On another network it starts by itself |
| Too little memory for `pick()` | The reason; a press is still possible where the model may fit |
| Too little storage | What is needed and what is free. The question waits; once there is enough room the download starts by itself, and the line says so before, with the model and its size, also the larger one that is taken if there is room for it |
| A task in Mac apps or on the web | The line says that only the button starts a download. The task stays in the message box |
| A temporary chat | Nothing of it is written down for the wait: the text stays in the message box, and the line says before that only the button starts a download |
| The person deleted the only model, in Preferences or with "Remove data from this Mac" | One sentence that no model is there any more, and the button. This counts like Cancel, until the button is pressed |
| A model was chosen and is not there now: its disk is not connected, its folder vanished, its record cannot be read, or its program was disconnected | The reason and the button. A cloud model or another program that cannot be reached is still the chosen model: nothing starts |
| The real size is more than a fifth larger than the figure shown | The real size, and one press |
| Safe mode | The button |

Without internet the line says so; the question waits, and the download starts within about 20 seconds after the connection is back, unless Cancel was pressed.

## The model chosen for this Mac

`firstrun.pick()` is one pure function; the button and the message use the same answer. It takes what was read on this Mac: memory, the memory macOS gives a program on the graphics chip
(Metal), a limit from PerfLimiter, graphics cores (`ioreg`), free storage and the version of macOS (`thismac.py`; nobody else is asked). It returns the largest model that runs well, not the largest that fits:

1. Only recommended models with a real run of ours. That is Qwen3-VL 4B and Qwen3 1.7B today. **Qwen3 8B had none, so it is never taken by itself**; with a measured speed in `FACTS` it would be, from 24 GB on.
2. The need by the estimate of the app and a fifth more must fit in the smallest of: 80 % of the memory, the limit of macOS, the limit of PerfLimiter. The Mac has the memory the model is meant for.
3. Speed: tokens per second measured on an M4 Max (40 graphics cores), times the share of the cores, and half of that, must be 15 or more. **This is a careful rule and not a measurement:** no other chip was tried.
4. 6 GB of storage stay free after the download, also when a button started it. (With less than 5 GB of 2^30 bytes no model is loaded.)
5. What could not be read makes it the smallest model.

| Mac | Chosen |
|---|---|
| 8 GB | Qwen3 1.7B |
| 16 GB with 7 graphics cores | Qwen3 1.7B |
| 16 to 128 GB with 8 graphics cores or more | Qwen3-VL 4B |
| the same with less than about 9.1 GB of free storage | Qwen3 1.7B |
| less than about 7 GB of free storage, or macOS 13 | none by itself |

## Which files come

For the two models that may come by itself, `PINS` in `models.py` names the exact revision and the size and sum of every file. The app asks huggingface.co for that revision and no other, for a message and
for the button. Names, sizes or sums that differ are refused before a file is asked for; a file whose content differs is removed after its download and not used. If the revision is gone, one sentence says so and
the button offers the next smaller model. Nothing else begins by itself.

The sums are SHA-256, from the site's own record of 2026-12-23. For Qwen3-VL 4B all files were on our Mac and gave the same sums. For Qwen3 1.7B they were not; three small files of it (`config.json`,
`tokenizer_config.json`, `model.safetensors.index.json`) have only the git sum (SHA-1), because the site names no SHA-256 for them.

**Models picked by hand are different.** One from the catalog, or Qwen3 8B, comes in the version huggingface.co has now, or the one shown in its details. Its files are compared with the sums that the same site publishes:
that finds a broken download, not a site that sends other files on purpose.

The words are "chosen for 48 GB of memory, 40 graphics cores and 735 GB of free storage", never "best".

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

A line above the message box, or under the question that waits, shows the download, the check of the files and the test answer. Percent are the bytes received; the time left is said only after
five seconds of measuring, from the speed of the last half minute.

The line below the message box and the model chip follow: "Getting your AI model, 11%", "Almost ready", then the short name of the model with the full one in its tip. Without a model they lead to the button.

A question can be sent at any time. Without a model it stands in the chat (`rooms.waiting` in `store.py`) with "Will be answered as soon as the model is ready",
can be edited or taken back, and survives a restart. When a model on this Mac can answer, it is asked once by itself (`answerwaiting` in `studio.py`). It is never sent to a cloud model or
another program that way: then it says so and offers **Send now**. In an archived chat or one in the Trash it waits until the chat is back; a question in a temporary chat does not wait at all. One question can wait in each chat; the text of a second one stays in the message box.

When the test answer has passed and no model was chosen, this model answers from then on; a choice made by hand is never replaced, and a model chosen for a project or a kind of task still answers there. So it takes
one press: Send, or Download and start chatting and then Send. The tests of answers as data and of tools come after it. They end when a question is asked and run again after the answer.

| What happens | What the line says and offers |
|---|---|
| The connection is lost, or this Mac slept | It says so and goes on by itself, however long it takes, at most a minute after the connection is back |
| Something else answers in the place of huggingface.co: a sign-in page, a company's filter, or the date of this Mac is wrong | It says that, and what helps; it goes on by itself once that is over |
| The Mac is now online through a phone, or Low Data Mode is on (`thismac.py` asks macOS), also after a while without any connection | It says so, waits, and goes on by itself on another network; Go on anyway. Whoever presses the button while on a phone has decided, and the text beside the button says it |
| The model is here, but there is not enough free memory (or disk space) for its test answer | It says how much it needs and how much is free, looks again every minute and goes on by itself; Try again, or the smaller model with one press |
| DENBOX was closed or ended | The download, or the test answer, goes on by itself at the next start. If DENBOX ended twice during the test answer, it waits for Go on, in case the load was what ended it |
| Pause was pressed | Go on (from the bytes received), More choices. It stays paused, also after a restart. Pressed without a connection, Go on says so and goes on when there is one |
| A file is damaged, the disk is almost full | The reason, Go on, More choices. A download stops while 1 GB is left, so that chats and typed text can still be saved |
| The model cannot be loaded or gives no usable test answer | The reason, the next smaller model with its size, Try again (without a new download), More choices |
| The model does not fit this Mac | The reason before anything is downloaded, and the next smaller one. More choices stays open and says the reason |

What was typed stays in the message box in every row, and a waiting question in its chat, also after a restart. If the model fails
while it answers, the question is in the chat (Regenerate) and the next text stays in the box. On a full disk the text stays, and closing the app asks first.

An installation with the owner's Qwen4 checkpoint skips the first screen. In the packaged app the Setup page (permissions) opens instead when a model is
there already; otherwise it is in Preferences.

Tests: `tests/test_firstrun.py`, `./stage.command firstrun` (the real window from one press to the answer, with stand-ins), `./stage.command newcomer` (no connection),
`./stage.command fresh` (a real download of about 3 GB), `python tests/onboarding_facts.py` (counts the presses).
