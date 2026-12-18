# call-init — Initialize All Call Skills (Clear Login Walls First)

## When to use

Run once after installation before the first dispatch; run again after switching PCs or changing the cloud browser profile; also run this when a dispatch gets stuck on a login wall or permission prompt.

Purpose: walk through every login wall and permission prompt that the three call skills (`call-agy`, `call-gemini-web`, `call-ai-studio`) will encounter while there is no task pressure. Sign-in states and permission choices remain stored in their respective places (agy credentials on the PC; web Gemini and AI Studio sign-ins inside the cloud browser profile), so actual dispatches later will not stall mid-run on sign-in or consent prompts.

## Inputs

- User present in person: credentials are entered via the chat password card (secure input; Muse cannot see the password content), and Muse uses the stored credentials to sign in inside the cloud browser. The cloud browser is separate from the browser on the user's PC and does not share sign-in state, so signing in once on the cloud side is required; 2-step verification (2FA) is expected and requires the user's assistance to confirm.
- The cloud browser is open and ready (both web Gemini and AI Studio run in the cloud browser; see `docs/browser.md`).
- The local bridge is connected (the agy check runs on the PC via local Jupyter; see `docs/setup-muse-local.md`).

## Required procedure

Go through all three dispatch channels in order. For each channel, follow the cycle: "check → handle cloud sign-in via password card credentials; if credentials are missing or 2-step verification (2FA) / a permission prompt / local agy sign-in is needed, stop and ask the user to assist → re-test." One blocked channel does not block the others—finish all channels that can pass first, then report them together at the end.

### 1. agy (local CLI)

1. Run `agy --version` and `agy models` strictly headless on the PC via local Jupyter (`subprocess` with `creationflags=subprocess.CREATE_NO_WINDOW`, no visible PowerShell/console pop-ups).
2. If both produce normal output and the model list can be read, this channel passes.
3. If the `agy` command is not found: install Antigravity CLI according to Prerequisites / inputs in `docs/install-steps.md`, then re-test. Note that right after installation, an already-running Jupyter process inherits the old PATH and may still fail to find `agy`; in that case, run it via its full path `%LOCALAPPDATA%\agy\bin\agy.exe` or restart Tray / Jupyter and re-test instead of assuming the install failed.
4. If it reports sign-in expired / invalid credentials: stop and ask the user to run `agy` interactively on the PC to sign in again (see credential expiration recovery in `docs/call-agy.md`), then re-test `agy models` once sign-in finishes.
5. Do not dispatch an actual task here or consume quota; being able to read `agy models` proves sign-in and credentials are alive.

### 2. Web Gemini (cloud browser)

1. Open web Gemini (`https://gemini.google.com/`) in the cloud browser; do not open the user's Chrome.
2. Verify it is signed in to the user's Google account. If not signed in or redirected to a sign-in page: first check that credentials are saved via the chat password card (if not saved, ask the user to enter them in the password card first), then have Muse sign in inside the cloud browser using the stored credentials; if 2-step verification (2FA) appears, stop and ask the user to confirm (verification code or phone prompt), then continue once passed. If a permission / consent prompt appears, explain clearly what the screen is granting permission for and stop so the user can click it themselves. After sign-in completes, refresh to confirm the chat UI loads.
3. Verify the model and thinking level selectors open and show Hydrogen / Neon and Low / Medium / High. Do not change the user's default selection.
4. Before sending, check the currently selected model: if it is Carbon (behind a paywall), do not send—stop, report it, and ask the user to switch to the free Hydrogen / Neon option before re-testing. Only if it is not Carbon, send one minimal test message (for example, "Reply OK") and treat it as a foreground short test task (no recurring timer needed; wait actively in foreground and report failure/stall if the page errors out or produces no reply after a reasonable wait such as 2–3 minutes). Use whatever model is currently on the selector without asking for model/tier first—this is an initialization test, not a task dispatch. Note the model and thinking level actually used when reporting back.
5. Leaving the test chat is fine; do not delete the user's other chats.

### 3. AI Studio Playground (cloud browser)

