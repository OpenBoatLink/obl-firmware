/* SPDX-License-Identifier: Apache-2.0 */
/*
 * Glue between the receiver, the clock, the rules of pairing.c and the bus.
 * The pulse comes in an interrupt, the message in a thread; both change the same
 * state with interrupts locked.
 */
#include <time.h>
#include <zephyr/drivers/gnss.h>
#include <zephyr/init.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/timeutil.h>
#include <oblfw/bus.h>
#include <oblfw/gnss.h>
#include <oblfw/gnss_feed.h>
#include <oblfw/hwtime.h>
#include "pairing.h"

#define LATE_MS        1100
#define LOST_MORE_MS   1000
#define DATE_MIN_S     INT64_C(1796083200) /* 1 December 2026: no firmware is older */
#define LAT_MAX_NDEG   INT64_C(90000000000)
#define LON_MAX_NDEG   INT64_C(180000000000)
#define BEARING_MAX    360000u
#define LEAP_SECOND_MS 60000u

static const struct device *const clock_dev = DEVICE_DT_GET(DT_CHOSEN(obl_hwtime));
static const struct device *const gnss_dev = DEVICE_DT_GET(DT_CHOSEN(obl_gnss));

static struct pairing pairing;
static bool has_pulse_input;
static bool watching; /* the timer of the missing pulse has been started */
static enum oblfw_time_state posted_state;

static void missing_expired(struct k_timer *timer);
static K_TIMER_DEFINE(missing_timer, missing_expired, NULL);

/* With interrupts locked. */
static void state_post(uint64_t at_us)
{
	const enum oblfw_time_state state = pairing_state(&pairing, has_pulse_input);
	struct oblfw_event ev = {.type = OBLFW_EV_TIME_STATE, .local_us = at_us, .time.state = state};

	if (state != posted_state) {
		posted_state = state;
		(void)oblfw_bus_post(&ev, K_NO_WAIT);
	}
}

static void missing_watch(void)
{
	watching = true;
	k_timer_start(&missing_timer, K_MSEC(LATE_MS), K_MSEC(LOST_MORE_MS));
}

static void missing_expired(struct k_timer *timer)
{
	const unsigned int key = irq_lock();
	const bool lost = pairing.late;

	pairing_missing(&pairing, lost);
	if (lost) {
		k_timer_stop(timer);
	}
	state_post(oblfw_hwtime_now_us(clock_dev));
	irq_unlock(key);
}

static void pulse_edge(const struct device *dev, uint8_t ch, uint64_t at_us, void *user)
{
	struct oblfw_event ev = {.type = OBLFW_EV_PPS, .local_us = at_us};
	const unsigned int key = irq_lock();
	const enum edge_result result = pairing_edge(&pairing, at_us);

	ARG_UNUSED(dev);
	ARG_UNUSED(ch);
	ARG_UNUSED(user);
	if (result != EDGE_IGNORED) {
		missing_watch();
	}
	if (result == EDGE_REPORT) {
		ev.pps.unix_s = pairing.second;
		(void)oblfw_bus_post(&ev, K_NO_WAIT);
	}
	state_post(at_us);
	irq_unlock(key);
}

static bool in_range(const struct gnss_data *data)
{
	const struct navigation_data *nav = &data->nav_data;
	const struct gnss_time *utc = &data->utc;

	return nav->latitude >= -LAT_MAX_NDEG && nav->latitude <= LAT_MAX_NDEG &&
	       nav->longitude >= -LON_MAX_NDEG && nav->longitude <= LON_MAX_NDEG &&
	       nav->bearing <= BEARING_MAX && utc->hour < 24u && utc->minute < 60u &&
	       utc->millisecond < LEAP_SECOND_MS + MSEC_PER_SEC && utc->month >= 1u && utc->month <= 12u &&
	       utc->month_day >= 1u && utc->month_day <= 31u && utc->century_year < 100u;
}

