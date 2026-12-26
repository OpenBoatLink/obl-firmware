/* SPDX-License-Identifier: Apache-2.0 */
/*
 * Clock of an ESP32-S3.
 *
 * Edge:   pin -> capture unit stores its count (80 MHz). The interrupt only
 *         reads the stored value, so its delay does not matter.
 * Action: a general purpose timer (40 MHz) gives an interrupt a little early;
 *         the handler waits for the exact time and writes the register.
 *
 * The send timer interrupts at level 3 and the second one at level 2, so the
 * second action cannot delay the send instant. A kernel lock blocks both. The
 * two handlers lie in RAM, because the flash cannot be read while it is written.
 * They call no kernel function: a third interrupt at level 1, raised by
 * software, makes the callbacks.
 */
#define DT_DRV_COMPAT obl_hwtime_esp32s3

#include <errno.h>
#include <stdlib.h>
#include <esp_attr.h>
#include <esp_cpu.h>
#include <esp_memory_utils.h>
#include <esp_rom_gpio.h>
#include <hal/mcpwm_ll.h>
#include <hal/timer_ll.h>
#include <soc/gpio_sig_map.h>
#include <soc/gpio_struct.h>
#include <soc/interrupts.h>
#include <soc/system_reg.h>
#include <zephyr/drivers/clock_control.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/interrupt_controller/intc_esp32.h>
#include <zephyr/kernel.h>
#include <oblfw/hwtime.h>
#include <oblfw/hwtime_esp32s3.h>
#include <oblfw/tick64.h>

#define TICKS_PER_US   80u /* the capture timer counts the 80 MHz bus clock */
#define TIMER_DIVIDER  2u  /* the smallest one that the timers can do */
#define TIMER_PER_US   (TICKS_PER_US / TIMER_DIVIDER)
#define CYCLES_PER_US  (CONFIG_SYS_CLOCK_HW_CYCLES_PER_SEC / USEC_PER_SEC)
#define CYCLES_PER_TICK (CYCLES_PER_US / TIMER_PER_US)
BUILD_ASSERT(CYCLES_PER_TICK * TIMER_PER_US == CYCLES_PER_US, "the processor must run at 80, 160 or 240 MHz");
BUILD_ASSERT(!IS_ENABLED(CONFIG_PM), "power management changes the clock that is counted");

#define CHANNEL_NOW   2 /* capture channel that the software triggers */
#define OFFSET_ROUNDS 5
#define OFFSET_LIMIT  2 /* steps of the capture timer; a larger change is counted */
#define CHECK_MS      1000
#define CHECK_CLEAR_US 1000u /* no check while an action is this near */

struct capture {
	oblfw_hwtime_cb_t cb;
	void *user;
	bool ready;
};

/* The interrupt handlers in RAM use only this. */
struct compare {
	timg_dev_t *timg;
	uint32_t index;
	uint64_t target;          /* count of the timer at which the action is due */
	volatile uint32_t *write; /* register that the action writes, NULL for none */
	uint32_t value;
	void (*run)(void *user);
	void *run_user;
	volatile bool armed;
	volatile bool fired; /* the callback is still to come */

	oblfw_hwtime_cb_t cb;
	void *user;
	uint64_t at_us;
	struct oblfw_hwtime_esp32s3_offset offset;
};

struct timer_config {
	timg_dev_t *timg;
	uint32_t index;
	const struct device *clock;
	clock_control_subsys_t clock_subsys;
	int source;
};

struct s3_config {
	mcpwm_dev_t *mcpwm;
	const struct device *clock;
	clock_control_subsys_t clock_subsys;
	int source;
	uint32_t signals[OBLFW_HWTIME_CAPTURE_COUNT];
	struct timer_config timers[OBLFW_HWTIME_COMPARE_COUNT];
	struct gpio_dt_spec pins[OBLFW_HWTIME_CAPTURE_COUNT];
};

struct s3_data {
	uint64_t ref; /* the last known 64-bit count of the capture timer */
	struct capture capture[OBLFW_HWTIME_CAPTURE_COUNT];
	struct compare compare[OBLFW_HWTIME_COMPARE_COUNT];
	struct k_timer check;
	const struct device *dev;
};

/* ------------------------------------------------------------------ clock */

