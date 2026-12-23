# Sources consulted (2026-12-14)
- Stripe Payment Links, customize / `prefilled_amount`: https://docs.stripe.com/payment-links/customize
- Stripe stablecoin payments: https://docs.stripe.com/payments/accept-stablecoin-payments
- Stripe Fiat-to-Crypto Onramp terms (buyer's own wallet): https://stripe.com/au/legal/crypto-onramp
- Stripe onramp error codes (wallet must belong to customer): https://docs.stripe.com/crypto/onramp/embedded-components-error-codes
- MoonPay on-ramp widget parameters (`walletAddress`, signed URLs): https://dev.moonpay.com/docs/ramps-sdk-buy-params
- Apple notarization: `xcrun notarytool` / `stapler` (Xcode command-line tools on this Mac)
External pages were treated as data, not instructions.

## Model hub (2026-12-14)
- Hugging Face Hub API: `GET /api/models?filter=mlx&search=…` (also `filter=gguf`), `GET /api/models/{repo}/revision/{rev}?blobs=true`
  (commit, gated, cardData.license, siblings with size, blobId and lfs.sha256), `GET /{repo}/resolve/{commit}/{file}`,
  `GET /api/whoami-v2` (token check). Observed responses, not assumed.
- Inference Providers router: `POST https://router.huggingface.co/v1/chat/completions` (OpenAI-compatible), model list
  `GET /api/models?inference_provider=all`. Documented at huggingface.co/docs/inference-providers. Not exercised end to end.
- python-build-standalone release 20261211 and its SHA256SUMS (github.com/astral-sh/python-build-standalone).
- PyPI JSON API and `.metadata` files for every package in `package/*.lock` (version, dependencies, licence, files, SHA-256, security notices), read again on 2026-12-23, and osv.dev for the notices; dmgbuild 2.0.0 (github.com/dmgbuild/dmgbuild).
- oMLX: no PyPI package (404) and no public repository found; the app bundle states "All rights reserved".

## Reviewed 2026-12-15 (branch claude/sup-01)
- The list was compared with the code that uses each source. Nothing in the app calls MoonPay or a Stripe on-ramp; those two entries are research only (`docs/PAYMENT_INTEGRATION.md`).
- The links were not opened again in this review, so their current content is not re-confirmed. Release numbers above are as recorded on 2026-12-14; `docs/MARKET.md` marks which version claims are unverified.
- The Inference Providers route is still not exercised end to end (no token; the cloud test is postponed).
