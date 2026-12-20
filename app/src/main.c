/* SPDX-License-Identifier: Apache-2.0 */
/*
 * The empty application of Phase 1: it prints the three version numbers that
 * the firmware keeps apart (D-05) and does nothing else.
 *
 * Firmware version:      APP_VERSION_STRING, from app/VERSION (D-14).
 * Library version:       obl_base_version() of obl-core.
 * Specification version: OBLFW_SPEC_VERSION below.
 */
#include <zephyr/sys/printk.h>
#include <zephyr/app_version.h>
#include <obl/base.h>

/*
 * The specification version that this firmware is built for (D-01). It is
 * one local define because obl-core offers no symbol for it yet; replace it
 * when obl-core does (assumption A13 of the Phase 1 research).
 */
#define OBLFW_SPEC_VERSION "0.7.1"

int main(void)
{
	uint32_t lib = obl_base_version();

	printk("oblfw %s obl-core %u.%u.%u spec %s\n", APP_VERSION_STRING,
	       (unsigned int)((lib >> 16) & 0xffu), (unsigned int)((lib >> 8) & 0xffu),
	       (unsigned int)(lib & 0xffu), OBLFW_SPEC_VERSION);

	return 0;
}
