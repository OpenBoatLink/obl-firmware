/* SPDX-License-Identifier: Apache-2.0 */
/*
 * Reads the receiver and its time pulse, names the UTC second of each pulse and
 * posts pulses, positions and the state of the pulse to the bus. It runs by
 * itself from the start. The rules and their numbers are in docs/timing.md.
 */
#ifndef OBLFW_GNSS_FEED_H_
#define OBLFW_GNSS_FEED_H_

#include <stdint.h>
#include <oblfw/bus.h>

struct oblfw_gnss_feed_stats {
	uint32_t edges;         /* all edges on the pulse input */
	uint32_t accepted;      /* edges taken as a pulse */
	uint32_t glitches;      /* edges at a wrong time */
	uint32_t disagreements; /* messages that name another second than the pulse */
	uint32_t losses;        /* how often two pulses in a row were missing */
	uint32_t refused;       /* messages with a value out of range */
	enum oblfw_time_state state;
};

void oblfw_gnss_feed_stats_get(struct oblfw_gnss_feed_stats *out);

/*
 * Forget the pulse, the second and the trust in UTC: after a cold start of the
 * receiver. Counters start at 0. It also takes the pulse input again, when a test
 * has used it for itself. Not from an interrupt.
 */
void oblfw_gnss_feed_restart(void);

#endif /* OBLFW_GNSS_FEED_H_ */
