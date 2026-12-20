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
- Login failures say whether the server could not be reached at all
  or rejected the password, and name the password file as a suspect
  when authentication fails.

Requires only the standard library.
"""
import http.cookiejar
import ipaddress
import json
import os
import re
import sys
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


def validate_host(host, source=None):
    """Validate that host is a bare Tailscale IPv4 address in 100.64.0.0/10
    or an approved Tailscale MagicDNS FQDN (*.ts.net).

    Keeps the bare-host format checks (no scheme, port, path, or
    placeholder) and rejects anything outside the Tailscale allowlist
    before any network connection or login POST can occur.
    """
    prefix = "config %s: " % source if source else ""
    host = str(host or "").strip()
    if "://" in host or "/" in host or ":" in host:
        raise ValueError(
            "%s'host' must be a bare IP/hostname, no scheme, "
            "port, or path: %r" % (prefix, host)
        )
    if not host or host.startswith("<"):
        raise ValueError(
            "%s'host' is still a placeholder; "
            "set it to your own Tailscale host." % prefix
        )
    if any(ch.isspace() for ch in host) or any(ch in host for ch in "@?#\\"):
        raise ValueError(
            "%s'host' contains invalid characters; expected a Tailscale "
            "IPv4 address (100.64.0.0/10) or *.ts.net DNS name: %r"
            % (prefix, host)
        )
    try:
        ip = ipaddress.IPv4Address(host)
    except ValueError:
        ip = None
    if ip is not None:
        if ip in _TAILSCALE_IPV4_NET:
            return str(ip)
        raise ValueError(
            "%s'host' %r is outside the Tailscale IPv4 range 100.64.0.0/10; "
            "refusing to connect or send login data outside the Tailscale tunnel."
            % (prefix, host)
        )
    if host.startswith(".") or host.endswith("..") or ".." in host:
        raise ValueError(
            "%s'host' %r is not a valid Tailscale DNS name; expected a "
            "Tailscale IPv4 address in 100.64.0.0/10 or a *.ts.net FQDN."
            % (prefix, host)
        )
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
    raise ValueError(
        "%s'host' %r is not an approved Tailscale host; expected a "
        "Tailscale IPv4 address in 100.64.0.0/10 or a Tailscale MagicDNS "
        "name (*.ts.net). Refusing to connect or send login data."
        % (prefix, host)
    )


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
        raise FileNotFoundError(
            "Jupyter config not found: %s\n"
            "Copy jupyter/config.example.json to jupyter/config.json "
            "and fill in your own host and password-file path." % path
        )
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            cfg = json.load(f)
    except json.JSONDecodeError as e:
        raise ValueError("config %s: invalid JSON (%s)" % (path, e))
    if not isinstance(cfg, dict):
        raise ValueError("config %s: top level must be a JSON object." % path)
    host = validate_host(cfg.get("host", ""), source=path)
    ports = cfg.get("ports") or [8888]
    if not isinstance(ports, list) or not ports:
        raise ValueError("config %s: 'ports' must be a non-empty list." % path)
    pw_file = os.path.expandvars(
        os.path.expanduser(str(cfg.get("password_file", "")).strip())
    )
    if not pw_file or pw_file.startswith("<"):
        raise ValueError(
            "config %s: 'password_file' is still a placeholder; "
            "set it to the file holding your Jupyter password." % path
        )
    if not os.path.isabs(pw_file):
        # Relative paths are resolved against the config file's own
        # directory, not the current working directory.
        pw_file = os.path.normpath(
            os.path.join(os.path.dirname(os.path.abspath(path)), pw_file)
        )
    if not os.path.exists(pw_file):
        raise FileNotFoundError(
            "config %s: password_file not found: %s; "
            "set it to the file holding your Jupyter password." % (path, pw_file)
        )
    cfg["_resolved_host"] = host
    if any(isinstance(p, bool) for p in ports):
        raise ValueError("config %s: 'ports' must be integers, not booleans." % path)
    try:
        port_ints = [int(p) for p in ports]
    except (TypeError, ValueError):
        raise ValueError("config %s: 'ports' must be integers." % path)
    if any(p < 1 or p > 65535 for p in port_ints):
        raise ValueError("config %s: 'ports' must be within 1-65535." % path)
    if os.path.isdir(pw_file):
        raise ValueError(
            "config %s: password_file %s is a directory; "
            "it must be a file containing only the Jupyter password." % (path, pw_file))
    try:
        with open(pw_file, "r", encoding="utf-8-sig") as f:
            pw_text = f.read().strip()
    except OSError as e:
        raise ValueError(
            "config %s: could not read password_file %s (%s)." % (path, pw_file, e))
    if not pw_text:
        raise ValueError(
            "config %s: password_file %s is empty or whitespace-only; "
            "it must contain only the Jupyter password." % (path, pw_file))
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
            raise RuntimeError(
                "refusing cross-host redirect from %s to %s"
                % (req.full_url, resolved)
            )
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
    raise NoJupyterError(
        "no Jupyter listening on any configured port: tried %s on "
        "port(s) %s (%d attempts over ~%d seconds); check that Jupyter "
        "is running on the PC and that the Tailscale connection is up."
        % (
            host,
            ", ".join(str(p) for p in ports),
            _PROBE_ATTEMPTS,
            _PROBE_ATTEMPTS * _PROBE_RETRY_DELAY_SECONDS,
        )
    )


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
    pw_file = config["_resolved_password_file"]
    try:
        req = urllib.request.Request(base + "/login")
        with opener.open(req, timeout=30) as r:
            r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(
            "cannot log in to Jupyter at %s: the server answered HTTP %d "
            "on the login page; check the server, not the network."
            % (base, e.code)
        )
    except urllib.error.URLError as e:
        raise RuntimeError(
            "cannot reach Jupyter at %s: %s; check that Jupyter is "
            "running on the PC and that the Tailscale connection is up."
            % (base, e.reason)
        )
    xsrf = _xsrf(cj)
    if not xsrf:
        raise RuntimeError("no _xsrf cookie from login page")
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
        if e.code == 403:
            raise RuntimeError(
                "login failed: Jupyter rejected the password (HTTP 403) "
                "at %s; suspect the password file: %s -- check it holds "
                "the password Jupyter was started with." % (base, pw_file)
            )
        raise RuntimeError(
            "login failed: Jupyter answered HTTP %d to the login request "
            "at %s." % (e.code, base)
        )
    except urllib.error.URLError as e:
        raise RuntimeError(
            "cannot reach Jupyter at %s during login: %s; check that "
            "Jupyter is running on the PC and that the Tailscale "
            "connection is up." % (base, e.reason)
        )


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
        raise RuntimeError(
            "login failed: still at login page after submitting the "
            "password; the server did not accept it. Suspect the "
            "password file: %s -- check it holds the password Jupyter "
            "was started with." % config["_resolved_password_file"]
        )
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
        raise RuntimeError(
            "unexpected /api/kernels response (not a list); "
            "refusing to report zero kernels")
    return result


def main():
    try:
        opener, cj, base = login_session()
    except (FileNotFoundError, ValueError, RuntimeError) as e:
        print("ERROR:", e)
        sys.exit(1)
    print("login ok, base:", base)
    status = api_get(opener, cj, "/api/status", base=base)
    print("api/status:", json.dumps(status))
    contents = api_get(opener, cj, "/api/contents/", base=base)
    names = [c["name"] for c in contents.get("content", [])]
    print("root contents:", json.dumps(names, ensure_ascii=False))
    print("kernels:", len(list_kernels(opener, cj, base=base)))


if __name__ == "__main__":
    main()
