#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Size check for obl-firmware: flash and RAM of a build against budgets.toml.

Usage:
    python -B tools/footprint/measure.py --log FILE --board QUALIFIER [--set base]
                                         [--image NAME] [--budgets FILE] [--list-rules]

QUALIFIER is the board target as written in budgets.toml, for example
wio_tracker_l1/nrf52840. --set names the role set of the build (base in
Phase 1). The default budgets file is budgets.toml next to this script.

The check reads the last "Memory region" table of a build log (Zephyr prints it
at the end of every link; rows are "NAME: used unit size unit percent%" with the
units B, KB, MB and GB in steps of 1024), adds up the regions that budgets.toml
names for flash and for RAM, and compares both sums with the limits of the
board and role set. A row that has a name and a percent sign but cannot be read
(a zero-length region prints "-nan%") does not end the table; it makes the check
exit 2 only when the budget needs that region.

Which table: a log of one image (Phase 1) is read from its last table, because
a two-pass link prints more than one and the last is the final image. A log of
a build with sysbuild holds one table per image, each after a line "Performing
build step for '<image>'" that CMake prints for the image; it may end with the
table of a bootloader. Such a log is never measured by chance: without --image
the check exits 2 and names the images, and with --image NAME it reads the last
table of that image (the application). Which image name the application has in
a real sysbuild log is to be confirmed with the first build that uses sysbuild.

Output:
    <board>/<set>: flash <used> B of <limit> B (<pct>%)[ (provisional)], ram ...
    <RULE> <board>/<set>: <message>          (one line per finding, sorted by rule)
    footprint: ok (<board>/<set>)   or   footprint: <k> finding(s)

Exit codes: 0 within the limits, 1 over a limit, 2 the check cannot run (no
table, an empty table, a log of 0 bytes, an unknown board or role set, a missing
region, a limit of 0 or below, a missing or empty reason, a budgets file that is
invalid or missing, Python older than 3.11). Exit 2 prints one line
"B000 <reason>", so the check can never pass by finding nothing.

Paths are never printed in full; a file is named by its base name.

