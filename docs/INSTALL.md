# Install, update, go back, and fix problems

For the developer previews, from the [releases page](https://github.com/OpenIteration/DENBOX-AI/releases) or the [download page](https://openiteration.github.io/DENBOX-AI-Website/downloads/). They are **not signed with an Apple Developer ID and not notarized**.

## What you need
An Apple silicon Mac (M1 or later) with macOS 14 or later, about 1.1 GB for the app, and room for a model. The three recommended models are 1.0, 3.1 and 4.6 GB, and DENBOX keeps 6 GB free after a download: about 9 GB for the larger of the two that can come by themselves. A model that you choose yourself can be much larger. Only an M4 Max with 48 GB on macOS 27 has been tested.

## Check the file
**A download from the releases page.** Take the disk image, `DENBOX-AI-v<version>-macOS-arm64-Developer-Preview.dmg`, and `SHA256SUMS.txt`. Open Terminal (press Command-Space, type `Terminal`, press Return). Type `shasum -a 256 ` with a space at the end, drag the image from Finder into the Terminal window, and press Return. The long number must be the same as the one beside the name of the image in `SHA256SUMS.txt`. If it is not, do not open the image.

**An image that you built yourself** (`package/build.command`) is named `DENBOX-AI-<version>-macOS-arm64.dmg`, and a `.sha256` file beside it holds its checksum. In the folder with both files:

```bash
shasum -a 256 -c DENBOX-AI-0.22.0-macOS-arm64.dmg.sha256
```

It must say `OK`.

## Install
1. Open the image and drag DENBOX AI to Applications.
2. On a Mac that did not build it, macOS refuses the first start. That is expected for an app that Apple has not checked. Open System Settings, Privacy & Security, and choose Open Anyway, if you trust where the file came from and have compared the checksum. Do not turn Gatekeeper off. If macOS says “damaged” or “malware”, delete the file. Apple's guide: https://support.apple.com/en-us/102445
3. Write a message. Without a model, sending it starts the download of one that suits this Mac; the line above the message box says so before (docs/ONBOARDING.md). The app also opens and stays quiet without one.

## Update
Quit the app and drag the new one over the old one. Chats, files, settings and models stay in `~/Library/Application Support/DENBOX AI`. Copy that folder first if you want to be able to go back for certain.
Coming from 0.17.0 or 0.16, there may be things to look through or a password to change after the update: [SECURITY.md](../SECURITY.md) says who is affected and what to do.
After an update that contains a new app-control helper, macOS asks again for Accessibility and Screen Recording. If a switch is already on but does nothing, remove the old entry with the minus button and allow it again.

## Go back
Versions before 0.17.0 are no longer offered for download, and a version with a known fault may be withdrawn later, so keep a copy of the app you have before you replace it. To go back, quit, and drag that copy over the app. Older versions ignore what newer ones added: agent records, the performance mode, the speed list. Tasks in the chat look like normal messages there. In 0.17.1 a task that DENBOX did alone stands as work “In Mac apps”, without its files, and deleting that chat there deletes the files: copy them elsewhere first. Before going back to 0.16, choose an MLX model that DENBOX AI downloaded: earlier versions do not know GGUF models, Ollama or LM Studio. In an older version, do not press “Use this task again” on a task that DENBOX did alone. If the message box then refuses messages, choose “Normal message” in the agent menu.

## Remove
- **The app only:** quit DENBOX AI and drag it from Applications to the Trash. Your chats, files, cases, settings and models stay in the data folder, and a reinstalled DENBOX AI opens them again.
- **Your data:** Preferences → Privacy → **Remove data from this Mac…** moves what you tick to the macOS Trash: chats, files, legal cases, knowledge, skills, plugins, connections, agent undo copies and settings; downloaded models, the model cache and what the engine for GGUF models compiled for them (it lies outside the data folder and can be hundreds of MB); logs; data set aside by earlier restores. Nothing is ticked at first. It happens when DENBOX AI opens again, before anything is in use. Until you empty the Trash you can put it back. Back up first if you may want it again.
- **Left by both:** small files that macOS makes for the programs of DENBOX AI. They hold no chats. You can put them in the Trash yourself when DENBOX AI is closed. Not every Mac has all of them:
  - for the window: `~/Library/WebKit/python3`, `~/Library/Caches/python3` and `~/Library/Preferences/python3.plist` (where the window was). Another program that runs in Python may use the same ones.
  - for DENBOX Browser: `~/Library/WebKit/local.denbox.browser` and `~/Library/Preferences/local.denbox.browser.plist`.
  - for DENBOX Control: `~/Library/Caches/local.denbox.control`.
  - `local.denbox.browser` and `local.denbox.control` in the cache folder that macOS keeps for your account. `getconf DARWIN_USER_CACHE_DIR` in Terminal says where it is. If you removed the app without ticking the models, `com.denbox.ai.llama` is there too: it is the compiled code for GGUF models, the only one that can be large.
- **Never touched by either:** AI engines and models linked from elsewhere on this Mac, passwords and tokens in the Keychain (remove them in Keychain Access, service names "DENBOX AI connection" and, if you stored one, "HarborCourtListener").
- A single model can also be removed in Preferences, Models.

## If something does not work
| What you see | What to do |
|---|---|
| No model yet | Send a message, or press "Download and start chatting". Other models: "More choices", or Preferences, Models |
| A download stops | It can be resumed. A file whose checksum is wrong is never used |
| Answers stop or the app crashed | Open it again. Preferences, Diagnostics shows what ended and offers safe mode. Nothing is sent anywhere |
| The agent says it may not use an app | The common password apps, terminals, browsers, finance apps and other AI apps, System Settings and DENBOX AI itself are blocked on purpose |
| The agent cannot see or press anything | Preferences, Setup: Accessibility must be on for "DENBOX Control". Screen Recording is optional |
| The agent must stop now | Press Stop in the chat. In a task in Mac apps, Control-Option-Command-period works too, from any app. In a Browse task, press Stop Agent in the browser window |
| A video or recording cannot be read | The public build has no decoder and no speech engine. The app says so |
| A long video takes very long | Preferences, Performance: choose Battery saver or Balanced, which use fewer pictures and less sound |
| It is slow | Preferences, Performance shows memory, heat and the speed of the last answers. A smaller model helps most |
