/* SPDX-License-Identifier: Apache-2.0 */
/* What every clock driver has to do. Only hwtime.h is used. */
#include <zephyr/drivers/gpio.h>
#include <zephyr/ztest.h>
#include <oblfw/hwtime.h>
#include "fixture.h"

static const struct device *const dev = DEVICE_DT_GET(DT_CHOSEN(obl_hwtime));
static const struct gpio_dt_spec action_pin = GPIO_DT_SPEC_GET(DT_PATH(zephyr_user), action_gpios);

static uint32_t calls;
static uint8_t call_ch;
static uint64_t call_at_us;
static uint64_t call_now_us;
static int call_pin;
static void *call_user;

static void called(const struct device *clock_dev, uint8_t ch, uint64_t at_us, void *user)
{
	calls++;
	call_ch = ch;
	call_at_us = at_us;
	call_now_us = oblfw_hwtime_now_us(clock_dev);
	call_pin = gpio_pin_get_dt(&action_pin);
	call_user = user;
}

static void before(void *fixture)
{
	ARG_UNUSED(fixture);
	zassert_true(device_is_ready(dev));
	zassert_ok(gpio_pin_configure_dt(&action_pin, GPIO_INPUT | GPIO_OUTPUT_INACTIVE));
	for (uint8_t ch = 0; ch < OBLFW_HWTIME_COMPARE_COUNT; ch++) {
		zassert_ok(oblfw_hwtime_compare_cancel(dev, ch));
		zassert_ok(oblfw_hwtime_compare_action_set(dev, ch, NULL));
	}
	calls = 0;
	k_sleep(K_MSEC(10));
}

ZTEST(hwtime, test_time_never_goes_back)
{
	uint64_t last = oblfw_hwtime_now_us(dev);
	const uint64_t first = last;

	for (uint32_t i = 0; i < 100000u; i++) {
		const uint64_t now = oblfw_hwtime_now_us(dev);

		zassert_true(now >= last);
		last = now;
		if ((i % 100u) == 0u) {
			k_busy_wait(37);
		}
	}
	zassert_true(last > first);
}

ZTEST(hwtime, test_time_runs_in_microseconds)
{
	const uint64_t start = oblfw_hwtime_now_us(dev);

	k_sleep(K_SECONDS(2));
	zassert_within(oblfw_hwtime_now_us(dev) - start, 2000000, 2000);
}

ZTEST(hwtime, test_compare_in_the_past_is_refused)
{
	const uint64_t now = oblfw_hwtime_now_us(dev);

	zassert_equal(oblfw_hwtime_compare_set(dev, OBLFW_HWTIME_COMPARE_TX, now, called, NULL), -ETIME);
	zassert_equal(oblfw_hwtime_compare_set(dev, OBLFW_HWTIME_COMPARE_TX, now - 1u, called, NULL), -ETIME);
	k_sleep(K_MSEC(5));
	zassert_equal(calls, 0u);
}

ZTEST(hwtime, test_compare_fires_once_in_time)
{
	for (uint8_t ch = 0; ch < OBLFW_HWTIME_COMPARE_COUNT; ch++) {
		const uint64_t at = oblfw_hwtime_now_us(dev) + 12345u;

		calls = 0;
		zassert_ok(oblfw_hwtime_compare_set(dev, ch, at, called, &calls));
		k_sleep(K_MSEC(12));
		zassert_equal(calls, 0u);
		k_sleep(K_MSEC(20));
		zassert_equal(calls, 1u);
		zassert_equal(call_ch, ch);
		zassert_equal(call_at_us, at);
		zassert_equal(call_user, &calls);
		zassert_true(call_now_us >= at && call_now_us - at <= fixture_late_us, "%lld us late",
			     (long long)(call_now_us - at));
	}
}

ZTEST(hwtime, test_channels_do_not_disturb_each_other)
{
	const uint64_t now = oblfw_hwtime_now_us(dev);

	zassert_ok(oblfw_hwtime_compare_set(dev, OBLFW_HWTIME_COMPARE_TX, now + 5000u, called, NULL));
	zassert_ok(oblfw_hwtime_compare_set(dev, OBLFW_HWTIME_COMPARE_AUX, now + 3000u, called, NULL));
	k_sleep(K_MSEC(4));
	zassert_equal(calls, 1u);
	zassert_equal(call_ch, OBLFW_HWTIME_COMPARE_AUX);
	k_sleep(K_MSEC(4));
	zassert_equal(calls, 2u);
	zassert_equal(call_ch, OBLFW_HWTIME_COMPARE_TX);
}

ZTEST(hwtime, test_a_new_time_replaces_the_old_one)
{
	const uint64_t now = oblfw_hwtime_now_us(dev);

	zassert_ok(oblfw_hwtime_compare_set(dev, OBLFW_HWTIME_COMPARE_TX, now + 3000u, called, NULL));
	zassert_ok(oblfw_hwtime_compare_set(dev, OBLFW_HWTIME_COMPARE_TX, now + 6000u, called, NULL));
	k_sleep(K_MSEC(5));
	zassert_equal(calls, 0u);
	k_sleep(K_MSEC(5));
	zassert_equal(calls, 1u);
	zassert_equal(call_at_us, now + 6000u);
}

