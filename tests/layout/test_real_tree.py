# SPDX-License-Identifier: Apache-2.0
"""Tests of the layout check on the real repository and on trees it cannot read.

Covers the exit code 2 path (F000), the paths that layout.toml may not hold, the
git settings file, the absence of placeholder files, and a snapshot that proves
the check and these tests change no file in the repository.
"""

import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from _fixtures import (GEN_PY, GOOD_FOLDERS, LAYOUT_PY, REPO, LayoutCase, build_good_tree, load_layout_module,
                       main_that_hits_a_limit, put, render_layout_toml, run_layout)

_SNAPSHOT = {}


def skip_rules():
    """The folder names and name prefixes that layout.toml skips ([scan]): the build and test output
    folders, which a developer may create inside the repository."""
    scan = tomllib.loads((REPO / "tools" / "lint" / "layout.toml").read_text(encoding="utf-8"))["scan"]
    return tuple(scan["skip_names"]), tuple(scan["skip_prefixes"])


def walk(root):
    """os.walk below root without the folders that layout.toml skips."""
    names, prefixes = skip_rules()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in names and not d.startswith(prefixes)]
        yield dirpath, dirnames, filenames


def empty_folders(root):
    """Relative paths of the folders below root that hold neither a folder nor a file."""
    return [str(Path(dirpath).relative_to(root)) for dirpath, dirnames, filenames in walk(root)
            if not dirnames and not filenames]


def snapshot():
    """Relative path, size and mtime in nanoseconds of every file outside the skipped folders."""
    state = {}
    for dirpath, _dirnames, filenames in walk(REPO):
        for name in filenames:
            path = Path(dirpath) / name
            st = path.stat()
            state[path.relative_to(REPO).as_posix()] = (st.st_size, st.st_mtime_ns)
    return state


def setUpModule():
    _SNAPSHOT["before"] = snapshot()


def tearDownModule():
    after = snapshot()
    before = _SNAPSHOT["before"]
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    if changed:
        raise AssertionError("the check or the tests changed files in the repository: %s" % changed)


class RealTreeTests(unittest.TestCase):
    def test_repository_passes_the_check(self):
        code, out = run_layout(REPO)
        self.assertEqual(code, 0, out)
        self.assertTrue(out.splitlines()[-1].startswith("layout: ok"), out)
        self.assertNotIn(str(REPO), out)

    def test_default_root_is_two_folders_above_the_script(self):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        with tempfile.TemporaryDirectory() as tmp:
            res = subprocess.run([sys.executable, "-B", str(LAYOUT_PY)], capture_output=True, text=True,
                                 encoding="utf-8", cwd=tmp, env=env)
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertTrue(res.stdout.splitlines()[-1].startswith("layout: ok"), res.stdout)

    def test_gitattributes_fixes_line_endings(self):
        lines = (REPO / ".gitattributes").read_text(encoding="utf-8").splitlines()
        self.assertIn("* text=auto eol=lf", lines)

    def test_no_placeholder_file_in_the_repository(self):
        found = []
        for dirpath, _dirnames, filenames in walk(REPO):
            found += [str(Path(dirpath, n).relative_to(REPO)) for n in filenames if n == ".gitkeep"]
        self.assertEqual(found, [])

    def test_no_invisible_character_in_the_python_sources(self):
        # a byte order mark or a zero-width character cannot be seen in a review; write it as an escape
        invisible = ("\ufeff", "\u200b", "\u200c", "\u200d", "\u2060")
        found = []
        for folder in ("tools", "tests"):
            for path in sorted((REPO / folder).rglob("*.py")):
                text = path.read_text(encoding="utf-8")
                if any(ch in text for ch in invisible):
                    found.append(path.relative_to(REPO).as_posix())
        self.assertEqual(found, [])

    def test_no_empty_folder_in_the_repository(self):
        self.assertEqual(empty_folders(REPO), [])

    def test_the_folders_that_layout_toml_skips_are_skipped_here_too(self):
        """A developer may build inside the repository folder: the empty folders of a build or a test
        run (build, build-*, twister-out*) are neither an empty folder nor part of the snapshot."""
        names, prefixes = skip_rules()
        self.assertTrue(names and prefixes)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "kept").mkdir()
            (root / "kept" / "file.txt").write_text("x", encoding="utf-8")
            (root / "hole").mkdir()
            for name in list(names) + [p + "1" for p in prefixes]:
                (root / name / "inner" / "deeper").mkdir(parents=True)
            self.assertEqual(empty_folders(root), ["hole"])



