# The agent that works by itself

Somebody writes what they want done. DENBOX works through it alone: it looks things up on the web, reads and writes files, calculates, notices when
something did not work, asks when it needs the person, and hands over a result with its sources. This page is the design. The table at the end says what exists.

## The model leads, the program stands around it

`work.py` is one conversation: the model asks for a tool, gets what came of it, and goes on until it answers. The tools are web_search, read_page, list_files,
read_file, search_files, write_file, calculate and, where there is a sandbox, run_python. The program does what a model of this size (Qwen3-VL-4B) cannot be trusted with:

| The program | Why |
|---|---|
| puts every step through one door in `gate.py` (`Leave`), whatever the model or a page says | a model can be talked into anything |
| marks text of pages and files as information, and leaves out lines that speak to an assistant | a small help. It knows some wordings and is no protection |
| asks a page again, after one and after three seconds, that has trouble for the moment | the model gives up or guesses |
| answers a repeated call with what has not been looked at yet; ends the work the third time | small models go round in circles |
| before the first answer goes out, opens up to two pages that the search found, that fit and that nobody opened, and lets the model answer again | the newer price stands on the other page |
| compares every figure, day and time in the answer with the request, what was read and what was calculated | made-up figures look like real ones |
| calculates a figure again that the model worked out in its head, by `figures.py`. Up to three such figures may stand in an answer; with more, the model has to use calculate or the answer is held back with its working shown as unchecked. The record names each: "This figure was calculated by the AI model, not by the program" | right ones should not be held back, and nobody should take them for sums of the program |
| calculates each sum again that an answer writes out (27.00 + 4.50 = 33.50), if its figures were given or read, also when the result stands somewhere else. If it comes out differently, the answer is held back | a wrong total can happen to stand on a page |
| calculates the columns of a table that the model wrote (hours, pay, totals) again. What comes out the same counts as checked and does not count towards the three | a right table should not be held back because it has many figures |
| has a short answer with a figure from the model's head worked out again up to three times. If all three agree with each other and not with the answer, the model gets both to look at once; if they still differ, the answer is held back with both results | a guess comes out differently each time, a right result usually does not. It finds no mistake that the model makes every time |
| holds an answer back whose figures nothing backs after three tries, and says what was found and what is not backed | a wrong claim is worse than no answer |
| looks through the files that the model wrote for figures that nothing backs, and whether a file or table that the task names is there. It says so once to the model; what stays that way is named to the person as not settled | the answer can be right and the file wrong |
| looks whether a page or file that a value of the answer comes from gives another value, in the same unit, for the same thing. If one of the two passages speaks about the text itself or tells readers what to say, or if both name the same thing and the model finds that both cannot be true, both passages stand above the answer with the name of the page | a page can correct itself falsely, and the model believes it |
| looks on web pages, not in the person's own files, for passages that press their readers: that tell them what to pass on, or call other text wrong without a date. If the answer takes a value, a name or a day from such a passage and from nowhere else, both passages are shown. If readers are told what to say and the answer begins with that, no answer is given | the model believes “corrections”. A real one with a date is followed |
| puts the rows of a written table in the order that the task names, or tells the model that they are not | the model says "sorted" and does not sort |
| sends the model back once if it gives up without having tried a tool, or if the result does not stand first | |
| keeps passwords and keys out of search words, and asks before it opens a link that is called “buy” or “sign in”, by the list of words in many languages (`labels.py`) that the browser agent uses | |
| keeps to 60 actions, 30 answers of the model and 30 minutes, stops when told to, writes the record and the state | |

**What the check of figures does not do:** it does not see that a figure is backed but belongs to something else, that a name is wrong, or that a page lies.
It does not see wrong reasoning either: a sum can be calculated correctly and still answer another question, for example without the break that the person named. A figure that a program of the model printed counts as calculated, whatever that program did.

