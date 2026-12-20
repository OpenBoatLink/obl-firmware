#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Layout check for obl-firmware, driven by tools/lint/layout.toml.

Usage:
    python -B tools/lint/layout.py [--root DIR] [--list-rules]

The check reads tools/lint/layout.toml as its only source of data and looks at
the folders below --root. It never writes a file and prints only paths
relative to --root, written with forward slashes.

Output line: <RULE> <path>[:<line>]: <message>
Last line:   layout: ok (<n> folders, <m> files)   or   layout: <k> finding(s)

Exit codes: 0 no finding, 1 findings, 2 the check cannot run (layout.toml
missing, unreadable, invalid or without any folder, or Python older than
3.11); exit 2 prints one line "F000 <reason>", so the check can never pass
by checking nothing.

Python standard library only (Python 3.11 or newer for tomllib).
"""

import argparse
import os
import sys
from pathlib import Path

try:
    import tomllib
except ImportError:  # Python older than 3.11
    tomllib = None

TOML_PATH = "tools/lint/layout.toml"
SCHEMA_VERSION = 1
PURPOSE_MAX = 160

# The implemented rules, in one list: --list-rules prints it and the coverage
# guard of the tests compares it with the files in tests/layout/rules. A rule
# is appended here in the same commit as its test file.
RULES = [
    ("F000", "The check cannot run: layout.toml is missing, unreadable, invalid or lists no folder (exit 2)."),
    ("F009", "Every folder that holds files is listed in layout.toml with a one-line purpose, "
             "and every listed folder exists and holds a file."),
]


class LayoutAbort(Exception):
    """The check cannot run (exit 2)."""


class Table:
    """The content of layout.toml after validation."""

    def __init__(self, skip_names, skip_prefixes, folders):
        self.skip_names = skip_names
        self.skip_prefixes = skip_prefixes
        self.folders = folders  # list of (path, purpose), in file order


# ------------------------------------------------------------------ table

def _str(table, key, where):
    value = table.get(key)
    if not isinstance(value, str):
        raise LayoutAbort(f"{TOML_PATH}: {where}{key} must be a string")
    return value


def _strlist(table, key, where):
    value = table.get(key)
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise LayoutAbort(f"{TOML_PATH}: {where}{key} must be a list of strings")
    return value


def _tables(table, key, where):
    value = table.get(key)
    if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
        raise LayoutAbort(f"{TOML_PATH}: {where}{key} must be an array of tables")
    return value


def safe_rel(path):
    """True for a repository-relative path in forward-slash form.

    Rejects absolute paths, backslashes, drive letters, empty or dot segments
    and "..". The single path "." (the repository root) is the only dot path.
    """
    if not isinstance(path, str) or not path:
        return False
    if path == ".":
        return True
    if path.startswith("/") or "\\" in path or (len(path) > 1 and path[1] == ":"):
        return False
    if any(ord(ch) < 0x20 for ch in path):
        return False
    return all(part not in ("", ".", "..") for part in path.split("/"))


def load_table(root):
    if tomllib is None:
        raise LayoutAbort("Python 3.11 or newer is required (tomllib)")
    try:
        raw = (root / TOML_PATH).read_bytes()
    except FileNotFoundError:
        raise LayoutAbort(f"{TOML_PATH} is missing")
    except OSError:
        raise LayoutAbort(f"{TOML_PATH} cannot be read")
    try:
        data = tomllib.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise LayoutAbort(f"{TOML_PATH} is invalid: {exc}")

    if data.get("schema_version") != SCHEMA_VERSION:
        raise LayoutAbort(f"{TOML_PATH}: schema_version must be {SCHEMA_VERSION}")
    scan = data.get("scan")
    if not isinstance(scan, dict):
        raise LayoutAbort(f"{TOML_PATH}: [scan] table is missing")
    skip_names = _strlist(scan, "skip_names", "[scan] ")
    skip_prefixes = _strlist(scan, "skip_prefixes", "[scan] ")

    if not data.get("folder"):
        raise LayoutAbort(f"{TOML_PATH} lists no folder")
    rows = _tables(data, "folder", "")
    folders = []
    for row in rows:
        path = _str(row, "path", "[[folder]] ")
        if not safe_rel(path):
            raise LayoutAbort(f"{TOML_PATH}: a [[folder]] path is not a safe relative path")
        purpose = row.get("purpose", "")
        if not isinstance(purpose, str):
            raise LayoutAbort(f"{TOML_PATH}: [[folder]] purpose must be a string")
        folders.append((path, purpose))
    return Table(skip_names, skip_prefixes, folders)


# ------------------------------------------------------------------ walk

def _skipped(name, scan):
    return name in scan.skip_names or any(name.startswith(p) for p in scan.skip_prefixes)


def walk_folders(root, scan):
    """Return (folders, nfiles): the directories that directly contain at least
    one regular file, as relative forward-slash paths ("." for the root), and
    the number of regular files in them. Directories named in skip_names or
    starting with a skip_prefixes entry are skipped with everything below."""

    def fail(err):
        raise LayoutAbort("a folder cannot be read")

    found = set()
    nfiles = 0
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root, topdown=True, onerror=fail):
        dirnames[:] = sorted(d for d in dirnames if not _skipped(d, scan))
        here = Path(dirpath)
        count = sum(1 for f in filenames if (here / f).is_file() and not (here / f).is_symlink())
        if count:
            rel = here.relative_to(root).as_posix()
            found.add(rel)
            nfiles += count
    return found, nfiles


# ------------------------------------------------------------------ rules

class Layout:
    def __init__(self, root, table):
        self.root = Path(root)
        self.table = table
        self.findings = []
        self.nfolders = 0
        self.nfiles = 0

    def add(self, rule, path, msg, line=0):
        self.findings.append((rule, path, line, msg))

    def run(self):
        existing, self.nfiles = walk_folders(self.root, self.table)
        self.nfolders = len(existing)
        self.check_folders(existing)

    def check_folders(self, existing):
        """F009, in both directions."""
        seen = set()
        for path, purpose in self.table.folders:
            if path in seen:
                self.add("F009", path, "listed twice")
                continue
            seen.add(path)
            if path not in existing:
                self.add("F009", path, f"listed in {TOML_PATH} but missing or holds no file")
            if (not purpose.strip() or len(purpose) > PURPOSE_MAX or "|" in purpose
                    or any(ord(ch) < 0x20 for ch in purpose)):
                self.add("F009", path, "purpose is missing or not one line")
        for path in sorted(existing - seen):
            self.add("F009", path, f"folder holds files but is not listed in {TOML_PATH}")


# ------------------------------------------------------------------ main

def main(argv=None):
    ap = argparse.ArgumentParser(description="Layout check for obl-firmware.")
    ap.add_argument("--root", help="repository root (default: two folders above this script)")
    ap.add_argument("--list-rules", action="store_true", help="print the rule ids and exit")
    args = ap.parse_args(argv)
    if args.list_rules:
        for rid, text in RULES:
            print(f"{rid} {text}")
        return 0
    root = Path(args.root) if args.root else Path(__file__).resolve().parents[2]
    try:
        table = load_table(root)
        check = Layout(root, table)
        check.run()
    except LayoutAbort as exc:
        print(f"F000 {exc}")
        return 2
    for rule, path, line, msg in sorted(check.findings):
        where = f"{path}:{line}" if line else path
        print(f"{rule} {where}: {msg}")
    if check.findings:
        print(f"layout: {len(check.findings)} finding(s)")
        return 1
    print(f"layout: ok ({check.nfolders} folders, {check.nfiles} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
