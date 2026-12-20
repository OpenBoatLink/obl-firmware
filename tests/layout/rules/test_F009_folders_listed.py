# SPDX-License-Identifier: Apache-2.0
"""F009: every folder with files is listed, every listed folder exists and holds a file."""

import unittest

from _fixtures import LayoutCase, put


def add_row(path, purpose="Extra folder."):
    """Return a function that appends one [[folder]] row to a layout.toml text."""
    def fn(text):
        return text + '\n[[folder]]\npath = "%s"\npurpose = "%s"\n' % (path, purpose)
    return fn


class F009Tests(LayoutCase):
    def test_F009_clean_tree(self):
        self.expect_clean()

    def test_F009_unlisted_folder_with_file(self):
        put(self.tree, "extra/file.txt", "x")
        line = self.expect("F009", "extra")
        self.assertIn("not listed", line)

    def test_F009_unlisted_nested_folder_with_file(self):
        put(self.tree, "tools/lint/deeper/file.txt", "x")
        self.expect("F009", "tools/lint/deeper")

    def test_F009_listed_folder_does_not_exist(self):
        self.mutate("tools/lint/layout.toml", add_row("ghost"))
        line = self.expect("F009", "ghost")
        self.assertIn("missing or holds no file", line)

    def test_F009_listed_folder_holds_no_file(self):
        (self.tree / "empty").mkdir()
        self.mutate("tools/lint/layout.toml", add_row("empty"))
        line = self.expect("F009", "empty")
        self.assertIn("missing or holds no file", line)

    def test_F009_listed_folder_holds_only_a_subfolder(self):
        put(self.tree, "parent/child/file.txt", "x")
        self.mutate("tools/lint/layout.toml", add_row("parent"))
        self.mutate("tools/lint/layout.toml", add_row("parent/child"))
        self.expect("F009", "parent")

    def test_F009_empty_purpose(self):
        put(self.tree, "extra/file.txt", "x")
        self.mutate("tools/lint/layout.toml", add_row("extra", ""))
        line = self.expect("F009", "extra")
        self.assertIn("purpose is missing or not one line", line)

    def test_F009_missing_purpose_key(self):
        put(self.tree, "extra/file.txt", "x")
        self.mutate("tools/lint/layout.toml", lambda t: t + '\n[[folder]]\npath = "extra"\n')
        line = self.expect("F009", "extra")
        self.assertIn("purpose is missing or not one line", line)

    def test_F009_purpose_with_pipe(self):
        put(self.tree, "extra/file.txt", "x")
        self.mutate("tools/lint/layout.toml", add_row("extra", "one | two"))
        line = self.expect("F009", "extra")
        self.assertIn("purpose is missing or not one line", line)

    def test_F009_purpose_over_160_characters(self):
        put(self.tree, "extra/file.txt", "x")
        self.mutate("tools/lint/layout.toml", add_row("extra", "x" * 161))
        self.expect("F009", "extra")

    def test_F009_purpose_with_line_break(self):
        put(self.tree, "extra/file.txt", "x")
        self.mutate("tools/lint/layout.toml", add_row("extra", "first\\nsecond"))
        self.expect("F009", "extra")

    def test_F009_purpose_of_160_characters_is_accepted(self):
        put(self.tree, "extra/file.txt", "x")
        self.mutate("tools/lint/layout.toml", add_row("extra", "x" * 160))
        self.expect_clean()

    def test_F009_path_listed_twice(self):
        self.mutate("tools/lint/layout.toml", add_row("tools/lint"))
        line = self.expect("F009", "tools/lint")
        self.assertIn("listed twice", line)

    def test_F009_skipped_folder_names_raise_no_finding(self):
        put(self.tree, "build/out.bin", "x")
        put(self.tree, "tools/__pycache__/m.pyc", "x")
        put(self.tree, "build-wio/out.bin", "x")
        put(self.tree, "twister-out-1/log.txt", "x")
        put(self.tree, ".planning/notes.md", "x")
        self.expect_clean()


if __name__ == "__main__":
    unittest.main()
