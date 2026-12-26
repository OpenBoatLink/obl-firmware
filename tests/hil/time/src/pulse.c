/* SPDX-License-Identifier: Apache-2.0 */
/* Commands gen, echo, cap, pins and s3: edges out, edges in, and what lies between them. */
#include <stdlib.h>
#include <string.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/kernel.h>
#include <zephyr/shell/shell.h>
#include <oblfw/hwtime.h>
#ifdef CONFIG_OBLFW_HWTIME_ESP32S3
#include <oblfw/hwtime_esp32s3.h>
#endif
#ifdef CONFIG_OBLFW_GNSS_FEED
#include <oblfw/gnss_feed.h>
#endif

#define USER_NODE    DT_PATH(zephyr_user)
#define CLOCK_NODE   DT_CHOSEN(obl_hwtime)
#define WIDTH_US     100u
#define PERIOD_US    1000000u
#define GLITCH_US    200000u
#define FALSE_EDGE_US 150000u /* as gnss_feed: a pulse can have false edges at its end */
#define CAP_TEST     OBLFW_HWTIME_CAPTURE_RADIO /* the overlays put the test input there */

static const struct device *const clock_dev = DEVICE_DT_GET(CLOCK_NODE);
static const struct gpio_dt_spec out = GPIO_DT_SPEC_GET(USER_NODE, out_gpios);
static const struct gpio_dt_spec pulse_in = GPIO_DT_SPEC_GET_OR(CLOCK_NODE, pps_gpios, {0});

#define SCAN_SPEC(node, prop, i) GPIO_DT_SPEC_GET_BY_IDX(node, prop, i)
static const struct gpio_dt_spec scan_pins[] = {
	DT_FOREACH_PROP_ELEM_SEP(USER_NODE, scan_gpios, SCAN_SPEC, (,))
};

/* ------------------------------------------------------------- pulses out */

static uint64_t next_us;     /* start of the next pulse of the generator */
static bool generating;
static atomic_t glitch_wanted;
static bool glitch_running;
static uint32_t missed;      /* pulses that could not be set in time */

static int out_prepare(void)
{
	const struct oblfw_hwtime_action high = {
		.type = OBLFW_HWTIME_ACTION_PIN, .pin = {.gpio = out, .level = 1}};
	const struct oblfw_hwtime_action low = {
		.type = OBLFW_HWTIME_ACTION_PIN, .pin = {.gpio = out, .level = 0}};
	int ret;

	generating = false;
	(void)oblfw_hwtime_compare_cancel(clock_dev, OBLFW_HWTIME_COMPARE_TX);
	(void)oblfw_hwtime_compare_cancel(clock_dev, OBLFW_HWTIME_COMPARE_AUX);
	ret = gpio_pin_configure_dt(&out, GPIO_OUTPUT_INACTIVE);
	if (ret == 0) {
		ret = oblfw_hwtime_compare_action_set(clock_dev, OBLFW_HWTIME_COMPARE_TX, &high);
	}
	if (ret == 0) {
		ret = oblfw_hwtime_compare_action_set(clock_dev, OBLFW_HWTIME_COMPARE_AUX, &low);
	}
	return ret;
}

static void pulse_ended(const struct device *dev, uint8_t ch, uint64_t at_us, void *user);

static void pulse_set(uint64_t at_us)
{
	if (oblfw_hwtime_compare_set(clock_dev, OBLFW_HWTIME_COMPARE_TX, at_us, NULL, NULL) != 0 ||
	    oblfw_hwtime_compare_set(clock_dev, OBLFW_HWTIME_COMPARE_AUX, at_us + WIDTH_US, pulse_ended, NULL) != 0) {
		missed++;
	}
}

static void pulse_ended(const struct device *dev, uint8_t ch, uint64_t at_us, void *user)
{
	ARG_UNUSED(dev);
	ARG_UNUSED(ch);
	ARG_UNUSED(at_us);
	ARG_UNUSED(user);
	if (!generating) {
		return;
	}
	if (!glitch_running && atomic_set(&glitch_wanted, 0) != 0) {
		glitch_running = true;
		pulse_set(next_us + GLITCH_US);
		return;
	}
	glitch_running = false;
	next_us += PERIOD_US;
	pulse_set(next_us);
}

static int cmd_gen_start(const struct shell *sh, size_t argc, char **argv)
{
	const int ret = out_prepare();

	ARG_UNUSED(argc);
	ARG_UNUSED(argv);
	if (ret != 0) {
		shell_error(sh, "output pin: %d", ret);
		return ret;
	}
	missed = 0u;
	glitch_running = false;
	atomic_clear(&glitch_wanted);
	next_us = oblfw_hwtime_now_us(clock_dev) + 100000u;
	generating = true;
	pulse_set(next_us);
	shell_print(sh, "one pulse of %u us a second", WIDTH_US);
	return 0;
}

