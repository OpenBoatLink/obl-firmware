# SPDX-License-Identifier: Apache-2.0
#
# Read by every build with --sysbuild (zephyr/module.yml). It acts only when
# MCUboot is part of the build: it refuses settings and keys that must never
# reach a device, and gives both images our settings and the final flash map.

if(SB_CONFIG_BOOTLOADER_MCUBOOT)
  set(key_help "Make a developer key once, outside the repository: imgtool keygen -t ecdsa-p256 -k <file>. "
               "Then set the environment variable OBLFW_SIGNING_KEY to that file.")
  string(CONCAT key_help ${key_help})

  if(NOT SB_CONFIG_MCUBOOT_MODE_SWAP_USING_OFFSET OR NOT SB_CONFIG_BOOT_SIGNATURE_TYPE_ECDSA_P256)
    message(FATAL_ERROR "This project uses MCUboot with swap using offset and ECDSA P-256 only.")
  endif()
  if("${SB_CONFIG_BOOT_SIGNATURE_KEY_FILE}" STREQUAL "")
    message(FATAL_ERROR "No signing key. ${key_help}")
  endif()
  if("${SB_CONFIG_BOOT_SIGNATURE_KEY_FILE}" MATCHES "root-[^/\\\\]*\\.pem")
    message(FATAL_ERROR "The keys that come with MCUboot are public and never sign our images. ${key_help}")
  endif()

  # Cache variables, because MCUboot was added before this file is read.
  if(NOT DEFINED mcuboot_APPLICATION_CONFIG_DIR)
    set(mcuboot_APPLICATION_CONFIG_DIR ${CMAKE_CURRENT_LIST_DIR}/mcuboot CACHE INTERNAL "")
  endif()
  if("${BOARD}${BOARD_QUALIFIERS}" MATCHES "nrf52840/obl")
    set(final_map ${CMAKE_CURRENT_LIST_DIR}/../dts/oblfw/final-map-nrf52840.overlay)
    foreach(image mcuboot ${DEFAULT_IMAGE})
      set(${image}_EXTRA_DTC_OVERLAY_FILE ${final_map} CACHE INTERNAL "")
    endforeach()
  endif()
endif()
