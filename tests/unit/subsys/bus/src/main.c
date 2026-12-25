/* SPDX-License-Identifier: Apache-2.0 */
#include <zephyr/ztest.h>
#include <oblfw/bus.h>
#include <oblfw/hwtime.h>

static const struct device *const clock_dev = DEVICE_DT_GET(DT_CHOSEN(obl_hwtime));

static uint32_t late(void)
{
	struct oblfw_bus_stats stats;

	oblfw_bus_stats_get(&stats);
	return stats.late_pps;
}

static void post(enum oblfw_event_type type, uint64_t local_us)
{
	const struct oblfw_event ev = {.type = type, .local_us = local_us};

	zassert_ok(oblfw_bus_post(&ev, K_NO_WAIT));
}

static struct oblfw_event take(void)
{
	struct oblfw_event ev;

	zassert_ok(oblfw_bus_get(&ev, K_NO_WAIT));
	return ev;
}

static void before(void *fixture)
{
	struct oblfw_event ev;

	ARG_UNUSED(fixture);
	while (oblfw_bus_get(&ev, K_NO_WAIT) == 0) {
	}
	k_sleep(K_MSEC(50));
}

ZTEST(bus, test_event_without_time_is_stamped_with_a_margin)
{
	post(OBLFW_EV_TICK, 0);
	zassert_equal(take().local_us, oblfw_hwtime_now_us(clock_dev) - CONFIG_OBLFW_BUS_BACKDATE_US);
}

/* The pulse was timed before the tick is taken and is queued after it. */
ZTEST(bus, test_pulse_just_behind_a_tick_is_kept)
{
	const uint64_t now = oblfw_hwtime_now_us(clock_dev);
	const uint32_t dropped = late();
	struct oblfw_event tick;
	struct oblfw_event pulse;

	post(OBLFW_EV_TICK, 0);
	tick = take();
	post(OBLFW_EV_PPS, now - 400u);
	pulse = take();
	zassert_equal(pulse.type, OBLFW_EV_PPS);
	zassert_equal(pulse.local_us, now - 400u);
	zassert_true(pulse.local_us >= tick.local_us);
	zassert_equal(late(), dropped);
}

ZTEST(bus, test_old_pulse_is_dropped_and_counted)
{
	const uint64_t now = oblfw_hwtime_now_us(clock_dev);
	const uint32_t dropped = late();
	struct oblfw_event ev;

	post(OBLFW_EV_GNSS_FIX, now);
	post(OBLFW_EV_PPS, now - 1u);
	post(OBLFW_EV_PPS, now);
	zassert_equal(take().type, OBLFW_EV_GNSS_FIX);
	ev = take();
	zassert_equal(ev.type, OBLFW_EV_PPS);
	zassert_equal(ev.local_us, now);
	zassert_equal(late(), dropped + 1u);
}

ZTEST(bus, test_old_fix_and_state_are_raised)
{
	const uint64_t now = oblfw_hwtime_now_us(clock_dev);

	post(OBLFW_EV_PPS, now);
	post(OBLFW_EV_GNSS_FIX, now - 30000u);
	post(OBLFW_EV_TIME_STATE, now - 20000u);
	for (int i = 0; i < 3; i++) {
		zassert_equal(take().local_us, now);
	}
}

/* Dropping an old pulse does not lengthen the wait. */
ZTEST(bus, test_wait_ends_in_time)
{
	const int64_t start = k_uptime_get();
	const uint64_t now = oblfw_hwtime_now_us(clock_dev);
	struct oblfw_event ev;

	post(OBLFW_EV_GNSS_FIX, now);
	(void)take();
	post(OBLFW_EV_PPS, now - 5000u);
	zassert_not_ok(oblfw_bus_get(&ev, K_MSEC(20)));
	zassert_within(k_uptime_get() - start, 20, 1);
}

static void timer_posts(struct k_timer *timer)
{
	ARG_UNUSED(timer);
	post((k_uptime_ticks() % 3) == 0 ? OBLFW_EV_PPS : OBLFW_EV_TICK,
	     (k_uptime_ticks() % 3) == 0 ? oblfw_hwtime_now_us(clock_dev) : 0u);
}

ZTEST(bus, test_order_with_posts_from_an_interrupt)
{
	static K_TIMER_DEFINE(timer, timer_posts, NULL);
	const uint32_t dropped = late();
	uint64_t last = 0;
	struct oblfw_event ev;

	k_timer_start(&timer, K_USEC(70), K_USEC(70));
	for (int i = 0; i < 2000; i++) {
		zassert_ok(oblfw_bus_get(&ev, K_MSEC(10)));
		zassert_true(ev.local_us >= last, "event %d goes back", i);
		last = ev.local_us;
		if ((i % 7) == 0) {
			k_busy_wait(150);
		}
	}
	k_timer_stop(&timer);
	zassert_equal(late(), dropped);
}

ZTEST(bus, test_full_queue_is_counted)
{
	struct oblfw_bus_stats start;
	struct oblfw_bus_stats end;
	const struct oblfw_event ev = {.type = OBLFW_EV_TICK};

	oblfw_bus_stats_get(&start);
	for (int i = 0; i < CONFIG_OBLFW_BUS_DEPTH; i++) {
		post(OBLFW_EV_TICK, 0);
	}
	zassert_not_ok(oblfw_bus_post(&ev, K_NO_WAIT));
	oblfw_bus_stats_get(&end);
	zassert_equal(end.full, start.full + 1u);
}

ZTEST_SUITE(bus, NULL, NULL, before, NULL, NULL);
