# SPDX-License-Identifier: Apache-2.0
"""Tests of the source scanner, the readers and the component table of layout.py.

The scanner tests call scan_text directly. The reader and table tests run the tool on
fixture trees: a file that cannot be read exits 2, a table that cannot be used exits 2,
and a line number survives comments, line splices and every line ending.
"""

import ast
import copy
import sys
import unittest

from _fixtures import (GOOD_COMPONENTS, LAYOUT_PY, LayoutCase, component, load_layout_module, put,
                       put_c, put_source)

layout = load_layout_module()


def find_line(scan, view, word):
    """Line of the first occurrence of word in the named view of a Scan."""
    text = getattr(scan, view)
    offset = text.index(word)
    return scan.line_at[offset]


class ScannerTests(unittest.TestCase):
    def test_scan_line_comment_is_blanked_and_lines_are_kept(self):
        scan = layout.scan_text("int a; // free(x)\nint b;\n")
        self.assertNotIn("free", scan.code)
        self.assertNotIn("free", scan.strs)
        self.assertEqual(find_line(scan, "code", "b;"), 2)
        self.assertEqual(len(scan.code), len(scan.strs))

    def test_scan_block_comment_over_lines_keeps_the_next_line_number(self):
        scan = layout.scan_text("/* one\n   two\n   three */ int here;\nint there;\n")
        self.assertEqual(find_line(scan, "code", "here"), 3)
        self.assertEqual(find_line(scan, "code", "there"), 4)
        self.assertNotIn("two", scan.code)

    def test_scan_backslash_continued_line_comment_hides_the_next_line(self):
        scan = layout.scan_text("// note \\\nint hidden;\nint seen;\n")
        self.assertNotIn("hidden", scan.code)
        self.assertEqual(find_line(scan, "code", "seen"), 3)

    def test_scan_continued_preprocessor_line_keeps_line_numbers(self):
        scan = layout.scan_text("#define A \\\n  one \\\n  two\nint z;\n")
        self.assertEqual(find_line(scan, "code", "one"), 2)
        self.assertEqual(find_line(scan, "code", "two"), 3)
        self.assertEqual(find_line(scan, "code", "z;"), 4)

    def test_scan_splice_inside_an_identifier_joins_it(self):
        scan = layout.scan_text("int mal\\\nloc;\nint q;\n")
        self.assertIn("malloc", scan.code)
        self.assertEqual(find_line(scan, "code", "q;"), 3)

    def test_scan_strings_and_chars_are_blanked_in_code_and_kept_in_strs(self):
        scan = layout.scan_text('char *s = "free(p) \\" k_free"; char c = \'x\'; int tail;\n')
        self.assertNotIn("free", scan.code)
        self.assertNotIn("'x'", scan.code)
        self.assertIn("free(p)", scan.strs)
        self.assertIn("tail", scan.code)

    def test_scan_comment_markers_inside_literals_and_comments(self):
        scan = layout.scan_text('char *a = "/* not a comment */"; // and /* not a block\nint after;\n')
        self.assertIn("after", scan.code)
        scan = layout.scan_text("/* has // inside */ int ok;\n")
        self.assertIn("ok", scan.code)

    def test_scan_unterminated_string_ends_at_the_line_break(self):
        scan = layout.scan_text('char *s = "open;\nint next;\n')
        self.assertIn("next", scan.code)
        self.assertEqual(find_line(scan, "code", "next"), 2)

    def test_scan_include_operand_is_read_raw(self):
        scan = layout.scan_text("#include <it's.h>\nint x;\n")
        self.assertEqual(scan.includes, [(1, "angle", "it's.h")])
        self.assertIn("x;", scan.code)
        self.assertEqual(find_line(scan, "code", "x;"), 2)

    def test_scan_include_forms(self):
        text = '#include <a/b.h>\n  #  include "c.h"\n#include MACRO_H\n#include_next <d.h>\n'
        scan = layout.scan_text(text)
        self.assertEqual(scan.includes, [(1, "angle", "a/b.h"), (2, "quote", "c.h"),
                                         (3, "other", "MACRO_H"), (4, "angle", "d.h")])

    def test_scan_include_after_a_comment_between_hash_and_name(self):
        scan = layout.scan_text("# /* c */ include <x.h>\n/* c */ #include <y.h>\n")
        self.assertEqual([i[2] for i in scan.includes], ["x.h", "y.h"])

    def test_scan_include_in_comment_or_string_is_not_an_include(self):
        text = '// #include <a.h>\n/* #include <b.h> */\nchar *s = "#include <c.h>";\nint x; /* y */ #include <d.h>\n'
        self.assertEqual(layout.scan_text(text).includes, [])

    def test_scan_include_inside_if_zero_still_counts(self):
        scan = layout.scan_text("#if 0\n#include <e.h>\n#endif\n")
        self.assertEqual(scan.includes, [(2, "angle", "e.h")])

    def test_scan_include_on_a_continued_directive_reports_the_directive_line(self):
        scan = layout.scan_text("#include \\\n  <f.h>\nint x;\n")
        self.assertEqual(scan.includes, [(1, "angle", "f.h")])
        self.assertEqual(find_line(scan, "code", "x;"), 3)

    def test_scan_multibyte_text_does_not_move_line_numbers(self):
        scan = layout.scan_text("/* äöü € \U0001f600 */\nint here;\n")
        self.assertEqual(find_line(scan, "code", "here"), 2)

    def test_scan_form_feed_is_not_a_line_break(self):
        scan = layout.scan_text("int a;\f int b;\nint c;\n")
        self.assertEqual(find_line(scan, "code", "c;"), 2)

    def test_scan_views_have_the_same_length(self):
        scan = layout.scan_text('#include <x.h>\n/* c */ "s" \'c\' // t\n')
        self.assertEqual(len(scan.code), len(scan.strs))
        self.assertEqual(len(scan.code), len(scan.line_at))

    def test_scan_original_lines_are_kept(self):
        scan = layout.scan_text("one\ntwo\n")
        self.assertEqual(scan.lines[:2], ["one", "two"])


