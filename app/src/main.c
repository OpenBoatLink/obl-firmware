/* SPDX-License-Identifier: Apache-2.0 */
/*
 * The first image of Phase 2: it says which board and which versions it is,
 * checks what it can at start, blinks and keeps the watchdog fed. The first
 * printed line is fixed; CI reads it.
 */
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/hwinfo.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>
#include <oblfw/caps.h>
#include "start_check.h"
#include "time_report.h"
#include "usb_touch.h"

#define BLINK_MS     500
#define REPEAT_BLINKS 10 /* a USB console opened late still gets every line within 5 s */

/*
 * The USB console takes 64 characters and drops the rest until its work item
 * has run (1 ms), so the printing pauses after each short piece.
 */
static void let_console_send(void)
{
	k_msleep(3);
}

static void print_bits(const char *title, uint32_t bits, const char *(*name)(uint32_t bit))
{
	printk("%s:", title);
	for (uint32_t i = 0u; name(i) != NULL; i++) {
		if ((bits & (1u << i)) != 0u) {
			printk(" %s", name(i));
			let_console_send();
		}
	}
	printk("\n");
	let_console_send();
}

static const char *reset_name(uint32_t bit)
{
	static const char *const names[] = {
		"pin", "software", "brownout", "power-on", "watchdog", "debug", "security",
		"low-power-wake", "cpu-lockup", "parity", "pll", "clock", "hardware", "user", "temperature",
		"bootloader", "flash",
	};

	return bit < ARRAY_SIZE(names) ? names[bit] : NULL;
}

static void print_identity(const struct oblfw_caps *caps)
{
	const uint32_t core = caps->core_version;

	printk("oblfw %s obl-core %u.%u.%u spec %s\n", caps->fw_version,
	       (unsigned int)((core >> 16) & 0xffu), (unsigned int)((core >> 8) & 0xffu),
	       (unsigned int)(core & 0xffu), caps->spec_version);
	let_console_send();
	printk("board: %s\n", caps->board);
	let_console_send();
	print_bits("abilities", caps->abilities, oblfw_caps_ability_name);
	print_bits("roles", caps->roles, oblfw_caps_role_name);
}

int main(void)
{
	static const struct gpio_dt_spec led = GPIO_DT_SPEC_GET_OR(DT_ALIAS(led0), gpios, {0});
	const struct oblfw_caps *const caps = oblfw_caps_get();
	const char *failed = NULL;
	uint32_t reset_cause = 0u;
	const bool reset_known = hwinfo_get_reset_cause(&reset_cause) == 0;

	if (reset_known) {
		(void)hwinfo_clear_reset_cause(); /* else the next start shows this cause too */
	}
	if (IS_ENABLED(CONFIG_OBLFW_START_CHECK)) {
		failed = start_check_run();
	}
	if (led.port != NULL &&
	    (!gpio_is_ready_dt(&led) || gpio_pin_configure_dt(&led, GPIO_OUTPUT_ACTIVE) != 0) &&
	    failed == NULL) {
		failed = "led";
	}

	for (uint32_t n = 0u;; n++) {
		if (n % REPEAT_BLINKS == 0u) {
			print_identity(caps);
			if (reset_known && reset_cause != 0u) {
				print_bits("reset", reset_cause, reset_name);
			} else {
				printk("reset: unknown\n"); /* the ESP32-S3 after a reset over USB */
				let_console_send();
			}
			if (IS_ENABLED(CONFIG_OBLFW_START_CHECK)) {
				printk("start check: %s%s\n", failed == NULL ? "passed" : "failed at ",
				       failed == NULL ? "" : failed);
				let_console_send();
			}
			if (IS_ENABLED(CONFIG_OBLFW_GNSS_FEED)) {
				time_report_print();
			}
		}
		k_msleep(BLINK_MS);
		if (led.port != NULL) {
			(void)gpio_pin_toggle_dt(&led);
		}
		if (IS_ENABLED(CONFIG_OBLFW_START_CHECK)) {
			start_check_feed();
		}
		if (IS_ENABLED(CONFIG_OBLFW_GNSS_FEED)) {
			time_report_poll();
		}
		if (IS_ENABLED(CONFIG_OBLFW_USB_TOUCH)) {
			usb_touch_poll();
		}
	}
	return 0;
}
