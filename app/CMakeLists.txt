# SPDX-License-Identifier: Apache-2.0
#
# The application is thin and holds no logic of its own. The protocol comes
# from obl-core, which enters through its Zephyr module (CONFIG_OBL in prj.conf).
cmake_minimum_required(VERSION 3.20.0)
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(obl_firmware)

target_sources(app PRIVATE src/main.c)
target_sources_ifdef(CONFIG_OBLFW_START_CHECK app PRIVATE src/start_check.c)
target_sources_ifdef(CONFIG_OBLFW_GNSS_FEED app PRIVATE src/time_report.c)
target_sources_ifdef(CONFIG_OBLFW_USB_TOUCH app PRIVATE src/usb_touch.c)
