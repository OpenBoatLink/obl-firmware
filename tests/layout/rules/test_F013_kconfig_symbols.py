# SPDX-License-Identifier: Apache-2.0
"""F013: every CONFIG_OBLFW_* symbol that is used is defined, and every defined one is used."""

import unittest

from _fixtures import LayoutCase, drop_roles, put_source

KCONFIG = "lib/frame/Kconfig"


class F013Tests(LayoutCase):
    def kconfig(self, text, rel=KCONFIG):
        put_source(self.tree, rel, text)

    def test_F013_clean_tree_defines_and_uses_the_role_symbols(self):
        self.expect_clean()

    def test_F013_a_tree_without_kconfig_and_without_symbols_is_clean(self):
        drop_roles(self)
        self.assertEqual(list(self.tree.rglob("Kconfig*")), [])
        self.expect_clean()

    def test_F013_symbol_used_in_c_but_not_defined(self):
        put_source(self.tree, "lib/frame/frame.c", "int a;\n#ifdef CONFIG_OBLFW_NOPE\nint b;\n#endif\n")
        line = self.expect_at("F013", "lib/frame/frame.c", 3)
        self.assertIn("CONFIG_OBLFW_NOPE is used but not defined", line)

    def test_F013_a_use_in_each_kind_of_file(self):
        cases = {
            "lib/frame/a.c": "int x = IS_ENABLED(CONFIG_OBLFW_NOPE);\n",
            "lib/frame/a.h": "#if CONFIG_OBLFW_NOPE\n#endif\n",
            "lib/frame/a.cmake": "if(CONFIG_OBLFW_NOPE)\nendif()\n",
            "lib/frame/CMakeLists.txt": "zephyr_library_sources_ifdef(CONFIG_OBLFW_NOPE frame.c)\n",
            "lib/frame/a.conf": "CONFIG_OBLFW_NOPE=y\n",
            "lib/frame/a.overlay": "#if CONFIG_OBLFW_NOPE\n#endif\n",
            "lib/frame/a_defconfig": "CONFIG_OBLFW_NOPE=y\n",
            "tests/unit/roles/x/t.c": "int y = CONFIG_OBLFW_NOPE;\n",
        }
        for rel, text in cases.items():
            with self.subTest(rel):
                put_source(self.tree, rel, text)
                self.expect_at("F013", rel, 2)
                (self.tree / rel).unlink()

    def test_F013_symbol_defined_but_never_used(self):
        self.kconfig("config OBLFW_LONELY\n\tbool \"lonely\"\n")
        line = self.expect_at("F013", KCONFIG, 2)
        self.assertEqual(line, "F013 %s:2: symbol OBLFW_LONELY is defined but never used" % KCONFIG)

    def test_F013_a_menuconfig_definition_counts(self):
        self.kconfig("menuconfig OBLFW_LONELY\n\tbool \"lonely\"\n")
        self.expect_at("F013", KCONFIG, 2)

    def test_F013_a_use_with_the_config_prefix_serves_a_definition(self):
        self.kconfig("config OBLFW_USED\n\tbool \"used\"\n")
        put_source(self.tree, "lib/frame/frame.c", "int a = CONFIG_OBLFW_USED;\n")
        self.expect_clean()

    def test_F013_a_name_in_another_symbols_kconfig_line_is_a_use(self):
        base = 'config OBLFW_BASE\n\tbool "base"\n\n'
        top = 'config OBLFW_TOP\n\tbool "top"\n'
        blocks = {
            "depends on": top + "\tdepends on OBLFW_BASE\n",
            "depends on with and": top + "\tdepends on ZEPHYR && OBLFW_BASE\n",
            "depends on negated": top + "\tdepends on !OBLFW_BASE\n",
            "select": top + "\tselect OBLFW_BASE\n",
            "imply": top + "\timply OBLFW_BASE\n",
            "default if": top + "\tdefault y if OBLFW_BASE\n",
            "if block": "if OBLFW_BASE\n" + top + "endif\n",
        }
        put_source(self.tree, "lib/frame/frame.c", "int a = CONFIG_OBLFW_TOP;\n")
        self.kconfig(base + top)
        self.expect_at("F013", KCONFIG, 2)  # control: with no line naming it, the base symbol is unused
        for label, block in blocks.items():
            with self.subTest(label):
                self.kconfig(base + block)
                self.expect_clean()

    def test_F013_the_symbols_own_definition_is_not_a_use(self):
        self.kconfig("config OBLFW_ALONE\n\tbool \"alone\"\n\tdefault y\n")
        self.expect_at("F013", KCONFIG, 2)

    def test_F013_a_name_in_a_kconfig_line_that_is_not_defined(self):
        self.kconfig("config OBLFW_TOP\n\tbool \"top\"\n\tselect OBLFW_MISSING\n")
        put_source(self.tree, "lib/frame/frame.c", "int a = CONFIG_OBLFW_TOP;\n")
        line = self.expect_at("F013", KCONFIG, 4)
        self.assertIn("CONFIG_OBLFW_MISSING is used but not defined", line)

    def test_F013_other_prefixes_do_not_match(self):
        put_source(self.tree, "lib/frame/a.conf", "CONFIG_OBL=y\nCONFIG_OBL_LAYER_X=y\nCONFIG_OBLX_FOO=y\nCONFIG_BOARD_X=y\n")
        put_source(self.tree, "lib/frame/frame.c", "int a = CONFIG_OBL;\nint b = CONFIG_OBL_LAYER_X;\n")
        self.expect_clean()

    def test_F013_a_symbol_in_a_comment_is_not_a_use(self):
        put_source(self.tree, "lib/frame/frame.c", "/* CONFIG_OBLFW_NOPE */\n// CONFIG_OBLFW_NOPE\nconst char *s = \"CONFIG_OBLFW_NOPE\";\n")
        put_source(self.tree, "lib/frame/a.cmake", "# CONFIG_OBLFW_NOPE\nmessage(\"x\") # CONFIG_OBLFW_NOPE\n")
        put_source(self.tree, "lib/frame/a.conf", "# CONFIG_OBLFW_NOPE is not set\n")
        self.expect_clean()

    def test_F013_a_defined_symbol_that_appears_only_in_a_comment_is_unused(self):
        self.kconfig("config OBLFW_LONELY\n\tbool \"lonely\"\n")
        put_source(self.tree, "lib/frame/frame.c", "/* CONFIG_OBLFW_LONELY */\nint a;\n")
        put_source(self.tree, "lib/frame/a.cmake", "# CONFIG_OBLFW_LONELY\n")
        self.expect_at("F013", KCONFIG, 2)

    def test_F013_a_config_line_in_help_text_is_not_a_definition(self):
        self.kconfig("config OBLFW_REAL\n\tbool \"real\"\n\thelp\n\t  config OBLFW_FAKE is a word here\n\n"
                     "config OBLFW_TWO\n\tbool \"two\"\n")
        put_source(self.tree, "lib/frame/frame.c", "int a = CONFIG_OBLFW_REAL + CONFIG_OBLFW_TWO;\nint b = CONFIG_OBLFW_FAKE;\n")
        line = self.expect_at("F013", "lib/frame/frame.c", 3)
        self.assertIn("CONFIG_OBLFW_FAKE is used but not defined", line)

    def test_F013_a_partial_name_before_a_token_paste_is_not_a_symbol(self):
        put_source(self.tree, "lib/frame/frame.c", "#define ROLE(x) CONFIG_OBLFW_ROLE_##x\nint a;\n")
        self.expect_clean()

    def test_F013_the_prefix_comes_from_layout_toml(self):
        self.extra = '\n[kconfig]\nprefix = "ZZ_"\n'
        self.write_table()
        put_source(self.tree, "lib/frame/frame.c", "int a = CONFIG_ZZ_NOPE + CONFIG_OBLFW_NOT_CHECKED;\n")
        line = self.expect_at("F013", "lib/frame/frame.c", 2)
        self.assertIn("CONFIG_ZZ_NOPE is used but not defined", line)
        self.assertNotIn("OBLFW_NOT_CHECKED", self.run_check()[1])

    def test_F013_every_use_is_reported_with_its_own_line(self):
        put_source(self.tree, "lib/frame/frame.c", "int a = CONFIG_OBLFW_A;\nint b = CONFIG_OBLFW_B;\nint c = CONFIG_OBLFW_A;\n")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertEqual([ln for ln in out.splitlines() if ln.startswith("F013 ")],
                         ["F013 lib/frame/frame.c:2: CONFIG_OBLFW_A is used but not defined",
                          "F013 lib/frame/frame.c:3: CONFIG_OBLFW_B is used but not defined",
                          "F013 lib/frame/frame.c:4: CONFIG_OBLFW_A is used but not defined"])

    def test_F013_a_symbol_defined_twice_is_reported_once_when_unused(self):
        self.kconfig("config OBLFW_TWICE\n\tbool \"a\"\n")
        self.kconfig("config OBLFW_TWICE\n\tdefault y\n", rel="lib/frame/Kconfig.more")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertEqual(len([ln for ln in out.splitlines() if ln.startswith("F013 ")]), 1, out)


if __name__ == "__main__":
    unittest.main()
