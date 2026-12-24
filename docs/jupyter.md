# Jupyter: Connection and Kernels

> **Covers:** how Muse reaches Jupyter, which addresses are allowed, how kernels are created and removed, and sign-in faults.
> **Does not cover:** how to run everyday work ([local-work.md](local-work.md)) or the tunnel itself ([tailscale.md](tailscale.md)).
> **Read when:** you need connection details, a sign-in fails, or kernels are piling up.

## Connection

- Jupyter answers at `<tailscale-ip>:8888`, on the Tailscale address only.
- Port 8889 is **not** an automatic backup. It is used only if someone changes `Port` in the Tray settings, and then the firewall rules must change too. `ports` in `config.json` only sets the order in which Muse tries them.
- `jupyter/driver.py` signs in. It reads the address and the path of the password file from `jupyter/config.json`, and reads the password again at every sign-in. Nothing secret is written into the code.
- There are two copies of `config.json`: one on the PC for the health check, and one in Muse's workspace. Each points to a password file on its own side.

**Allowed addresses.** The driver and the health check refuse to connect, before sending anything, unless `host` is a Tailscale IPv4 address (`100.64.0.0/10`) or a full `*.ts.net` name. Redirects to another address are refused too. If something unexpected answers on port 8888, stop and use [fix-bridge](../skills/fix-bridge/SKILL.md); do not keep offering it the password.

**Plain HTTP is deliberate.** Tailscale already encrypts the whole path. That holds only inside the tunnel, so never forward port 8888, never bind Jupyter to a home-network address, and never put a public address in `config.json`.

**Proxy.** In Muse's cloud, the driver reads `HTTPS_PROXY` and adjusts the port only for the known cloud proxy (`hatch-egress-proxy`). Any other proxy is used as it is, and with none set it connects directly. This is plumbing, not a test: only a successful sign-in shows the connection works.

## Kernels

- Every `JupyterKernel()` creates a new kernel on the PC, and `close()` deletes that one. `with` calls `close()` for you, and there is a last-chance cleanup if the program ends.
- `execute()` returns `(output, error, timed_out)`. When a run times out it interrupts the kernel and waits for it to become idle. If that cannot be confirmed, the message says the code may still be running.
- `k.interrupt()` stops the current code. `k.restart()` restarts your own kernel and reconnects.
- Pictures are not returned, `input()` does not work, and very long output is held in memory, so print less in long loops.

## Kernel cleanup

Kernels pile up when a program crashes before `close()`. Above about 10, new ones can fail with HTTP 500.

Deleting a kernel kills everything started inside it and loses the variables of any Notebook using it.

1. Preview: `python jupyter/cleanup-kernels.py --dry-run` (use `py` if `python` is not found).
2. Check that every kernel it lists for deletion is yours and that no long task is running inside one.
3. Delete: `python jupyter/cleanup-kernels.py --i-confirm-long-tasks-are-wmi`.

If you are not sure whose a kernel is, leave it and ask the user.

## Sign-in fails with the right password

Check in this order, and reset the password only at the end:

1. The password file is one line, with no spaces after it and no hidden mark (BOM) before it.
2. The saved password hash is in the Windows profile that Tray uses (`UserProfile` in its settings).
3. `jupyter_server_config.py` and `jupyter_server_config.json` do not both exist and disagree.
4. If the check on the PC passes but Muse still fails, compare Muse's own `config.json` and password file.