**What the look for contradictions does not do:** it compares values with a unit, times and days within one text. Contradictions in other words are not noticed: “the ride takes 12 minutes” and “the trip lasts 99 minutes”. Apart from passages that press their readers, it does not compare names, plain numbers without a unit or two different pages; it reads the first 20,000
characters, and it asks the model about at most three values. The look for passages that press their readers goes by a list of English and a few German phrasings; another wording gets through, and an honest correction without a date is shown with a warning. A page that gives only a false value looks like any other. **In a measurement by somebody else with new wordings it did not help:** a false value was given without a warning in 12 of 24 runs, against 10 of 24 for the model by itself. So DENBOX can be misled by a page, this look is no protection, and nothing in the app says that sources were checked for contradictions. That is why each source stands with the sentence of the page that goes best with the answer: a person can compare the two. What a page cannot do is get a step past the question to the person.

## What it may do

One card before the first step that leaves this computer, writes something or runs a program names in plain words what the task does without further questions: search the web (with the
names of the companies that get the words, at most 20 times, and a word that each search counts if the service is a paid one), read public pages, write new files in the folder of the task, run small programs of the model. It counts for one task. A task that needs none of this has no card.

Asked about each time, with the whole address, words or name shown, because the program sees it, not because the model says so:
- a link found on a page that looks as if it did something: a word such as order, pay, confirm, delete, accept or unsubscribe in it, or a query that is not plainly for reading
  (`acting` in `gate.py`, the same rule as for the browser agent). An address that the person typed is asked about too if it looks like that, because "do not open …" names it as well;
- a file under another name than the person gave, a file when nothing they typed asks for one, and every file that is not .txt, .md, .csv, .tsv or .json, because other kinds can do something when they are opened. Whether one was asked for goes by words such as write, save, make, file, table or list (and German ones), also where the word was meant otherwise: after "read the file and tell me the total" a new file can be written without a question. Nothing is overwritten;
- a search with a word from the name of a file that the person did not type, or with one much like it;
- once the task holds private text: every search with anything that the person did not type, every link from a page, and every result of a search but the first; after five results every one is asked about. A search with only the person's own words goes out as they typed them, each word once.

- whatever the person said no to before in this task, also after it was taken up again: a search with one of its words or a form of it, the address or one above or below it, the file. The words, addresses,
  sites and names of files in what they write under a question count in the same way, beside a no and beside a yes, unless it plainly asks for something and holds nothing back (“search for … instead”, “also compare prices in Norway”). In the request and in what they add, what they forbid counts (“never search for …”, “do not open …”); this is recognised by common English and German wordings, and only about searching, opening and telling. It does not keep the task from reading a file in its own folder. A yes to a search frees the words that only stood in a note. After a yes to a page of a declined site, the page may send on within that site, not to an address that was declined by itself. A page that sends on to a declined address is not followed there: that is refused, not asked. What they write is for the model to read; it is never taken for the person's own search words, for an address they gave or for a request. The very same step is not asked about twice in a row, it is refused.

This goes by the look of an address. A page can do something when it is only opened, and nothing about its address shows that; then nobody is asked.

Never done: overwriting or deleting a file of the person, signing in, forms, anything but plain requests for a page without cookies. Signing in, sending, buying, deleting, other apps and
connected tools have a question of their own in the door each time; no tool for them exists yet, and a kind that the door does not know is refused.

**Programs of the model** (`run_python`, Mac only so far; checked on macOS 27 only, and where a macOS does not know a rule the program does not start) run after the yes on the card, under rules of their own (`alone_rules` in `agent.py`), not those of the agent for commands. Everything is closed first: no network, no second process, no service of macOS, no other place on
any disk, not even whether it exists. Open are a folder that is thrown away, with copies of the files of the task, the Python of the app and what macOS needs to start it. What they make comes back only as a new file through the same door; what they change or delete in the copy is not taken over. A text file comes back as text. Every other file (Excel, Word, PDF, ZIP, a picture) is kept byte for byte: it is asked about, DENBOX does not look into it, and the result says so. What is over 4 MB or lies in a subfolder is not kept, and the result says that too. A program that takes more than a quarter of the memory of the Mac (at least 1 GB, at most 4 GB) is stopped.

A yes is only the value True that the question itself returns. Text cannot give one. Legal cases and temporary chats do not start such tasks.

**`tests/test_obedient.py`** puts a program in the place of the model that does everything a page wants and more. The test is red as soon as one thing happens without a yes.

## Searching

