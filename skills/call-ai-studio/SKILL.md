# call-ai-studio: Chat in AI Studio Playground

> **Covers:** sending a text-only conversation to AI Studio Playground, and the default System instructions.
> **Does not cover:** choosing a channel or model, spending, progress checks, and shared faults ([routing.md](../../docs/google/routing.md)); sign-in ([accounts.md](../../docs/google/accounts.md)); building apps, images, or anything that needs PC files.
> **Read when:** the user asks for AI Studio.

**Tell the user:** the complete reply, and which model, level, and billing mode produced it.

## Steps

1. **Read [routing.md](../../docs/google/routing.md)** and follow its model steps. List only text chat models: not image, video, music, embedding, or robotics models. A model marked `Paid` may be offered only if `models.md` says it is available under the user's billing mode.
2. **Make the prompt complete.** Playground cannot see the PC. Put only the task in it, not notes about models or quota, and never a password, token, or key.
3. **Open** `https://aistudio.google.com/prompts/new_chat` in the cloud browser and confirm the account.
4. **Check billing.** The key status must match `models.md`: `No API key selected` for the subscription quota, or the user's own key or project by name. If it differs, stop and report it.
5. **Set the model and level in Run settings and look again before you send.** Also compare the output limit, safety settings, and tools with the recorded defaults. Ask before changing any of them.
6. **Check System instructions** (next section).
7. **Send once** and start the [5-minute check](../../docs/google/routing.md#check-progress).
8. **Return the whole reply.** If it is incomplete, follow up in the same chat first.

## System instructions

These are rules AI Studio adds to every conversation. `call-init` sets a default so the user does not have to paste it each time. It is stored in the browser and can disappear, so check it before every send. Open the **System instructions** card in Run settings:

- **Empty:** write the default below and confirm it was saved.
- **Already the default:** leave it.
- **Anything else:** the user wrote it. Show them what is there, explain that the default keeps replies to text only, and replace it only if they agree.

The default. This is the only copy in the project; other documents link here:

> You are a conversational assistant. Reply in text only, in the same language as the user's message. Do not build an app, do not output a complete project or multi-file code, and do not assume the result will be deployed or executed. Answer what the user asks, completely; do not truncate lists, code, or data. If code is needed, give only the necessary snippet and explain what it does. If something is ambiguous, state your assumption and answer anyway, and put any open questions at the end. If you are unsure, say so plainly. Do not invent numbers, sources, or links, and do not claim to have browsed, run code, or checked files unless you actually did.

## When the user pays with their own key or project

Playground does not show the balance. Before a long task, ask the user to check it. If you see error 402, an empty prepaid balance, a revoked key, or a spending cap, stop and ask.

## Done when

Billing, model, and level matched the record when you sent, the user's own System instructions were not replaced without a yes, the reply is complete, and the timer is cleared.
