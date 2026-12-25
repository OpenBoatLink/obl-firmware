/* SPDX-License-Identifier: Apache-2.0 */
#ifndef USB_TOUCH_H_
#define USB_TOUCH_H_

/*
 * Restarts into the USB mode of the factory bootloader when a computer has
 * opened the USB port at 1200 baud. Call it a few times a second. It goes away
 * with the factory bootloader.
 */
void usb_touch_poll(void);

#endif /* USB_TOUCH_H_ */
