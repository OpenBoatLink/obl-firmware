/* SPDX-License-Identifier: Apache-2.0 */
/* Reader of a track in CSV, with whole numbers only and without a copy of the text. */
#ifndef OBLFW_GNSS_SIM_TRACK_H_
#define OBLFW_GNSS_SIM_TRACK_H_

#include <stddef.h>
#include <stdint.h>

struct track_row {
	int64_t t_ms;
	int64_t lat_ndeg;
	int64_t lon_ndeg;
	uint32_t speed_mm_s;
	uint32_t bearing_mdeg;
};

struct track {
	const char *text;
	size_t len;
	size_t pos;
	uint32_t line; /* of the row read last, 1 is the first line */
	int64_t last_ms;
};

/* Take the text and check its first line. -EINVAL: another set of columns. */
int track_open(struct track *track, const char *text, size_t len);

/* The next row: 1, 0 at the end, -EINVAL for a row out of range, out of order or too long. */
int track_next(struct track *track, struct track_row *row);

#endif /* OBLFW_GNSS_SIM_TRACK_H_ */
