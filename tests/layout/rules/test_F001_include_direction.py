# SPDX-License-Identifier: Apache-2.0
"""F001: the include direction follows the level table; every public header has one owner."""

import unittest

from _fixtures import LayoutCase, put_c


class F001Tests(LayoutCase):
    def test_F001_clean_tree(self):
        # the clean tree holds listed includes of every kind, an app with "*" and an engine
        # that includes a driver header it lists
        self.expect_clean()

    def test_F001_own_header_is_always_allowed(self):
        put_c(self.tree, "subsys/svc_b/svc_b.c", "#include <oblfw/svc_b.h>\n")
        self.expect_clean()

    def test_F001_driver_includes_the_header_of_a_service(self):
        put_c(self.tree, "drivers/radio/common/radio_common.c", "#include <oblfw/radio.h>\n#include <oblfw/svc_a.h>\n")
        line = self.expect_at("F001", "drivers/radio/common/radio_common.c", 3)
        self.assertIn("radio_common must not include svc_a (oblfw/svc_a.h)", line)

    def test_F001_role_includes_the_header_of_the_other_role(self):
        self.comp("role_y")["public_header"] = "role_y.h"
        put_c(self.tree, "include/oblfw/role_y.h", "#define OBLFW_ROLE_Y 1\n")
        self.write_table()
        self.expect_clean()
        put_c(self.tree, "roles/x/role_x.c", "#include <oblfw/engine.h>\n#include <oblfw/role_y.h>\n")
        line = self.expect_at("F001", "roles/x/role_x.c", 3)
        self.assertIn("role_x must not include role_y", line)

    def test_F001_service_includes_a_service_it_does_not_list(self):
        put_c(self.tree, "subsys/svc_b/svc_b.c", "#include <oblfw/svc_a.h>\n")
        self.expect_at("F001", "subsys/svc_b/svc_b.c", 2)

    def test_F001_service_includes_a_listed_service_after_the_table_lists_it(self):
        put_c(self.tree, "subsys/svc_b/svc_b.c", "#include <oblfw/svc_a.h>\n")
        self.comp("svc_b")["may_include"] = ["bus", "svc_a"]
        self.write_table()
        self.expect_clean()

    def test_F001_a_lower_header_still_needs_to_be_listed(self):
        put_c(self.tree, "subsys/svc_b/svc_b.c", "#include <oblfw/frame.h>\n")
        self.expect_at("F001", "subsys/svc_b/svc_b.c", 2)

    def test_F001_finding_is_made_in_a_public_header_of_the_owner(self):
        put_c(self.tree, "include/oblfw/svc_a.h", "#include <oblfw/svc_b.h>\n")
        self.expect_at("F001", "include/oblfw/svc_a.h", 2)

    def test_F001_include_of_a_header_that_no_component_claims(self):
        put_c(self.tree, "subsys/svc_a/svc_a.c", "#include <oblfw/ghost.h>\n")
        line = self.expect_at("F001", "subsys/svc_a/svc_a.c", 2)
        self.assertIn("public header oblfw/ghost.h is not claimed by any component", line)

    def test_F001_header_file_that_no_component_claims(self):
        put_c(self.tree, "include/oblfw/ghost.h", "#define GHOST 1\n")
        line = self.expect("F001", "include/oblfw/ghost.h")
        self.assertIn("not claimed", line)
        self.assertTrue(line.startswith("F001 include/oblfw/ghost.h: "), line)  # no line number: it names the file

    def test_F001_header_in_a_subfolder_of_the_public_folder_is_not_claimed(self):
        put_c(self.tree, "include/oblfw/sub/bus.h", "#define BUS 1\n")
        self.add_folder("include/oblfw/sub")
        self.write_table()
        self.expect("F001", "include/oblfw/sub/bus.h")

    def test_F001_boundary_frame_h_is_claimed_and_frame2_h_is_not(self):
        put_c(self.tree, "lib/frame/frame.c", "#include <oblfw/frame.h>\n")
        self.expect_clean()
        put_c(self.tree, "lib/frame/frame.c", "#include <oblfw/frame2.h>\n")
        self.expect_at("F001", "lib/frame/frame.c", 2)
        put_c(self.tree, "lib/frame/frame.c", "#include <oblfw/frame.h>\n")
        put_c(self.tree, "include/oblfw/frame2.h", "#define F2 1\n")
        self.expect("F001", "include/oblfw/frame2.h")

    def test_F001_two_components_claiming_one_header_exit_2(self):
        self.comp("bus")["public_header"] = "frame.h"
        self.write_table()
        out = self.expect_cannot_run()
        self.assertIn("frame.h", out)

    def test_F001_the_star_of_the_app_allows_every_public_header(self):
        names = ("frame", "radio", "bus", "svc_a", "svc_b", "engine")
        put_c(self.tree, "app/main.c", "".join("#include <oblfw/%s.h>\n" % n for n in names))
        self.expect_clean()
        self.comp("app")["may_include"] = ["engine"]
        self.write_table()
        self.expect("F001", "app/main.c")

    def test_F001_role_including_a_driver_header_is_left_to_F007(self):
        put_c(self.tree, "roles/x/role_x.c", "#include <oblfw/radio.h>\n")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertNotIn("F001", out)
        self.assertIn("F007", out)

    def test_F001_include_in_a_comment_or_string_is_not_checked(self):
        put_c(self.tree, "subsys/svc_b/svc_b.c",
              '/* #include <oblfw/svc_a.h> */\nconst char *s = "#include <oblfw/svc_a.h>";\n')
        self.expect_clean()

    def test_F001_include_inside_if_zero_still_counts(self):
        put_c(self.tree, "subsys/svc_b/svc_b.c", "#if 0\n#include <oblfw/svc_a.h>\n#endif\n")
        self.expect_at("F001", "subsys/svc_b/svc_b.c", 3)

    def test_F001_line_is_the_original_line_after_comments_and_crlf(self):
        text = "/* one\r\n two */\r\n// three \\\r\n four\r\n#include <oblfw/svc_a.h>\r\n"
        path = self.tree / "subsys/svc_b/svc_b.c"
        path.write_bytes(("/* SPDX-License-Identifier: Apache-2.0 */\r\n" + text).encode("utf-8"))
        self.expect_at("F001", "subsys/svc_b/svc_b.c", 6)


if __name__ == "__main__":
    unittest.main()
