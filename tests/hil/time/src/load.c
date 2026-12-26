/* SPDX-License-Identifier: Apache-2.0 */
/* Command load: work that could disturb the clock. */
#include <string.h>
#include <zephyr/bluetooth/bluetooth.h>
#include <zephyr/bluetooth/services/nus.h>
#include <zephyr/kernel.h>
#include <zephyr/shell/shell.h>
#include <zephyr/storage/flash_map.h>
#include <zephyr/sys/printk.h>

#define SECTOR 4096u

static atomic_t ble_on;
static atomic_t flash_on;
static atomic_t log_on;
static K_SEM_DEFINE(flash_start, 0, 1);

static const struct bt_data ad[] = {
	BT_DATA_BYTES(BT_DATA_FLAGS, (BT_LE_AD_GENERAL | BT_LE_AD_NO_BREDR)),
	BT_DATA(BT_DATA_NAME_COMPLETE, CONFIG_BT_DEVICE_NAME, sizeof(CONFIG_BT_DEVICE_NAME) - 1),
};

/* Notifications to every phone that has switched them on, and lines on the console. */
static void talk_thread(void *p1, void *p2, void *p3)
{
	static const uint8_t payload[20] = {0};

	ARG_UNUSED(p1);
	ARG_UNUSED(p2);
	ARG_UNUSED(p3);
	for (uint32_t n = 0u;; n++) {
		if (atomic_get(&ble_on) != 0) {
			(void)bt_nus_send(NULL, payload, sizeof(payload));
		}
		if (atomic_get(&log_on) != 0) {
			printk("load %08u ................................................\n", n);
		}
		k_msleep(atomic_get(&ble_on) != 0 || atomic_get(&log_on) != 0 ? 10 : 500);
	}
}

K_THREAD_DEFINE(talk_tid, 2048, talk_thread, NULL, NULL, NULL, 8, 0, 0);

/* Goes round the whole area, so that no sector wears out. */
static int sector_write(uint8_t area_id, uint32_t round)
{
	static uint8_t block[256];
	const struct flash_area *area;
	off_t at;
	int ret = flash_area_open(area_id, &area);

	if (ret != 0) {
		return ret;
	}
	at = (off_t)(round % (area->fa_size / SECTOR)) * SECTOR;
	memset(block, 0xa5, sizeof(block));
	ret = flash_area_erase(area, at, SECTOR);
	for (off_t i = 0; ret == 0 && i < (off_t)SECTOR; i += sizeof(block)) {
		ret = flash_area_write(area, at + i, block, sizeof(block));
	}
	flash_area_close(area);
	return ret;
}

static void flash_thread(void *p1, void *p2, void *p3)
{
	ARG_UNUSED(p1);
	ARG_UNUSED(p2);
	ARG_UNUSED(p3);
	for (uint32_t round = 0u;; round++) {
		int ret;

		if (atomic_get(&flash_on) == 0) {
			(void)k_sem_take(&flash_start, K_FOREVER);
			continue;
		}
		ret = sector_write(PARTITION_ID(record_partition), round);
		if (ret == 0 && round % 16u == 0u) {
			ret = sector_write(PARTITION_ID(storage_partition), round / 16u); /* inside the chip on the nRF52840 */
		}
		if (ret != 0) {
			printk("load flash: %d\n", ret);
			atomic_clear(&flash_on);
		}
		k_msleep(100);
	}
}

K_THREAD_DEFINE(flash_tid, 2048, flash_thread, NULL, NULL, NULL, 9, 0, 0);

static bool wants_on(char **argv)
{
	return strcmp(argv[1], "on") == 0;
}

static int cmd_ble(const struct shell *sh, size_t argc, char **argv)
{
	static bool enabled;
	int ret = 0;

	ARG_UNUSED(argc);
	if (!enabled) {
		ret = bt_enable(NULL);
		enabled = ret == 0;
	}
	if (ret == 0) {
		ret = wants_on(argv) ? bt_le_adv_start(BT_LE_ADV_CONN_FAST_1, ad, ARRAY_SIZE(ad), NULL, 0)
				     : bt_le_adv_stop();
	}
	atomic_set(&ble_on, ret == 0 && wants_on(argv) ? 1 : 0);
	shell_print(sh, "%d", ret);
	return ret;
}

static int cmd_flash(const struct shell *sh, size_t argc, char **argv)
{
	ARG_UNUSED(sh);
	ARG_UNUSED(argc);
	atomic_set(&flash_on, wants_on(argv) ? 1 : 0);
	k_sem_give(&flash_start);
	return 0;
}

static int cmd_log(const struct shell *sh, size_t argc, char **argv)
{
	ARG_UNUSED(sh);
	ARG_UNUSED(argc);
	atomic_set(&log_on, wants_on(argv) ? 1 : 0);
	return 0;
}

SHELL_STATIC_SUBCMD_SET_CREATE(sub_load, SHELL_CMD_ARG(ble, NULL, "on|off: advertise, and notify a phone", cmd_ble, 2, 0),
			       SHELL_CMD_ARG(flash, NULL, "on|off: ERASES the record and the settings of the board",
					     cmd_flash, 2, 0),
			       SHELL_CMD_ARG(log, NULL, "on|off: 100 lines a second", cmd_log, 2, 0),
			       SHELL_SUBCMD_SET_END);
SHELL_CMD_REGISTER(load, &sub_load, "Work beside the clock", NULL);
