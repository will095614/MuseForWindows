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
- ``close()`` closes the websocket and deletes the kernel, retrying
  the DELETE a few times and logging failures instead of silently
  dropping them. Call it when done: kernels left behind accumulate
  on the server, and too many of them make kernel creation fail. See
  ``cleanup-kernels.py`` for sweeping up leftovers.
- If the kernel disappears from the server while ``execute()`` waits
  for output, that is reported as a distinct ``KernelDiedError``,
  not as a bare timeout.
- Long-running work must NOT be started through a kernel: deleting a
  kernel kills its whole detached process tree. Launch long tasks via
  ``wmi-run.ps1`` instead.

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
        import websocket
        self.session_obj = _Session()
        k = self.session_obj._api("POST", "/api/kernels", {"name": "python3"})
        self.kernel_id = k["id"]
        try:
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
            self.session = uuid.uuid4().hex
            self._drain_startup()
        except Exception:
            self.close()
            raise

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

    def _kernel_alive(self):
        """True if this kernel still exists on the server (REST check).

        A 404 means the kernel is gone. Any other outcome -- the
        kernel is listed, or the server cannot be reached well enough
        to tell -- is treated as alive, so a transient network blip
        is never mistaken for a dead kernel.
        """
        try:
            self.session_obj._api("GET", "/api/kernels/%s" % self.kernel_id)
            return True
        except urllib.error.HTTPError as e:
            return e.code != 404
        except Exception:
            return True

    def execute(self, code, timeout=300):
        """Run code; returns (combined_text, error_text_or_None, timed_out).

        Raises KernelDiedError if the kernel disappears from the
        server while waiting for output, instead of reporting that
        as a bare timeout. Raises RuntimeError if the websocket closes
        or errors repeatedly while waiting. A genuine timeout (kernel
        alive, code still running) still returns timed_out=True.
        """
        import websocket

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
        self.ws.settimeout(10)
        idle = False
        consecutive_errors = 0
        while time.time() < deadline and not idle:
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
        return "".join(out), "".join(err) or None, not idle

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass
        last_error = None
        for attempt in range(1, _CLOSE_DELETE_ATTEMPTS + 1):
            try:
                self.session_obj._api(
                    "DELETE", "/api/kernels/%s" % self.kernel_id
                )
                return
            except Exception as e:
                last_error = e
                print(
                    "warning: DELETE kernel %s failed (attempt %d/%d): %s"
                    % (self.kernel_id, attempt, _CLOSE_DELETE_ATTEMPTS, e),
                    file=sys.stderr,
                )
                if attempt < _CLOSE_DELETE_ATTEMPTS:
                    time.sleep(_CLOSE_DELETE_RETRY_DELAY_SECONDS)
        print(
            "warning: could not delete kernel %s after %d attempts: %s; "
            "it may still be running on the server -- sweep it with "
            "cleanup-kernels.py"
            % (self.kernel_id, _CLOSE_DELETE_ATTEMPTS, last_error),
            file=sys.stderr,
        )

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
    print("closed")


if __name__ == "__main__":
    main()
