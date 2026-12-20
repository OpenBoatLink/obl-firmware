# SPDX-License-Identifier: Apache-2.0
"""F003: no board, chip or architecture symbol (CONFIG_BOARD_*, CONFIG_SOC_*, CONFIG_ARM, CONFIG_XTENSA, ...) in C code."""

import tomllib
import unittest

from _fixtures import REPO, LayoutCase, load_layout_module, put_c

TARGET = "subsys/svc_b/svc_b.c"


class F003Tests(LayoutCase):
    def setUp(self):
        super().setUp()
        # F013 is not under test here: its prefix is moved away from the symbols of these cases,
        # which are used without a Kconfig definition on purpose
        self.extra = '\n[kconfig]\nprefix = "NOT_USED_HERE_"\n'
        self.write_table()

    def write(self, body):
        put_c(self.tree, TARGET, body)

    def test_F003_clean_tree(self):
        self.expect_clean()

    def test_F003_symbol_in_every_kind_of_use(self):
        cases = {
            "#if CONFIG_BOARD_ACME": "CONFIG_BOARD_ACME",
            "#ifdef CONFIG_SOC_NRF52840": "CONFIG_SOC_NRF52840",
            "#ifndef CONFIG_ARCH_ARM": "CONFIG_ARCH_ARM",
            "#if defined(CONFIG_SOC_SERIES_X) && 1": "CONFIG_SOC_SERIES_X",
            "#elif defined CONFIG_ARCH_RISCV": "CONFIG_ARCH_RISCV",
            "int a = IS_ENABLED(CONFIG_BOARD_X);": "CONFIG_BOARD_X",
            "int b = CONFIG_SOC_Y;": "CONFIG_SOC_Y",
            "#define BOARD_ON CONFIG_BOARD_Z": "CONFIG_BOARD_Z",
        }
        for text, symbol in cases.items():
            with self.subTest(text):
                self.write("int before;\n%s\n" % text)
                line = self.expect_at("F003", TARGET, 3)
                self.assertTrue(line.endswith("%s in C code" % symbol), line)

    def test_F003_the_architecture_and_cpu_symbols_of_zephyr_fire(self):
        for symbol in ("CONFIG_ARM", "CONFIG_ARM64", "CONFIG_XTENSA", "CONFIG_RISCV", "CONFIG_X86", "CONFIG_ARCH",
                       "CONFIG_CPU_CORTEX_M4", "CONFIG_CPU_CORTEX_M", "CONFIG_ARMV7_M_ARMV8_M_MAINLINE"):
            for text in ("#ifdef %s" % symbol, "int a = IS_ENABLED(%s);" % symbol, "#if defined(%s) && 1" % symbol):
                with self.subTest(text):
                    self.write("int before;\n%s\n" % text)
                    line = self.expect_at("F003", TARGET, 3)
                    self.assertTrue(line.endswith("%s in C code" % symbol), line)

    def test_F003_the_bare_board_and_soc_symbols_fire(self):
        for symbol in ("CONFIG_BOARD", "CONFIG_SOC"):
            with self.subTest(symbol):
                self.write("int before;\n#ifdef %s\n#endif\n" % symbol)
                line = self.expect_at("F003", TARGET, 3)
                self.assertTrue(line.endswith("%s in C code" % symbol), line)

    def test_F003_the_real_lists_and_the_defaults_are_the_same(self):
        data = tomllib.loads((REPO / "tools" / "lint" / "layout.toml").read_text(encoding="utf-8"))
        defaults = load_layout_module().RULE_DEFAULTS
        for key in ("board_symbol_prefixes", "board_symbol_names"):
            self.assertEqual(data["rules"][key], defaults[key], key)
        for name in ("CONFIG_BOARD", "CONFIG_SOC", "CONFIG_ARM", "CONFIG_XTENSA", "CONFIG_RISCV", "CONFIG_X86"):
            self.assertIn(name, defaults["board_symbol_names"])
        self.assertIn("CONFIG_CPU_CORTEX_", defaults["board_symbol_prefixes"])

    def test_F003_two_symbols_on_one_line_are_two_findings(self):
        self.write("int a = CONFIG_BOARD_A + CONFIG_SOC_B;\n")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("CONFIG_BOARD_A in C code", out)
        self.assertIn("CONFIG_SOC_B in C code", out)

    def test_F003_text_in_a_comment_or_string_is_not_code(self):
        self.write("/* CONFIG_BOARD_X */\n// CONFIG_SOC_Y\nconst char *s = \"CONFIG_ARCH_Z\";\nchar c = 'C';\n")
        self.expect_clean()

    def test_F003_near_misses(self):
        for text in ("int a = CONFIG_SOCKETS;", "int b = CONFIG_BOARDS;", "int c = CONFIG_ARCHIVE;",
                     "int d = CONFIG_BOARD_;", "int e = XCONFIG_BOARD_X;", "int f = MY_CONFIG_SOC_X;",
                     "int h = CONFIG_OBLFW_BOARD_X;", "int i = config_board_x;", "int j = CONFIG_ARMOUR;",
                     "int k = CONFIG_X860;", "int l = CONFIG_CPU_CORTEXT;", "int m = XCONFIG_ARM;",
                     "int n = MY_CONFIG_XTENSA;", "int o = CONFIG_RISCVS;", "int p = CONFIG_SOC_;"):
            with self.subTest(text):
                self.write(text + "\n")
                self.expect_clean()

    def test_F003_applies_to_headers_drivers_and_the_app(self):
        put_c(self.tree, "include/oblfw/svc_b.h", "#if CONFIG_BOARD_A\n#endif\n")
        put_c(self.tree, "drivers/radio/chipx/chipx.c", "#ifdef CONFIG_SOC_B\n#endif\n")
        put_c(self.tree, "app/main.c", "#ifdef CONFIG_ARCH_C\n#endif\n")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        for path in ("include/oblfw/svc_b.h", "drivers/radio/chipx/chipx.c", "app/main.c"):
            self.assertIn("F003 %s:2:" % path, out)

    def test_F003_line_after_a_block_comment_and_a_continued_line_comment(self):
        self.write("/* a\n b */\n// c \\\n d\n#if CONFIG_BOARD_X\n#endif\n")
        self.expect_at("F003", TARGET, 6)

    def test_F003_line_in_a_crlf_file(self):
        (self.tree / TARGET).write_bytes(b"/* SPDX */\r\n/* a\r\n b */\r\n#if CONFIG_SOC_X\r\n#endif\r\n")
        self.expect_at("F003", TARGET, 4)

    def test_F003_symbol_split_by_a_line_splice_still_fires(self):
        self.write("int a;\nint b = CONFIG_BOARD\\\n_X;\n")
        self.expect_at("F003", TARGET, 3)

    def test_F003_conditions_in_boards_and_dts_folders_are_not_scanned(self):
        put_c(self.tree, "boards/acme/b1_board/b1.h", "#if CONFIG_BOARD_B1\n#endif\n")
        self.add_folder("boards/acme/b1_board")
        self.write_table()
        # F015 refuses the C header itself; the one finding line shows that F003 did not scan it
        self.expect_only("F015", "boards/acme/b1_board/b1.h")


if __name__ == "__main__":
    unittest.main()
