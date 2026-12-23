# First launch

A new customer with no model sees **Get started** with three choices:

1. **Recommended local AI** — one model chosen for this Mac's memory, with download size, estimated memory and licence.
   "Download and set up" starts it; progress shows bytes, percent, speed and time left; Pause and Cancel work.
2. **Browse AI models** — Preferences → Models: search Hugging Face (MLX and GGUF models), filter text/pictures, sort, open a
   details page with the model card as plain text (never run), licence, files, compatibility reasons.
3. **Use cloud AI** — explains that messages leave the Mac and may cost money; needs the customer's own token.

Closing the screen is allowed. Sending a message with no model opens Models with a plain explanation instead of failing.
An existing installation with the owner's Qwen4 checkpoint skips this screen and keeps working as before.
The Setup page (permissions) follows once a model is ready.
