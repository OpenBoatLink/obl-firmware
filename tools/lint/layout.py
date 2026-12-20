#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Layout check for obl-firmware, driven by tools/lint/layout.toml.

Usage:
    python -B tools/lint/layout.py [--root DIR] [--list-rules]

The check reads tools/lint/layout.toml as its only source of data and looks at
the folders below --root. It never writes a file and prints only paths
relative to --root, written with forward slashes.

Output line: <RULE> <path>[:<line>]: <message>
Last line:   layout: ok (<n> folders, <m> files, <k> sources)   or   layout: <k> finding(s)

Exit codes: 0 no finding, 1 findings, 2 the check cannot run (layout.toml
missing, unreadable, invalid, without any folder or any component, a source
file that is not valid UTF-8 or holds a NUL byte, or Python older than 3.11);
exit 2 prints one line "F000 <reason>", so the check can never pass by
checking nothing.

Source files (.c and .h) are read as UTF-8 text, scanned for comments, strings
and include lines, and checked against the component table of layout.toml.
The scan is textual: conditional compilation is not evaluated.

Python standard library only (Python 3.11 or newer for tomllib).
"""

import argparse
import fnmatch
import os
import posixpath
import re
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
    ("F000", "The check cannot run: layout.toml is missing, unreadable, invalid, lists no folder or no component, "
             "or a source file cannot be read (exit 2)."),
    ("F001", "Include direction follows the level table: a component includes only its own public header and "
             "those of the components it lists; every public header has one owner."),
    ("F002", "No board name in shared code (names taken from boards/, app/boards/ and a short list in layout.toml)."),
    ("F003", "No board, chip or architecture symbol in C code (CONFIG_BOARD*, CONFIG_SOC*, CONFIG_ARCH*, CONFIG_ARM*, "
             "CONFIG_XTENSA, CONFIG_RISCV, CONFIG_X86, CONFIG_CPU_CORTEX_*)."),
    ("F004", "No #if or #ifdef on a role symbol."),
    ("F005", "lib/ and third_party/ include no Zephyr and no obl-core header."),
    ("F006", "obl-core headers only in engine, ports, caps and roles (and in a component whose row allows it, with a reason)."),
    ("F007", "Roles include no driver interface and no Zephyr driver header."),
    ("F008", "A quoted include stays in its folder; private headers are not named from outside."),
    ("F009", "Every folder that holds files is listed in layout.toml with a one-line purpose, "
             "and every listed folder exists and holds a file."),
    ("F010", "Every obl, binding has a driver (DT_DRV_COMPAT) and a Kconfig symbol, and every obl driver has a binding."),
    ("F011", "Every role folder registers itself, has its Kconfig symbol and a test folder."),
    ("F012", "No heap call (malloc, calloc, realloc, free, k_malloc, k_heap_alloc, sys_heap_alloc and their relatives) in our folders."),
    ("F013", "Every CONFIG_OBLFW_* symbol that is used is defined in a Kconfig file, and every defined one is used."),
    ("F014", "A folder holds at most 20 source files (direct children of the listed source types)."),
    ("F015", "boards/ and dts/ hold no C or C++ code."),
    ("F016", "Every own source file has the SPDX tag Apache-2.0 in its first 5 lines; files below third_party keep their "
             "own tag, which must be on the allow-list; a copyleft tag fails; THIRD_PARTY.md has a row for every part."),
    ("F017", "Every board overlay and board devicetree has an obl_board node with compatible obl,board, "
             "and every obl, compatible it uses has a binding file below dts/bindings."),
]

KINDS = ("plain", "driver", "bus", "service", "glue", "role", "app")
LEVEL_MAX = 7
NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
HEADER_NAME_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.+-]*\.h$")
IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
COMPONENT_KEYS = frozenset(["name", "path", "level", "kind", "public_header", "may_include",
                            "allow_obl_core", "obl_core_reason", "share_with"])
SOURCE_EXTS = (".c", ".h")
# The tables and keys that layout.toml may hold; anything else is a typo and makes the check exit 2.
TOP_KEYS = frozenset(["schema_version", "scan", "folder", "component", "rules", "boards", "limits",
                      "licences", "bindings", "roles", "kconfig"])
SCAN_KEYS = frozenset(["skip_names", "skip_prefixes"])
FOLDER_KEYS = frozenset(["path", "purpose"])

# Keys of [rules] with the values that apply when the table does not set them.
RULE_DEFAULTS = {
    "obl_core_prefixes": ["obl/"],
    "zephyr_prefixes": ["zephyr/", "hal/", "nrf", "esp_", "soc/", "soc.h", "autoconf.h", "cmsis_", "driver/"],
    "zephyr_driver_prefixes": ["zephyr/drivers/"],
    "public_dir": "include/oblfw",
    "public_prefix": "oblfw/",
    "heap_names": ["malloc", "calloc", "realloc", "reallocarray", "free", "aligned_alloc", "posix_memalign",
                   "memalign", "strdup", "strndup", "k_malloc", "k_calloc", "k_realloc", "k_free",
                   "k_aligned_alloc", "k_heap_alloc", "k_heap_aligned_alloc", "k_heap_realloc", "k_heap_free",
                   "sys_heap_alloc", "sys_heap_aligned_alloc", "sys_heap_realloc", "sys_heap_free"],
    "role_symbol_prefixes": ["CONFIG_OBLFW_ROLE_"],
    "board_symbol_prefixes": ["CONFIG_BOARD_", "CONFIG_SOC_", "CONFIG_ARCH_", "CONFIG_ARMV", "CONFIG_CPU_CORTEX_"],
    "board_symbol_names": ["CONFIG_BOARD", "CONFIG_SOC", "CONFIG_ARCH", "CONFIG_ARM", "CONFIG_ARM64", "CONFIG_XTENSA",
                           "CONFIG_RISCV", "CONFIG_X86"],
    "non_component_roots": ["tests", "tools", "boards", "dts", "docs"],
}
# Keys of [boards]; the paths and the node names are read by F002 and F017.
BOARD_DEFAULTS = {
    "extra_names": [],
    "soc_tokens": [],
    "overlay_dirs": ["app/boards"],
    "dts_roots": ["boards"],
    "node_label": "obl_board",
    "binding_root": "dts/bindings",
    "compatible_prefix": "obl,",
    "board_compatible": "obl,board",
}
# Keys of [limits]: F014 counts the source extensions, F015 refuses the C extensions below the roots.
LIMIT_DEFAULTS = {
    "max_source_files": 20,
    "source_extensions": [".c", ".h", ".py", ".cmake", ".dts", ".dtsi", ".overlay"],
    "c_extensions": [".c", ".h", ".cc", ".cpp", ".hpp", ".S"],
    "no_c_roots": ["boards", "dts"],
}

# Keys of [licences] (F016). allow and deny are written, with their reasons, in layout.toml.
LICENCE_DEFAULTS = {
    "own": "Apache-2.0",
    "allow": ["Apache-2.0", "MIT", "BSD-2-Clause", "BSD-3-Clause", "ISC"],
    "deny": ["GPL-*", "AGPL-*", "LGPL-*", "MPL-*", "EUPL-*", "SSPL-*", "CC-BY-SA-*", "OSL-*", "CDDL-*", "EPL-*"],
    "tag_lines": 5,
    "tagged_extensions": [".c", ".h", ".py", ".cmake", ".dts", ".dtsi", ".overlay", ".yaml", ".yml", ".toml", ".conf"],
    "tagged_names": ["CMakeLists.txt", "vendor-prefixes.txt"],
    "tagged_globs": ["Kconfig*", "*_defconfig"],
    "exempt_names": ["LICENSE", "VERSION", ".gitignore", ".gitattributes"],
    "exempt_extensions": [".md", ".json"],
    "third_party_dir": "third_party",
    "third_party_list": "THIRD_PARTY.md",
}
# Keys of [bindings], [roles] and [kconfig] (F010, F011, F013).
BINDING_DEFAULTS = {"no_driver": ["obl,board"]}
ROLE_DEFAULTS = {
    "register_macro": "OBLFW_ROLE_REGISTER",
    "kconfig_prefix": "OBLFW_ROLE_",
    "test_dir": "tests/unit/roles",
}
KCONFIG_DEFAULTS = {"prefix": "OBLFW_"}
WEST_YML = "west.yml"

MIN_BOARD_NAME = 4

# The headers of the C standard library: an angle include of one of these names is never
# a private header of a component, even when a component folder holds a file of that name.
C_LIBRARY_HEADERS = frozenset(
    "assert.h complex.h ctype.h errno.h fenv.h float.h inttypes.h iso646.h limits.h locale.h math.h "
    "setjmp.h signal.h stdalign.h stdarg.h stdatomic.h stdbit.h stdbool.h stdckdint.h stddef.h stdint.h "
    "stdio.h stdlib.h stdnoreturn.h string.h tgmath.h threads.h time.h uchar.h wchar.h wctype.h".split())


class LayoutAbort(Exception):
    """The check cannot run (exit 2)."""


class Component:
    """One [[component]] row of layout.toml after validation."""

    __slots__ = ("name", "path", "level", "kind", "public_header", "may_include", "allow_obl_core",
                 "obl_core_reason", "share_with")


class Table:
    """The content of layout.toml after validation."""

    def __init__(self, skip_names, skip_prefixes, folders, components, rules, boards, limits, licences, extra):
        self.skip_names = skip_names
        self.skip_prefixes = skip_prefixes
        self.folders = folders  # list of (path, purpose), in file order
        self.components = components  # list of Component, in file order
        self.rules = rules  # [rules] with the defaults filled in
        self.boards = boards  # [boards] with the defaults filled in
        self.limits = limits  # [limits] with the defaults filled in
        self.licences = licences  # [licences] with the defaults filled in
        self.binding_cfg = extra["bindings"]  # [bindings], [roles] and [kconfig], defaults filled in
        self.role_cfg = extra["roles"]
        self.kconfig_cfg = extra["kconfig"]
        self.by_name = {c.name: c for c in components}
        self.by_header = {c.public_header: c for c in components if c.public_header}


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

    extra_keys = sorted(set(data) - TOP_KEYS)
    if extra_keys:
        raise LayoutAbort(f"{TOML_PATH}: unknown table or key {extra_keys[0]}")
    if data.get("schema_version") != SCHEMA_VERSION:
        raise LayoutAbort(f"{TOML_PATH}: schema_version must be {SCHEMA_VERSION}")
    scan = data.get("scan")
    if not isinstance(scan, dict):
        raise LayoutAbort(f"{TOML_PATH}: [scan] table is missing")
    unknown = sorted(set(scan) - SCAN_KEYS)
    if unknown:
        raise LayoutAbort(f"{TOML_PATH}: [scan] has the unknown key {unknown[0]}")
    skip_names = _strlist(scan, "skip_names", "[scan] ")
    skip_prefixes = _strlist(scan, "skip_prefixes", "[scan] ")

    if not data.get("folder"):
        raise LayoutAbort(f"{TOML_PATH} lists no folder")
    rows = _tables(data, "folder", "")
    folders = []
    for row in rows:
        unknown = sorted(set(row) - FOLDER_KEYS)
        if unknown:
            raise LayoutAbort(f"{TOML_PATH}: [[folder]] has the unknown key {unknown[0]}")
        path = _str(row, "path", "[[folder]] ")
        if not safe_rel(path):
            raise LayoutAbort(f"{TOML_PATH}: a [[folder]] path is not a safe relative path")
        purpose = row.get("purpose", "")
        if not isinstance(purpose, str):
            raise LayoutAbort(f"{TOML_PATH}: [[folder]] purpose must be a string")
        folders.append((path, purpose))

    rules = _settings(data, "rules", RULE_DEFAULTS)
    for key in ("public_dir", "public_prefix"):
        if not rules[key]:
            raise LayoutAbort(f"{TOML_PATH}: [rules] {key} must not be empty")
    if not safe_rel(rules["public_dir"]) or rules["public_dir"] == ".":
        raise LayoutAbort(f"{TOML_PATH}: [rules] public_dir is not a safe relative path")
    if not rules["public_prefix"].endswith("/"):
        raise LayoutAbort(f"{TOML_PATH}: [rules] public_prefix must end with a slash")
    for key in ("obl_core_prefixes", "zephyr_prefixes", "zephyr_driver_prefixes", "role_symbol_prefixes",
                "board_symbol_prefixes"):
        if not rules[key] or not all(rules[key]):
            raise LayoutAbort(f"{TOML_PATH}: [rules] {key} must list non-empty strings")
    if not rules["board_symbol_names"] or not all(IDENT_RE.match(n) for n in rules["board_symbol_names"]):
        raise LayoutAbort(f"{TOML_PATH}: [rules] board_symbol_names must list identifiers")
    if not rules["heap_names"] or not all(IDENT_RE.match(n) for n in rules["heap_names"]):
        raise LayoutAbort(f"{TOML_PATH}: [rules] heap_names must list identifiers")
    if not all(safe_rel(p) and p != "." for p in rules["non_component_roots"]):
        raise LayoutAbort(f"{TOML_PATH}: [rules] non_component_roots holds a path that is not a safe relative path")
    boards = _settings(data, "boards", BOARD_DEFAULTS)
    for key in ("overlay_dirs", "dts_roots"):
        if not all(safe_rel(p) and p != "." for p in boards[key]):
            raise LayoutAbort(f"{TOML_PATH}: [boards] {key} holds a path that is not a safe relative path")

    if not IDENT_RE.match(boards["node_label"]):
        raise LayoutAbort(f"{TOML_PATH}: [boards] node_label must be a devicetree label")
    if not safe_rel(boards["binding_root"]) or boards["binding_root"] == ".":
        raise LayoutAbort(f"{TOML_PATH}: [boards] binding_root is not a safe relative path")
    for key in ("compatible_prefix", "board_compatible"):
        if not boards[key].strip():
            raise LayoutAbort(f"{TOML_PATH}: [boards] {key} must not be empty")
    limits = _settings(data, "limits", LIMIT_DEFAULTS)
    if limits["max_source_files"] < 1:
        raise LayoutAbort(f"{TOML_PATH}: [limits] max_source_files must be a whole number of at least 1")
    for key in ("source_extensions", "c_extensions"):
        if not limits[key] or not all(len(e) > 1 and e.startswith(".") and "/" not in e for e in limits[key]):
            raise LayoutAbort(f"{TOML_PATH}: [limits] {key} must list extensions that start with a dot")
    if not all(safe_rel(p) and p != "." for p in limits["no_c_roots"]):
        raise LayoutAbort(f"{TOML_PATH}: [limits] no_c_roots holds a path that is not a safe relative path")

    licences = _settings(data, "licences", LICENCE_DEFAULTS)
    if licences["tag_lines"] < 1:
        raise LayoutAbort(f"{TOML_PATH}: [licences] tag_lines must be a whole number of at least 1")
    for key in ("own", "third_party_dir", "third_party_list"):
        if not licences[key].strip():
            raise LayoutAbort(f"{TOML_PATH}: [licences] {key} must not be empty")
    for key in ("allow", "deny"):
        if not licences[key] or not all(licences[key]):
            raise LayoutAbort(f"{TOML_PATH}: [licences] {key} must list non-empty strings")
    for key in ("third_party_dir", "third_party_list"):
        if not safe_rel(licences[key]) or licences[key] == ".":
            raise LayoutAbort(f"{TOML_PATH}: [licences] {key} is not a safe relative path")
    for key in ("tagged_extensions", "exempt_extensions"):
        if not all(len(e) > 1 and e.startswith(".") and "/" not in e for e in licences[key]):
            raise LayoutAbort(f"{TOML_PATH}: [licences] {key} must list extensions that start with a dot")

    extra = {"bindings": _settings(data, "bindings", BINDING_DEFAULTS),
             "roles": _settings(data, "roles", ROLE_DEFAULTS),
             "kconfig": _settings(data, "kconfig", KCONFIG_DEFAULTS)}
    if not IDENT_RE.match(extra["roles"]["register_macro"]):
        raise LayoutAbort(f"{TOML_PATH}: [roles] register_macro must be an identifier")
    for key in ("kconfig_prefix",):
        if not re.match(r"^[A-Z][A-Z0-9_]*$", extra["roles"][key]):
            raise LayoutAbort(f"{TOML_PATH}: [roles] {key} must be upper-case letters, digits and underscore")
    if not safe_rel(extra["roles"]["test_dir"]) or extra["roles"]["test_dir"] == ".":
        raise LayoutAbort(f"{TOML_PATH}: [roles] test_dir is not a safe relative path")
    if not re.match(r"^[A-Z][A-Z0-9_]*$", extra["kconfig"]["prefix"]):
        raise LayoutAbort(f"{TOML_PATH}: [kconfig] prefix must be upper-case letters, digits and underscore")
    if not all(extra["bindings"]["no_driver"]):
        raise LayoutAbort(f"{TOML_PATH}: [bindings] no_driver must list non-empty strings")

    components = _load_components(data)
    return Table(skip_names, skip_prefixes, folders, components, rules, boards, limits, licences, extra)


def _settings(data, key, defaults):
    """The table [key] of layout.toml: every key of defaults, from the file when it sets it."""
    raw = data.get(key, {})
    if not isinstance(raw, dict):
        raise LayoutAbort(f"{TOML_PATH}: [{key}] must be a table")
    unknown = sorted(set(raw) - set(defaults))
    if unknown:  # a typo must not fall back to the default list without a word
        raise LayoutAbort(f"{TOML_PATH}: [{key}] has the unknown key {unknown[0]}")
    out = {}
    for name, default in defaults.items():
        value = raw.get(name, default)
        if isinstance(default, int):
            if isinstance(value, bool) or not isinstance(value, int):
                raise LayoutAbort(f"{TOML_PATH}: [{key}] {name} must be a whole number")
        elif isinstance(default, str):
            if not isinstance(value, str):
                raise LayoutAbort(f"{TOML_PATH}: [{key}] {name} must be a string")
        elif not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise LayoutAbort(f"{TOML_PATH}: [{key}] {name} must be a list of strings")
        out[name] = value
    return out


def _load_components(data):
    """The [[component]] rows, validated; any violation makes the check exit 2."""
    if not data.get("component"):
        raise LayoutAbort(f"{TOML_PATH} lists no component")
    rows = _tables(data, "component", "")
    components = []
    for index, row in enumerate(rows, 1):
        where = f"[[component]] #{index}"
        unknown = sorted(set(row) - COMPONENT_KEYS)
        if unknown:
            raise LayoutAbort(f"{TOML_PATH}: {where} has the unknown key {unknown[0]}")
        c = Component()
        c.name = _str(row, "name", where + " ")
        if not NAME_RE.match(c.name):
            raise LayoutAbort(f"{TOML_PATH}: {where} name must be lower-case letters, digits and underscore")
        where = f"component {c.name}"
        c.path = _str(row, "path", where + " ")
        if not safe_rel(c.path) or c.path == ".":
            raise LayoutAbort(f"{TOML_PATH}: {where} path is not a safe relative path below the root")
        c.level = row.get("level")
        if isinstance(c.level, bool) or not isinstance(c.level, int) or not 0 <= c.level <= LEVEL_MAX:
            raise LayoutAbort(f"{TOML_PATH}: {where} level must be a whole number from 0 to {LEVEL_MAX}")
        c.kind = _str(row, "kind", where + " ")
        if c.kind not in KINDS:
            raise LayoutAbort(f"{TOML_PATH}: {where} kind must be one of {', '.join(KINDS)}")
        c.public_header = row.get("public_header", "")
        if not isinstance(c.public_header, str) or (c.public_header and not HEADER_NAME_RE.match(c.public_header)):
            raise LayoutAbort(f"{TOML_PATH}: {where} public_header must be empty or a header file name")
        c.may_include = _optlist(row, "may_include", where)
        c.share_with = _optlist(row, "share_with", where)
        c.allow_obl_core = row.get("allow_obl_core", False)
        if not isinstance(c.allow_obl_core, bool):
            raise LayoutAbort(f"{TOML_PATH}: {where} allow_obl_core must be true or false")
        c.obl_core_reason = row.get("obl_core_reason", "")
        if not isinstance(c.obl_core_reason, str):
            raise LayoutAbort(f"{TOML_PATH}: {where} obl_core_reason must be a string")
        if c.allow_obl_core and c.kind not in ("glue", "role") and not c.obl_core_reason.strip():
            raise LayoutAbort(f"{TOML_PATH}: {where} allows obl-core headers without a written obl_core_reason")
        components.append(c)

    by_name = {}
    by_path = {}
    by_header = {}
    for c in components:
        if c.name in by_name:
            raise LayoutAbort(f"{TOML_PATH}: component name {c.name} is used twice")
        if c.path in by_path:
            raise LayoutAbort(f"{TOML_PATH}: components {by_path[c.path]} and {c.name} have the same path")
        by_name[c.name] = c
        by_path[c.path] = c.name
        if c.public_header:
            if c.public_header in by_header:
                raise LayoutAbort(f"{TOML_PATH}: public header {c.public_header} is claimed by components "
                                  f"{by_header[c.public_header]} and {c.name}")
            by_header[c.public_header] = c.name
    for c in components:
        if c.may_include == ["*"]:
            continue
        if "*" in c.may_include:
            raise LayoutAbort(f"{TOML_PATH}: component {c.name} mixes \"*\" with names in may_include")
        for name in c.may_include:
            other = by_name.get(name)
            if other is None:
                raise LayoutAbort(f"{TOML_PATH}: component {c.name} may_include names unknown component {name}")
            if other.level > c.level:
                raise LayoutAbort(f"{TOML_PATH}: component {c.name} (level {c.level}) may_include {name} "
                                  f"of a higher level ({other.level})")
    for c in components:
        for name in c.share_with:
            if name not in by_name:
                raise LayoutAbort(f"{TOML_PATH}: component {c.name} share_with names unknown component {name}")
    return components


def _optlist(row, key, where):
    value = row.get(key, [])
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise LayoutAbort(f"{TOML_PATH}: {where} {key} must be a list of strings")
    return value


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


def walk_tree(root, scan):
    """Return a list of (folder, names): every directory below root that directly contains at least one
    regular file (symbolic links are not followed or counted), as a relative forward-slash path ("." for
    the root) with the sorted names of its files. The skip lists apply as in walk_folders. The list is
    sorted by folder."""

    def fail(err):
        raise LayoutAbort("a folder cannot be read")

    found = []
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root, topdown=True, onerror=fail):
        dirnames[:] = sorted(d for d in dirnames if not _skipped(d, scan))
        here = Path(dirpath)
        names = sorted(f for f in filenames if (here / f).is_file() and not (here / f).is_symlink())
        if names:
            found.append((here.relative_to(root).as_posix(), names))
    found.sort(key=lambda item: item[0])
    return found


def _ext(name):
    return os.path.splitext(name)[1].lower()


def _join(folder, name):
    return name if folder == "." else f"{folder}/{name}"


def board_files(root, table):
    """The board files, sorted: every .overlay file below a folder of [boards] overlay_dirs and every
    .dts file below a folder of [boards] dts_roots."""
    found = set()
    for folder, names in walk_tree(root, table):
        for name in names:
            rel = _join(folder, name)
            ext = _ext(name)
            if ext == ".overlay" and any(_inside(rel, d) for d in table.boards["overlay_dirs"]):
                found.add(rel)
            elif ext == ".dts" and any(_inside(rel, d) for d in table.boards["dts_roots"]):
                found.add(rel)
    return sorted(found)


# ------------------------------------------------------------------ Kconfig text

def strip_hash_comment(line):
    """The line without a trailing hash comment; a hash inside double quotes is kept."""
    quoted = False
    for index, ch in enumerate(line):
        if ch == '"':
            quoted = not quoted
        elif ch == "#" and not quoted:
            return line[:index]
    return line


def kconfig_lines(text):
    """The meaningful lines of a Kconfig file as (line number, stripped text): comments, blank lines and
    the text of help blocks are dropped. A help block is the lines indented deeper than the "help" line."""
    out = []
    help_indent = None
    for number, raw in enumerate(text.split("\n"), 1):
        expanded = raw.expandtabs(8)
        body = strip_hash_comment(expanded).strip()
        indent = len(expanded) - len(expanded.lstrip(" "))
        if help_indent is not None:
            if not expanded.strip() or indent > help_indent:
                continue
            help_indent = None
        if not body:
            continue
        if body in ("help", "---help---"):
            help_indent = indent
            continue
        out.append((number, body))
    return out


_KCONFIG_DEF_RE = re.compile(r"^(?:menuconfig|config)[ \t]+([A-Za-z0-9_]+)[ \t]*$")
_KCONFIG_NAMING = ("depends", "select", "imply", "if", "default", "range", "visible", "def_bool", "def_tristate")


def kconfig_definitions(text):
    """List of (line, symbol name) of the config and menuconfig lines of a Kconfig text."""
    found = []
    for number, body in kconfig_lines(text):
        m = _KCONFIG_DEF_RE.match(body)
        if m:
            found.append((number, m.group(1)))
    return found


# ------------------------------------------------------------------ licences

_LICENCE_TOKEN_RE = re.compile(r"[ \t]*(?:(?P<paren>[()])|(?P<word>[A-Za-z0-9.+-]+))")
_OPERATORS = ("AND", "OR", "WITH")
LICENCE_MAX_DEPTH = 50  # brackets inside brackets; a deeper expression is a syntax error, not a crash


def parse_licence(text):
    """Parse an SPDX licence expression into a tree, or return None when it has a syntax error.

    A leaf is ("id", name); the nodes are ("and", [children]) and ("or", [children]). The exception
    after WITH is dropped, so "Apache-2.0 WITH LLVM-exception" is the leaf Apache-2.0. WITH binds
    tightest, then AND, then OR; operators are upper case; brackets group.
    """
    tokens = []
    pos = 0
    text = text.strip()
    while pos < len(text):
        m = _LICENCE_TOKEN_RE.match(text, pos)
        if m is None:
            return None
        tokens.append(m.group("paren") or m.group("word"))
        pos = m.end()
        while pos < len(text) and text[pos] in " \t":
            pos += 1
    if not tokens:
        return None
    state = {"i": 0, "depth": 0}

    def peek():
        return tokens[state["i"]] if state["i"] < len(tokens) else None

    def take():
        token = peek()
        state["i"] += 1
        return token

    def is_name(token):
        return token is not None and token not in _OPERATORS and token not in "()"

    def factor():
        token = take()
        if token == "(":
            state["depth"] += 1
            if state["depth"] > LICENCE_MAX_DEPTH:
                return None
            node = expression()
            state["depth"] -= 1
            if node is None or take() != ")":
                return None
            return node
        if not is_name(token):
            return None
        if peek() == "WITH":
            take()
            if not is_name(take()):
                return None
        return ("id", token)

    def chain(operator, operand, label):
        first = operand()
        if first is None:
            return None
        parts = [first]
        while peek() == operator:
            take()
            nxt = operand()
            if nxt is None:
                return None
            parts.append(nxt)
        return parts[0] if len(parts) == 1 else (label, parts)

    def term():
        return chain("AND", factor, "and")

    def expression():
        return chain("OR", term, "or")

    tree = expression()
    if tree is None or state["i"] != len(tokens):
        return None
    return tree


def evaluate_licence(tree, accepted):
    """Return (ok, failing identifier or None). OR is true when any alternative is, AND when all are."""
    kind = tree[0]
    if kind == "id":
        return (True, None) if accepted(tree[1]) else (False, tree[1])
    results = [evaluate_licence(child, accepted) for child in tree[1]]
    if kind == "and":
        for ok, failing in results:
            if not ok:
                return False, failing
        return True, None
    if any(ok for ok, _failing in results):
        return True, None
    return False, results[0][1]


_YAML_COMMENT_RE = re.compile(r"(^|[ \t])#.*$")
_WEST_NAME = r"(['\"]?)([A-Za-z0-9_.-]+)\1"


def parse_west_names(text):
    """The project names and the name-allowlist entries of a west manifest, read by line shape.

    Shapes: a line "projects:", a project as "- name: <name>", and below a project the line
    "name-allowlist:" followed by one "- <name>" line per entry. A manifest in another shape raises
    LayoutAbort, so a part can never be skipped silently.
    """
    projects = []
    allow = []
    in_projects = False
    projects_indent = 0
    in_allow = False
    allow_indent = 0
    for raw in text.split("\n"):
        line = _YAML_COMMENT_RE.sub("", raw).rstrip()
        body = line.strip()
        if not body:
            continue
        indent = len(line) - len(line.lstrip(" "))
        if in_allow:
            item = re.match(r"-[ \t]+" + _WEST_NAME + r"$", body)
            if indent > allow_indent and item:
                allow.append(item.group(2))
                continue
            in_allow = False
        if body == "projects:":
            in_projects = True
            projects_indent = indent
            continue
        if in_projects and indent <= projects_indent:
            in_projects = False
        if not in_projects:
            continue
        name = re.match(r"-[ \t]+name:[ \t]*" + _WEST_NAME + r"$", body)
        if name:
            projects.append(name.group(2))
        elif body == "name-allowlist:":
            in_allow = True
            allow_indent = indent
        elif body.startswith("name-allowlist:") or body.startswith("-"):
            # a list item that no shape above took (flush with its key, not a name, a list of another
            # key) is never dropped: dropping it would let a part go without its THIRD_PARTY.md row
            raise LayoutAbort(f"{WEST_YML} is not in the line shapes that the check reads")
    if not projects:
        raise LayoutAbort(f"{WEST_YML} is not in the line shapes that the check reads (no project name found)")
    return projects, allow


def required_parts(root, table):
    """The part names that THIRD_PARTY.md must list, sorted: the west projects, the name-allowlist
    entries and every folder directly below third_party_dir."""
    names = set()
    path = Path(root) / WEST_YML
    if path.is_file():
        projects, allow = parse_west_names(read_source(path, WEST_YML))
        names.update(projects)
        names.update(allow)
    third = Path(root) / table.licences["third_party_dir"]
    if third.is_dir():
        try:
            entries = sorted(e.name for e in os.scandir(third) if e.is_dir() and not e.is_symlink())
        except OSError:
            raise LayoutAbort("a folder cannot be read")
        names.update(n for n in entries if not _skipped(n, table))
    return sorted(names)


# ------------------------------------------------------------------ sources

def read_source(path, rel):
    """Return the text of a source file: strict UTF-8, one leading byte order mark removed,
    CRLF and lone CR turned into LF. A file that cannot be read, holds a NUL byte or is not
    valid UTF-8 makes the check exit 2, so unreadable code is never counted as clean."""
    try:
        raw = Path(path).read_bytes()
    except OSError:
        raise LayoutAbort(f"{rel}: cannot be read")
    if b"\x00" in raw:
        raise LayoutAbort(f"{rel}: holds a NUL byte")
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise LayoutAbort(f"{rel}: is not valid UTF-8")
    return text.replace("\r\n", "\n").replace("\r", "\n")


CODE, LINE, BLOCK, STR, CHR = range(5)
_SPLICE_RE = re.compile(r"\\[ \t]*\n")
_DIRECTIVE_NAME_RE = re.compile(r"(include_next|include|import)(?![A-Za-z0-9_])")


class Scan:
    """The result of scan_text.

    lines    the lines of the text as read (no line ending)
    code     comments, string and character literals blanked, newlines kept
    strs     comments blanked, string contents kept
    line_at  for every character of code and strs, the line of the original text it came from
    includes list of (line, form, operand); form is "angle", "quote" or "other" (a computed operand)

    code and strs have the same length. Backslash-newline pairs are removed first, so a
    token split over two lines is one token, and line_at still names the original line. A
    block comment is one space, also when it spans lines.
    """

    __slots__ = ("lines", "code", "strs", "line_at", "includes")


def _splice(text):
    """Remove every backslash-newline pair; return (text, line number of each character)."""
    chars = []
    lines = []
    line = 1
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == "\\":
            m = _SPLICE_RE.match(text, i)
            if m:
                i = m.end()
                line += 1
                continue
        chars.append(c)
        lines.append(line)
        if c == "\n":
            line += 1
        i += 1
    return "".join(chars), lines


def _skip_blank(t, j):
    """Skip spaces, tabs and complete block comments from index j."""
    n = len(t)
    while j < n:
        if t[j] in " \t\f\v":
            j += 1
        elif t.startswith("/*", j):
            k = t.find("*/", j + 2)
            if k < 0:
                return n
            j = k + 2
        else:
            break
    return j


def _read_include(t, i):
    """For a directive start at index i return (form, operand, start, end) when it is an include
    directive, else None. start and end bound the raw operand text including its delimiters;
    for a computed operand they are equal."""
    n = len(t)
    if t[i] == "#":
        j = i + 1
    elif t.startswith("%:", i):
        j = i + 2
    else:
        j = i + 3  # the trigraph for the number sign
    j = _skip_blank(t, j)
    m = _DIRECTIVE_NAME_RE.match(t, j)
    if not m:
        return None
    j = _skip_blank(t, m.end())
    if j < n and t[j] in "<\"":
        close = ">" if t[j] == "<" else '"'
        k = t.find(close, j + 1)
        nl = t.find("\n", j + 1)
        if k >= 0 and (nl < 0 or k < nl):
            return ("angle" if t[j] == "<" else "quote", t[j + 1:k], j, k + 1)
    end = t.find("\n", j)
    end = n if end < 0 else end
    rest = t[j:end]
    for mark in ("//", "/*"):
        cut = rest.find(mark)
        if cut >= 0:
            rest = rest[:cut]
    return ("other", rest.strip(), j, j)


def scan_text(text):
    """Scan the text of a source file (line endings already LF) into a Scan."""
    t, line_at = _splice(text)
    n = len(t)
    code = []
    strs = []
    includes = []
    state = CODE
    bol = True  # only blanks and comments since the start of the line
    pending = None  # (start, end, form): an include operand that is read raw
    i = 0
    while i < n:
        if pending is not None and i == pending[0]:
            _start, end, form = pending
            raw = t[i:end]
            blank = raw[0] + " " * (len(raw) - 2) + raw[-1]
            code.append(blank)
            strs.append(raw)
            i = end
            pending = None
            continue
        c = t[i]
        nxt = t[i + 1] if i + 1 < n else ""
        if state == CODE:
            if c == "/" and nxt == "/":
                state = LINE
                code.append("  ")
                strs.append("  ")
                i += 2
            elif c == "/" and nxt == "*":
                state = BLOCK
                code.append("  ")
                strs.append("  ")
                i += 2
            elif c == '"' or c == "'":
                state = STR if c == '"' else CHR
                bol = False
                code.append(c)
                strs.append(c)
                i += 1
            elif c == "\n":
                bol = True
                code.append(c)
                strs.append(c)
                i += 1
            elif c in " \t\f\v":
                code.append(c)
                strs.append(c)
                i += 1
            else:
                if bol and (c == "#" or t.startswith("%:", i) or t.startswith("??=", i)):
                    found = _read_include(t, i)
                    if found is not None:
                        form, operand, start, end = found
                        includes.append((line_at[i], form, operand))
                        if form != "other":
                            pending = (start, end, form)
                bol = False
                code.append(c)
                strs.append(c)
                i += 1
        elif state == LINE:
            if c == "\n":
                state = CODE
                bol = True
                code.append(c)
                strs.append(c)
            else:
                code.append(" ")
                strs.append(" ")
            i += 1
        elif state == BLOCK:
            if c == "*" and nxt == "/":
                state = CODE
                code.append("  ")
                strs.append("  ")
                i += 2
            else:
                code.append(" ")
                strs.append(" ")
                i += 1
        else:  # STR or CHR
            quote = '"' if state == STR else "'"
            if c == "\\" and nxt and nxt != "\n":
                code.append("  ")
                strs.append(c + nxt)
                i += 2
            elif c == quote:
                state = CODE
                code.append(c)
                strs.append(c)
                i += 1
            elif c == "\n":  # an unterminated literal ends at the line break
                state = CODE
                bol = True
                code.append(c)
                strs.append(c)
                i += 1
            else:
                code.append(" ")
                strs.append(c)
                i += 1
    scan = Scan()
    scan.lines = text.split("\n")
    scan.code = "".join(code)
    scan.strs = "".join(strs)
    scan.line_at = line_at
    scan.includes = includes
    return scan


def _inside(path, folder):
    return path == folder or path.startswith(folder + "/")


def owner_of(table, rel):
    """The component that owns the file rel: for a header directly in public_dir the component
    whose public_header is the file name, else the one with the longest path that holds the file.
    None when no component owns it."""
    public_dir = table.rules["public_dir"]
    if posixpath.dirname(rel) == public_dir:
        return table.by_header.get(posixpath.basename(rel))
    best = None
    for c in table.components:
        if _inside(rel, c.path) and (best is None or len(c.path) > len(best.path)):
            best = c
    return best


def iter_sources(root, table):
    """Yield (rel, component) for every .c and .h file that is to be scanned, sorted by path.
    component is None for a file that no component owns and that does not lie below one of
    non_component_roots (the caller reports it)."""
    found = []
    roots = table.rules["non_component_roots"]
    for dirpath, dirnames, filenames in os.walk(Path(root), topdown=True):
        dirnames[:] = sorted(d for d in dirnames if not _skipped(d, table))
        here = Path(dirpath)
        for name in sorted(filenames):
            if not name.endswith(SOURCE_EXTS):
                continue
            full = here / name
            if not full.is_file() or full.is_symlink():
                continue
            rel = full.relative_to(root).as_posix()
            comp = owner_of(table, rel)
            if comp is None and any(_inside(rel, r) for r in roots):
                continue
            found.append((rel, comp))
    found.sort(key=lambda item: item[0])
    return found


# ------------------------------------------------------------------ rules

def _starts(operand, prefixes):
    return any(operand.startswith(p) for p in prefixes)


class Layout:
    def __init__(self, root, table):
        self.root = Path(root)
        self.table = table
        self.rules = table.rules
        self.findings = []
        self.nfolders = 0
        self.nfiles = 0
        self.nsources = 0
        self._listing = {}

    def add(self, rule, path, msg, line=0):
        self.findings.append((rule, path, line, msg))

    def run(self):
        existing, self.nfiles = walk_folders(self.root, self.table)
        self.nfolders = len(existing)
        self.check_folders(existing)
        self.check_components()
        sources = iter_sources(self.root, self.table)
        self.nsources = len(sources)
        self.sources = sources
        self.tree = walk_tree(self.root, self.table)
        self.compile_patterns()
        public_dir = self.rules["public_dir"]
        # headers inside a component folder: the candidates for "private header named from outside"
        self.private_headers = [(rel, comp) for rel, comp in sources
                                if comp is not None and rel.endswith(".h") and posixpath.dirname(rel) != public_dir]
        for rel, comp in sources:
            text = read_source(self.root / rel, rel)
            scan = scan_text(text)
            self.check_file(rel, comp, scan)
        self.rule_F010()
        self.rule_F011()
        self.rule_F013()
        self.rule_F014()
        self.rule_F015()
        self.rule_F016()
        self.rule_F017()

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

    def check_components(self):
        """F009: a component whose folder does not exist."""
        for c in self.table.components:
            if not (self.root / c.path).is_dir():
                self.add("F009", c.path, f"folder of component {c.name} does not exist")

    # ---- one source file

    def check_file(self, rel, comp, scan):
        if comp is None:
            if posixpath.dirname(rel) == self.rules["public_dir"]:
                self.add("F001", rel, "public header is not claimed by any component")
            else:
                self.add("F001", rel, f"source file belongs to no component of {TOML_PATH}")
        for line, form, _operand in scan.includes:
            if form == "other":
                self.add("F001", rel, "include target is not a literal path", line)
        self.rule_F001(rel, comp, scan)
        self.rule_F002(rel, scan)
        self.rule_F003(rel, scan)
        self.rule_F004(rel, scan)
        self.rule_F005(rel, comp, scan)
        self.rule_F006(rel, comp, scan)
        self.rule_F007(rel, comp, scan)
        self.rule_F008(rel, comp, scan)
        self.rule_F012(rel, scan)

    def public_target(self, operand):
        """For an angle include operand below the public prefix: (True, component or None);
        (False, None) for any other operand."""
        prefix = self.rules["public_prefix"]
        if not operand.startswith(prefix):
            return False, None
        return True, self.table.by_header.get(operand[len(prefix):])

    def rule_F001(self, rel, comp, scan):
        if comp is None:
            return
        for line, form, operand in scan.includes:
            if form != "angle":
                continue
            public, target = self.public_target(operand)
            if not public:
                continue
            if target is None:
                self.add("F001", rel, f"public header {operand} is not claimed by any component", line)
            elif target is comp or "*" in comp.may_include or target.name in comp.may_include:
                continue
            elif comp.kind == "role" and target.kind == "driver":
                continue  # F007 reports a role that includes a driver interface
            else:
                self.add("F001", rel, f"{comp.name} must not include {target.name} ({operand})", line)

    def rule_F006(self, rel, comp, scan):
        if comp is None or comp.kind == "plain" or comp.allow_obl_core:
            return  # plain C is F005's: it forbids obl-core headers without any allowance
        for line, form, operand in scan.includes:
            if form == "angle" and _starts(operand, self.rules["obl_core_prefixes"]):
                self.add("F006", rel, f"{operand} is an obl-core header; component {comp.name} may not include it", line)

    def rule_F007(self, rel, comp, scan):
        if comp is None or comp.kind != "role":
            return
        for line, form, operand in scan.includes:
            if form != "angle":
                continue
            _public, target = self.public_target(operand)
            if _starts(operand, self.rules["zephyr_driver_prefixes"]) or (target is not None and target.kind == "driver"):
                self.add("F007", rel, f"role includes driver interface {operand}", line)

    def rule_F005(self, rel, comp, scan):
        if comp is None or comp.kind != "plain":
            return
        prefixes = self.rules["zephyr_prefixes"] + self.rules["obl_core_prefixes"]
        for line, form, operand in scan.includes:
            if form == "angle" and _starts(operand, prefixes):
                self.add("F005", rel, f"plain C code includes {operand}", line)

    # ---- text rules: F002, F003, F004 and F012 look at every scanned file

    def compile_patterns(self):
        rules = self.rules
        symbol = r"(?<![A-Za-z0-9_])(?:%s)[A-Za-z0-9_]+"
        # a board, chip or architecture symbol: one of the prefixes with a rest, or one of the exact names
        board_names = "|".join(re.escape(n) for n in sorted(rules["board_symbol_names"], key=lambda n: (-len(n), n)))
        self.board_symbol_re = re.compile(
            (symbol % "|".join(re.escape(p) for p in rules["board_symbol_prefixes"]))
            + r"|(?<![A-Za-z0-9_])(?:%s)(?![A-Za-z0-9_])" % board_names)
        self.role_symbol_re = re.compile(symbol % "|".join(re.escape(p) for p in rules["role_symbol_prefixes"]))
        heap = "|".join(re.escape(n) for n in sorted(rules["heap_names"], key=lambda n: (-len(n), n)))
        self.heap_call_re = re.compile(r"(?<![A-Za-z0-9_])(?:__builtin_)?(?P<name>%s)[ \t\n]*\(" % heap)
        self.heap_paren_re = re.compile(r"\([ \t\n]*(?:__builtin_)?(?P<name>%s)[ \t\n]*\)[ \t\n]*\(" % heap)
        self.heap_alias_re = re.compile(
            r"^[ \t]*(?:#|%%:)[ \t]*define[ \t]+[A-Za-z0-9_]+[ \t]+\(*[ \t]*(?:__builtin_)?(?P<name>%s)[ \t]*\)*[ \t]*$" % heap,
            re.M)
        self.directive_re = re.compile(r"[ \t]*(?:#|%:|\?\?=)[ \t]*(?:ifdef|ifndef|if|elifdef|elifndef|elif)(?![A-Za-z0-9_])(?P<rest>.*)")
        names = self.board_names()
        self.board_re = None
        if names:
            alt = "|".join(re.escape(n) for n in sorted(names, key=lambda n: (-len(n), n)))
            self.board_re = re.compile(r"(?<![A-Za-z0-9])(?:%s)(?![A-Za-z0-9])" % alt, re.I)

    def board_names(self):
        """The set of board names for F002, lower case. A name shorter than four characters
        would match half of the code, so it makes the check exit 2."""
        boards = self.table.boards
        found = {}
        for name in boards["extra_names"]:
            found.setdefault(name.lower(), f"{TOML_PATH} [boards] extra_names")
        for droot in boards["dts_roots"]:
            for vendor in self._subfolders(droot):
                for board in self._subfolders(f"{droot}/{vendor}"):
                    found.setdefault(board.lower(), f"{droot}/{vendor}/{board}")
        tokens = {t.lower() for t in boards["soc_tokens"]}
        for odir in boards["overlay_dirs"]:
            base = self.root / odir
            try:
                entries = sorted(e.name for e in os.scandir(base) if e.is_file())
            except OSError:
                entries = []
            for entry in entries:
                parts = Path(entry).stem.lower().split("_")
                while parts and parts[-1] in tokens:
                    parts.pop()
                if parts:
                    found.setdefault("_".join(parts), f"{odir}/{entry}")
        for name, where in found.items():
            if len(name) < MIN_BOARD_NAME:
                raise LayoutAbort(f"board name '{name}' from {where} has fewer than four characters")
        return set(found)

    def _subfolders(self, rel):
        try:
            return sorted(e.name for e in os.scandir(self.root / rel) if e.is_dir() and not e.name.startswith("."))
        except OSError:
            return []

    def rule_F002(self, rel, scan):
        if self.board_re is None:
            return
        for m in self.board_re.finditer(scan.strs):
            self.add("F002", rel, f"board name {m.group(0).lower()} in shared code", scan.line_at[m.start()])

    def rule_F003(self, rel, scan):
        for m in self.board_symbol_re.finditer(scan.code):
            self.add("F003", rel, f"{m.group(0)} in C code", scan.line_at[m.start()])

    def rule_F004(self, rel, scan):
        offset = 0
        for text in scan.code.split("\n"):
            m = self.directive_re.match(text)
            if m:
                start = offset + len(text) - len(text.lstrip(" \t\f\v"))
                for sym in self.role_symbol_re.finditer(m.group("rest")):
                    self.add("F004", rel, f"preprocessor condition on role symbol {sym.group(0)}", scan.line_at[start])
            offset += len(text) + 1

    def rule_F012(self, rel, scan):
        code = scan.code
        for m in self.heap_call_re.finditer(code):
            j = m.start() - 1
            while j >= 0 and code[j] in " \t\n":
                j -= 1
            if j >= 0 and (code[j] == "." or (code[j] == ">" and j > 0 and code[j - 1] == "-")):
                continue  # a member call: obj.free(x) or p->free(x)
            self.add("F012", rel, f"heap call {m.group('name')}", scan.line_at[m.start()])
        for rx in (self.heap_paren_re, self.heap_alias_re):
            for m in rx.finditer(code):
                self.add("F012", rel, f"heap call {m.group('name')}", scan.line_at[m.start('name')])

    # ---- F010, F011, F013

    DT_DRV_COMPAT_RE = re.compile(r"^[ \t]*#[ \t]*define[ \t]+DT_DRV_COMPAT[ \t]+([A-Za-z0-9_]+)", re.M)

    def files_below(self, folder, test=lambda name: True):
        """Relative paths of the files below folder (any depth) whose name passes test, sorted."""
        return sorted(_join(f, n) for f, names in self.tree if _inside(f, folder) for n in names if test(n))

    @staticmethod
    def underscore_form(compatible):
        return re.sub(r"[^A-Za-z0-9]", "_", compatible).lower()

    def rule_F010(self):
        prefix = self.table.boards["compatible_prefix"]
        root = self.table.boards["binding_root"]
        no_driver = set(self.table.binding_cfg["no_driver"])
        bindings = []  # (path, compatible)
        for folder, names in self.tree:
            if _inside(folder, root):
                bindings += [(_join(folder, n), n[:-len(".yaml")]) for n in names
                             if n.startswith(prefix) and n.endswith(".yaml")]
        drivers = []  # (path, line, compatible as written, component)
        for rel, comp in self.sources:
            if comp is None or comp.kind != "driver":
                continue
            scan = scan_text(read_source(self.root / rel, rel))
            for m in self.DT_DRV_COMPAT_RE.finditer(scan.code):
                drivers.append((rel, scan.line_at[m.start()], m.group(1), comp))
        for path, compat in sorted(bindings):
            if compat in no_driver:
                continue
            form = self.underscore_form(compat)
            owners = [d for d in drivers if d[2].lower() == form]
            if not owners:
                self.add("F010", path, f"binding {compat} has no driver (no DT_DRV_COMPAT) in any driver component")
                continue
            folders = {d[3].path for d in owners}
            if not any(self.names_symbol(text, compat) for f in sorted(folders) for text in self.kconfig_texts(f)):
                self.add("F010", path, f"binding {compat} has no Kconfig symbol in the driver folder")
        known = {self.underscore_form(compat) for _path, compat in bindings}
        own_prefix = self.underscore_form(prefix)
        for rel, line, value, _comp in drivers:
            low = value.lower()
            if low.startswith(own_prefix) and low not in known:
                self.add("F010", rel, f"driver compatible {value} has no binding", line)

    @staticmethod
    def names_symbol(text, compat):
        """True when the Kconfig text defines a config symbol and names the compatible as a whole token
        (obl,sx is not found in obl,sxl)."""
        token = re.compile(r"(?<![A-Za-z0-9,_-])%s(?![A-Za-z0-9,_-])" % re.escape(compat))
        symbol = re.compile(r"^[ \t]*(?:menu)?config[ \t]+[A-Za-z0-9_]+", re.M)
        return bool(token.search(text)) and bool(symbol.search(text))

    def kconfig_texts(self, folder):
        """The meaningful Kconfig text (no comments, no help) of each Kconfig file below folder."""
        for rel in self.files_below(folder, lambda n: n.startswith("Kconfig")):
            yield "\n".join(body for _n, body in kconfig_lines(read_source(self.root / rel, rel)))

    def rule_F011(self):
        cfg = self.table.role_cfg
        macro_re = re.compile(r"(?<![A-Za-z0-9_])%s[ \t\n]*\(" % re.escape(cfg["register_macro"]))
        for comp in self.table.components:
            if comp.kind != "role":
                continue
            name = posixpath.basename(comp.path)
            symbol = cfg["kconfig_prefix"] + name.upper()
            registers = any(macro_re.search(scan_text(read_source(self.root / rel, rel)).code)
                            for rel in self.files_below(comp.path, lambda n: n.endswith(".c")))
            if not registers:
                self.add("F011", comp.path, f"role does not register itself (no {cfg['register_macro']})")
            defined = any(sym == symbol
                          for rel in self.files_below(comp.path, lambda n: n.startswith("Kconfig"))
                          for _line, sym in kconfig_definitions(read_source(self.root / rel, rel)))
            if not defined:
                self.add("F011", comp.path, f"no Kconfig symbol CONFIG_{symbol}")
            tests = f"{cfg['test_dir']}/{name}"
            if not self.files_below(tests):
                self.add("F011", comp.path, f"no test folder {tests}")

    def rule_F013(self):
        prefix = self.table.kconfig_cfg["prefix"]
        use_re = re.compile(r"(?<![A-Za-z0-9_])CONFIG_(%s[A-Za-z0-9_]*)" % re.escape(prefix))
        bare_re = re.compile(r"(?<![A-Za-z0-9_$])(%s[A-Za-z0-9_]*)" % re.escape(prefix))
        defined = {}  # name -> (path, line) of the first definition
        used = {}  # name -> list of (path, line)
        code_exts = {".c", ".h", ".overlay"}
        text_exts = {".cmake", ".conf"}
        for folder, names in self.tree:
            for name in names:
                rel = _join(folder, name)
                ext = _ext(name)
                if name.startswith("Kconfig"):
                    text = read_source(self.root / rel, rel)
                    for number, sym in kconfig_definitions(text):
                        if sym.startswith(prefix):
                            defined.setdefault(sym, (rel, number))
                    for number, body in kconfig_lines(text):
                        if body.split(None, 1)[0] in _KCONFIG_NAMING:
                            plain = re.sub(r'"(?:[^"\\]|\\.)*"', '""', body)
                            for m in bare_re.finditer(plain):
                                if not m.group(1).endswith("_"):
                                    used.setdefault(m.group(1), []).append((rel, number))
                    continue
                if ext in code_exts:
                    view = scan_text(read_source(self.root / rel, rel))
                    text, line_at = view.code, view.line_at
                elif ext in text_exts or name == "CMakeLists.txt" or name.endswith("_defconfig"):
                    raw = read_source(self.root / rel, rel)
                    text = "\n".join(strip_hash_comment(line) for line in raw.split("\n"))
                    line_at = None
                else:
                    continue
                for m in use_re.finditer(text):
                    if m.group(1).endswith("_"):
                        continue  # the front part of a name that a macro completes (token pasting)
                    number = line_at[m.start()] if line_at is not None else text.count("\n", 0, m.start()) + 1
                    used.setdefault(m.group(1), []).append((rel, number))
        for sym, places in used.items():
            if sym not in defined:
                for path, number in places:
                    self.add("F013", path, f"CONFIG_{sym} is used but not defined", number)
        for sym, (path, number) in defined.items():
            if sym not in used:
                self.add("F013", path, f"symbol {sym} is defined but never used", number)

    # ---- F014, F015

    def rule_F014(self):
        limits = self.table.limits
        exts = {e.lower() for e in limits["source_extensions"]}
        most = limits["max_source_files"]
        for folder, names in self.tree:
            count = sum(1 for name in names if _ext(name) in exts)
            if count > most:
                self.add("F014", folder, f"{count} source files, at most {most} allowed")

    def rule_F015(self):
        exts = {e.lower() for e in self.table.limits["c_extensions"]}
        roots = self.table.limits["no_c_roots"]
        for folder, names in self.tree:
            if not any(_inside(folder, r) for r in roots):
                continue
            for name in names:
                if _ext(name) in exts:
                    self.add("F015", _join(folder, name), "C code below boards or dts")

    # ---- F016

    SPDX_RE = re.compile(r"SPDX-License-Identifier:[ \t]*(?P<expr>.*)$")

    def tagged(self, name):
        lic = self.table.licences
        if name in lic["exempt_names"] or _ext(name) in {e.lower() for e in lic["exempt_extensions"]}:
            return False
        return (_ext(name) in {e.lower() for e in lic["tagged_extensions"]} or name in lic["tagged_names"]
                or any(fnmatch.fnmatchcase(name, g) for g in lic["tagged_globs"]))

    def read_tag(self, rel):
        """(line, expression) of the first SPDX tag in the first tag_lines lines of the file, or None."""
        text = read_source(self.root / rel, rel)
        for number, line in enumerate(text.split("\n")[:self.table.licences["tag_lines"]], 1):
            m = self.SPDX_RE.search(line)
            if m:
                expr = m.group("expr").strip()
                if expr.endswith("*/"):
                    expr = expr[:-2]
                return number, " ".join(expr.split())
        return None

    def rule_F016(self):
        lic = self.table.licences
        own = lic["own"]
        third = lic["third_party_dir"]
        lines = lic["tag_lines"]
        deny = [d.lower() for d in lic["deny"]]
        allow = set(lic["allow"])
        for folder, names in self.tree:
            for name in names:
                if not self.tagged(name):
                    continue
                rel = _join(folder, name)
                tag = self.read_tag(rel)
                if _inside(rel, third):
                    if tag is None:
                        self.add("F016", rel, f"third-party file has no SPDX-License-Identifier in the first {lines} lines")
                    else:
                        self.check_third_party_tag(rel, tag, allow, deny)
                elif tag is None:
                    self.add("F016", rel, f"no SPDX-License-Identifier in the first {lines} lines")
                elif tag[1] != own:
                    self.add("F016", rel, f"own file carries {tag[1] or 'no expression'}, expected {own}", tag[0])
        self.check_third_party_list(deny)

    @staticmethod
    def is_copyleft(name, deny):
        return any(fnmatch.fnmatchcase(name.lower(), pattern) for pattern in deny)

    def check_third_party_tag(self, rel, tag, allow, deny):
        line, expr = tag
        tree = parse_licence(expr)
        if tree is None:
            self.add("F016", rel, f"licence {expr or 'nothing'} cannot be parsed", line)
            return
        ok, failing = evaluate_licence(tree, lambda ident: ident in allow)
        if ok:
            return
        if self.is_copyleft(failing, deny):
            self.add("F016", rel, f"licence {expr}: {failing} is a copyleft licence, refused", line)
        else:
            self.add("F016", rel, f"licence {expr}: {failing} is not on the allow-list", line)

    ROW_RE = re.compile(r"^\|[ \t]*`([^`|]+)`[ \t]*\|")

    def check_third_party_list(self, deny):
        listing = self.table.licences["third_party_list"]
        required = required_parts(self.root, self.table)
        path = self.root / listing
        if not path.is_file():
            if required:
                self.add("F016", listing, f"file is missing but {len(required)} parts need a row")
            return
        have = set()
        for number, text in enumerate(read_source(path, listing).split("\n"), 1):
            m = self.ROW_RE.match(text)
            if not m:
                continue
            name = m.group(1)
            have.add(name)
            cells = text.strip().strip("|").split("|")
            expr = cells[2].strip() if len(cells) > 2 else ""
            if not expr:
                self.add("F016", listing, f"row {name} has no licence", number)
                continue
            tree = parse_licence(expr)
            if tree is None:
                self.add("F016", listing, f"row {name} licence {expr} cannot be parsed", number)
            elif not evaluate_licence(tree, lambda ident: not self.is_copyleft(ident, deny))[0]:
                self.add("F016", listing, f"row {name} licence {expr} is copyleft, refused", number)
        for name in required:
            if name not in have:
                self.add("F016", listing, f"no row for {name}")

    # ---- F017

    def rule_F017(self):
        boards = self.table.boards
        label = re.escape(boards["node_label"])
        # Only the label form "obl_board: name {" counts: DT_NODELABEL(obl_board) finds labels, and a
        # node that is merely named obl_board would give every role symbol the value n.
        node_re = re.compile(r"(?<![A-Za-z0-9_,.+@&#?-])%s[ \t\n]*:" % label)
        compat_re = re.compile(r"(?<![A-Za-z0-9_,.+#?-])compatible[ \t\n]*=[ \t\n]*(?P<value>[^;]*);")
        string_re = re.compile(r'"((?:[^"\\\n]|\\.)*)"')
        want = boards["board_compatible"]
        prefix = boards["compatible_prefix"]
        bindings = self.binding_files()
        for rel in board_files(self.root, self.table):
            scan = scan_text(read_source(self.root / rel, rel))
            code, strs = scan.code, scan.strs
            nodes = 0
            for m in node_re.finditer(code):
                brace = self._open_brace(code, m.end())
                if brace < 0:
                    continue
                nodes += 1
                close = self._close_brace(code, brace)
                if not self._node_has_compatible(code, strs, brace + 1, close, compat_re, string_re, want):
                    self.add("F017", rel, f"{boards['node_label']} node does not use compatible {want}",
                             scan.line_at[m.start()])
            if nodes == 0:
                self.add("F017", rel, f"board file has no {boards['node_label']} node")
            for m in compat_re.finditer(strs):
                for sm in string_re.finditer(m.group("value")):
                    name = sm.group(1)
                    if name.startswith(prefix) and not self.has_binding(bindings, name):
                        self.add("F017", rel, f"compatible {name} has no binding below {boards['binding_root']}",
                                 scan.line_at[m.start()])

    @staticmethod
    def _open_brace(code, start):
        """Index of the opening brace of a node whose label ends at start, or -1 when a semicolon comes first."""
        for index in range(start, len(code)):
            if code[index] == "{":
                return index
            if code[index] == ";":
                return -1
        return -1

    @staticmethod
    def _close_brace(code, brace):
        """Index of the brace that closes the one at index brace (len(code) when it is never closed)."""
        depth = 0
        for index in range(brace, len(code)):
            if code[index] == "{":
                depth += 1
            elif code[index] == "}":
                depth -= 1
                if depth == 0:
                    return index
        return len(code)

    @staticmethod
    def _node_has_compatible(code, strs, start, end, compat_re, string_re, want):
        """True when a compatible property of the node itself (not of a child node) lists want."""
        for m in compat_re.finditer(strs, start, end):
            body = code[start:m.start()]
            if body.count("{") - body.count("}") != 0:
                continue
            if want in (sm.group(1) for sm in string_re.finditer(m.group("value"))):
                return True
        return False

    def binding_files(self):
        """Map of a file name (without .yaml) to the texts of the binding files of that name below binding_root."""
        found = {}
        root = self.table.boards["binding_root"]
        for folder, names in self.tree:
            if not _inside(folder, root):
                continue
            for name in names:
                if name.endswith(".yaml"):
                    rel = _join(folder, name)
                    found.setdefault(name[:-len(".yaml")], []).append(read_source(self.root / rel, rel))
        return found

    @staticmethod
    def has_binding(bindings, name):
        line = re.compile(r"^[ \t]*compatible[ \t]*:[ \t]*([\"']?)%s\1[ \t]*(?:#.*)?$" % re.escape(name), re.M)
        return any(line.search(text) for text in bindings.get(name, []))

    # ---- F008

    def exists_exact(self, rel):
        """True when rel (a normalised path below the root) is a file whose every name matches in
        letter case, so the answer is the same on every file system."""
        if rel.startswith("../") or rel == ".." or rel.startswith("/"):
            return False
        folder = ""
        parts = rel.split("/")
        for index, part in enumerate(parts):
            names = self._listing.get(folder)
            if names is None:
                try:
                    names = {entry.name: entry.is_dir() for entry in os.scandir(self.root / folder if folder else self.root)}
                except OSError:
                    names = {}
                self._listing[folder] = names
            if part not in names:
                return False
            last = index == len(parts) - 1
            if last:
                return not names[part]
            if not names[part]:
                return False
            folder = f"{folder}/{part}" if folder else part
        return False

    def reachable(self, comp, target):
        """True when the file target lies in the folder of comp or of a component in its share_with."""
        if _inside(target, comp.path):
            return True
        return any(_inside(target, self.table.by_name[name].path) for name in comp.share_with)

    def rule_F008(self, rel, comp, scan):
        if comp is None:
            return
        in_public = posixpath.dirname(rel) == self.rules["public_dir"]
        for line, form, operand in scan.includes:
            if form == "quote":
                message = self.quoted_problem(rel, comp, operand, in_public)
                if message:
                    self.add("F008", rel, f'quoted include "{operand}" {message}', line)
            elif form == "angle":
                owner = self.private_owner(comp, operand)
                if owner is not None:
                    self.add("F008", rel, f"private header {operand} of component {owner.name} named from outside", line)

    def quoted_problem(self, rel, comp, operand, in_public):
        """The end of the F008 message for a quoted include, or "" when it is allowed."""
        leaves = f"leaves the folder of component {comp.name}"
        if in_public:
            return leaves  # a public header names other headers with angle brackets
        if not operand or "\\" in operand or operand.startswith("/") or (len(operand) > 1 and operand[1] == ":"):
            return "does not resolve"
        file_dir = posixpath.dirname(rel)
        candidates = [posixpath.normpath(posixpath.join(file_dir, operand)),
                      posixpath.normpath(posixpath.join(comp.path, operand))]
        for target in candidates:
            if self.exists_exact(target):
                return "" if self.reachable(comp, target) else leaves
        from_root = posixpath.normpath(operand)
        if self.exists_exact(from_root) and not self.reachable(comp, from_root):
            return leaves
        if ".." in operand.split("/") and not all(self.reachable(comp, t) for t in candidates):
            return leaves
        return "does not resolve"

    def private_owner(self, comp, operand):
        """The component whose private header an angle include names from outside, or None."""
        rules = self.rules
        if (operand in C_LIBRARY_HEADERS or _starts(operand, [rules["public_prefix"]] + rules["obl_core_prefixes"]
                                                    + rules["zephyr_prefixes"])):
            return None
        matches = [(rel, owner) for rel, owner in self.private_headers
                   if rel == operand or rel.endswith("/" + operand)]
        if not matches:
            return None
        allowed = {comp.name} | set(comp.share_with)
        if any(owner.name in allowed for _rel, owner in matches):
            return None
        return matches[0][1]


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
    except (RecursionError, MemoryError):
        # a limit of the interpreter is a tool failure, never a finding (exit 1) and never a traceback
        print("F000 internal limit reached while reading a file")
        return 2
    for rule, path, line, msg in sorted(set(check.findings)):
        where = f"{path}:{line}" if line else path
        print(f"{rule} {where}: {msg}")
    if check.findings:
        print(f"layout: {len(set(check.findings))} finding(s)")
        return 1
    print(f"layout: ok ({check.nfolders} folders, {check.nfiles} files, {check.nsources} sources)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
