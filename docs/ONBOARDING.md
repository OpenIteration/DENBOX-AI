# First start

Someone new without a model sees **Get started**. It is made from what the app knows by itself: the memory and free storage of this Mac, three
recommended models with rounded sizes (`firstrun.py`) and the results in `tested.json`. Nobody is asked and nothing is downloaded before a press.

1. **What for?** Everyday questions, My documents, Coding, or I have a model already. For each of the first three there is one suggestion with
   its reason, what it needs of the memory of this Mac (an estimate), the size of the download, and whether we have a passed test for it. The other
   two models are listed below it with their reasons. A model that does not suit the memory, the limit from PerfLimiter or the free storage is
   never the suggestion while another one suits, and says why.
2. **Download and set up** asks huggingface.co for this model, checks that it can run here, downloads it and tries a test answer. If the download is more
   than a fifth larger than the figure shown, the app asks again first.
3. **No internet:** a model folder or GGUF file on this Mac or on a disk. It is checked, tested and used without any connection.
4. **Browse AI models**, **Set up cloud**, **Help me choose** and **Skip for now**. The first asks huggingface.co. Help needs no connection. The cloud needs an own token and asks before each message.

## From the press to the first answer

The screen closes and a line above the message box shows the three steps: download, check of the files, test answer. The question can be typed meanwhile.
When the test answer has passed and no model was chosen, this model answers from then on; a choice made by hand is never replaced, and a model chosen for a project or a kind of task still answers there. So it takes
two presses: Download and set up, then Send. The tests of answers as data and of tools come after it. They end when a question is asked and run again after the answer.

| What happens | What the line says and offers |
|---|---|
| Paused, or DENBOX was closed | Go on (from the bytes received), Choose another |
| The connection drops, a file is damaged, the disk is almost full | The reason, Try again, Choose another. A download stops while 1 GB is left, so that chats and typed text can still be saved |
| The model cannot be loaded or gives no usable test answer | The reason, Try again (without a new download), Choose another |
| Closed during the test answer | Test now. It does not start by itself, in case the load was what ended the app |

What was typed stays in the message box in every row, also after a restart. A question sent too early comes back into the box. If the model fails
while it answers, the question is in the chat (Regenerate) and the next text stays in the box. On a full disk the text stays, and closing the app asks first.

An installation with the owner's Qwen4 checkpoint skips the first screen. In the packaged app the Setup page (permissions) opens instead when a model is
there already; otherwise it is in Preferences.

Tests: `tests/test_firstrun.py`, `./stage.command firstrun` (the real window with stand-ins), `./stage.command newcomer` (no connection),
`./stage.command fresh` (a real download of about 3 GB), `python tests/onboarding_facts.py` (counts the presses).
