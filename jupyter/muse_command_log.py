#!/usr/bin/env python3
"""Keep a record on the PC of the commands run through Jupyter.

It runs inside each kernel on the PC, as an IPython extension, so it does
not depend on which copy of kernel.py Muse uses, and it works before
anyone has signed in to Windows. "View command log" in the Tray menu shows
the record.

    <jupyter-env python> muse_command_log.py --install | --remove | --status

Each command writes two lines of JSON to muse-commands.log in
MuseBridge\\Tray\\command-log: one when it starts and one when it ends. So a command that crashes the
kernel is still there, with no end.

What it does not do:
- It does not record output, or files read and written directly through
  Jupyter's file API.
- It hides values that look like passwords or keys. It cannot recognise
  every secret.
- It is a record for looking things up, not proof. Code in a kernel runs as
  the same user and could change the file.

Commands can be private, so --install makes the folder readable only by this
account, Administrators, and SYSTEM. Without that folder nothing is recorded.

Recording must never break the user's code, so every fault while recording is
ignored.
"""
import argparse
import datetime
import inspect
import itertools
import json
import os
import re
import subprocess
import sys
import time

LOG_NAME = "muse-commands.log"
MAX_LOG_BYTES = 5 * 1024 * 1024   # then it becomes .1, replacing the old one
MAX_CODE_CHARS = 20000            # per command
_MASK_INPUT_CHARS = 60000

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(_ROOT, "MuseBridge", "Tray", "command-log")

# ---------- Hiding secrets ----------

# Every repeat below has an upper limit, so odd input cannot make the search
# slow: this runs before each of the user's commands.
_NAME = (r"(?:api[-_ ]?key|access[-_]?key|private[-_]?key|secret[-_]?key|token|passwd"
         r"|password|passphrase|pwd|secret|credentials?|authorization)")
_VALUE = (r"""(?:\"{3}.{0,4000}?\"{3}|'{3}.{0,4000}?'{3}|"(?:[^"\\\n]|\\.){0,4000}"?"""
          r"""|'(?:[^'\\\n]|\\.){0,4000}'?|[^\s"'&|;>,)\]}]{1,4000})""")
_FLAGS = re.IGNORECASE | re.DOTALL
_MASKS = (
    # -----BEGIN ... PRIVATE KEY----- blocks
    (re.compile(r"-----BEGIN [A-Z ]{0,40}PRIVATE KEY-----.{0,8000}?"
                r"(?:-----END [A-Z ]{0,40}PRIVATE KEY-----|\Z)", re.DOTALL), "***"),
    # https://user:password@host
    (re.compile(r"(://[^\s/:@\"']{1,200}:)[^\s/@\"']{1,200}(@)"), r"\1***\2"),
    (re.compile(r"\b(Bearer|Basic)\s{1,5}[A-Za-z0-9._~+/=-]{8,4000}", re.IGNORECASE), r"\1 ***"),
    # Well-known shapes: GitHub, OpenAI style, Google, Slack, AWS, Tailscale, JWT,
    # Google sign-in codes
    (re.compile(r"\b(?:gh[opsur]_[A-Za-z0-9]{20,255}|github_pat_\w{20,255}|sk-[A-Za-z0-9_-]{16,255}"
                r"|AIza[A-Za-z0-9_-]{30,255}|ya29\.[A-Za-z0-9_-]{20,2000}|xox[abprs]-[A-Za-z0-9-]{10,255}"
                r"|AKIA[A-Z0-9]{16}|tskey-[A-Za-z0-9-]{10,255}"
                r"|eyJ[A-Za-z0-9_-]{8,2000}\.[A-Za-z0-9_-]{8,4000}(?:\.[A-Za-z0-9_-]{0,2000})?"
                r"|4/0[A-Za-z0-9_-]{20,255})"), "***"),
    # password = "x", "api_key": "x", env["TOKEN"] = "x", PASSWORD=x
    (re.compile(r"(" + _NAME + r"\w{0,40}[\"']?\s{0,5}\]?\s{0,5}(?::=|[:=](?!=))\s{0,5}[rbfu]{0,2})"
                + _VALUE, _FLAGS), r"\1***"),
    # --password x
    (re.compile(r"(\s--?[\w-]{0,40}?" + _NAME + r"\s{1,5})" + _VALUE, _FLAGS), r"\1***"),
)


