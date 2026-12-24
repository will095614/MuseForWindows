# Jupyter: Connection and Kernels

> **Covers:** how Muse reaches Jupyter, which addresses are allowed, how kernels are created and removed, and sign-in faults.
> **Does not cover:** how to run everyday work ([local-work.md](local-work.md)) or the tunnel itself ([tailscale.md](tailscale.md)).
> **Read when:** you need connection details, a sign-in fails, or kernels are piling up.

## Connection

- Jupyter answers at `<tailscale-ip>:8888`, on the Tailscale address only.
- Port 8889 is **not** an automatic backup. It is used only if someone changes `Port` in the Tray settings, and then the firewall rules must change too. `ports` in `config.json` only sets the order in which Muse tries them.
- `jupyter/driver.py` signs in. It reads the address and the path of the password file from `jupyter/config.json`, and reads the password again at every sign-in. Nothing secret is written into the code.
- There are two copies of `config.json`: one on the PC for the health check, and one in Muse's workspace. Each points to a password file on its own side. [Pairing](install-steps.md#step-9-pair-with-muse) writes both.

**Allowed addresses.** The driver and the health check refuse to connect, before sending anything, unless `host` is a Tailscale IPv4 address (`100.64.0.0/10`) or a full `*.ts.net` name. Redirects to another address are refused too. If something unexpected answers on port 8888, stop and use [fix-bridge](../skills/fix-bridge/SKILL.md); do not keep offering it the password.

**Plain HTTP is deliberate.** Tailscale already encrypts the whole path. That holds only inside the tunnel, so never forward port 8888, never bind Jupyter to a home-network address, and never put a public address in `config.json`.

**Proxy.** In Muse's cloud, the driver reads `HTTPS_PROXY` and adjusts the port only for the known cloud proxy (`hatch-egress-proxy`). Any other proxy is used as it is, and with none set it connects directly. This is plumbing, not a test: only a successful sign-in shows the connection works.

## Separate from the user's own Jupyter

Many people already use Jupyter, IPython, or Anaconda. The bridge shares nothing with them:

- **Programs:** its own Python environment, `jupyter-env`.
- **Password, settings, and extensions:** its own folder, `<MuseForWindows>\MuseBridge\Tray\jupyter-home\`. Only the user's account, Administrators, and SYSTEM can open it.
- **IPython:** the user's own profile, startup scripts, and extensions do not load in the bridge's kernels, and the bridge's do not load in theirs.
- **Kernels:** `python3` always comes from `jupyter-env`. Other kernels the user registered can still be chosen in JupyterLab, but the [command log](tray.md#command-log) covers only `python3`.

Never edit `.jupyter`, `.ipython`, or Anaconda files in the user's profile to fix the bridge.

Programs you start from a kernel inherit these settings. To run the user's **own** Jupyter or IPython from there, first remove `JUPYTER_CONFIG_DIR`, `JUPYTER_RUNTIME_DIR`, `JUPYTER_PREFER_ENV_PATH`, and `IPYTHONDIR` from that program's environment.

**Older installs** shared the user's `.jupyter` folder. The first time the new Tray starts, it copies the password over by itself, so nobody has to set it or pair again. It does not change the user's file. JupyterLab's look returns to its defaults. If the old password was in `jupyter_server_config.py`, Tray keeps using the shared folder until the user repeats [Step 4](install-steps.md#step-4-set-the-jupyter-login-password); the health check says so.

## Kernels

- Every `JupyterKernel()` creates a new kernel on the PC, and `close()` deletes that one. `with` calls `close()` for you, and there is a last-chance cleanup if the program ends.
- `execute()` returns `(output, error, timed_out)`. When a run times out it interrupts the kernel and waits for it to become idle. If that cannot be confirmed, the message says the code may still be running.
- `k.interrupt()` stops the current code. `k.restart()` restarts your own kernel and reconnects.
- Pictures are not returned, `input()` does not work, and very long output is held in memory, so print less in long loops.

## Kernel cleanup

Kernels pile up when a program crashes before `close()`. Above about 10, new ones can fail with HTTP 500.

`kernel.py` keeps a record of each kernel it creates, on Muse's side in `jupyter/.muse-kernels/`. The cleanup script deletes only kernels in that record that nobody is using. It lists all the others and leaves them alone.

1. Look: `python jupyter/cleanup-kernels.py --dry-run`
2. Make sure no long task is running inside a kernel marked `DELETE`. Deleting a kernel kills everything started in it.
3. Delete: `python jupyter/cleanup-kernels.py --i-confirm-long-tasks-are-wmi`

**Kernels marked `NOT MUSE'S`** may be the user's Notebooks, another program's work, or Muse's own from before this record existed. Show the user the list and let them decide:

- Delete one they name: add `--also <full ID>`.
- Clear everything: they choose **Restart Jupyter** in Tray, when nothing is running.

## Sign-in fails with the right password

Check in this order, and reset the password only at the end:

1. The password file is one line, with no spaces after it and no hidden mark (BOM) before it.
2. The password was set with all three lines of [Step 4](install-steps.md#step-4-set-the-jupyter-login-password). Without the second line it changes the user's own Jupyter, not the bridge.
3. Jupyter was restarted after the password changed.
4. If the check on the PC passes but Muse still fails, Muse's own copy is old. [Pair again](install-steps.md#step-9-pair-with-muse).