/* With interrupts locked. */
static uint32_t capture_count(mcpwm_dev_t *mcpwm)
{
	const uint32_t event = MCPWM_LL_EVENT_CAPTURE(CHANNEL_NOW);

	/* The value is stored some cycles after the request; the event says when. */
	mcpwm_ll_intr_clear_status(mcpwm, event);
	mcpwm_ll_trigger_soft_capture(mcpwm, CHANNEL_NOW);
	for (int i = 0; i < 100 && (mcpwm->int_raw.val & event) == 0u; i++) {
	}
	return mcpwm_ll_capture_get_value(mcpwm, CHANNEL_NOW);
}

/* With interrupts locked. */
static uint64_t now_ticks(const struct device *dev)
{
	const struct s3_config *cfg = dev->config;
	struct s3_data *data = dev->data;

	data->ref = oblfw_tick64_extend(data->ref, capture_count(cfg->mcpwm));
	return data->ref;
}

static uint64_t s3_now_us(const struct device *dev)
{
	const unsigned int key = irq_lock();
	const uint64_t now = now_ticks(dev);

	irq_unlock(key);
	return now / TICKS_PER_US;
}

/* Direct register access: a function of the chip library could end up in flash. */
static ALWAYS_INLINE uint64_t timer_count(timg_dev_t *timg, uint32_t index)
{
	timg->hw_timer[index].update.tn_update = 1;
	while (timg->hw_timer[index].update.tn_update != 0u) {
	}
	return ((uint64_t)timg->hw_timer[index].hi.tn_hi << 32) | timg->hw_timer[index].lo.tn_lo;
}

/* Clock less timer, measured with the timer read between two reads of the clock. With interrupts locked. */
static void offset_measure(const struct device *dev, struct compare *cmp)
{
	struct oblfw_hwtime_esp32s3_offset *known = &cmp->offset;
	uint32_t spread = UINT32_MAX;
	int64_t offset = 0;

	for (int i = 0; i < OFFSET_ROUNDS; i++) {
		const uint64_t before = now_ticks(dev);
		const uint64_t count = timer_count(cmp->timg, cmp->index);
		const uint32_t took = (uint32_t)(now_ticks(dev) - before);

		if (took < spread) {
			spread = took;
			offset = (int64_t)(before + took / 2u) - (int64_t)(count * TIMER_DIVIDER);
		}
	}
	if (known->checks > 0u && llabs(offset - known->offset) > OFFSET_LIMIT) {
		known->changes++;
		known->offset = offset;
	} else if (known->checks == 0u) {
		known->offset = offset;
	}
	known->spread = spread;
	known->checks++;
}

static void check_expired(struct k_timer *timer)
{
	struct s3_data *data = CONTAINER_OF(timer, struct s3_data, check);
	unsigned int key = irq_lock();
	/* This also moves the reference of the 64-bit count, long before half of its 54 s. */
	const uint64_t now_us = now_ticks(data->dev) / TICKS_PER_US;
	bool near = false;

	for (size_t i = 0; i < ARRAY_SIZE(data->compare); i++) {
		near = near || (data->compare[i].armed && data->compare[i].at_us < now_us + CHECK_CLEAR_US);
	}
	irq_unlock(key);
	for (size_t i = 0; i < ARRAY_SIZE(data->compare) && !near; i++) {
		key = irq_lock();
		offset_measure(data->dev, &data->compare[i]);
		irq_unlock(key);
	}
}

int oblfw_hwtime_esp32s3_offset_get(const struct device *dev, uint8_t ch, struct oblfw_hwtime_esp32s3_offset *out)
{
	const struct s3_data *data = dev->data;
	unsigned int key;

	if (ch >= OBLFW_HWTIME_COMPARE_COUNT) {
		return -EINVAL;
	}
	key = irq_lock();
	*out = data->compare[ch].offset;
	irq_unlock(key);
	return 0;
}

/* ------------------------------------------------------------------ edges */

static int gpio_number(const struct gpio_dt_spec *gpio, uint32_t *number)
{
	if (gpio->port == DEVICE_DT_GET(DT_NODELABEL(gpio0))) {
		*number = gpio->pin;
		return 0;
	}
#if DT_NODE_HAS_STATUS_OKAY(DT_NODELABEL(gpio1))
	if (gpio->port == DEVICE_DT_GET(DT_NODELABEL(gpio1))) {
		*number = 32u + gpio->pin;
		return 0;
	}
#endif
	return -ENOTSUP; /* a pin of another chip */
}