1. Open AI Studio Playground (`https://aistudio.google.com/prompts/new_chat`) in the cloud browser; do not open the user's Chrome.
2. Verify it is signed in to the user's Google account. If not signed in or redirected to a sign-in page: same as in the previous section, sign in inside the cloud browser using credentials saved via the password card, ask the user to assist with 2-step verification (2FA), explain any permission / consent prompt clearly and let the user click it themselves, then refresh to confirm Playground loads.
3. Check free quota: the API key status must be **No API key selected**. If a key or project is already selected, or the page asks to link a paid key / set up billing: stop and report it; do not click or select a paid option to continue (see `skills/call-ai-studio/SKILL.md`).
4. Verify the model menu opens and Thinking level (Low / Medium / High / Extra High) is visible. Do not change the user's default model or thinking level. Open the **System instructions** panel on the Playground page and inspect whether any content is already filled in:
   - **Empty:** Write the repo's required chat-only, no-app System instructions directly (see the exact English text in `skills/call-ai-studio/SKILL.md`) and verify the text persists.
   - **Already matches the repo's required text:** Leave it as-is.
   - **Already contains different custom text:** **Do NOT overwrite silently.** Inform the user what is currently in System instructions, explain that this repo requires changing it to the chat-only, no-app rule, and ask whether to overwrite their existing setting; only replace it after they confirm.
   As noted in the panel, it is stored in the browser's local storage so later dispatches inherit it by default without rewriting it every time; however, settings can reset, so still verify it is present when dispatching.
5. Before sending, check the currently selected model: if it is Carbon or marked Paid, or is not a chat model (image / video / music / Embedding, etc.), do not send—stop, report it, and ask the user to switch to a free chat model before re-testing. Only after confirming it is a free chat model, send one minimal test message (for example, "Reply OK") as a foreground short test task (no recurring timer needed; wait actively in foreground and report failure/stall if the page errors out or produces no reply after 2–3 minutes). Use whatever model is currently in the menu without asking first—this is an initialization test, not a task dispatch. Note the model and thinking level actually used when reporting back.
6. If an upgrade / link paid key dialog pops up during generation: close it without clicking any buttons inside, and note in the report that this dialog was skipped and quota may be exhausted.

### 4. Report

Report all three dispatch channels one by one—do not just say "all done":

| Channel | Sign-in status | Test result | Remaining actions |
|---|---|---|---|
| agy | Signed in / Pending user sign-in | `agy models` readable / Failure reason | None / Action needed from user |
| Web Gemini | Signed in / Pending password card credentials / Pending 2-step verification (2FA) or permission prompt | Test message replied (Model: ..., Thinking: ...) / Failure reason | None / Action needed from user |
| AI Studio | Signed in / Pending password card credentials / Pending 2-step verification (2FA) or permission prompt | Test message replied (Model: ..., Thinking: ..., No API key selected, System instructions: applied / kept / overwritten with approval) / Failure reason | None / Action needed from user |

If any channel fails, state clearly which one, which step it is stuck on, and what the user needs to do; never claim a failing channel passed.

## Rules

- Always take credentials via the chat password card and have Muse sign in inside the cloud browser using the stored credentials; never ask the user to paste a password in chat, and never tell them to type their password into the cloud browser themselves. Ask the user to assist with 2-step verification (2FA) confirmation.
- The user clicks permission / consent prompts themselves. Muse first explains clearly what the screen is granting permission for, then waits for them to click.
- Do not ask for model/tier or consume regular task quota during the initialization test: one minimal message is enough. When actually dispatching tasks later, follow each call skill's rules for asking and set up Muse's built-in 5-minute recurring check loop for regular/long tasks (short test messages here run in foreground without a timer).
- Do not change the user's default model or thinking level just for testing. System instructions on the AI Studio Playground page may only be written directly when empty; if custom instructions already exist, ask the user before overwriting.
- In AI Studio, never select or link a paid key or select a paid project; stop and report as soon as you see Link a paid API key / Set up billing.
- All local checks Muse executes on the Windows PC (such as `agy --version` / `agy models`) must run strictly headless (`creationflags=subprocess.CREATE_NO_WINDOW` and `-NoProfile -WindowStyle Hidden` if PowerShell is invoked) so no console window flashes on the user's screen.
- If a later dispatch still stalls on sign-in: it is usually because sign-in expired—follow the login-expiration checklist in `docs/quota-routing.md`, or re-run this skill.

## Self-check / acceptance

- agy: `agy --version` and `agy models` ran on the PC and the results were reported.
- Web Gemini: cloud browser sign-in verified, selectors verified, foreground test message received a reply (or timed-out/failed state reported), and the actual model and thinking level were noted.
- AI Studio: cloud browser sign-in verified, No API key selected verified, model menu / Thinking level verified, System instructions checked on Playground (written directly if empty; asked user before overwriting any existing custom text) and verified present, foreground test message received a reply (or timed-out/failed state reported), and the actual model and thinking level were noted.
- The agy login wall was completed interactively by the user locally; the web Gemini and AI Studio login walls used password card credentials to sign in inside the cloud browser with user assistance for 2-step verification (2FA), permission / consent prompts were clearly explained and clicked by the user themselves, and no passwords appeared in chat.
- The report table lists all three channels individually, and any failing channel clearly states which step it is stuck on.
