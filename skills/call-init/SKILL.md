# call-init: Prepare the Google Channels

> **Covers:** clearing every sign-in and permission screen before real work, and recording which models each account can use.
> **Does not cover:** real tasks (the `call-` skills), or how to sign in and switch accounts ([accounts.md](../../docs/google/accounts.md)).
> **Read when:** the user asks for it after installing, a PC, account, or plan changed, a channel is stuck at a sign-in, or `models.md` is out of date.

**Tell the user:** which channels are ready, which are not and why, and what they need to do.

## Before you start

- Run this only when the user asks. All three channels are optional; ask which ones they want.
- The user must be available for 2-step checks and permission screens.
- The bridge must be connected for the agy part.
- Ask which Google account each channel uses. Never assume it is the same one.
- To refresh one platform's models, do only that platform's section and then section 4.

One blocked channel does not stop the others. Finish what you can, then report them together.

## 1. agy

1. Run `agy --version`, `agy login --status`, and `agy models` hidden on the PC.
2. **Not found:** try the [full path](../../docs/google/accounts.md#install-agy-optional). If it is not there, ask whether the user wants agy. If they do not, record **not enabled (optional)** and move on.
3. **Signed out or expired:** [sign in](../../docs/google/accounts.md#switch-agy-accounts), then repeat step 1.
4. Ask whether they have other accounts for agy. Record every label. Each account needs its own `agy models` list; mark the ones you have not switched to as `not checked yet`.

A list that loads proves the sign-in works. Do not send a task.

## 2. Web Gemini

1. Open `https://gemini.google.com/` in the cloud browser. [Sign in](../../docs/google/accounts.md#sign-in-from-the-cloud-browser) if needed and confirm the account.
2. Open the model and level selectors and note everything they offer. Do not change the user's default.
3. Send one short test, such as "Reply OK". If the selected model is locked or is a Flash model, do not send; ask the user to pick another, or record the channel as `not tested`.
4. Wait for the reply, up to about 3 minutes. No timer is needed. Leave the test chat and every other chat alone.

## 3. AI Studio Playground

1. Open `https://aistudio.google.com/prompts/new_chat` in the cloud browser. Sign in if needed and confirm the account.
2. Ask which billing mode they use: subscription quota (`No API key selected`), their own key, or their own paid project. Record the mode and the key or project **name**, never the key. If the page asks for a paid key and that is not their mode, stop and report it.
3. Open the model menu and Run settings and note what they offer. Do not change the defaults.
4. Set up [System instructions](../call-ai-studio/SKILL.md#system-instructions). Never replace the user's own text without a yes.
5. Send one short test, as above. Do not send on a Flash model, a model that is not a text chat model, or a `Paid` model the billing mode does not include.
6. If an upgrade window appears, close it, and mention that quota may be used up.

## 4. Record the models

Write what you **saw on each platform today** to `models.md`, next to `config.json` in the cloud workspace. Never copy names from a document, from another account, or from memory. Dispatches read only this file.

For each channel and account:

- Check date, and `enabled`, `not enabled`, `not tested`, or `not updated`.
- Account label, the `/u/<n>` number if used, and the plan name if shown. Never credentials.
- **Every model or mode, spelled exactly as the platform shows it.** For each one: the levels it offers (or `none`), how a level is chosen (part of the ID, a menu, or a setting), and whether it is available, locked, or `Paid`. Mark Flash models `not used`.
- agy: the version. AI Studio: the billing mode, the key or project name, and the default Run settings.

If only part was checked, keep the rest of the file and mark those parts `not updated`. The file is never committed.

## 5. Report

Go through the channels one at a time: signed in or not, test passed or not and with which model, and what is left to do. Do not just say "all done". A passed test shows that sign-in works, not how much quota is left; say so.

## Done when

Every channel the user wanted was tested or has a clear reason it was not, `models.md` holds today's live lists, no password appeared in chat, and nothing was bought.
