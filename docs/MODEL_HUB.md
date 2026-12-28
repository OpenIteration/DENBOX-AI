# Model hub

How DENBOX AI finds, downloads, checks and runs AI models. Code: `models.py` (catalog, downloads, registry),
`modelcheck.py` and `probes.py` (tests, inside the bundled runtime), `cloud.py` (opt-in cloud), `hub.js` (Preferences → Models),
`firstrun.py` and `firstrun.js` (the first start, docs/ONBOARDING.md), and `modelhub()`/`smoke()` in `release.py`.

## Where things live (data folder, `~/Library/Application Support/DENBOX AI`)

| Path | What |
|---|---|
| `models/<owner>__<name>@<commit12>/` | One installed model, pinned to a commit; a GGUF variant is `<owner>__<name>--<variant>@<commit12>/` |
| `models/.partial/<same>/` | A download in progress or paused; promoted with one atomic rename when verified |
| `models/registry.json` | State of every model (written atomically under a lock) |
| `models/registry-copy.json` | The same rows once more, used when `registry.json` is damaged. The damaged file is kept as `registry-damaged.json` |
| `models/catalog.json` | The last pages of the catalogue, for use without a connection |
| `models/.lock` | One download at a time across processes (`flock`) |
| `active-model.json` | The model answers come from: `{key, runtime, path, kind, repo, commit}`, more for a GGUF model, a connected program or the cloud (docs/RUNTIMES.md) |
| Keychain, service "DENBOX AI connection", account `huggingface` | The customer's own Hugging Face token, if given |

## The catalogue

Preferences, Models, "Browse Hugging Face". Nothing is asked before the owner presses "Open the catalogue"; then the recommended models are
checked and the first page is loaded. The first screen asks nobody by itself; a message sent without a model starts the download it announces (docs/ONBOARDING.md).

- **Requests.** `GET https://huggingface.co/api/models` with the words typed (80 characters at most), `filter=mlx` or `filter=gguf`, order, kind and
  page. "MLX and GGUF" makes one request for each. Opening a model reads its details, `config.json` and model card. No access token is sent with
  any of these, so they are not tied to an account; only a download uses it. No cookie; the User-Agent is `DENBOX-AI/1.0 (model hub)`.
- **Filters.** Use, format and order are part of the request. Licence, publisher, size, access, "Fits this Mac" and "Tested on this Mac" look at the
  pages loaded so far.
- **What is said to be known.** *Tested* only for exactly the revision and engine that were tested here (docs/MODEL_COMPATIBILITY.md). *Too large* if
  the published weights alone are over the limit, *should fit* if the estimate with a short conversation (4,096 tokens) is under it. *Cannot run here* for
  models that need approval, program code, or a GGUF architecture the engine does not have. Everything else is called not known, and for GGUF
  always the size, because one repository holds many.
- **Saved copy.** The last 40 pages are in `models/catalog.json` on this Mac, each with its date. Without a connection the page searched before is
  shown again with that date; new words are looked up in all saved pages. What is known about a model is worked out anew each time.
- **Details of a model.** Before any download: repository, publisher and origin (as the repository says; nobody checked them), exact revision,
  licence ("not stated by the publisher" if there is none), context, access, and the free disk space needed. A model that is here already has no
  download button: it is used, tested or deleted in Preferences, Models.
- **Variants.** A GGUF repository holds the same model in several strengths of compression (`models.variants()`). Each is one entry with its own
  download size, disk space and memory estimate; a split model is one entry. *Can run here* needs a public repository, all parts, a size and a
  SHA-256 for every file, an architecture the engine has, and enough memory. Otherwise the reason stands beside that variant: access approval,
  missing parts, unsupported kind, too large; or *unverified* if size, checksum or kind is not published. The engine for GGUF reserves the memory
  of a conversation when the model starts, at least 4,096 tokens. How much a token takes stands only in the file itself, so before the download
  it is an estimate (`models.brief()`): 256 KiB, more for kinds that are known to take more. *Should fit* leaves room for that; a variant that
  only fits without it *may not fit*. After the download the numbers of the file count.
- **Picture part.** It is offered with a variant only where the repository holds one model and one picture part, of a kind the app can pair. In every
  other case the variant is text only and says why. The doctor still checks the two files against each other once they are here.
- **Download.** Each variant that can run here has its own button. Only its files are fetched, for exactly the revision shown
  (docs/DOWNLOAD_INTEGRITY.md). It is then tested like any other model.

## Model states

`DISCOVERED` (search result) → `COMPATIBILITY CHECK` (details page: files, licence, gating, remote code, memory) →
`CONSENT` (the customer presses Download after seeing size, memory, licence) → `DOWNLOADING` → `VERIFYING` →
`INSTALLED` → `LOADING` → `SMOKE TEST` → `READY`. Side states: `PAUSED`, `CANCELED`, `FAILED` (with the reason),
`GATED` (needs approval on huggingface.co), `UNSUPPORTED` (shown with reasons; the Download button is not offered).
Only a `READY` model can be chosen. A model that fails its text test stays `FAILED` and can be checked again or deleted; failing the
test of pictures, data or tools takes away that ability only (docs/MODEL_COMPATIBILITY.md).

