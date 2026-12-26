/* SPDX-License-Identifier: Apache-2.0 */
/* Commands feed, hold and gnss: the receiver and the time made of it. */
#include <stdlib.h>
#include <string.h>
#include <zephyr/kernel.h>
#include <zephyr/shell/shell.h>
#include <zephyr/sys/printk.h>
#include <obl/timebase.h>
#include <oblfw/bus.h>
#include <oblfw/gnss.h>
#include <oblfw/gnss_feed.h>
#ifdef CONFIG_OBLFW_GNSS_L76K
#include <oblfw/gnss_l76k.h>
#endif
#include "feed.h"

static const struct device *const gnss_dev = DEVICE_DT_GET(DT_CHOSEN(obl_gnss));
static const char *const state_names[] = {"none", "wait-utc", "pairing", "pps", "late", "lost"};

static obl_timebase_t tb; /* used by the main thread only */
static bool tb_ready;
static atomic_t printing;
static atomic_t hold_wanted_s;
static uint64_t hold_end_us; /* 0: the pulses go to the time base */
static uint64_t pulse_us;

static void pulse_taken(const struct oblfw_event *ev)
{
	const uint32_t wanted_s = (uint32_t)atomic_set(&hold_wanted_s, 0);
	uint64_t second;
	uint32_t sub;
	uint32_t unc;

	pulse_us = ev->local_us;
	if (wanted_s != 0u) {
		hold_end_us = ev->local_us + (uint64_t)wanted_s * USEC_PER_SEC;
	}
	if (hold_end_us != 0u && obl_timebase_now_utc(&tb, ev->local_us, &second, &sub) == OBL_BASE_OK &&
	    obl_timebase_uncertainty_us(&tb, ev->local_us, &unc) == OBL_BASE_OK) {
		/* The pulse is the truth: what the time base says at that instant, less the second it marks. */
		const int64_t error = (int64_t)(second - ev->pps.unix_s) * USEC_PER_SEC + sub;

		printk("hold %lld s to go, error %lld us, stated %u us\n",
		       (long long)(hold_end_us - ev->local_us) / USEC_PER_SEC, (long long)error, unc);
	}
	if (hold_end_us != 0u && ev->local_us >= hold_end_us) {
		hold_end_us = 0u;
		printk("hold ends\n");
	}
	if (hold_end_us == 0u) {
		(void)obl_timebase_on_pps(&tb, ev->local_us, ev->pps.unix_s);
	}
}

void feed_poll(void)
{
	struct oblfw_event ev;
	const bool print = atomic_get(&printing) != 0;

	if (!tb_ready) {
		tb_ready = obl_timebase_init(&tb, NULL) == OBL_BASE_OK;
	}
	if (oblfw_bus_get(&ev, K_MSEC(200)) != 0) {
		return;
	}
	switch (ev.type) {
	case OBLFW_EV_PPS:
		pulse_taken(&ev);
		if (print) {
			printk("pulse %llu utc %llu\n", ev.local_us, ev.pps.unix_s);
		}
		break;
	case OBLFW_EV_GNSS_FIX:
		if (ev.fix.whole_second && hold_end_us == 0u) {
			(void)obl_timebase_on_gnss_time(&tb, ev.local_us, ev.fix.fix_ms / MSEC_PER_SEC);
		}
		if (print) {
			printk("fix %llu ms, %s, %u satellites, %llu us after the pulse\n", ev.fix.fix_ms,
			       ev.fix.whole_second ? "sure" : "not sure", ev.fix.satellites,
			       pulse_us != 0u ? ev.local_us - pulse_us : 0u);
		}
		break;
	case OBLFW_EV_TIME_STATE:
		printk("state %s at %llu, last pulse %llu\n", state_names[ev.time.state], ev.local_us, pulse_us);
		break;
	default:
		break;
	}
}

static int cmd_feed_on(const struct shell *sh, size_t argc, char **argv)
{
	ARG_UNUSED(sh);
	ARG_UNUSED(argc);
	atomic_set(&printing, strcmp(argv[0], "on") == 0 ? 1 : 0);
	return 0;
}

static int cmd_feed_show(const struct shell *sh, size_t argc, char **argv)
{
	struct oblfw_gnss_feed_stats stats;
	struct oblfw_bus_stats bus;

	ARG_UNUSED(argc);
	ARG_UNUSED(argv);
	oblfw_gnss_feed_stats_get(&stats);
	oblfw_bus_stats_get(&bus);
	shell_print(sh, "state %s, edges %u, accepted %u, glitches %u, disagreements %u, losses %u, refused %u",
		    state_names[stats.state], stats.edges, stats.accepted, stats.glitches, stats.disagreements,
		    stats.losses, stats.refused);
	shell_print(sh, "events lost %u, late pulses %u", bus.full, bus.late_pps);
	return 0;
}