Python standard library only (Python 3.11 or newer for tomllib).
"""

import argparse
import os
import re
import sys

try:
    import tomllib
except ImportError:  # Python older than 3.11
    tomllib = None

SCHEMA_VERSION = 1
DEFAULT_SET = "base"

RULES = [
    ("B000", "The check cannot run: no usable table in the log, an unknown board or role set, a missing region, "
             "or a budgets file that is missing or invalid (exit 2)."),
    ("B001", "The flash regions of the build add up to more than the flash limit of the board and role set."),
    ("B002", "The RAM regions of the build add up to more than the RAM limit of the board and role set."),
]

UNIT_FACTOR = {"B": 1, "KB": 1024, "MB": 1024 * 1024, "GB": 1024 * 1024 * 1024}

HEADER_RE = re.compile(r"^\s*Memory region\b")
ROW_RE = re.compile(
    r"^\s*([A-Za-z_][A-Za-z0-9_]*):\s+(\d+)\s+(B|KB|MB|GB)\s+(\d+)\s+(B|KB|MB|GB)\s+\S+%\s*$")
# A line that has the look of a row (a name, a colon, text, and a percent sign at the end) but cannot be read.
BAD_ROW_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*):\s+\S.*%\s*$")
STEP_RE = re.compile(r"Performing build step for '([^']+)'")
REGION_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

LIMIT_KEYS = ("flash_max", "ram_max")
ENTRY_KEYS = frozenset(["flash_regions", "ram_regions", "flash_max", "ram_max", "flash_max_reason",
                        "ram_max_reason", "provisional"])


class Abort(Exception):
    """The check cannot run (exit 2)."""


def read_log(path):
    """Return the log as text with LF endings. Invalid UTF-8 bytes are replaced."""
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError:
        raise Abort("log file %s cannot be read" % os.path.basename(path))
    if not data:
        raise Abort("log file %s is empty" % os.path.basename(path))
    text = data.decode("utf-8", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def last_table(text, name, image=None):
    """Return ({region: used bytes}, {names of rows that cannot be read}) of the table that counts.

    Without image: the last Memory region table of the log, and a log that holds the tables of
    several images (a sysbuild log) is refused. With image: the last table after a build step line
    of that image.
    """
    lines = text.split("\n")
    current = None
    tables = []  # (line number of the header, image whose build step came last)
    images = []
    for number, line in enumerate(lines):
        step = STEP_RE.search(line)
        if step:
            current = step.group(1)
            if current not in images:
                images.append(current)
        elif HEADER_RE.match(line):
            tables.append((number, current))
    if image is None:
        if len(images) > 1:
            raise Abort("log file %s holds the tables of several images (%s); name the application with --image"
                        % (name, ", ".join(sorted(images))))
        chosen = tables[-1:]
    else:
        if image not in images:
            raise Abort("log file %s has no build step of image %s; images found: %s"
                        % (name, image, ", ".join(sorted(images)) or "none"))
        chosen = [t for t in tables if t[1] == image][-1:]
    if not chosen:
        raise Abort("log file %s has no Memory region table" % name
                    + ("" if image is None else " for image %s" % image))
    rows = {}
    unreadable = set()
    for line in lines[chosen[0][0] + 1:]:
        match = ROW_RE.match(line)
        if not match:
            bad = BAD_ROW_RE.match(line)
            if bad is None:
                break
            unreadable.add(bad.group(1))
            continue
        region = match.group(1)
        if region in rows:
            raise Abort("log file %s: region %s appears twice in the last table" % (name, region))
        rows[region] = int(match.group(2)) * UNIT_FACTOR[match.group(3)]
    if not rows and not unreadable:
        raise Abort("log file %s: the last Memory region table has no rows" % name)
    return rows, unreadable


def validate_entry(label, entry):
    """Check one budget entry; raise Abort with the reason. Returns nothing."""
    if not isinstance(entry, dict):
        raise Abort("budget %s is not a table" % label)
    unknown = sorted(set(entry) - ENTRY_KEYS)
    if unknown:
        raise Abort("budget %s has unknown key %s" % (label, ", ".join(unknown)))
    for key in ("flash_regions", "ram_regions"):
        regions = entry.get(key)
        if not isinstance(regions, list) or not regions:
            raise Abort("budget %s: %s must be a non-empty list of region names" % (label, key))
        for region in regions:
            if not isinstance(region, str) or not REGION_NAME_RE.match(region):
                raise Abort("budget %s: %s holds an invalid region name" % (label, key))
        if len(set(regions)) != len(regions):
            raise Abort("budget %s: %s names a region twice" % (label, key))
    for key in LIMIT_KEYS:
        value = entry.get(key)
        if isinstance(value, bool) or not isinstance(value, int):
            raise Abort("budget %s: %s must be a whole number of bytes" % (label, key))
        if value <= 0:
            raise Abort("budget %s: %s must be greater than 0" % (label, key))
        reason = entry.get(key + "_reason")
        if not isinstance(reason, str) or not reason.strip():
            raise Abort("budget %s: %s_reason must be a non-empty text" % (label, key))
    provisional = entry.get("provisional", [])
    if not isinstance(provisional, list):
        raise Abort("budget %s: provisional must be a list of limit names" % label)
    for key in provisional:
        if key not in LIMIT_KEYS:
            raise Abort("budget %s: provisional names an unknown key" % label)


def load_budgets(path):
    """Return {board: {set: entry}} after checking every entry."""
    if tomllib is None:
        raise Abort("Python 3.11 or newer is required (tomllib)")
    name = os.path.basename(path)
    try:
        with open(path, "rb") as handle:
            data = tomllib.load(handle)
    except OSError:
        raise Abort("budgets file %s cannot be read" % name)
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise Abort("budgets file %s is not valid TOML: %s" % (name, exc))
    if data.get("schema_version") != SCHEMA_VERSION or isinstance(data.get("schema_version"), bool):
        raise Abort("budgets file %s: schema_version must be %d" % (name, SCHEMA_VERSION))
    boards = data.get("board")
    if not isinstance(boards, dict) or not boards:
        raise Abort("budgets file %s holds no board" % name)
    for board, sets in boards.items():
        if not isinstance(sets, dict) or not sets:
            raise Abort("budgets file %s: board %s holds no role set" % (name, board))
        for role_set, entry in sets.items():
            validate_entry("%s/%s" % (board, role_set), entry)
    return boards


def select_entry(boards, board, role_set):
    if board not in boards:
        raise Abort("no budget for board %s; known boards: %s" % (board, ", ".join(sorted(boards))))
    sets = boards[board]
    if role_set not in sets:
        raise Abort("board %s has no role set %s; known role sets: %s" % (board, role_set, ", ".join(sorted(sets))))
    return sets[role_set]


def sum_regions(table, unreadable, regions, label, entry_label):
    total = 0
    for region in regions:
        if region in unreadable:
            raise Abort("row of region %s named in the %s budget of %s cannot be read" % (region, label, entry_label))
        if region not in table:
            raise Abort("region %s named in the %s budget of %s is not in the table; the table has: %s"
                        % (region, label, entry_label, ", ".join(sorted(table))))
        total += table[region]
    return total


def percent(used, limit):
    return "%.1f" % (used * 100.0 / limit)


def run(args):
    if args.log is None or args.board is None:
        raise Abort("--log and --board are required")
    if sys.version_info < (3, 11):
        raise Abort("Python 3.11 or newer is required")
    budgets_path = args.budgets or os.path.join(os.path.dirname(os.path.abspath(__file__)), "budgets.toml")
    boards = load_budgets(budgets_path)
    entry = select_entry(boards, args.board, args.set)
    label = "%s/%s" % (args.board, args.set)
    table, unreadable = last_table(read_log(args.log), os.path.basename(args.log), args.image)
    used = {
        "flash": sum_regions(table, unreadable, entry["flash_regions"], "flash", label),
        "ram": sum_regions(table, unreadable, entry["ram_regions"], "ram", label),
    }
    limits = {"flash": entry["flash_max"], "ram": entry["ram_max"]}
    provisional = set(entry.get("provisional", []))
    parts = []
    for kind in ("flash", "ram"):
        mark = " (provisional)" if kind + "_max" in provisional else ""
        parts.append("%s %d B of %d B (%s%%)%s" % (kind, used[kind], limits[kind], percent(used[kind], limits[kind]), mark))
    print("%s: %s" % (label, ", ".join(parts)))
    findings = []
    for rule, kind in (("B001", "flash"), ("B002", "ram")):
        if used[kind] > limits[kind]:
            findings.append("%s %s: %s %d B exceeds the limit %d B by %d B"
                            % (rule, label, kind, used[kind], limits[kind], used[kind] - limits[kind]))
    for line in sorted(findings):
        print(line)
    if findings:
        print("footprint: %d finding(s)" % len(findings))
        return 1
    print("footprint: ok (%s)" % label)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Size check for obl-firmware.", formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Which table is measured: a log of one image is read from its last Memory region table (a two-pass\n"
               "link prints more than one; the last is the final image). A log of a sysbuild build holds one table\n"
               "per image, each after a line \"Performing build step for '<image>'\"; it may end with the table of\n"
               "a bootloader, so it is refused (exit 2, the images are named) until --image NAME says which image\n"
               "is the application. The image name is to be confirmed with the first build that uses sysbuild.")
    ap.add_argument("--log", help="build log that holds the Memory region table")
    ap.add_argument("--board", help="board target as written in budgets.toml, e.g. wio_tracker_l1/nrf52840")
    ap.add_argument("--set", default=DEFAULT_SET, help="role set (default: %s)" % DEFAULT_SET)
    ap.add_argument("--image", help="image whose table is measured, for a sysbuild log with one table per image "
                                    "(default: the last table of a log of one image)")
    ap.add_argument("--budgets", help="budgets file (default: budgets.toml next to this script)")
    ap.add_argument("--list-rules", action="store_true", help="print the rule ids and exit")
    args = ap.parse_args(argv)
    if args.list_rules:
        for rid, text in RULES:
            print("%s %s" % (rid, text))
        return 0
    try:
        return run(args)
    except Abort as exc:
        print("B000 %s" % exc)
        return 2
    except (RecursionError, MemoryError):
        print("B000 internal limit reached while reading a file")
        return 2


if __name__ == "__main__":
    sys.exit(main())
