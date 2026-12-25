/* SPDX-License-Identifier: Apache-2.0 */
/*
 * From the simulated receiver to the time base of obl-core. The test plays the
 * engine: it takes the events from the bus and gives them to the time base.
 */
#include <string.h>
#include <zephyr/drivers/gnss/gnss_publish.h>
#include <zephyr/ztest.h>
#include <obl/timebase.h>
#include <oblfw/bus.h>
#include <oblfw/gnss.h>
#include <oblfw/gnss_feed.h>
#include <oblfw/gnss_sim.h>
#include <oblfw/hwtime.h>
#include <oblfw/hwtime_sim.h>

#define CRYSTAL_PPB 15000
#define WAIT_S      CONFIG_OBLFW_GNSS_UTC_WAIT_S

static const struct device *const clock_dev = DEVICE_DT_GET(DT_CHOSEN(obl_hwtime));
static const struct device *const gnss_dev = DEVICE_DT_GET(DT_CHOSEN(obl_gnss));

static obl_timebase_t tb;
static uint32_t pulses;       /* reported since the start of the test */
static uint32_t wrong;        /* of them with a wrong second */
static uint32_t refused;      /* by the time base */
static uint32_t fixes;
static uint32_t whole_fixes;
static uint32_t states;       /* bit per state seen since the last clear */
static uint64_t state_us;     /* time of the last change */
static uint64_t last_pulse_us;
static struct oblfw_event last_fix;

static uint64_t now_us(void)
{
	return oblfw_hwtime_now_us(clock_dev);
}

static struct oblfw_gnss_feed_stats stats(void)
{
	struct oblfw_gnss_feed_stats s;

	oblfw_gnss_feed_stats_get(&s);
	return s;
}

/* UTC of the simulated receiver now, in microseconds. */
static uint64_t truth_us(void)
{
	return oblfw_gnss_sim_utc_us(gnss_dev, oblfw_hwtime_sim_true_us());
}

static void engine(const struct oblfw_event *ev)
{
	static uint64_t last;

	zassert_true(ev->local_us >= last);
	last = ev->local_us;
	switch (ev->type) {
	case OBLFW_EV_PPS:
		pulses++;
		last_pulse_us = ev->local_us;
		/* The pulse is taken at once, so the truth is a few microseconds into its second. */
		wrong += truth_us() / USEC_PER_SEC != ev->pps.unix_s;
		refused += obl_timebase_on_pps(&tb, ev->local_us, ev->pps.unix_s) != OBL_BASE_OK;
		break;
	case OBLFW_EV_GNSS_FIX:
		fixes++;
		last_fix = *ev;
		if (ev->fix.whole_second) {
			whole_fixes++;
			(void)obl_timebase_on_gnss_time(&tb, ev->local_us, ev->fix.fix_ms / MSEC_PER_SEC);
		}
		break;
	case OBLFW_EV_TIME_STATE:
		states |= BIT(ev->time.state);
		state_us = ev->local_us;
		break;
	default:
		break;
	}
}

static void run_ms(uint32_t ms)
{
	const k_timepoint_t end = sys_timepoint_calc(K_MSEC(ms));
	struct oblfw_event ev;

	while (oblfw_bus_get(&ev, sys_timepoint_timeout(end)) == 0) {
		engine(&ev);
	}
}

/* Until `ms` after the start of a true second (a multiple of 1 s since the start), at least one second on. */
static void run_to_ms_of_second(uint32_t ms)
{
	const uint64_t now = oblfw_hwtime_sim_true_us();
	const uint64_t at = (now / USEC_PER_SEC + 1u) * USEC_PER_SEC + ms * USEC_PER_MSEC;

	run_ms((uint32_t)((at - now) / USEC_PER_MSEC));
}

static bool run_until_state(enum oblfw_time_state state, uint32_t limit_s)
{
	for (uint32_t i = 0; i < limit_s * 10u && stats().state != state; i++) {
		run_ms(100);
	}
	return stats().state == state;
}

static void start(const struct oblfw_gnss_sim_settings *settings)
{
	struct oblfw_event ev;

	oblfw_gnss_sim_restart(gnss_dev, settings);
	oblfw_gnss_feed_restart();
	while (oblfw_bus_get(&ev, K_NO_WAIT) == 0) {
	}
	zassert_equal(obl_timebase_init(&tb, NULL), OBL_BASE_OK);
	pulses = wrong = refused = fixes = whole_fixes = states = 0;
}

