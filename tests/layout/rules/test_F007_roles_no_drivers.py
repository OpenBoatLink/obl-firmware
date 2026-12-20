# SPDX-License-Identifier: Apache-2.0
"""F007: a role includes no driver interface and no Zephyr driver header."""

import unittest

from _fixtures import LayoutCase, put_c


class F007Tests(LayoutCase):
    def test_F007_clean_tree(self):
        self.expect_clean()

    def test_F007_role_includes_the_public_header_of_a_driver(self):
        put_c(self.tree, "roles/x/role_x.c", "#include <oblfw/engine.h>\n#include <oblfw/radio.h>\n")
        line = self.expect_only("F007", "roles/x/role_x.c", 3)
        self.assertIn("role includes driver interface oblfw/radio.h", line)

    def test_F007_role_includes_a_zephyr_driver_header(self):
        put_c(self.tree, "roles/y/role_y.c", "#include <zephyr/drivers/gpio.h>\n")
        self.expect_only("F007", "roles/y/role_y.c", 2)

    def test_F007_still_fires_when_the_table_lists_the_driver_for_the_role(self):
        self.comp("role_x")["may_include"] = ["engine", "bus", "svc_a", "radio_common"]
        self.write_table()
        put_c(self.tree, "roles/x/role_x.c", "#include <oblfw/radio.h>\n")
        self.expect_only("F007", "roles/x/role_x.c", 2)

    def test_F007_role_includes_a_service_header_it_lists(self):
        put_c(self.tree, "roles/x/role_x.c", "#include <oblfw/svc_a.h>\n#include <oblfw/bus.h>\n#include <oblfw/engine.h>\n")
        self.expect_clean()

    def test_F007_service_includes_a_driver_header_without_an_F007_finding(self):
        put_c(self.tree, "subsys/svc_a/svc_a.c", "#include <oblfw/radio.h>\n")
        self.expect_clean()
        put_c(self.tree, "subsys/svc_a/svc_a.c", "#include <zephyr/drivers/gpio.h>\n")
        self.expect_clean()

    def test_F007_app_and_engine_may_include_a_driver_header(self):
        put_c(self.tree, "app/main.c", "#include <oblfw/radio.h>\n")
        put_c(self.tree, "subsys/engine/engine.c", "#include <oblfw/radio.h>\n")
        self.expect_clean()

    def test_F007_role_includes_other_zephyr_headers(self):
        put_c(self.tree, "roles/x/role_x.c", "#include <zephyr/kernel.h>\n#include <zephyr/drivers.h>\n#include <zephyr/sys/util.h>\n")
        self.expect_clean()

    def test_F007_public_header_of_a_role_is_checked(self):
        self.comp("role_x")["public_header"] = "role_x.h"
        put_c(self.tree, "include/oblfw/role_x.h", "#include <oblfw/radio.h>\n")
        self.write_table()
        self.expect_only("F007", "include/oblfw/role_x.h", 2)

    def test_F007_include_in_a_comment_or_string_is_not_checked(self):
        put_c(self.tree, "roles/x/role_x.c",
              '/* #include <oblfw/radio.h> */\n// #include <zephyr/drivers/gpio.h>\nconst char *s = "<oblfw/radio.h>";\n')
        self.expect_clean()


if __name__ == "__main__":
    unittest.main()
