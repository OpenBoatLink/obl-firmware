/* SPDX-License-Identifier: Apache-2.0 */
/*
 * Simulated receiver. Two chains run on true time from the first pulse t0_us:
 * a timer gives the edges of each whole second, and a work item publishes the
 * message of each position time after the delay.
 */
#undef _POSIX_C_SOURCE
#define _POSIX_C_SOURCE 200809L /* gmtime_r */

#define DT_DRV_COMPAT obl_gnss_sim

#include <errno.h>
#include <time.h>
#include <zephyr/drivers/gnss/gnss_publish.h>
#include <zephyr/kernel.h>
#include <oblfw/gnss.h>
#include <oblfw/gnss_sim.h>
#include <oblfw/hwtime_sim.h>
#include "track.h"

#define SECOND_US      UINT64_C(1000000)
#define TAIL_OFFSET_US 100000u /* pulse length of the receivers measured so far */
#define TAIL_STEP_US   20u
#define SYSTEMS        (GNSS_SYSTEM_GPS | GNSS_SYSTEM_GLONASS | GNSS_SYSTEM_BEIDOU)

struct sim_config {
	const struct device *hwtime;
};

struct sim_data {
	const struct device *dev;
	struct k_timer pulse_timer;
	struct k_timer tail_timer;
	struct k_timer extra_timer;
	struct k_work_delayable message_work;

	struct oblfw_gnss_sim_settings set;
	uint64_t t0_us;      /* true time of the first pulse */
	uint64_t pulse_us;   /* true time of the next pulse */
	uint64_t message_us; /* true time that the next message describes */
	uint64_t awake_us;   /* true time of the last wake */
	uint32_t interval_us;
	enum gnss_pps_mode pulse_mode;
	gnss_systems_t systems;
	bool asleep;
	uint32_t drop_n;
	uint32_t extra_n;
	uint32_t extra_offset_us;
	uint32_t tail_left;
	int32_t second_offset;
	bool second_offset_stays;

	bool has_track;
	bool row_valid;
	struct track track;
	struct track_row row;
	int64_t track_start_ms;
};

const struct oblfw_gnss_sim_settings oblfw_gnss_sim_default = {
	.start_s = OBLFW_GNSS_SIM_START_S,
	.delay_us = 250000u,
	.fix = true,
	.utc_valid = 1,
};

static void edge(const struct device *dev)
{
	const struct sim_config *cfg = dev->config;

	(void)oblfw_hwtime_sim_edge(cfg->hwtime, OBLFW_HWTIME_CAPTURE_PPS, oblfw_hwtime_sim_true_us());
}

static bool pulse_wanted(const struct sim_data *data)
{
	if (data->asleep || data->pulse_mode == GNSS_PPS_MODE_DISABLED) {
		return false;
	}
	return data->pulse_mode == GNSS_PPS_MODE_ENABLED || data->set.fix;
}

static void pulse_expired(struct k_timer *timer)
{
	struct sim_data *data = CONTAINER_OF(timer, struct sim_data, pulse_timer);
	const uint64_t at = data->pulse_us;

	data->pulse_us += SECOND_US;
	k_timer_start(timer, K_TIMEOUT_ABS_US(data->pulse_us), K_NO_WAIT);
	if (!pulse_wanted(data)) {
		return;
	}
	if (data->extra_n > 0u) {
		data->extra_n--;
		k_timer_start(&data->extra_timer, K_TIMEOUT_ABS_US(at + data->extra_offset_us), K_NO_WAIT);
	}
	if (data->drop_n > 0u) {
		data->drop_n--;
		return;
	}
	edge(data->dev);
	if (data->set.tail_edges > 0u) {
		data->tail_left = data->set.tail_edges;
		k_timer_start(&data->tail_timer, K_TIMEOUT_ABS_US(at + TAIL_OFFSET_US), K_USEC(TAIL_STEP_US));
	}
}

static void tail_expired(struct k_timer *timer)
{
	struct sim_data *data = CONTAINER_OF(timer, struct sim_data, tail_timer);

	edge(data->dev);
	if (--data->tail_left == 0u) {
		k_timer_stop(timer);
	}
}

static void extra_expired(struct k_timer *timer)
{
	edge(CONTAINER_OF(timer, struct sim_data, extra_timer)->dev);
}

/* The row of the track for a second counted from the first pulse; false when there is none. */
static bool track_row_for(struct sim_data *data, int64_t second)
{
	for (;;) {
		const int64_t row_s = (data->row.t_ms - data->track_start_ms + 500) / 1000;

		if (!data->row_valid || row_s > second) {
			return false;
		}
		if (row_s == second) {
			return true;
		}
		data->row_valid = track_next(&data->track, &data->row) == 1;
	}
}

