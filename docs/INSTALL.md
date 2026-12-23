# Install, update, go back, and fix problems

For the development images (`DENBOX-AI-<version>-macOS-arm64.dmg`). They are **not signed with an Apple Developer ID and not notarized**.

## What you need
An Apple silicon Mac (M1 or later) with macOS 14 or later, about 1.1 GB for the app, and 1 to 25 GB more for a model. Only an M4 Max with 48 GB on macOS 27 has been tested.

## Check the file
The `.sha256` file beside the image holds its checksum. In the folder with both files:

```bash
shasum -a 256 -c DENBOX-AI-0.11.0-macOS-arm64.dmg.sha256
```

It must say `OK`. If not, do not open the image.

## Install
1. Open the image and drag DENBOX AI to Applications.
2. On a Mac that did not build it, macOS refuses the first start. Open System Settings, Privacy & Security, and choose Open Anyway, if you trust where the file came from. Do not turn Gatekeeper off.
3. Choose how you want to use AI. The app also opens without a model.

## Update
Quit the app and drag the new one over the old one. Chats, files, settings and models stay in `~/Library/Application Support/DENBOX AI`. Copy that folder first if you want to be able to go back for certain.
After an update that contains a new app-control helper (0.11.0 does), macOS asks again for Accessibility and Screen Recording. If a switch is already on but does nothing, remove the old entry with the minus button and allow it again.

## Go back
Quit, and drag the earlier version over the app. Older versions ignore what newer ones added: agent records, the performance mode, the speed list. Tasks in the chat look like normal messages there.

## Remove
- **The app only:** quit DENBOX AI and drag it from Applications to the Trash. Your chats, files, cases, settings and models stay in the data folder, and a reinstalled DENBOX AI opens them again.
- **Your data:** Preferences → Privacy → **Remove data from this Mac…** moves what you tick to the macOS Trash: chats, files, legal cases, knowledge, skills, plugins, connections, agent undo copies and settings; downloaded models and the model cache; logs; data set aside by earlier restores. Nothing is ticked at first. It happens when DENBOX AI opens again, before anything is in use. Until you empty the Trash you can put it back. Back up first if you may want it again.
- **Never touched by either:** AI engines and models linked from elsewhere on this Mac, passwords and tokens in the Keychain (remove them in Keychain Access, service names "DENBOX AI connection" and, if you stored one, "HarborCourtListener").
- A single model can also be removed in Preferences, Models.

## If something does not work
| What you see | What to do |
|---|---|
| "Choose a model" | Preferences, Models: download one, or import a folder |
| A download stops | It can be resumed. A file whose checksum is wrong is never used |
| Answers stop or the app crashed | Open it again. Preferences, Diagnostics shows what ended and offers safe mode. Nothing is sent anywhere |
| The agent says it may not use an app | Passwords, terminals, browsers and System Settings are blocked on purpose |
| The agent cannot see or press anything | Preferences, Setup & permissions: Accessibility and Screen Recording must be on for "DENBOX Control" |
| The agent must stop now | Stop in the chat, or Control-Option-Command-period from any app |
| A video or recording cannot be read | The public build has no decoder and no speech engine. The app says so |
| A long video takes very long | Preferences, Performance: choose Battery saver or Balanced, which use fewer pictures and less sound |
| It is slow | Preferences, Performance shows memory, heat and the speed of the last answers. A smaller model helps most |
