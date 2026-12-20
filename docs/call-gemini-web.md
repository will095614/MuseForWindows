# Dispatching to web Gemini (call-gemini-web)

This document explains how to dispatch tasks to web Gemini: asking for model + thinking level before dispatching, verifying the selector every time, transferring images from the PC when needed, monitoring progress, and handling quota limits without switching channels automatically.

## Prerequisites / inputs

- Task content: self-contained prompt (plus any image if vision is needed). Tasks requiring local filesystem work directly on the PC stay with Muse via local Jupyter.
- Whether the user has already specified the model and thinking level for this task (if specified, do not ask again).
- The cloud browser is signed in to web Gemini, with the login state saved in the cloud browser's default profile.

## Steps / rules / output

### Dispatch procedure

1. **Pre-check `models.md`, then ask for model + thinking level**:
   - **Always read cloud-workspace `models.md` first (even if the user already specified a model/thinking level for this task):** confirm `models.md` (same directory as `driver.py`'s `config.json`) exists, is readable, and is not stale (not predating an account/plan change, live menu matches, and web Gemini is not marked `"not updated"` / `"not tested"` from a partial run); otherwise stop and remind the user to re-run `call-init` instead of guessing. Confirm web Gemini is marked **enabled**, note the recorded Google account label (and `/u/<n>` index if multiple accounts share the cloud browser profile), and verify any pre-specified model is unlocked and not Flash.
   - **Skip asking only if the user already directly specified an eligible model/mode (and thinking level, unless choosing a mode with no thinking choice such as `Auto`) for this task**; otherwise ask first and **list the options directly from `models.md` for them to choose** (do not ask an open question and wait). Tiers must not be copied from agy or AI Studio:
   - Example only (checked 2026-12-20 on one account); actual availability depends on the user's subscription tier and comes from the `call-init` model inventory check. If the live menu differs from this example, the live check wins.
   - Example model modes: Auto / Helium / Neon (Carbon may be locked behind a higher tier on some accounts; if the selector shows it unlocked, it is selectable). Default routing preference (user may override): model strength order Carbon > Neon > Helium > Hydrogen > Flash; within agy, Neon xhigh ranks above Orchestrator Neon. Do not use Flash models for dispatch.
   - Example thinking levels (per mode from `models.md`): Low / Medium / High for modes that offer a thinking choice; **`Auto` has no thinking choice** (do not ask for a thinking tier when the user selects `Auto`).
2. **Respect the user's channel choice**: Because the user chose web Gemini intentionally and judges reply quality themselves, do not decide the task is "too hard" or push to escalate to another model. Return the complete reply (following up in the same chat if needed) and let the user decide what to do next.
3. **Stage images if needed**: If the image is on the user's Windows PC, fetch it via local Jupyter—for example, call `api_get(opener, cj, "/api/contents/<rel-path>?content=1")` from `jupyter/driver.py` (`api_get` URL-encodes each path segment itself, so raw filenames with spaces or non-ASCII characters are fine) (paths are relative to `RootDir`; decode the base64 `content` field into bytes) into Muse's cloud workspace, verify it is non-zero and a valid image format, and upload it in the cloud browser (never pass a raw Windows file path as text, and never upload screenshots containing secrets).
4. **Dispatch in the cloud browser**: Open web Gemini (`https://gemini.google.com/`) in the cloud browser to dispatch; do not open the user's Chrome (see [browser.md](browser.md)).
5. **Confirm the selectors match what was chosen**: Before submitting, verify that the chat UI's model and thinking level selectors match the chosen combination. New chats may reset the selectors, so verify them again before every dispatch rather than assuming the previous setting persisted.
6. **Monitor progress**: For regular/long tasks, set up Muse's built-in recurring timer (default every 5 minutes) to check the page and send plain-language progress reports to the user, then clear the timer as soon as generation finishes, errors out, or hits a quota prompt. For simple test or short tasks, handle them in foreground without a timer.
7. **Report results**: Report the complete reply, model, and thinking level once the dispatch finishes.

### When quota runs out, a paywall appears, or generation stalls

- If a paywall, Carbon upgrade dialog, or rate-limit/quota-exhausted notice appears: dismiss it without clicking any paid/upgrade button, clear any running Muse timer, report to the user, and ask whether to switch to another model recorded available for this channel in `models.md`, wait for quota reset, or use another channel (Muse local, AI Studio Playground, or `agy`).
- If generation errors out or freezes across consecutive checks: stop, clear any running Muse timer, and report the exact page state rather than silently retrying or switching channels.

## Self-check / acceptance

- Read cloud-workspace `models.md`, asked for model/mode + thinking level before dispatching and listed the options directly, or confirmed the user already directly specified them for this task; did not select a locked/paid or Flash model.
- Confirmed before dispatching that the selectors match the chosen settings (re-checked when a new chat resets them).
- Any PC image was transferred via local Jupyter, verified non-zero, and uploaded into the cloud browser (no raw Windows paths, no secrets).
- Used Muse's 5-minute recurring check loop for long tasks and cleared the timer when done (or ran short tasks in foreground without a timer).
- Returned the complete reply and handled any quota/stall prompt without auto-switching channels.
- Smoke test: asking for model + thinking level, selectors matching what was chosen, and returning the complete reply -- all three must pass for the dispatch procedure to be verified.

## More failure routes

- **Stall limit:** If two consecutive 5-minute checks show no new output or progress, save any partial reply, stop waiting without refreshing or re-sending first, and ask the user whether to keep waiting, follow up in the same chat, or switch channels. Re-sending can double-charge quota.
- **Safety block / No Content / truncation:** Preserve the exact notice and partial text. Do not retry the identical prompt repeatedly and do not change safety settings without user approval. Rephrase or split once only if the user agrees; otherwise stop and ask about switching channels.
- **Wrong account:** Before asking for a model, confirm this channel is enabled in `models.md` and the signed-in account label matches the recorded label. A successful login under the wrong account uses the wrong quota and history; stop and ask.
- **Sign-in trouble mid-dispatch:** If stored credentials are rejected, or CAPTCHA/consent/account-chooser appears, stop after one attempt, clear the timer, and follow call-init's account and sign-in fallbacks. Never retry the same password repeatedly.
- **Attachments:** Check count/size limits and confirm the thumbnail is actually attached before sending. If upload stalls or the model cannot see the file, stop, shrink/split, and ask before deleting any history to free upload storage.
- **Model vanished:** If the chosen model is missing, greyed out, renamed, or Auto does not disclose the actual model, stop, report the live selector state, re-ask, and update `models.md`. Never substitute silently.
- **Sensitive data:** Redact secrets and unnecessary personal/company data from prompts and images; ask the user before sending anything sensitive to a cloud channel.
- **Complete capture:** For long replies, scroll to the end and confirm nothing is truncated before reporting; do not forward a partial reply as complete.
