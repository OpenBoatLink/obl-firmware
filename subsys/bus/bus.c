/* SPDX-License-Identifier: Apache-2.0 */
#include <zephyr/kernel.h>
#include <zephyr/sys/atomic.h>
#include <oblfw/bus.h>
#include <oblfw/hwtime.h>

static const struct device *const clock_dev = DEVICE_DT_GET(DT_CHOSEN(obl_hwtime));

K_MSGQ_DEFINE(queue, sizeof(struct oblfw_event), CONFIG_OBLFW_BUS_DEPTH, 8);

static atomic_t full;
static atomic_t late_pps;
static uint64_t last_us; /* time of the last event given; only the taking thread uses it */

int oblfw_bus_post(const struct oblfw_event *ev, k_timeout_t timeout)
{
	const int ret = k_msgq_put(&queue, ev, timeout);

	if (ret != 0) {
		atomic_inc(&full);
	}
	return ret;
}

int oblfw_bus_get(struct oblfw_event *ev, k_timeout_t timeout)
{
	const k_timepoint_t end = sys_timepoint_calc(timeout);

	for (;;) {
		const int ret = k_msgq_get(&queue, ev, sys_timepoint_timeout(end));

		if (ret != 0) {
			return ret;
		}
		if (ev->local_us == 0u) {
			const uint64_t now = oblfw_hwtime_now_us(clock_dev);

			ev->local_us = now > CONFIG_OBLFW_BUS_BACKDATE_US ? now - CONFIG_OBLFW_BUS_BACKDATE_US : 0u;
		} else if (ev->type == OBLFW_EV_PPS && ev->local_us < last_us) {
			atomic_inc(&late_pps);
			continue;
		}
		last_us = MAX(last_us, ev->local_us);
		ev->local_us = last_us;
		return 0;
	}
}

void oblfw_bus_stats_get(struct oblfw_bus_stats *out)
{
	out->full = (uint32_t)atomic_get(&full);
	out->late_pps = (uint32_t)atomic_get(&late_pps);
}