static void start_paired(void)
{
	start(&oblfw_gnss_sim_default);
	zassert_true(run_until_state(OBLFW_TIME_PPS, 6));
	run_ms(3000); /* enough pulses to measure the rate of the clock */
	run_to_ms_of_second(500);
	states = 0;
}

static bool hb_allowed(void)
{
	bool allowed = false;

	zassert_equal(obl_timebase_can_tx(&tb, now_us(), OBL_TIMEBASE_TX_HB, OBL_TIMEBASE_MODE_NORMAL, &allowed),
		      OBL_BASE_OK);
	return allowed;
}

static int64_t clock_error_us(void)
{
	const uint64_t truth = truth_us();
	uint64_t second;
	uint32_t sub;

	zassert_equal(obl_timebase_now_utc(&tb, now_us(), &second, &sub), OBL_BASE_OK);
	return (int64_t)(second * USEC_PER_SEC + sub - truth);
}

static void before(void *fixture)
{
	ARG_UNUSED(fixture);
	oblfw_hwtime_sim_rate_error_set(clock_dev, CRYSTAL_PPB);
}

/* ---------------------------------------------------------------- the whole path */

ZTEST(gnss_feed, test_time_base_is_right_after_four_pulses)
{
	uint32_t unc = UINT32_MAX;

	start(&oblfw_gnss_sim_default);
	for (int i = 0; i < 20 && pulses < 4u; i++) {
		run_to_ms_of_second(1);
	}
	zassert_equal(pulses, 4u);
	zassert_equal(wrong + refused, 0u);

	for (int i = 0; i < 2; i++) {
		run_ms(499); /* 0.5 s and 0.999 s after the pulse */
		zassert_within(clock_error_us(), 0, 5, "error %lld us", (long long)clock_error_us());
		zassert_equal(obl_timebase_uncertainty_us(&tb, now_us(), &unc), OBL_BASE_OK);
		zassert_true(unc <= 5u, "uncertainty %u us", unc);
		zassert_true(hb_allowed());
	}
}

ZTEST(gnss_feed, test_fix_fields)
{
	start_paired();
	zassert_equal(last_fix.fix.lat_e7, 560000000);
	zassert_equal(last_fix.fix.lon_e7, 30000000);
	zassert_equal(last_fix.fix.pos_acc_mm, 0u);
	zassert_equal(last_fix.fix.satellites, 12u);
	zassert_true(last_fix.fix.whole_second);
	zassert_equal(last_fix.fix.fix_ms, truth_us() / USEC_PER_SEC * MSEC_PER_SEC);
}

/* ---------------------------------------------------------------- a: delay of the message */

ZTEST(gnss_feed, test_delay_of_the_message)
{
	static const struct {
		uint32_t delay_us;
		uint32_t fraction_ms;
		bool pairs;
	} cases[] = {{50000, 0, true}, {890000, 0, true}, {950000, 0, false}, {250000, 400, false}};

	ARRAY_FOR_EACH(cases, i) {
		struct oblfw_gnss_sim_settings set = oblfw_gnss_sim_default;

		set.delay_us = cases[i].delay_us;
		set.fraction_ms = cases[i].fraction_ms;
		start(&set);
		run_ms(12000);
		zassert_equal(pulses > 0u, cases[i].pairs, "case %zu: %u pulses", i, pulses);
		zassert_equal(wrong, 0u, "case %zu", i);
	}
}

/* ---------------------------------------------------------------- b: trust in UTC */

ZTEST(gnss_feed, test_utc_known_or_not)
{
	struct oblfw_gnss_sim_settings set = oblfw_gnss_sim_default;

	start(&set);
	run_ms(6000);
	zassert_true(pulses >= 2u);

	if (WAIT_S == 0) {
		return;
	}
	set.utc_valid = 0;
	start(&set);
	run_ms((WAIT_S + 60) * MSEC_PER_SEC);
	zassert_equal(pulses, 0u);
	zassert_equal(whole_fixes, 0u);
	zassert_equal(stats().state, OBLFW_TIME_WAIT_UTC);
	oblfw_gnss_sim_utc_valid_set(gnss_dev, 1);
	run_ms(3000);
	zassert_true(pulses > 0u);
}

