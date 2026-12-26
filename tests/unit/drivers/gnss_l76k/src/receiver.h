/* SPDX-License-Identifier: Apache-2.0 */
/* Model of the receiver at the other end of the emulated serial port, after the maker's document. */
#ifndef RECEIVER_H_
#define RECEIVER_H_

#include <stdbool.h>
#include <stdint.h>

struct receiver {
	uint32_t baud;
	uint32_t interval_ms;
	uint32_t systems;    /* mask of PCAS04 */
	bool only_gga_rmc;
	uint32_t commands;   /* commands with a correct checksum at the right speed */
	bool deaf;           /* takes no command */
	bool mute;           /* sends nothing */
	bool broken;         /* sends wrong checksums */
};

extern struct receiver receiver;

/* The supply comes back: all settings are those of the maker. */
void receiver_power_on(void);

#endif /* RECEIVER_H_ */
