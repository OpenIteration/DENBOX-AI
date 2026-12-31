# The Secure Folder

Preferences → Privacy → **Secure Folder**, or write “Open my Secure Folder”. New in 0.23.0. It is off until you switch it on.

**In it:** details for forms (name, address, phone, email, company) and receipts: the site, the line in which it confirmed, a number. Email addresses and phone numbers are taken out of receipts. A provider's reference to a way of paying could be kept too, with a nickname, the brand and the last four digits. No service that DENBOX works with gives one out, so there is none.

**Never in it:** card numbers, security codes, PINs, passwords and one-time codes. They are refused, and in a message they are left out before the chat, a draft or a model has them. A notice says so. DENBOX knows a card number by its check digit and a code by the word beside it. It does not look through files that you attach, and a password in a sentence it does not know stays where it is.

**How it is kept:** one file, `secure/folder.sealed`, encrypted and signed as a whole with AES-256-GCM (the library `cryptography`). The key is random and in your Keychain, under “DENBOX AI Secure Folder”, apart from every other key. The file is replaced in one step, with a new nonce each time.

**Opening it** asks for Touch ID, Apple Watch or your password, in the panel of macOS. It closes after five minutes without use, with **Close now**, when you write “Close my Secure Folder”, and when DENBOX quits.

**If something is wrong** it stays closed and says why: the Keychain is locked, the key is gone, the file is damaged. There is no copy in plain text.

**Who gets it:** you, and a form that you fill in, as part of its draft. No AI model, search, chat, export or backup. A way to pay in it would be no permission to pay.

**Removing it:** **Remove…** deletes the file and the key. “Remove data from this Mac…” takes the file as well. What a shop has stays there. After moving to another Mac it has to be made anew, because the key stays on this one.

Touch ID itself was not tried by a program: a test can only ask in a way that is over at once. The rest is in `tests/test_folder.py` and `tests/test_formpage.py`.
