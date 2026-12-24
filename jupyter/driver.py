#!/usr/bin/env python3
"""Login driver for a local JupyterLab reached over Tailscale.

De-secreted edition: no host, password, or personal path is hardcoded.
Everything machine-specific lives in ``config.json`` next to this file
(copy ``config.example.json`` to ``config.json`` and fill in your own
values; ``config.json`` must never be committed).

Behaviour kept from the original driver:
- Standard Jupyter ``/login`` flow (XSRF token + session cookie).
- Host allowlist enforced before connecting or sending login data: ``host``
  must be either a Tailscale IPv4 address in ``100.64.0.0/10`` or an
  explicitly approved Tailscale MagicDNS FQDN (``*.ts.net``). Any other IP
  or hostname (LAN, localhost, public host, bare short name) is rejected.
- The password is read from a local file on every login and is never
  printed, logged, or stored anywhere else.
- Configured port list (default ``[8888]``; add ``8889`` only if you
  manually switch Tray's ``Port`` setting and update firewall rules).
  Each port is probed a few times before giving up, and if no port
  answers, login fails with an explicit error instead of silently
  falling back to the first port.
- When this machine reaches the PC through a proxy, the proxy is used
  exactly as configured -- except for the known runtime proxy host,
  whose port is rewritten to the local proxy port (see ``_proxy_url``).
- Every error says what happened, what it means, and what to do next
  (see ``explain``); the technical detail comes last.

Also here, because every helper imports this file:
- ``--import-pairing`` takes the single file made by scripts/pair.ps1,
  tests it, and writes config.json and the password file from it.
- A record of the kernels Muse created (one small file each), so that
  cleanup-kernels.py can remove those and never anyone else's.

Requires only the standard library.
"""
import argparse
import http.cookiejar
import ipaddress
import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

_CONFIG_ENV_VAR = "MUSE_JUPYTER_CONFIG"
_DEFAULT_CONFIG_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "config.json"
)
_TAILSCALE_IPV4_NET = ipaddress.IPv4Network("100.64.0.0/10")
_TAILSCALE_DNS_SUFFIX = ".ts.net"
_DNS_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")

_config_cache = None
_base_cache = None

_NO_CONNECTION = "Muse cannot work on this PC yet. Nothing was run or changed."


def explain(what, means, next_step, detail=None):
    """One error text for people: what happened, what it means, what next."""
    text = "%s\n  What it means: %s\n  Next step: %s" % (what, means, next_step)
    if detail:
        text += "\n  Detail: %s" % detail
    return text


def _config_error(path, what, next_step, detail=None):
    return explain(what, "Muse has no valid connection settings, so it did not try to connect.",
                   next_step, ("%s (%s)" % (detail, path)) if detail else path)


def validate_host(host, source=None):
    """Validate that host is a bare Tailscale IPv4 address in 100.64.0.0/10
    or an approved Tailscale MagicDNS FQDN (*.ts.net).

    Keeps the bare-host format checks (no scheme, port, path, or
    placeholder) and rejects anything outside the Tailscale allowlist
    before any network connection or login POST can occur.
    """
    where = " (%s)" % source if source else ""
    host = str(host or "").strip()

    def refuse(what, detail):
        return ValueError(explain(
            what,
            "Nothing was sent. The password may only travel inside Tailscale.",
            "Set 'host' to the PC's Tailscale address (run `tailscale ip -4` on the PC; "
            "it starts with 100.) or its full *.ts.net name.",
            detail + where))

    if not host or host.startswith("<"):
        raise refuse("The PC's address has not been filled in yet.",
                     "'host' is empty or still a placeholder")
    if "://" in host or "/" in host or ":" in host:
        raise refuse("The PC's address has extra parts in it.",
                     "'host' must have no http://, port, or path: %r" % host)
    if any(ch.isspace() for ch in host) or any(ch in host for ch in "@?#\\"):
        raise refuse("The PC's address contains characters that do not belong there.",
                     "'host' is %r" % host)
    try:
        ip = ipaddress.IPv4Address(host)
    except ValueError:
        ip = None
    if ip is not None:
        if ip in _TAILSCALE_IPV4_NET:
            return str(ip)
        raise refuse("The PC's address is not a Tailscale address.",
                     "'host' %r is outside 100.64.0.0/10" % host)
    if host.startswith(".") or ".." in host:
        raise refuse("The PC's address is not a valid name.", "'host' is %r" % host)
    candidate = host[:-1] if host.endswith(".") else host
    lower = candidate.lower()
    if (
        len(lower) <= 253
        and lower.endswith(_TAILSCALE_DNS_SUFFIX)
        and len(lower) > len(_TAILSCALE_DNS_SUFFIX)
    ):
        labels = lower.split(".")
        if len(labels) >= 3 and all(_DNS_LABEL_RE.match(lb) for lb in labels):
            return candidate
    raise refuse("The PC's address is not a Tailscale address.",
                 "'host' %r is neither in 100.64.0.0/10 nor a *.ts.net name" % host)


