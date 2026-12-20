# SPDX-License-Identifier: Apache-2.0
"""Shared helpers of the layout tests.

A test builds a small clean tree from strings in a temporary folder outside
the repository, changes one thing, runs tools/lint/layout.py on it with --root
and checks the exit code and the rule line. Names in this module are used by
the rule tests of later changes, so keep them.
"""

import copy
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LAYOUT_PY = REPO / "tools" / "lint" / "layout.py"
GEN_PY = REPO / "tools" / "lint" / "gen_architecture.py"

SPDX = "SPDX-License-Identifier: Apache-2.0"

# Comment form of the SPDX line by file extension; every other file name gets "#".
_BLOCK_COMMENT_EXTS = (".c", ".h", ".dts", ".dtsi", ".overlay")

# The folders of the clean tree, with their purposes. Rows of folders that a
# later change adds to the tree are appended here.
GOOD_FOLDERS = [
    (".", "Repository root."),
    ("docs", "Architecture text."),
    ("tools/lint", "The layout check and its table."),
    ("include/oblfw", "Public headers, one per component."),
    ("lib/frame", "Plain C: framing."),
    ("drivers/radio/common", "Radio driver interface and shared code."),
    ("drivers/radio/chipx", "Radio driver of one chip family."),
    ("subsys/bus", "Event bus."),
    ("subsys/svc_a", "Service A."),
    ("subsys/svc_b", "Service B."),
    ("subsys/engine", "The engine, glue to the core library."),
    ("roles/x", "Role x."),
    ("roles/y", "Role y."),
    ("app", "The application."),
    ("app/boards", "One overlay per board target."),
    ("boards/lilygo/t_beam_1w", "The board files of one board."),
    ("dts/bindings/board", "The binding of the obl_board node."),
    ("tests/unit/roles/x", "Unit tests of role x."),
    ("tests/unit/roles/y", "Unit tests of role y."),
]

APP_REASON = "The application prints the library version through obl/base.h in Phase 1."


def component(name, path, level, kind, public_header="", may_include=(), allow_obl_core=False,
              obl_core_reason=None, share_with=()):
    """One [[component]] row as a dict, keys in the order of the contract."""
    row = {"name": name, "path": path, "level": level, "kind": kind, "public_header": public_header,
           "may_include": list(may_include), "allow_obl_core": allow_obl_core}
    if obl_core_reason is not None:
        row["obl_core_reason"] = obl_core_reason
    row["share_with"] = list(share_with)
    return row


# The small, realistic component set of the clean tree (levels of ARCHITECTURE section 3).
GOOD_COMPONENTS = [
    component("lib_frame", "lib/frame", 0, "plain", "frame.h"),
    component("radio_common", "drivers/radio/common", 1, "driver", "radio.h"),
    component("radio_chipx", "drivers/radio/chipx", 1, "driver", "", ["radio_common", "lib_frame"],
              share_with=["radio_common"]),
    component("bus", "subsys/bus", 2, "bus", "bus.h", ["lib_frame"]),
    component("svc_a", "subsys/svc_a", 3, "service", "svc_a.h", ["bus", "lib_frame", "radio_common"]),
    component("svc_b", "subsys/svc_b", 3, "service", "svc_b.h", ["bus"]),
    component("engine", "subsys/engine", 4, "glue", "engine.h", ["bus", "svc_a", "svc_b", "radio_common"],
              allow_obl_core=True),
    component("role_x", "roles/x", 6, "role", "", ["engine", "bus", "svc_a"], allow_obl_core=True),
    component("role_y", "roles/y", 6, "role", "", ["engine", "bus", "svc_a"], allow_obl_core=True),
    component("app", "app", 7, "app", "", ["*"], allow_obl_core=True, obl_core_reason=APP_REASON),
]

