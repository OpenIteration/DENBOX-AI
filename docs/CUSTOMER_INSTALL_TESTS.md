# Customer install tests

## 0.17.0 (2026-12-23): new installation, update, removal, restored data

`.engineering/tests/package/journey.py <0.16.3 image> <0.17.0 image>`. **This is a simulation and not a real new user:** the same Mac (M4 Max, 48 GB, macOS 27) and the same macOS user, with a
made-up home folder, "Applications" in it, a folder for the Trash, and a tiny model with random weights. Real are both apps with their launcher, Python and engine, every start and
end, and the window. The data comes from 0.16.3's own code: 7 chats with 9 messages, a pinned, an archived and a deleted one, a branch, attached and made files, typed text with a waiting file,
an assistant, a prompt, a note, a skill, a Knowledge document, a legal case, settings and the chosen model.

| What was tried | Result |
|---|---|
| New installation: start without data, Quit, start again | PASS; empty history, no model chosen, folder for this user only |
| 0.17.0 put over 0.16.3; the first start ended by force after two seconds | PASS; nothing lost |
| Start again: every row of every database and every file compared with before | PASS; the same |
| In the window: typed text and waiting file, look and text size, the chat with its files, the chosen model, a new question | PASS; the model of before answers in the old chat |
| Back to 0.16.3 with data that 0.17.0 has used, then 0.17.0 again | PASS; the same |
| App removed: the data stays. Installed again: it opens it | PASS |
| "Remove data", everything ticked, then a start | PASS; no word of the chats and files is left, all of it is in the Trash, the start is like the first one |
| A backup made by 0.16.3 and one made by 0.17.0, each restored on an empty installation | PASS. 0.16.3's backups leave out skills and files that wait at the message box; 0.17.0's do not. Models are in neither |

**Seen so far with a stand-in for the 0.17.0 image:** the package of 0.16.3 with the program files of this version in it, because the image of 0.17.0 with its GGUF engine is built on GitHub only.
The older side was a real image of 0.16.3, built on this Mac. The same test with the real image of 0.17.0 is still open.

**Not done, and not claimed:** a Mac that never had the app, another macOS user, the message of macOS about a downloaded copy, /Applications, macOS 14 or 15 with a person at it, a Mac with 8 or 16 GB.
Steps for somebody who has such a Mac: download from the release page, compare the checksum, install as in [INSTALL.md](INSTALL.md), note word for word what macOS says, send a first message,
wait for the answer, quit and open again, then remove the data and the app.

# Earlier: 0.10.0 (2026-12-14)

Test Mac: Apple M4 Max, 48 GB, macOS 27.2.1. The only Mac available. **No other Mac, no older macOS, no fresh macOS user
account and no 8/16 GB machine was available.** "New customer" below means: an empty data folder, and no Harbor
runtime, oMLX, model or optional engine visible to the app (DENBOX_RUNTIME pointed at a folder that does not exist).
It does not mean a clean Mac.

## A. The packaged artifact (dist/DENBOX-AI-0.10.0-macOS-arm64.dmg)

Driven by hand through the real window with computer use. All results observed, not inferred.

| Step | Result |
|---|---|
| Build: `package/build.command 0.10.0` (runs check.command first) | PASS; 330 MB image, app 1.0 GB, ad hoc signed |
| App copied out of the mounted image (`ditto`, like a drag), `codesign --verify --strict --deep` | PASS after fix (first build FAILED: dmgbuild set a Finder flag on the app; removed, and the build now checks this itself) |
| First launch with an empty data folder | PASS: window in 3 s; "Get started" with the three choices; status "No AI model chosen" |
| Preferences → Models: recommendations for 48 GB, sizes and estimates | PASS |
| Download Qwen3-1.7B-4bit (0.92 GB) from Hugging Face | PASS: pinned to commit 3b1b1768f8f8, every file checked, test answer "ready", state READY |
| Use this model, ask "Name the capital of France in one word." | PASS: "Paris" |
| Quit, then `codesign --verify --strict --deep` on the used app | PASS: the app bundle was not changed by running it |
| Reopen with HTTPS blocked (proxy to a closed port) | PASS: chat and model choice kept, no setup screen; "What is 12 times 12?" answered 144 |
| Models page while offline (failure path) | PASS: each recommendation says there is no connection; nothing crashes (wording since improved) |
| **Final image** (after UI fixes; sha256 d0829b69…900e, 318 MB): copied out, strict signature check, launched on the same customer data, asked a question | PASS: answered; bundle unchanged after quitting. The full download path above was run on the previous 0.10.0 build of the same day, which differs only in UI wording, CSS and search filtering |

Defects found here and fixed: Finder flag breaking the signature; "Details" button clipped; a one-word test reply shown
as "tokens/s measured" (now: memory used by the test answer); unclear offline wording.

## B. Development copy, scripted window test (`./stage.command fresh`, tests/fresh.html)

Real window, real Hugging Face download of the recommended compact model (Qwen3-VL-4B-Instruct-4bit, 3.1 GB), pause
and resume over HTTP Range, checksum verification, test answer, a text answer, a picture answer, a wrong token, an
oversized model, then a second launch with HTTPS blocked. Results: see "Fresh run" in TEST_MATRIX.md.

## Not tested (and therefore not claimed)

- Gatekeeper on a downloaded (quarantined) copy, and any Developer ID / notarized build: no certificate is available.
- Running from /Applications (installing there was not authorised); macOS 14, 15 or 26; Macs with 8 or 16 GB.
  The runtime is built for macOS 14 (MLX `minos 14.0`, every wheel tagged ≤ 14) but has never run on macOS 14.
- Cloud answers: no customer Hugging Face token was available, so only the refusal of a wrong token was tested.
- Gated models (needs a token with approved access).
- Speech, transcription, pictures and video engines on a customer install: they are not shipped and say so.
