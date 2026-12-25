# SPDX-License-Identifier: Apache-2.0
"""Tests of tools/flash/check_map.py: each kind of difference must be found."""

import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("check_map", HERE / "check_map.py")
check_map = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check_map)

BOARD = "testboard/chip"

DTS = """/dts-v1/;
/* node '/' { defined in a file */
/ {
	model = "a { strange; } name";
	soc {
		flash0: flash@0 {
			reg = < 0x0 0x100000 >; /* in x.dtsi:1 */
			partitions {
				ranges;
				boot_partition: partition@0 {
					label = "mcuboot";
					reg = < 0x0 0x10000 >; /* in x.dtsi:2 */
				};
				slot0_partition: partition@10000 {
					reg = < 0x10000 0x20000 >;
				};
			};
		};
	};
	keep: sram@2000 {
		reg = < 0x2000 0x100 >;
		zephyr,memory-region = "Keep";
		retainedmem {
			kept_log: retention@10 {
				compatible = "zephyr,retention";
				reg = < 0x10 0xf0 >;
			};
		};
	};
};
"""

DOC = """# Maps

<!-- map boards="testboard/chip" mcuboot="any" reserve="4096" -->

| Name | Flash | Offset | Size | Use |
|---|---|---|---|---|
| `boot_partition` | flash0 | 0x000000 | 0x010000 | MCUboot |
| `slot0_partition` | flash0 | 0x010000 | 0x020000 | application |
| `kept_log` | RAM | 0x002010 | 0x0000F0 | log |

## Other
| `not_a_partition` | text |
"""

BUDGETS = """[board."testboard/chip".base]
flash_max = 126976
[board."testboard/chip".mcuboot]
flash_max = 65536
"""


class CheckMapTests(unittest.TestCase):
    def go(self, app=DTS, boot=None, doc=DOC, budgets=BUDGETS, board=BOARD):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, text in (("app", app), ("mcuboot", boot)):
                if text is not None:
                    (root / name / "zephyr").mkdir(parents=True)
                    (root / name / "zephyr" / "zephyr.dts").write_text(text, encoding="utf-8")
            (root / "doc.md").write_text(doc, encoding="utf-8")
            (root / "b.toml").write_text(budgets, encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = check_map.main(["--build-dir", tmp, "--board", board,
                                       "--doc", str(root / "doc.md"), "--budgets", str(root / "b.toml")])
            return code, out.getvalue()

    def finds(self, rule, text, **files):
        code, out = self.go(**files)
        self.assertEqual(code, 1, out)
        self.assertIn(rule + " ", out)
        self.assertIn(text, out)

    def cannot_run(self, text, **files):
        code, out = self.go(**files)
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("M000 "), out)
        self.assertIn(text, out)

    def test_equal_maps_pass(self):
        self.assertEqual(self.go(), (0, "flash map: ok (%s)\n" % BOARD))
        self.assertEqual(self.go(boot=DTS)[0], 0)

    def test_moved_partition(self):
        self.finds("M001", "slot0_partition is", app=DTS.replace("0x10000 0x20000", "0x11000 0x20000"))

    def test_changed_size(self):
        self.finds("M001", "slot0_partition is", app=DTS.replace("0x10000 0x20000", "0x10000 0x21000"))

    def test_partition_missing_in_the_build(self):
        self.finds("M001", "extra_partition is in the document but not in the application",
                   doc=DOC.replace("| `kept_log`", "| `extra_partition` | flash0 | 0x40000 | 0x1000 | x |\n| `kept_log`"))

    def test_partition_missing_in_the_document(self):
        extra = "new_partition: partition@40000 {\nreg = < 0x40000 0x1000 >;\n};\nslot0_partition: partition@10000"
        self.finds("M001", "new_partition is in the application but not in the document",
                   app=DTS.replace("slot0_partition: partition@10000", extra))

    def test_partition_on_another_flash_chip(self):
        self.finds("M001", "boot_partition is", app=DTS.replace("flash0: flash@0", "other: flash@0"))

    def test_moved_kept_ram(self):
        self.finds("M001", "kept_log is", app=DTS.replace("0x2000 0x100", "0x3000 0x100"))

    def test_mcuboot_differs_from_the_application(self):
        self.finds("M002", "kept_log is", boot=DTS.replace("0x10 0xf0", "0x20 0xe0"))

    def test_overlap(self):
        self.finds("M003", "boot_partition and slot0_partition overlap",
                   app=DTS.replace("0x0 0x10000 >", "0x0 0x10001 >"))

    def test_wrong_application_limit(self):
        self.finds("M004", "flash_max of base", budgets=BUDGETS.replace("126976", "131072"))

    def test_wrong_bootloader_limit(self):
        self.finds("M004", "flash_max of mcuboot", budgets=BUDGETS.replace("65536", "65535"))

    def test_map_is_chosen_by_the_bootloader(self):
        two = DOC.replace('"any"', '"no"') + DOC.replace('"any"', '"yes"').replace("0x020000", "0x030000")
        self.assertEqual(self.go(doc=two)[0], 0)
        self.finds("M001", "slot0_partition is", doc=two, boot=DTS)

    def test_factory_bootloader_does_not_set_our_limit(self):
        self.assertEqual(self.go(doc=DOC.replace('"any"', '"no"'), budgets=BUDGETS.replace("65536", "1"))[0], 0)

    def test_cannot_run(self):
        self.cannot_run("0 maps", board="other/chip")
        self.cannot_run("2 maps", doc=DOC + DOC)
        self.cannot_run("no rows", doc=DOC.split("| Name")[0])
        self.cannot_run("zephyr.dts cannot be read", app=None)
        self.cannot_run("not complete", app=DTS[:-4])
        self.cannot_run("no partition", app="/ {\n};\n")
        self.cannot_run("not a valid table row", doc=DOC.replace("0x010000 | 0x020000", "0x010000 | 128K"))
        self.cannot_run("marker", doc=DOC.replace('reserve="4096"', ""))
        self.cannot_run("no entry", budgets="[board.x.base]\nflash_max = 1\n")
        self.cannot_run("no set base", budgets=BUDGETS.replace(".base", ".other"))
        self.cannot_run("not valid TOML", budgets="[board")

    def test_the_real_document_can_be_read(self):
        maps = check_map.load_maps((check_map.REPO / "docs" / "flash-maps.md").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(maps), 4)
        for one in maps:
            self.assertEqual(check_map.overlaps(one["rows"]), [])


if __name__ == "__main__":
    unittest.main()