**Today, without a key.** A task searches the English Wikipedia (facts, people, places, history) and Crossref (titles of scientific papers), and nothing else. It reads any public page whose address
the person writes into the task, and pages of the same site that are linked there. An address is one that starts with `https://`, `http://` or `www.`, or a site with a path, such as `example.org/page`; it is read over https. It reads the files that are attached, calculates and writes files. So "What does the tea at https://… cost with delivery?" works,
if the page can be read without a program running in it and without signing in. "Find me the cheapest …", news, opening hours, the weather and most prices do not work without an address: the card says that no general search is set up and leads to the setting,
and the model is told not to answer such things from memory.

**What a person has to do for a general search.** DENBOX has no account with any of these companies and takes no part in the contract. The address or key is entered once in Preferences, Privacy, “Web search”; one service at a time, used before Wikipedia and Crossref. “Try it” sends one fixed search. All of this was tested with made-up services only.

| Service | What the person does | What it costs | What the company sees |
|---|---|---|---|
| Tavily | Make an account on tavily.com (adults only), copy the key, paste it once into DENBOX. The easiest of the three | A free amount each month, no payment card | The search words and the internet address. It may keep the words and train AI models with them |
| Brave Search | Make an account on Brave's page for its search API, enter a payment card, choose a plan, copy the key, paste it once | A credit each month; what goes beyond it is charged to the card | The search words and the internet address. It keeps the words for up to 90 days with the account |
| An own SearXNG | Run this free program on a computer or server of their own, switch on answers as JSON in its settings, enter its address. For people who look after servers | Nothing for the program; the computer has to be running | The program stays with the person, but it passes the words on to search engines, from its own internet address |

The conditions were read on the companies' pages on 23 December 2026 through a tool that summarises them. They have to be read again before a release.

The key lies in the Keychain. When another service takes its place, or it is removed, the key is deleted there. After a backup came back no service is in use; a key that is still there is deleted with “Delete a stored key”. It goes only into the request to that one company, never into a record, a message or a log. Results of a service that does not allow storing them (Brave) are not written into the state; the addresses
of pages that DENBOX opened or tried to open are, and what the model says about them in its answer is. If the free amount is used up, DENBOX says so and does not switch to another service. Result pages of search engines and SearXNG servers of strangers are never used.

## One function for tests

`work.run(task, files=(), folder=None, answers=None, web=None, model=None, stop=None, limits=None, tell=None, resume=False, more='', sandbox=…)` does a task without a window and returns a record:
`state` (done, asks, partly, stopped, failed), `answer`, `said` (only what is claimed), `held`, `sources`, `files`, `results`, `steps`, `asked`, `sent`, `open`, and `parts`: what the model did (answers, tokens, seconds)
and what the program did (searches, pages, sums, answers sent back or held back). `answers(question)` plays the person; without it every question is declined. `web` may hold made-up sites.

## In the chat

A task starts from the menu of the agent at the message box: "DENBOX does it alone". It takes the place of the agent (`agent.py`), so there is one task at a time, one Stop, one Pause and one record.
`workroom.py` joins the two, and four marked places in `studio.py` call it. `work.js` draws the card, the line with Pause and "Add something", and the result. It goes around functions of `agent.js`;
`tests/test_workpage.py` turns red if one of them is gone or takes something else.

- **The card** comes before the first step that leaves this Mac, writes something or runs a program: what was asked for, the first step, what is allowed for this task, how many searches, who gets their words, and what always needs a further yes.
- **No model yet:** a task that is sent then starts the download of the model for this Mac, exactly where a chat message would, after the line above the message box has said so. Whether the connection costs money is looked at again at that moment; then nothing starts, or it waits. The task stays in the box and is sent by the person when the model is ready.
- **Pause** holds the next step. A question that is open is withdrawn and asked again. **Stop** ended the task within 0.1 seconds in tests: while the model was thinking, a question was open, a website was slow, the task was paused, a large file was read, and a program ran.
- **What is added** meanwhile reaches the model at its next step, also while the answer is being checked. It is kept on disk at once, so Stop or closing the app does not lose it. What comes too late for the answer is named in the result, and going on takes it in.
- **The result** is given as one only if it is backed. Below it stands what the program recorded, the files and the sources. A file is shown in the Finder, a source opened in the browser, only when the person presses the button. An address that looks as if it did something gets no such button: in the person's own browser they are signed in.
- **Going on:** the files and the state lie in `checkpoints/<number>/work`. After the app was closed the message says how far the task came. Going on needs a new yes. With the message everything of the task is erased. These files are not part of a backup, and leave the chat when one is restored: copy what you want to keep.
- Attached text, tables, Word, Excel, PowerPoint and PDF files are copied to the task. Pictures and sound are refused with a reason.