# A source file of the clean tree: first line is the SPDX tag, then the body of this table.
# Public headers sit in include/oblfw/ and carry no include of their own.
GOOD_SOURCES = {
    "lib/frame/frame.c": "#include <stdint.h>\n#include <oblfw/frame.h>\n\nint oblfw_frame_ok(void) { return 1; }\n",
    "drivers/radio/common/radio_common.c": "#include <oblfw/radio.h>\n\nint oblfw_radio_ok(void) { return 1; }\n",
    "drivers/radio/common/radio_priv.h": "#define OBLFW_RADIO_PRIV 1\n",
    "drivers/radio/chipx/chipx.c": ("#include <zephyr/kernel.h>\n#include <oblfw/radio.h>\n#include <oblfw/frame.h>\n"
                                    '#include "../common/radio_priv.h"\n\nint oblfw_chipx_ok(void) { return 1; }\n'),
    "subsys/bus/bus.c": "#include <zephyr/kernel.h>\n#include <oblfw/bus.h>\n#include <oblfw/frame.h>\n\nint oblfw_bus_ok(void) { return 1; }\n",
    "subsys/svc_a/svc_a.c": ("#include <oblfw/svc_a.h>\n#include <oblfw/bus.h>\n#include <oblfw/radio.h>\n\n"
                             "int oblfw_svc_a_ok(void) { return 1; }\n"),
    "subsys/svc_b/svc_b.c": "#include <oblfw/svc_b.h>\n#include <oblfw/bus.h>\n\nint oblfw_svc_b_ok(void) { return 1; }\n",
    "subsys/engine/engine.c": ("#include <obl/base.h>\n#include <oblfw/engine.h>\n#include <oblfw/bus.h>\n"
                               "#include <oblfw/svc_a.h>\n#include <oblfw/svc_b.h>\n\nint oblfw_engine_ok(void) { return 1; }\n"),
    "roles/x/role_x.c": "#include <obl/base.h>\n#include <oblfw/engine.h>\n#include <oblfw/bus.h>\n\nint oblfw_role_x_ok(void) { return 1; }\n",
    "roles/y/role_y.c": "#include <obl/base.h>\n#include <oblfw/engine.h>\n#include <oblfw/svc_a.h>\n\nint oblfw_role_y_ok(void) { return 1; }\n",
    "app/main.c": "#include <zephyr/sys/printk.h>\n#include <obl/base.h>\n\nint main(void) { return 0; }\n",
}

BOARD_SPDX = "/* %s */\n" % SPDX


def board_node(label=True, compatible='"obl,board"', roles=("role-boat",), name="obl-board"):
    """The text of one obl_board node in a devicetree file (without the SPDX line).

    label=True writes the label form "obl_board: obl-board {", label=False the node name form
    "obl_board {". compatible is the property value as written, with its quotes.
    """
    head = "obl_board: %s {" % name if label else "obl_board {"
    body = "\t\tcompatible = %s;\n" % compatible if compatible else ""
    body += "".join("\t\t%s;\n" % r for r in roles)
    return "/ {\n\t%s\n%s\t};\n};\n" % (head, body)


GOOD_OVERLAY = "app/boards/native_sim_native_64.overlay"
GOOD_DTS = "boards/lilygo/t_beam_1w/t_beam_1w_procpu.dts"
GOOD_BINDING = "dts/bindings/board/obl,board.yaml"
GOOD_BOARD_FILES = {
    GOOD_OVERLAY: board_node(),
    GOOD_DTS: "/dts-v1/;\n\n" + board_node(),
}
GOOD_BINDING_TEXT = 'description: The board node.\n\ncompatible: "obl,board"\n'

# The files that make a role complete (F011) and its symbol used (F013): the register call, the Kconfig
# symbol, the CMake line that selects the role's files by that symbol, and one test file.
GOOD_ROLE_FILES = {}
for _name in ("x", "y"):
    GOOD_ROLE_FILES["roles/%s/register.c" % _name] = "OBLFW_ROLE_REGISTER(role_%s);\n" % _name
    GOOD_ROLE_FILES["roles/%s/Kconfig" % _name] = 'config OBLFW_ROLE_%s\n\tbool "Role %s"\n' % (_name.upper(), _name)
    GOOD_ROLE_FILES["roles/%s/CMakeLists.txt" % _name] = (
        "zephyr_library_sources_ifdef(CONFIG_OBLFW_ROLE_%s role_%s.c register.c)\n" % (_name.upper(), _name))
    GOOD_ROLE_FILES["tests/unit/roles/%s/test_%s.c" % (_name, _name)] = "int test_%s(void) { return 0; }\n" % _name

GOOD_HEADERS = ["frame.h", "radio.h", "bus.h", "svc_a.h", "svc_b.h", "engine.h"]

# The short list of board names and the trailing tokens of an overlay file stem in the clean tree.
GOOD_BOARD_NAMES = ["native_sim", "wio_tracker_l1", "t_beam_1w", "rak4631"]
GOOD_SOC_TOKENS = ["nrf52840", "esp32s3", "procpu", "appcpu", "native", "64", "32"]

