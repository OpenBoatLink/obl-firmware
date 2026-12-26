/* SPDX-License-Identifier: Apache-2.0 */
/* What only the L76K receiver can do (obl,gnss-l76k), for test programs. */
#ifndef OBLFW_GNSS_L76K_H_
#define OBLFW_GNSS_L76K_H_

#include <stdint.h>
#include <zephyr/device.h>

struct oblfw_gnss_l76k_status {
	uint32_t baud;      /* speed of the serial port now */
	uint32_t sentences; /* RMC messages with a correct checksum since the start */
	uint32_t setups;    /* how often the receiver was found and set up */
	uint32_t failures;  /* set-ups that did not show the wanted effect */
	bool ready;         /* the last set-up worked */
};

void oblfw_gnss_l76k_status_get(const struct device *dev, struct oblfw_gnss_l76k_status *out);

/*
 * Send one command of the maker's document. command is the text between the "$"
 * and the "*", for example "PCAS10,2" for a cold start. -EMSGSIZE: too long.
 * The receiver does not answer; the driver does not know what the command changed.
 */
int oblfw_gnss_l76k_send(const struct device *dev, const char *command);

#endif /* OBLFW_GNSS_L76K_H_ */
