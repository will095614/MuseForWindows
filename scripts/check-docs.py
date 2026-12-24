#!/usr/bin/env python3
"""Offline repository hygiene, documentation, and syntax check.

Requires no Tailscale tunnel, no config.json, and no live PC bridge.
Run from anywhere inside the repository (or anywhere on disk):

    python scripts/check-docs.py
"""
import ast
import fnmatch
import html
import json
import os
import platform
import re
import subprocess
import sys


# Headless-only: never pop a console window on the user's desktop.
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


def _run_headless(*args, **kwargs):
    if _NO_WINDOW:
        kwargs["creationflags"] = (kwargs.get("creationflags") or 0) | _NO_WINDOW
    if "input" not in kwargs:
        kwargs.setdefault("stdin", subprocess.DEVNULL)
    return subprocess.run(*args, **kwargs)


def _check_output_headless(*args, **kwargs):
    if _NO_WINDOW:
        kwargs["creationflags"] = (kwargs.get("creationflags") or 0) | _NO_WINDOW
    kwargs.setdefault("stdin", subprocess.DEVNULL)
    return subprocess.check_output(*args, **kwargs)


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXT_EXTS = (".md", ".yaml", ".yml", ".py", ".ps1", ".cs", ".html", ".json", ".gitignore")
SKIP_DIRS = {".git", ".muse-kernels", ".freebuff", "__pycache__", "jupyter-env", "Tray", "workspace"}  # Tray & workspace = local runtime/sandbox dirs when run inside an installed folder
EXPECTED_SKILLS = {"call-agy", "call-ai-studio", "call-gemini-web", "call-init", "fix-bridge", "update-all"}
LEGACY_BAT = "\u555f\u52d5 MuseBridge.bat"

# Local runtime/config artifacts that legitimately exist inside an installed
# <MuseForWindows> folder (on both git-clone and ZIP installs) and must not
# trigger encoding/BOM/JSON/English failures when check-docs.py runs on a PC.
LOCAL_IGNORED_RELPATHS = {
    "jupyter/config.json",
    "RunLocalMuse.bat",
    "MuseBridgeTray.settings.json",
    "models.md",
    "jupyter/models.md",
    "wmi-task-status.json",
    "failure_budget.json",
    "watchdog_pause_until.txt",
    "watchdog_hb_state.txt",
    "heartbeat.txt",
    "EXIT.txt",
}
LOCAL_IGNORED_BASENAME_GLOBS = (
    "*password*",
    "*passwd*",
    "*token*",
    "*api_key*",
    "*apikey*",
    "*.log",
    "*.log.*",
    "*.flag",
    "EXIT-*.txt",
    "heartbeat-*.txt",
    "watchdog_hb_state-*.txt",
    "*.status.json",
    "config.local.*",
    "*.local.json",
    "settings.local.*",
    "models.md",
)

# Files older versions shipped and this one does not. A ZIP update copies new
# files over old ones and leaves these behind; that is not a failed update.
RETIRED_FILES = {
    "docs/call-agy.md": "skills/call-agy/SKILL.md",
    "docs/call-gemini-web.md": "skills/call-gemini-web/SKILL.md",
    "docs/desktop-automation.md": "docs/google/desktop-automation.md",
    "docs/quota-routing.md": "docs/google/routing.md",
}

results = []


def _git_cmd(*args):
    # Pass safe.directory explicitly so check-docs.py works when an install
    # folder (e.g. C:\MuseForWindows) is owned by BUILTIN\Administrators.
    return ["git", "-c", "safe.directory=" + ROOT.replace("\\", "/")] + list(args)


def _is_local_artifact(rel):
    if rel in LOCAL_IGNORED_RELPATHS:
        return True
    base = os.path.basename(rel)
    base_lower = base.lower()
    for pat in LOCAL_IGNORED_BASENAME_GLOBS:
        if fnmatch.fnmatch(base_lower, pat.lower()):
            return True
    return False


def record(name, status, detail):
    results.append((name, status, detail))
    print("%-6s %-22s %s" % (status, name + ":", detail))