def _validate_base_url(base):
    """Ensure a base URL points only to an allowlisted Tailscale host."""
    u = urllib.parse.urlparse(str(base or ""))
    if u.scheme not in ("http", "https"):
        raise ValueError("base URL must use http or https scheme: %r" % (base,))
    if u.username is not None or u.password is not None or "@" in u.netloc:
        raise ValueError("base URL must not contain userinfo: %r" % (base,))
    if not u.hostname:
        raise ValueError("base URL is missing a host: %r" % (base,))
    validate_host(u.hostname)
    return base


def load_config(path=None):
    """Load the local config file. Raises a plain error if it is missing
    or still holds placeholder values."""
    path = path or os.environ.get(_CONFIG_ENV_VAR) or _DEFAULT_CONFIG_PATH
    if not os.path.exists(path):
        raise FileNotFoundError(_config_error(
            path, "Muse is not paired with this PC yet.",
            "Run scripts/pair.ps1 on the PC and import the file it makes "
            "(python jupyter/driver.py --import-pairing <file>).",
            "config.json not found"))
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            cfg = json.load(f)
    except json.JSONDecodeError as e:
        raise ValueError(_config_error(
            path, "The connection settings file is damaged.",
            "Pair again with scripts/pair.ps1, which writes the file for you.",
            "invalid JSON: %s" % e))
    if not isinstance(cfg, dict):
        raise ValueError(_config_error(
            path, "The connection settings file is damaged.",
            "Pair again with scripts/pair.ps1, which writes the file for you.",
            "top level must be a JSON object"))
    host = validate_host(cfg.get("host", ""), source=path)

    ports = cfg.get("ports") or [8888]
    port_ints = []
    if isinstance(ports, list) and not any(isinstance(p, bool) for p in ports):
        try:
            port_ints = [int(p) for p in ports]
        except (TypeError, ValueError):
            port_ints = []
    if not port_ints or any(p < 1 or p > 65535 for p in port_ints):
        raise ValueError(_config_error(
            path, "The port in the connection settings is not valid.",
            "Set 'ports' to [8888], unless Tray's Port setting was changed.",
            "'ports' must be a list of numbers from 1 to 65535: %r" % (ports,)))

    pw_file = os.path.expandvars(
        os.path.expanduser(str(cfg.get("password_file", "")).strip())
    )
    if pw_file and not pw_file.startswith("<") and not os.path.isabs(pw_file):
        # Relative paths are resolved against the config file's own
        # directory, not the current working directory.
        pw_file = os.path.normpath(
            os.path.join(os.path.dirname(os.path.abspath(path)), pw_file)
        )
    problem = None
    if not pw_file or pw_file.startswith("<"):
        problem = "'password_file' is empty or still a placeholder"
    elif os.path.isdir(pw_file):
        problem = "password_file is a folder: %s" % pw_file
    elif not os.path.exists(pw_file):
        problem = "password_file not found: %s" % pw_file
    else:
        try:
            with open(pw_file, "r", encoding="utf-8-sig") as f:
                if not f.read().strip():
                    problem = "password_file is empty: %s" % pw_file
        except (OSError, UnicodeDecodeError) as e:
            problem = "could not read password_file %s (%s)" % (pw_file, e)
    if problem:
        raise (FileNotFoundError if "not found" in problem else ValueError)(_config_error(
            path, "The password file is missing or cannot be used.",
            "Pair again with scripts/pair.ps1, or put the Jupyter password, "
            "and nothing else, on one line in that file.", problem))
    cfg["_resolved_host"] = host
    cfg["_resolved_ports"] = port_ints
    cfg["_resolved_password_file"] = pw_file
    return cfg


def get_config():
    global _config_cache
    if _config_cache is None:
        _config_cache = load_config()
    return _config_cache


# Hostname of the execution environment's egress proxy. Only when the
# configured proxy points at this host is its port rewritten to the
# local proxy port below; any other proxy is used exactly as given.
_RUNTIME_PROXY_HOST = "hatch-egress-proxy"
_RUNTIME_PROXY_PORT = 3130


