# Characters: component specification

A character is a selectable companion with a personality, a portrait, moods and settings of its own. The first one is **Tolly**, a small lantern robot who used to keep a lighthouse. He is original: name, story, drawing, colours and bell tones were made for this app. No recording, voice, artwork or name of anyone else is used.

Characters are extra. The usual assistant, Assistants with your own instructions, Knowledge, legal cases and voice chat work as before, and new chats start with the usual assistant until the owner chooses otherwise.

## 1. Parts
| Part | File | Does | Does not |
|---|---|---|---|
| Who he is | `characters.py` | identity, story, 5 ways to communicate, 10 behaviours, 23 moods, settings and their usual values, the text added to a request | read files, use the network, decide permissions |
| Storage | `store.py`: column `rooms.character`, preferences `tolly.*`, actions `new {character}`, `character`, `characterReset`, `memoryClear` | links a chat to a character, refuses values that are not a choice | store anything about the person |
| Answering | `studio.py` (copied to `release.py`): `ask`, `companion`, `aloud`, `onscreen`, `small` | adds his text before the chat's own instructions; reads aloud if chosen; window on top, menu bar | use him in a legal case or together with an Assistant |
| Page | `characters.js`, `studio.html`; `bundle.py` puts `public()` into the page | portrait, status bar, bells, selection, profile, settings | listen, watch, connect |

## 2. Rules that do not bend
- His text starts by saying that it changes only the tone and that every rule above it still applies. Approvals, permissions, private folders and network rules are decided in code that never reads his settings.
- He says he is an AI if asked, his story is fiction, and he never claims that something was done unless it was.
- He shows his own mood, taken from the words of the last message. He is told not to tell people how they feel.
- When a message suggests danger to life, character and jokes are dropped in every behaviour and the answer points to local emergency help. This is a list of words in English, not a safety system: it misses other languages and other wordings.
- `Automatic` picks a behaviour from English words in the message. Other languages mostly get `Best friend`. The bar above the message box always shows which behaviour was used.
- Everything that makes a sound, stays on top or sits in the menu bar is off until chosen.

## 3. Memory and privacy
He knows the open chat and the notes the owner wrote under Preferences, Memory, unless `Use my saved notes` is off. Nothing is remembered automatically. Notes can be viewed, edited, switched off, deleted, all deleted, and exported with his settings as a JSON file. There is no account and no sync.

## 4. Theme
`Lighthouse` (copper and deep teal, light or dark with the system) is the look until another theme is chosen; `Lighthouse Light`, `Lighthouse Dark` and `High Contrast` are new, and every earlier theme is still there. A theme somebody already chose stays.

## 5. Adding a character
Add an entry to `CHARACTERS` in `characters.py` with the same keys as `tolly`. The page draws every character with the lantern shape in its own colours; a different shape needs a drawing in `charFace`. The menu bar and window settings belong to the first character.

## 6. Checks
- `tests/test_characters.py` (part of `check.command`): 1,980 combinations of settings stay within the text limit and keep the safety lines; behaviours, moods, refused values, chats, copies, cases, notes, reset and an older history.
- `.engineering/tests/charwin.zsh`: the real window with a stand-in for the model: what the model is given, errors, reading aloud, small window, on top, menu bar, no network.
- `.engineering/tests/ui/test_contrast.py`: text contrast of the new themes.

Not covered: how well a given model keeps to his character. That depends on the model and was not tested with a real one here. Some voices of macOS ignore the volume.