def walk_repo():
    files = []
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = sorted(d for d in dn if d not in SKIP_DIRS)
        for f in sorted(fn):
            rel = os.path.relpath(os.path.join(dp, f), ROOT).replace("\\", "/")
            if _is_local_artifact(rel):
                continue
            files.append(rel)
    files = sorted(files)
    if files and os.path.isdir(os.path.join(ROOT, ".git")):
        try:
            res = _run_headless(
                _git_cmd("check-ignore", "--stdin"),
                cwd=ROOT, input="\n".join(files), text=True, capture_output=True,
            )
            if res.returncode in (0, 1):
                ignored = {ln.strip() for ln in (res.stdout or "").splitlines() if ln.strip()}
                if ignored:
                    files = [f for f in files if f not in ignored]
        except Exception:
            pass
    return files


def exists_exact(path_rel):
    parts = [p for p in path_rel.split("/") if p and p != "."]
    cur = ROOT
    for p in parts:
        if p == "..":
            cur = os.path.dirname(cur)
            continue
        try:
            entries = os.listdir(cur)
        except OSError:
            return False
        if p not in entries:
            return False
        cur = os.path.join(cur, p)
    return os.path.exists(cur)


def gfm_anchors(md_text):
    anchors = set()
    counts = {}
    in_code = False
    for line in md_text.splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        m = re.match(r"^#{1,6}\s+(.+)$", line.strip())
        if m:
            heading = re.sub(r"[`*_]", "", m.group(1).strip())
            slug = re.sub(r"\s", "-", re.sub(r"[^a-z0-9\s-]", "", heading.lower()))
            if slug in counts:
                counts[slug] += 1
                anchors.add("%s-%d" % (slug, counts[slug]))
            else:
                counts[slug] = 0
                anchors.add(slug)
    return anchors


def check_links(files):
    link_re = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
    anchor_cache = {}
    broken = []
    md_files = [f for f in files if f.endswith(".md")]
    for f in md_files:
        text = open(os.path.join(ROOT, f), "r", encoding="utf-8").read()
        fdir = os.path.dirname(f)
        for m in link_re.finditer(text):
            target = m.group(1).strip()
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            path_part, anchor_part = (target.split("#", 1) + [""])[:2]
            if path_part:
                resolved = os.path.normpath(os.path.join(fdir, path_part)).replace("\\", "/")
                if not exists_exact(resolved):
                    broken.append("%s -> %s (missing file %s)" % (f, target, resolved))
                    continue
            else:
                resolved = f
            if anchor_part and resolved.endswith(".md"):
                if resolved not in anchor_cache:
                    content = open(os.path.join(ROOT, resolved), "r", encoding="utf-8").read()
                    anchor_cache[resolved] = gfm_anchors(content)
                if anchor_part not in anchor_cache[resolved]:
                    broken.append("%s -> %s (missing anchor #%s)" % (f, target, anchor_part))
    if broken:
        record("Markdown links", "FAIL", "; ".join(broken))
    else:
        record("Markdown links", "PASS", "%d markdown files checked, 0 broken links/anchors" % len(md_files))


def check_skills_and_refs(files):
    skills_dir = os.path.join(ROOT, "skills")
    actual_skills = {
        d for d in os.listdir(skills_dir)
        if os.path.isdir(os.path.join(skills_dir, d))
    } if os.path.isdir(skills_dir) else set()

    problems = []
    if actual_skills != EXPECTED_SKILLS:
        problems.append("skills dirs=%s expected=%s" % (sorted(actual_skills), sorted(EXPECTED_SKILLS)))

    banned_patterns = [
        re.compile(r"run[- _]muse[- _]local", re.IGNORECASE),
        re.compile(r"\b(?:4|four|5|five)\s+skills?\b|skills?\s*\(\s*[45]\s*\)", re.IGNORECASE),
    ]
    for f in files:
        if f == "scripts/check-docs.py" or not (f.endswith(TEXT_EXTS) or f == ".gitignore"):
            continue
        with open(os.path.join(ROOT, f), "r", encoding="utf-8") as fh:
            for idx, line in enumerate(fh, 1):
                for rx in banned_patterns:
                    if rx.search(line):
                        problems.append("%s:%d matched '%s'" % (f, idx, rx.pattern))
    if problems:
        record("Skills & refs", "FAIL", "; ".join(problems))
    else:
        record("Skills & refs", "PASS", "6 skills present, 0 removed/stale references")


