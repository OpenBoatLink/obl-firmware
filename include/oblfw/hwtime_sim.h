/* SPDX-License-Identifier: Apache-2.0 */
/*
 * Test side of the simulated clock (obl,hwtime-sim). "True" time is the
 * simulated time of the PC simulation in microseconds; the clock of the device
 * runs off it by a rate error that a test sets.
 */
#ifndef OBLFW_HWTIME_SIM_H_
#define OBLFW_HWTIME_SIM_H_

#include <stdint.h>
#include <zephyr/device.h>
#include <oblfw/hwtime.h>

/* The last actions are kept; an older one is overwritten. */
#define OBLFW_HWTIME_SIM_FIRED_MAX 16u

struct oblfw_hwtime_sim_fired {
	uint8_t ch;
	enum oblfw_hwtime_action_type type;
	uint64_t at_us;   /* the time that was set */
	uint64_t true_us; /* when it happened */
};

uint64_t oblfw_hwtime_sim_true_us(void);

/* What the clock of the device shows at a true time. */
uint64_t oblfw_hwtime_sim_local_at(const struct device *dev, uint64_t true_us);

/* From now on the clock runs fast by ppb parts in 10^9 (slow when negative). Compares must not be armed. */
void oblfw_hwtime_sim_rate_error_set(const struct device *dev, int32_t ppb);

/*
 * An edge on an input at a true time that is not in the future. The callback
 * runs before the return. -EINVAL: in the future; -EAGAIN: nobody listens.
 */
int oblfw_hwtime_sim_edge(const struct device *dev, uint8_t ch, uint64_t true_us);

/* Number of compares that fired so far, and compare number n of them (-ENOENT: not kept any more, or not yet). */
uint32_t oblfw_hwtime_sim_fired_count(const struct device *dev);
int oblfw_hwtime_sim_fired_get(const struct device *dev, uint32_t n, struct oblfw_hwtime_sim_fired *out);

#endif /* OBLFW_HWTIME_SIM_H_ */
