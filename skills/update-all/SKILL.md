# update-all: Bring an Install Up to Date

> **Covers:** comparing an existing install with the latest repo, backing it up, updating it, checking it, and undoing it.
> **Does not cover:** a first install ([setup-muse-local.md](../../docs/setup-muse-local.md)), a broken bridge ([fix-bridge](../fix-bridge/SKILL.md) first), or the rules for touching the bridge ([bridge-changes.md](../../docs/bridge-changes.md)).
> **Read when:** the user asks to update, or whether the install is current.

**Tell the user:** what is different now and what that changes for them, anything they must decide or do, and where the backup is. Do not list things that did not change.

Every update is different. Follow the five stages in order and let the evidence decide what to touch.

**Use the newest copy of this file.** The one on the PC or in your workspace may be old and miss steps that this update needs. Read `skills/update-all/SKILL.md` from the latest `master` first, and follow that one.

## 1. See what is new

1. **Git install:** run `git -c safe.directory=<install-root> fetch` hidden, then compare with `origin/master` (`git log --oneline`, `git diff --stat`). **ZIP install:** there is no recorded version, so compare the files with a fresh copy of `master`.
2. Group the changes: documents and skills, Tray, scripts, Jupyter helpers, install steps, launcher.

## 2. Compare everything, not only the changes

New commits do not show what has drifted on this PC. Compare the repo with both the PC and Muse's cloud workspace.

- **Documents and skills:** same text, with no leftovers from removed files.
- **Scripts and helpers:** `scripts/*` and `jupyter/*` on the PC, and Muse's own copies of `driver.py`, `kernel.py`, `cleanup-kernels.py`, and `check-all.py`. If Muse's copies are old, update them before using `cleanup-kernels.py`: older versions delete other programs' kernels.
- **Tray:** compare the content of `MuseBridgeTray.cs`, not its date, and see whether the program is older than its source.
- **`RunLocalMuse.bat`:** compare with [Step 8](../../docs/install-steps.md#step-8-create-runlocalmusebat-in-the-museforwindows-folder), which is its only source.
- **Windows itself:** tasks and their settings and run level, firewall rules, the Python environment and its kernel, and the keys in the Tray settings. A change in a document can require a change here even when no script changed.
- **`models.md` and `config.json`:** the user's own records. Never replace them. If the format is out of date, offer to run `call-init` again.
- **Old files:** Desktop launchers, `MuseBridge.lnk` in Startup, and documents the repo no longer has. List them; delete only with a yes.

If nothing differs, say it is current and stop.

**Tell the user what will change and wait for a yes.** Stop and ask if anything is unclear, if they edited a project file, if the git history has split, or if there are files you do not recognise.

## 3. Back up

Copy what you are about to change to a new folder **outside** the install, such as `<MuseForWindows>-backup-<YYYYMMDD-HHMMSS>`. Always include the Tray settings, `jupyter\config.json`, and `RunLocalMuse.bat`, and include `MuseBridgeTray.exe` if you will rebuild it. Skip `jupyter-env` unless you will rebuild it. Back up the files you will change in Muse's workspace too. Never put a password file in a shared or synced folder.

Then run the [safety check](../../docs/bridge-changes.md#check-first) with that folder. Go on only if it says `GO`. An install from before this check existed does not have the script: confirm the same three things yourself (healthy bridge, matching backup, no work in progress).

## 4. Update

**Never overwrite what belongs to the user:** the Tray settings, both `config.json` files, password files, `models.md`, `.muse-kernels\`, logs, `workspace\`, and anything they added. If a new setting exists, [add only that key](../../docs/bridge-changes.md#change-settings-without-losing-any). Never change the mode or a task's run level.

**Replace project files whole.** On a clean git install, use `git -c safe.directory=<install-root> pull --ff-only`. Otherwise copy from a verified download. Do not blend old and new text, and never use `git restore` or `git reset --hard` to force it.

**Rebuild only what changed:**

- **Tray,** if `MuseBridgeTray.cs` changed. **Only with the user at the PC,** because a failed swap cuts off the bridge and nobody could fix it. They choose **Exit**, repeat the compile command in [Step 5](../../docs/install-steps.md#step-5-compile-tray-musebridgetrayexe-and-write-the-config-file) (only that command, not the one that writes the settings), and start `RunLocalMuse.bat`. If they are away, update everything else, leave the running Tray as it is, and tell them this one step is waiting for them. The old Tray keeps working until then.
- **Tasks or firewall rules,** if their definitions changed. This needs administrator rights and must match the recorded mode.
- **`RunLocalMuse.bat`,** if Step 8 changed. Write it as UTF-8 **without** a BOM and with Windows line endings, as Step 8 shows. `Set-Content -Encoding utf8` adds a BOM and breaks it.
- **Command log:** if `muse_command_log.py --status` says off, run it with `--install` ([details](../../docs/tray.md#command-log)). An install from before this feature also needs Tray rebuilt to show the menu item. Tell the user their commands will now be recorded on their own PC, and leave it off if they do not want it.
- **Python environment:** otherwise leave it alone unless its requirements changed.

**Do not "fix" the design.** Anything in [design.md](../../docs/design.md) is intended. If your comparison suggests undoing one, report it and leave it.

## 5. Check, or undo

1. `scripts/check-all.ps1` on the PC: every bridge part passes. `SKIP` for the optional agy line is fine.
2. `python scripts/check-docs.py`: passes. `Tracked artifacts` shows `SKIP` on a ZIP install, and `Old files` lists documents to offer to delete.
3. Sign in from your side with the updated `driver.py`, and run a small command with the updated `kernel.py`.
4. Try the specific things this update changed.
5. Confirm [nothing popped up](../fix-bridge/SKILL.md#did-anything-pop-up-on-the-users-screen).

**If something fails** and you can still connect, restore the backup for that part, on both sides if needed, check again, and say what was undone. **If the bridge itself is down,** stop, give the user the exact backup folder, and guide them at the PC. Never leave it half updated.

Keep the backup unless the user says to delete it.

## Problems

- **`csc.exe` missing or the compile fails:** stop before touching the running Tray. On an ARM PC, confirm the compiler path first.
- **Windows quarantines the new Tray:** restore that one item from Protection history, or put the old one back. Never turn off Defender or SmartScreen.
- **The download fails:** stop at stage 1. Never update from a partial copy.

## Done when

The user agreed to the changes, a backup exists, the checks pass on both sides or everything was put back, and their settings and passwords are untouched.
