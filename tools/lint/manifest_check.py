#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Manifest drift check for obl-firmware: west.yml against its own rules and against a fetched workspace.

Usage:
    python -B tools/lint/manifest_check.py [--root DIR] [--workspace DIR] [--list-rules]

Layer A (always): west.yml below --root (default: two folders above this script)
is read line by line with a strict grammar, because the standard library has no
YAML parser. Every revision must be exactly 40 lowercase hex digits (a project
other than zephyr may use a vMAJOR.MINOR.PATCH tag once it has a release), the
zephyr revision line carries a trailing comment "# vMAJOR.MINOR.PATCH", zephyr
imports with a non-empty name-allowlist, no path-allowlist, group-filter or
blocklist key exists, every project has an https url and a unique name, and the
manifest has a self path. A line outside the grammar is exit 2.

Layer B (--workspace DIR, after "west update"): the folder of every project
holds a git checkout whose HEAD equals the pin of west.yml (a tag pin is compared
with the commit the tag names), and the VERSION file of zephyr equals the version
comment. The self project is skipped. Only the projects written in west.yml are
compared: the modules that the name allow-list brings in take the pins of Zephyr's
own manifest.

Output line: <RULE> west.yml:<line>: <message>
Last line:   manifest: ok (<n> projects)   or   manifest: <k> finding(s)
Findings are sorted by line and rule. Paths are relative to --root.

Exit codes: 0 no finding, 1 findings, 2 the check cannot run (west.yml missing,
unreadable, empty or outside the grammar, no project, workspace folder or git
missing, Python older than 3.11); exit 2 prints one line "M000 <reason>", so the
check can never pass by checking nothing.

Python standard library only. git is run with an argument list and no shell.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

MANIFEST_FILE = "west.yml"

RULES = [
    ("M000", "The check cannot run: west.yml is missing, empty, outside the line grammar or holds no project; "
             "the workspace folder or git is missing (exit 2)."),
    ("M001", "A project has no revision."),
    ("M002", "A revision is not a full 40-digit lowercase commit hash (a project other than zephyr may use a "
             "vMAJOR.MINOR.PATCH tag)."),
    ("M003", "The zephyr revision line has no trailing comment of the form # vMAJOR.MINOR.PATCH."),
    ("M004", "The zephyr project has no import with a non-empty name-allowlist."),
    ("M005", "A path-allowlist, group-filter, name-blocklist or path-blocklist key is present."),
    ("M006", "A project has no url or its url does not start with https://."),
    ("M007", "Two projects have the same name."),
    ("M008", "The manifest has no self path."),
    ("M009", "Workspace: the folder of a project is missing or its HEAD differs from the pin."),
    ("M010", "Workspace: the VERSION file of zephyr is missing or differs from the version comment."),
]

COMMENT_OR_BLANK_RE = re.compile(r"^\s*(#.*)?$")
FORBIDDEN_RE = re.compile(r"^\s*(path-allowlist|group-filter|name-blocklist|path-blocklist)\s*:")
ANY_LIST_ITEM_RE = re.compile(r"^\s+-(\s|$)")
MANIFEST_RE = re.compile(r"^manifest:[ ]*$")
PROJECTS_RE = re.compile(r"^  projects:[ ]*$")
SELF_RE = re.compile(r"^  self:[ ]*$")
SELF_PATH_RE = re.compile(r"^    path:[ ]+(\S+)[ ]*$")
NAME_RE = re.compile(r"^    - name:[ ]+([A-Za-z0-9_.-]+)[ ]*$")
URL_RE = re.compile(r"^      url:[ ]+(\S+)[ ]*$")
REVISION_RE = re.compile(r"^      revision:[ ]+(\S+)(?:[ ]+#[ ]*(.*?))?[ ]*$")
PATH_RE = re.compile(r"^      path:[ ]+(\S+)[ ]*$")
IMPORT_RE = re.compile(r"^      import:[ ]*$")
ALLOW_RE = re.compile(r"^        name-allowlist:[ ]*$")
ITEM_RE = re.compile(r"^          - ([A-Za-z0-9_.-]+)[ ]*$")

