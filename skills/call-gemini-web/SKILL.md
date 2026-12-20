# call-gemini-web — Dispatch Tasks to Web Gemini

> **Headless-only local execution:** Any command Muse runs on the user's Windows PC (checks, diagnostics, repairs, dispatches) must run strictly headless (no visible PowerShell/console window; this is about local execution, not headless browsers) - Python `subprocess` with `creationflags=subprocess.CREATE_NO_WINDOW`; PowerShell with `-NoProfile -WindowStyle Hidden` combined with `CREATE_NO_WINDOW` (kernel subprocess) or WMI `ShowWindow = [uint16]0` (`-WindowStyle Hidden` alone still flashes a window); WMI launches with both `Win32_ProcessStartup` `ShowWindow = [uint16]0` and `-WindowStyle Hidden`. Never pop a PowerShell/console window on the user's desktop. Full rule: `docs/setup-muse-local.md` (Headless-only execution rule).

## When to use

Use this when the user wants to dispatch a task to web Gemini (for example, quick Q&A, tasks without local-file dependencies, or image understanding). Tasks that require reading/editing local files directly on the Windows PC stay with Muse via local Jupyter (see the guide in `docs/setup-muse-local.md`), except when reading an image from the PC to upload into web Gemini. Because the user chose web Gemini intentionally and judges reply quality themselves, do not second-guess whether a task is "too hard" or suggest/force changing models mid-flow.

## Reporting to the user

Follow these instructions strictly, but do not recite them: in progress and final reports, say only what happened, what it means for the user, and anything needing their attention or decision, in plain language. Never say you acted "because/per/according to" a named rule, skill, or doc section, and do not explain which rule required a step. Unless the user asks for more detail, leave out programming jargon and internal evidence (hashes, filenames, PIDs, exit codes, segment/PASS counts, log tails) — still collect and verify that evidence internally before reporting. If something is blocked or needs consent, explain plainly what is blocked, the effect or risk, and what you need from them, without citing the rule behind it. Only if the user asks why/how or asks for more detail do you explain further (rule references only if they ask about the rules themselves). Plain does not mean terse: give the complete picture in plain words -- the result, what it means for the user, and the next step -- without programming jargon or citing rules. Explain the underlying reason only when the user follows up asking why; until then, state the outcome and what happens next, and expand on request.

Here that means: the complete reply the user asked for (that content is the result, not jargon), plus plainly anything blocked or needing their decision.

## Inputs

- Task content: self-contained prompt (plus any image if vision is needed).
- Whether the user has already specified the model and thinking level for this run (if already specified, do not ask again).
- The cloud browser is signed in to web Gemini, with the sign-in state saved in the cloud browser's default profile. If not signed in or sign-in expired, use the credentials saved via the chat password card to sign in again in the cloud browser (ask the user to assist with 2-step verification (2FA)), or re-run `call-init`; do not open the user's local Chrome instead (see the login-expiration checklist in `docs/quota-routing.md`).

## Required procedure