static int cmd_gen_glitch(const struct shell *sh, size_t argc, char **argv)
{
	ARG_UNUSED(argc);
	ARG_UNUSED(argv);
	if (!generating) {
		shell_error(sh, "gen start first");
		return -EAGAIN;
	}
	atomic_set(&glitch_wanted, 1);
	shell_print(sh, "one extra pulse %u ms after the next one", GLITCH_US / 1000u);
	return 0;
}

static int cmd_gen_stop(const struct shell *sh, size_t argc, char **argv)
{
	ARG_UNUSED(argc);
	ARG_UNUSED(argv);
	shell_print(sh, "stopped, %u pulses missed", missed);
	return out_prepare();
}

static uint32_t echo_us;

static void echo_edge(const struct device *dev, uint8_t ch, uint64_t at_us, void *user)
{
	ARG_UNUSED(dev);
	ARG_UNUSED(ch);
	ARG_UNUSED(user);
	pulse_set(at_us + echo_us);
}

static int cmd_echo(const struct shell *sh, size_t argc, char **argv)
{
	const unsigned long ms = strtoul(argv[1], NULL, 10);
	int ret = out_prepare();

	ARG_UNUSED(argc);
	if (ms > 900u) {
		shell_error(sh, "at most 900 ms, 0 stops");
		return -EINVAL;
	}
	echo_us = (uint32_t)ms * 1000u;
	if (ret == 0) {
		ret = oblfw_hwtime_capture_start(clock_dev, CAP_TEST, ms != 0u ? echo_edge : NULL, NULL);
	}
	shell_print(sh, "echo: %d", ret);
	return ret;
}

/* -------------------------------------------------------------- pulses in */

K_MSGQ_DEFINE(edges, sizeof(uint64_t), 32, 8);

static void log_edge(const struct device *dev, uint8_t ch, uint64_t at_us, void *user)
{
	ARG_UNUSED(dev);
	ARG_UNUSED(ch);
	ARG_UNUSED(user);
	(void)k_msgq_put(&edges, &at_us, K_NO_WAIT);
}

static uint32_t square_root(uint64_t value)
{
	uint64_t root = 0u;

	for (uint64_t bit = UINT64_C(1) << 31; bit != 0u; bit >>= 1) {
		if ((root + bit) * (root + bit) <= value) {
			root += bit;
		}
	}
	return (uint32_t)root;
}

/* cap log <n> [pulse]: differences between edges. */
static int cmd_cap_log(const struct shell *sh, size_t argc, char **argv)
{
	const uint32_t wanted = (uint32_t)strtoul(argv[1], NULL, 10);
	const bool pulse = argc > 2u && strcmp(argv[2], "pulse") == 0;
	const uint8_t ch = pulse ? OBLFW_HWTIME_CAPTURE_PPS : CAP_TEST;
	uint64_t before = 0u;
	uint64_t at;
	uint32_t n = 0u;
	uint32_t ignored = 0u;
	int64_t base = 0; /* the first difference; the sums stay small around it */
	int64_t sum = 0;
	int64_t least = INT64_MAX;
	int64_t most = INT64_MIN;
	uint64_t squares = 0u;
	int ret;

	k_msgq_purge(&edges);
	ret = oblfw_hwtime_capture_start(clock_dev, ch, log_edge, NULL);
	if (ret != 0) {
		shell_error(sh, "no such input: %d", ret);
		return ret;
	}
	while (n < wanted && k_msgq_get(&edges, &at, K_SECONDS(3)) == 0) {
		if (before != 0u && at - before < FALSE_EDGE_US) {
			ignored++;
			continue;
		}
		if (before != 0u) {
			const int64_t diff = (int64_t)(at - before);
			int64_t off;

			if (n == 0u) {
				base = diff;
			}
			off = diff - base;
			n++;
			sum += off;
			squares += (uint64_t)(off * off);
			least = MIN(least, diff);
			most = MAX(most, diff);
			if (wanted <= 20u) {
				shell_print(sh, "%llu +%lld", at, diff);
			}
		}
		before = at;
	}
	(void)oblfw_hwtime_capture_start(clock_dev, ch, NULL, NULL);
#ifdef CONFIG_OBLFW_GNSS_FEED
	if (pulse) {
		oblfw_gnss_feed_restart(); /* it lost the input to this command */
	}
#endif
	if (n == 0u) {
		shell_print(sh, "no edges");
		return 0;
	}
	/* Nanoseconds; exact as long as the differences stay within some milliseconds of each other. */
	shell_print(sh, "n %u, mean %lld ns, deviation %u ns, min %lld us, max %lld us, %u false edges%s", n,
		    base * 1000 + sum * 1000 / (int64_t)n,
		    square_root((squares * 1000000u - (uint64_t)(sum * sum) * 1000000u / n) / n), least, most, ignored,
		    n < wanted ? ", then 3 s without an edge" : "");
	return 0;
}

