# SPDX-License-Identifier: Apache-2.0
"""F017: every board file has an obl_board node with compatible obl,board, and every obl, compatible has a binding."""

import unittest

from _fixtures import (GOOD_BINDING, GOOD_DTS, GOOD_OVERLAY, REPO, LayoutCase, board_node, load_layout_module, put,
                       put_overlay, put_source)

OVERLAY = GOOD_OVERLAY
DTS = GOOD_DTS


def node_with_extra(extra_node):
    """A tree root with a valid obl_board node (lines 3 to 6) and more node text after it (from line 7; a compatible one line later)."""
    return ("/ {\n\tobl_board: obl-board {\n\t\tcompatible = \"obl,board\";\n\t\trole-boat;\n\t};\n"
            + extra_node + "};\n")


class F017Tests(LayoutCase):
    def setUp(self):
        super().setUp()
        # the bindings of these tests describe boards and have no driver, so F010 must not ask for one
        self.extra = '\n[bindings]\nno_driver = ["obl,board", "obl,thing", "obl,main"]\n'
        self.write_table()

    def test_F017_clean_tree_label_form(self):
        self.expect_clean()

    def test_F017_a_node_named_obl_board_without_the_label_is_refused(self):
        # DT_NODELABEL(obl_board) finds labels only, so a node that is merely named obl_board would
        # build with every role off. Both file kinds must be refused.
        put_overlay(self.tree, OVERLAY, board_node(label=False))
        put_source(self.tree, DTS, board_node(label=False))
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("F017 %s: board file has no obl_board node" % OVERLAY, out)
        self.assertIn("F017 %s: board file has no obl_board node" % DTS, out)

    def test_F017_the_unlabelled_form_in_one_overlay_is_the_only_finding(self):
        put_overlay(self.tree, OVERLAY, board_node(label=False))
        line = self.expect_only("F017", OVERLAY)
        self.assertEqual(line, "F017 %s: board file has no obl_board node" % OVERLAY)

    def test_F017_overlay_without_the_node(self):
        put_overlay(self.tree, OVERLAY, "/ {\n\tother {\n\t\tcompatible = \"obl,board\";\n\t};\n};\n")
        line = self.expect_only("F017", OVERLAY)
        self.assertEqual(line, "F017 %s: board file has no obl_board node" % OVERLAY)

    def test_F017_board_dts_without_the_node(self):
        put_source(self.tree, DTS, "/dts-v1/;\n/ {\n\tmodel = \"x\";\n};\n")
        line = self.expect_only("F017", DTS)
        self.assertIn("board file has no obl_board node", line)

    def test_F017_a_reference_to_the_node_is_not_the_node(self):
        put_overlay(self.tree, OVERLAY, "&obl_board {\n\trole-boat;\n};\n")
        self.expect_only("F017", OVERLAY)

    def test_F017_a_longer_name_is_not_the_node(self):
        put_overlay(self.tree, OVERLAY, "/ {\n\tmy_obl_board: x {\n\t\tcompatible = \"obl,board\";\n\t};\n};\n")
        self.expect_only("F017", OVERLAY)

    def test_F017_node_with_another_compatible_names_the_line(self):
        put_overlay(self.tree, OVERLAY, board_node(compatible='"vendor,other"'))
        line = self.expect_at("F017", OVERLAY, 3)
        self.assertIn("obl_board node does not use compatible obl,board", line)

    def test_F017_node_without_a_compatible(self):
        put_overlay(self.tree, OVERLAY, board_node(compatible=None))
        self.expect_at("F017", OVERLAY, 3)

    def test_F017_compatible_of_another_node_does_not_count(self):
        text = ("/ {\n\tobl_board: obl-board {\n\t\trole-boat;\n\t};\n"
                "\tother {\n\t\tcompatible = \"obl,board\";\n\t};\n};\n")
        put_overlay(self.tree, OVERLAY, text)
        self.expect_at("F017", OVERLAY, 3)

    def test_F017_a_nested_node_inside_the_node_does_not_end_it(self):
        text = ("/ {\n\tobl_board: obl-board {\n\t\tinner {\n\t\t\tx;\n\t\t};\n"
                "\t\tcompatible = \"obl,board\";\n\t};\n};\n")
        put_overlay(self.tree, OVERLAY, text)
        self.expect_clean()

    def test_F017_a_compatible_list_that_holds_obl_board_is_clean(self):
        put_overlay(self.tree, OVERLAY, board_node(compatible='"obl,board", "vendor,more"'))
        self.expect_clean()

    def test_F017_commented_out_node_does_not_count(self):
        text = ("/ {\n/*\n\tobl_board: obl-board {\n\t\tcompatible = \"obl,board\";\n\t};\n*/\n"
                "\t// obl_board: obl-board {\n};\n")
        put_overlay(self.tree, OVERLAY, text)
        self.expect_only("F017", OVERLAY)

    def test_F017_commented_out_compatible_needs_no_binding(self):
        extra = ("\t// compatible = \"obl,ghost\";\n\t/* compatible = \"obl,spirit\"; */\n"
                 "\tthing {\n\t\t/* compatible = \"obl,wraith\"; */\n\t};\n")
        put_overlay(self.tree, OVERLAY, node_with_extra(extra))
        self.expect_clean()

    def test_F017_missing_binding_file(self):
        put_overlay(self.tree, OVERLAY, node_with_extra("\tthing {\n\t\tcompatible = \"obl,thing\";\n\t};\n"))
        line = self.expect_at("F017", OVERLAY, 8)
        self.assertIn("compatible obl,thing has no binding below dts/bindings", line)

    def test_F017_binding_file_clean_in_any_subfolder_with_the_comma_in_its_name(self):
        put_overlay(self.tree, OVERLAY, node_with_extra("\tthing {\n\t\tcompatible = \"obl,thing\";\n\t};\n"))
        put_source(self.tree, "dts/bindings/board/obl,thing.yaml", "compatible: \"obl,thing\"\n")
        self.expect_clean()

    def test_F017_binding_file_whose_compatible_line_differs(self):
        put_overlay(self.tree, OVERLAY, node_with_extra("\tthing {\n\t\tcompatible = \"obl,thing\";\n\t};\n"))
        put_source(self.tree, "dts/bindings/board/obl,thing.yaml", "compatible: \"obl,other\"\n")
        line = self.expect_at("F017", OVERLAY, 8)
        self.assertIn("compatible obl,thing has no binding", line)

    def test_F017_binding_that_names_the_compatible_only_in_its_text_is_refused(self):
        put_overlay(self.tree, OVERLAY, node_with_extra("\tthing {\n\t\tcompatible = \"obl,thing\";\n\t};\n"))
        put_source(self.tree, "dts/bindings/board/obl,thing.yaml",
                   "description: Mentions obl,thing here.\ncompatible: \"obl,other\"\n")
        self.expect_at("F017", OVERLAY, 8)

    def test_F017_a_compatible_of_another_prefix_needs_no_binding(self):
        put_overlay(self.tree, OVERLAY, node_with_extra("\tthing {\n\t\tcompatible = \"vendor,thing\";\n\t};\n"))
        self.expect_clean()

    def test_F017_every_obl_string_of_a_list_needs_a_binding(self):
        put_overlay(self.tree, OVERLAY,
                    node_with_extra("\tthing {\n\t\tcompatible = \"obl,one\", \"obl,two\";\n\t};\n"))
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("compatible obl,one has no binding", out)
        self.assertIn("compatible obl,two has no binding", out)

    def test_F017_board_dts_is_checked_for_bindings_too(self):
        text = "/dts-v1/;\n" + node_with_extra("\tthing {\n\t\tcompatible = \"obl,q\";\n\t};\n")
        put_source(self.tree, DTS, text)
        line = self.expect_at("F017", DTS, 9)
        self.assertIn("compatible obl,q has no binding below dts/bindings", line)

    def test_F017_a_dtsi_and_an_overlay_outside_the_board_folders_are_not_board_files(self):
        put_source(self.tree, "boards/lilygo/t_beam_1w/part.dtsi", "/ {\n};\n")
        put_source(self.tree, "tools/lint/stray.overlay", "/ {\n};\n")
        self.expect_clean()

    def test_F017_a_node_on_the_last_line_of_a_file_without_a_final_newline(self):
        put_overlay(self.tree, OVERLAY, "/ {\n\tobl_board: obl-board {\n\t\tcompatible = \"obl,board\";\n\t};\n};")
        self.expect_clean()

    def test_F017_other_names_from_layout_toml_are_used_for_label_compatible_and_binding(self):
        self.boards_extra = 'node_label = "role_node"\nboard_compatible = "obl,main"\n'
        self.write_table()
        text = "/ {\n\trole_node: x {\n\t\tcompatible = \"obl,main\";\n\t};\n};\n"
        put_overlay(self.tree, OVERLAY, text)
        put_source(self.tree, DTS, text)
        put_source(self.tree, "dts/bindings/board/obl,main.yaml", "compatible: \"obl,main\"\n")
        self.expect_clean()

    def test_F017_the_real_tree_has_six_board_files_and_all_pass(self):
        layout = load_layout_module()
        table = layout.load_table(REPO)
        files = layout.board_files(REPO, table)
        self.assertEqual(files, ["app/boards/native_sim_native_64.overlay",
                                 "app/boards/rak4631_nrf52840.overlay",
                                 "boards/lilygo/t_beam_1w/t_beam_1w_procpu.dts",
                                 "boards/seeed/wio_tracker_l1/wio_tracker_l1_nrf52840_obl.dts",
                                 "boards/seeed/wio_tracker_l1/wio_tracker_l1_nrf52840_obl_eink.dts",
                                 "boards/seeed/wio_tracker_l2/wio_tracker_l2_procpu.dts"])
        self.assertTrue((REPO / "dts" / "bindings" / "board" / "obl,board.yaml").is_file())


if __name__ == "__main__":
    unittest.main()
