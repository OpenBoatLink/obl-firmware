#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Setup check for obl-firmware: README, CI workflow and dev container must agree.

Usage:
    python -B tools/lint/setup_check.py [--root DIR] [--list-rules]

It reads four files below --root (default: two folders above this script):
README.md, .github/workflows/ci.yml, .devcontainer/devcontainer.json and
tools/footprint/budgets.toml. The workflow is read as text with regular
expressions, because the standard library has no YAML parser; JSON is read with
the json module and the budgets with tomllib.

What it keeps equal (D-15, D-16, D-17):
  - the setup commands between the markers BEGIN SETUP and END SETUP of the
    README exist in the workflow (the one documented difference: the workflow
    uses "west init -l" because its checkout exists; the Python requirements and
    the SDK come with the container image, so the workflow has no pip and no
    sdk install step);
  - the container image string of the workflow and of the dev container;
  - the SDK version of the README, the workflow folder and the dev container;
  - the build matrix boards and the board keys of budgets.toml (native_sim
    excepted), compared as exact strings;
and it checks the workflow rules: triggers, branches, token permissions, no
event data in run text, actions pinned by full commit, the build job after the
checks job.

Output line: S0xx <path>[:<line>]: <message>
Last line:   setup: ok   or   setup: <k> finding(s)
Findings are sorted by path, line and rule. Paths are relative to --root.

Exit codes: 0 no finding, 1 findings, 2 the check cannot run (a file is missing
or unreadable, ci.yml is empty, budgets.toml cannot be read, Python older than
3.11); exit 2 prints one line "S000 <reason>", so the check can never pass by
checking nothing.

