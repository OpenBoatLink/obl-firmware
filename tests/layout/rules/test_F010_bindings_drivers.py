# SPDX-License-Identifier: Apache-2.0
"""F010: every obl, binding has a driver and a Kconfig symbol, and every obl driver has a binding."""

import tomllib
import unittest

from _fixtures import DRIVER_DIR, REPO, LayoutCase, add_driver, put_source

SOURCE = DRIVER_DIR + "/sx.c"
BINDING = "dts/bindings/radio/obl,sx.yaml"


class F010Tests(LayoutCase):
    def test_F010_clean_tree_is_vacuous_the_board_binding_needs_no_driver(self):
        self.assertTrue((self.tree / "dts/bindings/board/obl,board.yaml").is_file())
        self.expect_clean()

    def test_F010_binding_with_driver_and_kconfig_symbol_is_clean(self):
        add_driver(self)
        self.expect_clean()

    def test_F010_binding_without_a_driver(self):
        add_driver(self, define=False, kconfig=False, use=False)
        line = self.expect_only("F010", BINDING)
        self.assertEqual(line, "F010 %s: binding obl,sx has no driver (no DT_DRV_COMPAT) in any driver component"
                         % BINDING)

    def test_F010_binding_without_a_kconfig_symbol_in_the_driver_folder(self):
        add_driver(self, kconfig=False, use=False)
        line = self.expect_only("F010", BINDING)
        self.assertEqual(line, "F010 %s: binding obl,sx has no Kconfig symbol in the driver folder" % BINDING)

    def test_F010_a_kconfig_file_that_does_not_name_the_compatible_does_not_count(self):
        add_driver(self, kconfig=False, use=False)
        put_source(self.tree, DRIVER_DIR + "/Kconfig", "config OBLFW_RADIO_OTHER\n\tbool \"other\"\n")
        put_source(self.tree, DRIVER_DIR + "/CMakeLists.txt", "# CONFIG_OBLFW_RADIO_OTHER\nzephyr_library_sources_ifdef(CONFIG_OBLFW_RADIO_OTHER sx.c)\n")
        self.expect_only("F010", BINDING)

    def test_F010_a_compatible_only_in_a_comment_of_the_kconfig_file_does_not_count(self):
        add_driver(self, kconfig=False, use=False)
        put_source(self.tree, DRIVER_DIR + "/Kconfig", "# obl,sx\nconfig OBLFW_RADIO_SX\n\tbool \"x\"\n")
        put_source(self.tree, DRIVER_DIR + "/CMakeLists.txt", "zephyr_library_sources_ifdef(CONFIG_OBLFW_RADIO_SX sx.c)\n")
        self.expect_only("F010", BINDING)

    def test_F010_a_longer_compatible_does_not_serve_a_shorter_one(self):
        add_driver(self, kconfig=False, use=False)
        put_source(self.tree, DRIVER_DIR + "/Kconfig",
                   "DT_COMPAT_OBL_SXL := obl,sxl\n\nconfig OBLFW_RADIO_SXL\n\tbool \"sxl\"\n\tdepends on DT_HAS_OBL_SXL_ENABLED\n")
        put_source(self.tree, DRIVER_DIR + "/CMakeLists.txt", "zephyr_library_sources_ifdef(CONFIG_OBLFW_RADIO_SXL sx.c)\n")
        line = self.expect_only("F010", BINDING)
        self.assertIn("no Kconfig symbol", line)

    def test_F010_a_compatible_line_without_any_config_symbol_does_not_count(self):
        add_driver(self, kconfig=False, use=False)
        put_source(self.tree, DRIVER_DIR + "/Kconfig", "DT_COMPAT_OBL_SX := obl,sx\n")
        line = self.expect_only("F010", BINDING)
        self.assertIn("no Kconfig symbol", line)

    def test_F010_a_kconfig_file_of_another_folder_does_not_count(self):
        add_driver(self, kconfig=False, use=False)
        put_source(self.tree, "subsys/bus/Kconfig", "DT_COMPAT_OBL_SX := obl,sx\n")
        self.expect_only("F010", BINDING)

    def test_F010_driver_without_a_binding_names_the_source_line(self):
        add_driver(self, binding=False)
        line = self.expect_at("F010", SOURCE, 2)
        self.assertIn("driver compatible obl_sx has no binding", line)

    def test_F010_a_binding_whose_file_name_differs_does_not_serve_the_driver(self):
        add_driver(self, binding=False)
        self.add_folder("dts/bindings/radio")
        self.write_table()
        put_source(self.tree, "dts/bindings/radio/obl,other.yaml", 'compatible: "obl,other"\n')
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("F010 %s:2: driver compatible obl_sx has no binding" % SOURCE, out)
        self.assertIn("F010 dts/bindings/radio/obl,other.yaml: binding obl,other has no driver", out)

    def test_F010_hyphen_and_comma_become_underscores(self):
        add_driver(self, name="sx_two", compat="obl,sx-two")
        self.expect_clean()

    def test_F010_the_board_binding_is_checked_when_it_is_not_in_the_no_driver_list(self):
        self.extra = "\n[bindings]\nno_driver = []\n"
        self.write_table()
        line = self.expect_only("F010", "dts/bindings/board/obl,board.yaml")
        self.assertIn("binding obl,board has no driver", line)

    def test_F010_a_driver_for_a_compatible_of_another_vendor_needs_no_binding_here(self):
        put_source(self.tree, DRIVER_DIR + "/other.c", "#define DT_DRV_COMPAT vendor_other\n")
        self.expect_clean()

    def test_F010_a_define_in_a_comment_or_a_string_is_not_a_driver(self):
        put_source(self.tree, DRIVER_DIR + "/c.c",
                   "/* #define DT_DRV_COMPAT obl_ghost */\n// #define DT_DRV_COMPAT obl_ghost2\n"
                   "const char *s = \"#define DT_DRV_COMPAT obl_ghost3\";\n")
        self.expect_clean()

    def test_F010_a_define_below_a_service_is_not_a_driver(self):
        add_driver(self, define=False, kconfig=False, use=False)
        put_source(self.tree, "subsys/svc_b/x.c", "#define DT_DRV_COMPAT obl_sx\n")
        self.expect_only("F010", BINDING)

    def test_F010_a_driver_file_in_a_header_counts(self):
        add_driver(self, define=False)
        put_source(self.tree, DRIVER_DIR + "/sx.h", "#define DT_DRV_COMPAT obl_sx\n")
        self.expect_clean()

    def test_F010_two_drivers_and_two_bindings(self):
        add_driver(self)
        add_driver(self, name="sy", compat="obl,sy")
        put_source(self.tree, DRIVER_DIR + "/CMakeLists.txt",
                   "zephyr_library_sources_ifdef(CONFIG_OBLFW_RADIO_SX sx.c)\n"
                   "zephyr_library_sources_ifdef(CONFIG_OBLFW_RADIO_SY sy.c)\n")
        put_source(self.tree, DRIVER_DIR + "/Kconfig",
                   "DT_COMPAT_OBL_SX := obl,sx\nDT_COMPAT_OBL_SY := obl,sy\n"
                   "config OBLFW_RADIO_SX\n\tbool \"sx\"\nconfig OBLFW_RADIO_SY\n\tbool \"sy\"\n")
        self.expect_clean()
        (self.tree / "dts/bindings/radio/obl,sy.yaml").unlink()
        self.expect_at("F010", DRIVER_DIR + "/sy.c", 2)

    def test_F010_a_file_that_is_not_a_binding_name_is_ignored(self):
        self.add_folder("dts/bindings/radio")
        self.write_table()
        put_source(self.tree, "dts/bindings/radio/vendor,thing.yaml", 'compatible: "vendor,thing"\n')
        self.expect_clean()

    def test_F010_the_real_table_lists_the_board_binding_with_a_reason(self):
        text = (REPO / "tools" / "lint" / "layout.toml").read_text(encoding="utf-8")
        data = tomllib.loads(text)
        self.assertEqual(data["bindings"]["no_driver"], ["obl,board"])
        lines = text.splitlines()
        index = next(i for i, ln in enumerate(lines) if ln.startswith("no_driver"))
        self.assertIn("no driver", "\n".join(lines[max(0, index - 4):index]))


if __name__ == "__main__":
    unittest.main()
