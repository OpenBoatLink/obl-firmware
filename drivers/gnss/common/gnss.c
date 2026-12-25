/* SPDX-License-Identifier: Apache-2.0 */
#include <errno.h>
#include <oblfw/gnss.h>

#define API(dev) DEVICE_API_GET(oblfw_gnss, dev)

int oblfw_gnss_set_rate(const struct device *dev, uint32_t hz)
{
	if (hz == 0u || hz > MSEC_PER_SEC || (MSEC_PER_SEC % hz) != 0u) {
		return -EINVAL;
	}
	return gnss_set_fix_rate(dev, MSEC_PER_SEC / hz);
}

int oblfw_gnss_set_systems(const struct device *dev, gnss_systems_t systems)
{
	return gnss_set_enabled_systems(dev, systems);
}

int oblfw_gnss_set_pulse(const struct device *dev, enum gnss_pps_mode mode, uint32_t width_us)
{
	return API(dev)->set_pulse != NULL ? API(dev)->set_pulse(dev, mode, width_us) : -ENOTSUP;
}

int oblfw_gnss_sleep(const struct device *dev)
{
	return API(dev)->sleep != NULL ? API(dev)->sleep(dev) : -ENOTSUP;
}

int oblfw_gnss_wake(const struct device *dev)
{
	return API(dev)->wake != NULL ? API(dev)->wake(dev) : -ENOTSUP;
}

int oblfw_gnss_utc_valid(const struct device *dev)
{
	return API(dev)->utc_valid != NULL ? API(dev)->utc_valid(dev) : -ENOTSUP;
}
