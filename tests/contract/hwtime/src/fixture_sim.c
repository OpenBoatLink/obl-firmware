/* SPDX-License-Identifier: Apache-2.0 */
#include <oblfw/hwtime_sim.h>
#include "fixture.h"

const uint32_t fixture_late_us = 20;
const int fixture_has_radio_input = 1;

void fixture_edge(void)
{
	(void)oblfw_hwtime_sim_edge(DEVICE_DT_GET(DT_CHOSEN(obl_hwtime)), OBLFW_HWTIME_CAPTURE_PPS,
				    oblfw_hwtime_sim_true_us());
}
