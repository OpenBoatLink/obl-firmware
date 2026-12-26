# SPDX-License-Identifier: Apache-2.0
zephyr_library()
zephyr_library_sources(common/hwtime.c)
zephyr_library_sources_ifdef(CONFIG_OBLFW_HWTIME_ESP32S3 esp32s3/hwtime_esp32s3.c)
zephyr_library_sources_ifdef(CONFIG_OBLFW_HWTIME_NRF nrf/hwtime_nrf.c)
zephyr_library_sources_ifdef(CONFIG_OBLFW_HWTIME_SIM sim/hwtime_sim.c)
zephyr_library_sources_ifdef(CONFIG_OBLFW_HWTIME_SOFT soft/hwtime_soft.c)
