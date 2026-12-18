# Dispatching to web Gemini (call-gemini-web)

This document explains how to dispatch tasks to web Gemini: asking for model + thinking level before dispatching, verifying the selector every time, transferring images from the PC when needed, monitoring progress, and handling quota limits without switching channels automatically.

## Prerequisites / inputs

- Task content: self-contained prompt (plus any image if vision is needed). Tasks requiring local filesystem work directly on the PC stay with Muse via local Jupyter.
- Whether the user has already specified the model and thinking level for this task (if specified, do not ask again).
- The cloud browser is signed in to web Gemini, with the login state saved in the cloud browser's default profile.

## Steps / rules / output

### Dispatch procedure

1. **Ask for model + thinking level**: Skip if already directly specified by the user for this task; otherwise ask first and **list the options directly for them to choose** (do not ask an open question and wait). Tiers are as follows and must not be copied from agy or AI Studio:
   - Models: Hydrogen / Neon (Carbon is paywalled and **not selectable**)
   - Thinking level: Low / Medium / High (3 tiers)
2. **Respect the user's channel choice**: Because the user chose web Gemini intentionally and judges reply quality themselves, do not decide the task is "too hard" or push to escalate to another model. Return the complete reply (following up in the same chat if needed) and let the user decide what to do next.
3. **Stage images if needed**: If the image is on the user's Windows PC, fetch it via local Jupyter—for example, call `api_get(opener, cj, "/api/contents/<rel-path>?content=1")` from `jupyter/driver.py` (paths are relative to `RootDir`; decode the base64 `content` field into bytes) into Muse's cloud workspace, verify it is non-zero and a valid image format, and upload it in the cloud browser (never pass a raw Windows file path as text, and never upload screenshots containing secrets).
4. **Dispatch in the cloud browser**: Open web Gemini (`https://gemini.google.com/`) in the cloud browser to dispatch; do not open the user's Chrome (see [browser.md](browser.md)).
5. **Confirm the selectors match what was chosen**: Before submitting, verify that the chat UI's model and thinking level selectors match the chosen combination. New chats may reset the selectors, so verify them again before every dispatch rather than assuming the previous setting persisted.
6. **Monitor progress**: For regular/long tasks, set up Muse's built-in recurring timer (default every 5 minutes) to check the page and send detailed progress reports to the user, then clear the timer as soon as generation finishes, errors out, or hits a quota prompt. For simple test or short tasks, handle them in foreground without a timer.
7. **Report results**: Report the complete reply, model, and thinking level once the dispatch finishes.

### When quota runs out, a paywall appears, or generation stalls

- If a paywall, Carbon upgrade dialog, or rate-limit/quota-exhausted notice appears: dismiss it without clicking any paid/upgrade button, clear any running Muse timer, report to the user, and ask whether to switch free models (Neon ↔ Hydrogen), wait for quota reset, or use another channel (Muse local, AI Studio Playground, or `agy`).
- If generation errors out or freezes across consecutive checks: stop, clear any running Muse timer, and report the exact page state rather than silently retrying or switching channels.

## Self-check / acceptance

- Asked for model (Hydrogen / Neon) + thinking level (Low / Medium / High) before dispatching and listed the options directly, or confirmed the user already directly specified them for this task; did not select Carbon.
- Confirmed before dispatching that the selectors match the chosen settings (re-checked when a new chat resets them).
- Any PC image was transferred via local Jupyter, verified non-zero, and uploaded into the cloud browser (no raw Windows paths, no secrets).
- Used Muse's 5-minute recurring check loop for long tasks and cleared the timer when done (or ran short tasks in foreground without a timer).
- Returned the complete reply and handled any quota/stall prompt without auto-switching channels.
- Smoke test: asking for model + thinking level, selectors matching what was chosen, and returning the complete reply -- all three must pass for the dispatch procedure to be verified.