def check_encoding_cjk_json(files):
    bom = []
    crlf = []
    bad_json = []
    cjk = []
    cjk_re = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
    checked = 0
    bom_required = {"MuseBridge/MuseBridgeTray.cs"}
    for f in files:
        if not (f.endswith(TEXT_EXTS) or f == ".gitignore"):
            continue
        checked += 1
        raw = open(os.path.join(ROOT, f), "rb").read()
        has_bom = raw.startswith(b"\xef\xbb\xbf")
        if f in bom_required:
            if not has_bom:
                bom.append(f + " (missing required UTF-8 BOM)")
        elif has_bom:
            bom.append(f)
        if b"\r" in raw:
            crlf.append(f)
        try:
            text = (raw[3:] if (has_bom and f in bom_required) else raw).decode("utf-8")
        except UnicodeDecodeError as e:
            bad_json.append("%s decode error: %s" % (f, e))
            continue
        if f.endswith(".json"):
            try:
                json.loads(text)
            except Exception as e:
                bad_json.append("%s invalid json: %s" % (f, e))
        if f != "scripts/check-docs.py":
            for idx, line in enumerate(text.splitlines(), 1):
                if cjk_re.search(line):
                    if LEGACY_BAT in line and "Remove-Item" in line:
                        continue
                    cjk.append("%s:%d" % (f, idx))

    errs = []
    if bom:
        errs.append("UTF-8 BOM in %s" % bom)
    if crlf:
        errs.append("CRLF in %s" % crlf)
    if bad_json:
        errs.append("invalid JSON/UTF-8: %s" % bad_json)
    if cjk:
        errs.append("unexpected non-English text at %s" % cjk)
    if errs:
        record("Encoding & text", "FAIL", "; ".join(errs))
    else:
        record("Encoding & text", "PASS", "%d files UTF-8/LF/English clean" % checked)


def check_secrets_and_ignored(files):
    if not os.path.isdir(os.path.join(ROOT, ".git")):
        record("Tracked artifacts", "SKIP", "no .git directory present")
        return
    try:
        tracked_out = _check_output_headless(_git_cmd("ls-files"), cwd=ROOT, text=True)
        tracked = [line.strip() for line in tracked_out.splitlines() if line.strip()]
    except Exception as e:
        record("Tracked artifacts", "FAIL", "git ls-files failed: %s" % e)
        return

    forbidden_substrings = (
        "config.json", "password", ".settings.json", ".exe", ".log", ".pyc",
        "models.md", "runlocalmuse.bat",
    )
    forbidden_prefixes = ("MuseBridge/Tray/", "jupyter-env/", "workspace/")
    bad_tracked = []
    for f in tracked:
        fl = f.lower()
        if any(f.startswith(p) for p in forbidden_prefixes):
            bad_tracked.append(f)
        elif f == "REVIEW.md":
            bad_tracked.append(f)
        elif any(s in fl for s in forbidden_substrings) and not f.endswith(".example.json"):
            bad_tracked.append(f)

    # Verify tracked files do not match .gitignore
    ignored_tracked = []
    if tracked:
        res = _run_headless(
            _git_cmd("check-ignore", "--stdin"),
            cwd=ROOT, input="\n".join(tracked), text=True, capture_output=True,
        )
        ignored_tracked = [line.strip() for line in (res.stdout or "").splitlines() if line.strip()]

    errs = []
    if bad_tracked:
        errs.append("forbidden tracked files: %s" % bad_tracked)
    if ignored_tracked:
        errs.append("tracked files match .gitignore: %s" % ignored_tracked)
    if errs:
        record("Tracked artifacts", "FAIL", "; ".join(errs))
    else:
        record("Tracked artifacts", "PASS", "%d tracked files clean by name (filenames only; contents and untracked files are not scanned - still inspect git status before committing)" % len(tracked))


