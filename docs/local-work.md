# Daily Work on the PC

> **Covers:** running commands, reading and writing files, long tasks, kernels, and recovering when the connection drops.
> **Does not cover:** installing ([setup-muse-local.md](setup-muse-local.md)), changing the bridge itself ([bridge-changes.md](bridge-changes.md)), or connection internals ([jupyter.md](jupyter.md)).
> **Read when:** the user wants something done on their Windows PC and the bridge is already installed.

## Before you start

1. **Check the mode.** Read `"Mode"` in `<MuseForWindows>\MuseBridge\Tray\MuseBridgeTray.settings.json`. No value means `full`.
   - `full`: kernels run as administrator and Jupyter can browse `C:\` (or a narrower `RootDir`).
   - `sandbox`: kernels run without administrator rights and Jupyter browses only `SandboxDir` (default `<MuseForWindows>\workspace`). Always get a clear yes before deleting files, changing system settings, or installing software, and use the network only for Tailscale and destinations the user approved.
2. **Know the limit of both.** `RootDir` and `SandboxDir` limit only Jupyter's file browser and Contents API. Code in a kernel can still reach every file the Windows account can. Sandbox is not a filesystem jail; never describe it as one.
3. **Connect** with `jupyter/driver.py` and run code with `jupyter/kernel.py`. Muse's own environment needs `pip install websocket-client`. A successful driver login is the only valid connection test; `ping` and `curl` from the cloud always fail and prove nothing.

`<MuseForWindows>` is `C:\MuseForWindows` or `%USERPROFILE%\MuseForWindows`.

## Run everything hidden

A flashing window interrupts the user, and closing it kills your command. This applies to every check, repair, and task.

- **Prefer plain Python** (`os`, `pathlib`, `shutil`, `json`): no child process, no window.
- **Child process from a kernel:** always pass `creationflags=subprocess.CREATE_NO_WINDOW`. Never use `os.system()` or `Start-Process`. `-WindowStyle Hidden` by itself still flashes.

  ```python
  import subprocess
  subprocess.run(
      ["powershell.exe", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", "..."],
      creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True, text=True,
  )
  ```

- **Detached process through WMI:** pass both `Win32_ProcessStartup` with `ShowWindow = [uint16]0` and `-WindowStyle Hidden`.

The only visible windows are ones the user opens: setup commands they paste, `RunLocalMuse.bat`, and the Tray menu.

## Short tasks

If it finishes quickly, run it in a kernel and wait for it. No timer.

```python
with JupyterKernel() as k:
    out, err, timed_out = k.execute("print('hello')")
```

`with` deletes your kernel at the end. If a run times out, the kernel is interrupted for you; when the message says the code may still be running, check `k.state()`, then `k.restart()` or `k.close()`. Never report that code as stopped, and never run it again blindly.

## Long tasks

Deleting a kernel kills everything started inside it, so a long task must not live in one. Start it through WMI with `jupyter/wmi-run.ps1`, from a hidden PowerShell as shown above:

```powershell
$si = New-CimInstance -ClassName Win32_ProcessStartup -Property @{ ShowWindow = [uint16]0 } -ClientOnly
$res = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = 'powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "<MuseForWindows>\jupyter\wmi-run.ps1" -Command "python <work-path>\job.py" -LogFile "<work-path>\job.log" -StatusFile "<work-path>\wmi-task-status.json" -Wait'; ProcessStartupInformation = $si }
# $res.ReturnValue must be 0
```

- Keep `-Wait`. Without it the status file says `running` forever and never gets `finished_at_utc` or `exit_code`. An `exit_code` of 0 means the program ended normally; still check the result itself. The default limit is `-TimeoutMinutes 120`.
- **Check on it every 5 minutes** with your built-in recurring timer: read the status file and the end of the log, and tell the user how it is going. Clear the timer as soon as the task finishes, fails, or is stopped.
- **Check it is really your process.** Windows reuses process numbers, so the PID must exist and its start time must match `started_at_utc`.
- **Stopping a stuck task:** run `taskkill /PID <PID> /T /F` hidden, confirm the PID and its children are gone, clear the timer, and tell the user what did not finish. `Stop-Process` alone leaves the children running.

## Kernels

- Delete your own kernel when you finish (`with`, or `close()`). First make sure nothing long is still running in it.
- **Never delete a kernel you did not create.** It may be the user's open Notebook or another program's work.
- Too many kernels make new ones fail with HTTP 500, and the health check fails above 10. Find out what is leaking them, then follow [jupyter.md](jupyter.md#kernel-cleanup).

## Files

- The Contents API reaches only the folder Jupyter serves. Kernel code reaches any path the account can.
- **Back up before you overwrite or delete a user's file,** and check the backup. There is no recycle bin here.
- **File locked:** say which program has it open. Do not close the user's programs.
- **OneDrive placeholder:** make sure the file is downloaded before you edit it.
- Read password files only to sign in. Never copy one or print it, and never type a secret into a command: commands are kept in a [log the user can open](tray.md#command-log).

## If the connection drops mid-task

Do not run the task again yet.

1. Wait briefly. Tailscale usually reconnects after sleep or a network change.
2. Sign in with `jupyter/driver.py`.
3. Read the task's status file and confirm the PID and start time.
4. Start it again only if it is really gone. If it is running or finished, a second run would do the work twice.

Still down? Use [fix-bridge](../skills/fix-bridge/SKILL.md).

## Other problems

- **Kernel dead:** often out of memory or a native crash. Read `jupyter.log`, restart only your own kernel, and check whether the work already happened before you repeat anything with side effects.
- **PC keeps sleeping:** Tailscale does not prevent sleep. Ask before changing power settings.
- **Several things fail at once:** check the Windows clock and free space on `C:`. A wrong clock breaks certificates, Tailscale, and maintenance pauses together. Long task logs can fill the disk, so remove your own old ones.
- **Before anyone signs in to Windows,** network shares and encrypted files are not available. Wait for sign-in.

## Done when

The result was checked, nothing appeared on the user's screen, your kernel is deleted, any timer is cleared, and the user knows what changed.