ZTEST(gnss_feed, test_wait_for_utc)
{
	struct oblfw_gnss_sim_settings set = oblfw_gnss_sim_default;

	set.utc_valid = -ENOTSUP;
	start(&set);
	if (WAIT_S == 0) {
		run_ms(6000);
		zassert_true(pulses >= 2u);
		return;
	}
	run_ms((WAIT_S - 50) * MSEC_PER_SEC);
	zassert_equal(pulses + whole_fixes, 0u);
	/* A lost fix starts the wait again. */
	oblfw_gnss_sim_fix_set(gnss_dev, false);
	run_ms(2000);
	oblfw_gnss_sim_fix_set(gnss_dev, true);
	run_ms((WAIT_S - 10) * MSEC_PER_SEC);
	zassert_equal(pulses + whole_fixes, 0u);
	run_ms(15 * MSEC_PER_SEC);
	zassert_true(pulses > 0u);
	zassert_equal(wrong, 0u);
}

/* ---------------------------------------------------------------- c: a wrong second */

ZTEST(gnss_feed, test_message_one_second_off)
{
	uint32_t had;

	start_paired();
	had = pulses;
	oblfw_gnss_sim_second_offset(gnss_dev, 1, false);
	run_to_ms_of_second(500); /* pulse, then the wrong message */
	zassert_equal(pulses, had + 1u);
	zassert_equal(stats().disagreements, 1u);
	zassert_false(last_fix.fix.whole_second);
	run_to_ms_of_second(500); /* first right pair */
	run_to_ms_of_second(500); /* second */
	zassert_equal(pulses, had + 1u);
	run_to_ms_of_second(500);
	zassert_equal(pulses, had + 2u);
	zassert_equal(wrong, 0u);
}

/* ---------------------------------------------------------------- d: false edges */

ZTEST(gnss_feed, test_single_false_edge)
{
	uint32_t had;

	start_paired();
	had = pulses;
	oblfw_gnss_sim_extra_edges(gnss_dev, 400000, 1);
	run_ms(3000);
	zassert_equal(stats().glitches, 1u);
	zassert_equal(pulses, had + 3u);
	zassert_equal(wrong, 0u);
	zassert_equal(states, 0u, "states 0x%x", states);
}

ZTEST(gnss_feed, test_two_false_edges_in_a_row)
{
	uint32_t had;

	start_paired();
	had = pulses;
	/* Two pulses do not come; a false edge comes after each. */
	oblfw_gnss_sim_pulses_drop(gnss_dev, 2);
	oblfw_gnss_sim_extra_edges(gnss_dev, 400000, 2);
	run_ms(2000);
	zassert_equal(stats().glitches, 2u);
	zassert_equal(pulses, had);
	run_ms(8000);
	zassert_equal(stats().state, OBLFW_TIME_PPS);
	zassert_equal(wrong + refused, 0u);
}

ZTEST(gnss_feed, test_gap_of_up_to_ten_seconds)
{
	uint32_t had;

	start_paired();
	had = pulses;
	oblfw_gnss_sim_pulses_drop(gnss_dev, 9);
	run_ms(9000);
	zassert_equal(pulses, had);
	run_ms(1000); /* ten seconds after the last pulse: the count goes on */
	zassert_equal(pulses, had + 1u);
	zassert_equal(wrong, 0u);

	had = pulses;
	oblfw_gnss_sim_pulses_drop(gnss_dev, 10);
	run_ms(11000); /* eleven seconds: pair again */
	zassert_equal(pulses, had);
	run_ms(3000);
	zassert_true(pulses > had);
	zassert_equal(wrong, 0u);
}

/* False edges at the end of each pulse, about 100 ms after its start. */
ZTEST(gnss_feed, test_edges_at_the_end_of_the_pulse)
{
	struct oblfw_gnss_sim_settings set = oblfw_gnss_sim_default;

	set.tail_edges = 4;
	start(&set);
	run_ms(12000);
	zassert_true(pulses >= 6u);
	zassert_equal(wrong + refused, 0u);
	zassert_equal(stats().glitches, 0u);
	zassert_true(stats().edges > 4u * stats().accepted);
	zassert_within(clock_error_us(), 0, 5);
}

