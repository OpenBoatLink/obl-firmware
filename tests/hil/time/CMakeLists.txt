# SPDX-License-Identifier: Apache-2.0
cmake_minimum_required(VERSION 3.20.0)
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(oblfw_hil_time)

target_sources(app PRIVATE src/main.c src/pulse.c src/load.c)
target_sources_ifdef(CONFIG_OBLFW_GNSS_FEED app PRIVATE src/feed.c)
if(NOT CONFIG_BT_CTLR_CRYPTO AND NOT CONFIG_BT_HOST_CRYPTO)
  target_sources(app PRIVATE src/bt_random.c)
endif()

# The restart into the USB mode of the factory bootloader, as in the application.
set(APP_SRC ${CMAKE_CURRENT_SOURCE_DIR}/../../../app/src)
target_include_directories(app PRIVATE ${APP_SRC})
target_sources_ifdef(CONFIG_OBLFW_USB_TOUCH app PRIVATE ${APP_SRC}/usb_touch.c)