static void capture_isr(void *arg)
{
	const struct device *dev = arg;
	const struct s3_config *cfg = dev->config;
	struct s3_data *data = dev->data;
	const uint32_t status = mcpwm_ll_intr_get_status(cfg->mcpwm);

	for (uint8_t ch = 0u; ch < OBLFW_HWTIME_CAPTURE_COUNT; ch++) {
		const struct capture *cap = &data->capture[ch];
		unsigned int key;
		oblfw_hwtime_cb_t cb;
		uint64_t at;
		void *user;

		if ((status & MCPWM_LL_EVENT_CAPTURE(ch)) == 0u) {
			continue;
		}
		key = irq_lock();
		mcpwm_ll_intr_clear_status(cfg->mcpwm, MCPWM_LL_EVENT_CAPTURE(ch));
		at = oblfw_tick64_extend(now_ticks(dev), mcpwm_ll_capture_get_value(cfg->mcpwm, ch));
		cb = cap->cb;
		user = cap->user;
		irq_unlock(key);
		if (cb != NULL) {
			cb(dev, ch, at / TICKS_PER_US, user);
		}
	}
}

static int s3_capture_start(const struct device *dev, uint8_t ch, oblfw_hwtime_cb_t cb, void *user)
{
	const struct s3_config *cfg = dev->config;
	const struct gpio_dt_spec *pin = &cfg->pins[ch];
	struct s3_data *data = dev->data;
	struct capture *cap = &data->capture[ch];
	uint32_t number;
	unsigned int key;
	int ret;

	if (pin->port == NULL) {
		return -ENOTSUP;
	}
	if (!gpio_is_ready_dt(pin)) {
		return -ENODEV;
	}
	if (cb != NULL && !cap->ready) {
		ret = gpio_number(pin, &number);
		if (ret != 0) {
			return ret;
		}
		ret = gpio_pin_configure_dt(pin, GPIO_INPUT);
		if (ret != 0) {
			return ret;
		}
		esp_rom_gpio_connect_in_signal(number, cfg->signals[ch], (pin->dt_flags & GPIO_ACTIVE_LOW) != 0);
		cap->ready = true;
	}

	key = irq_lock();
	mcpwm_ll_intr_enable(cfg->mcpwm, MCPWM_LL_EVENT_CAPTURE(ch), false);
	cap->cb = cb;
	cap->user = user;
	mcpwm_ll_capture_enable_channel(cfg->mcpwm, ch, cb != NULL);
	mcpwm_ll_intr_clear_status(cfg->mcpwm, MCPWM_LL_EVENT_CAPTURE(ch));
	if (cb != NULL) {
		mcpwm_ll_intr_enable(cfg->mcpwm, MCPWM_LL_EVENT_CAPTURE(ch), true);
	}
	irq_unlock(key);
	return 0;
}

/* --------------------------------------------------------------- compares */

/* In RAM, at level 3 (send instant) or 2. */
static void IRAM_ATTR alarm_isr(void *arg)
{
	struct compare *cmp = arg;

	cmp->timg->int_clr_timers.val = BIT(cmp->index);
	if (!cmp->armed) {
		return;
	}
	if (cmp->write != NULL || cmp->run != NULL) {
		/* A read of the timer takes long, so the last part is measured in processor cycles. */
		const uint64_t count = timer_count(cmp->timg, cmp->index);
		const uint32_t start = esp_cpu_get_cycle_count();

		if (count < cmp->target) {
			const uint32_t wait = (uint32_t)(cmp->target - count) * CYCLES_PER_TICK;

			while (esp_cpu_get_cycle_count() - start < wait) {
			}
		}
		if (cmp->write != NULL) {
			*cmp->write = cmp->value;
		} else {
			cmp->run(cmp->run_user);
		}
	}
	cmp->armed = false;
	cmp->fired = true;
	*(volatile uint32_t *)SYSTEM_CPU_INTR_FROM_CPU_2_REG = 1u;
}

