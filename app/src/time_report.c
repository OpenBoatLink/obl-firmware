/* SPDX-License-Identifier: Apache-2.0 */
#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>
#include <oblfw/bus.h>
#include <oblfw/gnss_feed.h>
#include "time_report.h"

static uint32_t positions;

void time_report_poll(void)
{
	struct oblfw_event ev;

	while (oblfw_bus_get(&ev, K_NO_WAIT) == 0) {
		positions += ev.type == OBLFW_EV_GNSS_FIX ? 1u : 0u;
	}
}

void time_report_print(void)
{
	static const char *const names[] = {
		[OBLFW_TIME_NONE] = "none",       [OBLFW_TIME_WAIT_UTC] = "wait-utc",
		[OBLFW_TIME_PAIRING] = "pairing", [OBLFW_TIME_PPS] = "pps",
		[OBLFW_TIME_PPS_LATE] = "late",   [OBLFW_TIME_PPS_LOST] = "lost",
	};
	struct oblfw_gnss_feed_stats stats;

	oblfw_gnss_feed_stats_get(&stats);
	printk("time: %s, %u edges, %u positions\n", names[stats.state], (unsigned int)stats.edges,
	       (unsigned int)positions);
}