static void message_send(struct sim_data *data, uint64_t at_us)
{
	const uint64_t since_us = at_us - data->t0_us;
	const int64_t second = (int64_t)(since_us / SECOND_US);
	const uint32_t ms = (uint32_t)((since_us % SECOND_US) / USEC_PER_MSEC);
	time_t utc = (time_t)(data->set.start_s + (uint64_t)second);
	struct gnss_data msg = {0};
	struct tm tm;
	bool fix = data->set.fix;

	if (ms == 0u) {
		utc += data->second_offset;
		if (!data->second_offset_stays) {
			data->second_offset = 0;
		}
	} else if (data->second_offset_stays) {
		utc += data->second_offset;
	}
	gmtime_r(&utc, &tm);
	msg.utc.hour = (uint8_t)tm.tm_hour;
	msg.utc.minute = (uint8_t)tm.tm_min;
	msg.utc.millisecond = (uint16_t)((uint32_t)tm.tm_sec * MSEC_PER_SEC + ms + data->set.fraction_ms);
	msg.utc.month_day = (uint8_t)tm.tm_mday;
	msg.utc.month = (uint8_t)(tm.tm_mon + 1);
	msg.utc.century_year = (uint8_t)(tm.tm_year % 100);

	msg.nav_data.latitude = INT64_C(56000000000);
	msg.nav_data.longitude = INT64_C(3000000000);
	if (data->has_track) {
		fix = fix && track_row_for(data, second);
		if (fix) {
			msg.nav_data.latitude = data->row.lat_ndeg;
			msg.nav_data.longitude = data->row.lon_ndeg;
			msg.nav_data.speed = data->row.speed_mm_s;
			msg.nav_data.bearing = data->row.bearing_mdeg;
		}
	}
	if (fix) {
		msg.info.fix_status = GNSS_FIX_STATUS_GNSS_FIX;
		msg.info.fix_quality = GNSS_FIX_QUALITY_GNSS_SPS;
		msg.info.satellites_cnt = 12;
		msg.info.hdop = 900;
	}
	gnss_publish_data(data->dev, &msg);
}

static void message_schedule(struct sim_data *data)
{
	k_work_reschedule(&data->message_work, K_TIMEOUT_ABS_US(data->message_us + data->set.delay_us));
}

static void message_due(struct k_work *work)
{
	struct sim_data *data = CONTAINER_OF(k_work_delayable_from_work(work), struct sim_data, message_work);
	const uint64_t at_us = data->message_us;

	data->message_us += data->interval_us;
	message_schedule(data);
	if (!data->asleep && at_us >= data->awake_us) {
		message_send(data, at_us);
	}
}

/* From the next position time on the messages follow the interval. */
static void message_align(struct sim_data *data)
{
	const uint64_t now = oblfw_hwtime_sim_true_us();
	const uint64_t past = now > data->t0_us ? now - data->t0_us : 0u;

	data->message_us = data->t0_us + DIV_ROUND_UP(past, data->interval_us) * data->interval_us;
	message_schedule(data);
}

void oblfw_gnss_sim_restart(const struct device *dev, const struct oblfw_gnss_sim_settings *settings)
{
	struct sim_data *data = dev->data;
	struct k_work_sync sync;
	unsigned int key;

	(void)k_work_cancel_delayable_sync(&data->message_work, &sync);
	key = irq_lock();
	k_timer_stop(&data->tail_timer);
	k_timer_stop(&data->extra_timer);
	data->set = *settings;
	data->t0_us = (oblfw_hwtime_sim_true_us() / SECOND_US + 2u) * SECOND_US;
	data->pulse_us = data->t0_us;
	data->awake_us = 0u;
	data->interval_us = SECOND_US;
	data->pulse_mode = GNSS_PPS_MODE_ENABLED;
	data->systems = SYSTEMS;
	data->asleep = false;
	data->drop_n = 0u;
	data->extra_n = 0u;
	data->second_offset = 0;
	data->has_track = false;
	k_timer_start(&data->pulse_timer, K_TIMEOUT_ABS_US(data->pulse_us), K_NO_WAIT);
	irq_unlock(key);
	message_align(data);
}

void oblfw_gnss_sim_fix_set(const struct device *dev, bool fix)
{
	((struct sim_data *)dev->data)->set.fix = fix;
}

void oblfw_gnss_sim_utc_valid_set(const struct device *dev, int utc_valid)
{
	((struct sim_data *)dev->data)->set.utc_valid = utc_valid;
}

void oblfw_gnss_sim_delay_set(const struct device *dev, uint32_t delay_us)
{
	struct sim_data *data = dev->data;

	data->set.delay_us = delay_us;
	message_schedule(data);
}

void oblfw_gnss_sim_pulses_drop(const struct device *dev, uint32_t n)
{
	((struct sim_data *)dev->data)->drop_n = n;
}

void oblfw_gnss_sim_extra_edges(const struct device *dev, uint32_t offset_us, uint32_t n)
{
	struct sim_data *data = dev->data;
	const unsigned int key = irq_lock();

	data->extra_offset_us = offset_us;
	data->extra_n = n;
	irq_unlock(key);
}

void oblfw_gnss_sim_second_offset(const struct device *dev, int32_t offset_s, bool stay)
{
	struct sim_data *data = dev->data;

	data->second_offset = offset_s;
	data->second_offset_stays = stay;
}

