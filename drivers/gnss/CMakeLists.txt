# SPDX-License-Identifier: Apache-2.0
zephyr_library()
zephyr_library_sources(common/gnss.c)
zephyr_library_sources_ifdef(CONFIG_OBLFW_GNSS_SIM sim/gnss_sim.c sim/track.c)

# The helpers for NMEA messages are private headers of Zephyr's receiver drivers.
if(CONFIG_OBLFW_GNSS_L76K)
  zephyr_library_include_directories(${ZEPHYR_BASE}/drivers/gnss)
  zephyr_library_sources(l76k/gnss_l76k.c)
endif()

# The second file runs on the side of the host, outside Zephyr.
if(CONFIG_OBLFW_GNSS_SIM_TRACK_FILE)
  zephyr_library_sources(sim/track_file.c)
  target_sources(native_simulator INTERFACE ${CMAKE_CURRENT_SOURCE_DIR}/sim/track_file_bottom.c)
endif()