def mask(text):
    """Hide values that look like secrets. Best effort."""
    for pattern, replacement in _MASKS:
        text = pattern.sub(replacement, text)
    return text


def _prepare(code):
    """(text to store, was it shortened)"""
    code = code if isinstance(code, str) else str(code)
    # Mask first: cutting first could split a secret so it is not recognised.
    text = mask(code[:_MASK_INPUT_CHARS])
    return text[:MAX_CODE_CHARS], len(code) > _MASK_INPUT_CHARS or len(text) > MAX_CODE_CHARS


# ---------- Writing ----------

def _utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(
        timespec="milliseconds").replace("+00:00", "Z")


class _Lock:
    """One writer at a time across kernels. Gives up quickly, never blocks work."""

    def __init__(self, path):
        self.f = None
        try:
            import msvcrt
            self.f = open(path, "a+b")
            for _ in range(20):
                try:
                    self.f.seek(0)
                    msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
                    return
                except OSError:
                    time.sleep(0.01)
        except Exception:
            pass

    def release(self):
        if self.f is not None:
            try:
                import msvcrt
                self.f.seek(0)
                msvcrt.locking(self.f.fileno(), msvcrt.LK_UNLCK, 1)
            except Exception:
                pass
            self.f.close()


def write_event(event, log_dir=None):
    """Append one event. Returns True if it was written. Never raises."""
    try:
        folder = log_dir or LOG_DIR
        if not os.path.isdir(folder):
            return False
        path = os.path.join(folder, LOG_NAME)
        # ensure_ascii also turns broken characters into plain escapes.
        line = (json.dumps(event, ensure_ascii=True) + "\n").encode("ascii")
        lock = _Lock(path + ".lock")
        try:
            try:
                if os.path.getsize(path) > MAX_LOG_BYTES:
                    os.replace(path, path + ".1")
            except OSError:
                pass   # no file yet, or it is open somewhere; try again next time
            for _ in range(5):
                try:
                    with open(path, "ab") as f:
                        f.write(line)
                    return True
                except OSError:   # wmi-run.ps1 is writing
                    time.sleep(0.02)
        finally:
            lock.release()
    except Exception:
        pass
    return False


# ---------- Inside the kernel ----------

def _source(kernel):
    try:
        header = (kernel.get_parent("shell") or {}).get("header") or {}
        return "Muse" if header.get("username") == "muse" else "Notebook"
    except Exception:
        return "Notebook"


def _recorder(kernel, do_execute):
    """Wrap the kernel's own execute function.

    IPython's cell events miss "silent" requests and code sent as a user
    expression. Everything a client asks this kernel to run passes here.
    """
    prefix = "%s-%d" % (os.getpid(), int(time.time()))
    numbers = itertools.count(1)

    def begin(code, silent, expressions):
        try:
            code = code if isinstance(code, str) else str(code)
            if expressions:
                code += "".join("\n# expression %s:\n%s" % (k, v) for k, v in dict(expressions).items())
            if not code.strip():
                return None
            text, cut = _prepare(code)
            event = {"v": 1, "t": _utc_now(), "ev": "start", "id": "%s-%d" % (prefix, next(numbers)),
                     "kind": "command", "who": _source(kernel), "pid": os.getpid(), "code": text}
            if cut:
                event["cut"] = True
            if silent:
                event["silent"] = True
            write_event(event)
            return event["id"], time.monotonic()
        except Exception:
            return None

    def end(started, ok, error=None):
        if started is None:
            return
        try:
            event = {"v": 1, "t": _utc_now(), "ev": "end", "id": started[0], "ok": bool(ok),
                     "ms": int((time.monotonic() - started[1]) * 1000)}
            if error:
                event["error"] = str(error)[:100]   # the type only; messages can hold data
            write_event(event)
        except Exception:
            pass

    async def recorded(code, silent, store_history=True, user_expressions=None, *args, **kwargs):
        started = begin(code, silent, user_expressions)
        try:
            reply = do_execute(code, silent, store_history, user_expressions, *args, **kwargs)
            if inspect.isawaitable(reply):
                reply = await reply
        except BaseException as e:
            end(started, False, type(e).__name__)
            raise
        status = reply.get("status") if isinstance(reply, dict) else None
        end(started, status == "ok", reply.get("ename") if status == "error" else None)
        return reply

    return recorded


