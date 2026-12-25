/* SPDX-License-Identifier: Apache-2.0 */
#include <zephyr/drivers/gpio/gpio_emul.h>
#include "fixture.h"

static const struct gpio_dt_spec pps = GPIO_DT_SPEC_GET(DT_CHOSEN(obl_hwtime), pps_gpios);

const uint32_t fixture_late_us = 20;
const int fixture_has_radio_input = 0;

void fixture_edge(void)
{
	(void)gpio_emul_input_set(pps.port, pps.pin, 1);
	(void)gpio_emul_input_set(pps.port, pps.pin, 0);
}
