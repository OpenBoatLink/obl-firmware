# SPDX-License-Identifier: Apache-2.0
"""F006: obl-core headers only where the component table allows them (engine, ports, caps, roles)."""

import unittest

from _fixtures import GOOD_SOURCES, LayoutCase, put_c, put_source


class F006Tests(LayoutCase):
    def test_F006_clean_tree(self):
        # engine, both roles and the app include obl/base.h in the clean tree
        self.expect_clean()

    def test_F006_service_includes_an_obl_core_header(self):
        put_c(self.tree, "subsys/svc_a/svc_a.c", "#include <oblfw/svc_a.h>\n#include <obl/base.h>\n")
        line = self.expect_at("F006", "subsys/svc_a/svc_a.c", 3)
        self.assertIn("obl/base.h is an obl-core header; component svc_a may not include it", line)

    def test_F006_other_kinds_that_may_not_include_it(self):
        for rel in ("subsys/bus/bus.c", "drivers/radio/chipx/chipx.c", "drivers/radio/common/radio_common.c"):
            with self.subTest(rel):
                put_c(self.tree, rel, "#include <obl/air/frame.h>\n")
                self.expect_at("F006", rel, 2)
                put_source(self.tree, rel, GOOD_SOURCES[rel])

    def test_F006_public_header_of_a_service_is_checked(self):
        put_c(self.tree, "include/oblfw/svc_b.h", "#include <obl/base.h>\n")
        self.expect_at("F006", "include/oblfw/svc_b.h", 2)

    def test_F006_engine_and_a_role_may_include_it(self):
        put_c(self.tree, "subsys/engine/engine.c", "#include <obl/base.h>\n#include <obl/node.h>\n")
        put_c(self.tree, "roles/y/role_y.c", "#include <obl/base.h>\n")
        self.expect_clean()

    def test_F006_app_may_include_it_only_because_its_row_says_so(self):
        put_c(self.tree, "app/main.c", "#include <obl/base.h>\n")
        self.expect_clean()
        self.comp("app")["allow_obl_core"] = False
        self.write_table()
        self.expect_at("F006", "app/main.c", 2)

    def test_F006_role_listed_without_the_allowance_is_a_finding(self):
        self.comp("role_x")["allow_obl_core"] = False
        self.write_table()
        self.expect_at("F006", "roles/x/role_x.c", 2)

    def test_F006_c_library_and_zephyr_headers_are_not_obl_core_headers(self):
        put_c(self.tree, "subsys/svc_a/svc_a.c",
              "#include <stdint.h>\n#include <zephyr/kernel.h>\n#include <oblfw/svc_a.h>\n#include <oblfw/bus.h>\n")
        self.expect_clean()

    def test_F006_near_miss_names_that_only_start_like_the_prefix(self):
        put_c(self.tree, "subsys/svc_a/svc_a.c", "#include <oblx/base.h>\n#include <obl_base.h>\n#include <oblfw/bus.h>\n")
        code, out = self.run_check()
        self.assertNotIn("F006", out)

    def test_F006_obl_core_include_in_a_plain_file_is_left_to_F005(self):
        put_c(self.tree, "lib/frame/frame.c", "#include <obl/base.h>\n")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertNotIn("F006", out)
        self.assertIn("F005", out)

    def test_F006_include_in_a_comment_or_string_is_not_checked(self):
        put_c(self.tree, "subsys/svc_a/svc_a.c", '/* #include <obl/base.h> */\nconst char *s = "<obl/base.h>";\n')
        self.expect_clean()

    def test_F000_allowance_on_a_service_needs_a_written_reason(self):
        self.comp("svc_a")["allow_obl_core"] = True
        self.write_table()
        out = self.expect_cannot_run()
        self.assertIn("svc_a", out)
        self.assertIn("obl_core_reason", out)
        self.comp("svc_a")["obl_core_reason"] = "   "
        self.write_table()
        self.expect_cannot_run()
        self.comp("svc_a")["obl_core_reason"] = "A reason that is written down."
        self.write_table()
        put_c(self.tree, "subsys/svc_a/svc_a.c", "#include <obl/base.h>\n")
        self.expect_clean()

    def test_F000_allowance_on_a_glue_or_role_needs_no_reason(self):
        self.assertNotIn("obl_core_reason", self.comp("engine"))
        self.expect_clean()


if __name__ == "__main__":
    unittest.main()