/* The callbacks, at level 1, the earlier action first. */
static void callback_isr(void *arg)
{
	const struct device *dev = arg;
	struct s3_data *data = dev->data;

	*(volatile uint32_t *)SYSTEM_CPU_INTR_FROM_CPU_2_REG = 0u;
	while (true) {
		const unsigned int key = irq_lock();
		struct compare *first = NULL;
		oblfw_hwtime_cb_t cb;
		uint64_t at_us;
		void *user;

		for (size_t i = 0; i < ARRAY_SIZE(data->compare); i++) {
			struct compare *cmp = &data->compare[i];

			if (cmp->fired && (first == NULL || cmp->at_us < first->at_us)) {
				first = cmp;
			}
		}
		if (first == NULL) {
			irq_unlock(key);
			break;
		}
		first->fired = false;
		cb = first->cb;
		at_us = first->at_us;
		user = first->user;
		irq_unlock(key);
		if (cb != NULL) {
			cb(dev, (uint8_t)(first - data->compare), at_us, user);
		}
	}
}

/* With interrupts locked. */
static void compare_disarm(struct compare *cmp)
{
	timer_ll_enable_alarm(cmp->timg, cmp->index, false);
	timer_ll_clear_intr_status(cmp->timg, TIMER_LL_EVENT_ALARM(cmp->index));
	cmp->armed = false;
	cmp->fired = false;
}

static int s3_compare_cancel(const struct device *dev, uint8_t ch)
{
	struct s3_data *data = dev->data;
	const unsigned int key = irq_lock();

	compare_disarm(&data->compare[ch]);
	irq_unlock(key);
	return 0;
}

static int s3_compare_set(const struct device *dev, uint8_t ch, uint64_t at_us, oblfw_hwtime_cb_t cb, void *user)
{
	struct s3_data *data = dev->data;
	struct compare *cmp = &data->compare[ch];
	const uint64_t at = at_us * TICKS_PER_US;
	const unsigned int key = irq_lock();
	int ret = 0;

	compare_disarm(cmp);
	if (at_us > INT64_MAX / TICKS_PER_US) {
		ret = -EINVAL;
	} else if (at <= now_ticks(dev)) {
		ret = -ETIME;
	} else {
		const bool action = cmp->write != NULL || cmp->run != NULL;
		const uint64_t lead = action ? CONFIG_OBLFW_HWTIME_SPIN_US * TIMER_PER_US : 0u;
		const uint64_t soonest = timer_count(cmp->timg, cmp->index) + TIMER_PER_US / 2u;

		cmp->at_us = at_us;
		cmp->cb = cb;
		cmp->user = user;
		/* Rounded up, so that nothing happens early. */
		cmp->target = (uint64_t)((int64_t)at - cmp->offset.offset + (int64_t)TIMER_DIVIDER - 1) / TIMER_DIVIDER;
		cmp->armed = true;
		timer_ll_set_alarm_value(cmp->timg, cmp->index, MAX(cmp->target - lead, soonest));
		timer_ll_enable_alarm(cmp->timg, cmp->index, true);
	}
	irq_unlock(key);
	return ret;
}

static int s3_compare_action_set(const struct device *dev, uint8_t ch, const struct oblfw_hwtime_action *action)
{
	struct s3_data *data = dev->data;
	struct compare *cmp = &data->compare[ch];
	volatile uint32_t *write = NULL;
	uint32_t value = 0u;
	unsigned int key;
	int ret = -EBUSY;

	if (action->type == OBLFW_HWTIME_ACTION_PIN) {
		const bool high = (action->pin.level != 0u) != ((action->pin.gpio.dt_flags & GPIO_ACTIVE_LOW) != 0);
		uint32_t number;

		ret = gpio_number(&action->pin.gpio, &number);
		if (ret != 0) {
			return ret;
		}
		if (number < 32u) {
			write = high ? (volatile uint32_t *)&GPIO.out_w1ts : (volatile uint32_t *)&GPIO.out_w1tc;
		} else {
			write = high ? (volatile uint32_t *)&GPIO.out1_w1ts : (volatile uint32_t *)&GPIO.out1_w1tc;
		}
		value = BIT(number % 32u);
		ret = -EBUSY;
	} else if (action->type == OBLFW_HWTIME_ACTION_REG) {
		write = (volatile uint32_t *)action->reg.address;
		value = action->reg.value;
	} else if (action->type == OBLFW_HWTIME_ACTION_CALL && !esp_ptr_in_iram(action->call.run)) {
		return -EINVAL; /* it would stop the device while the flash is written */
	}

	key = irq_lock();
	if (!cmp->armed) {
		cmp->write = write;
		cmp->value = value;
		cmp->run = action->type == OBLFW_HWTIME_ACTION_CALL ? action->call.run : NULL;
		cmp->run_user = action->type == OBLFW_HWTIME_ACTION_CALL ? action->call.user : NULL;
		ret = 0;
	}
	irq_unlock(key);
	return ret;
}

