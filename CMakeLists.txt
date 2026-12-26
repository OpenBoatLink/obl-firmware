# SPDX-License-Identifier: Apache-2.0
#
# Module entry: Zephyr reads this file in every build of the workspace. Each
# component is added only when its Kconfig symbol is on.
zephyr_include_directories(include)

# The driver interfaces of this repository extend those of Zephyr, so Zephyr's
# generator has to see them.
zephyr_syscall_include_directories(include/oblfw)

add_subdirectory(lib)
add_subdirectory(drivers)
add_subdirectory(subsys)
