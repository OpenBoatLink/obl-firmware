# SPDX-License-Identifier: Apache-2.0
cmake_minimum_required(VERSION 3.20.0)
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(oblfw_contract_hwtime)

target_sources(app PRIVATE src/main.c)
target_sources_ifdef(CONFIG_OBLFW_HWTIME_SIM app PRIVATE src/fixture_sim.c)
target_sources_ifdef(CONFIG_OBLFW_HWTIME_SOFT app PRIVATE src/fixture_soft.c)
