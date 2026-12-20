# SPDX-License-Identifier: Apache-2.0
"""Tests of tools/lint/gen_architecture.py: the folder table of docs/architecture.md."""

import tempfile
import unittest
from pathlib import Path

from _fixtures import (GEN_PY, GOOD_FOLDERS, MARKER_BEGIN, MARKER_END, REPO, LayoutCase, build_good_tree,
                       load_tool_module, main_that_hits_a_limit, put, render_architecture, render_layout_toml,
                       render_table, run_tool)

DOC = "docs/architecture.md"
TOML = "tools/lint/layout.toml"


class GenArchitectureTests(LayoutCase):
    def gen(self, *args, tree=None):
        return run_tool(GEN_PY, tree or self.tree, *args)

    def doc_bytes(self, tree=None):
        return ((tree or self.tree) / DOC).read_bytes()

    def test_check_clean_tree(self):
        code, out, err = self.gen("--check")
        self.assertEqual((code, out, err), (0, "", ""))

    def test_check_outdated_after_purpose_change(self):
        self.mutate(TOML, lambda t: t.replace("Architecture text.", "Changed text."))
        code, out, _err = self.gen("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("OUTDATED docs/architecture.md", out)

    def test_write_then_check_then_unchanged(self):
        self.mutate(TOML, lambda t: t.replace("Architecture text.", "Changed text."))
        code, out, _err = self.gen()
        self.assertEqual((code, out.strip()), (0, "wrote docs/architecture.md"))
        self.assertIn("Changed text.", self.doc_bytes().decode("utf-8"))
        self.assertEqual(self.gen("--check")[0], 0)
        code, out, _err = self.gen()
        self.assertEqual((code, out.strip()), (0, "unchanged docs/architecture.md"))

    def test_text_outside_markers_is_byte_identical(self):
        head = "# Title\n\nText with ä and a pipe | and `code`.\n\n\n"
        tail = "\n\nAfter the block.\n\n\n"
        put(self.tree, DOC, render_architecture([], head=head, tail=tail).replace(
            render_table([]), "stale\n"))
        before = self.doc_bytes()
        code, out, _err = self.gen()
        self.assertEqual(code, 0, out)
        after = self.doc_bytes()
        self.assertNotEqual(before, after)
        begin = after.index(MARKER_BEGIN.encode("utf-8"))
        end = after.index(MARKER_END.encode("utf-8"))
        self.assertEqual(after[:begin], before[:before.index(MARKER_BEGIN.encode("utf-8"))])
        self.assertEqual(after[end:], before[before.index(MARKER_END.encode("utf-8")):])
        self.assertEqual(self.gen("--check")[0], 0)

    def test_missing_begin_marker_exits_2(self):
        self.mutate(DOC, lambda t: t.replace(MARKER_BEGIN + "\n", ""))
        for args in ((), ("--check",)):
            code, out, err = self.gen(*args)
            self.assertEqual(code, 2, (out, err))
            self.assertTrue(err.startswith("gen_architecture: "), err)

    def test_missing_end_marker_exits_2(self):
        self.mutate(DOC, lambda t: t.replace(MARKER_END + "\n", ""))
        self.assertEqual(self.gen()[0], 2)

    def test_duplicated_marker_exits_2(self):
        self.mutate(DOC, lambda t: t + MARKER_BEGIN + "\n")
        self.assertEqual(self.gen()[0], 2)
        self.mutate(DOC, lambda t: t.replace(MARKER_BEGIN + "\n", "", 1).replace(
            MARKER_END + "\n", MARKER_END + "\n" + MARKER_END + "\n"))
        self.assertEqual(self.gen()[0], 2)

    def test_markers_out_of_order_exit_2(self):
        put(self.tree, DOC, "%s\n%s\n" % (MARKER_END, MARKER_BEGIN))
        self.assertEqual(self.gen()[0], 2)

    def test_purpose_with_pipe_exits_2(self):
        self.mutate(TOML, lambda t: t.replace("Architecture text.", "one | two"))
        for args in ((), ("--check",)):
            code, out, err = self.gen(*args)
            self.assertEqual(code, 2, (out, err))
            self.assertIn("gen_architecture:", err)

    def test_unsafe_or_duplicate_folder_path_exits_2(self):
        for bad in ("/abs", "a/../b", "a\\\\b", "C:x", "a//b", "a b"):
            put(self.tree, TOML, render_layout_toml(GOOD_FOLDERS + [(bad, "Bad.")]))
            code, out, err = self.gen()
            self.assertEqual(code, 2, (bad, out, err))
        put(self.tree, TOML, render_layout_toml(GOOD_FOLDERS + [("docs", "Again.")]))
        self.assertEqual(self.gen()[0], 2)

    def test_missing_inputs_exit_2(self):
        (self.tree / DOC).unlink()
        code, _out, err = self.gen()
        self.assertEqual(code, 2)
        self.assertNotIn(str(self.tree), err)
        build_good_tree(self.tree)
        (self.tree / TOML).unlink()
        code, _out, err = self.gen()
        self.assertEqual(code, 2)
        self.assertNotIn(str(self.tree), err)
        put(self.tree, TOML, "this is not = valid toml [")
        self.assertEqual(self.gen()[0], 2)
        put(self.tree, TOML, render_layout_toml([]))
        self.assertEqual(self.gen()[0], 2)

    def test_crlf_copy_is_outdated_and_named(self):
        text = self.doc_bytes().decode("utf-8").replace("\n", "\r\n")
        (self.tree / DOC).write_bytes(text.encode("utf-8"))
        code, out, _err = self.gen("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("OUTDATED docs/architecture.md", out)
        self.assertIn("line endings", out)
        # write mode reads CRLF and writes LF
        self.assertEqual(self.gen()[0], 0)
        self.assertNotIn(b"\r", self.doc_bytes())
        self.assertEqual(self.gen("--check")[0], 0)

    def test_shuffled_rows_give_identical_bytes(self):
        stale = "# Fixture\n\n%s\n%s\n" % (MARKER_BEGIN, MARKER_END)
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        other_tree = Path(other.name)
        build_good_tree(other_tree)
        for tree, folders in ((self.tree, GOOD_FOLDERS), (other_tree, list(reversed(GOOD_FOLDERS)))):
            put(tree, DOC, stale)
            put(tree, TOML, render_layout_toml(folders))
            self.assertEqual(self.gen(tree=tree)[0], 0)
        self.assertEqual(self.doc_bytes(), self.doc_bytes(other_tree))

    def test_table_has_one_row_per_folder_and_the_root_first(self):
        rows = [ln for ln in self.doc_bytes().decode("utf-8").splitlines() if ln.startswith("| `")]
        self.assertEqual(len(rows), len(GOOD_FOLDERS))
        self.assertTrue(rows[0].startswith("| `.` |"), rows[0])
        paths = [ln.split("`")[1] for ln in rows]
        self.assertEqual(paths[1:], sorted(paths[1:], key=lambda p: p.encode("utf-8")))

    def test_an_interrupted_write_leaves_the_old_file_and_no_temporary_file(self):
        """The final step of the write fails: the old document stays byte for byte and no temp file is left."""
        from unittest import mock
        module = load_tool_module(GEN_PY, "oblfw_gen_write_under_test")
        target = self.tree / DOC
        before = target.read_bytes()
        names_before = sorted(p.name for p in target.parent.iterdir())
        with mock.patch.object(module.os, "replace", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                module.write_atomic(target, b"new text that must not arrive\n")
        self.assertEqual(target.read_bytes(), before)
        self.assertEqual(sorted(p.name for p in target.parent.iterdir()), names_before)

    def test_a_failed_write_is_exit_2_and_the_document_stays(self):
        from unittest import mock
        self.mutate(TOML, lambda t: t.replace("Architecture text.", "Changed text."))
        module = load_tool_module(GEN_PY, "oblfw_gen_main_under_test")
        before = self.doc_bytes()
        import contextlib
        import io
        err = io.StringIO()
        with mock.patch.object(module.os, "replace", side_effect=OSError("interrupted")), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = module.main(["--root", str(self.tree)])
        self.assertEqual(code, 2, err.getvalue())
        self.assertIn("cannot be written", err.getvalue())
        self.assertEqual(self.doc_bytes(), before)
        self.assertEqual([p.name for p in (self.tree / "docs").iterdir()], ["architecture.md"])

    def test_check_writes_nothing(self):
        self.mutate(TOML, lambda t: t.replace("Architecture text.", "Changed text."))
        before = self.doc_bytes()
        names_before = sorted(p.name for p in (self.tree / "docs").iterdir())
        self.assertEqual(self.gen("--check")[0], 1)
        self.assertEqual(self.doc_bytes(), before)
        self.assertEqual(sorted(p.name for p in (self.tree / "docs").iterdir()), names_before)

    def test_write_leaves_no_temporary_file(self):
        self.mutate(TOML, lambda t: t.replace("Architecture text.", "Changed text."))
        self.assertEqual(self.gen()[0], 0)
        self.assertEqual([p.name for p in (self.tree / "docs").iterdir()], ["architecture.md"])

    def test_a_limit_of_the_interpreter_ends_in_exit_2_with_one_line(self):
        module = load_tool_module(GEN_PY, "oblfw_gen_under_test")
        for exc in (RecursionError, MemoryError):
            with self.subTest(exc.__name__):
                code, out, err = main_that_hits_a_limit(module, module, "load_folders",
                                                        ["--root", str(self.tree), "--check"], exc)
                self.assertEqual(code, 2, (out, err))
                self.assertEqual(len(err.splitlines()), 1, err)
                self.assertTrue(err.startswith("gen_architecture: "), err)
                self.assertNotIn("Traceback", out + err)

    def test_repository_passes_check(self):
        code, out, err = run_tool(GEN_PY, REPO, "--check")
        self.assertEqual((code, out, err), (0, "", ""))


if __name__ == "__main__":
    unittest.main()
