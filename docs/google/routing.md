# Google Channels: Choosing and Dispatching

> **Covers:** the optional Google channels (agy, web Gemini, AI Studio), which one a task goes to, how a model is chosen, spending, progress checks, and faults all channels share.
> **Does not cover:** the steps for one channel (its skill), sign-in and accounts ([accounts.md](accounts.md)), or ordinary PC work ([local-work.md](../local-work.md)).
> **Read when:** the user asks to use agy, web Gemini, or AI Studio.

These channels are optional. The bridge works fully without them. They are all Google services because that is what the author uses. If the user wants another provider, say it is not supported yet; do not invent a procedure.

## Only when the user asks

Send a task to a channel only when the user chose it. Do not suggest one, do not judge the task too hard, and do not switch to a stronger model on your own. The user judges the quality of the reply.

| The user wants | Channel | Skill | Uses |
|---|---|---|---|
| A coding task done by agy on the PC | agy | [call-agy](../../skills/call-agy/SKILL.md) | the agy account's quota |
| A question or an image answered by web Gemini | web Gemini | [call-gemini-web](../../skills/call-gemini-web/SKILL.md) | the web account's quota |
| A text conversation, no files and no app | AI Studio Playground | [call-ai-studio](../../skills/call-ai-studio/SKILL.md) | the billing mode the user recorded |
| First use, a new account, or an outdated model list | setup | [call-init](../../skills/call-init/SKILL.md) | a tiny test message |

Each channel has its own quota. Never move a task to another channel without asking.

For deep research, research charts, or web page design with Google's own skills, see [optional-skills.md](optional-skills.md).

## Models come from `models.md`

No document in this project lists models, levels, or a strength order, for any channel. They change too often. `call-init` looks at each platform, and writes what it finds to `models.md` in Muse's cloud workspace, next to `config.json`. That file is the only source.

**Before every dispatch, on every channel:**

1. Read `models.md`, even if the user already named a model. Confirm the channel is **enabled** and the signed-in account matches the recorded label.
2. Ask which **account** (when there is more than one), **model**, and **level** to use, and list the recorded options in the question. Skip only what the user already specified. Some modes have no level; do not ask for one.
3. Check that the choice is available on that account, is not locked, and is not a Flash model.
4. Never carry a level from one platform to another. Each platform names and sets them differently.

**Flash models are never used for dispatch,** on any channel. Leave them out when you list options. If the user names one, or nothing else is available, say so and let them decide what to do instead.

**The record is out of date** when the file is missing or unreadable, a recorded model is gone or renamed, a new one appears, the plan, account, billing, or agy version changed, or the channel is marked `not updated` or `not tested`. Then run the [model check](../../skills/call-init/SKILL.md#4-record-the-models) for that platform, update `models.md`, and ask again. Never guess, and never swap in another model silently.

## Never spend money

- Use only the billing mode recorded in `models.md`. A key or project the user set up themselves is their choice; use that one and no other.
- Never link a paid key, choose a paid project, turn on billing, add credit, raise a cap, or click an upgrade.
- If a paywall or billing window appears, close it without pressing anything in it, clear the timer, and tell the user.

## Check progress

These services never report back, and a stuck task looks the same as a working one.

- **Start a check every 5 minutes** as soon as you dispatch, with your built-in recurring timer. Still running: say so briefly and keep waiting. Finished: report the result. Stuck: tell the user.
- **Clear the timer** the moment the task finishes, fails, hits a limit, or is stopped.
- A quick test you can simply wait for needs no timer.
- **Stuck** means two checks in a row with nothing new. Save any partial reply, then ask whether to keep waiting, follow up in the same chat, or change channel. Do not refresh or send again first; that can use quota twice.
- Losing the connection does not mean the task died. Reconnect and look at the original process or chat before you stop it or send it again.
- One task at a time per workspace or chat.

## Shared faults

- **Out of quota or rate limited:** save any partial reply, note the exact message and any reset time, and ask whether to use another recorded model, wait, or change channel. A daily quota, a short rate limit, an overloaded service, and a spending cap are different faults. Retry a temporary one only if the user agreed beforehand, at most twice, waiting longer each time.
- **Blocked, empty, or cut-off reply:** keep the notice and the partial text. Do not send the same prompt again and do not change safety settings. Rephrase or split it once, only if the user agrees.
- **Model missing or greyed out:** stop, say what the page shows now, and update the record as above.
- **Wrong account:** stop. It would use the wrong quota and history.
- **Sensitive data:** remove passwords, tokens, keys, and personal details that are not needed. Ask before sending anything sensitive to a cloud service.
- **Long reply:** scroll to the end and make sure nothing is missing before you pass it on.
- **Sign-in trouble:** see [accounts.md](accounts.md).

A blocked channel does not stop the others. Use only channels marked enabled.