uint64_t oblfw_gnss_sim_utc_us(const struct device *dev, uint64_t true_us)
{
	const struct sim_data *data = dev->data;

	return data->set.start_s * SECOND_US + true_us - data->t0_us;
}

int oblfw_gnss_sim_track_set(const struct device *dev, const char *csv, size_t len, uint32_t *line)
{
	struct sim_data *data = dev->data;
	struct track track;
	struct track_row row;
	unsigned int key;
	int ret = track_open(&track, csv, len);
	uint32_t rows = 0u;

	while (ret == 0 || ret == 1) {
		ret = track_next(&track, &row);
		if (ret != 1) {
			break;
		}
		rows++;
	}
	if (ret < 0 || rows == 0u) {
		if (line != NULL) {
			*line = track.line;
		}
		return -EINVAL;
	}
	key = irq_lock();
	(void)track_open(&data->track, csv, len);
	(void)track_next(&data->track, &data->row);
	data->track_start_ms = data->row.t_ms;
	data->row_valid = true;
	data->has_track = true;
	irq_unlock(key);
	return 0;
}

static int sim_set_fix_rate(const struct device *dev, uint32_t interval_ms)
{
	struct sim_data *data = dev->data;

	if (interval_ms != 1000u && interval_ms != 500u && interval_ms != 200u && interval_ms != 100u) {
		return -EINVAL;
	}
	data->interval_us = interval_ms * USEC_PER_MSEC;
	message_align(data);
	return 0;
}

static int sim_get_fix_rate(const struct device *dev, uint32_t *interval_ms)
{
	*interval_ms = ((struct sim_data *)dev->data)->interval_us / USEC_PER_MSEC;
	return 0;
}

static int sim_get_supported_systems(const struct device *dev, gnss_systems_t *systems)
{
	ARG_UNUSED(dev);
	*systems = SYSTEMS;
	return 0;
}

static int sim_set_enabled_systems(const struct device *dev, gnss_systems_t systems)
{
	if (systems == 0u || (systems & ~(gnss_systems_t)SYSTEMS) != 0u) {
		return -EINVAL;
	}
	((struct sim_data *)dev->data)->systems = systems;
	return 0;
}

static int sim_get_enabled_systems(const struct device *dev, gnss_systems_t *systems)
{
	*systems = ((struct sim_data *)dev->data)->systems;
	return 0;
}

static int sim_set_pulse(const struct device *dev, enum gnss_pps_mode mode, uint32_t width_us)
{
	if (mode > GNSS_PPS_MODE_ENABLED_WHILE_LOCKED || width_us == 0u || width_us >= SECOND_US) {
		return -EINVAL;
	}
	((struct sim_data *)dev->data)->pulse_mode = mode;
	return 0;
}

static int sim_sleep(const struct device *dev)
{
	((struct sim_data *)dev->data)->asleep = true;
	return 0;
}

static int sim_wake(const struct device *dev)
{
	struct sim_data *data = dev->data;
	const unsigned int key = irq_lock();

	if (data->asleep) {
		data->awake_us = oblfw_hwtime_sim_true_us();
		data->asleep = false;
	}
	irq_unlock(key);
	return 0;
}

static int sim_utc_valid(const struct device *dev)
{
	return ((struct sim_data *)dev->data)->set.utc_valid;
}

static int sim_init(const struct device *dev)
{
	const struct sim_config *cfg = dev->config;
	struct sim_data *data = dev->data;

	if (!device_is_ready(cfg->hwtime)) {
		return -ENODEV;
	}
	data->dev = dev;
	k_timer_init(&data->pulse_timer, pulse_expired, NULL);
	k_timer_init(&data->tail_timer, tail_expired, NULL);
	k_timer_init(&data->extra_timer, extra_expired, NULL);
	k_work_init_delayable(&data->message_work, message_due);
	oblfw_gnss_sim_restart(dev, &oblfw_gnss_sim_default);
	return 0;
}

static DEVICE_API(oblfw_gnss, sim_api) = {
	.gnss = {
		.set_fix_rate = sim_set_fix_rate,
		.get_fix_rate = sim_get_fix_rate,
		.set_enabled_systems = sim_set_enabled_systems,
		.get_enabled_systems = sim_get_enabled_systems,
		.get_supported_systems = sim_get_supported_systems,
	},
	.set_pulse = sim_set_pulse,
	.sleep = sim_sleep,
	.wake = sim_wake,
	.utc_valid = sim_utc_valid,
};

#define SIM_DEFINE(inst)                                                                                      \
	static struct sim_data data_##inst;                                                                  \
	static const struct sim_config config_##inst = {                                                     \
		.hwtime = DEVICE_DT_GET(DT_INST_PHANDLE(inst, hwtime)),                                       \
	};                                                                                                    \
	DEVICE_DT_INST_DEFINE(inst, sim_init, NULL, &data_##inst, &config_##inst, POST_KERNEL,                \
			      CONFIG_GNSS_INIT_PRIORITY, &sim_api);

DT_INST_FOREACH_STATUS_OKAY(SIM_DEFINE)