HASH_RE = re.compile(r"^[0-9a-f]{40}$")
TAG_RE = re.compile(r"^v[0-9]+\.[0-9]+\.[0-9]+$")
VERSION_COMMENT_RE = re.compile(r"^v([0-9]+)\.([0-9]+)\.([0-9]+)$")
SAFE_PATH_RE = re.compile(r"^[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*$")
VERSION_LINE_RE = re.compile(r"^\s*(VERSION_MAJOR|VERSION_MINOR|PATCHLEVEL)\s*=\s*([0-9]+)\s*$")

ZEPHYR = "zephyr"
GIT_TIMEOUT = 60


class Abort(Exception):
    """The check cannot run (exit 2)."""


def read_manifest(root):
    path = Path(root) / MANIFEST_FILE
    try:
        data = path.read_bytes()
    except OSError:
        raise Abort("%s cannot be read" % MANIFEST_FILE)
    if b"\x00" in data:
        raise Abort("%s holds a NUL byte" % MANIFEST_FILE)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Abort("%s is not valid UTF-8" % MANIFEST_FILE)
    return text.replace("\r\n", "\n").replace("\r", "\n")


def new_project(name, line):
    return {"name": name, "line": line, "url": None, "url_line": None, "revision": None, "rev_line": None,
            "comment": None, "path": None, "import_line": None, "allow_line": None, "allow": []}


def parse_manifest(text):
    """Return (projects, self_info, manifest_line, findings of M005). Raise Abort on a line outside the grammar."""
    projects = []
    self_info = {"line": None, "path": None}
    manifest_line = None
    findings = []
    section = None
    cur = None
    sub = None
    seen_content = False

    def unsupported(no, why="unsupported line"):
        raise Abort("%s:%d: %s" % (MANIFEST_FILE, no, why))

    for no, raw in enumerate(text.split("\n"), 1):
        if COMMENT_OR_BLANK_RE.match(raw):
            continue
        seen_content = True
        match = FORBIDDEN_RE.match(raw)
        if match:
            findings.append((no, "M005", "key %s is not allowed" % match.group(1)))
            sub = "forbidden"
            continue
        if sub == "forbidden":
            if ANY_LIST_ITEM_RE.match(raw):
                continue
            sub = None
        if MANIFEST_RE.match(raw):
            if manifest_line is not None:
                unsupported(no, "duplicate manifest key")
            manifest_line = no
            section = "manifest"
            cur = None
            sub = None
        elif PROJECTS_RE.match(raw):
            if section != "manifest":
                unsupported(no)
            section = "projects"
            cur = None
            sub = None
        elif SELF_RE.match(raw):
            if manifest_line is None or self_info["line"] is not None:
                unsupported(no)
            section = "self"
            self_info["line"] = no
            cur = None
            sub = None
        elif NAME_RE.match(raw):
            if section != "projects":
                unsupported(no)
            cur = new_project(NAME_RE.match(raw).group(1), no)
            projects.append(cur)
            sub = None
        elif SELF_PATH_RE.match(raw):
            if section != "self" or self_info["path"] is not None:
                unsupported(no, "unsupported line" if section != "self" else "duplicate key path")
            self_info["path"] = SELF_PATH_RE.match(raw).group(1)
        elif URL_RE.match(raw):
            if cur is None or cur["url"] is not None:
                unsupported(no, "unsupported line" if cur is None else "duplicate key url")
            cur["url"] = URL_RE.match(raw).group(1)
            cur["url_line"] = no
            sub = None
        elif REVISION_RE.match(raw):
            if cur is None or cur["revision"] is not None:
                unsupported(no, "unsupported line" if cur is None else "duplicate key revision")
            match = REVISION_RE.match(raw)
            cur["revision"] = match.group(1)
            cur["comment"] = match.group(2)
            cur["rev_line"] = no
            sub = None
        elif PATH_RE.match(raw):
            if cur is None or cur["path"] is not None:
                unsupported(no, "unsupported line" if cur is None else "duplicate key path")
            cur["path"] = PATH_RE.match(raw).group(1)
            sub = None
        elif IMPORT_RE.match(raw):
            if cur is None or cur["import_line"] is not None:
                unsupported(no, "unsupported line" if cur is None else "duplicate key import")
            cur["import_line"] = no
            sub = "import"
        elif ALLOW_RE.match(raw):
            if cur is None or sub != "import" or cur["allow_line"] is not None:
                unsupported(no)
            cur["allow_line"] = no
            sub = "allow"
        elif ITEM_RE.match(raw):
            if cur is None or sub != "allow":
                unsupported(no)
            cur["allow"].append(ITEM_RE.match(raw).group(1))
        else:
            unsupported(no)
    if not seen_content:
        raise Abort("%s holds no manifest content" % MANIFEST_FILE)
    if not projects:
        raise Abort("%s: the manifest holds no project" % MANIFEST_FILE)
    return projects, self_info, manifest_line, findings