ZTEST(hwtime, test_cancel_stops_callback_and_action)
{
	const struct oblfw_hwtime_action on = {
		.type = OBLFW_HWTIME_ACTION_PIN, .pin = {.gpio = action_pin, .level = 1}};

	zassert_ok(oblfw_hwtime_compare_action_set(dev, OBLFW_HWTIME_COMPARE_TX, &on));
	zassert_ok(oblfw_hwtime_compare_set(dev, OBLFW_HWTIME_COMPARE_TX, oblfw_hwtime_now_us(dev) + 3000u, called,
					    NULL));
	zassert_ok(oblfw_hwtime_compare_cancel(dev, OBLFW_HWTIME_COMPARE_TX));
	k_sleep(K_MSEC(10));
	zassert_equal(calls, 0u);
	zassert_equal(gpio_pin_get_dt(&action_pin), 0);
}

ZTEST(hwtime, test_pin_action)
{
	struct oblfw_hwtime_action set = {
		.type = OBLFW_HWTIME_ACTION_PIN, .pin = {.gpio = action_pin, .level = 1}};

	zassert_ok(oblfw_hwtime_compare_action_set(dev, OBLFW_HWTIME_COMPARE_TX, &set));
	zassert_equal(gpio_pin_get_dt(&action_pin), 0);
	zassert_ok(oblfw_hwtime_compare_set(dev, OBLFW_HWTIME_COMPARE_TX, oblfw_hwtime_now_us(dev) + 3000u, called,
					    NULL));
	set.pin.level = 0;
	zassert_equal(oblfw_hwtime_compare_action_set(dev, OBLFW_HWTIME_COMPARE_TX, &set), -EBUSY);
	k_sleep(K_MSEC(2));
	zassert_equal(gpio_pin_get_dt(&action_pin), 0);
	k_sleep(K_MSEC(2));
	zassert_equal(gpio_pin_get_dt(&action_pin), 1);
	zassert_equal(calls, 1u);
	zassert_equal(call_pin, 1, "the action comes before the callback");
}

static uint32_t action_calls;

static void action_run(void *user)
{
	action_calls += *(uint32_t *)user;
}

ZTEST(hwtime, test_call_action_and_bad_actions)
{
	uint32_t step = 3;
	const struct oblfw_hwtime_action call = {
		.type = OBLFW_HWTIME_ACTION_CALL, .call = {.run = action_run, .user = &step}};
	const struct oblfw_hwtime_action no_call = {.type = OBLFW_HWTIME_ACTION_CALL};
	const struct oblfw_hwtime_action no_pin = {.type = OBLFW_HWTIME_ACTION_PIN};
	const struct oblfw_hwtime_action no_reg = {.type = OBLFW_HWTIME_ACTION_REG};

	action_calls = 0;
	zassert_ok(oblfw_hwtime_compare_action_set(dev, OBLFW_HWTIME_COMPARE_AUX, &call));
	zassert_ok(oblfw_hwtime_compare_set(dev, OBLFW_HWTIME_COMPARE_AUX, oblfw_hwtime_now_us(dev) + 1000u, NULL,
					    NULL));
	k_sleep(K_MSEC(3));
	zassert_equal(action_calls, 3u);
	zassert_equal(oblfw_hwtime_compare_action_set(dev, 0, &no_call), -EINVAL);
	zassert_equal(oblfw_hwtime_compare_action_set(dev, 0, &no_pin), -EINVAL);
	zassert_equal(oblfw_hwtime_compare_action_set(dev, 0, &no_reg), -EINVAL);
	zassert_equal(oblfw_hwtime_compare_action_set(dev, OBLFW_HWTIME_COMPARE_COUNT, NULL), -EINVAL);
}

ZTEST(hwtime, test_capture_lies_between_two_reads)
{
	uint64_t from;
	uint64_t to;

	zassert_ok(oblfw_hwtime_capture_start(dev, OBLFW_HWTIME_CAPTURE_PPS, called, &calls));
	for (uint32_t i = 1; i <= 5u; i++) {
		k_sleep(K_USEC(777));
		from = oblfw_hwtime_now_us(dev);
		fixture_edge();
		to = oblfw_hwtime_now_us(dev);
		zassert_equal(calls, i);
		zassert_equal(call_ch, OBLFW_HWTIME_CAPTURE_PPS);
		zassert_equal(call_user, &calls);
		zassert_true(call_at_us >= from && call_at_us <= to);
	}
	zassert_ok(oblfw_hwtime_capture_start(dev, OBLFW_HWTIME_CAPTURE_PPS, NULL, NULL));
	fixture_edge();
	zassert_equal(calls, 5u);
}

ZTEST(hwtime, test_input_that_does_not_exist)
{
	zassert_equal(oblfw_hwtime_capture_start(dev, OBLFW_HWTIME_CAPTURE_COUNT, called, NULL), -EINVAL);
	zassert_equal(oblfw_hwtime_capture_start(dev, OBLFW_HWTIME_CAPTURE_RADIO, called, NULL),
		      fixture_has_radio_input ? 0 : -ENOTSUP);
}

ZTEST_SUITE(hwtime, NULL, NULL, before, NULL, NULL);