def _proxy_url():
    """Proxy for reaching the tailnet from this machine, if one is set.

    The configured proxy is returned unchanged -- except when it points
    at the known runtime proxy host, in which case only its port is
    rewritten to the local proxy port. Rewriting the port of an
    arbitrary proxy would silently break it, so that is never done.
    Returns None when no proxy is configured, in which case
    connections go direct.
    """
    hp = (os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or "").strip()
    if not hp:
        return None
    parsed = urllib.parse.urlparse(hp if "://" in hp else "//" + hp)
    if parsed.hostname != _RUNTIME_PROXY_HOST:
        return hp
    if "@" in parsed.netloc:
        userinfo, hostport = parsed.netloc.rsplit("@", 1)
        userinfo += "@"
    else:
        userinfo, hostport = "", parsed.netloc
    host = hostport.rsplit(":", 1)[0] if ":" in hostport else hostport
    netloc = userinfo + host + ":" + str(_RUNTIME_PROXY_PORT)
    return urllib.parse.urlunparse(
        (parsed.scheme or "http", netloc, "", "", "", "")
    )


def proxy_parts(host=None):
    """(proxy_host, proxy_port) for websocket clients, or (None, None).

    The 3130 default port belongs to the runtime proxy host only. A
    custom proxy without an explicit port uses its scheme default
    (http 80 / https 443); silently pointing it at 3130 would break it.
    When host is given and it is in NO_PROXY, the target is reached
    directly, so (None, None) is returned instead of hard-routing the
    websocket through the proxy.
    """
    proxy = _proxy_url()
    if not proxy:
        return None, None
    if host and urllib.request.proxy_bypass(host):
        return None, None
    u = urllib.parse.urlparse(proxy if "://" in proxy else "//" + proxy)
    if u.port is not None:
        return u.hostname, u.port
    if u.hostname == _RUNTIME_PROXY_HOST:
        return u.hostname, _RUNTIME_PROXY_PORT
    return u.hostname, {"http": 80, "https": 443}.get(u.scheme or "http", 80)


