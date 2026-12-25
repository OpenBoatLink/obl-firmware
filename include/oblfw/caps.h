/* SPDX-License-Identifier: Apache-2.0 */
/*
 * What this board can do, which roles it may play, and the versions of the
 * image. Everything is known when the firmware is built.
 */
#ifndef OBLFW_CAPS_H_
#define OBLFW_CAPS_H_

#include <stdint.h>

/* Abilities, one bit each. */
#define OBLFW_CAP_TIME_PULSE      (1u << 0)  /* time pulse of the receiver on a pin */
#define OBLFW_CAP_POWER_AMPLIFIER (1u << 1)
#define OBLFW_CAP_RADIO           (1u << 2)
#define OBLFW_CAP_GNSS            (1u << 3)
#define OBLFW_CAP_USB             (1u << 4)
#define OBLFW_CAP_BLUETOOTH       (1u << 5)
#define OBLFW_CAP_SCREEN          (1u << 6)
#define OBLFW_CAP_BUTTON          (1u << 7)
#define OBLFW_CAP_LED             (1u << 8)
#define OBLFW_CAP_RECORD_FLASH    (1u << 9)
#define OBLFW_CAP_EXTRA_RAM       (1u << 10)
#define OBLFW_CAP_COUNT           11u

/* Roles the board may play, one bit each. */
#define OBLFW_ROLE_BIT_BOAT      (1u << 0)
#define OBLFW_ROLE_BIT_COMMITTEE (1u << 1)
#define OBLFW_ROLE_BIT_STATION   (1u << 2)
#define OBLFW_ROLE_BIT_MARK      (1u << 3)
#define OBLFW_ROLE_BIT_SAFETY    (1u << 4)
#define OBLFW_ROLE_BIT_COUNT     5u

struct oblfw_caps {
	const char *board;        /* name for people */
	uint32_t abilities;       /* OBLFW_CAP_* */
	uint32_t roles;           /* OBLFW_ROLE_BIT_* */
	const char *fw_version;   /* "major.minor.patch" of this firmware */
	uint32_t core_version;    /* obl-core: major << 16 | minor << 8 | patch */
	const char *spec_version; /* specification this firmware is built for */
};

/* The abilities of this board. Never NULL; the content never changes. */
const struct oblfw_caps *oblfw_caps_get(void);

/* Short name of ability or role number `bit` (0 for the first), NULL past the last. */
const char *oblfw_caps_ability_name(uint32_t bit);
const char *oblfw_caps_role_name(uint32_t bit);

#endif /* OBLFW_CAPS_H_ */
