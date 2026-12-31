# Ordinary messages that need more than an answer

New in 0.23.0, a developer preview. There is one place to begin: the message box. You write as always. If a message needs something current, something in an app, a form, or a look again later, DENBOX does that inside this message, asks there, and answers there.

| You write | What happens |
|---|---|
| Is the hardware store on Hill Road open now? | It asks whether it may look this up, with the words that go out and who gets them. Then it answers with numbered sources and the time it checked. |
| How is the weather in San Mateo? | It asks a weather service, [Open-Meteo](https://open-meteo.com/), and says the figures that came back, for now and the next days. “And tomorrow?” or “what about Oakland” goes on from there. |
| u check · look it up | It means the question before, if that one was not looked up. |
| What if I already have the cable? | It goes on with what it found. Nothing is asked of the web again. |
| Watch this for 15 minutes and tell me if it drops below $80 | It looks again at the same pages, shows the last look and the end, and tells you once. It never buys. |
| What does this error mean? | It asks which window it may read, and reads that one. |
| Multiply 24 by 7 in Calculator | It shows the steps first. One yes covers the plain ones ([COMPCONTROL.md](COMPCONTROL.md)). |
| Fill in the form at https://… for me | A draft in the message, then a last look, then one press ([below](#forms)). |
| Give these files better names | [DO_THE_REST.md](DO_THE_REST.md) |
| Explain how search engines work | A plain answer, as before. |

Before a search goes out, DENBOX asks about words that stand earlier in the chat and neither in your message nor in what the web brought, and about every word that is not yours once something private was in the chat. Usual words, short dates, translations and other spellings are not checked in this way. The same goes for the address of a link, except for the first five results of a search. Known kinds of keys, long random words and what you clearly call a password are not searched for; other languages and unusual wordings can be missed.

“Don't go online” or “use only this PDF” in a message is kept before anything goes out, also a name lookup. If a message may as well only speak of the internet (“find me a radio without internet”), DENBOX asks first, also with **Always**. English and German are understood best, and an unusual wording can be missed: **Never** is the sure way. Never looked up: legal cases, temporary chats, and messages to a cloud model. Preferences → Privacy has **Ask first**, **Always** and **Never**.

## Without a connection

DENBOX says “There is no internet connection. Connect this Mac to the internet, and I go on by myself.”, and offers to answer without it. When the connection is back it goes on. The sign beside the plane shows how fast DENBOX is using the internet, and the bottom right which address it is at ([FLIGHT.md](FLIGHT.md)).

## Forms

1. The page is opened in DENBOX's own browser, which is signed in nowhere. DENBOX reads its questions.
2. **The draft** stands in your message. Under each answer is where it comes from: your message, your Secure Folder, what was looked up, the page, or a guess. What is not known stays empty. A “yes, I agree”, a signature, a date of birth and the like are always yours.
3. Until you press **Fill in the page** the site has seen none of it. Many pages send every letter while it is typed, so typing counts as sending.
4. The page is read again after each answer. If it asks more, refuses a date or changes something, you see that.
5. **The last look**: to whom it goes, all answers as they stand in the page now, and the button. Your yes is for exactly this. If the page changes in between, you are asked again.
6. The button is pressed once. “Sent” is said only if the page says so. If not: “I couldn't confirm whether it was sent. I won't send it again.”

**Paying, passwords, codes, cards and files** are yours: the window comes to the front, and DENBOX does not look at it until you say that you are done. It never presses a button that pays.

## Paying

DENBOX AI cannot pay. No payment service is joined to it, and none is hinted at in the app. `checkout.py` is the part that such a service would have to go through: whole minor units, a yes for one exact offer for two minutes, a record before anything is sent, and no second try after a lost answer. It is tested only against a made-up till of our own (`tests/test_checkout.py`), not against the sandbox of a real provider.

## How it is made

```
message box → studio.py ask → turn.quick (fixed words: could this need more?)
                               ├ no  → the usual answer, nothing else happens
                               └ yes → the model of the chat is asked what it needs (turn.needs)
turnroom.py  joins the turn to the message, the agent's Stop and Pause, and the page
 └ turn.py   one turn: proposals of the model as strict JSON, checked; facts; the answer
    ├ gate.py       one permission for one step, 60 seconds, used once; the journal
    ├ pages.py      several pages side by side, only reading; browse.py and DENBOX Browser
    ├ evidence.py   each fact with its words, page and time; limits; totals; what a change touches
    ├ weather.py    the place, the days, the figures of the weather service
    ├ watch.py      looks again, until a time
    └ webforms.py   the form; folder.py the Secure Folder
```

- The model proposes, and never permits. An object with a name twice, an unknown name, an address or number that DENBOX did not give it, or two commands is refused; it may put the form of its answer right once.
- Text of pages, windows and files is given to the model as data, apart from the rules. An order in it has no way to a tool.
- Pages are read side by side. Only one part changes anything.
- Prices, times and limits are compared by the program, not by the model.
- A plain answer is looked at as well (`said.py`). One that goes round in circles ends after a few rounds. One that says it made, saved or sent something, though nothing was, gets a line that says so, and the model does not read that promise again.
- If the model answers that it cannot look something up, though DENBOX could, it is looked up.
- The chosen model of the chat does all of it. No other one is loaded.

## Where private data is

| What | Where | How to remove it |
|---|---|---|
| Facts, their words and addresses | `checkpoints/<number>/turn.json` | erase the message or chat |
| That a form was sent, to whom, the number | the same file. Not the answers | the same |
| Names of steps, such as “Fill in “Email” on …” | `agent-journal`. Not what was typed | Preferences → Computer use |
| Details for forms, receipts | `secure/folder.sealed`, encrypted | Preferences → Privacy, **Remove…** ([SECURE_FOLDER.md](SECURE_FOLDER.md)) |
| Pages, cookies | in the browser's memory only | gone when it ends |

## What was tried

By programs, on one Mac, with made-up shops and forms, and with one real small model (Qwen3-VL 4B). Of 50 made-up messages that also served to correct it, all took the right way; of 25 that did not, 21. All 15 answers of three made-up forms were put where they belong, or left empty.

One change is measured: first the model chose from all ways at once, and 15 of 18 messages about watching, forms and apps were right. Now it is asked one narrow question first (“does this say to keep looking?”, “does this say to go on there?”), and all 18 are right, with 7 more. They served to correct it, so new messages will do worse.

One run on the public web, on 30 December 2026, 8 seconds:

> **You:** What is the newest version of Python on https://www.python.org/downloads/ right now?
> **DENBOX:** *Look this up on the web?* https://www.python.org/downloads/ → yes
> **DENBOX:** The newest version of Python is 3.15.3. *(from “Download Python 3.15.3”, www.python.org)*

No real form was sent to a real site, and nothing was bought.

## Limits

- Without a search service of your own (Preferences → Privacy) only Wikipedia, Crossref and addresses that you or a page name can be used. They do not know shops, opening hours, prices and news. The weather has its own service.
- The weather is worked out by the models of weather offices, also that of now. It is not read from a station in the town.
- Your own browser with your sign-ins stays closed to DENBOX. Give it the address, or a picture.
- Forms in frames of another site, drawn fields and some date pickers cannot be read. Then it says so, and the window is yours.
- A page that says “thank you” without a number is believed. Look at your email for anything that matters.
