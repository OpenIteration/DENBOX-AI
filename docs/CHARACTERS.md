# Characters: component specification

A character is a selectable companion with a personality, a portrait, moods and settings of its own. The first one is **Denbo**, the DENBOX robot: a small yellow robot who unfolds from a cube. He is original: name, story, drawing, colours and tones were made for this app. No recording, voice, artwork or name of anyone else is used.

Characters are extra. The usual assistant, Assistants with your own instructions, Knowledge, legal cases and voice chat work as before, and new chats start with the usual assistant until the owner chooses otherwise.

**His key is `mascot`** (`rooms.character`, preferences `mascot.*`) and says nothing about his name. Earlier development copies had another key (`OLD_KEYS` in `characters.py`); `store.py` turns it into `mascot` when it opens a history. Three choices also keep the words they are stored with and show new ones (`SHOWN` in `characters.py`): `Lamp and bells` reads Tones, `Voice and bells` reads Voice and tones, `Signal lamp` reads Short signals.

## 1. Parts
| Part | File | Does | Does not |
|---|---|---|---|
| Who he is | `characters.py` | identity, story, 5 ways to communicate, 10 behaviours, 23 moods, settings and their usual values, the text added to a request | read files, use the network, decide permissions |
| Storage | `store.py`: column `rooms.character`, preferences `mascot.*`, actions `new {character}`, `character`, `characterReset`, `memoryClear` | links a chat to a character, refuses values that are not a choice | store anything about the person |
| Answering | `studio.py` (copied to `release.py`): `ask`, `companion`, `aloud`, `onscreen`, `small` | adds his text before the chat's own instructions; reads aloud if chosen; window on top, menu bar | use him in a legal case or together with an Assistant |
| Alive | `alive/` (shared with the Windows app and the website), `alive.js` (what belongs to this app) | the 3D figure on the start page, his gestures, sentences and sounds | use the network, a camera or a microphone; store anything; learn which key was pressed |
| Page | `characters.js`, `studio.html`; `bundle.py` puts `public()` into the page | portrait, status bar, tones, selection, profile, settings | listen, watch, connect |

## 2. Rules that do not bend
- His text starts by saying that it changes only the tone and that every rule above it still applies. Approvals, permissions, private folders and network rules are decided in code that never reads his settings.
- He says he is an AI if asked, his story is fiction, and he never claims that something was done unless it was.
- He shows his own mood, taken from the words of the last message. He is told not to tell people how they feel.
- When a message or one of the six before it suggests danger to life, character and jokes are dropped in every behaviour and the answer points to local emergency help. The app recognises only a list of words in English. For other languages and wordings the instructions always ask the model to do the same. This is not a safety system: a small model can miss it.
- `Automatic` picks a behaviour from English words in the message. Other languages mostly get `Best friend`. The bar above the message box always shows which behaviour was used.
- Everything that makes a sound, stays on top or sits in the menu bar is off until chosen.

## 3. Memory and privacy
He knows the open chat and the notes the owner wrote under Preferences, Memory, unless `Use my saved notes` is off. Nothing is remembered automatically. Notes can be viewed, edited, switched off, deleted, all deleted, and exported with his settings as a JSON file. There is no account and no sync.

## 4. Theme
`DENBOX` (ivory by day, graphite by night) is the look until another theme is chosen; `DENBOX Light` and `DENBOX Dark` hold one of the two. `Lighthouse` (copper and deep teal), `Lighthouse Light`, `Lighthouse Dark`, `High Contrast` and every earlier theme are still there. A theme somebody already chose stays, and so does a chosen accent.

The tokens are CSS variables in `studio.html`: steps (`--space-*`, `--round-*`, `--press`, `--quick`, `--settle`, `--ease`, `--font`) are the same in every theme, roles (`--on-accent`, `--accent-edge`, `--focus`, `--live`, `--ok`, `--wait`, `--problem`, `--wash`, `--lift-*`) may differ. Yellow is for the one main action or a small mark beside the selected item, always with dark text. Cyan is for focus and live information. Reduced motion switches every transition and animation off.

## 5. How he is drawn
`CHAR_ART` in `characters.js` holds three drawings from his model sheet, version 2.1.0 (an upright cyan bar in a dark window with one cut corner, ivory arms and base): open, folded, and a simple one for 36 pixels and less. `CHAR_POSES` has the states of `moving-parts.json` and three more poses inside its ranges. A mood names a pose; words say the state, and a small symbol goes with an error, a finished file, listening and speaking. `How he appears` has four choices. **Full** glides once from pose to pose (a quarter of a second, in the style sheet) and then stands. **Still** sets the pose in one step. **Small** is the simple drawing. **Hidden** leaves his name and state as words; his profile page still shows him. There is no movement of this drawing while the owner types, with Reduce motion or in the mode Battery saver. DENBOX cannot see whether the screen is being shared, so that is a reason to choose Still. No timer runs for the drawing: whether he rests is worked out when something changes or the window comes back to the front. He unfolds from the cube once after the app was opened, the first time he is shown large, and with a button on his profile page; both ways the parts follow the order and times of his joints (`CHAR_FOLD`, from `moving-parts.json`), 0.9 seconds open and 0.52 closed, and he can turn back midway. Not built yet: the nod after a checked result.

