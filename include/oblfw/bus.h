/* SPDX-License-Identifier: Apache-2.0 */
/*
 * The one queue from the services to the engine. Many may post, also from an
 * interrupt; one thread takes.
 */
#ifndef OBLFW_BUS_H_
#define OBLFW_BUS_H_

#include <stdbool.h>
#include <stdint.h>
#include <zephyr/kernel.h>

enum oblfw_event_type {
	OBLFW_EV_TICK = 0,
	OBLFW_EV_PPS,        /* a time pulse with its UTC second */
	OBLFW_EV_GNSS_FIX,   /* a position */
	OBLFW_EV_TIME_STATE, /* the state of the time pulse changed */
};

/* The time pulse, as gnss_feed sees it. */
enum oblfw_time_state {
	OBLFW_TIME_NONE = 0,  /* no fix, or a board without a time pulse */
	OBLFW_TIME_WAIT_UTC,  /* a fix, but the receiver may not know UTC yet */
	OBLFW_TIME_PAIRING,   /* waiting for pulses and messages that agree */
	OBLFW_TIME_PPS,       /* pulses are reported */
	OBLFW_TIME_PPS_LATE,  /* one pulse is missing */
	OBLFW_TIME_PPS_LOST,  /* two or more are missing */
};

struct oblfw_event {
	enum oblfw_event_type type;
	uint64_t local_us; /* time of the event (hwtime.h); 0: the bus sets it */
	union {
		struct {
			uint64_t unix_s; /* the second that starts with the pulse */
		} pps;
		struct {
			int32_t lat_e7;
			int32_t lon_e7;
			uint32_t sog_mm_s;
			uint32_t cog_udeg;
			uint32_t pos_acc_mm; /* 0: unknown */
			uint64_t fix_ms;     /* UTC of the position in milliseconds, sure with whole_second only; 0: no usable date */
			bool whole_second;   /* fix_ms is a whole second and UTC is trusted */
			uint8_t satellites;
		} fix;
		struct {
			enum oblfw_time_state state;
		} time;
	};
};

struct oblfw_bus_stats {
	uint32_t full;     /* events lost because the queue was full */
	uint32_t late_pps; /* pulses dropped because a later event had left the queue */
};

/* From an interrupt only with K_NO_WAIT. -ENOMSG or -EAGAIN: the queue is full. */
int oblfw_bus_post(const struct oblfw_event *ev, k_timeout_t timeout);

/*
 * The next event. local_us never goes backwards from one event to the next:
 * - an event without a time gets the time now less a margin, in which a pulse
 *   that has just been timed can still be ahead of it;
 * - a pulse keeps its time, or is dropped when a later event has already left;
 * - any other event that is too old gets the time of the one before it.
 * -ENOMSG or -EAGAIN: nothing came. Only one thread may call this.
 */
int oblfw_bus_get(struct oblfw_event *ev, k_timeout_t timeout);

void oblfw_bus_stats_get(struct oblfw_bus_stats *out);

#endif /* OBLFW_BUS_H_ */
