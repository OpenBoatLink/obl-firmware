# SPDX-License-Identifier: Apache-2.0
cmake_minimum_required(VERSION 3.20.0)

set(track ${CMAKE_CURRENT_SOURCE_DIR}/../../../data/tracks/synthetic_1hz.csv)
if(TRACK_BY_OPTION)
  # The program starts as if --gnss-track=<file> had been typed.
  set(CONFIG_NATIVE_EXTRA_CMDLINE_ARGS "\"--gnss-track=${track}\"" CACHE STRING "")
endif()

find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(oblfw_test_gnss_sim)

target_sources(app PRIVATE src/main.c)
generate_inc_file_for_target(app ${track} ${ZEPHYR_BINARY_DIR}/include/generated/track.inc)