/* The pins are read, not armed, so that the pulse input stays as it is. */
static int cmd_pins_scan(const struct shell *sh, size_t argc, char **argv)
{
	const int64_t end = k_uptime_get() + 10000;
	uint32_t rises[ARRAY_SIZE(scan_pins)] = {0};
	int level[ARRAY_SIZE(scan_pins)];

	ARG_UNUSED(argc);
	ARG_UNUSED(argv);
	ARRAY_FOR_EACH(scan_pins, i) {
		if (scan_pins[i].port != pulse_in.port || scan_pins[i].pin != pulse_in.pin) {
			(void)gpio_pin_configure_dt(&scan_pins[i], GPIO_INPUT);
		}
		level[i] = gpio_pin_get_dt(&scan_pins[i]);
	}
	shell_print(sh, "reading for 10 s; a pulse shorter than 1 ms can be missed");
	while (k_uptime_get() < end) {
		ARRAY_FOR_EACH(scan_pins, i) {
			const int now = gpio_pin_get_dt(&scan_pins[i]);

			rises[i] += now == 1 && level[i] == 0 ? 1u : 0u;
			level[i] = now;
		}
		k_usleep(500);
	}
	ARRAY_FOR_EACH(scan_pins, i) {
		shell_print(sh, "%s pin %u: %u rising edges, now %d", scan_pins[i].port->name, scan_pins[i].pin,
			    rises[i], level[i]);
	}
	return 0;
}

static int cmd_s3_offset(const struct shell *sh, size_t argc, char **argv)
{
	ARG_UNUSED(argc);
	ARG_UNUSED(argv);
#ifdef CONFIG_OBLFW_HWTIME_ESP32S3
	for (uint8_t ch = 0u; ch < OBLFW_HWTIME_COMPARE_COUNT; ch++) {
		struct oblfw_hwtime_esp32s3_offset offset;

		(void)oblfw_hwtime_esp32s3_offset_get(clock_dev, ch, &offset);
		shell_print(sh, "timer %u: offset %lld, spread %u, %u checks, %u changes", ch, offset.offset,
			    offset.spread, offset.checks, offset.changes);
	}
	return 0;
#else
	shell_print(sh, "only on the ESP32-S3");
	return -ENOTSUP;
#endif
}

SHELL_STATIC_SUBCMD_SET_CREATE(sub_gen, SHELL_CMD(start, NULL, "One pulse a second on the output", cmd_gen_start),
			       SHELL_CMD(glitch, NULL, "One extra pulse", cmd_gen_glitch),
			       SHELL_CMD(stop, NULL, "Stop", cmd_gen_stop), SHELL_SUBCMD_SET_END);
SHELL_STATIC_SUBCMD_SET_CREATE(sub_cap,
			       SHELL_CMD_ARG(log, NULL, "<n> [pulse]: time n differences of the test or pulse input",
					     cmd_cap_log, 2, 1),
			       SHELL_SUBCMD_SET_END);
SHELL_STATIC_SUBCMD_SET_CREATE(sub_pins, SHELL_CMD(scan, NULL, "Count edges on pins for 10 s", cmd_pins_scan),
			       SHELL_SUBCMD_SET_END);
SHELL_STATIC_SUBCMD_SET_CREATE(sub_s3, SHELL_CMD(offset, NULL, "Clock against its timers", cmd_s3_offset),
			       SHELL_SUBCMD_SET_END);
SHELL_CMD_REGISTER(gen, &sub_gen, "Pulses on the output pin", NULL);
SHELL_CMD_ARG_REGISTER(echo, NULL, "<ms>: answer each edge of the test input after this time", cmd_echo, 2, 0);
SHELL_CMD_REGISTER(cap, &sub_cap, "Times of edges", NULL);
SHELL_CMD_REGISTER(pins, &sub_pins, "Look for the time pulse", NULL);
SHELL_CMD_REGISTER(s3, &sub_s3, "Checks of the ESP32-S3", NULL);