def check_python_syntax(files):
    py_files = [f for f in files if f.endswith(".py") and (f.startswith("jupyter/") or f.startswith("scripts/"))]
    errs = []
    for f in py_files:
        src = open(os.path.join(ROOT, f), "r", encoding="utf-8").read()
        try:
            compile(src, f, "exec")
        except SyntaxError as e:
            errs.append("%s:%s %s" % (f, e.lineno, e.msg))
    if errs:
        record("Python syntax", "FAIL", "; ".join(errs))
    else:
        record("Python syntax", "PASS", "%d Python files compiled cleanly" % len(py_files))


def check_powershell_syntax(files):
    ps_files = [f for f in files if f.endswith(".ps1") and (f.startswith("jupyter/") or f.startswith("scripts/"))]
    if platform.system() != "Windows":
        record("PowerShell syntax", "SKIP", "non-Windows host (%s)" % platform.system())
        return
    errs = []
    for f in ps_files:
        abs_path = os.path.join(ROOT, f).replace("'", "''")
        cmd = (
            "$errs = $null; "
            "$null = [System.Management.Automation.Language.Parser]::ParseFile('%s', [ref]$null, [ref]$errs); "
            "if ($errs -and $errs.Count -gt 0) { $errs | ForEach-Object { $_.Message }; exit 1 }"
            % abs_path
        )
        res = _run_headless(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", cmd],
            cwd=ROOT, text=True, capture_output=True,
        )
        if res.returncode != 0:
            msg = (res.stdout or res.stderr or "parse error").strip().replace("\n", " | ")
            errs.append("%s: %s" % (f, msg))
    if errs:
        record("PowerShell syntax", "FAIL", "; ".join(errs))
    else:
        record("PowerShell syntax", "PASS", "%d PowerShell scripts parsed cleanly" % len(ps_files))


def _check_python_headless(f, src):
    """AST-based headless spawn audit for Python files."""
    errs = []
    try:
        tree = ast.parse(src, filename=f)
    except SyntaxError:
        return errs

    os_aliases = set()
    os_direct_banned = {}  # local_name -> original_name
    sp_aliases = set()
    sp_direct_funcs = {}   # local_name -> original_name
    sp_spawn_names = {"run", "Popen", "call", "check_output", "check_call"}

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                asname = alias.asname or alias.name
                if alias.name == "os":
                    os_aliases.add(asname)
                elif alias.name == "subprocess":
                    sp_aliases.add(asname)
        elif isinstance(node, ast.ImportFrom):
            if node.module == "os":
                for alias in node.names:
                    if alias.name in ("system", "popen") or alias.name.startswith("spawn"):
                        os_direct_banned[alias.asname or alias.name] = "os." + alias.name
            elif node.module == "subprocess":
                for alias in node.names:
                    if alias.name in sp_spawn_names:
                        sp_direct_funcs[alias.asname or alias.name] = "subprocess." + alias.name

    def _expr_has_no_window(expr):
        for n in ast.walk(expr):
            if isinstance(n, ast.Name) and n.id in ("CREATE_NO_WINDOW", "_NO_WINDOW"):
                return True
            if isinstance(n, ast.Attribute) and n.attr in ("CREATE_NO_WINDOW", "_NO_WINDOW"):
                return True
        return False

    def _visit(node, in_helper=False):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            child_helper = in_helper or ("_headless" in node.name)
            for child in ast.iter_child_nodes(node):
                _visit(child, child_helper)
            return
        if isinstance(node, ast.Call):
            fn = node.func
            lineno = getattr(node, "lineno", 0)
            if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name):
                if fn.value.id in os_aliases and (
                    fn.attr in ("system", "popen") or fn.attr.startswith("spawn")
                ):
                    errs.append("%s:%d os.%s banned (use subprocess + CREATE_NO_WINDOW)" % (f, lineno, fn.attr))
                elif fn.value.id in sp_aliases and fn.attr in sp_spawn_names:
                    if not in_helper:
                        cf = next((kw.value for kw in node.keywords if kw.arg == "creationflags"), None)
                        if cf is None or not _expr_has_no_window(cf):
                            errs.append("%s:%d subprocess.%s without CREATE_NO_WINDOW" % (f, lineno, fn.attr))
            elif isinstance(fn, ast.Name):
                if fn.id in os_direct_banned:
                    errs.append("%s:%d %s banned (use subprocess + CREATE_NO_WINDOW)" % (f, lineno, os_direct_banned[fn.id]))
                elif fn.id in sp_direct_funcs:
                    if not in_helper:
                        cf = next((kw.value for kw in node.keywords if kw.arg == "creationflags"), None)
                        if cf is None or not _expr_has_no_window(cf):
                            errs.append("%s:%d %s without CREATE_NO_WINDOW" % (f, lineno, sp_direct_funcs[fn.id]))
        for child in ast.iter_child_nodes(node):
            _visit(child, in_helper)

    _visit(tree, False)
    return errs


