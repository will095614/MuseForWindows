#!/usr/bin/env python3
"""Execute Python code on the local Windows PC via Jupyter kernels.

Extracted from the personal driver/kernel pair and de-secreted: the host,
ports, and password file all come from ``config.json`` (see driver.py),
nothing is hardcoded here.

The original ``kernel.py`` depended on a separate ``term.py`` module
(``JupyterTerminal``: login session, JSON API helper, proxy parts). That
module is out of scope for this repo, so its session logic is folded into
this file as ``_Session``; the kernel behaviour itself is unchanged.

Behaviour kept from the original:
- Every ``JupyterKernel()`` creates a brand-new ``python3`` kernel on the
  server and opens its websocket channels; it does NOT reuse kernels.
- ``close()`` closes the websocket and deletes the kernel (only the
  one this object created), retrying the DELETE a few times and
  logging failures to stderr instead of silently dropping them or
  raising over the main flow. Prefer ``with JupyterKernel() as k:``;
  an ``atexit`` hook also calls ``close()`` as a backstop if the
  caller forgets. Auto-delete on close is the primary defence
  against accumulation (too many kernels make kernel creation
  fail); ``cleanup-kernels.py`` is only a manual fallback for
  kernels leaked by crashes or older code. Before closing, make
  sure no long-running process is attached to the kernel (see
  below).
- If the kernel disappears from the server while ``execute()`` waits
  for output, that is reported as a distinct ``KernelDiedError``,
  not as a bare timeout.
- Long-running work must NOT be started through a kernel: deleting a
  kernel kills its whole detached process tree. Launch long tasks via
  ``wmi-run.ps1`` instead.
- Headless-only: code sent to ``execute()`` runs on the user's desktop
  session, so every subprocess it spawns must use
  ``creationflags=subprocess.CREATE_NO_WINDOW`` (PowerShell also
  ``-NoProfile -WindowStyle Hidden``; WMI launches need both
  ``Win32_ProcessStartup`` ``ShowWindow = [uint16]0`` and
  ``-WindowStyle Hidden``). Never ``os.system()`` and never pop a
  PowerShell/console window on the user's desktop.

Requires the ``websocket-client`` package (``import websocket``).
"""
import datetime
import json
import os
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import weakref

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import driver


class KernelDiedError(RuntimeError):
    """The kernel disappeared from the server while waiting for output.

    Distinct from a plain timeout: a timeout means the code ran long,
    this means the kernel itself is gone (crashed, deleted, or the
    server restarted it away).
    """


# How many times close() retries the DELETE, and the pause between tries.
_CLOSE_DELETE_ATTEMPTS = 3
_CLOSE_DELETE_RETRY_DELAY_SECONDS = 1

# How long execute() waits after auto-interrupt to confirm the kernel
# returns to idle, and how often it polls websocket/REST while waiting.
_TIMEOUT_INTERRUPT_WAIT_SECONDS = 10
_TIMEOUT_INTERRUPT_POLL_INTERVAL = 0.5


def _cleanup_kernel(ws_box, session_obj, kernel_id):
    """Close websocket and delete kernel on the server (used by close() and weakref.finalize)."""
    ws = ws_box[0]
    ws_box[0] = None
    if ws is not None:
        try:
            ws.close()
        except Exception:
            pass
    if not kernel_id:
        return
    last_error = None
    for attempt in range(1, _CLOSE_DELETE_ATTEMPTS + 1):
        try:
            session_obj._api("DELETE", "/api/kernels/%s" % kernel_id)
            return
        except urllib.error.HTTPError as e:
            if e.code == 404:
                # Kernel is already gone on the server (died or externally deleted).
                return
            last_error = e
            print(
                "warning: DELETE kernel %s failed (attempt %d/%d): %s"
                % (kernel_id, attempt, _CLOSE_DELETE_ATTEMPTS, e),
                file=sys.stderr,
            )
            if attempt < _CLOSE_DELETE_ATTEMPTS:
                time.sleep(_CLOSE_DELETE_RETRY_DELAY_SECONDS)
        except Exception as e:
            last_error = e
            print(
                "warning: DELETE kernel %s failed (attempt %d/%d): %s"
                % (kernel_id, attempt, _CLOSE_DELETE_ATTEMPTS, e),
                file=sys.stderr,
            )
            if attempt < _CLOSE_DELETE_ATTEMPTS:
                time.sleep(_CLOSE_DELETE_RETRY_DELAY_SECONDS)
    print(
        "warning: could not delete kernel %s after %d attempts: %s; "
        "it may still be running on the server -- sweep it with "
        "cleanup-kernels.py"
        % (kernel_id, _CLOSE_DELETE_ATTEMPTS, last_error),
        file=sys.stderr,
    )


