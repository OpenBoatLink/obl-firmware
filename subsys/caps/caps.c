/* SPDX-License-Identifier: Apache-2.0 */
/*
 * Board abilities, read from the devicetree when the firmware is built.
 *
 * A node counts even while it is disabled: a board describes its hardware
 * before the driver for it exists.
 */
#include <zephyr/devicetree.h>
#include <zephyr/sys/util.h>
#include <zephyr/toolchain.h>
#include <obl/base.h>
#include <oblfw/caps.h>

#if __has_include(<zephyr/app_version.h>)
#include <zephyr/app_version.h>
#define FW_VERSION APP_VERSION_STRING
#else
#define FW_VERSION "0.0.0" /* an application without a VERSION file, such as a unit test */
#endif

/*
 * The specification version that this firmware is built for (D-01). It is
 * one local define because obl-core offers no symbol for it yet; replace it
 * when obl-core does (assumption A13 of the Phase 1 research).
 */
#define OBLFW_SPEC_VERSION "0.7.1"

#define BOARD_NODE DT_NODELABEL(obl_board)

BUILD_ASSERT(DT_NODE_EXISTS(BOARD_NODE),
	     "no obl_board node: build for an OBL board target, for example the variant /obl of the board");

#define HAS_ALIAS(name) DT_NODE_EXISTS(DT_ALIAS(name))

/* The pulse pin moves to the node of chosen obl,hwtime when the time driver exists. */
#define HAS_PULSE                                                                                  \
	(DT_NODE_HAS_PROP(BOARD_NODE, pps_gpios) || DT_NODE_HAS_PROP(DT_CHOSEN(obl_hwtime), pps_gpios))
#define HAS_RADIO     HAS_ALIAS(lora0)
#define HAS_GNSS      HAS_ALIAS(gnss)
#define HAS_USB       HAS_ALIAS(obl_usb)
#define HAS_BLUETOOTH DT_HAS_CHOSEN(zephyr_bt_hci)
/* The chip file always has the node; the board gives the size of the part that is fitted. */
#define HAS_EXTRA_RAM (DT_PROP_OR(DT_NODELABEL(psram0), size, 0) > 0)

#define LISTS(role) DT_PROP(BOARD_NODE, role)

/* What each role needs. The pulse needs follow TIME-03: only a boat works on derived time. */
BUILD_ASSERT(!LISTS(role_boat) || (HAS_RADIO && HAS_GNSS),
	     "role boat needs a radio (alias lora0) and a receiver (alias gnss)");
BUILD_ASSERT(!LISTS(role_committee) || HAS_PULSE,
	     "role committee needs a time pulse (pps-gpios of obl_board)");
BUILD_ASSERT(!LISTS(role_committee) || HAS_RADIO, "role committee needs a radio (alias lora0)");
BUILD_ASSERT(!LISTS(role_committee) || HAS_BLUETOOTH || HAS_USB,
	     "role committee needs Bluetooth (chosen zephyr,bt-hci) or USB (alias obl-usb)");
BUILD_ASSERT(!LISTS(role_station) || HAS_PULSE,
	     "role station needs a time pulse (pps-gpios of obl_board)");
BUILD_ASSERT(!LISTS(role_station) || (HAS_RADIO && HAS_USB),
	     "role station needs a radio (alias lora0) and USB (alias obl-usb)");
BUILD_ASSERT(!LISTS(role_mark) || HAS_PULSE,
	     "role mark needs a time pulse (pps-gpios of obl_board)");
BUILD_ASSERT(!LISTS(role_mark) || (HAS_RADIO && HAS_GNSS),
	     "role mark needs a radio (alias lora0) and a receiver (alias gnss)");
BUILD_ASSERT(!LISTS(role_safety) || HAS_PULSE,
	     "role safety needs a time pulse (pps-gpios of obl_board)");
BUILD_ASSERT(!LISTS(role_safety) || (HAS_RADIO && HAS_GNSS),
	     "role safety needs a radio (alias lora0) and a receiver (alias gnss)");

#define BIT_IF(cond, bit) ((cond) ? (bit) : 0u)

static struct oblfw_caps caps = {
	.board = DT_PROP(BOARD_NODE, board_name),
	.abilities = BIT_IF(HAS_PULSE, OBLFW_CAP_TIME_PULSE) |
		     BIT_IF(DT_PROP(BOARD_NODE, power_amplifier), OBLFW_CAP_POWER_AMPLIFIER) |
		     BIT_IF(HAS_RADIO, OBLFW_CAP_RADIO) |
		     BIT_IF(HAS_GNSS, OBLFW_CAP_GNSS) |
		     BIT_IF(HAS_USB, OBLFW_CAP_USB) |
		     BIT_IF(HAS_BLUETOOTH, OBLFW_CAP_BLUETOOTH) |
		     BIT_IF(DT_HAS_CHOSEN(zephyr_display), OBLFW_CAP_SCREEN) |
		     BIT_IF(HAS_ALIAS(sw0), OBLFW_CAP_BUTTON) |
		     BIT_IF(HAS_ALIAS(led0), OBLFW_CAP_LED) |
		     BIT_IF(DT_NODE_EXISTS(DT_NODELABEL(record_partition)), OBLFW_CAP_RECORD_FLASH) |
		     BIT_IF(HAS_EXTRA_RAM, OBLFW_CAP_EXTRA_RAM),
	.roles = BIT_IF(LISTS(role_boat), OBLFW_ROLE_BIT_BOAT) |
		 BIT_IF(LISTS(role_committee), OBLFW_ROLE_BIT_COMMITTEE) |
		 BIT_IF(LISTS(role_station), OBLFW_ROLE_BIT_STATION) |
		 BIT_IF(LISTS(role_mark), OBLFW_ROLE_BIT_MARK) |
		 BIT_IF(LISTS(role_safety), OBLFW_ROLE_BIT_SAFETY),
	.fw_version = FW_VERSION,
	.spec_version = OBLFW_SPEC_VERSION,
};

/* In the order of the bits in caps.h. */
static const char *const ability_names[] = {
	"time-pulse", "power-amplifier", "radio",  "gnss", "usb",          "bluetooth",
	"screen",     "button",          "led",    "record-flash", "extra-ram",
};
static const char *const role_names[] = {"boat", "committee", "station", "mark", "safety"};

BUILD_ASSERT(ARRAY_SIZE(ability_names) == OBLFW_CAP_COUNT);
BUILD_ASSERT(ARRAY_SIZE(role_names) == OBLFW_ROLE_BIT_COUNT);

const struct oblfw_caps *oblfw_caps_get(void)
{
	caps.core_version = obl_base_version(); /* the same value at every call */
	return &caps;
}

const char *oblfw_caps_ability_name(uint32_t bit)
{
	return bit < ARRAY_SIZE(ability_names) ? ability_names[bit] : NULL;
}

const char *oblfw_caps_role_name(uint32_t bit)
{
	return bit < ARRAY_SIZE(role_names) ? role_names[bit] : NULL;
}
