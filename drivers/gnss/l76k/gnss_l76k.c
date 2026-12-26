/* SPDX-License-Identifier: Apache-2.0 */
/*
 * Quectel L76K receiver. It keeps no setting without its supply and does not
 * answer commands, so a thread sets it up at every start, looks at what comes
 * afterwards, and starts over when the messages stop.
 */
#define DT_DRV_COMPAT obl_gnss_l76k

#include <errno.h>
#include <string.h>
#include <gnss_nmea0183.h>
#include <gnss_nmea0183_match.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/uart.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/modem/backend/uart.h>
#include <zephyr/modem/chat.h>
#include <oblfw/gnss.h>
#include <oblfw/gnss_l76k.h>

LOG_MODULE_REGISTER(oblfw_gnss_l76k, CONFIG_GNSS_LOG_LEVEL);

#define BAUD_START   9600u /* after a start of the receiver */
#define BAUD_FAST    115200u
#define LISTEN_MS    2200 /* two messages at the slowest rate */
#define SILENCE_MS   5000
#define PAUSE_MS     3000 /* between two searches */
#define SETTLE_MS    1200 /* until a new rate shows */
#define COUNT_MS     2000 /* time over which the rate is checked */
#define POLL_MS      20
#define TRIES        3
#define SYSTEMS_ALL  (GNSS_SYSTEM_GPS | GNSS_SYSTEM_BEIDOU | GNSS_SYSTEM_GLONASS)
#define PRIORITY     K_PRIO_PREEMPT(10)
#define COMMAND_MAX  64

struct l76k_config {
	const struct device *uart;
	struct gpio_dt_spec wakeup;
	k_thread_stack_t *stack;
};

struct l76k_data {
	struct gnss_nmea0183_match_data match; /* first: the helpers of Zephyr get this pointer */
	struct modem_backend_uart backend;
	struct modem_pipe *pipe;
	struct modem_chat chat;
	uint8_t backend_rx[512]; /* used in two halves; one holds 22 ms at full speed */
	uint8_t backend_tx[COMMAND_MAX + 2];
	uint8_t chat_rx[128];
	uint8_t delimiter[2];
	uint8_t *argv[24];

	struct k_mutex send_lock;
	uint8_t command[COMMAND_MAX];

	struct k_thread thread;
	struct k_sem changed; /* a setting changed, or the receiver was woken */
	atomic_t interval_ms;
	atomic_t systems;
	atomic_t asleep;
	atomic_t sentences;
	struct oblfw_gnss_l76k_status status; /* without the count of sentences */
};

/* ------------------------------------------------------------------ serial */

static void rmc_received(struct modem_chat *chat, char **argv, uint16_t argc, void *user_data)
{
	struct l76k_data *data = user_data;

	if (!gnss_nmea0183_validate_message(argv, argc)) {
		return;
	}
	atomic_inc(&data->sentences);
	gnss_nmea0183_match_rmc_callback(chat, argv, argc, &data->match);
}

static void gga_received(struct modem_chat *chat, char **argv, uint16_t argc, void *user_data)
{
	struct l76k_data *data = user_data;

	gnss_nmea0183_match_gga_callback(chat, argv, argc, &data->match);
}

MODEM_CHAT_MATCHES_DEFINE(messages, MODEM_CHAT_MATCH_WILDCARD("$??GGA,", ",*", gga_received),
			  MODEM_CHAT_MATCH_WILDCARD("$??RMC,", ",*", rmc_received));

int oblfw_gnss_l76k_send(const struct device *dev, const char *command)
{
	struct l76k_data *data = dev->data;
	struct modem_chat_script_chat step = {.request = data->command};
	const struct modem_chat_script script = {
		.name = "command",
		.script_chats = &step,
		.script_chats_size = 1,
		.timeout = 1,
	};
	int ret;

	k_mutex_lock(&data->send_lock, K_FOREVER);
	ret = gnss_nmea0183_snprintk((char *)data->command, sizeof(data->command), "%s", command);
	if (ret > 0) {
		step.request_size = (uint16_t)ret;
		ret = modem_chat_run_script(&data->chat, &script);
	} else {
		ret = -EMSGSIZE;
	}
	k_mutex_unlock(&data->send_lock);
	return ret;
}

