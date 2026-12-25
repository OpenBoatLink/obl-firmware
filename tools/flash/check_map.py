#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Flash map check: docs/flash-maps.md, a build and budgets.toml must agree.

Usage:
    python -B tools/flash/check_map.py --build-dir DIR --board QUALIFIER
                                       [--app NAME] [--doc FILE] [--budgets FILE]

DIR is the folder of a build with sysbuild. The check reads the generated
devicetree of the application and, if it was built, of MCUboot. It compares
  - every partition and every kept RAM area with the table of the board's map
    in the document (the map for MCUboot when MCUboot is in the build);
  - the devicetree of the application with that of MCUboot;
  - flash_max of the role set base with slot 0 less the reserve of the map, and
    flash_max of the set mcuboot, if there is one, with the boot partition.
It also refuses partitions that overlap.

Output: one line "M0xx <board>: <message>" per finding, then
        "flash map: ok (<board>)" or "flash map: <k> finding(s)".
Exit codes: 0 no difference, 1 differences, 2 the check cannot run (one line
"M000 <reason>"), so it can never pass by comparing nothing.

Python standard library only (Python 3.11 or newer for tomllib).
"""

import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MAP_RE = re.compile(r"<!--\s*map\s+(.*?)-->")
ATTR_RE = re.compile(r'(\w+)="([^"]*)"')
ROW_RE = re.compile(r"^\|\s*`(\w+)`\s*\|\s*(\w+)\s*\|\s*(0x[0-9A-Fa-f]+)\s*\|\s*(0x[0-9A-Fa-f]+)\s*\|")
TOKEN_RE = re.compile(r'"(?:\\.|[^"\\])*"|[{};]|[^"{};]+')


class CannotRun(Exception):
    pass


def read(path):
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise CannotRun("%s cannot be read (%s)" % (Path(path).name, type(exc).__name__))


# ------------------------------------------------------------------ document

def load_maps(text):
    """Every marked table: {boards, mcuboot, reserve, rows: name -> (flash, offset, size)}."""
    maps = []
    current = None
    for number, line in enumerate(text.splitlines(), 1):
        marker = MAP_RE.search(line)
        if marker:
            attrs = dict(ATTR_RE.findall(marker.group(1)))
            if set(attrs) != {"boards", "mcuboot", "reserve"} or attrs["mcuboot"] not in ("yes", "no", "any") \
                    or not attrs["reserve"].isdigit():
                raise CannotRun("the map marker in line %d of the document is not valid" % number)
            current = {"boards": attrs["boards"].split(), "mcuboot": attrs["mcuboot"],
                       "reserve": int(attrs["reserve"]), "rows": {}}
            maps.append(current)
        elif line.startswith("#"):
            current = None
        elif current is not None and line.startswith("|"):
            row = ROW_RE.match(line)
            if row:
                name = row.group(1)
                if name in current["rows"]:
                    raise CannotRun("line %d of the document names %s twice" % (number, name))
                current["rows"][name] = (row.group(2), int(row.group(3), 16), int(row.group(4), 16))
            elif "`" in line:
                raise CannotRun("line %d of the document is not a valid table row" % number)
    return maps


def pick_map(maps, board, with_mcuboot):
    wanted = ("any", "yes" if with_mcuboot else "no")
    found = [m for m in maps if board in m["boards"] and m["mcuboot"] in wanted]
    if len(found) != 1:
        raise CannotRun("the document has %d maps for %s %s MCUboot, not one"
                        % (len(found), board, "with" if with_mcuboot else "without"))
    if not found[0]["rows"]:
        raise CannotRun("the map of %s has no rows" % board)
    return found[0]


# ---------------------------------------------------------------- devicetree

class Node:
    def __init__(self, head, parent):
        parts = [p.strip() for p in head.split(":")]
        self.name = parts[-1]
        self.labels = parts[:-1]
        self.parent = parent
        self.props = {}
        self.children = []


def parse_dts(text):
    """The nodes of a generated zephyr.dts, in order."""
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = text.replace("/dts-v1/;", " ")
    nodes = []
    current = None
    statement = ""
    for token in TOKEN_RE.findall(text):
        if token == "{":
            node = Node(statement.strip(), current)
            if current is not None:
                current.children.append(node)
            nodes.append(node)
            current = node
            statement = ""
        elif token == "}":
            if current is None:
                raise CannotRun("the devicetree has a closing bracket too many")
            current = current.parent
            statement = ""
        elif token == ";":
            if current is not None and statement.strip():
                name, _, value = statement.partition("=")
                current.props[name.strip()] = value.strip()
            statement = ""
        else:
            statement += token
    if current is not None or not nodes:
        raise CannotRun("the devicetree is not complete")
    return nodes


def reg_of(node):
    cells = re.findall(r"0x[0-9a-fA-F]+|\b\d+\b", node.props.get("reg", ""))
    if len(cells) != 2:
        raise CannotRun("node %s has no reg with two values" % node.name)
    return int(cells[0], 0), int(cells[1], 0)


def areas_of(nodes):
    """name -> (flash label or RAM, offset, size) for each partition and kept RAM area."""
    areas = {}
    for node in nodes:
        if node.name.startswith("partition@") and node.parent and node.parent.name == "partitions":
            flash = node.parent.parent
            device = flash.labels[0] if flash is not None and flash.labels else "?"
            offset, size = reg_of(node)
        elif '"zephyr,retention"' in node.props.get("compatible", ""):
            offset, size = reg_of(node)
            region = node.parent
            while region is not None and "zephyr,memory-region" not in region.props:
                region = region.parent
            if region is None:
                raise CannotRun("%s is in no memory region" % node.name)
            device = "RAM"
            offset += reg_of(region)[0]
        else:
            continue
        areas[node.labels[0] if node.labels else node.name] = (device, offset, size)
    if not areas:
        raise CannotRun("the devicetree has no partition")
    return areas


# ---------------------------------------------------------------- comparison

def show(area):
    return "%s 0x%06X/0x%06X" % area


def compare(have, want, have_name, want_name, rule):
    out = []
    for name in sorted(set(have) | set(want)):
        if name not in have:
            out.append((rule, "%s is in %s but not in %s" % (name, want_name, have_name)))
        elif name not in want:
            out.append((rule, "%s is in %s but not in %s" % (name, have_name, want_name)))
        elif have[name] != want[name]:
            out.append((rule, "%s is %s in %s and %s in %s"
                        % (name, show(have[name]), have_name, show(want[name]), want_name)))
    return out


def overlaps(areas):
    out = []
    ordered = sorted((device, offset, size, name) for name, (device, offset, size) in areas.items())
    for first, second in zip(ordered, ordered[1:]):
        if first[0] == second[0] and first[1] + first[2] > second[1]:
            out.append(("M003", "%s and %s overlap" % (first[3], second[3])))
    return out


def check_budgets(sets, rows, reserve):
    out = []

    def limit(role_set, want, what):
        have = sets[role_set].get("flash_max")
        if have != want:
            out.append(("M004", "flash_max of %s is %s in budgets.toml, but %s gives %d" % (role_set, have, what, want)))

    if "base" not in sets:
        raise CannotRun("budgets.toml has no set base for this board")
    if "slot0_partition" not in rows or "boot_partition" not in rows:
        raise CannotRun("the map has no slot0_partition or no boot_partition")
    limit("base", rows["slot0_partition"][2] - reserve, "slot 0 less the reserve")
    if "mcuboot" in sets:
        limit("mcuboot", rows["boot_partition"][2], "the boot partition")
    return out


def run(build_dir, board, app="app", doc=None, budgets=None):
    try:
        import tomllib
    except ImportError:
        raise CannotRun("Python 3.11 or newer is needed")
    build = Path(build_dir)
    app_areas = areas_of(parse_dts(read(build / app / "zephyr" / "zephyr.dts")))
    boot_dts = build / "mcuboot" / "zephyr" / "zephyr.dts"
    with_mcuboot = boot_dts.is_file()
    chosen = pick_map(load_maps(read(doc or REPO / "docs" / "flash-maps.md")), board, with_mcuboot)
    try:
        table = tomllib.loads(read(budgets or REPO / "tools" / "footprint" / "budgets.toml"))
    except tomllib.TOMLDecodeError:
        raise CannotRun("budgets.toml is not valid TOML")
    sets = table.get("board", {}).get(board)
    if not sets:
        raise CannotRun("budgets.toml has no entry for %s" % board)

    findings = compare(app_areas, chosen["rows"], "the application", "the document", "M001")
    if with_mcuboot:
        boot_areas = areas_of(parse_dts(read(boot_dts)))
        findings += compare(boot_areas, app_areas, "MCUboot", "the application", "M002")
    findings += overlaps(app_areas)
    # The factory's own bootloader partition says nothing about ours.
    rows = chosen["rows"]
    if chosen["mcuboot"] == "no":
        sets = {k: v for k, v in sets.items() if k != "mcuboot"}
    return findings + check_budgets(sets, rows, chosen["reserve"])


def main(argv=None):
    ap = argparse.ArgumentParser(description="Flash map check for obl-firmware.")
    ap.add_argument("--build-dir", required=True, help="folder of a build with sysbuild")
    ap.add_argument("--board", required=True, help="board target as written in budgets.toml")
    ap.add_argument("--app", default="app", help="name of the application image (default: app)")
    ap.add_argument("--doc", help="document with the maps (default: docs/flash-maps.md)")
    ap.add_argument("--budgets", help="budgets file (default: tools/footprint/budgets.toml)")
    args = ap.parse_args(argv)
    try:
        findings = run(args.build_dir, args.board, args.app, args.doc, args.budgets)
    except CannotRun as exc:
        print("M000 %s" % exc)
        return 2
    for rule, message in findings:
        print("%s %s: %s" % (rule, args.board, message))
    if findings:
        print("flash map: %d finding(s)" % len(findings))
        return 1
    print("flash map: ok (%s)" % args.board)
    return 0


if __name__ == "__main__":
    sys.exit(main())
