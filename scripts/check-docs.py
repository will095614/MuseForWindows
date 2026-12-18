#!/usr/bin/env python3
"""Offline repository hygiene, documentation, and syntax check.

Requires no Tailscale tunnel, no config.json, and no live PC bridge.
Run from anywhere inside the repository (or anywhere on disk):

    python scripts/check-docs.py
"""
import json
import os
import platform
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXT_EXTS = (".md", ".yaml", ".yml", ".py", ".ps1", ".cs", ".html", ".json", ".gitignore")
SKIP_DIRS = {".git", ".freebuff", "__pycache__"}
EXPECTED_SKILLS = {"call-agy", "call-ai-studio", "call-gemini-web", "call-init", "fix-bridge"}
LEGACY_BAT = "\u555f\u52d5 MuseBridge.bat"

results = []


def record(name, status, detail):
    results.append((name, status, detail))
    print("%-6s %-22s %s" % (status, name + ":", detail))


def walk_repo():
    files = []
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = sorted(d for d in dn if d not in SKIP_DIRS)
        for f in sorted(fn):
            rel = os.path.relpath(os.path.join(dp, f), ROOT).replace("\\", "/")
            files.append(rel)
    return sorted(files)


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
        re.compile(r"\b(?:6|six)\s+skills?\b|skills?\s*\(\s*6\s*\)", re.IGNORECASE),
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
        record("Skills & refs", "PASS", "5 skills present, 0 removed/stale references")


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
        tracked_out = subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True)
        tracked = [line.strip() for line in tracked_out.splitlines() if line.strip()]
    except Exception as e:
        record("Tracked artifacts", "FAIL", "git ls-files failed: %s" % e)
        return

    forbidden_substrings = ("config.json", "password", ".settings.json", ".exe", ".log", ".pyc")
    forbidden_prefixes = ("MuseBridge/Tray/", "jupyter-env/")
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
        res = subprocess.run(
            ["git", "check-ignore", "--stdin"],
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
        record("Tracked artifacts", "PASS", "%d tracked files clean, 0 ignored/secret artifacts" % len(tracked))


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
        res = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", cmd],
            cwd=ROOT, text=True, capture_output=True,
        )
        if res.returncode != 0:
            msg = (res.stdout or res.stderr or "parse error").strip().replace("\n", " | ")
            errs.append("%s: %s" % (f, msg))
    if errs:
        record("PowerShell syntax", "FAIL", "; ".join(errs))
    else:
        record("PowerShell syntax", "PASS", "%d PowerShell scripts parsed cleanly" % len(ps_files))


def main():
    files = walk_repo()
    check_links(files)
    check_skills_and_refs(files)
    check_encoding_cjk_json(files)
    check_secrets_and_ignored(files)
    check_python_syntax(files)
    check_powershell_syntax(files)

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