static int baud_set(const struct device *dev, uint32_t baud)
{
	const struct l76k_config *cfg = dev->config;
	struct l76k_data *data = dev->data;
	struct uart_config uart;
	int ret = uart_config_get(cfg->uart, &uart);

	if (ret == 0 && uart.baudrate != baud) {
		uart.baudrate = baud;
		ret = uart_configure(cfg->uart, &uart);
	}
	if (ret == 0) {
		data->status.baud = baud;
	}
	return ret;
}

/* Messages that come in the time, or as many as wanted. */
static uint32_t listen(struct l76k_data *data, uint32_t time_ms, uint32_t wanted)
{
	const atomic_val_t before = atomic_get(&data->sentences);
	const int64_t end = k_uptime_get() + time_ms;
	uint32_t count;

	do {
		k_msleep(POLL_MS);
		count = (uint32_t)(atomic_get(&data->sentences) - before);
	} while (count < wanted && k_uptime_get() < end && atomic_get(&data->asleep) == 0);
	return count;
}

/* ------------------------------------------------------------------ set-up */

static bool speed_find(const struct device *dev)
{
	struct l76k_data *data = dev->data;
	const uint32_t first = data->status.baud;
	const uint32_t second = first == BAUD_FAST ? BAUD_START : BAUD_FAST;

	if (baud_set(dev, first) == 0 && listen(data, LISTEN_MS, 1u) > 0u) {
		return true;
	}
	return baud_set(dev, second) == 0 && listen(data, LISTEN_MS, 1u) > 0u;
}

static bool speed_raise(const struct device *dev)
{
	struct l76k_data *data = dev->data;

	if (data->status.baud == BAUD_FAST) {
		return true;
	}
	if (oblfw_gnss_l76k_send(dev, "PCAS01,5") != 0) {
		return false;
	}
	k_msleep(100); /* the command has to leave at the old speed */
	return baud_set(dev, BAUD_FAST) == 0 && listen(data, LISTEN_MS, 1u) > 0u;
}

static bool rate_shows(struct l76k_data *data, uint32_t interval_ms)
{
	const uint32_t expected = COUNT_MS / interval_ms;
	uint32_t count;

	(void)listen(data, SETTLE_MS, UINT32_MAX);
	count = listen(data, COUNT_MS, UINT32_MAX);
	return count + 1u >= expected && count <= expected + 1u;
}

/* Messages, systems and rate. Only the rate can be seen in what comes back. */
static bool settings_send(const struct device *dev)
{
	struct l76k_data *data = dev->data;
	const uint32_t interval_ms = (uint32_t)atomic_get(&data->interval_ms);
	const gnss_systems_t systems = (gnss_systems_t)atomic_get(&data->systems);
	/* The order of the maker's document, which is not that of Zephyr's driver for the related Air530Z. */
	const unsigned int mask = ((systems & GNSS_SYSTEM_GPS) != 0u ? BIT(0) : 0u) |
				  ((systems & GNSS_SYSTEM_BEIDOU) != 0u ? BIT(1) : 0u) |
				  ((systems & GNSS_SYSTEM_GLONASS) != 0u ? BIT(2) : 0u);
	char command[24];

	/* Only GGA and RMC: position, time, speed and quality. */
	if (oblfw_gnss_l76k_send(dev, "PCAS03,1,0,0,0,1,0,0,0,0,0,,,0,0") != 0) {
		return false;
	}
	(void)snprintk(command, sizeof(command), "PCAS04,%u", mask);
	if (oblfw_gnss_l76k_send(dev, command) != 0) {
		return false;
	}
	(void)snprintk(command, sizeof(command), "PCAS02,%u", interval_ms);
	return oblfw_gnss_l76k_send(dev, command) == 0 && rate_shows(data, interval_ms);
}

/* true: the receiver runs with the wanted settings. */
static bool set_up(const struct device *dev)
{
	struct l76k_data *data = dev->data;

	for (int i = 0; i < TRIES && atomic_get(&data->asleep) == 0; i++) {
		if (speed_find(dev) && speed_raise(dev) && settings_send(dev)) {
			data->status.setups++;
			return true;
		}
	}
	if (atomic_get(&data->asleep) == 0) {
		data->status.failures++;
	}
	return false;
}

