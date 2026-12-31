# DENBOX AI

A private AI workspace for Apple Silicon Macs. Chats, documents, code, pictures and legal case files stay on your Mac; the language model runs locally with MLX or llama.cpp. Cloud models are optional, off by default, and used only after you choose one and agree to what is sent.

**Download:** [download page](https://openiteration.github.io/DENBOX-AI-Website/downloads/) or [releases on GitHub](https://github.com/OpenIteration/DENBOX-AI/releases). Before you open it, read [how to install](docs/RELEASE-0.23.1.md#install).

## Status

Developer preview only. The app is **not signed with a Developer ID and not notarized by Apple**, so macOS will warn before opening it. v0.23.1 is a GitHub **pre-release** for people who like to try things; read [docs/RELEASE-0.23.1.md](docs/RELEASE-0.23.1.md) first. It says what macOS shows, how to install, what the small model cannot do, and the known faults. Please replace older versions: v0.23.0 has faults of privacy that v0.23.1 corrects; v0.17.1 and earlier have faults of privacy and security that v0.18.1 corrects; v0.17.0 and earlier also have those that v0.17.1 corrected; v0.16.0 to v0.16.4 also have those that v0.17.0 corrected; v0.16.0 to v0.16.3 have further ones, among them one with restored backups; and v0.16.0 to v0.16.2 contain libraries under the GPL. [SECURITY.md](SECURITY.md) says whom each one affects and what to do after you update. There is no stable consumer release yet; see [docs/KNOWN_ISSUES.md](docs/KNOWN_ISSUES.md).

## What it does

- Write, and get an answer: without a model, DENBOX says which free one suits your Mac, and your first message downloads it. No account and no setup.
- Give it a task to work through by itself: it searches and reads the web, reads and writes files and calculates, after one card that says what it may do. It can be wrong, and it does not reliably notice false information on pages ([docs/AGENT.md](docs/AGENT.md)).
- Make an invitation, a budget and slides from your files that share the same facts: press a value to see its source, change a fact once and choose where it applies.
- Let one model work as a small team (Planner, Researcher, Writer, Reviewer), choose the resources for one answer, or train an adapter from examples you approve, for text models on the built-in MLX engine ([docs/MODEL_LAB.md](docs/MODEL_LAB.md)).
- Write what you need: a message can look something up with sources, watch a page, work in an app or fill in a form, and asks inside that message ([docs/CHAT_AGENT.md](docs/CHAT_AGENT.md)).
- Let a model on your Mac do a small task in one of your apps: you see the plan first and agree to it ([docs/COMPCONTROL.md](docs/COMPCONTROL.md)).
- Turn off every way in which DENBOX AI goes online with one switch, flight mode ([docs/FLIGHT.md](docs/FLIGHT.md)).
- Let other programs on your Mac use your models: a local API in the forms of OpenAI, Anthropic and Ollama, off until you start it, and the command `denbox` for a terminal ([docs/LOCAL_API.md](docs/LOCAL_API.md), [docs/CLI.md](docs/CLI.md)).
- Look at and change 3D scenes: light, finishes, sizes, places and movement over time, with suggestions from a model on your Mac if you like.
- Chat with a local model, with branching, search, projects, assistants, prompts and a knowledge library with citations.
- Attach files (PDF, Office, pictures) that are read on your Mac. Sound and video need engines that are not in the download.
- A code workspace with a terminal and an approval-gated coding agent; optional computer use that asks before steps that change something (you can allow harmless buttons, and typing into empty fields, for the rest of a task).
- Model hub: browse MLX and GGUF models on Hugging Face, see whether they fit this Mac, download with checksum verification, or check and use a model folder you already have (the compatibility doctor reads it without running anything from it).
- Backup and restore, removal of your data to the Trash, diagnostics with secrets removed from reports.
- Accessible: VoiceOver names and announcements, a full keyboard path, Reduce Motion.

## Requirements

- A Mac with Apple Silicon and macOS 14 or later. Memory needed depends on the model you choose; the app tells you before downloading.

## Build from source

```
package/runtime.command          # builds the bundled Python runtime (once)
./check.command                  # unit and integration checks
package/build.command 0.23.1     # makes dist/DENBOX AI.app and a disk image
```

Some tests run only in part on a Mac without the video decoder, without Accessibility permission for the helper, or with a locked screen. The check names them and stops, and so does the build. When you have read what was not checked, set `DENBOX_PARTIAL_OK=1` for both commands to go on.

`./check.command` also runs on GitHub Actions for every push and pull request ([.github/workflows/check.yml](.github/workflows/check.yml)). `./stage.command <suite>` runs window tests against a disposable data folder. `.engineering/tests/regression.py` runs the full regression set. Tests use made-up data only.

## Privacy

Nothing is sent anywhere unless you ask for it: a web search, a page you approve, a model download, a cloud model you chose, or another AI program you connected (Ollama, LM Studio). See [docs/DATA_PATHS.md](docs/DATA_PATHS.md) for every way out, [docs/PERMISSIONS.md](docs/PERMISSIONS.md) and [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md).

## Third-party components

Bundled web libraries are listed with their licenses in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [docs/DEPENDENCIES.md](docs/DEPENDENCIES.md). To report a security problem, see [SECURITY.md](SECURITY.md). Models are downloaded by you from their publishers and are subject to their own licenses.

## License

The code of DENBOX AI is released under the [MIT License](LICENSE). Denbo's artwork is not: Copyright (c) 2026 Lochan Pokharel, all rights reserved. You may pass on unchanged copies of DENBOX AI, of its source code and of its website with Denbo in them. Any other use of the artwork needs permission. See [docs/ARTWORK-LICENSE.md](docs/ARTWORK-LICENSE.md). Third-party components in `vendor/` and the bundled runtime keep their own licenses, and models keep their publishers' licenses.
