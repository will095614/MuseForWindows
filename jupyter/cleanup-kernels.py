#!/usr/bin/env python3
"""Delete idle kernels that Muse created and left behind. Nobody else's.

Normal code does not need this: JupyterKernel.close() deletes its own
kernel. A crash can skip that. kernel.py keeps a record of every kernel it
creates (see "Kernels Muse created" in driver.py), and this script deletes
only kernels in that record. Anything else may be the user's open Notebook
or another program's work, so it is listed and left alone.

    python cleanup-kernels.py --dry-run
    python cleanup-kernels.py --i-confirm-long-tasks-are-wmi

Deleting a kernel kills everything started inside it, so the second form
needs the flag: it confirms that long tasks were started with wmi-run.ps1.

A kernel that is busy, just starting, or has a connection is always kept.
``--also ID`` deletes one kernel that is not in the record. Use it only for
an ID the user has looked at and agreed to. Standard library only.
"""
import argparse
import datetime
import os
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import driver


_STARTING_MINUTES = 10


def _in_use(kernel, now=None):
    # A connected kernel may be an open Notebook or another Muse session.
    if kernel.get("execution_state") == "busy" or (kernel.get("connections") or 0) > 0:
        return True
    if kernel.get("execution_state") != "starting":
        return False
    # Really starting only for a while. A kernel nobody ever connected to
    # says "starting" forever, and that is what a crash leaves behind.
    try:
        last = datetime.datetime.fromisoformat(
            str(kernel.get("last_activity")).replace("Z", "+00:00"))
        now = now or datetime.datetime.now(datetime.timezone.utc)
        return now - last < datetime.timedelta(minutes=_STARTING_MINUTES)
    except (TypeError, ValueError):
        return True


def plan(kernels, mine, also=()):
    """Split into (delete, in use so kept, not Muse's)."""
    delete, in_use, others = [], [], []
    for k in kernels:
        kid = k.get("id")
        if not kid or (kid not in mine and kid not in also):
            others.append(k)
        elif _in_use(k):
            in_use.append(k)
        else:
            delete.append(k)
    return delete, in_use, others


def _show(label, kernels):
    for k in kernels:
        print("  %-10s %s  state=%s  last_activity=%s" % (
            label, k.get("id"), k.get("execution_state") or "unknown",
            k.get("last_activity") or "unknown"))


def main():
    parser = argparse.ArgumentParser(
        description="Delete idle kernels that Muse created and left behind.")
    parser.add_argument("--dry-run", action="store_true",
                        help="Show what would be deleted. Deletes nothing.")
    parser.add_argument("--i-confirm-long-tasks-are-wmi", action="store_true",
                        help="Required to delete: long tasks were started with "
                             "wmi-run.ps1, so deleting kernels cannot kill them.")
    parser.add_argument("--also", metavar="ID", action="append", default=[],
                        help="Also delete this kernel, which is not in Muse's record. "
                             "Only for an ID the user agreed to. Repeat for more.")
    parser.add_argument("--config", default=None,
                        help="Path to config.json (default: next to driver.py).")
    args = parser.parse_args()

    if not args.dry_run and not args.i_confirm_long_tasks_are_wmi:
        print(driver.explain(
            "Nothing was deleted.",
            "Deleting a kernel also stops everything that was started inside it.",
            "Look first with --dry-run. If no long task is running in those kernels, "
            "run again with --i-confirm-long-tasks-are-wmi."))
        sys.exit(2)

    try:
        opener, cj, base = driver.login_session(driver.load_config(args.config))
        kernels = driver.list_kernels(opener, cj, base=base)
    except (OSError, ValueError, RuntimeError) as e:
        print("ERROR:", e)
        sys.exit(1)

    mine = driver.recorded_kernels(base)
    alive = {k.get("id") for k in kernels}
    unknown = [kid for kid in args.also if kid not in alive]
    if unknown:
        print("ERROR:", driver.explain(
            "A kernel named with --also does not exist.", "Nothing was deleted.",
            "Copy the full ID from --dry-run.", ", ".join(unknown)))
        sys.exit(1)
    delete, in_use, others = plan(kernels, mine, set(args.also))

    print("%d kernel(s) on the PC: %d to delete, %d in use and kept, %d not Muse's."
          % (len(kernels), len(delete), len(in_use), len(others)))
    _show("DELETE", delete)
    _show("IN USE", in_use)
    _show("NOT MUSE'S", others)
    if others:
        print("Kernels that are not Muse's are never deleted here. If they are piling up, "
              "show the list to the user and let them decide. Restart Jupyter in the Tray "
              "menu clears every kernel, and stops any work running in them.")

    kept = [k["id"] for k in in_use if k["id"] in args.also]
    if kept:
        print("Named with --also but in use, or started in the last %d minutes, so kept: %s"
              % (_STARTING_MINUTES, ", ".join(kept)))

    if args.dry_run:
        print("Preview only. Nothing was deleted.")
        return

    # Kernels that are already gone need no record.
    for kid in mine - alive:
        driver.forget_kernel(kid)

    failed = []
    for k in delete:
        kid = k["id"]
        try:
            req = urllib.request.Request(base + "/api/kernels/" + kid, method="DELETE")
            xsrf = driver._xsrf(cj)
            if xsrf:
                req.add_header("X-XSRFToken", xsrf)
            with opener.open(req, timeout=30) as r:
                r.read()
        except urllib.error.HTTPError as e:
            if e.code != 404:
                failed.append("%s: %s" % (kid, e))
                continue
        except OSError as e:
            failed.append("%s: %s" % (kid, e))
            continue
        driver.forget_kernel(kid)
    print("Deleted %d kernel(s)." % (len(delete) - len(failed)))
    if failed:
        print("ERROR:", driver.explain(
            "%d kernel(s) could not be deleted." % len(failed),
            "They are still running on the PC.",
            "Try again. If it keeps failing, choose Restart Jupyter in the Tray menu "
            "when no work is running.", "; ".join(failed)))
        sys.exit(1)


if __name__ == "__main__":
    main()
