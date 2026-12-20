# SPDX-License-Identifier: Apache-2.0
"""F014: a folder holds at most 20 source files (direct children of the listed source types only)."""

import tomllib
import unittest

from _fixtures import REPO, LayoutCase, fill, put, put_source

FOLDER = "tools/extra"
SOURCE_EXTS = (".c", ".h", ".py", ".cmake", ".dts", ".dtsi", ".overlay")


class F014Tests(LayoutCase):
    def put_files(self, folder, count, ext=".py"):
        """Write count tagged files into folder and list the folder in the table when it is not listed."""
        if folder not in [path for path, _purpose in self.folders]:
            self.add_folder(folder)
            self.write_table()
        fill(self.tree, folder, count, ext)

    def test_F014_19_source_files_are_clean(self):
        self.put_files(FOLDER, 19)
        self.put_files(FOLDER + "/sub", 1)
        self.expect_clean()

    def test_F014_exactly_20_source_files_are_clean(self):
        self.put_files(FOLDER, 20)
        self.put_files(FOLDER + "/sub", 1)
        self.expect_clean()

    def test_F014_21_source_files_are_a_finding_that_names_folder_and_count(self):
        self.put_files(FOLDER, 21)
        self.put_files(FOLDER + "/sub", 1)
        line = self.expect_only("F014", FOLDER)
        self.assertEqual(line, "F014 %s: 21 source files, at most 20 allowed" % FOLDER)

    def test_F014_files_of_other_types_do_not_count(self):
        self.put_files(FOLDER, 20)
        for number in range(1, 8):
            put(self.tree, "%s/note%d.md" % (FOLDER, number), "text\n")
            put(self.tree, "%s/data%d.txt" % (FOLDER, number), "text\n")
            put_source(self.tree, "%s/cfg%d.toml" % (FOLDER, number), "a = 1\n")
        self.expect_clean()

    def test_F014_files_of_a_subfolder_do_not_count(self):
        self.put_files(FOLDER, 20)
        self.put_files(FOLDER + "/sub", 20)
        self.expect_clean()

    def test_F014_each_listed_extension_counts(self):
        for ext in SOURCE_EXTS:
            with self.subTest(ext):
                folder = self.tree / FOLDER
                for item in list(folder.glob("*")):
                    if item.is_file():
                        item.unlink()
                self.put_files(FOLDER, 20)
                self.expect_clean()
                put_source(self.tree, FOLDER + "/extra" + ext, "")
                self.expect_only("F014", FOLDER)

    def test_F014_extension_is_matched_without_regard_to_letter_case(self):
        self.put_files(FOLDER, 20)
        put_source(self.tree, FOLDER + "/UPPER.PY", "")
        self.expect_only("F014", FOLDER)

    def test_F014_a_skipped_folder_is_not_counted(self):
        fill(self.tree, FOLDER + "/build", 25)
        self.expect_clean()

    def test_F014_the_root_folder_is_named_with_a_dot(self):
        self.put_files(".", 21)
        line = self.expect_only("F014", ".")
        self.assertEqual(line, "F014 .: 21 source files, at most 20 allowed")

    def test_F014_the_limit_comes_from_layout_toml(self):
        self.extra = "\n[limits]\nmax_source_files = 7\n"
        self.write_table()
        self.put_files(FOLDER, 7)
        self.expect_clean()
        self.put_files(FOLDER, 8)
        line = self.expect_only("F014", FOLDER)
        self.assertIn("8 source files, at most 7 allowed", line)

    def test_F014_the_extension_list_comes_from_layout_toml(self):
        self.extra = '\n[limits]\nmax_source_files = 2\nsource_extensions = [".zz"]\n'
        self.write_table()
        self.put_files(FOLDER, 3, ext=".py")
        self.expect_clean()
        self.put_files(FOLDER, 3, ext=".zz")
        self.expect_only("F014", FOLDER)

    def test_F014_a_limit_that_is_not_a_whole_number_exits_2(self):
        for bad in ('"20"', "0", "-1", "true", "2.5"):
            with self.subTest(bad):
                self.extra = "\n[limits]\nmax_source_files = %s\n" % bad
                self.write_table()
                self.expect_cannot_run()

    def test_F014_the_real_table_sets_limit_and_extensions(self):
        data = tomllib.loads((REPO / "tools" / "lint" / "layout.toml").read_text(encoding="utf-8"))
        self.assertEqual(data["limits"]["max_source_files"], 20)
        self.assertEqual(data["limits"]["source_extensions"], list(SOURCE_EXTS))


if __name__ == "__main__":
    unittest.main()