/* ------------------------------------------------------------------ start */

static int timer_start(const struct timer_config *cfg, struct compare *cmp, int level)
{
	if (!device_is_ready(cfg->clock)) {
		return -ENODEV;
	}
	/* The clock of the group may already be on because of its other timer. */
	(void)clock_control_on(cfg->clock, cfg->clock_subsys);

	cmp->timg = cfg->timg;
	cmp->index = cfg->index;
	timer_ll_enable_counter(cfg->timg, cfg->index, false);
	cfg->timg->hw_timer[cfg->index].config.tn_use_xtal = 0; /* the bus clock, as the capture timer */
	timer_ll_set_clock_prescale(cfg->timg, cfg->index, TIMER_DIVIDER);
	timer_ll_set_count_direction(cfg->timg, cfg->index, GPTIMER_COUNT_UP);
	timer_ll_enable_auto_reload(cfg->timg, cfg->index, false);
	timer_ll_enable_alarm(cfg->timg, cfg->index, false);
	timer_ll_set_reload_value(cfg->timg, cfg->index, 0u);
	timer_ll_trigger_soft_reload(cfg->timg, cfg->index);
	timer_ll_clear_intr_status(cfg->timg, TIMER_LL_EVENT_ALARM(cfg->index));
	timer_ll_enable_intr(cfg->timg, TIMER_LL_EVENT_ALARM(cfg->index), true);
	timer_ll_enable_counter(cfg->timg, cfg->index, true);
	return esp_intr_alloc(cfg->source, level | ESP_INTR_FLAG_IRAM, alarm_isr, cmp, NULL);
}

static int s3_init(const struct device *dev)
{
	static const int levels[] = {
		[OBLFW_HWTIME_COMPARE_TX] = ESP_INTR_FLAG_LEVEL3,
		[OBLFW_HWTIME_COMPARE_AUX] = ESP_INTR_FLAG_LEVEL2,
	};
	const struct s3_config *cfg = dev->config;
	struct s3_data *data = dev->data;
	int ret;

	data->dev = dev;
	if (!device_is_ready(cfg->clock)) {
		return -ENODEV;
	}
	(void)clock_control_on(cfg->clock, cfg->clock_subsys);

	mcpwm_ll_intr_enable(cfg->mcpwm, UINT32_MAX, false);
	mcpwm_ll_intr_clear_status(cfg->mcpwm, UINT32_MAX);
	mcpwm_ll_capture_enable_timer_sync(cfg->mcpwm, false);
	for (int ch = 0; ch < MCPWM_LL_CAPTURE_CHANNELS_PER_TIMER; ch++) {
		mcpwm_ll_capture_enable_channel(cfg->mcpwm, ch, ch == CHANNEL_NOW);
		mcpwm_ll_capture_set_prescale(cfg->mcpwm, ch, 1u);
		mcpwm_ll_capture_enable_negedge(cfg->mcpwm, ch, false);
		mcpwm_ll_capture_enable_posedge(cfg->mcpwm, ch, ch != CHANNEL_NOW);
	}
	mcpwm_ll_capture_enable_timer(cfg->mcpwm, true);

	ret = esp_intr_alloc(cfg->source, ESP_INTR_FLAG_LEVEL1, capture_isr, (void *)dev, NULL);
	if (ret != 0) {
		return -ENODEV;
	}
	ret = esp_intr_alloc(ETS_FROM_CPU_INTR2_SOURCE, ESP_INTR_FLAG_LEVEL1, callback_isr, (void *)dev, NULL);
	if (ret != 0) {
		return -ENODEV;
	}
	for (size_t i = 0; i < ARRAY_SIZE(data->compare); i++) {
		unsigned int key;

		if (timer_start(&cfg->timers[i], &data->compare[i], levels[i]) != 0) {
			return -ENODEV;
		}
		key = irq_lock();
		offset_measure(dev, &data->compare[i]);
		irq_unlock(key);
	}
	k_timer_init(&data->check, check_expired, NULL);
	k_timer_start(&data->check, K_MSEC(CHECK_MS), K_MSEC(CHECK_MS));
	return 0;
}

