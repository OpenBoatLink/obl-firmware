# SPDX-License-Identifier: Apache-2.0
"""F005: plain C (lib and third_party) includes no Zephyr header and no obl-core header."""

import tomllib
import unittest

from _fixtures import REPO, LayoutCase, component, load_layout_module, put_c


class F005Tests(LayoutCase):
    def test_F005_clean_tree(self):
        self.expect_clean()

    def test_F005_zephyr_include_in_a_plain_file(self):
        put_c(self.tree, "lib/frame/frame.c", "#include <stdint.h>\n#include <zephyr/kernel.h>\n")
        line = self.expect_at("F005", "lib/frame/frame.c", 3)
        self.assertIn("plain C code includes zephyr/kernel.h", line)

    def test_F005_obl_core_include_in_a_plain_file_is_reported_once(self):
        put_c(self.tree, "lib/frame/frame.c", "#include <obl/base.h>\n")
        self.expect_only("F005", "lib/frame/frame.c", 2)

    def test_F005_every_zephyr_prefix_counts(self):
        for operand in ("zephyr/devicetree.h", "nrfx_gpiote.h", "hal/nrf_gpio.h"):
            with self.subTest(operand):
                put_c(self.tree, "lib/frame/frame.c", "#include <%s>\n" % operand)
                self.expect_at("F005", "lib/frame/frame.c", 2)

    def test_F005_the_headers_of_the_chip_vendors_and_of_the_generated_configuration_count(self):
        # hal_espressif (esp_*, soc/, driver/), hal_nordic (nrf*), CMSIS, and the headers that Zephyr generates
        # or takes from the SoC folder (autoconf.h, soc.h)
        for operand in ("esp_rom_sys.h", "soc/soc.h", "nrf52840.h", "nrf_gpio.h", "soc.h", "autoconf.h",
                        "cmsis_core.h", "driver/gpio.h"):
            with self.subTest(operand):
                put_c(self.tree, "lib/frame/frame.c", "#include <%s>\n" % operand)
                line = self.expect_at("F005", "lib/frame/frame.c", 2)
                self.assertIn("plain C code includes %s" % operand, line)

    def test_F005_near_misses_of_the_vendor_prefixes_and_the_c_library_stay_clean(self):
        put_c(self.tree, "lib/frame/frame.c",
              "#include <stdint.h>\n#include <string.h>\n#include <stdlib.h>\n#include <socket.h>\n"
              "#include <drivers.h>\n#include <esp.h>\n#include <autoconfig.h>\n#include <cmsis.h>\n")
        self.expect_clean()

    def test_F005_the_real_prefix_list_and_the_default_are_the_same(self):
        data = tomllib.loads((REPO / "tools" / "lint" / "layout.toml").read_text(encoding="utf-8"))
        self.assertEqual(data["rules"]["zephyr_prefixes"], load_layout_module().RULE_DEFAULTS["zephyr_prefixes"])

    def test_F005_header_of_a_plain_component_is_checked_too(self):
        put_c(self.tree, "include/oblfw/frame.h", "#include <zephyr/kernel.h>\n")
        self.expect_at("F005", "include/oblfw/frame.h", 2)

    def test_F005_own_quoted_include_and_c_library_are_clean(self):
        put_c(self.tree, "lib/frame/frame_priv.h", "#define FRAME_PRIV 1\n")
        put_c(self.tree, "lib/frame/frame.c",
              '#include <stdint.h>\n#include <string.h>\n#include "frame_priv.h"\n#include <oblfw/frame.h>\n')
        self.expect_clean()

    def test_F005_zephyr_include_in_a_driver_file_is_not_an_F005_finding(self):
        put_c(self.tree, "drivers/radio/common/radio_common.c", "#include <zephyr/kernel.h>\n#include <oblfw/radio.h>\n")
        self.expect_clean()

    def test_F005_names_inside_comments_and_strings_do_not_count(self):
        put_c(self.tree, "lib/frame/frame.c",
              '/* #include <zephyr/kernel.h> */\n// #include <obl/base.h>\nconst char *s = "<zephyr/kernel.h>";\n')
        self.expect_clean()

    def test_F005_near_miss_name_that_only_starts_like_the_prefix(self):
        put_c(self.tree, "lib/frame/frame.c", "#include <zephyrlike.h>\n#include <oblique.h>\n")
        self.expect_clean()

    def test_F005_a_second_plain_component_is_checked_as_well(self):
        self.components.append(component("third", "third_party/qr", 0, "plain"))
        self.add_folder("third_party/qr")
        self.write_table()
        put_c(self.tree, "third_party/qr/qr.c", "#include <zephyr/sys/util.h>\n")
        self.expect_at("F005", "third_party/qr/qr.c", 2)


if __name__ == "__main__":
    unittest.main()
