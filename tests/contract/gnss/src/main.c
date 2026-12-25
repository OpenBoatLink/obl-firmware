/* SPDX-License-Identifier: Apache-2.0 */
/* What every receiver driver has to do, once it has a fix. Only gnss.h is used. */
#include <zephyr/drivers/gnss.h>
#include <zephyr/ztest.h>
#include <oblfw/gnss.h>

static const struct device *const dev = DEVICE_DT_GET(DT_CHOSEN(obl_gnss));

static uint32_t messages;
static struct gnss_data last;

static void received(const struct device *gnss_dev, const struct gnss_data *data)
{
	ARG_UNUSED(gnss_dev);
	messages++;
	last = *data;
}

GNSS_DATA_CALLBACK_DEFINE(DEVICE_DT_GET(DT_CHOSEN(obl_gnss)), received);

static uint32_t count_in(uint32_t seconds)
{
	messages = 0;
	k_sleep(K_SECONDS(seconds));
	return messages;
}

static void before(void *fixture)
{
	ARG_UNUSED(fixture);
	zassert_true(device_is_ready(dev));
	zassert_ok(oblfw_gnss_wake(dev));
	zassert_ok(oblfw_gnss_set_rate(dev, 1));
	k_sleep(K_SECONDS(3));
}

ZTEST(gnss, test_position_and_time)
{
	uint16_t ms;

	zassert_within(count_in(5), 5, 1);
	zassert_equal(last.info.fix_status, GNSS_FIX_STATUS_GNSS_FIX);
	zassert_true(last.info.satellites_cnt >= 4u);
	zassert_true(last.nav_data.latitude != 0 && last.nav_data.longitude != 0);
	zassert_within(last.nav_data.latitude, 0, INT64_C(90000000000));
	zassert_within(last.nav_data.longitude, 0, INT64_C(180000000000));
	zassert_true(last.utc.month >= 1u && last.utc.month <= 12u && last.utc.month_day >= 1u);
	zassert_equal(last.utc.millisecond % 1000u, 0u);

	ms = last.utc.millisecond;
	(void)count_in(1);
	zassert_equal(last.utc.millisecond, (ms + 1000u) % 60000u);
}

ZTEST(gnss, test_rate)
{
	static const uint32_t rates[] = {1, 2, 5};

	ARRAY_FOR_EACH(rates, i) {
		uint32_t interval_ms = 0;

		zassert_ok(oblfw_gnss_set_rate(dev, rates[i]));
		k_sleep(K_SECONDS(2));
		zassert_within(count_in(4), 4u * rates[i], 1);
		zassert_ok(gnss_get_fix_rate(dev, &interval_ms));
		zassert_equal(interval_ms, 1000u / rates[i]);
	}
	zassert_equal(oblfw_gnss_set_rate(dev, 0), -EINVAL);
	zassert_equal(oblfw_gnss_set_rate(dev, 3), -EINVAL);
	zassert_equal(oblfw_gnss_set_rate(dev, 1001), -EINVAL);
}

ZTEST(gnss, test_sleep_and_wake)
{
	zassert_ok(oblfw_gnss_sleep(dev));
	k_sleep(K_SECONDS(2));
	zassert_equal(count_in(5), 0u);
	zassert_ok(oblfw_gnss_wake(dev));
	k_sleep(K_SECONDS(3));
	zassert_within(count_in(5), 5, 1);
}

ZTEST(gnss, test_systems)
{
	gnss_systems_t supported = 0;

	zassert_ok(gnss_get_supported_systems(dev, &supported));
	zassert_true((supported & GNSS_SYSTEM_GPS) != 0u);
	zassert_ok(oblfw_gnss_set_systems(dev, GNSS_SYSTEM_GPS));
	zassert_ok(oblfw_gnss_set_systems(dev, supported));
	zassert_equal(oblfw_gnss_set_systems(dev, 0), -EINVAL);
	zassert_equal(oblfw_gnss_set_systems(dev, ~supported), -EINVAL);
}

ZTEST(gnss, test_pulse_and_utc_answers)
{
	const int pulse = oblfw_gnss_set_pulse(dev, GNSS_PPS_MODE_ENABLED_WHILE_LOCKED, 100000);
	const int utc = oblfw_gnss_utc_valid(dev);

	zassert_true(pulse == 0 || pulse == -ENOTSUP);
	zassert_true(utc == 0 || utc == 1 || utc == -ENOTSUP);
}

ZTEST_SUITE(gnss, NULL, NULL, before, NULL, NULL);