## Runtimes

| `runtime` | Used for | Interpreter |
|---|---|---|
| `bundled` | Every downloaded or imported MLX model | The app's own Python 3.12 + MLX (`Contents/Resources/runtime`) |
| `llama` | Every downloaded or imported GGUF model | The packaged `llama-server`, in a sandbox without internet |
| `omlx` | The owner's Qwen4-35B-A3B oQ4e MTP checkpoint, only where oMLX is already installed | oMLX's Python 3.11 |
| `ollama`, `lmstudio` | A model of Ollama or LM Studio, only after the owner connected the program | None of ours: that program loads the model |
| `cloud` | Hugging Face Inference Providers, only after the customer turns it on | No local model; text only |

`q4run` picks the interpreter from `active-model.json`. With no choice made, an existing installation keeps using
the owner's checkpoint (`local:` entry), so the owner's setup is unchanged.

## Which model answers

`routing.py` decides, once for every way to ask. The first of these that is set counts:

1. the model for one message ("Only this message", "Answer again with"), kept with that message: Regenerate, Edit, Try again, Continue
   and a branch that copies it ask the same model; the next message does not
2. the choice for the project (or legal case; for coding in the Code workspace, the open folder) and the kind of task
3. the choice for everywhere and the kind of task
4. the model chosen for everything (`active-model.json`)

| Kind of task | What counts |
|---|---|
| Chats | everything else, also scheduled tasks and voice chat |
| Messages with documents | files with the message (or with the one that is retried), an assistant with documents, Knowledge switched on, a legal case |
| Coding and agent tasks | the Code workspace, tasks in Mac apps and on the web; in a project after a passed tool test; in apps and on the web after a passed controls test |

- **Only models that DENBOX AI runs itself can be chosen in 1 to 3.** A cloud model, Ollama or LM Studio can only be the model for everything,
  and the rules of `outgoing.py` then hold for every way to ask: a question before each answer, and never for a chat that stays on this Mac.
- **No replacement.** A chosen model that is gone, not ready or too large for the memory it may use now is not swapped for another one.
  The message goes back into the message box and the page offers the other models, trying it anyway (if it is only the size) and
  the page with the choices. Nobody can be asked in a scheduled task: its chat then says that it was not done, and why. There the size is not a reason to stop.
- **What is shown is what answers.** The page sends along the model that was on screen. If the decision is another one by then, nothing is asked.
- The choices are in `history.db` (table `routes`, and `turns.pick` for one message), so they are part of a backup. On another Mac without
  the model they are shown as not able to answer. A choice for a folder holds the path of that folder.

## Does a model fit?

`fit()` in `models.py` gives a range and says for every part where it comes from:

| Part | From | Kind |
|---|---|---|
| Weights | Size of the files | exact size on disk |
| Weights and first answer | The tests on this Mac with exactly this model and engine version, once they passed | measured, with a very short conversation |
| Conversation | 2 × layers × key-value heads × head width × tokens × bytes, from the model's `config.json`; layers with a sliding window count only the window if the runtime uses it | estimate |
| One picture | Patch size, width and heads of the picture part, for 1024 × 1024 points | estimate |
| Working space | from 0.2 GB up to 8% of the weights and 1.75 GB (GGUF: 15% and 1.5 GB); measured for four shapes and up to 32,768 tokens, with a reserve (docs/BENCHMARKS.md) | estimate |

What the config does not say makes the range wider (heads, precision, windows) or the answer "not known"; no figure is made up. The range is
compared with the limit for GPU memory if PerfLimiter is connected (docs/PERFLIMITER.md), but at least 4 GB or 10% of the memory stays with
macOS and the other apps; otherwise with 80% of the memory. **Fits** means the upper end fits too, **May not fit** only the lower end, **Does
not fit** not even that. All sizes on the page are in units of 1,073,741,824 bytes, like "a Mac with 48 GB". A lowered limit never blocks a
download, because it can be raised again. A raised one also lets larger models through, in the catalogue, in the model doctor and when a folder is added.
Weight files that the runtime does not load, like a second copy in `consolidated.safetensors`, are neither downloaded nor counted (`trim()`).

"Plan for conversations of" changes the estimates only. To limit conversations for real, use the memory button at the message box (`budget.py`):
the chosen length covers conversation and answer. A GGUF engine then reserves no more than that; for an MLX model the oldest messages are
left out and the answer ends in time; the parts of a long video keep to it too. The button, each step and the check before loading ask the same
`need(entry, tokens, pictures)` in `backends.py` and write the same figure, attached pictures included (`tests/test_onefigure.py`). DENBOX itself accepts up to 32,768 tokens for a message with its conversation.