class ReaderTests(LayoutCase):
    """read_source: strict UTF-8, one BOM removed, every line ending read as a line break."""

    def write_bytes(self, rel, data):
        path = self.tree / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def plain_with_offence(self, newline=b"\n", bom=False, lone_cr=False):
        """A file of the plain component whose line 4 includes a Zephyr header (F005)."""
        lines = [b"/* SPDX-License-Identifier: Apache-2.0 */", b"#include <stdint.h>", b"/* c", b"*/",
                 b"#include <zephyr/kernel.h>", b""]
        sep = b"\r" if lone_cr else newline
        data = sep.join(lines)
        return (b"\xef\xbb\xbf" if bom else b"") + data

    def test_scan_the_same_line_for_lf_crlf_bom_and_lone_cr(self):
        seen = {}
        for label, kw in (("lf", {}), ("crlf", {"newline": b"\r\n"}), ("bom", {"bom": True}),
                          ("cr", {"lone_cr": True}), ("bom_crlf", {"bom": True, "newline": b"\r\n"})):
            self.write_bytes("lib/frame/frame.c", self.plain_with_offence(**kw))
            seen[label] = self.expect("F005", "lib/frame/frame.c")
        self.assertEqual(set(seen.values()), {seen["lf"]}, seen)
        self.assertTrue(seen["lf"].startswith("F005 lib/frame/frame.c:5:"), seen["lf"])

    def test_scan_line_after_multibyte_characters_is_counted_in_lines(self):
        body = "/* äöü € \U0001f600 */\n#include <zephyr/kernel.h>\n"
        put(self.tree, "lib/frame/frame.c", "/* SPDX-License-Identifier: Apache-2.0 */\n" + body)
        self.expect_at("F005", "lib/frame/frame.c", 3)

    def test_F000_invalid_utf8_names_the_file(self):
        self.write_bytes("lib/frame/frame.c", b"/* SPDX-License-Identifier: Apache-2.0 */\nint x = '\xff';\n")
        out = self.expect_cannot_run()
        self.assertIn("lib/frame/frame.c", out)
        self.assertIn("UTF-8", out)

    def test_F000_nul_byte_names_the_file(self):
        self.write_bytes("subsys/bus/bus.c", b"int x;\n\x00\nint y;\n")
        out = self.expect_cannot_run()
        self.assertIn("subsys/bus/bus.c", out)
        self.assertIn("NUL", out)

    def test_F000_unreadable_header_in_the_public_folder(self):
        self.write_bytes("include/oblfw/bus.h", b"\xc3\x28")
        out = self.expect_cannot_run()
        self.assertIn("include/oblfw/bus.h", out)

    def test_F000_second_bom_is_not_removed(self):
        # one BOM is removed; a second one is U+FEFF in the text, which is valid UTF-8 and stays text
        self.write_bytes("lib/frame/frame.c", b"\xef\xbb\xbf\xef\xbb\xbf/* SPDX-License-Identifier: Apache-2.0 */\nint x;\n")
        self.expect_clean()

    def test_empty_source_file_has_only_the_missing_tag_finding(self):
        # the scanner reads an empty file without trouble; only F016 objects, because it has no tag
        self.write_bytes("lib/frame/frame.c", b"")
        self.expect_only("F016", "lib/frame/frame.c")


