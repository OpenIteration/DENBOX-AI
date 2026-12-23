# DENBOX AI v0.16.1 — Developer Preview (Unsigned / Not Notarized)

**A security update for 0.16.0. Please replace 0.16.0 with it.** Your chats, files, models and settings stay as they are.

**1. A model folder could run its own program code.**
Who is affected: you added a picture model from a folder that you got from someone else. Models downloaded inside DENBOX are not affected.
What to do: open `config.json` in that folder. If it contains `model_file` and you do not trust the source, delete the folder. Its program may
already have run with your rights, so check this Mac and change important passwords. 0.16.1 refuses such models and says why.

**2. Private text could be sent to a cloud model.**
Who is affected: you chose a cloud model (off by default) and used it in a chat that earlier held a legal case, Knowledge answers, agent reports,
spoken words or files. That text may have gone to Hugging Face and the provider that ran the model. It cannot be called back.
What to do: if that matters for you or your clients, look at those chats and ask Hugging Face and the provider about deletion. From 0.16.1 on, a
cloud model gets only what a cloud model was asked in the same chat, and no files. Your saved notes (Preferences, Memory) still go along; switch
off the ones you do not want to send.

**3. "Remove data from this Mac" left things behind.**
Who is affected: you removed your chats with it. The agent's undo copies of your files, skills, plugins and the folders of connections stayed.
What to do: choose it once more in 0.16.1.

**4. No answers on Macs with 8, 16 or 24 GB of memory.**
Who is affected: everybody with such a Mac who uses a model on the Mac, and often those with 32 GB. 0.16.0 always asked for 25 GB of free memory.
What to do: update, and choose a model that Preferences, Models recommends for your Mac.

One more correction: on a busy Mac a task in a Mac app no longer ends because DENBOX took the open app for closed. Nothing else changed. This build is not signed or notarized by Apple; how to open it and the known limitations are in
[RELEASE-0.16.0.md](RELEASE-0.16.0.md). To install, download it, compare its SHA-256 with `SHA256SUMS.txt`, quit DENBOX and replace the app.
