/* SPDX-License-Identifier: Apache-2.0 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/gpio/gpio_emul.h>
#include <zephyr/drivers/serial/uart_emul.h>
#include <zephyr/drivers/uart.h>
#include <zephyr/kernel.h>
#include "receiver.h"

static const struct device *const port = DEVICE_DT_GET(DT_NODELABEL(port));
static const struct gpio_dt_spec wakeup = GPIO_DT_SPEC_GET(DT_NODELABEL(gnss), wakeup_gpios);

struct receiver receiver;

void receiver_power_on(void)
{
	receiver = (struct receiver){.baud = 9600u, .interval_ms = 1000u, .systems = 3u};
}

static uint8_t checksum(const char *text, size_t size)
{
	uint8_t sum = 0u;

	for (size_t i = 0; i < size; i++) {
		sum ^= (uint8_t)text[i];
	}
	return sum;
}

static bool speeds_agree(void)
{
	struct uart_config cfg;

	return uart_config_get(port, &cfg) == 0 && cfg.baudrate == receiver.baud;
}

static void sentence_send(const char *body)
{
	char line[128];
	const uint8_t sum = checksum(body, strlen(body)) ^ (receiver.broken ? 1u : 0u);
	const int size = snprintf(line, sizeof(line), "$%s*%02X\r\n", body, sum);

	if (!speeds_agree()) {
		for (int i = 0; i < size; i++) {
			line[i] = (char)(line[i] * 7 + 0x80); /* what a wrong speed makes of it */
		}
	}
	(void)uart_emul_put_rx_data(port, (const uint8_t *)line, (size_t)size);
}

static void command_take(const char *line, size_t size)
{
	char body[80];

	if (size < 5u || line[0] != '$' || line[size - 3u] != '*' || size - 4u >= sizeof(body) ||
	    strtoul(&line[size - 2u], NULL, 16) != checksum(line + 1, size - 4u)) {
		return;
	}
	memcpy(body, line + 1, size - 4u);
	body[size - 4u] = '\0';
	receiver.commands++;
	if (strcmp(body, "PCAS01,5") == 0) {
		receiver.baud = 115200u;
	} else if (strncmp(body, "PCAS02,", 7) == 0) {
		receiver.interval_ms = strtoul(body + 7, NULL, 10);
	} else if (strncmp(body, "PCAS03,", 7) == 0) {
		receiver.only_gga_rmc = strcmp(body + 7, "1,0,0,0,1,0,0,0,0,0,,,0,0") == 0;
	} else if (strncmp(body, "PCAS04,", 7) == 0) {
		receiver.systems = strtoul(body + 7, NULL, 10);
	} else if (strcmp(body, "PCAS10,2") == 0) {
		receiver_power_on();
	}
}

static void commands_read(void)
{
	static char line[128];
	static size_t size;
	uint8_t byte;

	while (uart_emul_get_tx_data(port, &byte, 1) == 1u) {
		if (byte == '\n' && size > 0u && line[size - 1u] == '\r') {
			if (speeds_agree() && !receiver.deaf && gpio_emul_output_get_dt(&wakeup) == 1) {
				command_take(line, size - 1u);
			}
			size = 0u;
		} else if (size < sizeof(line)) {
			line[size++] = (char)byte;
		} else {
			size = 0u;
		}
	}
}

static void receiver_thread(void *p1, void *p2, void *p3)
{
	int64_t next = 0;

	ARG_UNUSED(p1);
	ARG_UNUSED(p2);
	ARG_UNUSED(p3);
	receiver_power_on();
	while (true) {
		const int64_t now = k_uptime_get();

		commands_read();
		if (now >= next) {
			char body[100];
			const unsigned int s = (unsigned int)(now / 1000);
			const unsigned int cs = (unsigned int)(now % 1000 / 10);

			next = now + receiver.interval_ms;
			if (!receiver.mute && gpio_emul_output_get_dt(&wakeup) == 1) {
				(void)snprintf(body, sizeof(body),
					       "GNGGA,12%02u%02u.%02u,0010.0000,N,00020.0000,E,1,09,0.9,5.0,M,0.0,M,,",
					       s / 60u % 60u, s % 60u, cs);
				sentence_send(body);
				if (!receiver.only_gga_rmc) {
					sentence_send("GPGSV,1,1,01,02,45,180,40");
				}
				(void)snprintf(body, sizeof(body),
					       "GNRMC,12%02u%02u.%02u,A,0010.0000,N,00020.0000,E,2.00,90.0,150127,,,A",
					       s / 60u % 60u, s % 60u, cs);
				sentence_send(body);
			}
		}
		k_msleep(10);
	}
}

K_THREAD_DEFINE(receiver_tid, 4096, receiver_thread, NULL, NULL, NULL, 5, 0, 0);