class ComponentTableTests(LayoutCase):
    def test_F000_no_component_row(self):
        self.components = []
        self.write_table()
        self.assertIn("component", self.expect_cannot_run())

    def test_F000_bad_component_rows(self):
        cases = {
            "bad name": lambda c: c["lib_frame"].update(name="Lib-Frame"),
            "empty name": lambda c: c["lib_frame"].update(name=""),
            "duplicate name": lambda c: c["bus"].update(name="lib_frame"),
            "unknown kind": lambda c: c["bus"].update(kind="widget"),
            "level above 7": lambda c: c["bus"].update(level=8),
            "negative level": lambda c: c["bus"].update(level=-1),
            "level not a number": lambda c: c["bus"].update(level="two"),
            "level is a boolean": lambda c: c["bus"].update(level=True),
            "absolute path": lambda c: c["bus"].update(path="/subsys/bus"),
            "parent path": lambda c: c["bus"].update(path="subsys/../bus"),
            "backslash path": lambda c: c["bus"].update(path="subsys\\bus"),
            "root path": lambda c: c["bus"].update(path="."),
            "unknown include name": lambda c: c["svc_a"].update(may_include=["ghost"]),
            "include of a higher level": lambda c: c["bus"].update(may_include=["svc_a"]),
            "star mixed with names": lambda c: c["app"].update(may_include=["*", "bus"]),
            "unknown share name": lambda c: c["radio_chipx"].update(share_with=["ghost"]),
            "unknown key": lambda c: c["bus"].update(allow_obl=True),
            "header with a slash": lambda c: c["bus"].update(public_header="sub/bus.h"),
            "header not a .h file": lambda c: c["bus"].update(public_header="bus.c"),
            "header claimed twice": lambda c: c["bus"].update(public_header="frame.h"),
            "obl_core flag not a boolean": lambda c: c["bus"].update(allow_obl_core="yes"),
        }
        for label, change in cases.items():
            with self.subTest(label):
                rows = copy.deepcopy(GOOD_COMPONENTS)
                change({row["name"]: row for row in rows})
                self.components = rows
                self.write_table()
                self.expect_cannot_run()

    def test_F009_component_folder_missing(self):
        self.components.append(dict(self.comp("bus"), name="ghost", path="subsys/ghost", public_header=""))
        self.write_table()
        line = self.expect("F009", "subsys/ghost")
        self.assertIn("component ghost", line)

    def test_owner_is_the_component_with_the_longest_path(self):
        self.components.append(component("bus_inner", "subsys/bus/inner", 0, "plain"))
        self.add_folder("subsys/bus/inner")
        self.write_table()
        # the inner folder is a plain component, so the Zephyr include is an F005 finding for it;
        # the same include one folder up (kind bus) is clean
        put_c(self.tree, "subsys/bus/inner/x.c", "#include <zephyr/kernel.h>\n")
        self.expect_only("F005", "subsys/bus/inner/x.c", 2)

    def test_owner_of_function(self):
        table = layout.load_table(layout.Path(self.tree))
        self.assertEqual(layout.owner_of(table, "subsys/bus/bus.c").name, "bus")
        self.assertEqual(layout.owner_of(table, "include/oblfw/bus.h").name, "bus")
        self.assertIsNone(layout.owner_of(table, "include/oblfw/unknown.h"))
        self.assertIsNone(layout.owner_of(table, "subsys/busy/x.c"))
        self.assertIsNone(layout.owner_of(table, "other/x.c"))

    def test_source_file_in_no_component_is_a_finding(self):
        put_c(self.tree, "extra/x.c", "int x;\n")
        self.add_folder("extra")
        self.write_table()
        line = self.expect("F001", "extra/x.c")
        self.assertIn("no component", line)

    def test_source_file_below_a_non_component_root_is_not_scanned(self):
        put_c(self.tree, "tests/unit/t.c", "#include <zephyr/kernel.h>\nint x = (int)malloc(1);\n")
        self.add_folder("tests/unit")
        self.write_table()
        self.expect_clean()

    def test_computed_include_target_is_a_finding(self):
        put_c(self.tree, "subsys/bus/bus.c", "#include <zephyr/kernel.h>\n#include BUS_HEADER\nint x;\n")
        self.expect_at("F001", "subsys/bus/bus.c", 3)

    def test_files_of_other_types_are_not_scanned(self):
        put(self.tree, "subsys/bus/notes.txt", "#include <obl/base.h>\n")
        put_source(self.tree, "subsys/bus/script.py", "x = 1\n")
        self.expect_clean()


class ModuleTests(unittest.TestCase):
    def test_layout_py_imports_only_the_standard_library(self):
        tree = ast.parse(LAYOUT_PY.read_text(encoding="utf-8"))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.add(node.module.split(".")[0])
        self.assertTrue(names)
        self.assertEqual(sorted(n for n in names if n not in sys.stdlib_module_names), [])

    def test_layout_py_names_the_modules_it_needs(self):
        for name in ("read_source", "scan_text", "owner_of", "iter_sources"):
            self.assertTrue(callable(getattr(layout, name)), name)


if __name__ == "__main__":
    unittest.main()