Python standard library only.
"""

import argparse
import json
import re
import sys
from pathlib import Path

README = "README.md"
CI = ".github/workflows/ci.yml"
DEVCONTAINER = ".devcontainer/devcontainer.json"
BUDGETS = "tools/footprint/budgets.toml"

NATIVE_BOARD = "native_sim/native/64"
SWITCHED_OFF_BOARD = "rak4631/nrf52840"
SDK_ENV = "ZEPHYR_SDK_INSTALL_DIR"

RULES = [
    ("S000", "The check cannot run: README.md, ci.yml, devcontainer.json or budgets.toml is missing or unreadable, "
             "ci.yml is empty, or Python is older than 3.11 (exit 2)."),
    ("S001", "The README setup block is missing, doubled or in the wrong order, or lacks west init -m with --mr dev, "
             "west update, west packages pip --install or west sdk install with --version."),
    ("S002", "The workflow has no west init -l, no west update or no west build."),
    ("S003", "The container image of the workflow and of devcontainer.json differ or one is missing."),
    ("S004", "The SDK version of the README block, of the workflow SDK folder and of the dev container folder disagree."),
    ("S005", "The matrix boards of the workflow and the board keys of budgets.toml differ (native_sim excepted), "
             "or the matrix is empty."),
    ("S006", "The switched-off RAK4631 matrix line is missing as a comment, or it is active."),
    ("S007", "A trigger other than push and workflow_dispatch, or push branches other than dev and main."),
    ("S008", "Event data of the workflow context anywhere in the file, or the start of an expression in run text."),
    ("S009", "devcontainer.json is not valid JSON, or has no image or no SDK environment entry."),
    ("S010", "An action is not a first-party action pinned by a full 40-digit lowercase commit."),
    ("S011", "Token permissions other than contents: read."),
    ("S012", "The job build does not list needs: checks, or a job is missing."),
]

BEGIN_RE = re.compile(r"<!--\s*BEGIN SETUP\s*-->")
END_RE = re.compile(r"<!--\s*END SETUP\s*-->")
FENCE_RE = re.compile(r"^\s*(```|~~~)")

TOP_KEY_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*|\"on\"|'on'):(.*)$")
RUN_RE = re.compile(r"^(\s*(?:-\s+)?)run:\s*(.*)$")
USES_RE = re.compile(r"^\s*(?:-\s+)?uses:\s*(\S+)")
IMAGE_RE = re.compile(r"^\s+image:\s*(\S+)")
SDK_ENV_RE = re.compile(r"^\s+" + SDK_ENV + r":\s*(\S+)")
BOARD_RE = re.compile(r"(?:^|[\s{,])board:\s*['\"]?([^\s,}'\"]+)['\"]?")
SDK_DIR_RE = re.compile(r"(?:^|/)zephyr-sdk-([0-9][0-9A-Za-z.+_-]*)/?$")
EVENT_RE = re.compile(r"github\.event|github\s*\[\s*['\"]event")
FULL_ACTION_RE = re.compile(r"^actions/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_./-]+)?@[0-9a-f]{40}$")
BLOCK_SCALAR_RE = re.compile(r"^[|>][-+0-9]*$")

TRIGGERS = ("push", "workflow_dispatch")
BRANCHES = ("dev", "main")


class Abort(Exception):
    """The check cannot run (exit 2)."""


def read_text(root, rel):
    path = Path(root) / rel
    try:
        data = path.read_bytes()
    except OSError:
        raise Abort("%s is missing or cannot be read" % rel)
    if b"\x00" in data:
        raise Abort("%s holds a NUL byte" % rel)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Abort("%s is not valid UTF-8" % rel)
    if text.startswith("\ufeff"):
        text = text[1:]
    return text.replace("\r\n", "\n").replace("\r", "\n")


def indent_of(line):
    return len(line) - len(line.lstrip(" "))


def strip_comment(value):
    """Remove a trailing comment (a hash after whitespace) and surrounding blanks."""
    match = re.search(r"\s#", " " + value)
    if match:
        value = (" " + value)[:match.start()]
    return value.strip()


def unquote(value):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        return value[1:-1]
    return value


def blank_comments(lines):
    """Full-line comments become empty lines, so line numbers stay."""
    return ["" if line.lstrip().startswith("#") else line for line in lines]


def block_of(lines, start):
    """Indices of the lines that belong to the key at lines[start]: every following line that is blank or
    indented deeper, up to the next non-blank line at the same or a lower indent."""
    base = indent_of(lines[start])
    out = []
    for j in range(start + 1, len(lines)):
        line = lines[j]
        if line.strip() == "":
            out.append(j)
            continue
        if indent_of(line) <= base:
            break
        out.append(j)
    return out


def find_top(lines, key):
    """Index of the top-level key (indent 0), or None."""
    for i, line in enumerate(lines):
        if line.startswith(" ") or line == "":
            continue
        match = TOP_KEY_RE.match(line)
        if match and unquote(match.group(1)) == key:
            return i
    return None


def parse_flow_list(value):
    value = strip_comment(value)
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1]
        return [unquote(item) for item in inner.split(",") if item.strip()]
    if value:
        return [unquote(value)]
    return []


def check_readme(readme_text, findings):
    """S001. Returns the SDK version of the setup block, or None."""
    lines = readme_text.split("\n")
    begins = [i for i, line in enumerate(lines) if BEGIN_RE.search(line)]
    ends = [i for i, line in enumerate(lines) if END_RE.search(line)]
    broken = False
    for name, found in (("BEGIN SETUP", begins), ("END SETUP", ends)):
        if not found:
            findings.append((README, None, "S001", "the marker <!-- %s --> is missing" % name))
            broken = True
        elif len(found) > 1:
            findings.append((README, found[1] + 1, "S001", "the marker <!-- %s --> appears %d times" % (name, len(found))))
            broken = True
    if broken:
        return None
    if begins[0] > ends[0]:
        findings.append((README, ends[0] + 1, "S001", "the marker END SETUP comes before BEGIN SETUP"))
        return None

    block = lines[begins[0] + 1:ends[0]]
    commands = []
    in_fence = False
    pending = ""
    for line in block:
        if FENCE_RE.match(line):
            in_fence = not in_fence
            pending = ""
            continue
        if not in_fence:
            continue
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.endswith("\\"):
            pending += stripped[:-1].rstrip() + " "
            continue
        commands.append((pending + stripped).strip())
        pending = ""
    at = begins[0] + 1
    if not commands:
        findings.append((README, at, "S001", "the setup block holds no fenced command"))
        return None

    def find(prefix):
        for cmd in commands:
            if re.match(prefix, cmd):
                return cmd
        return None

    init = find(r"west\s+init\b")
    if init is None or not re.search(r"\s-m\s", init) or not re.search(r"--mr[ =]dev(\s|$)", init):
        findings.append((README, at, "S001", "the setup block lacks west init -m <repository> --mr dev"))
    if find(r"west\s+update(\s|$)") is None:
        findings.append((README, at, "S001", "the setup block lacks west update"))
    pip = find(r"west\s+packages\s+pip\b")
    if pip is None or not re.search(r"--install(\s|$)", pip):
        findings.append((README, at, "S001", "the setup block lacks west packages pip --install"))
    sdk = find(r"west\s+sdk\s+install\b")
    version = None
    if sdk is not None:
        match = re.search(r"--version[ =]+([0-9][0-9A-Za-z.+_-]*)", sdk)
        if match:
            version = match.group(1)
    if sdk is None or version is None:
        findings.append((README, at, "S001", "the setup block lacks west sdk install --version <x>"))
    return version


def check_triggers(code, findings):
    """S007."""
    start = find_top(code, "on")
    if start is None:
        findings.append((CI, None, "S007", "the workflow has no on: block"))
        return
    match = TOP_KEY_RE.match(code[start])
    inline = strip_comment(match.group(2))
    triggers = {}
    push_lines = None
    if inline:
        for name in parse_flow_list(inline):
            triggers[name] = start + 1
        if "push" in triggers:
            findings.append((CI, start + 1, "S007", "push names no branches (dev and main are required)"))
    else:
        children = [j for j in block_of(code, start) if code[j].strip() != ""]
        if not children:
            findings.append((CI, start + 1, "S007", "the on: block is empty"))
            return
        child_indent = indent_of(code[children[0]])
        for j in children:
            if indent_of(code[j]) != child_indent:
                continue
            key = TOP_KEY_RE.match(code[j].strip())
            if key is None:
                findings.append((CI, j + 1, "S007", "unreadable trigger line"))
                continue
            name = unquote(key.group(1))
            triggers[name] = j + 1
            if name == "push":
                push_lines = (j, child_indent)
    for name in sorted(triggers):
        if name not in TRIGGERS:
            findings.append((CI, triggers[name], "S007", "trigger %s is not allowed (only push and workflow_dispatch)" % name))
    for name in TRIGGERS:
        if name not in triggers:
            findings.append((CI, start + 1, "S007", "trigger %s is missing" % name))
    if push_lines is not None:
        j0, base = push_lines
        inner = [j for j in block_of(code, j0) if code[j].strip() != ""]
        if not inner:
            findings.append((CI, j0 + 1, "S007", "push names no branches (dev and main are required)"))
            return
        inner_indent = indent_of(code[inner[0]])
        branches = None
        branches_line = j0 + 1
        for j in inner:
            if indent_of(code[j]) != inner_indent:
                continue
            key = TOP_KEY_RE.match(code[j].strip())
            if key is None:
                findings.append((CI, j + 1, "S007", "unreadable line under push"))
                continue
            if key.group(1) == "branches":
                branches_line = j + 1
                value = strip_comment(key.group(2))
                if value:
                    branches = parse_flow_list(value)
                else:
                    branches = []
                    for k in block_of(code, j):
                        item = code[k].strip()
                        if item.startswith("- "):
                            branches.append(unquote(strip_comment(item[2:])))
            else:
                findings.append((CI, j + 1, "S007", "push may name only branches, not %s" % key.group(1)))
        if branches is None or sorted(branches) != sorted(BRANCHES):
            findings.append((CI, branches_line, "S007", "push branches must be exactly dev and main"))


def check_run_text(raw, code, findings):
    """S008."""
    for i, line in enumerate(raw):
        if EVENT_RE.search(line):
            findings.append((CI, i + 1, "S008", "event data of the workflow context must not appear in this file"))
    i = 0
    while i < len(raw):
        if code[i] == "":
            i += 1
            continue
        match = RUN_RE.match(code[i])
        if not match:
            i += 1
            continue
        column = len(match.group(1))
        value = strip_comment(match.group(2))
        if BLOCK_SCALAR_RE.match(value):
            j = i + 1
            while j < len(raw):
                line = raw[j]
                if line.strip() == "":
                    j += 1
                    continue
                if indent_of(line) <= column:
                    break
                if "${{" in line:
                    findings.append((CI, j + 1, "S008", "an expression starts in run text (pass values through env)"))
                j += 1
            i = j
            continue
        if "${{" in raw[i][match.end(1):]:
            findings.append((CI, i + 1, "S008", "an expression starts in run text (pass values through env)"))
        i += 1


def check_uses(code, findings):
    """S010."""
    for i, line in enumerate(code):
        match = USES_RE.match(line)
        if not match:
            continue
        ref = unquote(match.group(1))
        if FULL_ACTION_RE.match(ref):
            continue
        tail = ref.rsplit("@", 1)[1] if "@" in ref else ""
        if not re.match(r"^[0-9a-f]{40}$", tail):
            findings.append((CI, i + 1, "S010", "%s is not pinned by a full 40-digit lowercase commit" % ref))
        else:
            findings.append((CI, i + 1, "S010", "%s is not a first-party action (owner actions)" % ref))


def check_permissions(code, findings):
    """S011."""
    top = False
    for i, line in enumerate(code):
        match = re.match(r"^(\s*)permissions:\s*(.*)$", line)
        if not match:
            continue
        if match.group(1) == "":
            top = True
        value = strip_comment(match.group(2))
        if value:
            findings.append((CI, i + 1, "S011", "permissions must be a block with contents: read, not %s" % value))
            continue
        entries = []
        for j in block_of(code, i):
            text = code[j].strip()
            if text:
                entries.append(re.sub(r"\s+", " ", strip_comment(text)))
        if entries != ["contents: read"]:
            findings.append((CI, i + 1, "S011", "permissions must be exactly contents: read"))
    if not top:
        findings.append((CI, None, "S011", "the workflow has no top-level permissions block with contents: read"))


def check_jobs(code, findings):
    """S012."""
    start = find_top(code, "jobs")
    if start is None:
        findings.append((CI, None, "S012", "the workflow has no jobs block"))
        return
    children = [j for j in block_of(code, start) if code[j].strip() != ""]
    if not children:
        findings.append((CI, start + 1, "S012", "the jobs block is empty"))
        return
    job_indent = indent_of(code[children[0]])
    jobs = {}
    for j in children:
        if indent_of(code[j]) == job_indent:
            key = TOP_KEY_RE.match(code[j].strip())
            if key:
                jobs[key.group(1)] = j
    if "checks" not in jobs:
        findings.append((CI, start + 1, "S012", "the job checks is missing"))
    if "build" not in jobs:
        findings.append((CI, start + 1, "S012", "the job build is missing"))
        return
    j0 = jobs["build"]
    needs = None
    for j in block_of(code, j0):
        line = code[j]
        match = re.match(r"^(\s*)needs:\s*(.*)$", line)
        if match and len(match.group(1)) == job_indent + 2:
            value = strip_comment(match.group(2))
            if value:
                needs = parse_flow_list(value)
            else:
                needs = []
                for k in block_of(code, j):
                    item = code[k].strip()
                    if item.startswith("- "):
                        needs.append(unquote(strip_comment(item[2:])))
    if needs is None or "checks" not in needs:
        findings.append((CI, j0 + 1, "S012", "the job build must list needs: checks"))


def matrix_boards(code):
    boards = []
    for i, line in enumerate(code):
        if line == "":
            continue
        for match in BOARD_RE.finditer(line):
            boards.append((match.group(1), i + 1))
    return boards


def check_matrix(code, raw, budget_keys, findings):
    """S005 and S006."""
    boards = matrix_boards(code)
    if not boards:
        findings.append((CI, None, "S005", "the build matrix holds no board"))
    else:
        expected = set(budget_keys) | {NATIVE_BOARD}
        names = set()
        for name, line in boards:
            names.add(name)
            if name not in expected:
                findings.append((CI, line, "S005", "matrix board %s has no key in budgets.toml (and is not %s)" % (name, NATIVE_BOARD)))
        for key in sorted(budget_keys):
            if key not in names:
                findings.append((BUDGETS, None, "S005", "budget key %s is not in the matrix of ci.yml" % key))
        if NATIVE_BOARD not in names:
            findings.append((CI, None, "S005", "the matrix has no %s entry" % NATIVE_BOARD))

    commented = 0
    for i, line in enumerate(raw):
        if "rak4631" not in line.lower():
            continue
        if line.lstrip().startswith("#"):
            if re.search(r"board:\s*" + re.escape(SWITCHED_OFF_BOARD), line):
                commented += 1
        else:
            findings.append((CI, i + 1, "S006", "the RAK4631 line is active; it is switched off until Phase 2 (D-08)"))
    if commented == 0 and not any(f[2] == "S006" for f in findings):
        findings.append((CI, None, "S006", "the commented matrix line for %s is missing (D-08)" % SWITCHED_OFF_BOARD))


def load_devcontainer(text, findings):
    """S009. Returns (image, sdk_dir); either may be None."""
    try:
        data = json.loads(text)
    except ValueError as exc:
        line = getattr(exc, "lineno", None)
        findings.append((DEVCONTAINER, line, "S009", "devcontainer.json is not valid JSON"))
        return None, None
    if not isinstance(data, dict):
        findings.append((DEVCONTAINER, None, "S009", "devcontainer.json is not a JSON object"))
        return None, None
    image = data.get("image")
    if not isinstance(image, str) or not image.strip():
        findings.append((DEVCONTAINER, None, "S009", "devcontainer.json has no image"))
        image = None
    env = data.get("containerEnv")
    sdk = env.get(SDK_ENV) if isinstance(env, dict) else None
    if not isinstance(sdk, str) or not sdk.strip():
        findings.append((DEVCONTAINER, None, "S009", "devcontainer.json has no containerEnv entry %s" % SDK_ENV))
        sdk = None
    return image, sdk


def sdk_version_of(path):
    match = SDK_DIR_RE.search(path.strip())
    return match.group(1) if match else None


def load_budget_keys(root):
    try:
        import tomllib
    except ImportError:
        raise Abort("tomllib is missing (Python 3.11 or newer is needed)")
    text = read_text(root, BUDGETS)
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        raise Abort("%s is not valid TOML" % BUDGETS)
    boards = data.get("board")
    if not isinstance(boards, dict) or not boards:
        raise Abort("%s holds no board entry" % BUDGETS)
    return sorted(boards)


def run(root):
    readme_text = read_text(root, README)
    ci_text = read_text(root, CI)
    if ci_text.strip() == "":
        raise Abort("%s is empty" % CI)
    dev_text = read_text(root, DEVCONTAINER)
    budget_keys = load_budget_keys(root)

    findings = []
    raw = ci_text.split("\n")
    code = blank_comments(raw)
    code_text = "\n".join(code)

    readme_sdk = check_readme(readme_text, findings)

    for what, pattern in (("west init -l", r"\bwest\s+init\s+-l\b"), ("west update", r"\bwest\s+update\b"),
                          ("west build", r"\bwest\s+build\b")):
        if not re.search(pattern, code_text):
            findings.append((CI, None, "S002", "the workflow has no %s" % what))

    check_triggers(code, findings)
    check_run_text(raw, code, findings)
    check_uses(code, findings)
    check_permissions(code, findings)
    check_jobs(code, findings)
    check_matrix(code, raw, budget_keys, findings)

    dev_image, dev_sdk = load_devcontainer(dev_text, findings)

    ci_image = None
    ci_image_line = None
    for i, line in enumerate(code):
        match = IMAGE_RE.match(line)
        if match:
            ci_image = unquote(match.group(1))
            ci_image_line = i + 1
            break
    if ci_image is None:
        findings.append((CI, None, "S003", "the workflow has no container image"))
    if dev_image is None:
        findings.append((DEVCONTAINER, None, "S003", "devcontainer.json has no image to compare"))
    if ci_image is not None and dev_image is not None and ci_image != dev_image:
        findings.append((CI, ci_image_line, "S003", "the container image differs from the image of devcontainer.json"))

    versions = []
    if readme_sdk is not None:
        versions.append(("README block", readme_sdk, README, None))
    ci_sdk_dir = None
    for i, line in enumerate(code):
        match = SDK_ENV_RE.match(line)
        if match:
            ci_sdk_dir = (unquote(match.group(1)), i + 1)
            break
    if ci_sdk_dir is None:
        findings.append((CI, None, "S004", "the workflow sets no %s" % SDK_ENV))
    else:
        version = sdk_version_of(ci_sdk_dir[0])
        if version is None:
            findings.append((CI, ci_sdk_dir[1], "S004", "%s does not end in zephyr-sdk-<version>" % SDK_ENV))
        else:
            versions.append(("workflow folder", version, CI, ci_sdk_dir[1]))
    if dev_sdk is not None:
        version = sdk_version_of(dev_sdk)
        if version is None:
            findings.append((DEVCONTAINER, None, "S004", "%s does not end in zephyr-sdk-<version>" % SDK_ENV))
        else:
            versions.append(("dev container folder", version, DEVCONTAINER, None))
    if len(set(v[1] for v in versions)) > 1:
        detail = ", ".join("%s %s" % (v[0], v[1]) for v in versions)
        findings.append((versions[0][2], versions[0][3], "S004", "the SDK versions differ: %s" % detail))
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser(description="Setup check for obl-firmware.")
    ap.add_argument("--root", help="repository folder (default: two folders above this script)")
    ap.add_argument("--list-rules", action="store_true", help="print the rule ids and exit")
    args = ap.parse_args(argv)
    if args.list_rules:
        for rid, text in RULES:
            print("%s %s" % (rid, text))
        return 0
    if sys.version_info < (3, 11):
        print("S000 Python 3.11 or newer is needed")
        return 2
    root = Path(args.root) if args.root else Path(__file__).resolve().parents[2]
    try:
        findings = run(root)
    except Abort as exc:
        print("S000 %s" % exc)
        return 2
    except (RecursionError, MemoryError):
        print("S000 internal limit reached while reading a file")
        return 2
    findings = sorted(set(findings), key=lambda f: (f[0], f[1] or 0, f[2], f[3]))
    for path, line, rule, message in findings:
        where = path if line is None else "%s:%d" % (path, line)
        print("%s %s: %s" % (rule, where, message))
    if findings:
        print("setup: %d finding(s)" % len(findings))
        return 1
    print("setup: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
