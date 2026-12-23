# Agent records, version 1

One task of the agent as a list of records, the same on every system: `request`, `question`, `answer`, `result`, `failure`.
`schema.json` holds the fields, `check.py` the rules between records, `examples.json` good trails and trails that must be refused, each
with the code of the reason. Neither app writes these records yet. This is the target for both.

The important rules:

- A request ends exactly once, in a result or a failure.
- `done` needs something the app saw: the file's hash, exit code 0, the value in the control, the page, or a reply. A screen that merely
  looks different is not enough. What the model says never counts.
- Only the owner answers. The digest ties the yes to one exact step, so a changed command, text or target needs a new question.
- After an effect that may have happened, nothing is tried again before somebody has looked.
- Records hold no typed text, no file contents and no secrets, only lengths, digests and short sentences. An app cleans the sentences
  (`redact.py` on the Mac) before it writes them. The check is a net for what was missed.

## The Mac app today

Read in `agent.py`, `control.py`, `browse.py` and `gate.py`. "Gate" is the path of browser and app steps, "project" that of files, commands and connected tools.

| Record | On the Mac today | Difference |
|---|---|---|
| `request` | Project: an entry in `agent_runs.steps` (`n`, `name`, `target`, `said`). Gate: the line `intent` in the journal (`key`, `op`, `title`, `where`, `risk`, `engine`) | Two shapes. Only gate steps have a journal that is on disk before the step. The step keeps up to 500 characters of the command and the model's own words |
| `request.id` | Gate `key`, task-number. Project: `n` | The two count separately, so `7-2` of the journal need not be step 2 |
| `request.risk` | Gate: `ordinary`, `type`, `open`, `grave`. Project: none | `ordinary`, `type` and `open` become `change`, scrolling becomes `read` |
| `request.permission` | Follows from the code: reading never asks, Agent mode writes files unasked after saving the original, everything else asks | Not recorded |
| `request.expects` | Missing | Nothing says before the step what should be there afterwards |
| `request.sends` | Gate steps store only "12 characters". The steps of a project also keep the change (up to 20,000 characters) and what a connected tool was sent (up to 4,000) | Those texts stay in the app's own task list and do not go into a record |
| `question` | `run.waiting` (`ask`, `step`, `kind` edit, command, tool or step, and what is shown) | In memory only, gone after the answer. The number `ask` counts questions, a step can have two |
| `answer` | `(ok, always, note)`; an answer to an older question is ignored | In memory only. A no is in the journal for gate steps and in the step for the others; a yes, its time and "for the rest of the task" are recorded nowhere |
| `digest` | The gate compares the values themselves and gives a permission 60 seconds and one use. A command is compared as text. An edit is made from the text that was shown, and the file's hash is checked before writing | No digest, so the record cannot prove what was allowed |
| `result.state` | Gate: `verified`, `unknown`, `failed`, `canceled`, `declined`. Project: `done`, `failed`, `declined` | `verified` is `done`. `canceled` is a `failure` with `happened: no`. That a window merely looks different is `unknown` in both since 0.17.0; the line in the journal says with `moved` that something changed |
| `result.evidence` | Gate: a sentence. Files: the hash after writing, in the list of saved files. Commands: "Exit code 0." in the text | What it rests on has no field of its own |
| `result.took_ms` | Gate: `took` in seconds | Project steps have no time |
| `failure` | A sentence for the model and the owner; the state `failed`; tasks end as `stopped`, `interrupted` or `failed` | No codes. For project steps a refusal, a mistake and a command with exit code 1 are all `failed` |
| after a crash | The last intent without a result is reported as "may or may not have happened" | The same as `app_closed` with `happened: unknown`, but only for gate steps |

## Windows

Not built yet. Its message contract refuses `agent` today. `controls` stands for UI Automation there, and `no_sandbox` is the answer to
every command until commands can really be confined.