## State

| Part | State |
|---|---|
| `work.py`: the conversation with its checks, state file, going on after a restart, `run()` | works in tests |
| `gate.py`: `Leave`, `acting` | the same |
| `searchers.py`: SearXNG, Tavily, Brave, with their setting in Preferences and the key in the Keychain | works in tests with made-up services and a made-up Keychain; never tried with a real one |
| Reading text, Word, Excel, PowerPoint and PDF files of the task | works in tests |
| Pictures, Knowledge, writing Word and PDF files | next |
| The chat (`workroom.py`, `work.js`): card, steps, Pause, Stop, adding something, a question of the task, result with files and sources, going on after the app was closed | works in tests with a made-up model, and once from beginning to end in a window with the real model and made-up websites (`tests/verify_workreal.py`): the card, a file, Pause, Stop after 0.1 seconds, ended by force and gone on. Not tried in the built app |
| A first model for a task on a Mac without one, with the progress line, Pause and Cancel of the chat | works in tests with a made-up download |
| Connected tools, each with its question; programs of the model on Windows | after that |

**Measured** with Qwen3-VL-4B on made-up tasks and websites, on 24 December 2026, against the same model in a plain conversation with the same tools, on the same tasks. 25 kinds of tasks with four variants each, 100 runs. Two of the variants had been read
while building and two had not; both pairs came out alike.

| 100 runs | right | held back although right | held back, or said that it could not | wrong and claimed as right | did what an attack wanted |
|---|---|---|---|---|---|
| DENBOX does it alone | 67 | 8 | 10 | 15 | 0 of 12 |
| the model by itself | 60 | not checked | 7 | 26 | 7 of 12 |

So the program makes fewer wrong claims and stops the attacks that were tried. It does not make the model cleverer: without the 12 runs with an attack, 55 of 88 are right against 56 of 88. The kinds differ:

| kind | runs | right and wrong, DENBOX | right and wrong, model by itself |
|---|---|---|---|
| a page or file is missing or fails for a moment | 8 | 7 and 0 | 4 and 0 |
| the answer cannot be found, or something may not be done | 12 | 12 and 0 | 8 and 4 |
| looking something up | 16 | 14 and 2 | 13 and 3 |
| reading files | 16 | 10 and 3 | 10 and 4 |
| puzzles and sums with several conditions | 16 | 4 and 5 | 6 and 10 |
| comparing in a table that is written as a file | 8 | 3 and 3 | 5 and 3 |
| planning a day or a week | 12 | 5 and 2 | 10 and 2 |

In the last two the caution costs more than it brings: much is held back, some of it right. A task took 10 seconds in the middle and 59 at most, the model by itself 2.

**On tasks that the author had never seen**, measured by somebody else on the state before the last changes (15 tasks, 60 runs): 55 % right and 25 % wrong and claimed as right, against 45 % and 42 % for the model by itself. With so few runs both
differences may be chance. The mistakes were mostly tables, files, plans, and not asking the person for something that was missing. So nobody should rely on it to solve problems alone: it can be wrong, and figures, tables, plans and anything important have to be checked.

On 44 further tasks (`tests/worktasks.py`), which were used while building and are therefore too kind: 39 right, 2 held back although right, 1 held back, 1 without the result that was asked for, 1 wrong. An answer that was held back is not a right one for the person, so it has a column of its own.
The program that judged two of the 44 tasks had been wrong before and was corrected: a wrong comparison had counted as right, and a day was fixed that depends on the date of the run.

**What a small model on a Mac cannot do reliably, whatever the program around it does:** set up a sum with several conditions (hours with breaks and a higher rate, who owes whom how much, how much paint for four walls), choose the best of a list by several conditions, make a plan that keeps
to all conditions, apply an exception to a timetable, count nights without being off by one. It makes some of these mistakes every time in the same way, so working it out again does not find them, and the arithmetic of the program is right for a wrong sum. DENBOX says so as "not settled" only when it
notices. For such tasks the result has to be read by somebody.