/* The first edge seen is the end of a pulse: its second must never be reported. */
ZTEST(gnss_feed, test_start_inside_a_pulse)
{
	struct oblfw_gnss_sim_settings set = oblfw_gnss_sim_default;
	struct oblfw_event ev;

	set.tail_edges = 1;
	start(&set);
	run_to_ms_of_second(50);
	run_to_ms_of_second(50);
	oblfw_gnss_feed_restart();
	while (oblfw_bus_get(&ev, K_NO_WAIT) == 0) {
	}
	run_ms(12000);
	zassert_true(pulses >= 5u);
	zassert_equal(wrong + refused, 0u);
	zassert_within(clock_error_us(), 0, 5);
}

/* ---------------------------------------------------------------- e: loss of the pulse */

ZTEST(gnss_feed, test_loss_of_the_pulse)
{
	uint32_t had;

	start_paired();
	had = pulses;
	zassert_true(hb_allowed());
	oblfw_gnss_sim_pulses_drop(gnss_dev, UINT32_MAX);
	run_ms(500 + 90);
	zassert_equal(states, 0u);
	run_ms(20);
	zassert_equal(states, BIT(OBLFW_TIME_PPS_LATE));
	zassert_within(state_us - last_pulse_us, 1100000, 50);
	run_ms(1000);
	zassert_equal(states, BIT(OBLFW_TIME_PPS_LATE) | BIT(OBLFW_TIME_PPS_LOST));
	zassert_within(state_us - last_pulse_us, 2100000, 50);
	zassert_equal(stats().losses, 1u);
	run_ms(890);
	zassert_equal(pulses, had);
	zassert_false(hb_allowed(), "still allowed %llu us after the last pulse",
		      (unsigned long long)(now_us() - last_pulse_us));
}

ZTEST(gnss_feed, test_loss_before_the_pairing)
{
	struct oblfw_gnss_sim_settings set = oblfw_gnss_sim_default;

	set.fraction_ms = 400; /* never pairs */
	start(&set);
	run_ms(6000);
	zassert_equal(stats().state, OBLFW_TIME_PAIRING);
	oblfw_gnss_sim_pulses_drop(gnss_dev, UINT32_MAX);
	run_ms(4000);
	zassert_equal(stats().state, OBLFW_TIME_PPS_LOST);

	/* A pulse that never came at all. */
	start(&oblfw_gnss_sim_default);
	oblfw_gnss_sim_pulses_drop(gnss_dev, UINT32_MAX);
	run_ms(6000);
	zassert_equal(stats().state, OBLFW_TIME_PPS_LOST);
	zassert_equal(pulses, 0u);
}

/* ---------------------------------------------------------------- f: no fix, no message */

ZTEST(gnss_feed, test_no_fix_while_the_pulse_goes_on)
{
	uint32_t had;
	uint32_t had_fixes;

	start_paired();
	oblfw_gnss_sim_fix_set(gnss_dev, false);
	run_to_ms_of_second(500); /* one more pulse, then the first message without a fix */
	had = pulses;
	had_fixes = fixes;
	run_ms(5000);
	zassert_equal(pulses, had);
	zassert_equal(fixes, had_fixes);
	zassert_equal(stats().state, OBLFW_TIME_NONE);
	oblfw_gnss_sim_fix_set(gnss_dev, true);
	run_ms(2000); /* two agreeing pairs */
	zassert_equal(pulses, had);
	run_ms(1000);
	zassert_equal(pulses, had + 1u);
	zassert_equal(wrong, 0u);
}

/* The serial line breaks and the pulse goes on: the second is not checked any more. */
ZTEST(gnss_feed, test_no_messages_while_the_pulse_goes_on)
{
	uint32_t had;

	start_paired();
	oblfw_gnss_sim_delay_set(gnss_dev, 3600u * USEC_PER_SEC);
	run_ms(4000);
	had = pulses;
	run_ms(5000);
	zassert_equal(pulses, had);
	zassert_equal(stats().state, OBLFW_TIME_NONE);
}

/* ---------------------------------------------------------------- g: obl-core checks the second again */

ZTEST(gnss_feed, test_core_refuses_a_wrong_second)
{
	start_paired();
	run_to_ms_of_second(500);
	zassert_equal(obl_timebase_on_pps(&tb, now_us(), truth_us() / USEC_PER_SEC + 2u), OBL_BASE_ERR_RANGE);
}