class _SameHostRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Allow redirects only within the exact same scheme, host, and port.

    Jupyter's /login redirects to /lab or /tree on the same host:port.
    Refusing cross-host/port/scheme redirects ensures the driver never
    forwards cookies or a login POST to a different endpoint.
    """

    @staticmethod
    def _endpoint(url):
        u = urllib.parse.urlparse(url)
        scheme = (u.scheme or "http").lower()
        port = u.port if u.port is not None else (443 if scheme == "https" else 80)
        return (scheme, (u.hostname or "").lower(), port)

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        resolved = urllib.parse.urljoin(req.full_url, newurl)
        if self._endpoint(req.full_url) != self._endpoint(resolved):
            raise RuntimeError(explain(
                "The server tried to send Muse to a different address.",
                "Muse stopped before sending anything there.",
                "Check what is running on the Jupyter port on the PC. It may not be "
                "the Jupyter this project started.",
                "redirect from %s to %s refused" % (req.full_url, resolved)))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _opener(cj):
    handlers = [
        _SameHostRedirectHandler(),
        urllib.request.HTTPCookieProcessor(cj),
    ]
    proxy = _proxy_url()
    if proxy:
        # Map both schemes to the proxy. The driver only reads
        # HTTPS_PROXY, and its targets are http://, so a bare
        # ProxyHandler() (which only has an https entry) would bypass
        # the proxy entirely. An explicit dict is safe here: CPython's
        # ProxyHandler.proxy_open still calls proxy_bypass(), so
        # NO_PROXY entries are honored.
        handlers.append(urllib.request.ProxyHandler(
            {"http": proxy, "https": proxy}))
    return urllib.request.build_opener(*handlers)


def _read_password(config):
    with open(config["_resolved_password_file"], "r", encoding="utf-8-sig") as f:
        return f.read().strip()


def _xsrf(cj):
    for c in cj:
        if c.name == "_xsrf":
            return c.value
    return None


def _probe_port(config, port, timeout=5):
    """True if the Jupyter login page answers on this port.

    Any HTTP answer counts as "listening", including 401/403: those
    mean a server answered but wants authentication, which is exactly
    what a live Jupyter behind a proxy returns. Only a failure to get
    any HTTP response (connection refused, timeout, DNS failure)
    counts as not listening.
    """
    host = validate_host(config["_resolved_host"])
    cj = http.cookiejar.CookieJar()
    opener = _opener(cj)
    req = urllib.request.Request(
        "http://%s:%d/login" % (host, port)
    )
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.status == 200
    except urllib.error.HTTPError as e:
        return e.code in (401, 403)
    except Exception:
        return False


# How many times each configured port is probed, and how long to wait
# between rounds, before concluding nothing is listening.
_PROBE_ATTEMPTS = 3
_PROBE_RETRY_DELAY_SECONDS = 5


class NoJupyterError(RuntimeError):
    """No Jupyter server answered on any configured port."""


def resolve_base(config=None):
    """Pick the live server: first configured port, then the fallbacks,
    in config order. Each port is probed several times over a few
    seconds, so a server that is still starting up is not missed.
    Returns the base URL of the first answering port.

    Raises NoJupyterError if no configured port answers at all,
    instead of silently returning the first port.
    """
    config = config or get_config()
    host = validate_host(config["_resolved_host"])
    ports = config["_resolved_ports"]
    for attempt in range(1, _PROBE_ATTEMPTS + 1):
        for port in ports:
            if _probe_port(config, port):
                return "http://%s:%d" % (host, port)
        if attempt < _PROBE_ATTEMPTS:
            time.sleep(_PROBE_RETRY_DELAY_SECONDS)
    raise NoJupyterError(explain(
        "Jupyter on the PC did not answer.", _NO_CONNECTION,
        "Check that the PC is on and awake, Tailscale says Connected, and the "
        "Tray icon is green. If the icon is missing, double-click RunLocalMuse.bat.",
        "tried %s on port(s) %s, %d times over about %d seconds" % (
            host, ", ".join(str(p) for p in ports), _PROBE_ATTEMPTS,
            _PROBE_ATTEMPTS * _PROBE_RETRY_DELAY_SECONDS)))


def get_base():
    global _base_cache
    if _base_cache is None:
        _base_cache = resolve_base()
    return _base_cache


def login(opener, cj, config=None, base=None):
    """Log in; returns the URL the server lands on after login.

    Raises RuntimeError with a message that distinguishes the cases:
    the server cannot be reached at all, versus the server answered
    but rejected the password (HTTP 403). The password file is named
    as a suspect whenever authentication fails.
    """
    config = config or get_config()
    base = _validate_base_url(base or get_base())
    pw_file = config.get("_password_label") or config["_resolved_password_file"]
    unreachable = (
        "Check that the PC is awake, Tailscale says Connected, and the Tray icon is green.")
    wrong_server = (
        "Choose Restart Jupyter in the Tray menu. If it happens again, check which "
        "program is using the port on the PC.")
    try:
        req = urllib.request.Request(base + "/login")
        with opener.open(req, timeout=30) as r:
            r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(explain(
            "The PC answered, but the sign-in page did not open.", _NO_CONNECTION,
            wrong_server, "HTTP %d from %s/login" % (e.code, base)))
    except urllib.error.URLError as e:
        raise RuntimeError(explain(
            "The connection to the PC failed.", _NO_CONNECTION, unreachable,
            "%s: %s" % (base, e.reason)))
    xsrf = _xsrf(cj)
    if not xsrf:
        raise RuntimeError(explain(
            "Something answered, but it does not look like Jupyter's sign-in page.",
            "Muse did not send the password.", wrong_server,
            "no _xsrf cookie from %s/login" % base))
    data = urllib.parse.urlencode(
        {"password": _read_password(config), "_xsrf": xsrf}
    ).encode()
    req = urllib.request.Request(base + "/login", data=data, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with opener.open(req, timeout=30) as r:
            r.read()
            return r.geturl()
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise RuntimeError(_password_rejected(pw_file, "HTTP %d" % e.code))
        raise RuntimeError(explain(
            "Jupyter had a problem while signing in.", _NO_CONNECTION,
            wrong_server, "HTTP %d from %s/login" % (e.code, base)))
    except urllib.error.URLError as e:
        raise RuntimeError(explain(
            "The connection dropped while signing in.", _NO_CONNECTION, unreachable,
            "%s: %s" % (base, e.reason)))


def _password_rejected(pw_file, detail):
    return explain(
        "Jupyter is running, but it did not accept the password.", _NO_CONNECTION,
        "If the password was changed recently, choose Restart Jupyter in the Tray menu, "
        "then pair again with scripts/pair.ps1.",
        "%s; password file %s" % (detail, pw_file))


def login_session(config=None):
    """Log in and return (opener, cookie_jar, base_url).

    Raises RuntimeError if login fails (still at the login page).
    """
    config = config or get_config()
    cj = http.cookiejar.CookieJar()
    opener = _opener(cj)
    base = resolve_base(config)
    final_url = login(opener, cj, config=config, base=base)
    if "/login" in final_url:
        raise RuntimeError(_password_rejected(
            config.get("_password_label") or config["_resolved_password_file"],
            "still at the sign-in page"))
    return opener, cj, base


def cookie_header(cj):
    return "; ".join("%s=%s" % (c.name, c.value) for c in cj)


def api_get(opener, cj, path, base=None):
    """GET a Jupyter API path. Path segments are URL-encoded here, so
    callers pass raw paths (spaces / non-ASCII filenames are fine);
    the query string, if any, is passed through unchanged."""
    base = _validate_base_url(base or get_base())
    path_part, sep, query = path.partition("?")
    encoded = "/".join(
        urllib.parse.quote(s, safe="") for s in path_part.split("/")
    )
    req = urllib.request.Request(base + encoded + sep + query)
    xsrf = _xsrf(cj)
    if xsrf:
        req.add_header("X-XSRFToken", xsrf)
    with opener.open(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def api_put_text(opener, cj, path, content, base=None):
    """Create/overwrite a text file under the server root. Returns its metadata.

    Overwrites without backup or confirmation; callers must back up
    user files first when the old content matters.
    """
    path = path.lstrip("/")
    base = _validate_base_url(base or get_base())
    url = base + "/api/contents/" + "/".join(
        urllib.parse.quote(s) for s in path.split("/")
    )
    body = json.dumps(
        {"type": "file", "format": "text", "content": content}
    ).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="PUT")
    req.add_header("Content-Type", "application/json")
    xsrf = _xsrf(cj)
    if xsrf:
        req.add_header("X-XSRFToken", xsrf)
    with opener.open(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def list_kernels(opener, cj, base=None):
    """Return the list of kernels currently on the server."""
    result = api_get(opener, cj, "/api/kernels", base=base)
    if not isinstance(result, list):
        raise RuntimeError(explain(
            "Jupyter's list of kernels could not be read.",
            "Muse does not know which kernels exist, so it will not delete any.",
            "Try again. If it keeps happening, choose Restart Jupyter in the Tray menu.",
            "/api/kernels did not return a list"))
    return result


# ---------- Kernels Muse created ----------
# One small file per kernel, next to this script. Separate files mean two
# Muse sessions never overwrite each other's record. Losing a record is
# safe: that kernel is then treated as someone else's and left alone.

_KERNEL_RECORD_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), ".muse-kernels")
_KERNEL_ID_RE = re.compile(r"^[0-9A-Za-z][0-9A-Za-z-]{0,63}$")


def record_kernel(kernel_id, base):
    """Remember that Muse created this kernel. Never raises."""
    if not _KERNEL_ID_RE.match(str(kernel_id or "")):
        return
    try:
        os.makedirs(_KERNEL_RECORD_DIR, exist_ok=True)
        with open(os.path.join(_KERNEL_RECORD_DIR, kernel_id + ".json"),
                  "w", encoding="utf-8") as f:
            json.dump({"base": base, "created": time.time()}, f)
    except OSError as e:
        print("warning: could not record kernel %s (%s); if it is left behind, "
              "cleanup will not recognise it as Muse's." % (kernel_id, e),
              file=sys.stderr)


def forget_kernel(kernel_id):
    """Drop the record of a kernel that no longer exists. Never raises."""
    if not _KERNEL_ID_RE.match(str(kernel_id or "")):
        return
    try:
        os.remove(os.path.join(_KERNEL_RECORD_DIR, kernel_id + ".json"))
    except OSError:
        pass


def recorded_kernels(base):
    """IDs of the kernels Muse created on this server."""
    found = set()
    try:
        names = os.listdir(_KERNEL_RECORD_DIR)
    except OSError:
        return found
    for name in names:
        kid, ext = os.path.splitext(name)
        if ext != ".json" or not _KERNEL_ID_RE.match(kid):
            continue
        try:
            with open(os.path.join(_KERNEL_RECORD_DIR, name), encoding="utf-8") as f:
                if json.load(f).get("base") == base:
                    found.add(kid)
        except (OSError, ValueError, AttributeError):
            continue
    return found


# ---------- Pairing ----------

PAIRING_FORMAT = "muse-pairing-1"
_PAIRING_MAX_BYTES = 64 * 1024


def _write_private(path, text):
    """Replace a file in one step, readable only by this account."""
    folder = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix=".pairing-password-", dir=folder)  # mode 0600
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _read_pairing(path):
    again = "Run scripts/pair.ps1 on the PC again and upload the new file."
    unchanged = "Nothing was changed."
    try:
        if os.path.getsize(path) > _PAIRING_MAX_BYTES:
            raise ValueError("file is too large")
        with open(path, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
        if not isinstance(data, dict) or data.get("format") != PAIRING_FORMAT:
            raise ValueError("format is not %s" % PAIRING_FORMAT)
        password = data.get("password")
        if (not isinstance(password, str) or not password
                or password != password.strip() or "\n" in password or "\r" in password):
            raise ValueError("no usable password in the file")
        ports = data.get("ports")
        if (not isinstance(ports, list) or not ports or any(
                isinstance(p, bool) or not isinstance(p, int) or not 1 <= p <= 65535
                for p in ports)):
            raise ValueError("no usable port in the file")
    except OSError as e:
        raise ValueError(explain("The pairing file could not be opened.", unchanged,
                                 "Check the path, or upload the file again.", str(e)))
    except ValueError as e:
        # JSON errors can quote the content, which holds the password.
        detail = "not valid JSON" if isinstance(e, json.JSONDecodeError) else str(e)
        raise ValueError(explain("This is not a usable pairing file.", unchanged,
                                 again, detail))
    return validate_host(data.get("host", ""), source=path), ports, password


def import_pairing(pairing_path, config_path=None, replace=False):
    """Test the pairing file, and only then save it. Returns the base URL.

    The old settings stay in place unless the new ones really work.
    """
    host, ports, password = _read_pairing(pairing_path)
    config_path = os.path.abspath(
        config_path or os.environ.get(_CONFIG_ENV_VAR) or _DEFAULT_CONFIG_PATH)
    folder = os.path.dirname(config_path)
    pw_path = os.path.join(folder, "jupyter-password.txt")

    config = {}
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8-sig") as f:
                config = json.load(f)
        except (OSError, ValueError):
            config = {}
        if not isinstance(config, dict):
            config = {}
        old = str(config.get("host") or "").strip()
        if old and not old.startswith("<") and old != host and not replace:
            raise ValueError(explain(
                "Muse is already paired with a different address.",
                "Nothing was changed, so the existing pairing still works.",
                "If this is the same PC with a new address, add --replace. If it is another "
                "PC, add --config <another folder>/config.json to keep both.",
                "paired with %s, file is for %s" % (old, host)))

    os.makedirs(folder, exist_ok=True)
    fd, tmp_pw = tempfile.mkstemp(prefix=".pairing-password-", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(password)
        base = login_session({
            "_resolved_host": host, "_resolved_ports": ports,
            "_resolved_password_file": tmp_pw,
            "_password_label": "inside the pairing file"})[2]
    finally:
        os.remove(tmp_pw)

    config.update({"host": host, "ports": ports, "password_file": pw_path})
    _write_private(pw_path, password)
    _write_private(config_path, json.dumps(config, indent=2, ensure_ascii=False) + "\n")
    try:
        os.remove(pairing_path)
    except OSError as e:
        print("warning: the pairing file still exists and holds the password. "
              "Delete it: %s (%s)" % (pairing_path, e), file=sys.stderr)
    return base


def main():
    parser = argparse.ArgumentParser(
        description="Test the connection to the PC, or pair with it.")
    parser.add_argument("--config", default=None,
                        help="Path to config.json (default: next to this script).")
    parser.add_argument("--import-pairing", metavar="FILE", default=None,
                        help="Pair using the file made by scripts/pair.ps1 on the PC. "
                             "The file is deleted after it works.")
    parser.add_argument("--replace", action="store_true",
                        help="With --import-pairing: replace a pairing for another address.")
    args = parser.parse_args()
    try:
        if args.import_pairing:
            import_pairing(args.import_pairing, args.config, args.replace)
            print("Paired. The settings and password are saved, and the pairing file was deleted.")
        opener, cj, base = login_session(load_config(args.config))
        print("login ok, base:", base)
        status = api_get(opener, cj, "/api/status", base=base)
        print("api/status:", json.dumps(status))
        contents = api_get(opener, cj, "/api/contents/", base=base)
        names = [c["name"] for c in contents.get("content", [])]
        print("root contents:", json.dumps(names, ensure_ascii=False))
        print("kernels:", len(list_kernels(opener, cj, base=base)))
    except (OSError, ValueError, RuntimeError) as e:
        print("ERROR:", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
