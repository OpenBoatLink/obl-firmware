# SPDX-License-Identifier: Apache-2.0
"""F011: every role folder registers itself, has its Kconfig symbol and a test folder."""

import shutil
import unittest

from _fixtures import LayoutCase, component, drop_roles, put_source

ROLE = "roles/x"


class F011Tests(LayoutCase):
    def test_F011_clean_tree(self):
        self.expect_clean()

    def test_F011_a_tree_without_a_role_is_clean(self):
        drop_roles(self)
        self.expect_clean()

    def test_F011_role_that_does_not_register_itself(self):
        (self.tree / ROLE / "register.c").unlink()
        line = self.expect_only("F011", ROLE)
        self.assertEqual(line, "F011 roles/x: role does not register itself (no OBLFW_ROLE_REGISTER)")

    def test_F011_the_register_macro_in_a_comment_or_a_string_does_not_count(self):
        put_source(self.tree, ROLE + "/register.c",
                   "/* OBLFW_ROLE_REGISTER(role_x); */\n// OBLFW_ROLE_REGISTER(role_x);\n"
                   "const char *s = \"OBLFW_ROLE_REGISTER(role_x)\";\n")
        self.expect_only("F011", ROLE)

    def test_F011_the_register_macro_in_a_header_does_not_count(self):
        (self.tree / ROLE / "register.c").unlink()
        put_source(self.tree, ROLE + "/register.h", "OBLFW_ROLE_REGISTER(role_x);\n")
        self.expect_only("F011", ROLE)

    def test_F011_the_register_macro_of_another_role_does_not_count(self):
        put_source(self.tree, ROLE + "/register.c", "int unused_x;\n")
        self.expect_only("F011", ROLE)
        self.assertTrue((self.tree / "roles/y/register.c").is_file())

    def test_F011_a_longer_macro_name_is_not_the_macro(self):
        put_source(self.tree, ROLE + "/register.c", "MY_OBLFW_ROLE_REGISTER(role_x);\nOBLFW_ROLE_REGISTER_ALL(1);\n")
        self.expect_only("F011", ROLE)

    def test_F011_role_without_its_kconfig_symbol(self):
        put_source(self.tree, ROLE + "/Kconfig", "config OBLFW_OTHER\n\tbool \"other\"\n")
        put_source(self.tree, ROLE + "/CMakeLists.txt", "zephyr_library_sources_ifdef(CONFIG_OBLFW_OTHER register.c)\n")
        line = self.expect_only("F011", ROLE)
        self.assertEqual(line, "F011 roles/x: no Kconfig symbol CONFIG_OBLFW_ROLE_X")

    def test_F011_role_without_a_kconfig_file(self):
        (self.tree / ROLE / "Kconfig").unlink()
        put_source(self.tree, ROLE + "/CMakeLists.txt", "# nothing\n")
        self.expect_only("F011", ROLE)

    def test_F011_menuconfig_and_a_kconfig_file_with_a_suffix_count(self):
        (self.tree / ROLE / "Kconfig").unlink()
        put_source(self.tree, ROLE + "/Kconfig.x", "menuconfig OBLFW_ROLE_X\n\tbool \"Role x\"\n")
        self.expect_clean()

    def test_F011_the_symbol_of_another_role_or_in_help_text_does_not_count(self):
        put_source(self.tree, ROLE + "/Kconfig",
                   "config OBLFW_ROLE_Y_SIDE\n\tbool \"side\"\n\thelp\n\t  config OBLFW_ROLE_X is described here\n")
        put_source(self.tree, ROLE + "/CMakeLists.txt", "zephyr_library_sources_ifdef(CONFIG_OBLFW_ROLE_Y_SIDE register.c)\n"
                   "# CONFIG_OBLFW_ROLE_X\n")
        self.expect_only("F011", ROLE)

    def test_F011_role_without_a_test_folder(self):
        shutil.rmtree(self.tree / "tests/unit/roles/x")
        self.folders = [f for f in self.folders if f[0] != "tests/unit/roles/x"]
        self.write_table()
        line = self.expect_only("F011", ROLE)
        self.assertEqual(line, "F011 roles/x: no test folder tests/unit/roles/x")

    def test_F011_a_test_file_in_a_subfolder_counts(self):
        shutil.rmtree(self.tree / "tests/unit/roles/x")
        put_source(self.tree, "tests/unit/roles/x/deep/test_x.c", "int t;\n")
        self.folders = [f for f in self.folders if f[0] != "tests/unit/roles/x"] + [("tests/unit/roles/x/deep", "Deep.")]
        self.write_table()
        self.expect_clean()

    def test_F011_every_missing_part_is_its_own_finding(self):
        (self.tree / ROLE / "register.c").unlink()
        (self.tree / ROLE / "Kconfig").unlink()
        put_source(self.tree, ROLE + "/CMakeLists.txt", "# nothing\n")
        shutil.rmtree(self.tree / "tests/unit/roles/x")
        self.folders = [f for f in self.folders if f[0] != "tests/unit/roles/x"]
        self.write_table()
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        found = [ln for ln in out.splitlines() if ln.startswith("F011 ")]
        self.assertEqual(found, ["F011 roles/x: no Kconfig symbol CONFIG_OBLFW_ROLE_X",
                                 "F011 roles/x: no test folder tests/unit/roles/x",
                                 "F011 roles/x: role does not register itself (no OBLFW_ROLE_REGISTER)"])

    def test_F011_the_names_come_from_layout_toml(self):
        self.extra = ('\n[roles]\nregister_macro = "MY_REGISTER"\nkconfig_prefix = "MY_ROLE_"\n'
                      'test_dir = "tests/other"\n')
        self.write_table()
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        for rule_line in ("F011 roles/x: role does not register itself (no MY_REGISTER)",
                          "F011 roles/x: no Kconfig symbol CONFIG_MY_ROLE_X",
                          "F011 roles/x: no test folder tests/other/x"):
            self.assertIn(rule_line, out)

    def test_F011_a_role_is_found_by_its_kind_not_by_its_folder(self):
        # a component of kind role at another path is a role as well
        put_source(self.tree, "roles/z/z.c", "int oblfw_z(void) { return 1; }\n")
        self.components.append(component("role_z", "roles/z", 6, "role", "", ["engine"], allow_obl_core=True))
        self.add_folder("roles/z")
        self.write_table()
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertEqual(len([ln for ln in out.splitlines() if ln.startswith("F011 roles/z:")]), 3, out)


if __name__ == "__main__":
    unittest.main()