def _strip_ps_comments(src):
    """Remove PowerShell <# ... #> block comments and # line comments while preserving line count."""
    # Replace block comments with equal number of newlines so line numbers match.
    def _keep_newlines(m):
        return "\n" * m.group(0).count("\n")

    no_blocks = re.sub(r"<#.*?#>", _keep_newlines, src, flags=re.DOTALL)
    cleaned_lines = []
    for line in no_blocks.splitlines():
        in_sq = False
        in_dq = False
        out = []
        i = 0
        while i < len(line):
            ch = line[i]
            if ch == "`" and in_dq and i + 1 < len(line):
                out.append(line[i:i + 2])
                i += 2
                continue
            if ch == "'" and not in_dq:
                in_sq = not in_sq
            elif ch == '"' and not in_sq:
                in_dq = not in_dq
            elif ch == "#" and not in_sq and not in_dq:
                break
            out.append(ch)
            i += 1
        cleaned_lines.append("".join(out))
    return cleaned_lines


def _check_ps_headless(f, src):
    """Comment-aware headless spawn audit for PowerShell files."""
    errs = []
    lines = _strip_ps_comments(src)
    # Build logical statements (joining trailing backtick line continuations).
    stmts = []
    i = 0
    while i < len(lines):
        start_ln = i + 1
        buf = [lines[i]]
        while lines[i].rstrip().endswith("`") and i + 1 < len(lines):
            i += 1
            buf.append(lines[i])
        stmts.append((start_ln, " ".join(buf)))
        i += 1

    hidden_re = re.compile(r"-WindowStyle\s+['\"]?Hidden['\"]?", re.IGNORECASE)
    ps_launch_re = re.compile(r"\b(?:powershell|pwsh)(?:\.exe)?\b", re.IGNORECASE)
    start_proc_re = re.compile(r"\bStart-Process\b", re.IGNORECASE)

    for ln, stmt in stmts:
        if start_proc_re.search(stmt) and not hidden_re.search(stmt):
            errs.append("%s:%d Start-Process without -WindowStyle Hidden" % (f, ln))
        if ps_launch_re.search(stmt) and not hidden_re.search(stmt):
            errs.append("%s:%d powershell/pwsh launch without -WindowStyle Hidden" % (f, ln))

    joined = "\n".join(lines)
    if re.search(r"Win32_Process\b", joined, re.IGNORECASE) and re.search(
        r"-MethodName\s+['\"]?Create['\"]?|\.Create\(", joined, re.IGNORECASE
    ):
        has_startup = bool(re.search(r"Win32_ProcessStartup", joined, re.IGNORECASE))
        has_show0 = bool(re.search(r"ShowWindow\s*=\s*(?:\[uint16\])?\s*0\b", joined, re.IGNORECASE))
        has_psi = bool(re.search(r"ProcessStartupInformation", joined, re.IGNORECASE))
        if not (has_startup and has_show0 and has_psi):
            errs.append(
                "%s: WMI Win32_Process Create without Win32_ProcessStartup ShowWindow = 0" % f
            )
    return errs


