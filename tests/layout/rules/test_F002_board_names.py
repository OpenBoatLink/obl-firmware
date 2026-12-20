# SPDX-License-Identifier: Apache-2.0
"""F002: no board name in shared code; names come from boards/, app/boards and a short list."""

import unittest

from _fixtures import LayoutCase, put, put_c, put_overlay, put_source

TARGET = "subsys/svc_b/svc_b.c"


class F002Tests(LayoutCase):
    def write(self, body):
        put_c(self.tree, TARGET, body)

    def test_F002_clean_tree(self):
        self.expect_clean()

    def test_F002_name_from_the_short_list_in_code(self):
        for text in ("int native_sim_flag;", "int MY_NATIVE_SIM = 1;", "int NATIVE_SIM;", "int x_native_sim_y;",
                     "int wio_tracker_l1;", "#define T_BEAM_1W 1", "int rak4631_pins;"):
            with self.subTest(text):
                self.write("int a;\n%s\n" % text)
                line = self.expect_at("F002", TARGET, 3)
                self.assertIn("board name", line)
                self.assertTrue(line.endswith("in shared code"), line)

    def test_F002_name_in_a_string_is_found(self):
        self.write('void f(void) { printk("running on wio_tracker_l1\\n"); }\n')
        line = self.expect_at("F002", TARGET, 2)
        self.assertIn("board name wio_tracker_l1 in shared code", line)

    def test_F002_name_in_a_comment_is_not_found(self):
        self.write("/* runs on native_sim and rak4631 */\n// t_beam_1w too\nint a;\n")
        self.expect_clean()

    def test_F002_longer_word_that_contains_the_name_is_not_found(self):
        for text in ("int native_simulator;", "int xnative_sim;", "int native_sim2;", "int Anative_simB;",
                     "int rak46310;", "int native_si;", "int t_beam_1;"):
            with self.subTest(text):
                self.write(text + "\n")
                self.expect_clean()

    def test_F002_name_with_other_characters_around_it_is_found(self):
        for text in ("int a = native_sim;", "x(native_sim)", "int a=rak4631+1;", "\"[t_beam_1w]\"", "int a;/*c*/native_sim"):
            with self.subTest(text):
                self.write(text + "\n")
                self.expect_at("F002", TARGET, 2)

    def test_F002_name_derived_from_a_board_folder(self):
        self.board_names = []
        put_source(self.tree, "boards/acme/zeta_board_9/board.yml", "board: {}\n")
        self.add_folder("boards/acme/zeta_board_9")
        self.write_table()
        self.expect_clean()
        self.write("int zeta_board_9;\n")
        self.expect_at("F002", TARGET, 2)

    def test_F002_name_derived_from_an_overlay_without_its_chip_tokens(self):
        self.board_names = []
        put_overlay(self.tree, "app/boards/foo_board_nrf52840.overlay")
        put_overlay(self.tree, "app/boards/qux_unit_native_64.overlay")
        self.write_table()
        self.write("int foo_board;\n")
        self.expect_at("F002", TARGET, 2)
        self.write("int qux_unit;\n")
        self.expect_at("F002", TARGET, 2)
        self.write("int foo_board_nrf52840;\n")  # the full stem contains the board name as an identifier part
        self.expect_at("F002", TARGET, 2)
        self.write("int nrf52840;\n")  # a chip token alone is not a board name
        self.expect_clean()

    def test_F002_names_of_the_real_overlays_are_derived(self):
        self.board_names = []
        put_overlay(self.tree, "app/boards/native_sim_native_64.overlay")
        put_overlay(self.tree, "app/boards/wio_tracker_l1_nrf52840.overlay")
        self.write_table()
        self.write("int native_sim; int wio_tracker_l1;\n")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("board name native_sim", out)
        self.assertIn("board name wio_tracker_l1", out)

    def test_F002_every_scanned_file_is_checked(self):
        put_c(self.tree, "include/oblfw/bus.h", "#define NATIVE_SIM_BUS 1\n")
        put_c(self.tree, "app/main.c", "int rak4631;\n")
        put_c(self.tree, "drivers/radio/chipx/chipx.c", 'const char *s = "t_beam_1w";\n')
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        for path in ("include/oblfw/bus.h", "app/main.c", "drivers/radio/chipx/chipx.c"):
            self.assertIn("F002 %s:2:" % path, out)

    def test_F002_a_name_shorter_than_four_characters_exits_2(self):
        for names in (["abc"], [""], ["native_sim", "ab"]):
            with self.subTest(names):
                self.board_names = names
                self.write_table()
                out = self.expect_cannot_run()
                self.assertIn("four characters", out)

    def test_F002_a_derived_name_shorter_than_four_characters_exits_2(self):
        put(self.tree, "boards/acme/abc/board.yml", "board: {}\n")
        self.add_folder("boards/acme/abc")
        self.write_table()
        out = self.expect_cannot_run()
        self.assertIn("boards/acme/abc", out)

    def test_F002_line_after_comments_and_in_a_crlf_file(self):
        (self.tree / TARGET).write_bytes(b"/* SPDX */\r\n/* a\r\n b */\r\n// c \\\r\n d\r\nint native_sim;\r\n")
        self.expect_at("F002", TARGET, 6)

    def test_F002_source_below_a_non_component_root_is_not_scanned(self):
        put_c(self.tree, "tests/unit/t.c", "int native_sim;\n")
        self.add_folder("tests/unit")
        self.write_table()
        self.expect_clean()

    def test_F002_empty_short_list_with_no_board_folder_finds_nothing(self):
        self.board_names = []
        for rel in ("app/boards/native_sim_native_64.overlay", "boards/lilygo/t_beam_1w/t_beam_1w_procpu.dts",
                    "dts/bindings/board/obl,board.yaml"):
            (self.tree / rel).unlink()
        self.folders = [f for f in self.folders if f[0] not in ("app/boards", "boards/lilygo/t_beam_1w",
                                                                "dts/bindings/board")]
        self.write_table()
        self.write("int native_sim;\n")
        self.expect_clean()


if __name__ == "__main__":
    unittest.main()
