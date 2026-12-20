# SPDX-License-Identifier: Apache-2.0
"""Shared helpers of the layout tests.

A test builds a small clean tree from strings in a temporary folder outside
the repository, changes one thing, runs tools/lint/layout.py on it with --root
and checks the exit code and the rule line. Names in this module are used by
the rule tests of later changes, so keep them.
"""

import os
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
]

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


def render_layout_toml(folders, extra=""):
    """Return the text of a layout.toml for (path, purpose) pairs, then extra."""
    out = ["# %s\n" % SPDX,
           "schema_version = 1\n",
           "\n[scan]\n",
           'skip_names = [".git", ".planning", "__pycache__", "build"]\n',
           'skip_prefixes = ["build-", "twister-out"]\n']
    for path, purpose in folders:
        out.append('\n[[folder]]\npath = "%s"\npurpose = "%s"\n' % (path, purpose))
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
    put(root, "tools/lint/layout.toml", render_layout_toml(GOOD_FOLDERS))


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

    def run_check(self, tree=None):
        return run_layout(tree or self.tree)

    def mutate(self, rel, fn):
        path = self.tree / rel
        text = path.read_bytes().decode("utf-8")
        new = fn(text)
        self.assertNotEqual(text, new, "mutation of %s changed nothing" % rel)
        path.write_bytes(new.encode("utf-8"))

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

    def expect_clean(self):
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertTrue(out.splitlines()[-1].startswith("layout: ok"), out)
        self._assert_no_absolute_path(out)
