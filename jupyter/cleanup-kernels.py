#!/usr/bin/env python3
"""Fallback sweep: delete idle Jupyter kernels via the Jupyter API.

Normal code should not need this: JupyterKernel.close() auto-deletes
its own kernel. Use this only for kernels leaked by crashes or older
code that never closed.

Why this exists: every ``JupyterKernel()`` creates a new server kernel and
never reuses one. Normal code auto-deletes via ``JupyterKernel.close()``;
run this script only as a fallback when leaked kernels accumulate (too
many kernels make kernel creation start failing).

!!! READ THIS BEFORE RUNNING !!!
Deleting a kernel kills its whole detached process tree. Any long-running
task started from inside a kernel dies with the kernel. Long tasks must
be launched via ``wmi-run.ps1`` (WMI ``Win32_Process Create`` + status
file), which survives kernel cleanup. This script therefore refuses to
delete anything unless you confirm long tasks are WMI-launched:

    python cleanup-kernels.py --i-confirm-long-tasks-are-wmi

Use ``--dry-run`` to preview without deleting (no confirmation needed).

Keeps the ``--keep`` most recently active kernels (default 3) and deletes
the rest, oldest first. Only the standard library is used.
"""
import argparse
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import driver


def _last_activity(kernel):
    return kernel.get("last_activity") or ""


def main():
    parser = argparse.ArgumentParser(
        description="Delete idle Jupyter kernels, keeping the most recent few."
    )
    parser.add_argument(
        "--keep", type=int, default=3,
        help="How many of the most recently active kernels to keep (default: 3).",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="List what would be deleted without deleting anything.",
    )
    parser.add_argument(
        "--i-confirm-long-tasks-are-wmi", action="store_true",
        help="Required unless --dry-run: confirms every long-running task "
             "is launched via wmi-run.ps1, so deleting kernels cannot kill it.",
    )
    parser.add_argument(
        "--config", default=None,
        help="Path to config.json (default: config.json next to driver.py).",
    )
    args = parser.parse_args()

    if not args.dry_run and not args.i_confirm_long_tasks_are_wmi:
        print(
            "REFUSED: deleting a kernel kills its whole detached process tree.\n"
            "Long-running tasks must be launched via wmi-run.ps1 so they\n"
            "survive kernel cleanup. Re-run with\n"
            "  --i-confirm-long-tasks-are-wmi\n"
            "once that is true, or use --dry-run to preview only."
        )
        sys.exit(2)

    if args.keep < 0:
        parser.error("--keep must be zero or more.")

    try:
        opener, cj, base = driver.login_session(driver.load_config(args.config))
    except (FileNotFoundError, ValueError, RuntimeError) as e:
        print("ERROR:", e)
        sys.exit(1)

    kernels = driver.list_kernels(opener, cj, base=base)
    # "starting" kernels are not idle: deleting one can kill a kernel
    # that was just created and has not reached idle yet.
    # Connected kernels may be a Notebook the user still has open;
    # deleting one loses its variables. Treat them as busy.
    def _protected(k):
        return (k.get("execution_state") in ("busy", "starting")
                or (k.get("connections") or 0) > 0)
    busy = [k for k in kernels if _protected(k)]
    idle = [k for k in kernels if not _protected(k)]
    idle.sort(key=_last_activity)
    keep_idle = idle[-args.keep:] if args.keep else []
    keep = busy + keep_idle
    delete = idle[: len(idle) - len(keep_idle)] if args.keep else idle

    print("server:", base)
    print("kernels found: %d (protected busy/starting/connected: %d), keeping: %d, deleting: %d"
          % (len(kernels), len(busy), len(keep), len(delete)))
    for k in keep:
        state = k.get("execution_state") or "unknown"
        print("  KEEP   %s  state=%s  last_activity=%s" % (k.get("id"), state, _last_activity(k)))

    deleted = 0
    failed = 0
    for k in delete:
        kid = k.get("id")
        if not kid:
            failed += 1
            print("  FAILED (no id): %r" % (k,))
            continue
        state = k.get("execution_state") or "unknown"
        print("  DELETE %s  state=%s  last_activity=%s" % (kid, state, _last_activity(k)))
        if args.dry_run:
            continue
        try:
            req = urllib.request.Request(
                base + "/api/kernels/" + kid, method="DELETE"
            )
            xsrf = driver._xsrf(cj)
            if xsrf:
                req.add_header("X-XSRFToken", xsrf)
            with opener.open(req, timeout=30) as r:
                r.read()
            deleted += 1
        except Exception as e:
            failed += 1
            print("  FAILED %s: %s" % (kid, e))

    if args.dry_run:
        print("dry run: nothing deleted.")
    else:
        print("deleted: %d kernel(s), failed: %d." % (deleted, failed))
        if failed:
            print(
                "ERROR: %d kernel(s) could not be deleted; the ones "
                "listed as FAILED above are still running. Exiting "
                "non-zero so a caller does not mistake this for a "
                "clean sweep." % failed
            )
            sys.exit(1)


if __name__ == "__main__":
    main()
