# call-gemini-web — Dispatch Tasks to Web Gemini

## When to use

Use this when the user wants to dispatch a task to web Gemini (for example, quick Q&A, tasks without local-file dependencies, or image understanding). Tasks that require reading/editing local files directly on the Windows PC stay with Muse via local Jupyter (see the guide in `docs/setup-muse-local.md`), except when reading an image from the PC to upload into web Gemini. Because the user chose web Gemini intentionally and judges reply quality themselves, do not second-guess whether a task is "too hard" or suggest/force changing models mid-flow.

## Inputs

- Task content: self-contained prompt (plus any image if vision is needed).
- Whether the user has already specified the model and thinking level for this run (if already specified, do not ask again).
- The cloud browser is signed in to web Gemini, with the sign-in state saved in the cloud browser's default profile. If not signed in or sign-in expired, use the credentials saved via the chat password card to sign in again in the cloud browser (ask the user to assist with 2-step verification (2FA)), or re-run `call-init`; do not open the user's local Chrome instead (see the login-expiration checklist in `docs/quota-routing.md`).

## Required procedure

1. **Ask for model and thinking level**: Skip asking if the user already specified them for this run; otherwise ask first **and list the options directly for them to pick** (do not just ask once and wait). The levels are as follows—never copy levels from agy or AI Studio:
   - Model: Hydrogen / Neon (Carbon is behind a paywall and **not selectable**)
   - Thinking level: Low / Medium / High (three levels)
   Wait until the user chooses and the task content is complete before dispatching.
2. **Stage any image first (if applicable)**: Follow **Image / vision file transfer** below if an image is part of the task.
3. **Dispatch in the cloud browser**: Open web Gemini (`https://gemini.google.com/`) in Muse's cloud browser to dispatch; do not open the user's Chrome (see `docs/browser.md`). Task content must be complete and self-contained: the cloud side cannot read the user's local filesystem directly, so never pass raw Windows paths (like `C:\Users\...`) or say "like last time."
4. **Confirm selectors match the selection**: Before sending, verify that the model and thinking level selectors in the chat UI actually match the chosen pair. A new chat may reset the selectors, so re-verify before every dispatch—do not assume the previous setting is still active. If they do not match, switch them back to the selected options before sending rather than silently submitting with a different level.
5. **Send the task and monitor progress**: Submit the prompt and upload any staged image. Web Gemini has no backend notification, so check the page actively—do not re-send the same task while generation is in progress:
   - **Regular / long tasks:** Set up **Muse's built-in recurring timer / scheduled loop (default: every 5 minutes)** to check generation status on the page and send detailed progress reports to the user. **Clear / cancel Muse's built-in timer as soon as generation finishes, errors out, or hits a quota/paywall prompt.**
   - **Simple test or short tasks:** If Muse judges the task is a quick test or short task, do **not** create a recurring timer; treat it as a **foreground priority task** and finish it directly.
6. **Report the result**: Report the complete reply and state the model and thinking level actually used. If the reply is incomplete or off-topic, follow up in the same chat to fill in the gaps—do not silently re-dispatch to another channel, and let the user decide what to do next based on the returned result.

## Image / vision file transfer

- **Image provided in chat:** If the user uploaded or pasted the image directly into chat, stage it in Muse's workspace and attach/upload it in the web Gemini chat in the cloud browser.
- **Image stored on the user's Windows PC:** The cloud browser cannot access paths on the Windows PC directly, so Muse must transfer the file first:
  1. Fetch the image from the PC via local Jupyter—for example, call `api_get(opener, cj, "/api/contents/<rel-path>?content=1")` from `jupyter/driver.py` (paths are relative to `RootDir`; Jupyter returns binary files with `format: "base64"`, so decode the `content` field with `base64.b64decode`) and write the bytes to a file in Muse's cloud workspace.
  2. Verify the staged file exists, is non-zero size, and is a supported image format (such as PNG, JPG, or WebP).
  3. Attach/upload that staged image file into web Gemini in the cloud browser together with a self-contained text prompt.
  4. Never paste a local Windows path in place of uploading the image, and never upload screenshots containing passwords, tokens, or API keys.

## When quota runs out, a paywall appears, or generation stalls

- **Paywall / Carbon / rate-limit / quota-exhausted dialog:** Close or dismiss it without clicking any upgrade or paid button. Clear Muse's built-in recurring timer (if active), report the exact state to the user, and ask whether they want to switch between free models (Neon ↔ Hydrogen), wait for quota reset, or use another channel (Muse local, AI Studio Playground, or `agy`). Only act once the user chooses.
- **Generation error or stall:** If the page throws an error or shows zero progress across consecutive checks (for example, frozen response stream or unanswered prompt after a reasonable wait), stop waiting, clear Muse's built-in recurring timer (if active), and report the exact page state to the user rather than silently retrying or switching channels.

## Self-check / acceptance

- Asked for model (Hydrogen / Neon) and thinking level (Low / Medium / High) before dispatching with the options listed directly, or confirmed the user already specified them for this run; did not select Carbon.
- Verified before dispatching that the selectors match the chosen options (re-verified when a new chat resets them).
- Any image on the user's PC was fetched via local Jupyter, verified non-zero, and uploaded into the cloud browser (no raw Windows paths, no secrets).
- Used Muse's 5-minute built-in recurring check loop with detailed progress reports for long tasks and cleared the timer upon completion/failure/quota stop (or handled quick/short tasks in foreground without a timer).
- Returned the complete reply (and handled any paywall/quota/stall prompt without auto-switching channels).
- Smoke test: the dispatch flow is considered verified only when asking for model and thinking level, confirming selectors match the selection, and returning the complete reply all pass.
