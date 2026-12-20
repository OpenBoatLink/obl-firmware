# SPDX-License-Identifier: Apache-2.0
"""F016: SPDX tags on own files, the licence allow-list for third-party files, and THIRD_PARTY.md."""

import os
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

from _fixtures import (LAYOUT_PY, REPO, SPDX, LayoutCase, load_layout_module, put, put_source, run_layout,
                       run_tool)

TARGET = "tools/lint/helper.py"
TP_FILE = "third_party/pkg/x.py"
ALLOW = ["Apache-2.0", "MIT", "BSD-2-Clause", "BSD-3-Clause", "ISC"]


def tag_line(expression):
    return "# SPDX-License-Identifier: %s\n" % expression


def rows(*parts):
    """THIRD_PARTY.md text: a header and one row for each (name, licence) pair."""
    out = ["# Third-party parts\n\nText.\n\n",
           "| Part | Version | Licence | Source | How it comes in |\n",
           "| --- | --- | --- | --- | --- |\n"]
    for name, licence in parts:
        out.append("| `%s` | 1.0 | %s | https://example.org/%s | west project |\n" % (name, licence, name))
    return "".join(out)


def west(projects, allow=()):
    """A west.yml in the line shapes of the real manifest: projects with names, one with a name allow-list."""
    out = ["manifest:\n", "  projects:\n"]
    for index, name in enumerate(projects):
        out.append("    - name: %s\n      url: https://example.org/%s\n      revision: 0123abc   # pin\n" % (name, name))
        if index == 0 and allow:
            out.append("      import:\n        name-allowlist:\n")
            out += ["          - %s\n" % item for item in allow]
    out.append("  self:\n    path: fixture\n")
    return "".join(out)


def snapshot(root):
    state = {}
    for dirpath, _dirs, files in os.walk(root):
        for name in files:
            path = Path(dirpath) / name
            st = path.stat()
            state[path.relative_to(root).as_posix()] = (st.st_size, st.st_mtime_ns)
    return state