class CannotRunTests(LayoutCase):
    """F000: the check exits 2 and never passes by checking nothing."""

    def expect_cannot_run(self):
        code, out = self.run_check()
        self.assertEqual(code, 2, out)
        self.assertTrue(out.splitlines()[0].startswith("F000 "), out)
        self.assertEqual(len(out.splitlines()), 1, out)
        self._assert_no_absolute_path(out)
        return out

    def test_F000_no_layout_toml(self):
        (self.tree / "tools" / "lint" / "layout.toml").unlink()
        self.assertIn("missing", self.expect_cannot_run())

    def test_F000_layout_toml_lists_no_folder(self):
        put(self.tree, "tools/lint/layout.toml", render_layout_toml([]))
        self.assertIn("lists no folder", self.expect_cannot_run())

    def test_F000_layout_toml_is_not_valid_toml(self):
        put(self.tree, "tools/lint/layout.toml", "this is not = valid toml [")
        self.assertIn("invalid", self.expect_cannot_run())

    def test_F000_layout_toml_is_not_utf8(self):
        (self.tree / "tools" / "lint" / "layout.toml").write_bytes(b"\xff\xfe\x00")
        self.expect_cannot_run()

    def test_F000_layout_toml_is_a_folder(self):
        toml = self.tree / "tools" / "lint" / "layout.toml"
        toml.unlink()
        toml.mkdir()
        self.expect_cannot_run()

    def test_F000_wrong_types(self):
        for text in ('schema_version = 2\n[scan]\nskip_names = []\nskip_prefixes = []\n',
                     'schema_version = 1\n',
                     'schema_version = 1\n[scan]\nskip_names = "x"\nskip_prefixes = []\n',
                     render_layout_toml(GOOD_FOLDERS).replace('purpose = "Repository root."',
                                                              'purpose = 5')):
            put(self.tree, "tools/lint/layout.toml", text)
            self.expect_cannot_run()

    def test_F000_unsafe_folder_paths(self):
        for bad in ("/abs", "..", "a/../b", "a\\\\b", "C:x", "a//b", "./a", "a/", ""):
            put(self.tree, "tools/lint/layout.toml", render_layout_toml(GOOD_FOLDERS + [(bad, "Bad.")]))
            out = self.expect_cannot_run()
            self.assertIn("safe relative path", out, bad)

    def test_F000_a_misspelled_key_in_a_settings_table_is_refused(self):
        """A typo must not fall back to the default list without a word (the rule would loosen silently)."""
        toml = self.tree / "tools" / "lint" / "layout.toml"
        original = toml.read_text(encoding="utf-8")
        cases = (("limits", "max_source_file = 1"), ("licences", 'alow = ["MIT"]'),
                 ("rules", 'heap_name = ["malloc"]'), ("boards", 'extra_name = ["abcd"]'),
                 ("bindings", "no_drivers = []"), ("roles", 'test_folder = "x"'), ("kconfig", 'prefixes = "X_"'))
        for table, line in cases:
            header = "\n[%s]\n" % table
            if header in original:  # a table that the fixture already writes gets the line inside it
                text = original.replace(header, header + line + "\n", 1)
            else:
                text = original + header + line + "\n"
            toml.write_bytes(text.encode("utf-8"))
            out = self.expect_cannot_run()
            self.assertIn("[%s] has the unknown key %s" % (table, line.split(" ")[0]), out)

    def test_F000_an_unknown_table_or_key_at_the_top_is_refused(self):
        self.extra = "\n[nonsense]\nx = 1\n"
        self.write_table()
        self.assertIn("unknown table or key nonsense", self.expect_cannot_run())
        self.extra = ""
        self.write_table()
        toml = self.tree / "tools" / "lint" / "layout.toml"
        toml.write_bytes(b"stray = 1\n" + toml.read_bytes())
        self.assertIn("unknown table or key stray", self.expect_cannot_run())

    def test_F000_a_misspelled_key_in_the_scan_table_or_a_folder_row_is_refused(self):
        toml = self.tree / "tools" / "lint" / "layout.toml"
        original = toml.read_text(encoding="utf-8")
        for old, new, message in (('skip_prefixes = ["build-", "twister-out"]\n',
                                   'skip_prefixes = ["build-", "twister-out"]\nskip_name = []\n',
                                   "[scan] has the unknown key skip_name"),
                                  ('path = "docs"\n', 'path = "docs"\npurpse = "x"\n',
                                   "[[folder]] has the unknown key purpse")):
            self.assertIn(old, original)
            toml.write_bytes(original.replace(old, new, 1).encode("utf-8"))
            self.assertIn(message, self.expect_cannot_run(), message)

    def test_F000_a_limit_of_the_interpreter_ends_in_exit_2_with_one_line(self):
        """A RecursionError or MemoryError is a tool limit, not a finding: exit 2, one F000 line, no traceback."""
        layout = load_layout_module()
        for exc in (RecursionError, MemoryError):
            with self.subTest(exc.__name__):
                code, out, err = main_that_hits_a_limit(layout, layout.Layout, "run", ["--root", str(self.tree)], exc)
                self.assertEqual(code, 2, (out, err))
                self.assertEqual(len(out.splitlines()), 1, out)
                self.assertTrue(out.startswith("F000 "), out)
                self.assertNotIn("Traceback", out + err)
                self.assertNotIn(str(self.tree), out + err)

    def test_F000_python_without_tomllib(self):
        """A Python older than 3.11 has no tomllib: both tools exit 2 with one line."""
        script = ("import runpy, sys; sys.modules['tomllib'] = None; "
                  "sys.argv = [sys.argv[1], '--root', sys.argv[2]]; "
                  "runpy.run_path(sys.argv[0], run_name='__main__')")
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        for tool, stream in ((LAYOUT_PY, "stdout"), (GEN_PY, "stderr")):
            res = subprocess.run([sys.executable, "-B", "-c", script, str(tool), str(self.tree)],
                                 capture_output=True, text=True, encoding="utf-8", env=env)
            self.assertEqual(res.returncode, 2, (tool.name, res.stdout, res.stderr))
            text = getattr(res, stream)
            self.assertIn("3.11", text)
            self.assertEqual(len(text.splitlines()), 1, text)

    def test_F000_check_does_not_write_into_the_tree(self):
        before = sorted(str(p.relative_to(self.tree)) for p in self.tree.rglob("*"))
        self.run_check()
        after = sorted(str(p.relative_to(self.tree)) for p in self.tree.rglob("*"))
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
