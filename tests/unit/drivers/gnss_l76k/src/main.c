/* SPDX-License-Identifier: Apache-2.0 */
#include <zephyr/drivers/gnss.h>
#include <zephyr/ztest.h>
#include <oblfw/gnss.h>
#include <oblfw/gnss_l76k.h>
#include "receiver.h"

static const struct device *const dev = DEVICE_DT_GET(DT_CHOSEN(obl_gnss));
static uint32_t positions;
static struct gnss_data last;

static void received(const struct device *gnss_dev, const struct gnss_data *data)
{
	ARG_UNUSED(gnss_dev);
	positions++;
	last = *data;
}

GNSS_DATA_CALLBACK_DEFINE(DEVICE_DT_GET(DT_CHOSEN(obl_gnss)), received);

static struct oblfw_gnss_l76k_status status(void)
{
	struct oblfw_gnss_l76k_status s;

	oblfw_gnss_l76k_status_get(dev, &s);
	return s;
}

static bool ready_within(int seconds)
{
	for (int i = 0; i < seconds * 10 && !status().ready; i++) {
		k_msleep(100);
	}
	return status().ready;
}

static uint32_t count_in(uint32_t seconds)
{
	positions = 0u;
	k_sleep(K_SECONDS(seconds));
	return positions;
}

/* Every test starts with a receiver whose supply has just come back. */
static void before(void *fixture)
{
	ARG_UNUSED(fixture);
	zassert_ok(oblfw_gnss_sleep(dev));
	k_msleep(100);
	receiver_power_on();
	zassert_ok(oblfw_gnss_set_rate(dev, 1));
	zassert_ok(oblfw_gnss_set_systems(dev, GNSS_SYSTEM_GPS | GNSS_SYSTEM_BEIDOU));
	zassert_ok(oblfw_gnss_wake(dev));
	k_msleep(100);
}

ZTEST_SUITE(gnss_l76k, NULL, NULL, before, NULL, NULL);

ZTEST(gnss_l76k, test_set_up)
{
	zassert_true(ready_within(20));
	zassert_equal(status().baud, 115200u);
	zassert_true(receiver.only_gga_rmc);
	zassert_equal(receiver.systems, 3u);
	zassert_within(count_in(5), 5, 1);
	zassert_equal(last.info.fix_status, GNSS_FIX_STATUS_GNSS_FIX);
	zassert_equal(last.info.satellites_cnt, 9);
	zassert_within(last.nav_data.latitude, INT64_C(166666666), 10);
	zassert_equal(last.utc.month_day, 15);
}

/* The device restarts, the receiver does not. */
ZTEST(gnss_l76k, test_receiver_already_fast)
{
	receiver.baud = 115200u;
	receiver.interval_ms = 200u;
	zassert_true(ready_within(20));
	zassert_equal(receiver.interval_ms, 1000u);
	zassert_within(count_in(5), 5, 1);
}

ZTEST(gnss_l76k, test_rates_and_systems)
{
	static const uint32_t rates[] = {5, 2, 1};

	zassert_true(ready_within(20));
	ARRAY_FOR_EACH(rates, i) {
		zassert_ok(oblfw_gnss_set_rate(dev, rates[i]));
		k_msleep(100);
		k_sleep(K_SECONDS(8));
		zassert_true(status().ready);
		zassert_within(count_in(4), 4u * rates[i], 1);
	}
	zassert_equal(oblfw_gnss_set_rate(dev, 10), -EINVAL);
	zassert_equal(oblfw_gnss_set_rate(dev, 4), -EINVAL);

	zassert_ok(oblfw_gnss_set_systems(dev, GNSS_SYSTEM_GPS | GNSS_SYSTEM_GLONASS));
	k_sleep(K_SECONDS(8));
	zassert_equal(receiver.systems, 5u); /* bit 0 GPS, bit 1 BeiDou, bit 2 GLONASS */
	zassert_equal(oblfw_gnss_set_systems(dev, GNSS_SYSTEM_GALILEO), -EINVAL);
	zassert_equal(oblfw_gnss_set_systems(dev, 0), -EINVAL);
}

/* The receiver loses its supply for a moment and is back at its own speed. */
ZTEST(gnss_l76k, test_receiver_restarts)
{
	zassert_ok(oblfw_gnss_set_rate(dev, 5));
	zassert_true(ready_within(20));
	receiver_power_on();
	k_sleep(K_SECONDS(25));
	zassert_true(status().ready);
	zassert_equal(receiver.baud, 115200u);
	zassert_equal(receiver.interval_ms, 200u);
	zassert_within(count_in(4), 20, 1);

	/* The same through a command. */
	zassert_ok(oblfw_gnss_l76k_send(dev, "PCAS10,2"));
	k_sleep(K_SECONDS(25));
	zassert_equal(receiver.interval_ms, 200u);
	zassert_within(count_in(4), 20, 1);
}

ZTEST(gnss_l76k, test_sleep)
{
	zassert_true(ready_within(20));
	zassert_ok(oblfw_gnss_sleep(dev));
	k_msleep(100);
	zassert_equal(count_in(10), 0u);
	zassert_false(status().ready);
	zassert_ok(oblfw_gnss_wake(dev));
	k_msleep(100);
	zassert_true(ready_within(20));
	zassert_within(count_in(5), 5, 1);
}

/* A receiver that ignores the rate is reported, and its positions still come. */
ZTEST(gnss_l76k, test_receiver_ignores_commands)
{
	const uint32_t failures = status().failures;

	receiver.deaf = true;
	receiver.baud = 115200u;
	zassert_ok(oblfw_gnss_set_rate(dev, 5));
	k_sleep(K_SECONDS(40));
	zassert_false(status().ready);
	zassert_true(status().failures > failures);
	zassert_true(count_in(20) > 5u);
	receiver.deaf = false;
	k_msleep(100);
	zassert_true(ready_within(40));
}

ZTEST(gnss_l76k, test_wrong_checksum_gives_no_position)
{
	receiver.broken = true;
	zassert_equal(count_in(20), 0u);
	zassert_false(status().ready);
	receiver.broken = false;
	zassert_true(ready_within(40));
}

ZTEST(gnss_l76k, test_what_the_receiver_cannot_do)
{
	char text[80];

	zassert_equal(oblfw_gnss_set_pulse(dev, GNSS_PPS_MODE_ENABLED, 100000u), -ENOTSUP);
	zassert_equal(oblfw_gnss_utc_valid(dev), -ENOTSUP);
	memset(text, 'A', sizeof(text));
	text[sizeof(text) - 1u] = '\0';
	zassert_equal(oblfw_gnss_l76k_send(dev, text), -EMSGSIZE);
}
