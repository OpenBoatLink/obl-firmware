# SPDX-License-Identifier: Apache-2.0
add_subdirectory_ifdef(CONFIG_OBLFW_BUS bus)
add_subdirectory_ifdef(CONFIG_OBLFW_CAPS caps)
add_subdirectory_ifdef(CONFIG_OBLFW_GNSS_FEED gnss_feed)