class F016Tests(LayoutCase):
    # ---- own files

    def own(self, text, rel=TARGET):
        put(self.tree, rel, text)

    def test_F016_clean_tree_needs_no_third_party_row(self):
        # no west.yml, no third_party folder and no THIRD_PARTY.md: nothing needs a row
        self.assertFalse((self.tree / "THIRD_PARTY.md").exists())
        self.expect_clean()

    def test_F016_tag_on_line_1_passes(self):
        self.own(tag_line("Apache-2.0") + "x = 1\n")
        self.expect_clean()

    def test_F016_tag_on_line_5_passes_and_on_line_6_fails(self):
        self.own("# a\n# b\n# c\n# d\n" + tag_line("Apache-2.0"))
        self.expect_clean()
        self.own("# a\n# b\n# c\n# d\n# e\n" + tag_line("Apache-2.0"))
        line = self.expect_only("F016", TARGET)
        self.assertEqual(line, "F016 %s: no SPDX-License-Identifier in the first 5 lines" % TARGET)

    def test_F016_a_file_of_0_bytes_has_no_tag(self):
        self.own("")
        self.assertEqual((self.tree / TARGET).stat().st_size, 0)
        line = self.expect_only("F016", TARGET)
        self.assertIn("no SPDX-License-Identifier in the first 5 lines", line)

    def test_F016_a_file_without_any_tag(self):
        self.own("x = 1\n")
        self.expect_only("F016", TARGET)

    def test_F016_the_tag_is_read_in_every_comment_form(self):
        forms = {
            "lib/frame/a.c": "/* SPDX-License-Identifier: Apache-2.0 */\nint oblfw_a(void) { return 1; }\n",
            "lib/frame/b.c": "/* SPDX-License-Identifier: Apache-2.0*/\nint oblfw_b(void) { return 1; }\n",
            "lib/frame/c.c": "// SPDX-License-Identifier: Apache-2.0\nint oblfw_c(void) { return 1; }\n",
            "lib/frame/d.c": "/*\n * SPDX-License-Identifier: Apache-2.0\n */\nint oblfw_d(void) { return 1; }\n",
            "lib/frame/e.cmake": "# SPDX-License-Identifier: Apache-2.0\n",
            "lib/frame/f.c": "/* SPDX-License-Identifier:   Apache-2.0   */\nint oblfw_f(void) { return 1; }\n",
        }
        for rel, text in forms.items():
            put(self.tree, rel, text)
        self.expect_clean()

    def test_F016_own_file_with_another_licence(self):
        for expression in ("MIT", "Apache-2.0 OR MIT", "Apache-2.0-or-later", "Apache-2.0+", "Apache-2.0 extra",
                           "apache-2.0", "GPL-2.0-only"):
            with self.subTest(expression):
                self.own("# a\n" + tag_line(expression))
                line = self.expect_only("F016", TARGET, 2)
                self.assertIn("own file carries %s, expected Apache-2.0" % expression, line)

    def test_F016_names_and_globs_of_the_table_need_the_tag(self):
        for rel in ("lib/frame/CMakeLists.txt", "lib/frame/Kconfig", "lib/frame/Kconfig.frame",
                    "lib/frame/vendor-prefixes.txt", "lib/frame/board_defconfig", "lib/frame/a.yaml",
                    "lib/frame/a.yml", "lib/frame/a.toml", "lib/frame/a.conf", "lib/frame/a.dtsi",
                    "lib/frame/a.cmake", "lib/frame/a.py"):
            with self.subTest(rel):
                put(self.tree, rel, "x = 1\n")
                self.expect_only("F016", rel)
                put_source(self.tree, rel, "x = 1\n")
                self.expect_clean()
                (self.tree / rel).unlink()

    def test_F016_exempt_and_unlisted_files_need_no_tag(self):
        for rel in ("LICENSE", "VERSION", ".gitignore", ".gitattributes", "docs/more.md", "docs/data.json",
                    "lib/frame/notes.txt", "lib/frame/data.bin"):
            put(self.tree, rel, "text\n")
        self.expect_clean()

    def test_F016_an_exempt_name_wins_over_a_tagged_extension(self):
        self.extra = '\n[licences]\nexempt_names = ["a.py"]\n'
        self.write_table()
        put(self.tree, "lib/frame/a.py", "x = 1\n")
        self.expect_clean()

    def test_F016_folders_of_the_skip_lists_are_not_read(self):
        put(self.tree, "lib/frame/build/a.py", "x = 1\n")
        put(self.tree, ".planning/a.py", "x = 1\n")
        self.expect_clean()

    def test_F016_a_file_that_is_not_utf8_exits_2(self):
        (self.tree / TARGET).write_bytes(b"# \xff\xfe\n")
        out = self.expect_cannot_run()
        self.assertIn(TARGET, out)

    # ---- third-party files

    def third_party(self, tag, name="pkg", row_licence="MIT"):
        """A part below third_party with one file that carries the tag line (none when tag is None)."""
        self.add_folder("third_party/" + name)
        self.write_table()
        put(self.tree, "THIRD_PARTY.md", rows((name, row_licence)))
        put(self.tree, "third_party/%s/x.py" % name, "x = 1\n" if tag is None else tag_line(tag))

    def test_F016_third_party_files_keep_an_allowed_tag(self):
        for tag in ("MIT", "BSD-3-Clause", "BSD-2-Clause", "ISC", "Apache-2.0"):
            with self.subTest(tag):
                self.third_party(tag)
                self.expect_clean()
                self.folders.pop()

    def test_F016_third_party_file_without_a_tag(self):
        self.third_party(None)
        line = self.expect_only("F016", TP_FILE)
        self.assertEqual(line, "F016 %s: third-party file has no SPDX-License-Identifier in the first 5 lines" % TP_FILE)

    def test_F016_third_party_file_of_0_bytes(self):
        self.third_party("MIT")
        put(self.tree, TP_FILE, "")
        self.expect_only("F016", TP_FILE)

    def test_F016_each_copyleft_family_is_refused_with_its_own_message(self):
        for tag in ("GPL-2.0-only", "GPL-3.0-or-later", "LGPL-2.1-or-later", "AGPL-3.0-only", "MPL-2.0", "EUPL-1.2",
                    "SSPL-1.0", "CC-BY-SA-4.0", "CDDL-1.0", "EPL-2.0", "OSL-3.0"):
            with self.subTest(tag):
                self.third_party(tag)
                line = self.expect_only("F016", TP_FILE, 1)
                self.assertIn("%s is a copyleft licence, refused" % tag, line)
                self.assertIn("copyleft", line)
                self.folders.pop()

    def test_F016_copyleft_is_matched_without_regard_to_letter_case(self):
        self.third_party("gpl-3.0-only")
        line = self.expect_only("F016", TP_FILE, 1)
        self.assertIn("copyleft", line)

    def test_F016_a_licence_that_is_neither_allowed_nor_copyleft(self):
        self.third_party("Zlib")
        line = self.expect_only("F016", TP_FILE, 1)
        self.assertIn("Zlib is not on the allow-list", line)
        self.assertNotIn("copyleft", line)

    def test_F016_or_passes_when_one_alternative_is_allowed(self):
        self.third_party("Apache-2.0 OR GPL-2.0-or-later")
        self.expect_clean()

    def test_F016_and_needs_every_part_allowed(self):
        self.third_party("GPL-2.0-or-later AND MIT")
        line = self.expect_only("F016", TP_FILE, 1)
        self.assertIn("GPL-2.0-or-later is a copyleft licence, refused", line)
        put(self.tree, TP_FILE, tag_line("MIT AND BSD-3-Clause"))
        self.expect_clean()

    def test_F016_with_exception_is_evaluated_as_its_left_part(self):
        self.third_party("Apache-2.0 WITH LLVM-exception")
        self.expect_clean()
        put(self.tree, TP_FILE, tag_line("GPL-2.0-only WITH Classpath-exception-2.0"))
        line = self.expect_only("F016", TP_FILE, 1)
        self.assertIn("GPL-2.0-only is a copyleft licence, refused", line)

    def test_F016_brackets_and_precedence(self):
        cases = [("(MIT OR GPL-2.0-only) AND BSD-2-Clause", True),
                 ("(GPL-2.0-only OR GPL-3.0-only) AND MIT", False),
                 ("MIT OR GPL-2.0-only AND BSD-2-Clause", True),
                 ("GPL-2.0-only AND MIT OR ISC", True),
                 ("GPL-2.0-only AND (MIT OR ISC)", False),
                 ("((MIT))", True)]
        self.third_party("MIT")
        for expression, passes in cases:
            with self.subTest(expression):
                put(self.tree, TP_FILE, tag_line(expression))
                code, out = run_layout(self.tree)
                self.assertEqual(code, 0 if passes else 1, out)

    def test_F016_an_expression_that_cannot_be_parsed(self):
        self.third_party("MIT")
        for expression in ("MIT AND", "MIT BSD-3-Clause", "(MIT", "MIT)", "OR MIT", "MIT WITH", "mit and isc", "()"):
            with self.subTest(expression):
                put(self.tree, TP_FILE, tag_line(expression))
                line = self.expect_only("F016", TP_FILE, 1)
                self.assertIn("cannot be parsed", line)

    def test_F016_a_gpl_file_under_third_party_exits_1_with_a_copyleft_line(self):
        self.third_party("GPL-3.0-only")
        code, out = run_layout(self.tree)
        self.assertEqual(code, 1, out)
        self.assertTrue(any("copyleft" in ln for ln in out.splitlines() if ln.startswith("F016 ")), out)

    def test_F016_the_allow_list_comes_from_layout_toml(self):
        self.extra = '\n[licences]\nallow = ["MIT"]\n'
        self.write_table()
        self.third_party("BSD-3-Clause")
        line = self.expect_only("F016", TP_FILE, 1)
        self.assertIn("BSD-3-Clause is not on the allow-list", line)
        put(self.tree, TP_FILE, tag_line("MIT"))
        self.expect_clean()

    # ---- the real allow-list

    def test_F016_the_real_allow_list_holds_exactly_the_five_identifiers(self):
        data = tomllib.loads((REPO / "tools" / "lint" / "layout.toml").read_text(encoding="utf-8"))
        self.assertEqual(data["licences"]["allow"], ALLOW)
        self.assertEqual(data["licences"]["own"], "Apache-2.0")
        self.assertEqual(data["licences"]["tag_lines"], 5)
        for family in ("GPL-*", "AGPL-*", "LGPL-*"):
            self.assertIn(family, data["licences"]["deny"])
        lines = (REPO / "tools" / "lint" / "layout.toml").read_text(encoding="utf-8").splitlines()
        index = next(i for i, ln in enumerate(lines) if ln.startswith("allow = "))
        above = "\n".join(lines[max(0, index - 8):index])
        self.assertIn("reason", above, "the allow list needs a written reason above it")

    def test_F016_every_own_file_of_the_repository_carries_the_tag(self):
        code, out = run_layout(REPO)
        self.assertEqual(code, 0, out)
        self.assertNotIn("F016", out)

    def test_F016_the_parts_are_read_from_west_yml_and_the_third_party_folder(self):
        # the expected names come from the fixture manifest and folders written here, not from the real ones
        put_source(self.tree, "west.yml", west(["zephyr", "obl-core"], ["cmsis_6", "hal_x"]))
        self.add_folder("third_party/one")
        self.add_folder("third_party/two")
        self.write_table()
        put(self.tree, "third_party/one/a.py", tag_line("MIT"))
        put(self.tree, "third_party/two/b.py", tag_line("MIT"))
        layout = load_layout_module()
        self.assertEqual(layout.required_parts(self.tree, layout.load_table(self.tree)),
                         ["cmsis_6", "hal_x", "obl-core", "one", "two", "zephyr"])

    def test_F016_the_real_parts_are_a_sorted_list_without_repeats(self):
        layout = load_layout_module()
        parts = layout.required_parts(REPO, layout.load_table(REPO))
        self.assertTrue(parts)
        self.assertEqual(parts, sorted(set(parts)))

    # ---- THIRD_PARTY.md

    def test_F016_a_row_is_required_for_each_project_and_allow_list_entry(self):
        put_source(self.tree, "west.yml", west(["zephyr", "obl-core"], ["cmsis_6", "hal_x"]))
        put(self.tree, "THIRD_PARTY.md", rows(("zephyr", "Apache-2.0"), ("cmsis_6", "Apache-2.0"),
                                             ("hal_x", "MIT"), ("obl-core", "Apache-2.0")))
        self.expect_clean()
        put(self.tree, "THIRD_PARTY.md", rows(("zephyr", "Apache-2.0"), ("cmsis_6", "Apache-2.0"),
                                             ("obl-core", "Apache-2.0")))
        line = self.expect_only("F016", "THIRD_PARTY.md")
        self.assertEqual(line, "F016 THIRD_PARTY.md: no row for hal_x")

    def test_F016_a_missing_list_is_one_finding(self):
        put_source(self.tree, "west.yml", west(["zephyr", "obl-core"], ["cmsis_6", "hal_x"]))
        line = self.expect_only("F016", "THIRD_PARTY.md")
        self.assertEqual(line, "F016 THIRD_PARTY.md: file is missing but 4 parts need a row")

    def test_F016_an_empty_list_gives_one_finding_per_part_in_a_fixed_order(self):
        put_source(self.tree, "west.yml", west(["zephyr", "obl-core"], ["cmsis_6", "hal_x"]))
        put(self.tree, "THIRD_PARTY.md", "")
        code, out = run_layout(self.tree)
        self.assertEqual(code, 1, out)
        found = [ln for ln in out.splitlines() if ln.startswith("F016 ")]
        self.assertEqual(found, ["F016 THIRD_PARTY.md: no row for cmsis_6",
                                 "F016 THIRD_PARTY.md: no row for hal_x",
                                 "F016 THIRD_PARTY.md: no row for obl-core",
                                 "F016 THIRD_PARTY.md: no row for zephyr"])

    def test_F016_every_folder_below_third_party_needs_a_row(self):
        self.add_folder("third_party/one")
        self.add_folder("third_party/two")
        self.write_table()
        put_source(self.tree, "third_party/one/a.py", "")
        put(self.tree, "third_party/one/a.py", tag_line("MIT"))
        put(self.tree, "third_party/two/b.py", tag_line("MIT"))
        put(self.tree, "THIRD_PARTY.md", rows(("one", "MIT")))
        line = self.expect_only("F016", "THIRD_PARTY.md")
        self.assertIn("no row for two", line)
        put(self.tree, "THIRD_PARTY.md", rows(("one", "MIT"), ("two", "BSD-2-Clause")))
        self.expect_clean()

    def test_F016_a_row_whose_licence_is_copyleft_only(self):
        put_source(self.tree, "west.yml", west(["zephyr"]))
        put(self.tree, "THIRD_PARTY.md", rows(("zephyr", "GPL-3.0-only")))
        line = self.expect_only("F016", "THIRD_PARTY.md", 7)
        self.assertEqual(line, "F016 THIRD_PARTY.md:7: row zephyr licence GPL-3.0-only is copyleft, refused")

    def test_F016_rows_with_or_and_with_a_permissive_part_are_clean(self):
        put_source(self.tree, "west.yml", west(["zephyr", "obl-core"], ["cmsis_6", "hal_x"]))
        put(self.tree, "THIRD_PARTY.md", rows(("zephyr", "Apache-2.0 OR GPL-2.0-or-later"),
                                             ("obl-core", "Apache-2.0 AND BSD-3-Clause"),
                                             ("cmsis_6", "Zlib"),
                                             ("hal_x", "BSD-3-Clause AND LicenseRef-other-permissive")))
        self.expect_clean()

    def test_F016_a_row_with_a_copyleft_part_in_an_and_is_refused(self):
        put_source(self.tree, "west.yml", west(["zephyr"]))
        put(self.tree, "THIRD_PARTY.md", rows(("zephyr", "MIT AND GPL-2.0-only")))
        line = self.expect_only("F016", "THIRD_PARTY.md", 7)
        self.assertIn("copyleft, refused", line)

    def test_F016_a_row_without_a_licence(self):
        put_source(self.tree, "west.yml", west(["zephyr", "obl-core"]))
        text = rows(("zephyr", ""), ("obl-core", "Apache-2.0"))
        put(self.tree, "THIRD_PARTY.md", text)
        line = self.expect_only("F016", "THIRD_PARTY.md", 7)
        self.assertEqual(line, "F016 THIRD_PARTY.md:7: row zephyr has no licence")
        put(self.tree, "THIRD_PARTY.md", rows(("obl-core", "Apache-2.0")) + "| `zephyr` | 1.0 |\n")
        self.expect_only("F016", "THIRD_PARTY.md", 8)

    def test_F016_a_row_licence_that_cannot_be_parsed(self):
        put_source(self.tree, "west.yml", west(["zephyr"]))
        put(self.tree, "THIRD_PARTY.md", rows(("zephyr", "Apache-2.0 (see notes)")))
        line = self.expect_only("F016", "THIRD_PARTY.md", 7)
        self.assertIn("cannot be parsed", line)

    def test_F016_lines_that_are_not_rows_are_ignored(self):
        put_source(self.tree, "west.yml", west(["zephyr"]))
        text = rows(("zephyr", "MIT")) + "\nA | note with a bar and `zephyr` in it\n| plain | text | here |\n"
        put(self.tree, "THIRD_PARTY.md", text)
        self.expect_clean()

    def test_F016_a_licence_expression_nested_far_too_deep_is_a_finding_not_a_crash(self):
        deep = "(" * 3000 + "MIT" + ")" * 3000
        put_source(self.tree, "west.yml", west(["zephyr"]))
        put(self.tree, "THIRD_PARTY.md", rows(("zephyr", deep)))
        code, out, err = run_tool(LAYOUT_PY, self.tree)
        self.assertNotIn("Traceback", out + err)
        self.assertEqual(code, 1, out + err)
        self.assertIn("F016 THIRD_PARTY.md:7: row zephyr licence", out)
        self.assertIn("cannot be parsed", out)

    def test_F016_a_file_tag_nested_far_too_deep_is_a_finding_not_a_crash(self):
        self.third_party("(" * 3000 + "MIT" + ")" * 3000)
        code, out, err = run_tool(LAYOUT_PY, self.tree)
        self.assertNotIn("Traceback", out + err)
        self.assertEqual(code, 1, out + err)
        self.assertIn("cannot be parsed", out)

    def test_F016_a_licence_expression_with_moderate_nesting_still_parses(self):
        put_source(self.tree, "west.yml", west(["zephyr"]))
        put(self.tree, "THIRD_PARTY.md", rows(("zephyr", "((((MIT))))")))
        self.expect_clean()

    def test_F016_a_west_yml_that_does_not_follow_the_line_shapes_exits_2(self):
        bad = {"no projects": "manifest:\n  self:\n    path: x\n",
               "no name": "manifest:\n  projects:\n    - url: https://example.org/a\n",
               "inline allow-list": west(["zephyr"]).replace("      url: https://example.org/zephyr\n",
                                                           "      import:\n        name-allowlist: [a, b]\n"),
               "empty": "",
               # valid YAML, but not a shape this reader knows: the items must not be dropped silently
               "allow-list items flush with their key": west(["zephyr"], ["cmsis_6", "hal_x"]).replace(
                   "          - ", "        - "),
               "an allow-list item that is not a name": west(["zephyr"], ["cmsis_6"]).replace(
                   "- cmsis_6", "- cmsis 6"),
               "a list item of another key": west(["zephyr"]).replace(
                   "      revision: 0123abc   # pin\n", "      revision: 0123abc   # pin\n      groups:\n        - a\n")}
        for label, text in bad.items():
            with self.subTest(label):
                put_source(self.tree, "west.yml", text)
                self.expect_cannot_run()

    # ---- order, repeatability, concurrency

    def test_F016_findings_are_sorted_by_path_and_message(self):
        put(self.tree, "lib/frame/z.py", "x = 1\n")
        put(self.tree, "lib/frame/a.py", "x = 1\n")
        put(self.tree, "lib/frame/m.py", tag_line("MIT"))
        code, out = run_layout(self.tree)
        self.assertEqual(code, 1, out)
        found = [ln.split(":")[0] for ln in out.splitlines() if ln.startswith("F016 ")]
        self.assertEqual(found, ["F016 lib/frame/a.py", "F016 lib/frame/m.py", "F016 lib/frame/z.py"])

    def test_F016_two_runs_print_identical_bytes(self):
        put(self.tree, "lib/frame/z.py", "x = 1\n")
        put(self.tree, "lib/frame/m.py", tag_line("MIT"))
        put_source(self.tree, "west.yml", west(["zephyr", "obl-core"], ["cmsis_6"]))
        first = run_layout(self.tree)
        second = run_layout(self.tree)
        self.assertEqual(first, second)
        self.assertEqual(first[0], 1)

    def test_F016_two_runs_at_the_same_time_agree_and_change_nothing(self):
        put(self.tree, "lib/frame/z.py", "x = 1\n")
        put(self.tree, "lib/frame/m.py", tag_line("MIT"))
        before = snapshot(self.tree)
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        command = [sys.executable, "-B", str(LAYOUT_PY), "--root", str(self.tree)]
        procs = [subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=str(self.tree),
                                  env=env) for _ in range(2)]
        results = [(p.communicate()[0], p.returncode) for p in procs]
        self.assertEqual(results[0], results[1])
        self.assertEqual(results[0][1], 1)
        self.assertEqual(snapshot(self.tree), before)


if __name__ == "__main__":
    unittest.main()
