# Help

Preferences → Help, ⌘?, Commands → Help, and "Help me choose" behind "More choices" on the first screen (docs/ONBOARDING.md). It needs no AI model and no network.

- **Articles** are in `help.json`: fixed texts that people write and review. `bundle.py` puts them into the page. No model writes, picks or changes them, and the page says so together with the version they belong to.
- **Search** (`help.js`) runs in the page and sends nothing. It knows other words for the same thing (`words` in each article) and allows small typing mistakes. It reads the first 300 letters and 30 words. It is English only and does not understand a sentence, it compares words.
- **What DENBOX sees now** (`guide.py`) reads the state of the app and names an article for what is wrong: no model, a damaged record or model, a missing or failing engine, a stopped download, a full disk, PerfLimiter, Ollama or LM Studio not answering, the microphone, a waiting restore or removal, safe mode and the checks of Diagnostics. What it cannot know is called "Not known". A connected program on another computer is not asked.
- **Nothing is repaired from here.** "Show me" opens a page of Preferences and points at a control. The owner presses it. Repairs are shown there before they are made (docs/CRASH_RECOVERY.md).

## Readings and the report

"Readings of this Mac" shows the numbers DENBOX has, each with what kind of number it is, where it comes from and how old it is: stated by macOS or PerfLimiter, measured, counted, the result of a test, or an estimate. An estimate says so in the value itself. What is missing is "Not known", never 0 and never an old number without its age. A page left open lets the ages grow.

"Report to copy…" shows the whole report first. Lines can be deleted; "Copy this text" copies exactly what stands there. DENBOX sends it nowhere.

`guide.py` puts nothing in that a person may have named: no model, folder, file, chat or address. It does not remove such words afterwards; its sentences are fixed and take only numbers and words from a known list. The report of Diagnostics (`health.report`) is another one: it names the model and uses `redact.py`.

## Writing an article

- Put the name of a control in double brackets, `[[Use this model]]`, exactly as it stands in the app. A step may name a page and a control for "Show me".
- A sentence with a number, or one that says tested, supported, compatible and the like, needs an entry in `facts`: the sentence, a file in `docs/`, and words that stand in that file.
- `tests/test_help.py` checks all of this, so a renamed button or a changed known issue stops the build. It compares words. Whether a sentence without such a word is true still needs a reader.
- For a new version, read the articles again, then change `version`. The test compares it with the top of `docs/CHANGELOG.md`.

## A place for a character

`helpPresenter` in `help.js` is empty. A function put there gets an empty element above the article, and the article. It must not change the text.

## Tests

`tests/test_help.py` (labels, sources, search, states), `tests/test_readings.py` (kinds, ages, not known, private words planted everywhere) and `.engineering/tests/helpwin.zsh` (the real window, with network connections refused and made-up faults).