def load_ipython_extension(ip):
    try:
        kernel = ip.kernel
        if getattr(kernel, "_muse_command_log", False):
            return
        kernel.do_execute = _recorder(kernel, kernel.do_execute)
        kernel._muse_command_log = True
    except Exception:
        pass


# ---------- Installing ----------

_MARK = "# Written by MuseForWindows (muse_command_log.py --install)."
_CONFIG = _MARK + '''
# Loads the command record in every kernel of this environment. A fault here
# must never stop a kernel from starting.
try:
    import importlib.util, os, sys
    _path = os.path.join(os.path.dirname(sys.prefix), "jupyter", "muse_command_log.py")
    _spec = importlib.util.spec_from_file_location("muse_command_log", _path)
    _module = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_module)
    sys.modules["muse_command_log"] = _module
    get_config().InteractiveShellApp.extensions.append("muse_command_log")
except Exception:
    pass
'''


def _config_path():
    return os.path.join(sys.prefix, "etc", "ipython", "ipython_kernel_config.py")


def installed():
    """True, False, or None when somebody else's file is in the way."""
    try:
        with open(_config_path(), encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        return False
    except (OSError, UnicodeDecodeError):
        return None
    if not text.startswith(_MARK):
        return None
    return text == _CONFIG


def _make_private_folder():
    """Create the log folder and keep other accounts out. Raises on failure."""
    os.makedirs(LOG_DIR, exist_ok=True)

    def run_headless(*cmd):
        return subprocess.run(cmd, capture_output=True, text=True, errors="replace",
                              stdin=subprocess.DEVNULL, timeout=30,
                              creationflags=subprocess.CREATE_NO_WINDOW)

    me = re.search(r"S-1-[0-9-]+", run_headless("whoami.exe", "/user", "/fo", "csv", "/nh").stdout)
    if not me:
        raise OSError("could not find out which account this is")
    done = run_headless("icacls.exe", LOG_DIR, "/inheritance:r", "/grant:r",
                        *["*%s:(OI)(CI)F" % sid for sid in (me.group(0), "S-1-5-18", "S-1-5-32-544")])
    if done.returncode != 0:
        raise OSError("icacls: %s" % (done.stderr or done.stdout).strip()[-200:])


def main():
    parser = argparse.ArgumentParser(description="Turn the command record on or off.")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--install", action="store_true", help="Turn it on, or update it.")
    action.add_argument("--remove", action="store_true", help="Turn it off. Keeps the record.")
    action.add_argument("--status", action="store_true", help="Say whether it is on.")
    args = parser.parse_args()

    expected = os.path.normcase(os.path.realpath(os.path.join(_ROOT, "jupyter-env")))
    if os.path.normcase(os.path.realpath(sys.prefix)) != expected:
        print("ERROR: This must run with the Python inside jupyter-env.\n"
              "  What it means: nothing was changed.\n"
              "  Next step: run <MuseForWindows>\\jupyter-env\\Scripts\\python.exe with this script.\n"
              "  Detail: running in %s" % sys.prefix)
        sys.exit(1)
    path = _config_path()
    state = installed()
    if args.status:
        print({True: "Command record: on", False: "Command record: off",
               None: "Command record: off (another program's file is in the way: %s)" % path}[state])
        return
    if state is None and os.path.exists(path):
        print("ERROR: Another program's settings file is in the way.\n"
              "  What it means: nothing was changed, and the command record is off.\n"
              "  Next step: ask the user whether that file may be moved away.\n"
              "  Detail: %s" % path)
        sys.exit(1)
    if args.remove:
        if os.path.exists(path):
            os.remove(path)
        print("Command record: off. New kernels are not recorded. The existing record was kept.")
        return
    try:
        _make_private_folder()
    except (OSError, subprocess.SubprocessError) as e:
        print("ERROR: The folder for the record could not be made private.\n"
              "  What it means: the command record was not turned on. The bridge is not affected.\n"
              "  Next step: run this again in an administrator PowerShell.\n"
              "  Detail: %s" % e)
        sys.exit(1)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(_CONFIG)
    print("Command record: on. It starts with the next kernel.")


if __name__ == "__main__":
    main()