/* UTC in milliseconds, 0 when the date cannot be right or the message is inside a leap second. */
static uint64_t message_utc_ms(const struct gnss_time *utc)
{
	const struct tm tm = {
		.tm_sec = utc->millisecond / MSEC_PER_SEC,
		.tm_min = utc->minute,
		.tm_hour = utc->hour,
		.tm_mday = utc->month_day,
		.tm_mon = utc->month - 1,
		.tm_year = utc->century_year + 100,
	};
	const int64_t second = timeutil_timegm64(&tm);

	if (second < DATE_MIN_S || utc->millisecond >= LEAP_SECOND_MS) {
		return 0u;
	}
	return (uint64_t)second * MSEC_PER_SEC + utc->millisecond % MSEC_PER_SEC;
}

static void message_received(const struct device *dev, const struct gnss_data *data)
{
	const uint64_t at_us = oblfw_hwtime_now_us(clock_dev);
	struct message msg = {
		.at_us = at_us,
		/* An estimated position (without satellites) is not a fix. */
		.fix = data->info.fix_status == GNSS_FIX_STATUS_GNSS_FIX ||
		       data->info.fix_status == GNSS_FIX_STATUS_DGNSS_FIX,
	};
	struct oblfw_event ev = {.type = OBLFW_EV_GNSS_FIX, .local_us = at_us};
	unsigned int key;

	if (msg.fix && !in_range(data)) {
		key = irq_lock();
		pairing.stats.refused++;
		irq_unlock(key);
		return;
	}
	if (msg.fix) {
		ev.fix.fix_ms = message_utc_ms(&data->utc);
		msg.whole = ev.fix.fix_ms != 0u && ev.fix.fix_ms % MSEC_PER_SEC == 0u;
		msg.second = ev.fix.fix_ms / MSEC_PER_SEC;
		msg.utc_valid = oblfw_gnss_utc_valid(dev);
		ev.fix.lat_e7 = (int32_t)(data->nav_data.latitude / 100);
		ev.fix.lon_e7 = (int32_t)(data->nav_data.longitude / 100);
		ev.fix.sog_mm_s = data->nav_data.speed;
		ev.fix.cog_udeg = (data->nav_data.bearing % BEARING_MAX) * 1000u;
		ev.fix.satellites = (uint8_t)MIN(data->info.satellites_cnt, UINT8_MAX);
	}

	key = irq_lock();
	ev.fix.whole_second = pairing_message(&pairing, &msg);
	if (msg.fix) {
		if (has_pulse_input && !watching) {
			missing_watch(); /* the pulse may never come */
		}
		(void)oblfw_bus_post(&ev, K_NO_WAIT);
	}
	state_post(at_us);
	irq_unlock(key);
}

GNSS_DATA_CALLBACK_DEFINE(DEVICE_DT_GET(DT_CHOSEN(obl_gnss)), message_received);

void oblfw_gnss_feed_stats_get(struct oblfw_gnss_feed_stats *out)
{
	const unsigned int key = irq_lock();

	*out = pairing.stats;
	out->state = pairing_state(&pairing, has_pulse_input);
	irq_unlock(key);
}

/* A board without a pulse wire has positions and seconds only. */
static void pulse_input_take(void)
{
	has_pulse_input = oblfw_hwtime_capture_start(clock_dev, OBLFW_HWTIME_CAPTURE_PPS, pulse_edge, NULL) == 0;
}

void oblfw_gnss_feed_restart(void)
{
	const unsigned int key = irq_lock();

	k_timer_stop(&missing_timer);
	watching = false;
	pairing = (struct pairing){0};
	state_post(oblfw_hwtime_now_us(clock_dev));
	irq_unlock(key);
	pulse_input_take();
}

static int gnss_feed_init(void)
{
	if (!device_is_ready(clock_dev) || !device_is_ready(gnss_dev)) {
		return -ENODEV;
	}
	pulse_input_take();
	return 0;
}

SYS_INIT(gnss_feed_init, APPLICATION, CONFIG_APPLICATION_INIT_PRIORITY);
