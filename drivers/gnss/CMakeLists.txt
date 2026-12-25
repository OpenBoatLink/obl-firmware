# SPDX-License-Identifier: Apache-2.0
zephyr_library()
zephyr_library_sources(common/gnss.c)
zephyr_library_sources_ifdef(CONFIG_OBLFW_GNSS_SIM sim/gnss_sim.c sim/track.c)

# The second file runs on the side of the host, outside Zephyr.
if(CONFIG_OBLFW_GNSS_SIM_TRACK_FILE)
  zephyr_library_sources(sim/track_file.c)
  target_sources(native_simulator INTERFACE ${CMAKE_CURRENT_SOURCE_DIR}/sim/track_file_bottom.c)
endif()
