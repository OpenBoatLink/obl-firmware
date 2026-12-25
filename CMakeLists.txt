# SPDX-License-Identifier: Apache-2.0
#
# Module entry: Zephyr reads this file in every build of the workspace. Each
# component is added only when its Kconfig symbol is on.
zephyr_include_directories(include)

add_subdirectory_ifdef(CONFIG_OBLFW_CAPS subsys/caps)
