# call-ai-studio — Dispatch Chat Tasks to AI Studio Playground

## When to use

- Text-only chat tasks: Q&A, discussion, writing, analysis, or reviewing code snippets for feedback. Uses AI Studio Playground chat without building an app.
- When NOT to use this skill: building an app or full project (that uses AI Studio Build, which has a different workflow and is not covered here); tasks needing local files (Muse handles those directly via local Jupyter, since the cloud side does not have the user's files); difficult coding tasks that modify a local project (dispatch to agy; see `call-agy`).

## Inputs

- Task content: a complete, self-contained description. The cloud side has none of the user's files, paths, or context—include any needed data directly in the prompt rather than telling it to read local files.
- Whether the user has already specified the model and thinking level for this run (if already specified, do not ask again).
- The cloud browser is signed in to AI Studio, with the sign-in state saved in the cloud browser. If not signed in or sign-in expired, use the credentials saved via the chat password card to sign in again in the cloud browser (ask the user to assist with 2-step verification (2FA)), or re-run `call-init`; do not open the user's local Chrome instead (see the login-expiration checklist in `docs/quota-routing.md`).

## Required procedure

### Ask before dispatching: mainstream Gemini LLM models and thinking levels

Skip asking if the user already specified them for this run; otherwise ask first and list the mainstream Gemini LLM chat models and thinking levels directly for them to pick, rather than asking an open-ended question and waiting.

Mainstream Gemini LLM chat models (always follow the live Playground menu on the page if items change; if a chosen model is missing, report the live list and ask again):

- `Gemini 4 Neon`, `Gemini 4 Hydrogen`, `Gemini 4 Aster`
- `Gemini 3.8 Flash`, `Gemini 3.5 Flash`, `Gemini 3.5 Flash Lite`
- `Gemini 3.1 Pro Preview`, `Gemini 3.1 Flash Lite`, `Gemini 3 Flash Preview`
- `Gemini 2.5 Pro`, `Gemini 2.5 Flash`, `Gemini 2.5 Flash Lite`
- (`Gemini Pro Latest`, `Gemini Flash Latest`, `Gemini Flash-Lite Latest` if shown in the menu)

- **Do NOT list or pick non-chat models** (Image, Video, Music, Embedding, or Robotics).
- **`Gemini 4 Carbon` and any model marked `Paid` are NOT selectable** (they require a paid key; see Step 3 for free-quota rules).
- **Thinking level (under Run settings):** four levels—Low / Medium / High / Extra High.

AI Studio's models and levels differ from both `agy` and web Gemini; never copy options from one to another.

### Dispatch steps (do not skip steps)

1. **Ask for model and thinking level**: List the mainstream Gemini LLM chat options and thinking levels above, and wait until the user picks them and confirms the complete task content before proceeding. Do not send before the user has finished explaining.
2. **Open Playground**: Open a new chat on the AI Studio Playground page in the cloud browser (`https://aistudio.google.com/prompts/new_chat`); do not open the user's Chrome (see `docs/browser.md`).
3. **Check free quota first**: Inspect the API key status in the bottom toolbar—it must say "No API key selected" (uses subscription quota with no extra charge). If a key or project is already selected, or the page asks to Link a paid API key / Set up billing, stop and report to the user; do not click or select a paid project or paid key to continue. The page does not show remaining usage numbers, so you cannot see how much quota is left—you can only confirm no paid key is being used.
4. **Select model and thinking level**: In Run settings, choose the user-specified model, set Thinking level to the specified level, and verify both are displayed correctly on screen. Settings are stored per browser and can also reset (for example, back to High), so verify them on every dispatch rather than assuming the previous setting is still active. If the specified model is missing from the menu, stop, report the live menu list from the page, and ask the user again—do not substitute another model on your own.
5. **Check System instructions on the Playground page (conditional overwrite)**: Click the **System instructions** card below the model card in Run settings and inspect whether any content is already filled in (settings in local storage can reset, so always check before dispatching):
   - **Empty:** Write the repo's required chat-only, no-app text below directly and verify it persists.
   - **Already matches the repo's required text:** Leave it as-is.
   - **Already contains other custom text:** **Do NOT overwrite silently.** Tell the user what is currently in System instructions, explain that this repo requires changing System instructions to the chat-only, no-app rule below, and ask whether to overwrite their existing setting; only replace it after they confirm.

   > You are a conversational assistant. Reply in text only, in the same language as the user's message. Do not build an app, do not output a complete project or multi-file code, and do not assume the result will be deployed or executed. Answer what the user asks, completely; do not truncate lists, code, or data. If code is needed, give only the necessary snippet and explain what it does. If something is ambiguous, state your assumption and answer anyway, and put any open questions at the end. If you are unsure, say so plainly. Do not invent numbers, sources, or links, and do not claim to have browsed, run code, or checked files unless you actually did.

6. **Send the task**: Paste the task content into the prompt and submit. Put only the task itself in the prompt; do not write operational details like model, quota, or billing for the model to read. Never paste passwords, tokens, or API keys.
7. **Monitor progress**: AI Studio has no backend notification, so check the page actively—do not re-send the same prompt:
   - **Regular / long tasks:** Set up **Muse's built-in recurring timer / scheduled loop (default: every 5 minutes)** to check Playground progress and send detailed progress reports to the user. **Clear / cancel Muse's built-in timer immediately when generation finishes, errors out, or hits a quota/billing prompt.**
   - **Simple test or short tasks:** If Muse judges the task is a quick test or short task, do **not** create a recurring timer; treat it as a **foreground priority task** and finish it directly.
8. **Report back**: Bring the complete reply back to the user, along with the model, thinking level, and quota status (No API key selected) actually used. If the reply is incomplete or off-topic, ask a follow-up in the same chat first; if it still fails, report back to the user rather than switching to another quota pool on your own.

## When quota runs out, a billing prompt appears, or generation stalls

- If an upgrade or Link API key dialog pops up: close it directly without clicking any link or upgrade option. Clear Muse's built-in recurring timer (if active), report to the user, and ask whether they want to switch models (list the mainstream Gemini LLM options), wait for quota to reset, or use another channel (Muse handling it directly, `agy`, or web Gemini). Only proceed once the user chooses.
- Never select a paid key, choose a paid project, or enable billing just to continue dispatching.
- If the page errors out or generation freezes with no progress across consecutive checks: stop, clear Muse's built-in recurring timer (if active), and report the exact page state to the user rather than silently retrying or switching channels.

## Self-check / acceptance

- Asked for model (mainstream Gemini LLM chat models only) and thinking level (Low / Medium / High / Extra High) before dispatching, or confirmed the user already specified them for this run; did not select Carbon, any Paid model, or non-chat models.
- Verified "No API key selected" before submitting, and did not click any billing link or upgrade button.
- Verified on the page that model and Thinking level match the user's selection.
- Inspected System instructions on the Playground page: wrote the chat-only default directly only when empty, kept it when matching, and asked the user before overwriting any existing custom text.
- Used Muse's 5-minute built-in recurring check loop with detailed progress reports for long tasks and cleared the timer upon completion/failure/quota stop (or handled quick/short tasks in foreground without a timer).
- Returned the complete reply along with model, thinking level, and quota status.
