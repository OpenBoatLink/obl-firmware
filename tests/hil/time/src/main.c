/* SPDX-License-Identifier: Apache-2.0 */
/* Bench program: the commands are in the other files, this thread takes the events. */
#include <zephyr/kernel.h>
#include "feed.h"
#include "usb_touch.h"

int main(void)
{
	while (true) {
		if (IS_ENABLED(CONFIG_OBLFW_GNSS_FEED)) {
			feed_poll();
		} else {
			k_msleep(200);
		}
		if (IS_ENABLED(CONFIG_OBLFW_USB_TOUCH)) {
			usb_touch_poll();
		}
	}
	return 0;
}
