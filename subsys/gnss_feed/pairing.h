/* SPDX-License-Identifier: Apache-2.0 */
/*
 * The rules that name the second of a time pulse (docs/timing.md). No kernel
 * call and no clock: every time comes in as an argument, in microseconds of the
 * clock of the device. The caller locks.
 */
#ifndef OBLFW_GNSS_FEED_PAIRING_H_
#define OBLFW_GNSS_FEED_PAIRING_H_

#include <stdbool.h>
#include <stdint.h>
#include <oblfw/bus.h>
#include <oblfw/gnss_feed.h>

struct pairing {
	/* The pulse taken last. */
	bool has_edge;
	bool has_raw;
	uint64_t raw_us; /* the last edge of any kind */
	uint64_t edge_us;
	uint32_t bad_in_row;

	/* Its second: proposed by a message, sure once `paired`. */
	bool has_second;
	bool paired;
	bool edge_agreed; /* a message already agreed with this pulse */
	uint64_t second;
	uint32_t agreements;

	/* The messages. */
	bool fix;
	uint64_t message_us;   /* arrival of the last one with a fix */
	uint64_t fix_since_us; /* start of the fix without a break */

	/* Trust that the receiver knows UTC, and a known second to check it with after a gap. */
	bool trusted;
	bool check_trust;
	bool has_hold;
	bool hold_from_message;
	uint64_t hold_us;
	uint64_t hold_second;

	/* Set by the caller's timer after the last pulse. */
	bool late;
	bool lost;

	struct oblfw_gnss_feed_stats stats;
};

enum edge_result {
	EDGE_IGNORED = 0, /* not a pulse */
	EDGE_TAKEN,       /* a pulse; the time without a pulse counts from here */
	EDGE_REPORT,      /* a pulse with a sure second, in pairing.second */
};

struct message {
	uint64_t at_us; /* arrival */
	bool fix;
	bool whole;      /* a usable date and a whole second */
	uint64_t second; /* UTC, with `whole` */
	int utc_valid;   /* answer of oblfw_gnss_utc_valid */
};

enum edge_result pairing_edge(struct pairing *p, uint64_t at_us);

/* True when the second of the message may be used (whole_second of the position). */
bool pairing_message(struct pairing *p, const struct message *msg);

/* 1.1 s and 2.1 s without a pulse. */
void pairing_missing(struct pairing *p, bool lost);

enum oblfw_time_state pairing_state(const struct pairing *p, bool has_pulse_input);

#endif /* OBLFW_GNSS_FEED_PAIRING_H_ */
