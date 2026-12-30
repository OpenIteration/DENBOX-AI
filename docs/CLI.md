# DENBOX AI in a terminal

The command is inside the app: `"/Applications/DENBOX AI.app/Contents/Resources/bin/denbox"`. To call it `denbox`, link it into a folder of your `PATH`:

```
ln -s "/Applications/DENBOX AI.app/Contents/Resources/bin/denbox" ~/.local/bin/denbox
```

Open the app once before. The app does not have to stay open.

| Command | What it does |
|---|---|
| `denbox doctor` | Looks whether everything for an answer is there. Changes nothing |
| `denbox list`, `show MODEL` | The models on this Mac, what they need, and their fingerprint |
| `denbox run MODEL "question"` | One answer. `--file notes.txt` adds a text file; text from a pipe is added too. `--picture photo.jpg` for a model that sees, `--schema form.json` for an answer as JSON of that form |
| `denbox run MODEL` | A conversation. It is not kept. `/help` lists its commands |
| `denbox search WORDS` | Models on Hugging Face, with whether they fit. `--gguf` for GGUF. Your words go to huggingface.co |
| `denbox pull publisher/name` | Shows size, licence, revision and memory, asks, downloads, checks every file and tests the model. `publisher/name:FILE` for one GGUF file. Control-C pauses, the same command goes on. `--yes` does not ask, `--no-test` only downloads |
| `denbox test MODEL`, `rm MODEL` | Lets it answer a few short questions; deletes it after a yes. The model chosen in the app and one that a personal version stands on are not deleted here |
| `denbox serve`, `server start`, `stop`, `restart`, `status` | The local API (docs/LOCAL_API.md). `restart` keeps its port and settings |
| `denbox launch claude` | Starts Claude Code with a model of this Mac (below) |
| `denbox create NAME --from MODEL`, `cp` | A model with your instructions and settings under a name of its own (below) |
| `denbox tokenize MODEL "text"` | The numbers of a text as that model reads it; `--back` turns numbers into their text |
| `denbox embed "text"` | 512 numbers for each text, one line each; a pipe gives one text on each line (docs/LOCAL_API.md) |
| `denbox flight on`, `off`, `status` | Keeps all of DENBOX AI off the internet ([FLIGHT.md](FLIGHT.md)). `--other-programs yes` still allows Ollama, LM Studio and Claude Code. `stop GROUP` and `allow GROUP` switch a single way online, such as `web` or `cloud` |
| `denbox ps`, `unload` | The model that the local API holds in memory, and putting it out |
| `denbox completion zsh` | What a shell needs to complete the commands; also `bash` and `fish`. It is printed, not installed |
| `denbox keys new NAME`, `list`, `revoke ID` | Keys for programs that use it |
| `denbox runs`, `runs show ID` | Which model answered when, and how it ended. Never what was said |

`MODEL` is a name from the list, or `denbox` for the model chosen in the app. Useful for `run`: `--system TEXT`, `--max-tokens N`, `--temperature 0…2`, `--top-p`, `--seed`, `--stop TEXT`, `--verbose`.

The result goes to stdout and everything else to stderr. `--json` gives JSON; for `run` it is one object on a line for each piece, and one with `"state": "done"` at the end.
Control-C stops an answer. An answer is shown as text: it cannot send commands to the terminal, and nothing in it is ever run.

| Exit code | Meaning |
|---|---|
| 0 | Done |
| 1 | It did not work |
| 2 | The command is not written right |
| 3 | Refused; the text says why |
| 4 | No such model, run or key |
| 130 | Stopped with Control-C |

Without a terminal to ask in, `pull` and `rm` do nothing unless `--yes` is there. Models that need approval on Hugging Face are downloaded in the app, because only the app uses your token.
Choosing the model of the app is done in the app: Preferences, Models.

## Presets

```
denbox create tutor --from MODEL --system "Explain it to a beginner." --temperature 0.4
denbox run tutor "What is a loop?"
```

A preset is a model with instructions and settings under a name of its own. The command line, the local API and `denbox launch` take it like a model, and `/v1/models` and `/api/tags` list it. What a request says itself comes first:
its own instructions replace those of the preset. `--max-tokens` of a preset is a most: with a short conversation, answers end at half of that.

- `--modelfile FILE` takes `FROM`, `SYSTEM` and `PARAMETER` (`temperature`, `top_p`, `seed`, `num_predict`, `stop`) from a Modelfile of Ollama. `FROM` has to name a model that is here. Anything else in the file, such as `TEMPLATE` or `ADAPTER`,
  is refused by name.
- `denbox cp MODEL NAME` gives a model a second name, or copies a preset. No files of a model are copied. `denbox rm NAME` deletes a preset after a yes, and its model stays.
- A model always comes before a preset of the same name. Presets are in `presets.json` in the data folder, for this account only. In the app they are in Preferences, Local API. A key for answers can use a preset and read its instructions (`/api/show`), never make or change one: write no secrets into them.

## Claude Code with a model of this Mac

```
denbox launch claude --model MODEL -- -p "What does this project do?"
```

Claude Code has to be installed already; DENBOX AI does not install it. It gets the address of the local API, a key and the model **in its environment, for this one run**: none of its settings is changed, so there is nothing to undo.
`--show` prints what it would be given, and starts nothing. What follows `--` goes to Claude Code itself.

- If the local API is off, it is started for the run and ends by itself with it, or with the last one if there are several, also when the Terminal is closed. One that you started stays on.
- The key is made for this one run. It counts only while `denbox launch` runs, however that ends.
- Your sign-ins for Anthropic are not passed on, what it asks of this Mac does not go to a proxy that you have set (`NO_PROXY`), and every name Claude Code knows for a model means the one you chose. It runs with `--bare`: without your hooks, plugins and `CLAUDE.md`, because a small model cannot follow long instructions.
- The model needs to have passed the tool test (`denbox show MODEL` names `tools`).
- What Claude Code reads, changes and runs follows **its** rules and questions. DENBOX AI only gives the answers and does not see or limit it.

Tried with Claude Code 2.1.358 and Qwen3-VL 4B, without the internet: it read a file, and changed a line in another one. A model of this size makes many more mistakes than those Claude Code is made for. The conversation in a window was not tried,
only `-p`. Codex and OpenCode are not supported here yet.
