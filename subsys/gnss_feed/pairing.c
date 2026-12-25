/* SPDX-License-Identifier: Apache-2.0 */
#include <stdlib.h>
#include <zephyr/sys/util.h>
#include "pairing.h"

#define SECOND_US           INT64_C(1000000)
#define DELAY_MAX_US        900000u        /* a message this late may belong to another pulse */
#define TAIL_US             150000u        /* false edges at the end of a pulse come within this time */
#define GAP_MAX_S           10u            /* more missing time than this: pair again */
#define CRYSTAL_US_PER_S    20u            /* 20 ppm */
#define MESSAGE_GAP_US      UINT64_C(3000000) /* no message for this long is no fix */
#define TYPICAL_DELAY_US    450000         /* middle of the allowed delay */
#define AGREEMENTS          2u

static void pair_drop(struct pairing *p)
{
	p->has_second = false;
	p->paired = false;
	p->agreements = 0u;
}

static void fix_drop(struct pairing *p)
{
	pair_drop(p);
	p->fix = false;
	/* What is trusted is checked again with the first second after the gap. */
	p->check_trust = p->trusted;
}

static void hold_set(struct pairing *p, uint64_t at_us, uint64_t second, bool from_message)
{
	p->has_hold = true;
	p->hold_us = at_us;
	p->hold_second = second;
	p->hold_from_message = from_message;
}

enum edge_result pairing_edge(struct pairing *p, uint64_t at_us)
{
	const uint64_t since_raw = p->has_raw ? at_us - p->raw_us : UINT64_MAX;
	uint64_t n;

	p->stats.edges++;
	p->has_raw = true;
	p->raw_us = at_us;
	if (p->fix && at_us > p->message_us && at_us - p->message_us > MESSAGE_GAP_US) {
		fix_drop(p);
	}
	if (!p->has_edge) {
		goto first;
	}
	/* Without a sure second the last pulse may itself have been a false edge, so its interval proves nothing. */
	if (!p->paired && since_raw < TAIL_US) {
		return EDGE_IGNORED;
	}

	n = (at_us - p->edge_us + SECOND_US / 2) / SECOND_US;
	if (n > GAP_MAX_S) {
		pair_drop(p);
		goto first;
	}
	if (n == 0u || (uint64_t)llabs((int64_t)(at_us - p->edge_us) - (int64_t)n * SECOND_US) >
			       CONFIG_OBLFW_PPS_TOLERANCE_US + (n - 1u) * CRYSTAL_US_PER_S) {
		if (since_raw < TAIL_US) {
			return EDGE_IGNORED;
		}
		p->stats.glitches++;
		if (++p->bad_in_row < 2u) {
			return EDGE_IGNORED;
		}
		pair_drop(p);
		goto first;
	}
	p->second += n;
	goto taken;

first:
	p->has_edge = true;
taken:
	p->edge_us = at_us;
	p->bad_in_row = 0u;
	p->edge_agreed = false;
	p->late = false;
	p->lost = false;
	p->stats.accepted++;
	if (!p->paired || !p->trusted || p->check_trust) {
		return EDGE_TAKEN;
	}
	hold_set(p, at_us, p->second, false);
	return EDGE_REPORT;
}

/* Whether `second`, which began at at_us (a pulse) or was named then (a message), fits the second kept. */
static bool fits_hold(const struct pairing *p, uint64_t at_us, uint64_t second, bool from_message)
{
	const int64_t gap = (int64_t)(at_us - p->hold_us);
	int64_t error = gap - (int64_t)(second - p->hold_second) * SECOND_US;

	if (!p->has_hold || gap > (int64_t)CONFIG_OBLFW_GNSS_TRUST_HOLD_S * SECOND_US) {
		return false;
	}
	if (from_message != p->hold_from_message) {
		error -= from_message ? TYPICAL_DELAY_US : -TYPICAL_DELAY_US;
	}
	return llabs(error) <= SECOND_US / 2;
}

static void trust_update(struct pairing *p, const struct message *msg)
{
	if (msg->utc_valid == 1 || CONFIG_OBLFW_GNSS_UTC_WAIT_S == 0) {
		p->trusted = true;
		p->check_trust = false;
	} else if (msg->utc_valid == 0) {
		p->trusted = false;
		p->check_trust = false;
	} else if (!p->trusted &&
		   msg->at_us - p->fix_since_us >= (uint64_t)CONFIG_OBLFW_GNSS_UTC_WAIT_S * SECOND_US) {
		p->trusted = true;
		p->check_trust = false;
	}
}

/* The first second after a gap decides whether the trust goes on. */
static void trust_check(struct pairing *p, uint64_t at_us, uint64_t second, bool from_message)
{
	if (!p->check_trust) {
		return;
	}
	p->check_trust = false;
	if (!fits_hold(p, at_us, second, from_message)) {
		p->trusted = false;
		p->has_hold = false;
		p->fix_since_us = p->message_us;
	}
}

bool pairing_message(struct pairing *p, const struct message *msg)
{
	uint64_t delay;

	if (!msg->fix) {
		fix_drop(p);
		return false;
	}
	if (p->fix && msg->at_us - p->message_us > MESSAGE_GAP_US) {
		fix_drop(p);
	}
	if (!p->fix) {
		p->fix = true;
		p->fix_since_us = msg->at_us;
	}
	p->message_us = msg->at_us;
	trust_update(p, msg);
	if (!msg->whole) {
		return false;
	}

	delay = p->has_edge ? msg->at_us - p->edge_us : UINT64_MAX;
	if (delay > DELAY_MAX_US) {
		/* No pulse belongs to it: a missing pulse, a late message or no pulse input at all. */
		trust_check(p, msg->at_us, msg->second, true);
		if (p->trusted && !p->paired) {
			hold_set(p, msg->at_us, msg->second, true);
		}
		return p->trusted;
	}
	if (p->has_second && p->second != msg->second) {
		p->stats.disagreements++;
		pair_drop(p);
		p->check_trust = p->trusted;
		return false;
	}
	trust_check(p, p->edge_us, msg->second, false);
	p->has_second = true;
	p->second = msg->second;
	if (!p->edge_agreed) {
		p->edge_agreed = true;
		p->agreements = MIN(p->agreements + 1u, AGREEMENTS);
	}
	p->paired = p->agreements >= AGREEMENTS;
	if (p->trusted) {
		hold_set(p, p->edge_us, p->second, false);
	}
	return p->trusted;
}

void pairing_missing(struct pairing *p, bool lost)
{
	p->late = true;
	if (lost && !p->lost) {
		p->lost = true;
		p->stats.losses++;
	}
}

enum oblfw_time_state pairing_state(const struct pairing *p, bool has_pulse_input)
{
	if (p->lost) {
		return OBLFW_TIME_PPS_LOST;
	}
	if (p->late) {
		return OBLFW_TIME_PPS_LATE;
	}
	if (!p->fix) {
		return OBLFW_TIME_NONE;
	}
	if (!p->trusted) {
		return OBLFW_TIME_WAIT_UTC;
	}
	if (!has_pulse_input) {
		return OBLFW_TIME_NONE;
	}
	return p->paired ? OBLFW_TIME_PPS : OBLFW_TIME_PAIRING;
}