static int cmd_hold(const struct shell *sh, size_t argc, char **argv)
{
	const unsigned long seconds = strtoul(argv[1], NULL, 10);

	ARG_UNUSED(argc);
	if (seconds == 0u || seconds > 86400u) {
		shell_error(sh, "1 to 86400 s");
		return -EINVAL;
	}
	atomic_set(&hold_wanted_s, (atomic_val_t)seconds);
	shell_print(sh, "from the next reported pulse on, for %lu s", seconds);
	return 0;
}

static int cmd_gnss_rate(const struct shell *sh, size_t argc, char **argv)
{
	const int ret = oblfw_gnss_set_rate(gnss_dev, (uint32_t)strtoul(argv[1], NULL, 10));

	ARG_UNUSED(argc);
	shell_print(sh, "%d", ret);
	return ret;
}

static int cmd_gnss_systems(const struct shell *sh, size_t argc, char **argv)
{
	gnss_systems_t systems = 0u;
	int ret;

	ARG_UNUSED(argc);
	systems |= strchr(argv[1], 'g') != NULL ? GNSS_SYSTEM_GPS : 0u;
	systems |= strchr(argv[1], 'b') != NULL ? GNSS_SYSTEM_BEIDOU : 0u;
	systems |= strchr(argv[1], 'r') != NULL ? GNSS_SYSTEM_GLONASS : 0u;
	ret = oblfw_gnss_set_systems(gnss_dev, systems);
	shell_print(sh, "%d", ret);
	return ret;
}

static int cmd_gnss_sleep(const struct shell *sh, size_t argc, char **argv)
{
	const int ret = strcmp(argv[0], "sleep") == 0 ? oblfw_gnss_sleep(gnss_dev) : oblfw_gnss_wake(gnss_dev);

	ARG_UNUSED(argc);
	shell_print(sh, "%d", ret);
	return ret;
}

#ifdef CONFIG_OBLFW_GNSS_L76K
static int cmd_gnss_status(const struct shell *sh, size_t argc, char **argv)
{
	struct oblfw_gnss_l76k_status status;

	ARG_UNUSED(argc);
	ARG_UNUSED(argv);
	oblfw_gnss_l76k_status_get(gnss_dev, &status);
	shell_print(sh, "%s at %u baud, %u sentences, %u set-ups, %u failures", status.ready ? "ready" : "not ready",
		    status.baud, status.sentences, status.setups, status.failures);
	return 0;
}

static int cmd_gnss_cold(const struct shell *sh, size_t argc, char **argv)
{
	const int ret = oblfw_gnss_l76k_send(gnss_dev, "PCAS10,2");

	ARG_UNUSED(argc);
	ARG_UNUSED(argv);
	oblfw_gnss_feed_restart();
	shell_print(sh, "%d", ret);
	return ret;
}

static int cmd_gnss_raw(const struct shell *sh, size_t argc, char **argv)
{
	const int ret = oblfw_gnss_l76k_send(gnss_dev, argv[1]);

	ARG_UNUSED(argc);
	shell_print(sh, "%d", ret);
	return ret;
}
#endif

SHELL_STATIC_SUBCMD_SET_CREATE(sub_feed, SHELL_CMD(on, NULL, "Print pulses and positions", cmd_feed_on),
			       SHELL_CMD(off, NULL, "Print changes of the state only", cmd_feed_on),
			       SHELL_CMD(show, NULL, "State and counters", cmd_feed_show), SHELL_SUBCMD_SET_END);
SHELL_STATIC_SUBCMD_SET_CREATE(sub_gnss, SHELL_CMD_ARG(rate, NULL, "<positions a second>", cmd_gnss_rate, 2, 0),
			       SHELL_CMD_ARG(systems, NULL, "letters g GPS, b BeiDou, r GLONASS", cmd_gnss_systems, 2,
					     0),
			       SHELL_CMD(sleep, NULL, "Sleep", cmd_gnss_sleep),
			       SHELL_CMD(wake, NULL, "Wake", cmd_gnss_sleep),
#ifdef CONFIG_OBLFW_GNSS_L76K
			       SHELL_CMD(status, NULL, "Speed and set-ups", cmd_gnss_status),
			       SHELL_CMD(cold, NULL, "Cold start", cmd_gnss_cold),
			       SHELL_CMD_ARG(raw, NULL, "Command without $ and checksum", cmd_gnss_raw, 2, 0),
#endif
			       SHELL_SUBCMD_SET_END);
SHELL_CMD_REGISTER(feed, &sub_feed, "The time path", NULL);
SHELL_CMD_ARG_REGISTER(hold, NULL, "<s>: keep the pulses from the time base and print its error", cmd_hold, 2, 0);
SHELL_CMD_REGISTER(gnss, &sub_gnss, "The receiver", NULL);
