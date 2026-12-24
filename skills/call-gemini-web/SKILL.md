# call-gemini-web: Ask Web Gemini

> **Covers:** sending a question or an image to web Gemini in the cloud browser and bringing back the full reply.
> **Does not cover:** choosing a channel or model, spending, progress checks, and shared faults ([routing.md](../../docs/google/routing.md)); sign-in ([accounts.md](../../docs/google/accounts.md)).
> **Read when:** the user asks for web Gemini.

**Tell the user:** the complete reply, and which model and level produced it.

## Steps

1. **Read [routing.md](../../docs/google/routing.md)** and follow its model steps.
2. **Make the prompt complete.** Web Gemini cannot see the PC or earlier chats. Include everything it needs; never send a Windows path or "same as last time".
3. **Bring over any image** (next section).
4. **Open** `https://gemini.google.com/` in the cloud browser and confirm the account.
5. **Set the model and level, then look again just before you send.** A new chat can reset them.
6. **Send once** and start the [5-minute check](../../docs/google/routing.md#check-progress).
7. **Return the whole reply.** If it is incomplete or off topic, follow up in the same chat. What to do next is the user's decision.

## Images

- **Sent in chat:** save it in your workspace and upload it.
- **On the PC:** fetch it through Jupyter. `api_get(opener, cj, "/api/contents/<path>?content=1")` in `jupyter/driver.py` returns base64 in `content`; paths start from the folder Jupyter serves, and names with spaces or other alphabets work as they are.
- Check that the file is not empty and is a real PNG, JPG, or WebP. After uploading, wait until the thumbnail appears.
- Never upload a picture that shows a password, token, or key.
- If the upload stalls, make the image smaller. Ask before deleting old chats to free space.

## Done when

The selectors matched the user's choice when you sent, the reply is complete, nothing switched channel silently, and the timer is cleared.
