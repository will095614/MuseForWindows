# Disk Cleanup (Example)

> **This is an optional example only, not a core module.** It demonstrates how to run a C: drive cleanup via local Jupyter. It is not part of MuseForWindows's initial release and is not required during installation.

## Prerequisites / inputs

- The local Jupyter channel is working (see [docs/jupyter.md](../docs/jupyter.md)).
- You know what targets to clean up (for example, temp files, the Recycle Bin, or old log files).
- **Confirm targets before cleaning up**: Never delete files without confirming first; accidental deletions cannot be recovered.

## Steps / rules / outputs

0. **Run everything headless:** Execute all inspection and cleanup commands strictly headless via local Jupyter (prefer pure Python stdlib; pass `creationflags=subprocess.CREATE_NO_WINDOW` if spawning any subprocess) so PowerShell/console windows never flash on the user's desktop.
1. First, list the target files and their sizes in read-only mode, and confirm the list is accurate.
2. Only delete files confirmed to be unneeded (such as temp files or expired logs).
3. Do not delete system files, files currently in use, or files whose purpose is uncertain.
4. Afterward, report how much space was freed and which files were deleted.

## Self-check / acceptance

- The file list was generated and confirmed before any deletion.
- No system files or files with an uncertain purpose were deleted.
- The cleanup result (space freed and list of deleted files) was reported.
