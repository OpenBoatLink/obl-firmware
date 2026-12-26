/* SPDX-License-Identifier: Apache-2.0 */
/*
 * The positioning receiver. Positions and times arrive through Zephyr's
 * GNSS_DATA_CALLBACK_DEFINE; this header holds the settings.
 */
#ifndef OBLFW_GNSS_H_
#define OBLFW_GNSS_H_

#include <stddef.h>
#include <stdint.h>
#include <zephyr/device.h>
#include <zephyr/drivers/gnss.h>

/* For drivers: Zephyr's interface first, so that a receiver is also a Zephyr GNSS device. */
__subsystem struct oblfw_gnss_driver_api {
	struct gnss_driver_api gnss;
	int (*set_pulse)(const struct device *dev, enum gnss_pps_mode mode, uint32_t width_us);
	int (*sleep)(const struct device *dev);
	int (*wake)(const struct device *dev);
	int (*utc_valid)(const struct device *dev);
};

DEVICE_API_EXTENDS(oblfw_gnss, gnss, gnss);

/*
 * Settings are kept over a sleep and a restart of the receiver. A real receiver
 * takes a few seconds to follow a change.
 */

/* Positions a second. -EINVAL: the receiver cannot do this rate. */
int oblfw_gnss_set_rate(const struct device *dev, uint32_t hz);

/* The satellite systems to use, GNSS_SYSTEM_* bits. */
int oblfw_gnss_set_systems(const struct device *dev, gnss_systems_t systems);

/* When the time pulse is given, and how long it is. -ENOTSUP: it cannot be set. */
int oblfw_gnss_set_pulse(const struct device *dev, enum gnss_pps_mode mode, uint32_t width_us);

/* No messages and no pulses until wake; the receiver keeps what it needs for a quick start. */
int oblfw_gnss_sleep(const struct device *dev);
int oblfw_gnss_wake(const struct device *dev);

/*
 * 1 the receiver knows the difference between GPS time and UTC, 0 it does not
 * yet, -ENOTSUP it cannot say. Answers from memory, without waiting.
 */
int oblfw_gnss_utc_valid(const struct device *dev);

#endif /* OBLFW_GNSS_H_ */