class _Session:
    """One logged-in Jupyter HTTP session (folded in from term.py)."""

    def __init__(self):
        self.opener, self.cj, self.base = driver.login_session()
        self.cookie_header = driver.cookie_header(self.cj)

    def _api(self, method, path, body=None):
        url = self.base + path
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        xsrf = driver._xsrf(self.cj)
        if xsrf:
            req.add_header("X-XSRFToken", xsrf)
        with self.opener.open(req, timeout=30) as r:
            raw = r.read().decode("utf-8")
            return json.loads(raw) if raw else {}


class JupyterKernel:
    def __init__(self):
        self.ws = None
        self._ws_box = [None]
        self.kernel_id = None
        self._closed = False
        self._finalizer = None
        self.last_timeout_idle_confirmed = None
        self.session_obj = _Session()
        k = self.session_obj._api("POST", "/api/kernels", {"name": "python3"})
        self.kernel_id = k["id"]
        # weakref.finalize runs on GC and at interpreter exit (atexit)
        # without holding a strong reference to self, and is detached by close().
        self._finalizer = weakref.finalize(
            self, _cleanup_kernel, self._ws_box, self.session_obj, self.kernel_id
        )
        try:
            self._connect_ws()
        except BaseException:
            self.close()
            raise

    def _connect_ws(self):
        import websocket
        ws_url = (
            self.session_obj.base.replace("http://", "ws://")
            + "/api/kernels/%s/channels" % self.kernel_id
        )
        phost, pport = driver.proxy_parts(
            urllib.parse.urlparse(self.session_obj.base).hostname)
        kwargs = {
            "cookie": self.session_obj.cookie_header,
            "timeout": 30,
        }
        if phost:
            kwargs.update({"http_proxy_host": phost, "http_proxy_port": pport})
        self.ws = websocket.create_connection(ws_url, **kwargs)
        self._ws_box[0] = self.ws
        self.session = uuid.uuid4().hex
        self._drain_startup()

    def _drain_startup(self):
        self.ws.settimeout(3)
        try:
            while True:
                msg = json.loads(self.ws.recv())
                if msg.get("msg_type") == "status" and msg["content"].get(
                    "execution_state"
                ) == "idle":
                    break
        except Exception:
            pass

    def _query_kernel_status(self):
        """Return (alive, execution_state) from a single REST lookup.

        A 404 means the kernel is gone: (False, None).
        A successful lookup returns (True, execution_state).
        Any other error (transient network blip) returns (True, None) so
        a blip is neither mistaken for a dead kernel nor for an idle one.
        """
        if self._closed or not self.kernel_id:
            return False, None
        try:
            info = self.session_obj._api("GET", "/api/kernels/%s" % self.kernel_id)
            return True, info.get("execution_state")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return False, None
            return True, None
        except Exception:
            return True, None

    def _kernel_alive(self):
        """True if this kernel still exists on the server (REST check).

        A 404 means the kernel is gone. Any other outcome -- the
        kernel is listed, or the server cannot be reached well enough
        to tell -- is treated as alive, so a transient network blip
        is never mistaken for a dead kernel.
        """
        alive, _ = self._query_kernel_status()
        return alive

    def state(self):
        """Return this kernel's execution_state ('idle'/'busy'/'starting'/...)
        from the server, or None if it cannot be determined.

        Useful after an execute() timeout whose auto-interrupt could not
        confirm idle: verify whether the code is still running ('busy')
        before calling restart() or close().
        """
        if self._closed or not self.kernel_id:
            return None
        _, exec_state = self._query_kernel_status()
        return exec_state

    def _wait_for_idle_after_interrupt(self, msg_id, out, err,
                                       wait_seconds=None,
                                       poll_interval=None):
        """Wait after sending interrupt() until the kernel confirms idle.

        Drains websocket messages for msg_id while polling REST kernel
        status. Raises KernelDiedError if the kernel disappears (HTTP 404).
        Returns (confirmed_idle, last_observed_state).
        """
        import websocket

        if wait_seconds is None:
            wait_seconds = _TIMEOUT_INTERRUPT_WAIT_SECONDS
        if poll_interval is None:
            poll_interval = _TIMEOUT_INTERRUPT_POLL_INTERVAL
        wait_deadline = time.time() + max(0.0, wait_seconds)
        ws_usable = self.ws is not None
        confirmed_idle = False
        last_state = None
        timeout_excs = (websocket.WebSocketTimeoutException, TimeoutError, socket.timeout)

        while time.time() < wait_deadline and not confirmed_idle:
            remaining = wait_deadline - time.time()
            if remaining <= 0:
                break
            if ws_usable:
                self.ws.settimeout(min(poll_interval, max(0.05, remaining)))
                try:
                    msg = json.loads(self.ws.recv())
                    mt = msg.get("msg_type")
                    content = msg.get("content", {})
                    if mt == "stream":
                        (out if content.get("name") == "stdout" else err).append(
                            content.get("text", "")
                        )
                    elif mt == "execute_result":
                        out.append(content.get("data", {}).get("text/plain", ""))
                    elif mt == "error":
                        err.append("\n".join(content.get("traceback", [])))
                    elif mt == "status" and content.get("execution_state") == "idle":
                        if (msg.get("parent_header") or {}).get("msg_id") == msg_id:
                            confirmed_idle = True
                            last_state = "idle"
                            break
                    continue
                except timeout_excs:
                    pass
                except Exception:
                    ws_usable = False

            alive, exec_state = self._query_kernel_status()
            if not alive:
                raise KernelDiedError(
                    "kernel %s died while waiting for idle after timeout "
                    "interrupt of execute_request %s" % (self.kernel_id, msg_id)
                )
            if exec_state is not None:
                last_state = exec_state
            if exec_state == "idle":
                confirmed_idle = True
                break
            if not ws_usable:
                sleep_for = min(poll_interval, max(0.0, wait_deadline - time.time()))
                if sleep_for > 0:
                    time.sleep(sleep_for)

        if not confirmed_idle:
            alive, exec_state = self._query_kernel_status()
            if not alive:
                raise KernelDiedError(
                    "kernel %s died while waiting for idle after timeout "
                    "interrupt of execute_request %s" % (self.kernel_id, msg_id)
                )
            if exec_state is not None:
                last_state = exec_state
            if exec_state == "idle":
                confirmed_idle = True
        return confirmed_idle, last_state

    def interrupt(self):
        """Send an interrupt request to this kernel via Jupyter REST API."""
        if self._closed or not self.kernel_id:
            raise RuntimeError("cannot interrupt a closed kernel")
        self.session_obj._api("POST", "/api/kernels/%s/interrupt" % self.kernel_id)

    def restart(self):
        """Restart this kernel via Jupyter REST API and reconnect its websocket."""
        if self._closed or not self.kernel_id:
            raise RuntimeError("cannot restart a closed kernel")
        if self.ws is not None:
            try:
                self.ws.close()
            except Exception:
                pass
            self.ws = None
            self._ws_box[0] = None
        self.session_obj._api("POST", "/api/kernels/%s/restart" % self.kernel_id)
        self._connect_ws()

    def execute(self, code, timeout=300):
        """Run code; returns (combined_text, error_text_or_None, timed_out).

        Raises RuntimeError if the kernel is already closed.
        Raises KernelDiedError if the kernel disappears from the
        server while waiting for output (or during timeout recovery),
        instead of reporting that as a bare timeout. Raises RuntimeError
        if the websocket closes or errors repeatedly while waiting.
        On a genuine timeout (kernel alive, code still running),
        automatically sends interrupt() and waits briefly to confirm the
        kernel returns to idle before returning timed_out=True. If idle
        cannot be confirmed (for example, a blocking native call or failed
        interrupt), reports clearly on stderr and in error_text that the
        code may still be running and never claims it stopped. Rich output
        (images) is not returned, input() cannot work (allow_stdin is off),
        and output is accumulated in memory, so cap prints in long loops.
        """
        if self._closed or self.ws is None:
            raise RuntimeError("cannot execute on a closed kernel")
        import websocket

        self.last_timeout_idle_confirmed = None

        msg_id = uuid.uuid4().hex
        req = {
            "header": {"msg_id": msg_id, "msg_type": "execute_request",
                       "username": "muse", "session": self.session,
                       "date": datetime.datetime.now(
                           datetime.timezone.utc).isoformat().replace(
                               "+00:00", "Z"),
                       "version": "5.3"},
            "parent_header": {}, "metadata": {},
            "content": {"code": code, "silent": False, "store_history": False,
                        "user_expressions": {}, "allow_stdin": False},
            "channel": "shell",
        }
        self.ws.send(json.dumps(req))
        out, err = [], []
        deadline = time.time() + timeout
        idle = False
        consecutive_errors = 0
        while time.time() < deadline and not idle:
            remaining = deadline - time.time()
            if remaining <= 0:
                break
            self.ws.settimeout(min(10, max(0.1, remaining)))
            try:
                msg = json.loads(self.ws.recv())
                consecutive_errors = 0
            except (websocket.WebSocketTimeoutException, TimeoutError, socket.timeout):
                # Normal 10 s poll window while long-running code emits no
                # output; only verify the kernel itself has not vanished.
                if not self._kernel_alive():
                    raise KernelDiedError(
                        "kernel %s died while waiting for output of "
                        "execute_request %s" % (self.kernel_id, msg_id)
                    )
                continue
            except Exception as e:
                # Non-timeout socket failure: distinguish dead kernel from
                # lost websocket so we never spin hammering REST for 300 s.
                if not self._kernel_alive():
                    raise KernelDiedError(
                        "kernel %s died while waiting for output of "
                        "execute_request %s" % (self.kernel_id, msg_id)
                    )
                consecutive_errors += 1
                if isinstance(e, websocket.WebSocketConnectionClosedException) or consecutive_errors >= 3:
                    raise RuntimeError(
                        "websocket connection lost for kernel %s while "
                        "waiting for execute_request %s: %s"
                        % (self.kernel_id, msg_id, e)
                    ) from e
                time.sleep(0.5)
                continue
            mt = msg.get("msg_type")
            content = msg.get("content", {})
            if mt == "stream":
                (out if content.get("name") == "stdout" else err).append(content.get("text", ""))
            elif mt == "execute_result":
                out.append(content.get("data", {}).get("text/plain", ""))
            elif mt == "error":
                err.append("\n".join(content.get("traceback", [])))
            elif mt == "status" and content.get("execution_state") == "idle":
                if (msg.get("parent_header") or {}).get("msg_id") == msg_id:
                    idle = True
        if not idle and not self._kernel_alive():
            raise KernelDiedError(
                "kernel %s died while waiting for output of "
                "execute_request %s" % (self.kernel_id, msg_id)
            )
        if not idle:
            # Auto-interrupt on timeout and wait to confirm the kernel
            # returns to idle before returning/reporting. Never claim the
            # code stopped unless idle is actually confirmed.
            interrupt_sent = False
            interrupt_error = None
            try:
                self.interrupt()
                interrupt_sent = True
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    raise KernelDiedError(
                        "kernel %s died during timeout interrupt for "
                        "execute_request %s" % (self.kernel_id, msg_id)
                    )
                interrupt_error = e
            except Exception as e:
                if not self._kernel_alive():
                    raise KernelDiedError(
                        "kernel %s died during timeout interrupt for "
                        "execute_request %s" % (self.kernel_id, msg_id)
                    )
                interrupt_error = e

            if interrupt_sent:
                confirmed_idle, final_state = self._wait_for_idle_after_interrupt(
                    msg_id, out, err
                )
            else:
                alive, final_state = self._query_kernel_status()
                if not alive:
                    raise KernelDiedError(
                        "kernel %s died during timeout interrupt for "
                        "execute_request %s" % (self.kernel_id, msg_id)
                    )
                confirmed_idle = final_state == "idle"

            self.last_timeout_idle_confirmed = confirmed_idle
            if confirmed_idle:
                if interrupt_sent:
                    print(
                        "warning: execute() timed out after %ss on kernel %s; "
                        "auto-interrupt sent and kernel confirmed idle."
                        % (timeout, self.kernel_id),
                        file=sys.stderr,
                    )
                else:
                    print(
                        "warning: execute() timed out after %ss on kernel %s; "
                        "auto-interrupt request failed (%s), but kernel state "
                        "is now confirmed idle."
                        % (timeout, self.kernel_id, interrupt_error),
                        file=sys.stderr,
                    )
            else:
                if interrupt_sent:
                    warn_msg = (
                        "execute() timed out after %ss on kernel %s; "
                        "auto-interrupt was sent, but kernel did not confirm "
                        "idle within %ss (state=%s) -- code may STILL BE "
                        "RUNNING. Do not report it stopped; check k.state() "
                        "and call k.restart() or k.close() before reusing."
                        % (timeout, self.kernel_id,
                           _TIMEOUT_INTERRUPT_WAIT_SECONDS, final_state)
                    )
                else:
                    warn_msg = (
                        "execute() timed out after %ss on kernel %s; "
                        "auto-interrupt failed (%s) and kernel idle could not "
                        "be confirmed (state=%s) -- code may STILL BE RUNNING. "
                        "Do not report it stopped; check k.state() and call "
                        "k.interrupt(), k.restart(), or k.close()."
                        % (timeout, self.kernel_id, interrupt_error, final_state)
                    )
                print("warning: " + warn_msg, file=sys.stderr)
                if err and not err[-1].endswith("\n"):
                    err.append("\n")
                err.append(warn_msg)
        return "".join(out), "".join(err) or None, not idle

    def close(self):
        if self._closed:
            return
        self._closed = True
        if self._finalizer is not None:
            self._finalizer.detach()
            self._finalizer = None
        self.ws = None
        _cleanup_kernel(self._ws_box, self.session_obj, self.kernel_id)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


def main():
    try:
        with JupyterKernel() as k:
            print("kernel:", k.kernel_id)
            out, err, to = k.execute(
                "import sys, os\n"
                "print(sys.executable)\n"
                "print(sys.platform)\n"
                "print(os.getcwd())\n"
            )
            print("--- out ---")
            print(out)
            print("--- err ---")
            print(err)
            print("timed_out:", to)
    except KernelDiedError as e:
        print("ERROR: kernel died:", e, file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print("ERROR: could not create/run kernel:", e, file=sys.stderr)
        print("If this is HTTP 500, kernels may have accumulated: run "
              "scripts/check-all and preview jupyter/cleanup-kernels.py "
              "--dry-run before deleting anything.", file=sys.stderr)
        sys.exit(1)
    print("closed")


if __name__ == "__main__":
    main()
