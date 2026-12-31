# DENBOX AI v0.23.1 — Developer Preview (Unsigned / Not Notarized)

**Please update from 0.23.0.** This version corrects faults of privacy when an ordinary message is looked up on the web. Otherwise it is 0.23.0. Your chats, files, models and settings stay as they are.

This is a preview for people who like to try things. Apple has not checked this app, and macOS will probably say so. Please read "Install" first.

**Download:** [download page](https://openiteration.github.io/DENBOX-AI-Website/downloads/) or [releases on GitHub](https://github.com/OpenIteration/DENBOX-AI/releases). **[How to install](https://github.com/OpenIteration/DENBOX-AI/blob/v0.23.1/docs/RELEASE-0.23.1.md#install)**

## Corrected

These problems are in 0.23.0 only. They matter most if Preferences → Privacy has **Always** for looking things up. With **Ask first**, the default, you saw the words before the first search of a message.

- **Files and documents in a chat.** After a few more messages, words from a file in the same chat could go into a web search without the question that is asked for private things. For files opened with “Read file”, edited files and answers from Knowledge this could happen at once. Now everything of yours in the whole chat counts, however long ago, also when the message with the file was deleted, is shown in another version, or came with an imported chat. And whatever is noted about a chat, a word of a search that stands earlier in it, and neither in your message nor in what the web brought, is asked about first. Usual words, short dates, translations and other spellings are not checked in this way.
- **Access keys and passwords.** A key or a password in a message could go into a search. Now a search with a known kind of key, a long random word, or something that you clearly call a password, a PIN, a key or a recovery phrase is not made, also if only a part of it is in there.
- **“Do not go online.”** Several ways of saying this were not understood, in English and in German, and some questions that only speak of having no internet were taken for it. Now a command to DENBOX counts (“work offline”, “no web search please”), and what you say about yourself or a thing does not (“I never shop online”). If DENBOX takes your message for such a command, nothing is looked up and the answer says so. Where it may be either (“find me a radio without internet”), DENBOX asks before it looks, also with **Always**. It is still a list of wordings, so other languages and unusual ones can be missed: the sure way is **Never** in Preferences → Privacy.

If you had **Always** on and private things in such a chat, words from them may have reached the search service, Wikipedia or Crossref. What was sent cannot be called back. If an access key or a password was in such a message, make a new one where it came from.

**What can still be missed:** a password or a PIN that nothing clearly calls one, also in another language or an unusual wording, a short random password, usual words, short dates, and a word that the model translated, spelled or wrote in another way.

With **Always**, DENBOX now asks at other moments, and in some chats more often: when a search holds words of earlier messages, and when your message may ask for no lookup. In ten made-up chats of an ordinary kind it asked in seven, 0.23.0 in six. Chats in which 0.23.0 looked something up ask more often, because it did not note whether that was private.

## New in 0.23.0

- **Ask for something current.** "Is the hardware store on Hill Road open now?" DENBOX asks whether it may look, shows what it finds, and answers with numbered sources and the time. A following message such as "What if I already have the cable?" goes on with what it knows. "Watch this for 15 minutes and tell me if it drops below $80" looks again until then. [How it works](https://github.com/OpenIteration/DENBOX-AI/blob/v0.23.1/docs/CHAT_AGENT.md)
- **The weather.** "How is the weather in San Mateo?" gets real figures, from [Open-Meteo](https://open-meteo.com/). "u check" or "look it up" means the question before.
- **No more endless or made-up answers.** An answer that goes round in circles ends by itself. If the model says it made or sent something and did not, DENBOX says so below.
- **Tasks in apps start from a message too.** "Multiply 24 by 7 in Calculator" shows its steps in that message. The button "Computer use" and its panel are gone. It presses in the background where the app allows it, and waits for a pause of yours before a real click.
- **Forms.** "Fill in the form at … for me": a draft in the message, with where each answer comes from. The site sees nothing before you agree, and it is sent once, after a last look. Passwords, cards and paying stay yours.
- **Do the rest.** Give one file a better name, and DENBOX names the others the same way, as copies. [How it works](https://github.com/OpenIteration/DENBOX-AI/blob/v0.23.1/docs/DO_THE_REST.md)
- **Secure Folder** (Preferences → Privacy), off until you switch it on: details for forms and receipts, encrypted, opened with Touch ID or your password. Card numbers and codes never go in, and are left out of messages. [What it holds](https://github.com/OpenIteration/DENBOX-AI/blob/v0.23.1/docs/SECURE_FOLDER.md)
- **A sign for the internet** beside the plane: how fast DENBOX is using it, and at the bottom right the address it is at. Without a connection DENBOX says so and goes on when it is back.

Please know:
- **macOS asks for Accessibility once more** the first time DENBOX works in an app, because its helper has changed. If you allowed Screen Recording, that too.
- **DENBOX cannot buy anything.** No payment service is joined to it.
- Without a search service of your own it asks Open-Meteo for the weather, searches Wikipedia and Crossref, and opens addresses that you give it. These do not know shops, opening hours, prices and news.
- It does not use your own browser, or your sign-ins there.
- Look at the sources and at each draft. A small model can misunderstand a message or a page.

The full list: https://github.com/OpenIteration/DENBOX-AI/blob/v0.23.1/docs/CHANGELOG.md

## Install

You need a Mac with Apple silicon (M1 or later), macOS 14 or later, about 1.1 GB for the app and about 9 GB of free storage for the larger of the two models that can come by themselves.

This app has **no Developer ID signature** and is **not notarized by Apple**: Apple has not checked it. Do not go around the warning unless you
trust the source and have compared the checksum.

1. Download the disk image (the file that ends in `.dmg`) and `SHA256SUMS.txt` from the [releases page](https://github.com/OpenIteration/DENBOX-AI/releases). Then check the file. Open Terminal (press Command-Space, type `Terminal`, press Return).
   Type `shasum -a 256 ` with a space at the end, drag the disk image from Finder into the Terminal window (this stands for `<file>` in `shasum -a 256 <file>`), and press Return.
   The long number that appears must be the same as the one beside the name of the image in `SHA256SUMS.txt`. If it is not, do not open the image.
2. Quit DENBOX AI if it is running. Open the image and drag DENBOX AI to Applications. If you have an older one there, replace it.
3. Open DENBOX AI. **macOS will probably refuse**, because it cannot check who made the app or whether it is free of malicious software. That is expected for
   an app that is not notarized. Close that message, and do not turn off any protection of your Mac.
4. If you want to go on: System Settings → Privacy & Security, scroll down, and press **Open Anyway** beside DENBOX AI. macOS warns once more; press **Open** if you are sure.
   From then on it opens like any app. Apple's own guide: https://support.apple.com/en-us/102445
5. If macOS says that the app is **damaged** or contains **malware**, do not open it. Delete it, download it again and compare the checksum.

## If you update

- Replacing the app does not touch your data. A backup beforehand is still wise.
- If PerfLimiter uses the models here, open DENBOX AI once after replacing it. PerfLimiter finds it only then.
- Do you want to go back to an older version one day? First choose a normal model in Preferences → Models: an older version cannot use what Model Lab trained, and the unchanged model would answer under the name of your version.
- From 0.18.1 or older: read also "If you update" in the notes of 0.19.0: https://github.com/OpenIteration/DENBOX-AI/blob/v0.23.1/docs/RELEASE-0.19.0.md

## Known faults

- Not signed and not notarized. DENBOX AI does not look for new versions by itself.
- Everything else we know: https://github.com/OpenIteration/DENBOX-AI/blob/v0.23.1/docs/KNOWN_ISSUES.md

**How the corrections were tested:** by programs on one Mac, with made-up chats, a made-up search and a played model.

**How 0.23.0 was tested:** by programs, on one Mac and on the computers of GitHub, with made-up shops, forms and apps, and with one real small model (Qwen3-VL 4B). One question and some questions about the weather were looked up on the real web. The whole app was started without a visible window and answered messages with that model. No real form was sent and nothing was bought. Touch ID was not tried by a finger, and dictation not with a real voice. Nobody has yet used the new parts by hand from start to end, and VoiceOver was not listened to.

About DENBOX AI: https://github.com/OpenIteration/DENBOX-AI/blob/v0.23.1/README.md
Licence: the code is under the MIT License. Denbo's artwork is not: all rights reserved. Both: https://github.com/OpenIteration/DENBOX-AI/blob/v0.23.1/README.md#license
Parts by other people and their licences: https://github.com/OpenIteration/DENBOX-AI/blob/v0.23.1/THIRD_PARTY_NOTICES.md
