# SPDX-License-Identifier: Apache-2.0
"""F012: no heap call in our folders (malloc, calloc, realloc, free and the Zephyr kernel heaps)."""

import tomllib
import unittest

from _fixtures import GOOD_HEAP_NAMES, REPO, LayoutCase, load_layout_module, put_c

TARGET = "subsys/bus/bus.c"


class F012Tests(LayoutCase):
    def write(self, body):
        """Put body into the bus component; body line N is file line N + 1."""
        put_c(self.tree, TARGET, body)

    def test_F012_clean_tree(self):
        self.expect_clean()

    def test_F012_every_heap_name_is_a_finding_at_its_line(self):
        for name in GOOD_HEAP_NAMES:
            with self.subTest(name):
                self.write("int a;\nvoid f(void) { %s(x); }\n" % name)
                line = self.expect_at("F012", TARGET, 3)
                self.assertTrue(line.endswith("heap call " + name), line)

    def test_F012_the_real_list_the_default_list_and_the_test_list_are_the_same(self):
        data = tomllib.loads((REPO / "tools" / "lint" / "layout.toml").read_text(encoding="utf-8"))
        self.assertEqual(data["rules"]["heap_names"], GOOD_HEAP_NAMES)
        self.assertEqual(load_layout_module().RULE_DEFAULTS["heap_names"], GOOD_HEAP_NAMES)

    def test_F012_the_firing_names_of_the_rule_text(self):
        self.write("void f(void)\n{\n\tchar *p = malloc(8);\n\tchar *q = k_malloc(8);\n\tk_heap_alloc(&h, 8, K_NO_WAIT);\n\tfree(p);\n}\n")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        for line, name in ((4, "malloc"), (5, "k_malloc"), (6, "k_heap_alloc"), (7, "free")):
            self.assertIn("F012 %s:%d: heap call %s" % (TARGET, line, name), out)

    def test_F012_space_between_name_and_bracket_still_fires(self):
        self.write("void f(void) { malloc (4); }\n")
        self.expect_at("F012", TARGET, 2)
        self.write("void f(void) { malloc\t(4); }\n")
        self.expect_at("F012", TARGET, 2)

    def test_F012_line_break_between_name_and_bracket_fires_at_the_name(self):
        self.write("int a;\nvoid f(void) { free\n(p); }\n")
        self.expect_at("F012", TARGET, 3)

    def test_F012_inside_a_macro_body_at_the_right_line(self):
        self.write("#define DROP(p) \\\n\tdo { \\\n\t\tfree(p); \\\n\t} while (0)\n")
        self.expect_at("F012", TARGET, 4)

    def test_F012_near_misses_stay_clean(self):
        cases = ("freed(x);", "my_free(x);", "free_list(x);", "obj.free(x);", "p->free(x);", "p -> free(x);",
                 "obj . free(x);", "xk_free(x);", "int free;", "int free = 1;", "void (*free)(void *);",
                 "ops.free = my_free;", "mallocs(x);", "k_malloc_ex(x);", "_free(x);", "free2(x);")
        for text in cases:
            with self.subTest(text):
                self.write("void f(void) { %s }\n" % text)
                self.expect_clean()

    def test_F012_member_call_over_a_line_break_stays_clean(self):
        self.write("void f(void) { p->\n\tfree(x); q.\n\tfree(y); }\n")
        self.expect_clean()

    def test_F012_names_in_comments_strings_and_chars_stay_clean(self):
        self.write("/* malloc(1) and\n   free(p) */\n// k_malloc(1)\n"
                   'const char *s = "free(p) malloc(1) k_heap_alloc(x)";\nchar c = \'f\';\n')
        self.expect_clean()

    def test_F012_a_k_name_is_one_finding_not_two(self):
        self.write("void f(void) { k_free(p); }\n")
        self.expect_only("F012", TARGET, 2)

    def test_F012_name_in_parentheses_alias_and_builtin(self):
        self.write("void f(void) { (malloc)(4); }\n")
        self.expect_at("F012", TARGET, 2)
        self.write("void f(void) { __builtin_malloc(4); }\n")
        self.expect_at("F012", TARGET, 2)
        self.write("#define MY_ALLOC malloc\n")
        self.expect_at("F012", TARGET, 2)
        self.write("#define MY_ALLOC (free)\n")
        self.expect_at("F012", TARGET, 2)

    def test_F012_a_define_that_only_starts_with_a_heap_name_stays_clean(self):
        self.write("#define MY_ALLOC malloc_pool\n#define OTHER free_count\n")
        self.expect_clean()

    def test_F012_identifier_split_by_a_line_splice_still_fires(self):
        self.write("int a;\nvoid f(void) { mal\\\nloc(4); }\n")
        self.expect_at("F012", TARGET, 3)

    def test_F012_line_after_a_multi_line_block_comment(self):
        self.write("/* one\n   two\n   three */\nvoid f(void) { free(p); }\n")
        self.expect_at("F012", TARGET, 5)

    def test_F012_line_after_a_backslash_continued_line_comment(self):
        self.write("// note \\\n   still the comment free(p)\nvoid f(void) { free(p); }\n")
        self.expect_at("F012", TARGET, 4)

    def test_F012_line_in_a_file_with_crlf_endings(self):
        text = "/* SPDX-License-Identifier: Apache-2.0 */\r\n/* two\r\n three */\r\nint a;\r\nvoid f(void) { free(p); }\r\n"
        (self.tree / TARGET).write_bytes(text.encode("utf-8"))
        self.expect_at("F012", TARGET, 5)

    def test_F012_line_in_a_file_with_a_byte_order_mark_and_lone_cr(self):
        text = "/* SPDX */\rint a;\rvoid f(void) { free(p); }\r"
        (self.tree / TARGET).write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))
        self.expect_at("F012", TARGET, 3)

    def test_F012_applies_to_headers_and_to_every_component(self):
        put_c(self.tree, "include/oblfw/bus.h", "static inline void drop(void *p) { free(p); }\n")
        put_c(self.tree, "app/main.c", "int main(void) { return k_malloc(1) != 0; }\n")
        put_c(self.tree, "roles/x/role_x.c", "void g(void) { k_heap_free(&h, p); }\n")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        for path in ("include/oblfw/bus.h", "app/main.c", "roles/x/role_x.c"):
            self.assertIn("F012 %s:2:" % path, out)

    def test_F012_source_below_a_non_component_root_is_not_scanned(self):
        put_c(self.tree, "tests/unit/t.c", "void f(void) { free(p); }\n")
        self.add_folder("tests/unit")
        self.write_table()
        self.expect_clean()


if __name__ == "__main__":
    unittest.main()
