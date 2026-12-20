# call-ai-studio — Dispatch Chat Tasks to AI Studio Playground

> **Headless-only local execution:** Any command Muse runs on the user's Windows PC (checks, diagnostics, repairs, dispatches) must run strictly headless (no visible PowerShell/console window; this is about local execution, not headless browsers) - Python `subprocess` with `creationflags=subprocess.CREATE_NO_WINDOW`; PowerShell with `-NoProfile -WindowStyle Hidden` combined with `CREATE_NO_WINDOW` (kernel subprocess) or WMI `ShowWindow = [uint16]0` (`-WindowStyle Hidden` alone still flashes a window); WMI launches with both `Win32_ProcessStartup` `ShowWindow = [uint16]0` and `-WindowStyle Hidden`. Never pop a PowerShell/console window on the user's desktop. Full rule: `docs/setup-muse-local.md` (Headless-only execution rule).

## When to use

- Text-only chat tasks: Q&A, discussion, writing, analysis, or reviewing code snippets for feedback. Uses AI Studio Playground chat without building an app.
- When NOT to use this skill: building an app or full project (that uses AI Studio Build, which has a different workflow and is not covered here); tasks needing local files (Muse handles those directly via local Jupyter, since the cloud side does not have the user's files); coding tasks the user chooses to dispatch to agy (see `call-agy`).

## Reporting to the user

Follow these instructions strictly, but do not recite them: in progress and final reports, say only what happened, what it means for the user, and anything needing their attention or decision, in plain language. Never say you acted "because/per/according to" a named rule, skill, or doc section, and do not explain which rule required a step. Unless the user asks for more detail, leave out programming jargon and internal evidence (hashes, filenames, PIDs, exit codes, segment/PASS counts, log tails) — still collect and verify that evidence internally before reporting. If something is blocked or needs consent, explain plainly what is blocked, the effect or risk, and what you need from them, without citing the rule behind it. Only if the user asks why/how or asks for more detail do you explain further (rule references only if they ask about the rules themselves). Plain does not mean terse: give the complete picture in plain words -- the result, what it means for the user, and the next step -- without programming jargon or citing rules. Explain the underlying reason only when the user follows up asking why; until then, state the outcome and what happens next, and expand on request.

Here that means: the complete reply the user asked for (that content is the result, not jargon), plus plainly anything blocked or needing their decision.

## Inputs

- Task content: a complete, self-contained description. The cloud side has none of the user's files, paths, or context—include any needed data directly in the prompt rather than telling it to read local files.
- Whether the user has already specified the model and thinking level for this run (if already specified, do not ask again).
- The cloud browser is signed in to AI Studio, with the sign-in state saved in the cloud browser. If not signed in or sign-in expired, use the credentials saved via the chat password card to sign in again in the cloud browser (ask the user to assist with 2-step verification (2FA)), or re-run `call-init`; do not open the user's local Chrome instead (see the login-expiration checklist in `docs/quota-routing.md`).

## Required procedure

### Pre-check `models.md`, then ask for model and thinking level

**Always read cloud-workspace `models.md` first (even if the user already specified a model/thinking level for this run):**
- Confirm `models.md` (same directory as `driver.py`'s `config.json`) exists, is readable, and is not stale (not predating a plan/account/billing change, live menu matches, and AI Studio is not marked `"not updated"` / `"not tested"` from a partial run); otherwise stop and remind the user to re-run `call-init` instead of guessing.
- Confirm AI Studio is marked **enabled** in `models.md`, note the recorded Google account label (and `/u/<n>` index if applicable), recorded billing mode (and key/project label if own key/paid project), and recorded Run-settings defaults.
- Verify any pre-specified model is an available non-Flash mainstream chat model under the recorded billing mode (if locked/unavailable/non-chat/Flash, stop and report).

**Skip asking only if the user already specified an eligible model and thinking level for this run**; otherwise ask first and list the mainstream Gemini LLM chat models and per-model thinking levels from `models.md` directly for them to pick, rather than asking an open-ended question and waiting. Example only (checked 2026-12-20 on one account); actual availability depends on the user's subscription tier/billing mode and comes from the `call-init` model inventory check. If the live menu differs from this example, the live check wins.

Example mainstream Gemini LLM chat models (always follow the live Playground menu on the page if items change; if a chosen model is missing, report the live list and ask again):

- `Gemini Neon` (`Low / Medium / High / Extra High`), `Gemini Helium` (`Minimal / Low / Medium / High / Extra High`), `Gemini Hydrogen` (`Low / Medium / High / Extra High`), `Gemini Carbon` (Paid: `Low / Medium / High`, caps at `High` — selectable only when `models.md` records it available under the user's billing setup)
- Other mainstream chat models shown in the live menu may be listed from `models.md`, except Flash models: do not use Flash models for dispatch.

- **Do NOT list or pick non-chat models** (Image, Video, Music, Embedding, or Robotics).
- **`Gemini Carbon` and any model marked `Paid` are selectable only when `models.md` records them as available under the user's billing setup.** Never newly link a paid key or enable billing to unlock them without the user's explicit consent.
- **Thinking level (under Run settings):** per model as recorded in `models.md` (example: Neon/Hydrogen `Low`–`Extra High`, Helium `Minimal`–`Extra High`, Carbon Paid `Low`–`High`). Default routing preference (user may override): model strength order Carbon > Neon > Helium > Hydrogen > Flash; within agy, Neon xhigh ranks above Orchestrator Neon. Do not use Flash models for dispatch.

AI Studio's models and levels differ from both `agy` and web Gemini; never copy options from one to another.

### Dispatch steps (do not skip steps)

1. **Ask for model and thinking level**: List the mainstream Gemini LLM chat options and thinking levels above, and wait until the user picks them and confirms the complete task content before proceeding. Do not send before the user has finished explaining.
2. **Open Playground**: Open a new chat on the AI Studio Playground page in the cloud browser (`https://aistudio.google.com/prompts/new_chat`); do not open the user's Chrome (see `docs/browser.md`).
3. **Check billing mode first**: the API key status must match the billing mode recorded in `models.md` (subscription quota = "No API key selected"; or the user's own key/project). If it differs, or the page asks to link a paid key / set up billing: stop and report; do not click paid options.
4. **Select model and thinking level**: In Run settings, choose the user-specified model, set Thinking level to the specified level, and verify both are displayed correctly on screen. Settings are stored per browser and can also reset (for example, back to High), so verify them on every dispatch rather than assuming the previous setting is still active. If the specified model is missing from the menu, stop, report the live menu list from the page, and ask the user again—do not substitute another model on your own.
5. **Check System instructions on the Playground page (conditional overwrite)**: Click the **System instructions** card below the model card in Run settings and inspect whether any content is already filled in (settings in local storage can reset, so always check before dispatching):
   - **Empty:** Write the repo's required chat-only, no-app text below directly and verify it persists.
   - **Already matches the repo's required text:** Leave it as-is.
   - **Already contains other custom text:** **Do NOT overwrite silently.** Tell the user what is currently in System instructions, explain that this repo requires changing System instructions to the chat-only, no-app rule below, and ask whether to overwrite their existing setting; only replace it after they confirm.

   > You are a conversational assistant. Reply in text only, in the same language as the user's message. Do not build an app, do not output a complete project or multi-file code, and do not assume the result will be deployed or executed. Answer what the user asks, completely; do not truncate lists, code, or data. If code is needed, give only the necessary snippet and explain what it does. If something is ambiguous, state your assumption and answer anyway, and put any open questions at the end. If you are unsure, say so plainly. Do not invent numbers, sources, or links, and do not claim to have browsed, run code, or checked files unless you actually did.

6. **Send the task**: Paste the task content into the prompt and submit. Put only the task itself in the prompt; do not write operational details like model, quota, or billing for the model to read. Never paste passwords, tokens, or API keys.
7. **Monitor progress**: AI Studio has no backend notification, so check the page actively—do not re-send the same prompt:
   - **Regular / long tasks:** Set up **Muse's built-in recurring timer / scheduled loop (default: every 5 minutes)** to check Playground progress and send plain-language progress reports to the user. **Clear / cancel Muse's built-in timer immediately when generation finishes, errors out, or hits a quota/billing prompt.**
   - **Simple test or short tasks:** If Muse judges the task is a quick test or short task, do **not** create a recurring timer; treat it as a **foreground priority task** and finish it directly.
8. **Report back**: Bring the complete reply back to the user, along with the model, thinking level, and billing/quota status actually used. If the reply is incomplete or off-topic, ask a follow-up in the same chat first; if it still fails, report back to the user rather than switching to another quota pool on your own.

## When quota runs out, a billing prompt appears, or generation stalls

- If an upgrade or Link API key dialog pops up: close it directly without clicking any link or upgrade option. Clear Muse's built-in recurring timer (if active), report to the user, and ask whether they want to switch models (list the mainstream Gemini LLM options), wait for quota to reset, or use another channel (Muse handling it directly, `agy`, or web Gemini). Only proceed once the user chooses.
- Never select a paid key, choose a paid project, or enable billing just to continue dispatching.
- If the page errors out or generation freezes with no progress across consecutive checks: stop, clear Muse's built-in recurring timer (if active), and report the exact page state to the user rather than silently retrying or switching channels.

## Self-check / acceptance

- Asked for model (mainstream Gemini LLM chat models only) and per-model thinking level (example: Helium from Minimal) before dispatching, or confirmed the user already specified them for this run; Carbon/Paid selected only if recorded available in `models.md`; no non-chat or Flash models.
- Verified billing mode matched `models.md` before submitting, and did not click any billing link or upgrade button.
- Verified on the page that model and Thinking level match the user's selection.
- Inspected System instructions on the Playground page: wrote the chat-only default directly only when empty, kept it when matching, and asked the user before overwriting any existing custom text.
- Used Muse's 5-minute built-in recurring check loop with plain-language progress reports for long tasks and cleared the timer upon completion/failure/quota stop (or handled quick/short tasks in foreground without a timer).
- Returned the complete reply along with model, thinking level, and quota status.

## More failure routes

- **Stall limit:** If two consecutive 5-minute checks show no new output or progress, save any partial reply, stop waiting without refreshing or re-sending first, and ask the user whether to keep waiting, follow up in the same chat, or switch channels. Re-sending can double-charge quota.
- **Safety block / No Content / truncation:** Preserve the exact notice and partial text. Do not retry the identical prompt repeatedly and do not change safety settings without user approval. Rephrase or split once only if the user agrees; otherwise stop and ask about switching channels.
- **Wrong account:** Before asking for a model, confirm this channel is enabled in `models.md` and the signed-in account label matches the recorded label. A successful login under the wrong account uses the wrong quota and history; stop and ask.
- **Sign-in trouble mid-dispatch:** If stored credentials are rejected, or CAPTCHA/consent/account-chooser appears, stop after one attempt, clear the timer, and follow call-init's account and sign-in fallbacks. Never retry the same password repeatedly.
- **Text-only scope:** Do not upload local PC files or image attachments here; for vision/image reading, use `call-gemini-web` instead.
- **Model vanished:** If the chosen model is missing, greyed out, or renamed in the live Playground menu, stop, report the live selector state, re-ask, and update `models.md`. Never substitute silently.
- **Sensitive data:** Redact secrets and unnecessary personal/company data from prompts; ask the user before sending anything sensitive to a cloud channel.
- **Complete capture:** For long replies, scroll to the end and confirm nothing is truncated before reporting; do not forward a partial reply as complete.
- **Run-settings drift:** Also verify max output tokens, safety settings, and tools/structured-output toggles match the defaults recorded in `models.md`. Report differences and ask before changing them; never lower safety settings silently to force a reply.
- **Own key / paid project:** If `models.md` records the user's own key or paid project, confirm the active key/project label matches `models.md` and ask the user to confirm their billing balance / spend-cap status in Google Cloud Billing or AI Studio API settings before a long dispatch (Playground's chat UI does not display remaining balance). On 402, depleted prepay, revoked/restricted key, or spend-cap errors, stop and ask. Never top up, enable auto-reload, or raise caps yourself.