static DEVICE_API(oblfw_hwtime, s3_api) = {
	.now_us = s3_now_us,
	.capture_start = s3_capture_start,
	.compare_set = s3_compare_set,
	.compare_cancel = s3_compare_cancel,
	.compare_action_set = s3_compare_action_set,
};

#define UNIT_NODE(inst)  DT_INST_PHANDLE(inst, capture_unit)
#define UNIT_ID(inst)    (DT_REG_ADDR(UNIT_NODE(inst)) == DT_REG_ADDR(DT_NODELABEL(mcpwm0)) ? 0 : 1)
#define NODE_CLOCK(node) .clock = DEVICE_DT_GET(DT_CLOCKS_CTLR(node)),                                         \
			 .clock_subsys = (clock_control_subsys_t)DT_CLOCKS_CELL(node, offset)

#define TIMER_CONFIG(node)                                                                                    \
	{                                                                                                     \
		.timg = DT_PROP(node, group) == 0 ? &TIMERG0 : &TIMERG1,                                      \
		.index = DT_PROP(node, index),                                                                \
		NODE_CLOCK(node),                                                                             \
		.source = DT_IRQ_BY_IDX(node, 0, irq),                                                        \
	}

#define S3_DEFINE(inst)                                                                                       \
	BUILD_ASSERT(!DT_NODE_HAS_STATUS_OKAY(UNIT_NODE(inst)) &&                                             \
		     !DT_NODE_HAS_STATUS_OKAY(DT_INST_PHANDLE(inst, tx_timer)) &&                             \
		     !DT_NODE_HAS_STATUS_OKAY(DT_INST_PHANDLE(inst, aux_timer)),                              \
		     "the parts of obl,hwtime-esp32s3 must stay disabled for other drivers");                 \
	BUILD_ASSERT(!DT_SAME_NODE(DT_INST_PHANDLE(inst, tx_timer), DT_INST_PHANDLE(inst, aux_timer)),        \
		     "obl,hwtime-esp32s3 needs two timers");                                                  \
	static struct s3_data data_##inst;                                                                   \
	static const struct s3_config config_##inst = {                                                      \
		.mcpwm = UNIT_ID(inst) == 0 ? &MCPWM0 : &MCPWM1,                                              \
		NODE_CLOCK(UNIT_NODE(inst)),                                                                  \
		.source = DT_IRQ_BY_IDX(UNIT_NODE(inst), 0, irq),                                             \
		.signals = {                                                                                  \
			UNIT_ID(inst) == 0 ? PWM0_CAP0_IN_IDX : PWM1_CAP0_IN_IDX,                             \
			UNIT_ID(inst) == 0 ? PWM0_CAP1_IN_IDX : PWM1_CAP1_IN_IDX,                             \
		},                                                                                            \
		.timers = {                                                                                   \
			[OBLFW_HWTIME_COMPARE_TX] = TIMER_CONFIG(DT_INST_PHANDLE(inst, tx_timer)),            \
			[OBLFW_HWTIME_COMPARE_AUX] = TIMER_CONFIG(DT_INST_PHANDLE(inst, aux_timer)),          \
		},                                                                                            \
		.pins = {                                                                                     \
			[OBLFW_HWTIME_CAPTURE_PPS] = GPIO_DT_SPEC_INST_GET_OR(inst, pps_gpios, {0}),          \
			[OBLFW_HWTIME_CAPTURE_RADIO] = GPIO_DT_SPEC_INST_GET_OR(inst, radio_gpios, {0}),      \
		},                                                                                            \
	};                                                                                                    \
	DEVICE_DT_INST_DEFINE(inst, s3_init, NULL, &data_##inst, &config_##inst, POST_KERNEL,                 \
			      CONFIG_KERNEL_INIT_PRIORITY_DEVICE, &s3_api);

DT_INST_FOREACH_STATUS_OKAY(S3_DEFINE)