def shorten(value, limit=60):
    return value if len(value) <= limit else value[:limit] + "..."


def layer_a(projects, self_info, manifest_line, parse_findings):
    """Return the findings (line, rule, message) of the text layer."""
    findings = list(parse_findings)
    names = {}
    for p in projects:
        name = p["name"]
        if name in names:
            findings.append((p["line"], "M007", "project name %s is used twice (first at line %d)" % (name, names[name])))
        else:
            names[name] = p["line"]
        if p["revision"] is None:
            findings.append((p["line"], "M001", "project %s has no revision" % name))
        else:
            rev = p["revision"]
            if HASH_RE.match(rev):
                pass
            elif name != ZEPHYR and TAG_RE.match(rev):
                pass
            elif name == ZEPHYR:
                findings.append((p["rev_line"], "M002",
                                 "revision %s of %s is not a full 40-digit lowercase commit hash" % (shorten(rev), name)))
            else:
                findings.append((p["rev_line"], "M002",
                                 "revision %s of %s is neither a full 40-digit lowercase commit hash nor a vMAJOR.MINOR.PATCH tag"
                                 % (shorten(rev), name)))
            if name == ZEPHYR and (p["comment"] is None or not VERSION_COMMENT_RE.match(p["comment"])):
                findings.append((p["rev_line"], "M003",
                                 "the revision line of zephyr needs a trailing comment of the form # vMAJOR.MINOR.PATCH"))
        if name == ZEPHYR:
            if p["import_line"] is None:
                findings.append((p["line"], "M004", "project zephyr has no import with a name-allowlist"))
            elif not p["allow"]:
                findings.append((p["import_line"], "M004", "the import of zephyr has no name-allowlist or an empty one"))
        if p["url"] is None:
            findings.append((p["line"], "M006", "project %s has no url" % name))
        elif not p["url"].startswith("https://") or len(p["url"]) <= len("https://"):
            findings.append((p["url_line"], "M006", "the url of %s does not start with https://" % name))
    if self_info["path"] is None:
        findings.append((self_info["line"] or manifest_line or 1, "M008", "the manifest has no self path"))
    return findings


def zephyr_version_comment(projects):
    for p in projects:
        if p["name"] == ZEPHYR and p["comment"] is not None:
            match = VERSION_COMMENT_RE.match(p["comment"])
            if match:
                return ".".join(match.groups())
    return None


