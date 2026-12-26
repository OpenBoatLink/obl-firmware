/* SPDX-License-Identifier: Apache-2.0 */
/*
 * The random numbers of the Bluetooth host, for a build without its crypto part.
 * For this bench program only: a product needs the crypto part.
 */
#include <zephyr/bluetooth/crypto.h>
#include <zephyr/random/random.h>

int bt_rand(void *buf, size_t len)
{
	sys_rand_get(buf, len);
	return 0;
}
