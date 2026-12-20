# SPDX-License-Identifier: Apache-2.0
"""F008: a quoted include stays in its folder; private headers are not named from outside."""

import unittest

from _fixtures import LayoutCase, put_c


class F008Tests(LayoutCase):
    def test_F008_clean_tree_with_a_shared_include(self):
        # the clean tree holds a quoted include from chipx into radio_common (share_with)
        self.expect_clean()

    def test_F008_quoted_include_of_a_file_in_the_own_folder(self):
        put_c(self.tree, "subsys/svc_b/priv.h", "#define PRIV 1\n")
        put_c(self.tree, "subsys/svc_b/svc_b.c", '#include "priv.h"\n#include <oblfw/svc_b.h>\n')
        self.expect_clean()

    def test_F008_quoted_include_of_a_file_in_a_subfolder_of_the_own_folder(self):
        put_c(self.tree, "subsys/svc_b/impl/deep.h", "#define DEEP 1\n")
        put_c(self.tree, "subsys/svc_b/svc_b.c", '#include "impl/deep.h"\n')
        self.add_folder("subsys/svc_b/impl")
        self.write_table()
        self.expect_clean()

    def test_F008_quoted_include_that_climbs_out_of_the_folder(self):
        put_c(self.tree, "subsys/svc_a/priv.h", "#define PRIV 1\n")
        put_c(self.tree, "subsys/svc_b/svc_b.c", '#include <oblfw/svc_b.h>\n#include "../svc_a/priv.h"\n')
        line = self.expect_at("F008", "subsys/svc_b/svc_b.c", 3)
        self.assertIn('quoted include "../svc_a/priv.h" leaves the folder of component svc_b', line)

    def test_F008_climbing_out_is_a_finding_even_when_the_target_is_missing(self):
        put_c(self.tree, "subsys/svc_b/svc_b.c", '#include "../../nowhere/x.h"\n')
        line = self.expect_at("F008", "subsys/svc_b/svc_b.c", 2)
        self.assertIn("leaves the folder of component svc_b", line)

    def test_F008_climbing_out_and_back_in_is_clean(self):
        put_c(self.tree, "subsys/svc_b/priv.h", "#define PRIV 1\n")
        put_c(self.tree, "subsys/svc_b/svc_b.c", '#include "../svc_b/priv.h"\n')
        self.expect_clean()

    def test_F008_quoted_include_names_a_file_of_another_component_from_the_repository_root(self):
        put_c(self.tree, "subsys/svc_a/priv.h", "#define PRIV 1\n")
        put_c(self.tree, "subsys/svc_b/svc_b.c", '#include "subsys/svc_a/priv.h"\n')
        line = self.expect_at("F008", "subsys/svc_b/svc_b.c", 2)
        self.assertIn("leaves the folder of component svc_b", line)

    def test_F008_quoted_include_that_does_not_resolve(self):
        put_c(self.tree, "subsys/svc_b/svc_b.c", '#include "missing.h"\n')
        line = self.expect_at("F008", "subsys/svc_b/svc_b.c", 2)
        self.assertIn('quoted include "missing.h" does not resolve', line)

    def test_F008_wrong_letter_case_does_not_resolve_on_any_system(self):
        put_c(self.tree, "subsys/svc_b/priv.h", "#define PRIV 1\n")
        put_c(self.tree, "subsys/svc_b/svc_b.c", '#include "Priv.h"\n')
        self.expect_at("F008", "subsys/svc_b/svc_b.c", 2)

    def test_F008_backslash_in_a_quoted_include_does_not_resolve(self):
        put_c(self.tree, "subsys/svc_b/priv.h", "#define PRIV 1\n")
        put_c(self.tree, "subsys/svc_b/svc_b.c", '#include "..\\svc_b\\priv.h"\n')
        self.expect_at("F008", "subsys/svc_b/svc_b.c", 2)

    def test_F008_share_with_opens_exactly_the_named_folder(self):
        # clean tree: chipx lists radio_common in share_with
        self.comp("radio_chipx")["share_with"] = []
        self.write_table()
        line = self.expect("F008", "drivers/radio/chipx/chipx.c")
        self.assertIn("leaves the folder of component radio_chipx", line)

    def test_F008_share_with_does_not_open_other_folders(self):
        put_c(self.tree, "subsys/svc_a/priv.h", "#define PRIV 1\n")
        put_c(self.tree, "drivers/radio/chipx/chipx.c", '#include "../../../subsys/svc_a/priv.h"\n')
        self.expect_at("F008", "drivers/radio/chipx/chipx.c", 2)

    def test_F008_private_header_named_from_outside(self):
        put_c(self.tree, "subsys/svc_a/priv.h", "#define PRIV 1\n")
        put_c(self.tree, "subsys/svc_b/svc_b.c", "#include <priv.h>\n")
        line = self.expect_at("F008", "subsys/svc_b/svc_b.c", 2)
        self.assertIn("private header priv.h of component svc_a named from outside", line)

    def test_F008_private_header_named_with_a_longer_path_tail(self):
        put_c(self.tree, "subsys/svc_a/priv.h", "#define PRIV 1\n")
        for operand in ("svc_a/priv.h", "subsys/svc_a/priv.h"):
            with self.subTest(operand):
                put_c(self.tree, "subsys/svc_b/svc_b.c", "#include <%s>\n" % operand)
                self.expect_at("F008", "subsys/svc_b/svc_b.c", 2)

    def test_F008_angle_include_of_the_own_private_header_is_clean(self):
        put_c(self.tree, "subsys/svc_a/priv.h", "#define PRIV 1\n")
        put_c(self.tree, "subsys/svc_a/svc_a.c", "#include <priv.h>\n#include <oblfw/svc_a.h>\n")
        self.expect_clean()

    def test_F008_angle_include_with_a_c_library_name_is_not_a_private_header(self):
        put_c(self.tree, "subsys/svc_a/string.h", "#define MY_STRING 1\n")
        put_c(self.tree, "subsys/svc_b/svc_b.c", "#include <string.h>\n#include <oblfw/svc_b.h>\n")
        self.expect_clean()

    def test_F008_public_header_include_is_not_an_F008_finding(self):
        put_c(self.tree, "subsys/svc_b/svc_b.c", "#include <oblfw/svc_a.h>\n")
        # svc_b does not list svc_a: that is F001 (plan 02 rule), not F008
        code, out = self.run_check()
        self.assertNotIn("F008", out)

    def test_F008_quoted_include_in_a_public_header_is_a_finding(self):
        put_c(self.tree, "include/oblfw/svc_b.h", '#include "bus.h"\n')
        line = self.expect_at("F008", "include/oblfw/svc_b.h", 2)
        self.assertIn("component svc_b", line)

    def test_F008_include_in_a_comment_or_string_is_ignored(self):
        put_c(self.tree, "subsys/svc_b/svc_b.c", '/* #include "../svc_a/x.h" */\nconst char *s = "#include <priv.h>";\n')
        self.expect_clean()


if __name__ == "__main__":
    unittest.main()