static void l76k_thread(void *p1, void *p2, void *p3)
{
	const struct device *dev = p1;
	struct l76k_data *data = dev->data;
	bool warned = false;

	ARG_UNUSED(p2);
	ARG_UNUSED(p3);
	while (true) {
		atomic_val_t seen;

		if (atomic_get(&data->asleep) != 0) {
			data->status.ready = false;
			(void)k_sem_take(&data->changed, K_FOREVER);
			continue;
		}
		k_sem_reset(&data->changed); /* the settings are read after this */
		data->status.ready = set_up(dev);
		if (atomic_get(&data->asleep) != 0) {
			continue;
		}
		if (!data->status.ready) {
			if (!warned) {
				LOG_WRN("receiver silent or without the wanted rate");
				warned = true;
			}
			(void)k_sem_take(&data->changed, K_MSEC(PAUSE_MS));
			continue;
		}
		warned = false;
		LOG_INF("receiver ready at %u baud", data->status.baud);
		do {
			seen = atomic_get(&data->sentences);
		} while (k_sem_take(&data->changed, K_MSEC(SILENCE_MS)) != 0 &&
			 atomic_get(&data->sentences) != seen);
	}
}

/* -------------------------------------------------------------- interface */

static int l76k_set_fix_rate(const struct device *dev, uint32_t interval_ms)
{
	struct l76k_data *data = dev->data;

	if (interval_ms != 1000u && interval_ms != 500u && interval_ms != 200u) {
		return -EINVAL;
	}
	if (atomic_set(&data->interval_ms, (atomic_val_t)interval_ms) != (atomic_val_t)interval_ms) {
		k_sem_give(&data->changed);
	}
	return 0;
}

static int l76k_get_fix_rate(const struct device *dev, uint32_t *interval_ms)
{
	struct l76k_data *data = dev->data;

	*interval_ms = (uint32_t)atomic_get(&data->interval_ms);
	return 0;
}

static int l76k_set_enabled_systems(const struct device *dev, gnss_systems_t systems)
{
	struct l76k_data *data = dev->data;

	if (systems == 0u || (systems & ~SYSTEMS_ALL) != 0u) {
		return -EINVAL;
	}
	if (atomic_set(&data->systems, (atomic_val_t)systems) != (atomic_val_t)systems) {
		k_sem_give(&data->changed);
	}
	return 0;
}

static int l76k_get_enabled_systems(const struct device *dev, gnss_systems_t *systems)
{
	struct l76k_data *data = dev->data;

	*systems = (gnss_systems_t)atomic_get(&data->systems);
	return 0;
}

static int l76k_get_supported_systems(const struct device *dev, gnss_systems_t *systems)
{
	ARG_UNUSED(dev);
	*systems = SYSTEMS_ALL;
	return 0;
}

static int l76k_sleep(const struct device *dev)
{
	const struct l76k_config *cfg = dev->config;
	struct l76k_data *data = dev->data;

	if (cfg->wakeup.port == NULL) {
		return -ENOTSUP;
	}
	atomic_set(&data->asleep, 1);
	k_sem_give(&data->changed);
	return gpio_pin_set_dt(&cfg->wakeup, 0);
}

static int l76k_wake(const struct device *dev)
{
	const struct l76k_config *cfg = dev->config;
	struct l76k_data *data = dev->data;
	int ret;

	if (cfg->wakeup.port == NULL) {
		return 0; /* it never sleeps */
	}
	ret = gpio_pin_set_dt(&cfg->wakeup, 1);
	if (ret == 0 && atomic_set(&data->asleep, 0) != 0) {
		k_sem_give(&data->changed);
	}
	return ret;
}

void oblfw_gnss_l76k_status_get(const struct device *dev, struct oblfw_gnss_l76k_status *out)
{
	struct l76k_data *data = dev->data;

	*out = data->status;
	out->sentences = (uint32_t)atomic_get(&data->sentences);
}

/* ------------------------------------------------------------------ start */