def run_git(git, folder, *args):
    """Run git in a folder; return (code, stdout). Never a shell, never a prompt."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    try:
        res = subprocess.run([git, "-C", str(folder), *args], capture_output=True, text=True, encoding="utf-8",
                             errors="replace", env=env, timeout=GIT_TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    return res.returncode, res.stdout.strip()


def read_zephyr_version(folder):
    """Return 'MAJOR.MINOR.PATCH' read from the VERSION file, or None when it is missing or incomplete."""
    try:
        text = (folder / "VERSION").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    found = {}
    for line in text.splitlines():
        match = VERSION_LINE_RE.match(line)
        if match:
            found[match.group(1)] = match.group(2)
    if len(found) != 3:
        return None
    return "%d.%d.%d" % (int(found["VERSION_MAJOR"]), int(found["VERSION_MINOR"]), int(found["PATCHLEVEL"]))


def layer_b(projects, workspace):
    """Return the findings of the workspace layer. Raise Abort when it cannot run."""
    ws = Path(workspace)
    if not ws.is_dir():
        raise Abort("the workspace folder does not exist")
    git = shutil.which("git")
    if git is None:
        raise Abort("git was not found")
    findings = []
    expected_version = zephyr_version_comment(projects)
    for p in projects:
        if p["revision"] is None:
            continue
        line = p["rev_line"]
        rel = p["path"] or p["name"]
        if not SAFE_PATH_RE.match(rel) or any(part in (".", "..") for part in rel.split("/")):
            findings.append((line, "M009", "project %s: path %s is not a safe relative folder" % (p["name"], shorten(rel))))
            continue
        folder = ws.joinpath(*rel.split("/"))
        if not folder.is_dir():
            findings.append((line, "M009", "project %s: folder %s is missing" % (p["name"], rel)))
            continue
        if not (folder / ".git").exists():
            findings.append((line, "M009", "project %s: folder %s is not a git checkout" % (p["name"], rel)))
            continue
        pin = p["revision"]
        if HASH_RE.match(pin):
            want = pin
        elif p["name"] != ZEPHYR and TAG_RE.match(pin):
            code, want = run_git(git, folder, "rev-parse", "--verify", "--quiet", pin + "^{commit}")
            if code != 0 or not HASH_RE.match(want):
                findings.append((line, "M009", "project %s in %s: the tag %s does not exist" % (p["name"], rel, pin)))
                continue
        else:
            continue  # layer A reports the shape of the pin
        code, head = run_git(git, folder, "rev-parse", "HEAD")
        if code != 0 or not HASH_RE.match(head):
            findings.append((line, "M009", "project %s in %s: HEAD cannot be read" % (p["name"], rel)))
        elif head != want:
            findings.append((line, "M009", "project %s in %s: HEAD %s differs from the pin %s"
                             % (p["name"], rel, head[:12], want[:12])))
        if p["name"] == ZEPHYR and expected_version is not None:
            actual = read_zephyr_version(folder)
            if actual is None:
                findings.append((line, "M010", "the VERSION file of zephyr in %s is missing or incomplete" % rel))
            elif actual != expected_version:
                findings.append((line, "M010", "the VERSION file of zephyr says %s but the version comment says %s"
                                 % (actual, expected_version)))
    return findings


def run(args):
    if sys.version_info < (3, 11):
        raise Abort("Python 3.11 or newer is required")
    root = Path(args.root) if args.root else Path(__file__).resolve().parents[2]
    projects, self_info, manifest_line, parse_findings = parse_manifest(read_manifest(root))
    findings = layer_a(projects, self_info, manifest_line, parse_findings)
    if args.workspace:
        findings += layer_b(projects, args.workspace)
    for line, rule, msg in sorted(set(findings), key=lambda f: (f[0], f[1], f[2])):
        print("%s %s:%d: %s" % (rule, MANIFEST_FILE, line, msg))
    if findings:
        print("manifest: %d finding(s)" % len(set(findings)))
        return 1
    print("manifest: ok (%d projects)" % len(projects))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Manifest drift check for obl-firmware.")
    ap.add_argument("--root", help="folder that holds west.yml (default: two folders above this script)")
    ap.add_argument("--workspace", help="west workspace folder; also compares the projects of west.yml with their pins")
    ap.add_argument("--list-rules", action="store_true", help="print the rule ids and exit")
    args = ap.parse_args(argv)
    if args.list_rules:
        for rid, text in RULES:
            print("%s %s" % (rid, text))
        return 0
    try:
        return run(args)
    except Abort as exc:
        print("M000 %s" % exc)
        return 2
    except (RecursionError, MemoryError):
        print("M000 internal limit reached while reading a file")
        return 2


if __name__ == "__main__":
    sys.exit(main())
