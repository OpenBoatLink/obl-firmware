/* SPDX-License-Identifier: Apache-2.0 */
/*
 * Test side of the simulated receiver (obl,gnss-sim). It gives a pulse at each
 * whole true second and a message some time after it.
 */
#ifndef OBLFW_GNSS_SIM_H_
#define OBLFW_GNSS_SIM_H_

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <zephyr/device.h>

#define OBLFW_GNSS_SIM_START_S UINT64_C(1800000000)

struct oblfw_gnss_sim_settings {
	uint64_t start_s;     /* UTC second of the first pulse */
	uint32_t delay_us;    /* from the time of a message to its arrival, below 1 s */
	uint32_t fraction_ms; /* added to the time in every message */
	uint8_t tail_edges;   /* false edges at the end of each pulse, 100 ms after its start */
	bool fix;
	int utc_valid; /* answer of oblfw_gnss_utc_valid */
};

/* Start 1800000000, delay 250 ms, a fix, utc_valid 1, no fault. */
extern const struct oblfw_gnss_sim_settings oblfw_gnss_sim_default;

/* Start again with these settings: awake, 1 Hz, no track, first pulse at the next whole true second but one. */
void oblfw_gnss_sim_restart(const struct device *dev, const struct oblfw_gnss_sim_settings *settings);

/* Changes while it runs. */
void oblfw_gnss_sim_fix_set(const struct device *dev, bool fix);
void oblfw_gnss_sim_utc_valid_set(const struct device *dev, int utc_valid);
void oblfw_gnss_sim_delay_set(const struct device *dev, uint32_t delay_us);
/* The next n pulses do not come. */
void oblfw_gnss_sim_pulses_drop(const struct device *dev, uint32_t n);
/* After each of the next n whole seconds one more edge, offset_us after it (1 to 999999). */
void oblfw_gnss_sim_extra_edges(const struct device *dev, uint32_t offset_us, uint32_t n);
/* The next message of a whole second names another second; with `stay` all later ones too. */
void oblfw_gnss_sim_second_offset(const struct device *dev, int32_t offset_s, bool stay);

/* UTC in microseconds at a true time, as the receiver should say it. */
uint64_t oblfw_gnss_sim_utc_us(const struct device *dev, uint64_t true_us);

/*
 * Replay a track: CSV with the columns t_s,lat,lon,sog_mps,cog_deg in the first
 * line, one row a second. The times are moved so that the first row is the
 * start second. Without a row for a second, and after the end, there is no fix.
 * The text must stay in place. -EINVAL: a row that cannot be used; `line`, if
 * not NULL, gets its number. Restart takes the track away.
 */
int oblfw_gnss_sim_track_set(const struct device *dev, const char *csv, size_t len, uint32_t *line);

#endif /* OBLFW_GNSS_SIM_H_ */
