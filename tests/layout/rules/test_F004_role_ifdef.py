# SPDX-License-Identifier: Apache-2.0
"""F004: no #if or #ifdef on a role symbol; CMake chooses the role files."""

import unittest

from _fixtures import LayoutCase, put_c

TARGET = "subsys/svc_b/svc_b.c"
SYM = "CONFIG_OBLFW_ROLE_BOAT"


class F004Tests(LayoutCase):
    def setUp(self):
        super().setUp()
        # F013 is not under test here: its prefix is moved away from the symbols of these cases,
        # which are used without a Kconfig definition on purpose
        self.extra = '\n[kconfig]\nprefix = "NOT_USED_HERE_"\n'
        self.write_table()

    def write(self, body):
        put_c(self.tree, TARGET, body)

    def test_F004_clean_tree(self):
        self.expect_clean()

    def test_F004_every_condition_directive_fires(self):
        cases = ("#if %s", "#ifdef %s", "#ifndef %s", "#elif %s", "#elifdef %s", "#elifndef %s",
                 "#if defined(%s)", "#if defined %s", "#if !defined(%s) && 1", "#if 1 || defined(%s)",
                 "#if IS_ENABLED(%s)", "#elif (%s == 1)")
        for text in cases:
            with self.subTest(text):
                self.write("int a;\n%s\n#endif\n" % (text % SYM))
                line = self.expect_at("F004", TARGET, 3)
                self.assertTrue(line.endswith("preprocessor condition on role symbol %s" % SYM), line)

    def test_F004_spaces_and_comments_between_the_hash_and_the_keyword(self):
        for text in ("#   if %s", "# \tifdef %s", "  #ifdef %s", "# /* c */ if %s", "/* c */ #if %s", "%%: if %s"):
            with self.subTest(text):
                self.write("int a;\n%s\n#endif\n" % (text % SYM))
                self.expect_at("F004", TARGET, 3)

    def test_F004_continued_directive_reports_the_line_of_its_start(self):
        self.write("int a;\n#if defined(CONFIG_X) && \\\n    defined(CONFIG_Y) && \\\n    defined(%s)\n#endif\n" % SYM)
        self.expect_at("F004", TARGET, 3)

    def test_F004_block_comment_over_lines_inside_a_directive(self):
        self.write("int a;\n#if /* first\n   second */ %s\n#endif\n" % SYM)
        self.expect_at("F004", TARGET, 3)

    def test_F004_symbol_in_a_build_assert_line_is_not_a_condition(self):
        self.write("BUILD_ASSERT(IS_ENABLED(%s), \"role\");\nint x = IS_ENABLED(%s);\n"
                   "void f(void) { if (IS_ENABLED(%s)) { } }\n" % (SYM, SYM, SYM))
        self.expect_clean()

    def test_F004_symbol_in_a_define_or_other_directive_is_not_a_condition(self):
        self.write("#define ON %s\n#undef %s\n#pragma message(\"%s\")\n#if 0\n#endif\n" % (SYM, SYM, SYM))
        self.expect_clean()

    def test_F004_symbol_in_a_comment_or_string_is_not_a_condition(self):
        self.write("#if 0 /* %s */\n#endif\n// #if %s\n#error \"%s\"\n" % (SYM, SYM, SYM))
        self.expect_clean()

    def test_F004_near_misses_of_the_prefix(self):
        for sym in ("CONFIG_OBLFW_ROLES_ENABLED", "CONFIG_OBLFW_ROLE_", "CONFIG_OBLFW_ROL_X", "MY_CONFIG_OBLFW_ROLE_X",
                    "CONFIG_OBLFW_RADIO"):
            with self.subTest(sym):
                self.write("#ifdef %s\n#endif\n" % sym)
                self.expect_clean()

    def test_F004_each_role_symbol_of_a_condition_is_a_finding(self):
        self.write("#if defined(CONFIG_OBLFW_ROLE_A) || defined(CONFIG_OBLFW_ROLE_B)\n#endif\n")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("role symbol CONFIG_OBLFW_ROLE_A", out)
        self.assertIn("role symbol CONFIG_OBLFW_ROLE_B", out)

    def test_F004_a_code_line_that_starts_with_a_comment_over_lines_is_not_a_directive(self):
        self.write("int x; /* c\n */ #if %s\n#endif\n" % SYM)
        self.expect_clean()

    def test_F004_line_in_a_crlf_file_after_comments(self):
        text = "/* SPDX */\r\n/* a\r\n b */\r\n// c \\\r\n d\r\n#ifdef %s\r\n#endif\r\n" % SYM
        (self.tree / TARGET).write_bytes(text.encode("utf-8"))
        self.expect_at("F004", TARGET, 6)


if __name__ == "__main__":
    unittest.main()
