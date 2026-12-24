# Disk Cleanup (Example)

> **Covers:** one worked example of freeing space on `C:`.
> **Does not cover:** other maintenance; this is not part of the bridge.
> **Read when:** the user asks to clean up disk space.

> **This is an optional example only, not a core module.** It demonstrates how to run a C: drive cleanup via local Jupyter. It is not part of MuseForWindows's initial release and is not required during installation.

## Prerequisites / inputs

- The local Jupyter channel is working (see [docs/local-work.md](../docs/local-work.md)).
- You know what targets to clean up (for example, temp files, the Recycle Bin, or old log files).
- **Confirm targets before cleaning up**: Show the user the exact paths and total size and get their confirmation of that list. The agent confirming its own list does not count. Accidental deletions cannot be recovered; emptying the Recycle Bin is irreversible and needs its own explicit confirmation.

## Steps / rules / outputs

0. Run everything hidden: [how](../docs/local-work.md#run-everything-hidden).
1. First, list the target files and their sizes in read-only mode, and confirm the list is accurate.
2. Only delete files confirmed to be unneeded (such as temp files or expired logs).
3. Do not delete system files, files currently in use, or files whose purpose is uncertain.
4. Afterward, report how much space was freed and which files were deleted.

## Self-check / acceptance

- The file list was generated and confirmed before any deletion.
- No system files or files with an uncertain purpose were deleted.
- The cleanup result (space freed and list of deleted files) was reported.

## Never delete

Windows and Program Files folders, the user profile root, OneDrive cloud placeholder files (not downloaded locally), and anything reached through a junction/symlink whose real target you have not verified. Report partial failures item by item (locked file, permission denied) instead of claiming the whole cleanup succeeded.