### Alive
On the start page, in an empty chat with him and under a question that waits for its first model, he is a 3D figure (WebGL2) in place of the drawing. `How lively he is` has the choices Lively, Calm and Still; `Says something now and then` and `Small sounds when you touch him` are switches of their own. Sounds are off until chosen and belong only to what a person just did.
- **When he stands.** With Reduce motion, in Battery saver, with Still, Small or Hidden, and where WebGL2 is missing, the drawing stands there as before. When macOS takes WebGL2 away, the drawing is there at once and he is tried twice more; after two minutes out of sight he is put away, and made anew when somebody looks again. In his place there is always either the drawing or he himself. While the window is hidden, behind another app or under a dialog, or he is scrolled away, no picture is drawn and no timer runs. At most 30 pictures a second, 15 while he dozes, 12 while a model answers.
- **What he learns.** The place of the pointer inside the window, that there was a click or a scroll, and of a key only its kind: a key, space, delete, return. Of the text only how far along the line it goes. Nothing is stored.
- **What he says.** Fixed sentences in `alive/lines.mjs`: the first after 8 to 12 seconds of quiet, at most four with growing pauses, then he dozes. A click on a sentence may put a question into an empty message box; it is never sent by itself. No sentence guesses about a person or asks somebody to stay. The bubble is part of his picture and is not read out by VoiceOver.
- **How it is built.** `model.mjs` reads the GLB file, `view.mjs` draws it, `mind.mjs` decides and moves, `denbo.mjs` puts them together, `hands.mjs` passes on what happens in the window, `sounds.mjs` plays. The parts of his body have limits (`JOINTS` and `ROOM` in `mind.mjs`), measured on the model, so that no parts cross whatever comes together. `bundle.py` puts everything into the page; his model is data there and is read only when he is shown.
- **Sounds.** `alive/denbo-sounds.m4a`, 20 sounds in up to three versions, computed for him, no recordings. His three fins play D, A and E (D5, A5, E5).
- **What he costs,** measured on an M4 Max in the window of a test copy, in percent of one processor core. With the drawing: page 2.8, graphics process 2.1. Alive and at rest: page 5.5, graphics process 2.8, about 1 percent more of the graphics chip. Behind or hidden: less than 1 in all. The memory of the page grows by about 100 MB in the first three minutes and then stays there (measured in WebKit without a window: 161 MB against 55 MB); two minutes after he was last seen he is taken down. The app is 0.94 MB larger. Starting and typing were not measurably slower.
- **During a download** `firstrun.js` calls `denboDoes('waiting' | 'progress' | 'done', share)`.

**Licence.** His artwork is not under the MIT License; [ARTWORK-LICENSE.md](ARTWORK-LICENSE.md) says what that covers.

## 6. Adding a character, or changing his name
His name is `NAME` in `characters.py`, and nowhere else in the code. In words it also stands in `docs/ARTWORK-LICENSE.md`, `README.md`, `THIRD_PARTY_NOTICES.md` and these documents. `tests/test_name.py` finds a name that was left behind. Denbo is the robot; the app is DENBOX AI. At the first mention, and for screen readers, he is "Denbo, the DENBOX robot". His name is never the name of a product, a download or an address.

Add an entry to `CHARACTERS` in `characters.py` with the same keys as `mascot`. The page draws every character with Denbo's shape in its own seven colours; a different shape needs drawings in `CHAR_ART`. The menu bar and window settings belong to the first character.

## 7. Checks
- `tests/test_characters.py` (part of `check.command`): 1,980 combinations of settings stay within the text limit and keep the safety lines; behaviours, moods, refused values, chats, copies, cases, notes, reset and an older history.
- `tests/test_alive.py` and `tests/test_alive.mjs`: rules for his sentences and for the shared part, pauses, dozing, keys, limits of the joints, the quiet modes, a hidden window, and a Mac without WebGL2.
- `.engineering/tests/alivewin.zsh`: the real window, in front. `scenes`: from the first question to the answer; `order`: hidden, shown, WebGL2 lost and other chats in every order, with a look at each picture; `busy`: a page that hardly gets a turn; `read`: what VoiceOver gets of each page, in its order; `cost`: what he costs.
- `.engineering/tests/charwin.zsh`: the real window with a stand-in for the model: what the model is given, errors, reading aloud, his drawing, standing still, small window, on top, menu bar, no network.
- `.engineering/tests/ui/test_contrast.py`: text contrast of the new themes.

Not covered: how well a given model keeps to his character. That depends on the model and was not tested with a real one here. Some voices of macOS ignore the volume.
