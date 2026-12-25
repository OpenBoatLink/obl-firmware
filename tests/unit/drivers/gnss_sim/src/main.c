/* SPDX-License-Identifier: Apache-2.0 */
/* Replay of a track by the simulated receiver, from memory or from a file of the computer. */
#include <string.h>
#include <zephyr/drivers/gnss.h>
#include <zephyr/ztest.h>
#include <oblfw/gnss_sim.h>

#define HEADER    "t_s,lat,lon,sog_mps,cog_deg\n"
#define ROWS      600u
#define FROM_FILE IS_ENABLED(CONFIG_OBLFW_GNSS_SIM_TRACK_FILE)

static const char synthetic[] = {
#include <track.inc>
};
static const struct device *const dev = DEVICE_DT_GET(DT_CHOSEN(obl_gnss));

static struct gnss_data got[ROWS + 5u];
static uint32_t messages;

static void received(const struct device *gnss_dev, const struct gnss_data *data)
{
	ARG_UNUSED(gnss_dev);
	if (messages < ARRAY_SIZE(got)) {
		got[messages] = *data;
	}
	messages++;
}

GNSS_DATA_CALLBACK_DEFINE(DEVICE_DT_GET(DT_CHOSEN(obl_gnss)), received);

static void replay(const char *csv, size_t len, uint32_t seconds)
{
	oblfw_gnss_sim_restart(dev, &oblfw_gnss_sim_default);
	zassert_ok(oblfw_gnss_sim_track_set(dev, csv, len, NULL));
	messages = 0;
	k_sleep(K_SECONDS(seconds + 2u));
}

/* The committed track: first row, the numbers of a row in the middle, the last row, then no fix. */
ZTEST(gnss_sim, test_synthetic_track)
{
	if (FROM_FILE) {
		/* The program has just started with the file. */
		k_sleep(K_SECONDS(ROWS + 4u));
	} else {
		replay(synthetic, sizeof(synthetic), ROWS + 3u);
	}
	zassert_true(messages > ROWS);
	for (uint32_t i = 0; i < ROWS; i++) {
		zassert_equal(got[i].info.fix_status, GNSS_FIX_STATUS_GNSS_FIX, "row %u", i);
		zassert_equal(got[i].utc.millisecond, (i % 60u) * 1000u);
		zassert_true(got[i].nav_data.speed >= 1900u && got[i].nav_data.speed <= 3200u);
		if (i > 0u) {
			/* Steps of at most 3.2 m: 30 micro degrees of latitude. */
			zassert_within(got[i].nav_data.latitude, got[i - 1u].nav_data.latitude, 30000);
		}
	}
	zassert_equal(got[0].nav_data.latitude, INT64_C(56000000000));
	zassert_equal(got[0].nav_data.longitude, INT64_C(3000000000));
	zassert_equal(got[1].nav_data.latitude, INT64_C(56000021000));
	zassert_equal(got[1].nav_data.longitude, INT64_C(3000035100));
	zassert_equal(got[1].nav_data.speed, 3200u);
	zassert_equal(got[1].nav_data.bearing, 43000u);
	zassert_equal(got[ROWS].info.fix_status, GNSS_FIX_STATUS_NO_FIX);
}

/* These replace the track, so they are not in the build that starts with a file. */
#if !defined(CONFIG_OBLFW_GNSS_SIM_TRACK_FILE)

/* The time of the first row does not matter; a second without a row has no fix; signs and few digits. */
ZTEST(gnss_sim, test_missing_rows_and_other_start)
{
	static const char csv[] = HEADER "1000.25,-33.5,-0.25,1.2345,359.9\r\n1001.25,-33.5,-0.25,2,0\n"
					 "1003.3,-33.5,-0.25,0,360\n";

	replay(csv, strlen(csv), 5);
	zassert_equal(got[0].nav_data.latitude, INT64_C(-33500000000));
	zassert_equal(got[0].nav_data.longitude, INT64_C(-250000000));
	zassert_equal(got[0].nav_data.speed, 1234u);
	zassert_equal(got[0].nav_data.bearing, 359900u);
	zassert_equal(got[1].nav_data.speed, 2000u);
	zassert_equal(got[2].info.fix_status, GNSS_FIX_STATUS_NO_FIX);
	zassert_equal(got[3].info.fix_status, GNSS_FIX_STATUS_GNSS_FIX);
	zassert_equal(got[3].nav_data.bearing, 0u);
	zassert_equal(got[4].info.fix_status, GNSS_FIX_STATUS_NO_FIX);
}

ZTEST(gnss_sim, test_bad_rows_are_refused)
{
	static const struct {
		const char *csv;
		uint32_t line;
	} bad[] = {
		{"", 0},
		{"t_s,lat,lon\n0,1,1\n", 1},
		{HEADER, 1},
		{HEADER "0,56,3,1,1\n1,90.1,3,1,1\n", 3},
		{HEADER "0,56,-180.1,1,1\n", 2},
		{HEADER "0,56,3,-1,1\n", 2},
		{HEADER "0,56,3,101,1\n", 2},
		{HEADER "0,56,3,1,360.1\n", 2},
		{HEADER "0,56,3,1\n", 2},
		{HEADER "0,56,3,1,1,1\n", 2},
		{HEADER "0,56,,1,1\n", 2},
		{HEADER "0,5e1,3,1,1\n", 2},
		{HEADER "0,nan,3,1,1\n", 2},
		{HEADER "0,56,3,1,1\n0,56,3,1,1\n", 3},
		{HEADER "99999999999999999999,56,3,1,1\n", 2},
		{HEADER "0,56.000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000"
			"000000000000000000000000000000000000000000,3,1,1\n",
		 2},
	};

	ARRAY_FOR_EACH(bad, i) {
		uint32_t line = UINT32_MAX;

		zassert_equal(oblfw_gnss_sim_track_set(dev, bad[i].csv, strlen(bad[i].csv), &line), -EINVAL,
			      "text %zu", i);
		zassert_equal(line, bad[i].line, "text %zu: line %u", i, line);
	}
}

#endif

ZTEST_SUITE(gnss_sim, NULL, NULL, NULL, NULL, NULL);
