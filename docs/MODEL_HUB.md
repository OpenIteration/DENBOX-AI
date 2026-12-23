# Model hub

How DENBOX AI finds, downloads, checks and runs AI models. Code: `models.py` (catalog, downloads, registry),
`modelcheck.py` (runs inside the bundled runtime), `cloud.py` (opt-in cloud), `hub.js` (Preferences → Models and
the first-run screen), and `modelhub()`/`smoke()` in `release.py`.

## Where things live (data folder, `~/Library/Application Support/DENBOX AI`)

| Path | What |
|---|---|
| `models/<owner>__<name>@<commit12>/` | One installed model, pinned to a commit |
| `models/.partial/<same>/` | A download in progress or paused; promoted with one atomic rename when verified |
| `models/registry.json` | State of every model (written atomically under a lock) |
| `models/.lock` | One download at a time across processes (`flock`) |
| `active-model.json` | The model answers come from: `{key, runtime, path, kind, repo, commit}` |
| Keychain, service "DENBOX AI connection", account `huggingface` | The customer's own Hugging Face token, if given |

## Model states

`DISCOVERED` (search result) → `COMPATIBILITY CHECK` (details page: files, licence, gating, remote code, memory) →
`CONSENT` (the customer presses Download after seeing size, memory, licence) → `DOWNLOADING` → `VERIFYING` →
`INSTALLED` → `LOADING` → `SMOKE TEST` → `READY`. Side states: `PAUSED`, `CANCELED`, `FAILED` (with the reason),
`GATED` (needs approval on huggingface.co), `UNSUPPORTED` (shown with reasons; the Download button is not offered).
Only a `READY` model can be chosen. A model that fails its test answer stays `FAILED` and can be checked again or deleted.

## Runtimes

| `runtime` | Used for | Interpreter |
|---|---|---|
| `bundled` | Every downloaded or imported model | The app's own Python 3.12 + MLX (`Contents/Resources/runtime`) |
| `omlx` | The owner's Qwen4-35B-A3B oQ4e MTP checkpoint, only where oMLX is already installed | oMLX's Python 3.11 |
| `cloud` | Hugging Face Inference Providers, only after the customer turns it on | No local model; text only |

`q4run` picks the interpreter from `active-model.json`. With no choice made, an existing installation keeps using
the owner's checkpoint (`local:` entry), so the owner's setup is unchanged.

## Does a model fit?

`fit()` in `models.py` gives a range and says for every part where it comes from:

| Part | From | Kind |
|---|---|---|
| Weights | Size of the files | exact size on disk |
| Weights and first answer | The test answer on this Mac, once there was one | measured, with a very short conversation |
| Conversation | 2 × layers × key-value heads × head width × tokens × bytes, from the model's `config.json`; layers with a sliding window count only the window if the runtime uses it | estimate |
| One picture | Patch size, width and heads of the picture part, for 1024 × 1024 points | estimate |
| Working space | 0.2 GB (measured for two small models) up to 8% of the weights and 1 GB | estimate |

What the config does not say makes the range wider (heads, precision, windows) or the answer "not known"; no figure is made up. The range is
compared with the limit for GPU memory if PerfLimiter is connected (docs/PERFLIMITER.md), but at least 4 GB or 10% of the memory stays with
macOS and the other apps; otherwise with 80% of the memory. **Fits** means the upper end fits too, **May not fit** only the lower end, **Does
not fit** not even that. All sizes on the page are in units of 1,073,741,824 bytes, like "a Mac with 48 GB". A lowered limit never blocks a
download, because it can be raised again. A raised one also lets larger models through.

"Plan for conversations of" changes the estimates only. DENBOX itself accepts up to 32,768 tokens for a message with its conversation.

Not covered: several answers at once, pictures from long videos (up to 1536 points), and the part of the owner's oMLX model that stays on
disk (its lower end is therefore 0).

## Recommended models

Chosen by installed memory (`sysctl hw.memsize`), all from `mlx-community`, safetensors only, no repository code,
pinned to the commit the app resolves at download time:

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
