# update-all: Bring an Install Up to Date

> **Covers:** the order of an update, and the rules that hold for every update, whatever it contains.
> **Does not cover:** the steps for any one part. The latest documents in the online repo say those. Also not a first install ([setup-muse-local.md](../../docs/setup-muse-local.md)) or a broken bridge ([fix-bridge](../fix-bridge/SKILL.md) first).
> **Read when:** the user asks to update, or whether the install is current.

**Tell the user:** what is different now and what that changes for them, anything they must decide or do, and where the backup is. Do not list things that did not change.

This is an outline on purpose. What an update contains changes every time, so nothing here lists files, features, or commands. Work those out from the online repo each time.

## 1. Look at the online repo first

Before you look at the PC, open the latest `master` of [the online repo](https://github.com/will095614/MuseForWindows), or the fork this install came from. Do not work from memory, or from the copies on the PC or in your workspace: they are the old version.

1. **Read the online copy of this file** and follow that one if it differs.
2. **Read what changed** since the installed version: the commits, and the files they touch. If you cannot tell which version is installed, compare the files themselves.
3. **For each change, read the online document that covers it.** That document, not this one, says how the part is installed, rebuilt, turned on, or checked.

If you cannot reach the online repo, stop and say so. Never update from a partial or old copy.

## 2. Compare it with this install

Commits show what changed in the repo, not what is different here. Compare everything the online repo describes with what exists now, in all three places:

- the files on the PC,
- your own copies in the cloud workspace,
- Windows itself, for anything the documents set up there.

Note what is outdated, missing, left over from an older version, or edited by the user. If nothing differs, say it is current and stop.

## 3. Agree with the user

Say what will change, what it means for them, and which steps need them. **Wait for a yes.**

- Something new that records, shares, costs money, or changes access is their choice. Explain it and let them say no.
- Stop and ask if anything is unclear, if they edited a project file, if the history has split, or if you find files you do not recognise.
- Offer to remove leftovers. Delete them only with a yes.

## 4. Back up

Copy everything you are about to change, on the PC and in your workspace, to a new dated folder outside the install. Keep passwords out of shared or synced folders. Then run the [safety check](../../docs/bridge-changes.md#check-first), and go on only if it allows it. If the install is too old to have that check, confirm the same points yourself.

## 5. Update

- **The user's things stay.** Settings, passwords, pairing, records, logs, and their own files are never overwritten. As a guide, whatever the online `.gitignore` excludes belongs to this PC. If a setting is new, [add only that one](../../docs/bridge-changes.md#change-settings-without-losing-any).
- **Project files are replaced whole.** Do not blend old and new text, and do not force it by throwing away local changes.
- **What is built from project files is built again** when its source changed, by the step in the online install guide that makes it.
- **Touch only what this update needs.**
- **Do not cut your own connection.** Anything that stops or replaces part of the bridge follows [bridge-changes.md](../../docs/bridge-changes.md). If a step needs the user at the PC and they are away, do the rest and tell them what is waiting.
- **Do not "fix" the design.** What the online [design.md](../../docs/design.md) lists is intended. If your comparison suggests undoing one, report it and leave it.

## 6. Check, or undo

Run every check the online repo provides, sign in from your side, and try the things this update changed. If a check fails, read its message: it says whether the update failed or something only needs tidying.

**If the update failed** and you can still connect, restore the backup for that part on every side you changed, check again, and say what was undone. **If the bridge itself is down,** stop, give the user the exact backup folder, and guide them at the PC. Never leave it half updated.

Keep the backup unless the user says to delete it.

## Done when

The install matches the online repo or the user knows what is still waiting, the checks pass on both sides, and their settings and passwords are untouched.