# The heap function names of [rules] heap_names (F012). A test compares this list with the one in the
# real layout.toml and with the default of layout.py, so the three cannot drift apart.
GOOD_HEAP_NAMES = [
    "malloc", "calloc", "realloc", "reallocarray", "free", "aligned_alloc", "posix_memalign", "memalign",
    "strdup", "strndup", "k_malloc", "k_calloc", "k_realloc", "k_free", "k_aligned_alloc", "k_heap_alloc",
    "k_heap_aligned_alloc", "k_heap_realloc", "k_heap_free", "sys_heap_alloc", "sys_heap_aligned_alloc",
    "sys_heap_realloc", "sys_heap_free"]

MARKER_BEGIN = "<!-- BEGIN GENERATED: folders (tools/lint/gen_architecture.py) -->"
MARKER_END = "<!-- END GENERATED: folders -->"


def put(root, rel, text=""):
    """Write text as UTF-8 bytes to root/rel and create the parent folders."""
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def put_source(root, rel, body):
    """Write a source file that starts with the SPDX line in its comment form."""
    if rel.endswith(_BLOCK_COMMENT_EXTS):
        head = "/* %s */\n" % SPDX
    else:
        head = "# %s\n" % SPDX
    put(root, rel, head + body)


def _toml_value(value):
    """TOML text of a bool, int, string or list of strings."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(_toml_value(v) for v in value) + "]"
    return '"%s"' % str(value).replace("\\", "\\\\").replace('"', '\\"')


def render_layout_toml(folders, components=None, extra="", boards=None, boards_extra=""):
    """Return the text of a layout.toml: folder rows, [rules], [boards], component rows, then extra.

    components is a list of dicts (see component()); the default is the one app component.
    boards is the short list of board names (default GOOD_BOARD_NAMES); boards_extra is more text
    for the [boards] table (one "key = value" line each).
    """
    if components is None:
        components = [component("app", "app", 7, "app", "", ["*"], True, APP_REASON)]
    names = GOOD_BOARD_NAMES if boards is None else boards
    out = ["# %s\n" % SPDX,
           "schema_version = 1\n",
           "\n[scan]\n",
           'skip_names = [".git", ".planning", "__pycache__", "build"]\n',
           'skip_prefixes = ["build-", "twister-out"]\n']
    for path, purpose in folders:
        out.append('\n[[folder]]\npath = "%s"\npurpose = "%s"\n' % (path, purpose))
    out.append('\n[rules]\n')
    out.append('heap_names = %s\n' % _toml_value(GOOD_HEAP_NAMES))
    out.append('\n[boards]\nextra_names = %s\nsoc_tokens = %s\n' % (_toml_value(names), _toml_value(GOOD_SOC_TOKENS)))
    out.append(boards_extra)
    for row in components:
        out.append("\n[[component]]\n")
        for key, value in row.items():
            out.append("%s = %s\n" % (key, _toml_value(value)))
    out.append(extra)
    return "".join(out)


def render_table(folders):
    """The folder table as the generator must write it: root first, then byte order of the path.

    Written here on its own, not taken from the generator, so a test that compares the
    two checks the generator against a second reading of the same rule.
    """
    rows = sorted(folders, key=lambda row: (row[0] != ".", row[0].encode("utf-8")))
    lines = ["| Folder | Purpose |", "| --- | --- |"]
    lines += ["| `%s` | %s |" % (path, purpose) for path, purpose in rows]
    return "\n".join(lines) + "\n"


def render_architecture(folders, head="# Fixture\n\nText before.\n\n", tail="\nText after.\n"):
    """A docs/architecture.md with the two markers around the generated table."""
    return "%s%s\n\n%s\n%s%s" % (head, MARKER_BEGIN, render_table(folders), MARKER_END + "\n", tail)


def build_good_tree(root):
    """Create a tree that the layout check and the generator accept."""
    put(root, "README.md", "# Fixture\n")
    put(root, "docs/architecture.md", render_architecture(GOOD_FOLDERS))
    put(root, "tools/lint/layout.toml", render_layout_toml(GOOD_FOLDERS, GOOD_COMPONENTS))
    for name in GOOD_HEADERS:
        guard = "OBLFW_%s" % name.upper().replace(".", "_")
        put_source(root, "include/oblfw/" + name, "#ifndef %s\n#define %s\n#endif\n" % (guard, guard))
    for rel, body in GOOD_SOURCES.items():
        put_source(root, rel, body)
    for rel, body in GOOD_BOARD_FILES.items():
        put_source(root, rel, body)
    put_source(root, GOOD_BINDING, GOOD_BINDING_TEXT)
    for rel, body in GOOD_ROLE_FILES.items():
        put_source(root, rel, body)


def put_overlay(root, rel, node=None):
    """Write a board overlay with the SPDX line and an obl_board node (the node text of board_node() by default)."""
    put_source(root, rel, board_node() if node is None else node)


def fill(root, folder, count, ext=".py", prefix="s"):
    """Write count tagged files prefix01<ext>, prefix02<ext>, ... directly into folder."""
    for number in range(1, count + 1):
        put_source(root, "%s/%s%02d%s" % (folder, prefix, number, ext), "")


def drop_roles(case):
    """Remove both roles from the clean tree of a LayoutCase: components, folders, files and their test folders."""
    import shutil
    case.components = [row for row in case.components if row["kind"] != "role"]
    case.folders = [f for f in case.folders if not f[0].startswith(("roles/", "tests/unit/"))]
    for rel in ("roles", "tests/unit"):
        shutil.rmtree(case.tree / rel)
    case.write_table()


DRIVER_DIR = "drivers/radio/chipx"


def add_driver(case, name="sx", compat="obl,sx", define=True, binding=True, kconfig=True, use=True):
    """Add a driver for the compatible to the clean tree of a LayoutCase, each part on request.

    define: a .c file below the chipx driver folder with the DT_DRV_COMPAT line (line 2);
    binding: dts/bindings/radio/<compat>.yaml; kconfig: a Kconfig file in the driver folder that names the
    compatible and defines OBLFW_RADIO_<NAME>; use: the CMake line that uses that symbol (F013 wants it).
    Returns the path of the driver source and of the binding file.
    """
    upper = name.upper()
    source = "%s/%s.c" % (DRIVER_DIR, name)
    binding_path = "dts/bindings/radio/%s.yaml" % compat
    form = re.sub(r"[^A-Za-z0-9]", "_", compat)
    if define:
        put_source(case.tree, source, "#define DT_DRV_COMPAT %s\n\nint oblfw_%s_ok(void) { return 1; }\n" % (form, name))
    if binding:
        if "dts/bindings/radio" not in [f[0] for f in case.folders]:
            case.add_folder("dts/bindings/radio", "Radio bindings.")
            case.write_table()
        put_source(case.tree, binding_path, 'compatible: "%s"\n' % compat)
    if kconfig:
        put_source(case.tree, DRIVER_DIR + "/Kconfig",
                   "DT_COMPAT_%s := %s\n\nconfig OBLFW_RADIO_%s\n\tbool \"%s\"\n\tdefault y\n\tdepends on DT_HAS_%s_ENABLED\n"
                   % (form.upper(), compat, upper, name, form.upper()))
    if use:
        put_source(case.tree, DRIVER_DIR + "/CMakeLists.txt",
                   "zephyr_library_sources_ifdef(CONFIG_OBLFW_RADIO_%s %s.c)\n" % (upper, name))
    return source, binding_path


def put_c(root, rel, body):
    """Write a C file: line 1 is the SPDX comment, body starts on line 2 (body line N is file line N + 1)."""
    put_source(root, rel, body)


def load_layout_module():
    """Import tools/lint/layout.py as a module (for tests of the scanner and the readers)."""
    spec = importlib.util.spec_from_file_location("oblfw_layout_under_test", str(LAYOUT_PY))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_tool_module(path, name):
    """Import a tool script by path (for tests that run main() in this process)."""
    spec = importlib.util.spec_from_file_location(name, str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main_that_hits_a_limit(module, target, attr, argv, exc=RecursionError):
    """Run module.main(argv) in this process while target.attr raises exc; return (exit code, stdout, stderr).

    This stands for a limit of the interpreter that no one foresaw: the tool must still end with its
    exit code 2 and one line, and never with a traceback. When main() does not catch the exception,
    it reaches the test and the test fails.
    """
    import contextlib
    import io
    from unittest import mock
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.object(target, attr, side_effect=exc("limit")), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = module.main(argv)
    return code, out.getvalue(), err.getvalue()


FINDING_RE = re.compile(r"^(F[0-9]{3}) ")


def run_tool(script, root, *args):
    """Run a tool with --root root; return (exit code, stdout, stderr)."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    res = subprocess.run([sys.executable, "-B", str(script), "--root", str(root), *args],
                         capture_output=True, text=True, encoding="utf-8", cwd=str(root), env=env)
    return res.returncode, res.stdout, res.stderr


