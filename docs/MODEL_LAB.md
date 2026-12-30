# Compute, Team and Model Lab

Three parts that do nothing until they are chosen. An ordinary message goes the way it always went.

## Compute (`compute.py`, `compute.js`)

Settings for one answer, one chat or one model: length of the conversation, length of the answer, and for GGUF models threads and layers on the graphics chip. Each has a fixed list of
allowed values; “Auto” adds no option to the start of the engine. They are fixed when a message is sent and go to the engine as separate arguments, never through a shell. Nothing that a
model writes can set them. macOS has no exact limit in percent for the processor or the graphics chip, so there is no such control.

## Team (`team.py`, `team.js`)

One model works as Planner, Researcher, Writer and Reviewer, one after the other. It is loaded once. Roles only read, get what is handed to them and nothing else, and cannot start roles.
The program checks quotes and recalculates sums. The yes of a reviewer is no proof, because it is the same model. “View run” shows which role has the model now.

## Model Lab (`lab.py`, `dataset.py`, `trainer.py`, `adapter.py`, `improve.py`, `lab.js`)

- A set of examples starts empty. Only the owner puts something in. Temporary chats, legal cases and answers made from files are refused.
- Training makes a LoRA adapter for a text model that runs with the built-in MLX engine (`qwen3`, `qwen2`, `llama`). GGUF models, models that see, other programs and cloud models cannot be trained here.
- States: draft, validated, approved, queued, running, candidate, evaluated, ready, active; also interrupted, cancelled, failed, rejected, retired. Each step needs a press of the owner.
- A training that was stopped goes on from its last saved point with the same optimizer state. The files of the model are only read.
- A version is loaded only if its files, its base and its numbers are the ones that were tested. One press leads back to the version before.
- With few held-back examples the test shows only that the mechanics work. It then says so and claims no better answers.
- “Improve this answer” makes one proposal and one review and changes nothing.
- `lab/` is not in a backup of DENBOX AI. It is removed with the chats.

## What DENBOX AI can do (`toolindex.py`), How this answer was made (`runview.py`)

The index lists the tools that are really there, under names that tell them apart (`work.read_file`, `agent.read.read_file`), and places of the app. It runs nothing. When more connected tools
are switched on than a model gets, those that fit the words of the task come first; the limit is the one it was. Artifact formats in `registry.py` are not listed as tools.
`gate()` and `Receipts` are a contract with tests. The tasks still run their tools through `agent.py`, `work.py` and `extend.py`, whose own checks decide.

The record of an answer shows what was kept, measured or looked up now, each marked as such. What nobody recorded is called not known. An answer of another chat is refused.

## Going back

The parts live in files of their own and join the app at the end of `studio.py`, in `bundle.py` and in `check.command`. Reverting their commits removes them. `lab/` and `lab/compute.json` can stay: the version before does not read them.
Before you install a version older than 0.20.0, press “Go back to the one before” in Model Lab: an older version knows no adapters, so the unchanged model would answer under the name of your version.
