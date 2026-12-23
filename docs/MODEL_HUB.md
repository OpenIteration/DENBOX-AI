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

Off by default. The customer must (1) tick the consent box, which explains that messages go to the chosen provider and
may cost money on their Hugging Face account, (2) paste their own token, which is checked with `whoami-v2` and kept in
the Keychain, and (3) pick a model. There is never an automatic switch between local and cloud: if the chosen one is
unavailable the app says so. Files are not sent, voice is local-only, and of the earlier messages only those that a cloud model was asked itself
(`Store.outside`, marked `cloud` in `turns.stats` by `finish`). Saved notes and instructions are sent.
No developer token is shipped. Not verified end to end: no customer token was available (RELEASE_BLOCKERS.md).
