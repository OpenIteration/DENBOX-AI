# Security

## Reporting a problem

Please report security problems privately. When **Report a vulnerability** appears on this repository's Security
tab, use it. Until then, open an issue titled "Security contact" that contains no details, and you will be given a
private way to send them. Please do not describe a security problem in a public issue. Include the
version (Preferences → About), what you did, and what happened. Please do not include real chats, documents,
tokens or other private data.

## Supported versions

DENBOX AI is in development, and only the newest version on `main` receives fixes. There is no signed public release yet.

## Corrected in 0.16.1

These problems are in 0.16.0. Please update.

- **Program code from a model folder.** Affected: you added a picture model from a folder you got from someone else. Its `config.json` could name a
  Python file (`model_file`) that then ran with your rights as soon as the model was added. If you find `model_file` in the `config.json` of such
  a folder and do not know the source, do not use the folder, and treat this Mac as possibly changed by a stranger's program.
- **Private text sent to a cloud model.** Affected: you used a cloud model in a chat that earlier held a legal case, Knowledge answers, agent
  reports, spoken words or text from files. That text could be sent to Hugging Face and the provider that ran the model.
- **Data left behind.** Affected: you used "Remove data from this Mac" for your chats. The agent's undo copies of your files (`checkpoints`), `skills`,
  `plugins` and `tooldata` stayed in the data folder. Choose it again in 0.16.1, or delete these folders in Finder.

## What the app is designed to do

- Language models run on your Mac. Cloud models are off until you choose one and agree to what will be sent. A cloud model gets your message,
  what a cloud model was asked earlier in the same chat, your saved notes and your instructions. It does not get files, answers of models on
  this Mac, legal cases, Knowledge, agent reports or spoken words.
- Code shipped inside a model folder is never run: such a model is refused when it is added and before every load. Model downloads are checked against their published checksums.
- Tokens are kept in the macOS Keychain. Diagnostic reports remove tokens, keys, e-mail addresses and private paths.
- The app does not turn off Gatekeeper, quarantine or any other macOS protection.

The details are in [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) and [docs/PERMISSIONS.md](docs/PERMISSIONS.md).
