# SPDX-License-Identifier: Apache-2.0
"""F015: boards/ and dts/ hold no C or C++ code."""

import tomllib
import unittest

from _fixtures import REPO, LayoutCase, put, put_source

BOARD = "boards/lilygo/t_beam_1w"
BINDINGS = "dts/bindings/board"


class F015Tests(LayoutCase):
    def test_F015_clean_tree(self):
        self.expect_clean()

    def test_F015_every_c_extension_below_boards_is_a_finding(self):
        for ext in (".c", ".h", ".cc", ".cpp", ".hpp", ".S"):
            with self.subTest(ext):
                rel = "%s/hello%s" % (BOARD, ext)
                put_source(self.tree, rel, "")
                line = self.expect_only("F015", rel)
                self.assertEqual(line, "F015 %s: C code below boards or dts" % rel)
                (self.tree / rel).unlink()

    def test_F015_every_c_extension_below_dts_is_a_finding(self):
        for ext in (".c", ".h", ".cc", ".cpp", ".hpp", ".S"):
            with self.subTest(ext):
                rel = "%s/driver%s" % (BINDINGS, ext)
                put_source(self.tree, rel, "")
                self.expect_only("F015", rel)
                (self.tree / rel).unlink()

    def test_F015_any_depth_is_checked(self):
        rel = "boards/acme/deep/er/x.c"
        put_source(self.tree, rel, "")
        self.add_folder("boards/acme/deep/er")
        self.write_table()
        self.expect_only("F015", rel)

    def test_F015_devicetree_binding_cmake_and_kconfig_files_are_clean(self):
        put_source(self.tree, BOARD + "/extra.dtsi", "")
        put_source(self.tree, BOARD + "/extra.overlay", "")
        put_source(self.tree, BOARD + "/more.yaml", "")
        put_source(self.tree, BOARD + "/more.cmake", "")
        put_source(self.tree, BOARD + "/Kconfig", "config BOARD_X\n\tbool\n")
        put_source(self.tree, BOARD + "/x_defconfig", "CONFIG_X=y\n")
        self.expect_clean()

    def test_F015_a_c_file_in_another_folder_is_not_an_F015_finding(self):
        put_source(self.tree, "lib/frame/extra.c", "int oblfw_extra(void) { return 1; }\n")
        put_source(self.tree, "tools/lint/helper.c", "")
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_F015_a_name_that_only_contains_the_extension_is_clean(self):
        put(self.tree, BOARD + "/notes.c.txt", "text\n")
        put(self.tree, BOARD + "/readme.h.md", "text\n")
        self.expect_clean()

    def test_F015_the_roots_come_from_layout_toml(self):
        self.extra = '\n[limits]\nno_c_roots = ["docs"]\n'
        self.write_table()
        put_source(self.tree, BOARD + "/hello.c", "")
        self.expect_clean()
        put_source(self.tree, "docs/hello.c", "")
        self.expect_only("F015", "docs/hello.c")

    def test_F015_the_real_table_names_boards_and_dts(self):
        data = tomllib.loads((REPO / "tools" / "lint" / "layout.toml").read_text(encoding="utf-8"))
        self.assertEqual(data["limits"]["no_c_roots"], ["boards", "dts"])
        self.assertEqual(data["limits"]["c_extensions"], [".c", ".h", ".cc", ".cpp", ".hpp", ".S"])


if __name__ == "__main__":
    unittest.main()