Not covered: several answers at once, pictures from long videos (up to 1536 points), and the part of the owner's oMLX model that stays on
disk (its lower end is therefore 0).

### The check before a model is loaded

`need()` in `models.py` is the upper end of the same `fit()`, and `admit()` in `resources.py` compares it with this Mac. Everything that loads a
model asks there first: answers and scheduled tasks (`coordinator.py`), tests (`studio.py`), agent, voice, legal cases and the description of a
picture. There is no setting to switch it off.

- **Length.** An answer counts what the model reads (a careful count without the model: three bytes a token, digits and signs one each) and the
  room for thinking and writing (4,096, 8,192 or 16,384 tokens). Agent and legal cases count 32,768. Voice counts 32,768 or, if that is not free,
  16,384, and then refuses longer chats. A test counts 4,096. So the check can ask for more than the page shows for a shorter conversation. With a length chosen at the memory button it never asks for more than
  the button says: that length limits the count (`HARBOR_CONTEXT`). For a short chat an MLX model may be asked less, because it takes memory as the chat grows.
- **Measured** memory replaces the size of the files only if a test on this Mac passed with exactly this revision, engine version and
  settings (`tested.peak()`); the page follows the same rule.
- **GGUF** reserves its whole context. If that is not free, the context is only as long as this answer can use, and for the tests after a download 8,192 tokens, in which each of them fits.
- **A long chat** is no reason to refuse an answer. If there is no memory for all of it, less of it is given to the model (`HARBOR_HELD` in `coordinator.py`), but always the whole new message
  and room for its answer. A line below the answer says so. A length the owner chose is not changed.
- **Refused** when macOS reports memory pressure, when less than this is free (free, inactive and speculative pages) after 15 seconds, when it is
  more than 80% of the memory and would leave less than 4 GB or 10% to macOS, and with less than 5 GB of disk space.
- **One figure.** The page, the first start, the choice of a model for a project or task, the check before a download (`estimate()`) and this check use the same `fit()`; only length and pictures differ. The check counts the model that will answer, also when it was chosen for a project, a task or one message.
- **MLX** may hold back at most 128 MB of memory it no longer uses (`mlxengine.KEEP`). The estimate counts on that. `mlxengine.load()` sets it and is the only place that loads a language model: chat, pictures, voice, agent, legal cases, model tests and the comparison of two models. Whisper, FLUX and LTX are programs of their own without this limit.
- **Unknown** (size, or a config that does not describe the model) counts as at least 25 GB. The owner's own oMLX model keeps its fixed 25 GB.

## Recommended models

Chosen by installed memory (`sysctl hw.memsize`), all from `mlx-community`, safetensors only, no repository code,
pinned to the commit the app resolves at download time:

The first screen puts them in another order for each purpose (docs/ONBOARDING.md). Its sizes and memory figures are in `firstrun.py`.

| Tier | Repo | Download | Shown when |
|---|---|---|---|
| compact | Qwen3-VL-4B-Instruct-4bit (text and pictures) | 3.1 GB | 16 GB or more |
| balanced | Qwen3-8B-4bit (text) | 4.6 GB | 24 GB or more |
| small | Qwen3-1.7B-4bit (text) | 1.0 GB | 8 GB |

Measured on this Mac only (see BENCHMARKS.md). Other Macs are not measured.

## Cloud

Off by default. The customer must (1) tick the consent box, which explains what goes to the chosen provider and
that it may cost money on their Hugging Face account, (2) paste their own token, which is checked with `whoami-v2` and kept in
the Keychain, and (3) pick a model. There is never an automatic switch between local and cloud: if the chosen one is
unavailable the app says so. Attachments that are pictures are not sent (text only), voice is local-only.

Every cloud answer is asked about first (`outgoing.py`, `outgoing.js`; the same for Ollama or LM Studio on another computer): the page shows the message, the text read from files,
the earlier messages, instructions, notes and skill as they will be sent, and the model and provider. What looks like a key,
token or password is named and needs its own tick; this finds known shapes, not every secret. The yes counts once, for exactly
that text: the worker computes the same fingerprint again and `cloud.py` sends nothing if it differs. Sound and video are first
turned into text on this Mac; Regenerate then shows that text. A chat that holds a legal case, answers from Knowledge, an agent
report or spoken words is marked in the history (`rooms.local`) and stays on this Mac for good, also as a copy, a branch, in
another project or after export and import. Files that belong to a case, to Knowledge or to such a chat are recognized by
their contents. Ollama and LM Studio get nothing of such chats and files either. A scheduled task cannot ask, so it sends nothing. Tests: `tests/test_cloud.py`, `tests/test_outgoing.js`.
No developer token is shipped. Not verified end to end: no customer token was available (RELEASE_BLOCKERS.md).
