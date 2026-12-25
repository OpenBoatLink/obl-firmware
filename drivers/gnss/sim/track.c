/* SPDX-License-Identifier: Apache-2.0 */
#include <errno.h>
#include <stdbool.h>
#include <string.h>
#include <zephyr/sys/util.h>
#include "track.h"

#define LINE_MAX_CHARS 128u
#define COLUMNS        5u

static const char header[] = "t_s,lat,lon,sog_mps,cog_deg";

/* The next line without its end; false at the end of the text. */
static bool next_line(struct track *track, const char **line, size_t *len)
{
	const char *start = track->text + track->pos;
	const size_t rest = track->len - track->pos;
	const char *end;

	if (rest == 0u) {
		return false;
	}
	end = memchr(start, '\n', rest);
	*len = end != NULL ? (size_t)(end - start) : rest;
	track->pos += *len + (end != NULL ? 1u : 0u);
	track->line++;
	if (*len > 0u && start[*len - 1u] == '\r') {
		(*len)--;
	}
	*line = start;
	return true;
}

/* A decimal number as a whole number of 10^-places; further places are cut. False: not a number. */
static bool parse_fixed(const char *text, size_t len, unsigned int places, int64_t *out)
{
	bool negative = false;
	bool point = false;
	unsigned int whole = 0;
	unsigned int fraction = 0;
	unsigned int digits = 0;
	int64_t value = 0;

	for (size_t i = 0; i < len; i++) {
		if (i == 0u && (text[i] == '-' || text[i] == '+')) {
			negative = text[i] == '-';
		} else if (text[i] == '.' && !point) {
			point = true;
		} else if (text[i] >= '0' && text[i] <= '9') {
			digits++;
			if (point && fraction == places) {
				continue;
			}
			if (point) {
				fraction++;
			} else if (++whole > 9u) {
				return false;
			}
			value = value * 10 + (text[i] - '0');
		} else {
			return false;
		}
	}
	for (; fraction < places; fraction++) {
		value *= 10;
	}
	*out = negative ? -value : value;
	return digits > 0u;
}

int track_open(struct track *track, const char *text, size_t len)
{
	const char *line;
	size_t line_len;

	*track = (struct track){.text = text, .len = len, .last_ms = INT64_MIN};
	if (!next_line(track, &line, &line_len) || line_len != sizeof(header) - 1u ||
	    memcmp(line, header, line_len) != 0) {
		return -EINVAL;
	}
	return 0;
}

int track_next(struct track *track, struct track_row *row)
{
	static const uint8_t places[COLUMNS] = {3, 9, 9, 3, 3};
	static const int64_t most[COLUMNS] = {
		INT64_C(999999999999), INT64_C(90000000000), INT64_C(180000000000), 100000, 360000};
	int64_t value[COLUMNS];
	const char *line;
	size_t len;

	if (!next_line(track, &line, &len)) {
		return 0;
	}
	if (len > LINE_MAX_CHARS) {
		return -EINVAL;
	}
	for (size_t i = 0; i < COLUMNS; i++) {
		const char *comma = memchr(line, ',', len);
		const bool last = i == COLUMNS - 1u;
		const size_t part = comma != NULL ? (size_t)(comma - line) : len;
		const int64_t least = (i == 1u || i == 2u) ? -most[i] : 0;

		if ((comma == NULL) != last || !parse_fixed(line, part, places[i], &value[i]) ||
		    value[i] < least || value[i] > most[i]) {
			return -EINVAL;
		}
		line += part + 1u;
		len -= last ? len : part + 1u;
	}
	if (value[0] <= track->last_ms) {
		return -EINVAL;
	}
	track->last_ms = value[0];
	*row = (struct track_row){
		.t_ms = value[0],
		.lat_ndeg = value[1],
		.lon_ndeg = value[2],
		.speed_mm_s = (uint32_t)value[3],
		.bearing_mdeg = (uint32_t)(value[4] % 360000),
	};
	return 1;
}
