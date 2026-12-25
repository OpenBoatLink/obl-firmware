/* SPDX-License-Identifier: Apache-2.0 */
#include <zephyr/device.h>
#include <zephyr/devicetree.h>
#include <zephyr/drivers/watchdog.h>
#include <zephyr/storage/flash_map.h>
#include "start_check.h"

#define WATCHDOG_MS 30000u

static const struct device *const wdt = DEVICE_DT_GET(DT_ALIAS(watchdog0));
static int wdt_channel = -1;

static bool watchdog_start(void)
{
	const struct wdt_timeout_cfg cfg = {
		.window = {.min = 0u, .max = WATCHDOG_MS},
		.callback = NULL,
		.flags = WDT_FLAG_RESET_SOC,
	};

	if (!device_is_ready(wdt)) {
		return false;
	}
	wdt_channel = wdt_install_timeout(wdt, &cfg);
	if (wdt_channel < 0) {
		return false;
	}
	return wdt_setup(wdt, WDT_OPT_PAUSE_HALTED_BY_DBG) == 0;
}

/* The flash driver compares the chip's identity at start, so a ready device has answered. */
static bool area_reads(uint8_t id)
{
	const struct flash_area *area;
	uint8_t word[4];
	bool ok;

	if (flash_area_open(id, &area) != 0) {
		return false;
	}
	ok = device_is_ready(flash_area_get_device(area)) &&
	     flash_area_read(area, 0, word, sizeof(word)) == 0 &&
	     flash_area_read(area, area->fa_size - sizeof(word), word, sizeof(word)) == 0;
	flash_area_close(area);
	return ok;
}

const char *start_check_run(void)
{
	if (!watchdog_start()) {
		return "watchdog";
	}
	if (!area_reads(PARTITION_ID(slot1_partition))) {
		return "slot1 partition";
	}
	if (!area_reads(PARTITION_ID(record_partition))) {
		return "record partition";
	}
	return NULL;
}

void start_check_feed(void)
{
	if (wdt_channel >= 0) {
		(void)wdt_feed(wdt, wdt_channel);
	}
}