def run_layout(root, *args):
    """Run layout.py with --root root; return (exit code, stdout)."""
    code, out, _err = run_tool(LAYOUT_PY, root, *args)
    return code, out


def inside(path, folder):
    """True when path is folder or lies below it."""
    path = Path(path).resolve()
    folder = Path(folder).resolve()
    return path == folder or folder in path.parents


class LayoutCase(unittest.TestCase):
    """Base class: a clean temporary tree per test, with run and expect helpers."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tree = Path(self._tmp.name)
        self.assertFalse(inside(self.tree, REPO), "temporary tree must be outside the repository")
        build_good_tree(self.tree)
        self.folders = list(GOOD_FOLDERS)
        self.components = copy.deepcopy(GOOD_COMPONENTS)
        self.board_names = list(GOOD_BOARD_NAMES)
        self.extra = ""
        self.boards_extra = ""

    def run_check(self, tree=None):
        return run_layout(tree or self.tree)

    def mutate(self, rel, fn):
        path = self.tree / rel
        text = path.read_bytes().decode("utf-8")
        new = fn(text)
        self.assertNotEqual(text, new, "mutation of %s changed nothing" % rel)
        path.write_bytes(new.encode("utf-8"))

    def comp(self, name):
        """The dict of the component row called name (change it, then call write_table)."""
        for row in self.components:
            if row["name"] == name:
                return row
        raise KeyError(name)

    def add_folder(self, path, purpose="Extra folder."):
        """List a folder in the table (call write_table afterwards)."""
        self.folders.append((path, purpose))

    def write_table(self):
        """Write layout.toml again from self.folders, self.components, self.board_names, self.extra and self.boards_extra."""
        put(self.tree, "tools/lint/layout.toml",
            render_layout_toml(self.folders, self.components, self.extra, self.board_names, self.boards_extra))

    def _assert_no_absolute_path(self, out):
        self.assertNotIn(str(self.tree), out, "output holds the absolute path of the tree")
        self.assertNotIn(self.tree.name, out, "output holds the name of the temporary folder")

    def expect(self, rule, path=None):
        """Exit code 1 and a line of the rule (for path when given); return that line."""
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        lines = [ln for ln in out.splitlines() if ln.startswith(rule + " ")]
        self.assertTrue(lines, "no %s in output:\n%s" % (rule, out))
        if path is not None:
            lines = [ln for ln in lines if ln.startswith("%s %s:" % (rule, path))]
            self.assertTrue(lines, "no %s line for %s in output:\n%s" % (rule, path, out))
        self.assertTrue(out.splitlines()[-1].endswith("finding(s)"), out)
        self._assert_no_absolute_path(out)
        return lines[0]

    def expect_at(self, rule, path, line):
        """Exit code 1 and a finding line that starts with '<rule> <path>:<line>:'; return that line."""
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        prefix = "%s %s:%d:" % (rule, path, line)
        lines = [ln for ln in out.splitlines() if ln.startswith(prefix)]
        self.assertTrue(lines, "no line starting '%s' in output:\n%s" % (prefix, out))
        self.assertTrue(out.splitlines()[-1].endswith("finding(s)"), out)
        self._assert_no_absolute_path(out)
        return lines[0]

    def expect_only(self, rule, path, line=None):
        """Exactly one finding line in the whole output, of the rule, for the path (and line)."""
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        found = [ln for ln in out.splitlines() if FINDING_RE.match(ln)]
        self.assertEqual(len(found), 1, out)
        want = "%s %s:%d:" % (rule, path, line) if line is not None else "%s %s" % (rule, path)
        self.assertTrue(found[0].startswith(want), out)
        self._assert_no_absolute_path(out)
        return found[0]

    def expect_cannot_run(self):
        """Exit code 2 and exactly one F000 line; return the output."""
        code, out = self.run_check()
        self.assertEqual(code, 2, out)
        self.assertTrue(out.splitlines()[0].startswith("F000 "), out)
        self.assertEqual(len(out.splitlines()), 1, out)
        self._assert_no_absolute_path(out)
        return out

    def expect_clean(self):
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertTrue(out.splitlines()[-1].startswith("layout: ok"), out)
        self._assert_no_absolute_path(out)