1. **Pre-check `models.md`, then ask for model and thinking level**:
   - **Always read cloud-workspace `models.md` first (even if the user already specified a model/thinking level for this run):** confirm `models.md` (same directory as `driver.py`'s `config.json`) exists, is readable, and is not stale (not predating a plan/account change, live menu matches, and web Gemini is not marked `"not updated"` / `"not tested"` from a partial run); otherwise stop and remind the user to re-run `call-init` instead of guessing. Confirm web Gemini is marked **enabled**, note the recorded Google account label (and `/u/<n>` index if multiple accounts share the cloud browser profile), and verify any pre-specified model is unlocked and not Flash (stop and report if locked/Flash).
   - **Skip asking only if the user already specified an eligible model/mode (and thinking level, unless choosing a mode with no thinking choice such as `Auto`) for this run**; otherwise ask first **and list the options directly from `models.md` for them to pick** (do not just ask once and wait). Never copy levels from agy or AI Studio:
   - Example only (checked 2026-12-20 on one account); actual availability depends on the user's subscription tier and comes from the `call-init` model inventory check. If the live menu differs from this example, the live check wins.
   - Example model modes: Auto / Helium / Neon (Carbon may be locked on some accounts; unlocked means selectable). Default routing preference (user may override): model strength order Carbon > Neon > Helium > Hydrogen > Flash; within agy, Neon xhigh ranks above Orchestrator Neon. Do not use Flash models for dispatch.
   - Example thinking levels (per mode from `models.md`): Low / Medium / High for modes that offer a thinking choice; **`Auto` has no thinking choice** (do not ask for a thinking tier when the user chooses `Auto`).
   Wait until the user chooses and the task content is complete before dispatching.
2. **Stage any image first (if applicable)**: Follow **Image / vision file transfer** below if an image is part of the task.
3. **Dispatch in the cloud browser**: Open web Gemini (`https://gemini.google.com/`) in Muse's cloud browser to dispatch; do not open the user's Chrome (see `docs/browser.md`). Task content must be complete and self-contained: the cloud side cannot read the user's local filesystem directly, so never pass raw Windows paths (like `C:\Users\...`) or say "like last time."
4. **Confirm selectors match the selection**: Before sending, verify that the model and thinking level selectors in the chat UI actually match the chosen pair. A new chat may reset the selectors, so re-verify before every dispatch—do not assume the previous setting is still active. If they do not match, switch them back to the selected options before sending rather than silently submitting with a different level.
5. **Send the task and monitor progress**: Submit the prompt and upload any staged image. Web Gemini has no backend notification, so check the page actively—do not re-send the same task while generation is in progress:
   - **Regular / long tasks:** Set up **Muse's built-in recurring timer / scheduled loop (default: every 5 minutes)** to check generation status on the page and send plain-language progress reports to the user. **Clear / cancel Muse's built-in timer as soon as generation finishes, errors out, or hits a quota/paywall prompt.**
   - **Simple test or short tasks:** If Muse judges the task is a quick test or short task, do **not** create a recurring timer; treat it as a **foreground priority task** and finish it directly.
6. **Report the result**: Report the complete reply and state the model and thinking level actually used. If the reply is incomplete or off-topic, follow up in the same chat to fill in the gaps—do not silently re-dispatch to another channel, and let the user decide what to do next based on the returned result.

## Image / vision file transfer

- **Image provided in chat:** If the user uploaded or pasted the image directly into chat, stage it in Muse's workspace and attach/upload it in the web Gemini chat in the cloud browser.
- **Image stored on the user's Windows PC:** The cloud browser cannot access paths on the Windows PC directly, so Muse must transfer the file first:
  1. Fetch the image from the PC via local Jupyter—for example, call `api_get(opener, cj, "/api/contents/<rel-path>?content=1")` from `jupyter/driver.py` (`api_get` URL-encodes each path segment itself, so raw filenames with spaces or non-ASCII characters are fine) (paths are relative to `RootDir`; Jupyter returns binary files with `format: "base64"`, so decode the `content` field with `base64.b64decode`) and write the bytes to a file in Muse's cloud workspace.
  2. Verify the staged file exists, is non-zero size, and is a supported image format (such as PNG, JPG, or WebP).
  3. Attach/upload that staged image file into web Gemini in the cloud browser together with a self-contained text prompt.
  4. Never paste a local Windows path in place of uploading the image, and never upload screenshots containing passwords, tokens, or API keys.

## When quota runs out, a paywall appears, or generation stalls

- **Paywall / Carbon / rate-limit / quota-exhausted dialog:** Close or dismiss it without clicking any upgrade or paid button. Clear Muse's built-in recurring timer (if active), report the exact state to the user, and ask whether they want to switch to another model recorded available for this channel in `models.md`, wait for quota reset, or use another channel (Muse local, AI Studio Playground, or `agy`). Only act once the user chooses.
- **Generation error or stall:** If the page throws an error or shows zero progress across consecutive checks (for example, frozen response stream or unanswered prompt after a reasonable wait), stop waiting, clear Muse's built-in recurring timer (if active), and report the exact page state to the user rather than silently retrying or switching channels.

## Self-check / acceptance

- Read cloud-workspace `models.md` and asked for model/mode and thinking level before dispatching with the options listed directly, or confirmed the user already specified them for this run; did not select a locked/paid model or a Flash model.
- Verified before dispatching that the selectors match the chosen options (re-verified when a new chat resets them).
- Any image on the user's PC was fetched via local Jupyter, verified non-zero, and uploaded into the cloud browser (no raw Windows paths, no secrets).
- Used Muse's 5-minute built-in recurring check loop with plain-language progress reports for long tasks and cleared the timer upon completion/failure/quota stop (or handled quick/short tasks in foreground without a timer).
- Returned the complete reply (and handled any paywall/quota/stall prompt without auto-switching channels).
- Smoke test: the dispatch flow is considered verified only when asking for model and thinking level, confirming selectors match the selection, and returning the complete reply all pass.

## More failure routes

- **Stall limit:** If two consecutive 5-minute checks show no new output or progress, save any partial reply, stop waiting without refreshing or re-sending first, and ask the user whether to keep waiting, follow up in the same chat, or switch channels. Re-sending can double-charge quota.
- **Safety block / No Content / truncation:** Preserve the exact notice and partial text. Do not retry the identical prompt repeatedly and do not change safety settings without user approval. Rephrase or split once only if the user agrees; otherwise stop and ask about switching channels.
- **Wrong account:** Before asking for a model, confirm this channel is enabled in `models.md` and the signed-in account label matches the recorded label. A successful login under the wrong account uses the wrong quota and history; stop and ask.
- **Sign-in trouble mid-dispatch:** If stored credentials are rejected, or CAPTCHA/consent/account-chooser appears, stop after one attempt, clear the timer, and follow call-init's account and sign-in fallbacks. Never retry the same password repeatedly.
- **Attachments:** Check count/size limits and confirm the thumbnail is actually attached before sending. If upload stalls or the model cannot see the file, stop, shrink/split, and ask before deleting any history to free upload storage.
- **Model vanished:** If the chosen model is missing, greyed out, renamed, or Auto does not disclose the actual model, stop, report the live selector state, re-ask, and update `models.md`. Never substitute silently.
- **Sensitive data:** Redact secrets and unnecessary personal/company data from prompts and images; ask the user before sending anything sensitive to a cloud channel.
- **Complete capture:** For long replies, scroll to the end and confirm nothing is truncated before reporting; do not forward a partial reply as complete.