def _strip_cs_comments(src):
    """Strip C# // and /* ... */ comments while preserving string literals and newlines."""
    out = []
    i = 0
    n = len(src)
    while i < n:
        ch = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if ch == "@" and nxt == '"':
            out.append('@"')
            i += 2
            while i < n:
                if src[i] == '"' and i + 1 < n and src[i + 1] == '"':
                    out.append('""')
                    i += 2
                elif src[i] == '"':
                    out.append('"')
                    i += 1
                    break
                else:
                    out.append(src[i])
                    i += 1
            continue
        if ch == '"':
            out.append(ch)
            i += 1
            while i < n:
                if src[i] == "\\" and i + 1 < n:
                    out.append(src[i:i + 2])
                    i += 2
                elif src[i] == '"':
                    out.append('"')
                    i += 1
                    break
                else:
                    out.append(src[i])
                    i += 1
            continue
        if ch == "'":
            out.append(ch)
            i += 1
            while i < n:
                if src[i] == "\\" and i + 1 < n:
                    out.append(src[i:i + 2])
                    i += 2
                elif src[i] == "'":
                    out.append("'")
                    i += 1
                    break
                else:
                    out.append(src[i])
                    i += 1
            continue
        if ch == "/" and nxt == "/":
            while i < n and src[i] != "\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i < n and not (src[i] == "*" and i + 1 < n and src[i + 1] == "/"):
                if src[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _check_cs_headless(f, src):
    """Comment-aware headless spawn audit for C# files."""
    errs = []
    cleaned = _strip_cs_comments(src)
    lines = cleaned.splitlines()
    for i, line in enumerate(lines):
        if re.search(r"\bnew\s+ProcessStartInfo\s*(?:\(|\{)", line):
            # Gather lines up to Process.Start or end of block (max 15 lines).
            block_lines = []
            for j in range(i, min(len(lines), i + 15)):
                block_lines.append(lines[j])
                if j > i and (".Start(" in lines[j] or ".Start()" in lines[j]):
                    break
            block = "\n".join(block_lines)
            if not re.search(r"CreateNoWindow\s*=\s*true", block):
                errs.append("%s:%d ProcessStartInfo without CreateNoWindow = true" % (f, i + 1))
            if not re.search(r"UseShellExecute\s*=\s*false", block):
                errs.append("%s:%d ProcessStartInfo without UseShellExecute = false" % (f, i + 1))
        # Flag multi-argument Process.Start(exe, args) which skips ProcessStartInfo
        # (single-arg Process.Start(url) for user-clicked browser links is allowed).
        for m in re.finditer(r"\bProcess\.Start\s*\(", line):
            arg_start = m.end()
            depth = 1
            in_str = False
            has_top_comma = False
            k = arg_start
            while k < len(line) and depth > 0:
                c = line[k]
                if c == "\\" and in_str:
                    k += 2
                    continue
                if c == '"':
                    in_str = not in_str
                elif not in_str:
                    if c == "(":
                        depth += 1
                    elif c == ")":
                        depth -= 1
                    elif c == "," and depth == 1:
                        has_top_comma = True
                k += 1
            if has_top_comma:
                errs.append("%s:%d multi-argument Process.Start bypasses ProcessStartInfo/CreateNoWindow" % (f, i + 1))
    return errs


def check_headless_spawns(files):
    """Every spawn in shipped code must be headless (zero console pop-ups).

    Python: AST check - subprocess.* only inside a *_headless helper or with
    CREATE_NO_WINDOW in creationflags; os.system/popen/spawn* are banned.
    PowerShell: Start-Process / powershell.exe / pwsh need -WindowStyle Hidden;
    WMI Win32_Process Create needs Win32_ProcessStartup ShowWindow = 0.
    C#: every ProcessStartInfo block needs CreateNoWindow = true and
    UseShellExecute = false; multi-arg Process.Start(exe, args) is banned
    (single-arg Process.Start(url) opening a user-clicked browser page is allowed).
    """
    errs = []
    checked = 0
    for f in files:
        if not f.endswith((".py", ".ps1", ".cs")):
            continue
        if not (f.startswith("jupyter/") or f.startswith("scripts/") or f.startswith("MuseBridge/")):
            continue
        checked += 1
        src = open(os.path.join(ROOT, f), encoding="utf-8-sig").read()
        if f.endswith(".py"):
            errs.extend(_check_python_headless(f, src))
        elif f.endswith(".ps1"):
            errs.extend(_check_ps_headless(f, src))
        elif f.endswith(".cs"):
            errs.extend(_check_cs_headless(f, src))
    if errs:
        record("Headless spawns", "FAIL", "; ".join(errs))
    else:
        record("Headless spawns", "PASS",
               "%d code files scanned, every spawn headless" % checked)


# ---------- Document structure ----------
# docs/ and skills/ are read by Muse a layer at a time. These checks keep the
# layers small, say what each file is for, and keep every rule in one place.

SCOPE_LABELS = ("> **Covers:**", "> **Does not cover:**", "> **Read when:**")

# Bytes. The entry guide is read for every task, so it has to stay short.
SIZE_BUDGETS = (
    ("entry guide", ("docs/muse-guide.md",), 6 * 1024),
    ("ordinary PC work", ("docs/muse-guide.md", "docs/local-work.md"), 20 * 1024),
    ("README", ("README.md",), 7 * 1024),
)

# Documents read without any Google channel. They may point to one, but the
# rules themselves belong in docs/google/ and skills/call-*.
CORE_DOCS = (
    "docs/muse-guide.md", "docs/local-work.md", "docs/bridge-changes.md",
    "docs/setup-muse-local.md", "docs/jupyter.md", "docs/tailscale.md",
    "docs/tray.md", "docs/browser.md", "docs/architecture.md",
)
GOOGLE_RE = re.compile(r"\b(?:agy|gemini|ai studio|antigravity)\b", re.IGNORECASE)
GOOGLE_LINK_RE = re.compile(r"\]\([^)]*(?:google/|skills/call-)[^)]*\)")

# Model names change on the platforms, so only models.md may hold them.
MODEL_RE = re.compile(
    r"\bgemini[- ]\d|\bgemini-[a-z0-9.]+-(?:low|medium|high|xhigh)\b"
    r"|\b(?:carbon|neon|helium|hydrogen)\b",
    re.IGNORECASE)
MODEL_ALLOWED_LINE = "*Built with Muse,"  # README build credit

DUPLICATE_WORDS = 22  # a shared run this long is a copied rule, not chance


def _read(rel):
    with open(os.path.join(ROOT, rel), "r", encoding="utf-8") as fh:
        return fh.read()


def _muse_docs(files):
    return [f for f in files if f.endswith(".md")
            and (f.startswith("docs/") or f.startswith("skills/"))]


def check_scope_headers(files):
    bad = []
    docs = _muse_docs(files)
    for f in docs:
        head = _read(f).splitlines()[:8]
        missing = [lab for lab in SCOPE_LABELS
                   if not any(ln.startswith(lab) and len(ln) > len(lab) + 1 for ln in head)]
        if missing:
            bad.append("%s is missing %s" % (f, ", ".join(missing)))
    if bad:
        record("Scope headers", "FAIL", "; ".join(bad)
               + ". Add the three lines under the title so Muse knows whether to read the file.")
    else:
        record("Scope headers", "PASS", "%d documents say what they cover" % len(docs))


def check_sizes():
    bad = []
    seen = []
    for name, paths, limit in SIZE_BUDGETS:
        size = sum(os.path.getsize(os.path.join(ROOT, p)) for p in paths)
        seen.append("%s %.1f/%d KB" % (name, size / 1024.0, limit // 1024))
        if size > limit:
            bad.append("%s is %d bytes, limit %d" % (name, size, limit))
    if bad:
        record("Document size", "FAIL", "; ".join(bad)
               + ". Move detail to the document that owns it instead of raising the limit.")
    else:
        record("Document size", "PASS", ", ".join(seen))


def check_google_separation(files):
    leaks = []
    for f in CORE_DOCS:
        for idx, line in enumerate(_read(f).splitlines(), 1):
            if GOOGLE_RE.search(line) and not GOOGLE_LINK_RE.search(line):
                # The health check names its optional last line "agy CLI".
                if "agy CLI" in line and "optional" in line:
                    continue
                leaks.append("%s:%d" % (f, idx))
    models = []
    for f in files:
        if not f.endswith((".md", ".yaml", ".html")):
            continue
        for idx, line in enumerate(_read(f).splitlines(), 1):
            if MODEL_RE.search(line) and not line.startswith(MODEL_ALLOWED_LINE):
                models.append("%s:%d" % (f, idx))
    errs = []
    if leaks:
        errs.append("Google channel rules outside docs/google/ at %s (link to the rule instead)"
                    % ", ".join(leaks))
    if models:
        errs.append("fixed model names at %s (models belong in models.md, written by call-init)"
                    % ", ".join(models))
    if errs:
        record("Google separation", "FAIL", "; ".join(errs))
    else:
        record("Google separation", "PASS", "core documents only link to it, no fixed model names")


def _prose_words(text):
    """(word, line) pairs without code blocks, link targets, or punctuation."""
    out = []
    in_code = False
    for idx, line in enumerate(text.splitlines(), 1):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        line = re.sub(r"\]\([^)]*\)", "]", line)
        out.extend((w, idx) for w in re.findall(r"[a-z0-9_.-]*[a-z0-9]", line.lower()))
    return out


def check_duplicate_rules(files):
    first = {}
    hits = {}
    for f in _muse_docs(files):
        words = _prose_words(_read(f))
        for i in range(len(words) - DUPLICATE_WORDS + 1):
            key = " ".join(w for w, _ in words[i:i + DUPLICATE_WORDS])
            if key not in first:
                first[key] = (f, words[i][1])
            elif first[key][0] != f:
                hits.setdefault((first[key], (f, words[i][1])), key)
    pairs = {}
    for (a, b) in hits:
        pairs.setdefault((a[0], b[0]), (a, b))
    if pairs:
        record("Single source", "FAIL", "; ".join(
            "%s:%d repeats %s:%d" % (b[0], b[1], a[0], a[1]) for a, b in pairs.values())
            + ". Keep the rule in one file and link to it.")
    else:
        record("Single source", "PASS", "no rule text is copied between documents")


def check_tutorial_commands():
    """The browser tutorial repeats some install commands for people.

    The ones that change Windows (tasks, firewall rules) and the launcher
    must be identical to install-steps.md, in both modes.
    """
    norm = lambda s: re.sub(r"\s+", " ", s).strip()
    guide = re.findall(r"```[a-z]*\n(.*?)```", _read("docs/install-steps.md"), re.DOTALL)
    page = [norm(html.unescape(re.sub(r"<[^>]+>", "", b))) for b in
            re.findall(r"<pre[^>]*>(.*?)</pre>", _read("MuseBridge/MuseBridge-Tutorial.html"), re.DOTALL)]
    markers = ("Register-ScheduledTask", "New-NetFirewallRule", "@echo off", "scripts\\pair.ps1")
    wanted = [b for b in guide if any(m in b for m in markers)]
    missing = [norm(b)[:70] for b in wanted if not any(norm(b) in p for p in page)]
    if missing or not wanted:
        record("Tutorial commands", "FAIL",
               "commands in install-steps.md that the tutorial does not match: %s" % (missing or "none found"))
    else:
        record("Tutorial commands", "PASS", "%d shared commands match" % len(wanted))


def main():
    files = walk_repo()
    leftovers = [f for f in files if f in RETIRED_FILES]
    if leftovers:
        files = [f for f in files if f not in RETIRED_FILES]
        record("Old files", "NOTE", "left from an older version, not checked: %s. "
               "Nothing uses them; they can be deleted once the user agrees"
               % ", ".join("%s (now %s)" % (f, RETIRED_FILES[f]) for f in leftovers))
    check_links(files)
    check_skills_and_refs(files)
    check_encoding_cjk_json(files)
    check_secrets_and_ignored(files)
    check_python_syntax(files)
    check_powershell_syntax(files)
    check_headless_spawns(files)
    check_scope_headers(files)
    check_sizes()
    check_google_separation(files)
    check_duplicate_rules(files)
    check_tutorial_commands()

    fails = [r for r in results if r[1] == "FAIL"]
    skips = [r for r in results if r[1] == "SKIP"]
    if fails:
        print("Result: FAIL (%d failing check(s))" % len(fails))
        sys.exit(1)
    if skips:
        print("Result: PASS (with %d skipped check(s))" % len(skips))
    else:
        print("Result: PASS - all checks ok.")


if __name__ == "__main__":
    main()