static int l76k_init(const struct device *dev)
{
	const struct l76k_config *cfg = dev->config;
	struct l76k_data *data = dev->data;
	const struct gnss_nmea0183_match_config match_config = {.gnss = dev};
	const struct modem_backend_uart_config backend_config = {
		.uart = cfg->uart,
		.receive_buf = data->backend_rx,
		.receive_buf_size = sizeof(data->backend_rx),
		.transmit_buf = data->backend_tx,
		.transmit_buf_size = sizeof(data->backend_tx),
	};
	const struct modem_chat_config chat_config = {
		.user_data = data,
		.receive_buf = data->chat_rx,
		.receive_buf_size = sizeof(data->chat_rx),
		.delimiter = data->delimiter,
		.delimiter_size = sizeof(data->delimiter),
		.argv = data->argv,
		.argv_size = ARRAY_SIZE(data->argv),
		.unsol_matches = messages,
		.unsol_matches_size = ARRAY_SIZE(messages),
	};
	int ret;

	if (!device_is_ready(cfg->uart)) {
		return -ENODEV;
	}
	if (cfg->wakeup.port != NULL) {
		if (!gpio_is_ready_dt(&cfg->wakeup)) {
			return -ENODEV;
		}
		ret = gpio_pin_configure_dt(&cfg->wakeup, GPIO_OUTPUT_ACTIVE);
		if (ret != 0) {
			return ret;
		}
	}
	ret = gnss_nmea0183_match_init(&data->match, &match_config);
	if (ret != 0) {
		return ret;
	}
	data->pipe = modem_backend_uart_init(&data->backend, &backend_config);
	if (data->pipe == NULL) {
		return -ENODEV;
	}
	ret = modem_chat_init(&data->chat, &chat_config);
	if (ret != 0) {
		return ret;
	}
	ret = modem_pipe_open(data->pipe, K_SECONDS(1));
	if (ret != 0) {
		return ret;
	}
	ret = modem_chat_attach(&data->chat, data->pipe);
	if (ret != 0) {
		return ret;
	}
	(void)k_mutex_init(&data->send_lock);
	(void)k_sem_init(&data->changed, 0, 1);
	(void)k_thread_create(&data->thread, cfg->stack, CONFIG_OBLFW_GNSS_L76K_STACK_SIZE, l76k_thread,
			      (void *)dev, NULL, NULL, PRIORITY, 0, K_NO_WAIT);
	(void)k_thread_name_set(&data->thread, "gnss_l76k");
	return 0;
}

/* The document names no command for the time pulse and none that says whether UTC is known. */
static DEVICE_API(oblfw_gnss, l76k_api) = {
	.gnss = {
		.set_fix_rate = l76k_set_fix_rate,
		.get_fix_rate = l76k_get_fix_rate,
		.set_enabled_systems = l76k_set_enabled_systems,
		.get_enabled_systems = l76k_get_enabled_systems,
		.get_supported_systems = l76k_get_supported_systems,
	},
	.sleep = l76k_sleep,
	.wake = l76k_wake,
};

#define L76K_DEFINE(inst)                                                                                     \
	static K_THREAD_STACK_DEFINE(stack_##inst, CONFIG_OBLFW_GNSS_L76K_STACK_SIZE);                       \
	static struct l76k_data data_##inst = {                                                              \
		.delimiter = {'\r', '\n'},                                                                    \
		.interval_ms = ATOMIC_INIT(1000),                                                             \
		.systems = ATOMIC_INIT(GNSS_SYSTEM_GPS | GNSS_SYSTEM_BEIDOU), /* as the maker sets it */      \
		.status.baud = DT_PROP_OR(DT_INST_BUS(inst), current_speed, BAUD_START),                      \
	};                                                                                                    \
	static const struct l76k_config config_##inst = {                                                    \
		.uart = DEVICE_DT_GET(DT_INST_BUS(inst)),                                                     \
		.wakeup = GPIO_DT_SPEC_INST_GET_OR(inst, wakeup_gpios, {0}),                                  \
		.stack = stack_##inst,                                                                        \
	};                                                                                                    \
	DEVICE_DT_INST_DEFINE(inst, l76k_init, NULL, &data_##inst, &config_##inst, POST_KERNEL,               \
			      CONFIG_GNSS_INIT_PRIORITY, &l76k_api);

DT_INST_FOREACH_STATUS_OKAY(L76K_DEFINE)
