/* SPDX-License-Identifier: Apache-2.0 */
#include <zephyr/ztest.h>
#include <oblfw/tick64.h>

#define WRAP UINT64_C(0x100000000)
#define HALF UINT64_C(0x80000000)

ZTEST_SUITE(tick64, NULL, NULL, NULL, NULL, NULL);

ZTEST(tick64, test_newer_and_older)
{
	zassert_equal(oblfw_tick64_extend(0u, 0u), 0u);
	zassert_equal(oblfw_tick64_extend(1000u, 1500u), 1500u);
	zassert_equal(oblfw_tick64_extend(1000u, 900u), 900u);
	zassert_equal(oblfw_tick64_extend(5u * WRAP + 1000u, 900u), 5u * WRAP + 900u);
}

ZTEST(tick64, test_wrap_between_reference_and_value)
{
	/* The counter wrapped after the reference. */
	zassert_equal(oblfw_tick64_extend(3u * WRAP - 10u, 20u), 3u * WRAP + 20u);
	/* The value is from before the wrap, the reference from after it. */
	zassert_equal(oblfw_tick64_extend(3u * WRAP + 20u, UINT32_MAX - 9u), 3u * WRAP - 10u);
}

ZTEST(tick64, test_limits)
{
	const uint64_t ref = 7u * WRAP + 123u;

	zassert_equal(oblfw_tick64_extend(ref, (uint32_t)(ref + HALF - 1u)), ref + HALF - 1u);
	zassert_equal(oblfw_tick64_extend(ref, (uint32_t)(ref - HALF)), ref - HALF);
	/* Exactly half a range away counts as older. */
	zassert_equal(oblfw_tick64_extend(ref, (uint32_t)(ref + HALF)), ref - HALF);
}

/* Two days at 80 MHz, a new reference every 10 s. */
ZTEST(tick64, test_runs_for_days)
{
	uint64_t ref = 0u;

	for (uint64_t ticks = 0u; ticks < UINT64_C(80000000) * 172800u; ticks += UINT64_C(800000001)) {
		ref = oblfw_tick64_extend(ref, (uint32_t)ticks);
		zassert_equal(ref, ticks);
	}
}