/* ---------------------------------------------------------------- h: values that cannot be right */

ZTEST(gnss_feed, test_old_date)
{
	struct oblfw_gnss_sim_settings set = oblfw_gnss_sim_default;

	set.start_s = 1796083200u - 60u;
	start(&set);
	run_ms(30000);
	zassert_equal(pulses + whole_fixes, 0u);
	zassert_true(fixes > 0u);
	zassert_equal(last_fix.fix.fix_ms, 0u);
	run_ms(40000);
	zassert_true(pulses > 0u);
	zassert_equal(wrong, 0u);
}

ZTEST(gnss_feed, test_values_out_of_range)
{
	const struct gnss_data good = {
		.nav_data = {.latitude = 1, .longitude = 1},
		.info = {.fix_status = GNSS_FIX_STATUS_GNSS_FIX},
		.utc = {.month = 1, .month_day = 15, .century_year = 27, .hour = 8, .millisecond = 500},
	};
	struct gnss_data bad[8];

	start(&oblfw_gnss_sim_default);
	zassert_ok(oblfw_gnss_sleep(gnss_dev));
	ARRAY_FOR_EACH(bad, i) {
		bad[i] = good;
	}
	bad[0].nav_data.latitude = INT64_C(90000000001);
	bad[1].nav_data.longitude = INT64_C(-180000000001);
	bad[2].nav_data.bearing = 360001;
	bad[3].utc.month = 0;
	bad[4].utc.month = 13;
	bad[5].utc.month_day = 32;
	bad[6].utc.hour = 24;
	bad[7].utc.millisecond = 61000;
	ARRAY_FOR_EACH(bad, i) {
		gnss_publish_data(gnss_dev, &bad[i]);
	}
	run_ms(10);
	zassert_equal(fixes, 0u);
	zassert_equal(stats().refused, ARRAY_SIZE(bad));
	gnss_publish_data(gnss_dev, &good);
	run_ms(10);
	zassert_equal(fixes, 1u);
	zassert_equal(stats().state, OBLFW_TIME_PAIRING);
}

/* ---------------------------------------------------------------- j: trust over a gap */

/* Trust by waiting, the receiver cannot say whether it knows UTC. */
static void start_trusted(void)
{
	struct oblfw_gnss_sim_settings set = oblfw_gnss_sim_default;

	set.utc_valid = -ENOTSUP;
	start(&set);
	run_ms((WAIT_S + 10) * MSEC_PER_SEC);
	zassert_equal(stats().state, OBLFW_TIME_PPS);
	run_to_ms_of_second(500);
}

static void sleep_s(uint32_t s)
{
	zassert_ok(oblfw_gnss_sleep(gnss_dev));
	run_ms(s * MSEC_PER_SEC);
	zassert_ok(oblfw_gnss_wake(gnss_dev));
	pulses = 0;
	states = 0;
}

ZTEST(gnss_feed, test_trust_is_kept_over_a_sleep)
{
	start_trusted();
	sleep_s(300);
	run_ms(2000);
	zassert_equal(pulses, 0u);
	run_ms(2000);
	zassert_true(pulses >= 1u);
	zassert_equal(wrong, 0u);
	zassert_false(states & BIT(OBLFW_TIME_WAIT_UTC));
}

ZTEST(gnss_feed, test_trust_ends)
{
	if (WAIT_S == 0) {
		ztest_test_skip();
	}
	/* The second after the gap is not the one the clock expects. */
	start_trusted();
	oblfw_gnss_sim_second_offset(gnss_dev, 1, true);
	sleep_s(300);
	run_ms((WAIT_S - 10) * MSEC_PER_SEC);
	zassert_equal(pulses, 0u);
	zassert_equal(stats().state, OBLFW_TIME_WAIT_UTC);
	run_ms(20 * MSEC_PER_SEC);
	zassert_true(pulses > 0u);

	/* The gap was too long. */
	start_trusted();
	sleep_s(CONFIG_OBLFW_GNSS_TRUST_HOLD_S + 60);
	run_ms(10 * MSEC_PER_SEC);
	zassert_equal(pulses, 0u);
	zassert_equal(stats().state, OBLFW_TIME_WAIT_UTC);
}

ZTEST_SUITE(gnss_feed, NULL, NULL, before, NULL, NULL);
