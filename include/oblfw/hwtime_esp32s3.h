/* SPDX-License-Identifier: Apache-2.0 */
/*
 * Check values of the clock of the ESP32-S3 (obl,hwtime-esp32s3), for test
 * programs. The clock and the timers of the actions are different counters on
 * the same crystal, so the offset between them must never change.
 */
#ifndef OBLFW_HWTIME_ESP32S3_H_
#define OBLFW_HWTIME_ESP32S3_H_

#include <stdint.h>
#include <zephyr/device.h>

struct oblfw_hwtime_esp32s3_offset {
	int64_t offset;   /* clock less timer, in steps of 12.5 ns */
	uint32_t spread;  /* how well the last measurement knows it, in the same steps */
	uint32_t checks;  /* measurements since the start */
	uint32_t changes; /* of these, the ones that differed by more than the limit */
};

/* ch: OBLFW_HWTIME_COMPARE_TX or _AUX. */
int oblfw_hwtime_esp32s3_offset_get(const struct device *dev, uint8_t ch, struct oblfw_hwtime_esp32s3_offset *out);

#endif /* OBLFW_HWTIME_ESP32S3_H_ */
