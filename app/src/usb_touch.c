/* SPDX-License-Identifier: Apache-2.0 */
#include <zephyr/device.h>
#include <zephyr/devicetree.h>
#include <zephyr/drivers/retained_mem.h>
#include <zephyr/drivers/uart.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/reboot.h>
#include "usb_touch.h"

#define BOARD_NODE DT_NODELABEL(obl_board)
#define TOUCH_BAUD 1200u

void usb_touch_poll(void)
{
	const struct device *const port = DEVICE_DT_GET(DT_ALIAS(obl_usb));
	const struct device *const reg = DEVICE_DT_GET(DT_PHANDLE(BOARD_NODE, usb_touch_register));
	const uint8_t value = DT_PROP(BOARD_NODE, usb_touch_value);
	uint32_t baud = 0u;

	if (uart_line_ctrl_get(port, UART_LINE_CTRL_BAUD_RATE, &baud) != 0 || baud != TOUCH_BAUD) {
		return;
	}
	if (!device_is_ready(reg) || retained_mem_write(reg, 0, &value, sizeof(value)) != 0) {
		return;
	}
	k_msleep(50); /* lets the computer finish closing the port */
	sys_reboot(SYS_REBOOT_COLD);
}
