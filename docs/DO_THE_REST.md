# Do the rest

Write “Give these files better names”, or another sentence that says so. You give one file a better name. DENBOX finds the point where it could misunderstand you, asks that one question, and names the others the same way. You get copies; the files you chose are only read.

## Using it

1. **Choose files…** (PDF, text, Markdown, CSV, Word, Excel, PowerPoint; up to 200). DENBOX reads their named values, such as “Issued: April 3, 2026”.
2. Write a better name for one of them. The values it found are buttons, so they need no typing. Then **Do the rest**.
3. If your example fits more than one rule, DENBOX shows the file that tells them apart, with the names that would come out: “Cedar was issued April 3 and paid April 6. Your example fits either rule.” You can look at the words behind each date, choose neither, or skip the file. If no file shows a difference, an example is made up and says so. If every rule gives the same names, nothing is asked.
4. Look at the list. **Why this?** opens under each file: the words it comes from, your example, your correction. **Keep mine** and every name you write yourself are locked until you unlock them.
5. Correct it in a sentence: “Actually, use the issue date for reimbursements.” The names that change are listed, before and after. “What would change if I used the issue date?” only shows it. A correction counts for this file, for the matching files, or for this batch, never for later batches unless you press **Remember for next time**.
6. **Make the copies.** They go to a new folder beside your files, with `Index.csv`: every file, its new name, why, or why it stayed out. **Open the index and check this line** opens it in an app you choose and reads the line in that window.
7. **Undo the copies** removes what nobody changed since. A copy that you edited stays.

**Learn from files I named before…** needs no example: DENBOX reads how earlier files are named. If they show which of two rules you follow, that answers the question too.

Speech works for the same sentences, where macOS can write it down on this Mac. A half-heard sentence does nothing, and no sentence makes the copies: that is always the button.

## What decides

The rules are a small language: values of the file in a few forms, fixed words, and “where Category is Reimbursement”. `rest_core.py` works out every rule that gives your example; nothing in a rule can run. The model on this Mac is asked for two things only: which words of a paper play the part of a word in your example if nothing names them, and which value and which files a sentence means if DENBOX does not understand it completely. Its answer must be words that stand in the file, or a letter from a list. Names built on words the model found are marked, and what it understood is shown before it counts. Lines in a paper that talk to an AI are not shown to it. Without a model, examples, questions, corrections, copies and Undo work the same.

A sentence with “not” or “except” is refused, because a rule cannot say it.

## The files

No original is changed, moved or deleted, and no file that is there already is replaced, also when it differs only in capitals or in how an accent is stored. Every copy is written under a temporary name, compared with its original, and then named. Each step is written down first, so after a crash the batch can be finished or undone. Names that Windows, macOS or Linux do not allow are not made.

The record of a batch (`rest/` in the data folder, readable only for you) holds the names, the values and the lines they come from, so that “Why this?” and Undo work later. It does not hold the rest of the text. **Forget** under “Earlier batches” deletes it. A remembered rule holds the rule and small made-up tests, which run again on every use; no value of your files is in it, and the file can be taken to another computer. Batches and rules are not part of a DENBOX backup.

## Limits

- Values are found where a paper names them (“Paid: …”). Scans without text are not read yet.
- One rule for a batch, with conditions on one value each. No sums, no choices such as “the later of the two dates”.
- It names files. It does not send, publish, buy or delete anything.
- Reading the index in another app needs Accessibility for DENBOX Control, and an app that shows its text there. If the line is not seen, it says “not confirmed”.

## Tests

```bash
build/runtime/bin/python3 -I tests/test_restcore.py
build/runtime/bin/python3 -I tests/test_restfiles.py
build/runtime/bin/python3 -I tests/test_rest.py
build/runtime/bin/python3 -I tests/test_restmore.py
build/runtime/bin/python3 -I tests/test_dorestpage.py
```

With a real model: `.engineering/tests/resttrials.py <model folder>`. The whole way in the real app, with the real model and the real TextEdit, unseen: `.engineering/tests/restwin.zsh <model folder>`.

Seen on one Mac (Apple M4 Max, macOS 27) with Qwen3-VL-4B-Instruct-4bit: papers without named values, all 5 names right; 8 free sentences, 5 understood, 3 refused, none misread. Decisions of the owner, counted by `tests/test_restmore.py`: 3 instead of 7 for seven receipts, 2 instead of 5 for five notes, 1 instead of 12 with earlier files to learn from.
