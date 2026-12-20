#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Write the folder table of docs/architecture.md from tools/lint/layout.toml.

Usage:
    python -B tools/lint/gen_architecture.py [--root DIR] [--check]

Write mode replaces the text between the two marker lines of docs/architecture.md
with a table of every [[folder]] row (path and purpose) of layout.toml; all text
outside the markers stays as it is. It prints "wrote docs/architecture.md" or
"unchanged docs/architecture.md".

--check writes nothing. When the file differs from what write mode would write
it prints "OUTDATED docs/architecture.md" and exits 1.

Exit codes: 0 up to date (or written), 1 outdated (--check only), 2 the tool
cannot run: layout.toml unreadable or invalid, docs/architecture.md missing,
or a marker missing, duplicated or out of order. Exit 2 prints one line
"gen_architecture: <reason>" on stderr.

Output is UTF-8 without BOM, LF line endings, one final newline, no timestamp
and no absolute path, so that two runs give identical bytes. The table is
sorted by folder path: the repository root first, then byte order. A write goes
through a temporary file in the same folder and os.replace, so an interrupted
run leaves the old file whole.

Python standard library only (Python 3.11 or newer for tomllib).
"""

import argparse
import os
import re
import stat
import sys
import tempfile
from pathlib import Path

try:
    import tomllib
except ImportError:  # Python older than 3.11
    tomllib = None

TOML_PATH = "tools/lint/layout.toml"
DOC_PATH = "docs/architecture.md"
MARKER_BEGIN = "<!-- BEGIN GENERATED: folders (tools/lint/gen_architecture.py) -->"
MARKER_END = "<!-- END GENERATED: folders -->"
SCHEMA_VERSION = 1
PURPOSE_MAX = 160
SEGMENT_RE = re.compile(r"^[A-Za-z0-9._-]+$")


class GenError(Exception):
    """layout.toml is unreadable or invalid, or the document or a marker is wrong (exit 2)."""


def check_path(path):
    """A folder path is "." or relative segments of letters, digits, dot, dash and underscore."""
    if path == ".":
        return
    if not isinstance(path, str) or not path:
        raise GenError("a [[folder]] path is missing or not a string")
    for seg in path.split("/"):
        if seg in ("", ".", "..") or not SEGMENT_RE.match(seg):
            raise GenError("a [[folder]] path is not a safe relative path: %r" % path)


def check_purpose(path, purpose):
    if (not isinstance(purpose, str) or not purpose.strip() or len(purpose) > PURPOSE_MAX
            or "|" in purpose or any(ord(ch) < 0x20 for ch in purpose)):
        raise GenError("the purpose of %s is missing or not one line of at most %d characters "
                       "without '|'" % (path, PURPOSE_MAX))


def load_folders(root):
    """Return the (path, purpose) rows of layout.toml, sorted for output."""
    if tomllib is None:
        raise GenError("Python 3.11 or newer is required (tomllib)")
    try:
        raw = (root / TOML_PATH).read_bytes()
    except FileNotFoundError:
        raise GenError("%s is missing" % TOML_PATH)
    except OSError:
        raise GenError("%s cannot be read" % TOML_PATH)
    try:
        data = tomllib.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise GenError("%s is invalid: %s" % (TOML_PATH, exc))
    if data.get("schema_version") != SCHEMA_VERSION:
        raise GenError("%s: schema_version must be %d" % (TOML_PATH, SCHEMA_VERSION))
    rows = data.get("folder")
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
        raise GenError("%s lists no folder" % TOML_PATH)
    folders = []
    seen = set()
    for row in rows:
        path = row.get("path")
        check_path(path)
        if path in seen:
            raise GenError("%s is listed twice" % path)
        seen.add(path)
        purpose = row.get("purpose")
        check_purpose(path, purpose)
        folders.append((path, purpose))
    folders.sort(key=lambda row: (row[0] != ".", row[0].encode("utf-8")))
    return folders


def render_table(folders):
    """The generated block: a table with a header and one row per folder."""
    lines = ["| Folder | Purpose |", "| --- | --- |"]
    for path, purpose in folders:
        lines.append("| `%s` | %s |" % (path, purpose))
    return lines


def render_document(current_text, folders):
    """Return the full text of the document with the block between the markers replaced."""
    lines = current_text.replace("\r\n", "\n").split("\n")
    begins = [i for i, ln in enumerate(lines) if ln == MARKER_BEGIN]
    ends = [i for i, ln in enumerate(lines) if ln == MARKER_END]
    if len(begins) != 1:
        raise GenError("%s must hold exactly one begin marker line, found %d" % (DOC_PATH, len(begins)))
    if len(ends) != 1:
        raise GenError("%s must hold exactly one end marker line, found %d" % (DOC_PATH, len(ends)))
    if begins[0] > ends[0]:
        raise GenError("%s: the end marker comes before the begin marker" % DOC_PATH)
    out = lines[:begins[0] + 1] + [""] + render_table(folders) + [""] + lines[ends[0]:]
    text = "\n".join(out)
    if not text.endswith("\n"):
        text += "\n"
    return text


def read_document(root):
    path = root / DOC_PATH
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        raise GenError("%s is missing" % DOC_PATH)
    except OSError:
        raise GenError("%s cannot be read" % DOC_PATH)
    try:
        return raw, raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise GenError("%s is not valid UTF-8" % DOC_PATH)


def write_atomic(target, raw):
    """Write raw bytes to target through a temporary file in the same folder and os.replace."""
    mode = stat.S_IMODE(os.stat(target).st_mode)
    fd, tmp = tempfile.mkstemp(dir=str(target.parent), prefix=".architecture-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(raw)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, target)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=None,
                    help="repository root (default: two folders above this script)")
    ap.add_argument("--check", action="store_true",
                    help="write nothing; exit 1 when the document is outdated")
    args = ap.parse_args(argv)

    root = Path(args.root) if args.root else Path(__file__).resolve().parents[2]
    try:
        folders = load_folders(root)
        current, current_text = read_document(root)
        expected = render_document(current_text, folders).encode("utf-8")
    except GenError as exc:
        print("gen_architecture: %s" % exc, file=sys.stderr)
        return 2
    except (RecursionError, MemoryError):
        print("gen_architecture: internal limit reached while reading a file", file=sys.stderr)
        return 2

    if args.check:
        if current != expected:
            note = ""
            if current.replace(b"\r\n", b"\n") == expected:
                note = " (only the line endings differ: the file has CRLF; run the generator to write LF)"
            print("OUTDATED %s%s" % (DOC_PATH, note))
            return 1
        return 0
    if current == expected:
        print("unchanged %s" % DOC_PATH)
        return 0
    try:
        write_atomic(root / DOC_PATH, expected)
    except OSError:
        print("gen_architecture: %s cannot be written" % DOC_PATH, file=sys.stderr)
        return 2
    print("wrote %s" % DOC_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
