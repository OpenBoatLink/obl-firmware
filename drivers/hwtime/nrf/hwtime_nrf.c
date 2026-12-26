/* SPDX-License-Identifier: Apache-2.0 */
/*
 * Clock of an nRF52 chip. The timer counts 16 MHz from the crystal.
 *
 * Edge:   pin -> GPIOTE event -> PPI -> timer stores its count. The interrupt
 *         only reads the stored value, so its delay does not matter.
 * Action: timer compare -> PPI -> GPIOTE task (pin) or any task register. The
 *         interrupt afterwards only tidies up and reports.
 * A function (ACTION_CALL) runs from the interrupt, which comes a little early
 * and waits for the exact time.
 */
#define DT_DRV_COMPAT obl_hwtime_nrf

#include <errno.h>
#include <string.h>
#include <hal/nrf_gpio.h>
#include <hal/nrf_gpiote.h>
#include <hal/nrf_timer.h>
#include <helpers/nrfx_gppi.h>
#include <nrfx_gpiote.h>
#include <zephyr/drivers/clock_control/nrf_clock_control.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/gpio/gpio_nrf.h>
#include <zephyr/irq.h>
#include <zephyr/kernel.h>
#include <oblfw/hwtime.h>
#include <oblfw/tick64.h>

#define TICKS_PER_US 16u
#define SPIN_TICKS   (CONFIG_OBLFW_HWTIME_SPIN_US * TICKS_PER_US)

/* The reference of the 64-bit count moves this often, half as far as it may. */
#define EXTEND_TICKS BIT(30)
/* A compare further away than this waits for a later extension. */
#define ARM_TICKS    (3u * BIT(29))

/* Registers of the timer. */
#define CC_CAPTURE(ch) (ch)
#define CC_NOW         2u
#define CC_COMPARE(ch) (3u + (ch))
#define CC_EXTEND      5u
BUILD_ASSERT(OBLFW_HWTIME_CAPTURE_COUNT == 2u && OBLFW_HWTIME_COMPARE_COUNT == 2u);

/* Only tasks can be triggered, so a register action writes 1 into this address range. */
#define PERIPHERAL_FIRST 0x40000000u
#define PERIPHERAL_LAST  0x4fffffffu

struct capture {
	struct gpio_callback gpio_cb;
	const struct device *dev;
	oblfw_hwtime_cb_t cb;
	void *user;
	nrfx_gppi_handle_t ppi;
	bool ready;
};

/* A GPIOTE channel that sets and clears one pin. Both compare channels share it when they use the same pin. */
struct out_pin {
	nrfx_gpiote_t *gpiote;
	uint32_t abs_pin;
	uint8_t channel;
	uint8_t users; /* compare channels whose action is this pin */
	uint8_t armed; /* of these, the ones that are armed: the GPIOTE drives the pin */
};

struct compare {
	struct oblfw_hwtime_action action;
	struct out_pin *out;
	uint32_t task; /* address that the compare triggers, 0 for none */
	nrfx_gppi_handle_t ppi;
	oblfw_hwtime_cb_t cb;
	void *user;
	uint64_t at_us;
	uint64_t fire; /* count at which the compare matches */
	bool level;    /* electrical level that a pin gets */
	bool armed;
	bool loaded; /* the compare register is set; else the time is still too far away */
};

struct nrf_config {
	NRF_TIMER_Type *timer;
	const struct device *hfclk;
	void (*irq_connect)(void);
	unsigned int irq;
	struct gpio_dt_spec pins[OBLFW_HWTIME_CAPTURE_COUNT];
};

struct nrf_data {
	uint64_t ref; /* the last known 64-bit count */
	struct capture capture[OBLFW_HWTIME_CAPTURE_COUNT];
	struct compare compare[OBLFW_HWTIME_COMPARE_COUNT];
	struct out_pin outs[OBLFW_HWTIME_COMPARE_COUNT];
};

/* With interrupts locked. */
static uint64_t now_ticks(const struct device *dev)
{
	const struct nrf_config *cfg = dev->config;
	struct nrf_data *data = dev->data;

	nrf_timer_task_trigger(cfg->timer, nrf_timer_capture_task_get(CC_NOW));
	data->ref = oblfw_tick64_extend(data->ref, nrf_timer_cc_get(cfg->timer, CC_NOW));
	return data->ref;
}

static uint64_t nrf_now_us(const struct device *dev)
{
	const unsigned int key = irq_lock();
	const uint64_t now = now_ticks(dev);

	irq_unlock(key);
	return now / TICKS_PER_US;
}

/* ------------------------------------------------------------------ edges */

static int absolute_pin(const struct gpio_dt_spec *gpio, uint32_t *abs_pin)
{
	if (gpio->port == DEVICE_DT_GET(DT_NODELABEL(gpio0))) {
		*abs_pin = NRF_GPIO_PIN_MAP(0, gpio->pin);
		return 0;
	}
#if DT_NODE_HAS_STATUS_OKAY(DT_NODELABEL(gpio1))
	if (gpio->port == DEVICE_DT_GET(DT_NODELABEL(gpio1))) {
		*abs_pin = NRF_GPIO_PIN_MAP(1, gpio->pin);
		return 0;
	}
#endif
	return -ENOTSUP; /* a pin of another chip */
}

static void pin_edge(const struct device *port, struct gpio_callback *gpio_cb, gpio_port_pins_t pins)
{
	struct capture *cap = CONTAINER_OF(gpio_cb, struct capture, gpio_cb);
	const struct nrf_config *cfg = cap->dev->config;
	struct nrf_data *data = cap->dev->data;
	const uint8_t ch = (uint8_t)(cap - data->capture);
	const unsigned int key = irq_lock();
	const uint32_t count = nrf_timer_cc_get(cfg->timer, CC_CAPTURE(ch));
	const uint64_t at = oblfw_tick64_extend(now_ticks(cap->dev), count);
	const oblfw_hwtime_cb_t cb = cap->cb;
	void *const user = cap->user;

	irq_unlock(key);
	ARG_UNUSED(port);
	ARG_UNUSED(pins);
	if (cb != NULL) {
		cb(cap->dev, ch, at / TICKS_PER_US, user);
	}
}

static int capture_prepare(const struct device *dev, uint8_t ch, nrfx_gpiote_t *gpiote, uint32_t abs_pin)
{
	const struct nrf_config *cfg = dev->config;
	const struct gpio_dt_spec *pin = &cfg->pins[ch];
	struct nrf_data *data = dev->data;
	struct capture *cap = &data->capture[ch];
	uint8_t channel;
	const nrfx_gpiote_trigger_config_t trigger = {
		.trigger = (pin->dt_flags & GPIO_ACTIVE_LOW) != 0 ? NRFX_GPIOTE_TRIGGER_HITOLO
								  : NRFX_GPIOTE_TRIGGER_LOTOHI,
		.p_in_channel = &channel,
	};
	const nrfx_gpiote_input_pin_config_t input = {.p_trigger_config = &trigger};
	int ret = gpio_pin_configure_dt(pin, GPIO_INPUT);

	if (ret != 0) {
		return ret;
	}
	ret = nrfx_gpiote_channel_alloc(gpiote, &channel);
	if (ret != 0) {
		return ret;
	}
	ret = nrfx_gpiote_input_configure(gpiote, abs_pin, &input);
	if (ret != 0) {
		goto free_channel;
	}
	ret = nrfx_gppi_conn_alloc(
		nrfx_gpiote_in_event_address_get(gpiote, abs_pin),
		nrf_timer_task_address_get(cfg->timer, nrf_timer_capture_task_get(CC_CAPTURE(ch))), &cap->ppi);
	if (ret != 0) {
		goto free_pin;
	}
	gpio_init_callback(&cap->gpio_cb, pin_edge, BIT(pin->pin));
	ret = gpio_add_callback_dt(pin, &cap->gpio_cb);
	if (ret != 0) {
		nrfx_gppi_conn_free(
			nrfx_gpiote_in_event_address_get(gpiote, abs_pin),
			nrf_timer_task_address_get(cfg->timer, nrf_timer_capture_task_get(CC_CAPTURE(ch))),
			cap->ppi);
		goto free_pin;
	}
	nrfx_gppi_conn_enable(cap->ppi);
	cap->ready = true;
	return 0;

free_pin:
	(void)nrfx_gpiote_pin_uninit(gpiote, abs_pin);
free_channel:
	(void)nrfx_gpiote_channel_free(gpiote, channel);
	return ret;
}

static int nrf_capture_start(const struct device *dev, uint8_t ch, oblfw_hwtime_cb_t cb, void *user)
{
	const struct nrf_config *cfg = dev->config;
	const struct gpio_dt_spec *pin = &cfg->pins[ch];
	struct nrf_data *data = dev->data;
	struct capture *cap = &data->capture[ch];
	nrfx_gpiote_t *gpiote;
	uint32_t abs_pin;
	unsigned int key;
	int ret;

	if (pin->port == NULL) {
		return -ENOTSUP;
	}
	if (!gpio_is_ready_dt(pin)) {
		return -ENODEV;
	}
	ret = absolute_pin(pin, &abs_pin);
	if (ret != 0) {
		return ret;
	}
	gpiote = gpio_nrf_gpiote_by_port_get(pin->port);
	if (gpiote == NULL) {
		return -ENOTSUP;
	}
	if (cb != NULL && !cap->ready) {
		ret = capture_prepare(dev, ch, gpiote, abs_pin);
		if (ret != 0) {
			return ret;
		}
	}
	key = irq_lock();
	cap->cb = cb;
	cap->user = user;
	irq_unlock(key);
	if (cb != NULL) {
		nrfx_gpiote_trigger_enable(gpiote, abs_pin, true);
	} else if (cap->ready) {
		nrfx_gpiote_trigger_disable(gpiote, abs_pin);
	}
	return 0;
}

/* ---------------------------------------------------------------- actions */

static uint32_t compare_event_address(const struct device *dev, uint8_t ch)
{
	const struct nrf_config *cfg = dev->config;

	return nrf_timer_event_address_get(cfg->timer, nrf_timer_compare_event_get(CC_COMPARE(ch)));
}

static int out_pin_take(struct nrf_data *data, const struct gpio_dt_spec *gpio, struct out_pin **taken)
{
	nrfx_gpiote_t *gpiote;
	struct out_pin *unused = NULL;
	uint32_t abs_pin;
	int ret = absolute_pin(gpio, &abs_pin);

	if (ret != 0) {
		return ret;
	}
	for (size_t i = 0; i < ARRAY_SIZE(data->outs); i++) {
		struct out_pin *out = &data->outs[i];

		if (out->users == 0u) {
			unused = out;
		} else if (out->abs_pin == abs_pin) {
			out->users++;
			*taken = out;
			return 0;
		}
	}
	gpiote = gpio_nrf_gpiote_by_port_get(gpio->port);
	if (gpiote == NULL || unused == NULL) {
		return -ENOTSUP;
	}
	ret = nrfx_gpiote_channel_alloc(gpiote, &unused->channel);
	if (ret != 0) {
		return ret;
	}
	unused->gpiote = gpiote;
	unused->abs_pin = abs_pin;
	unused->users = 1u;
	unused->armed = 0u;
	*taken = unused;
	return 0;
}

static void out_pin_give(struct out_pin *out)
{
	out->users--;
	if (out->users == 0u) {
		nrf_gpiote_te_default(out->gpiote->p_reg, out->channel);
		(void)nrfx_gpiote_channel_free(out->gpiote, out->channel);
	}
}

static void action_drop(const struct device *dev, uint8_t ch)
{
	struct nrf_data *data = dev->data;
	struct compare *cmp = &data->compare[ch];

	if (cmp->task != 0u) {
		nrfx_gppi_conn_free(compare_event_address(dev, ch), cmp->task, cmp->ppi);
		cmp->task = 0u;
	}
	if (cmp->out != NULL) {
		out_pin_give(cmp->out);
		cmp->out = NULL;
	}
	cmp->action = (struct oblfw_hwtime_action){.type = OBLFW_HWTIME_ACTION_NONE};
}

static int nrf_compare_action_set(const struct device *dev, uint8_t ch,
				  const struct oblfw_hwtime_action *action)
{
	struct nrf_data *data = dev->data;
	struct compare *cmp = &data->compare[ch];
	uint32_t task = 0u;
	int ret;

	if (cmp->armed) {
		return -EBUSY;
	}
	if (action->type == OBLFW_HWTIME_ACTION_REG &&
	    (action->reg.value != 1u || action->reg.address < PERIPHERAL_FIRST ||
	     action->reg.address > PERIPHERAL_LAST)) {
		return -ENOTSUP;
	}
	action_drop(dev, ch);
	if (action->type == OBLFW_HWTIME_ACTION_PIN) {
		const bool inverted = (action->pin.gpio.dt_flags & GPIO_ACTIVE_LOW) != 0;

		ret = out_pin_take(data, &action->pin.gpio, &cmp->out);
		if (ret != 0) {
			return ret;
		}
		cmp->level = (action->pin.level != 0u) != inverted;
		task = nrf_gpiote_task_address_get(cmp->out->gpiote->p_reg,
						   cmp->level ? nrf_gpiote_set_task_get(cmp->out->channel)
							      : nrf_gpiote_clr_task_get(cmp->out->channel));
	} else if (action->type == OBLFW_HWTIME_ACTION_REG) {
		task = (uint32_t)action->reg.address;
	}
	if (task != 0u) {
		ret = nrfx_gppi_conn_alloc(compare_event_address(dev, ch), task, &cmp->ppi);
		if (ret != 0) {
			action_drop(dev, ch);
			return ret;
		}
		cmp->task = task;
	}
	cmp->action = *action;
	return 0;
}

/* --------------------------------------------------------------- compares */

/* Give the compare register its value; from here on the hardware acts. With interrupts locked. */
static void compare_load(const struct device *dev, uint8_t ch, uint64_t now)
{
	const struct nrf_config *cfg = dev->config;
	struct nrf_data *data = dev->data;
	struct compare *cmp = &data->compare[ch];
	const nrf_timer_event_t event = nrf_timer_compare_event_get(CC_COMPARE(ch));

	/* A value that does not come soon, so that nothing fires before all is ready. */
	nrf_timer_cc_set(cfg->timer, CC_COMPARE(ch), (uint32_t)now - 1u);
	nrf_timer_event_clear(cfg->timer, event);
	if (cmp->out != NULL) {
		struct out_pin *out = cmp->out;

		if (out->armed++ == 0u) {
			/* The GPIOTE takes over the pin at the level that it has. */
			nrf_gpiote_task_configure(out->gpiote->p_reg, out->channel, out->abs_pin,
						  NRF_GPIOTE_POLARITY_TOGGLE,
						  nrf_gpio_pin_out_read(out->abs_pin) != 0u
							  ? NRF_GPIOTE_INITIAL_VALUE_HIGH
							  : NRF_GPIOTE_INITIAL_VALUE_LOW);
			nrf_gpiote_task_enable(out->gpiote->p_reg, out->channel);
		}
	}
	if (cmp->task != 0u) {
		nrfx_gppi_conn_enable(cmp->ppi);
	}
	nrf_timer_int_enable(cfg->timer, nrf_timer_compare_int_get(CC_COMPARE(ch)));
	nrf_timer_cc_set(cfg->timer, CC_COMPARE(ch), (uint32_t)cmp->fire);
	cmp->loaded = true;
}

/* Disarm. true: the compare had matched before. With interrupts locked. */
static bool compare_unload(const struct device *dev, uint8_t ch)
{
	const struct nrf_config *cfg = dev->config;
	struct nrf_data *data = dev->data;
	struct compare *cmp = &data->compare[ch];
	const nrf_timer_event_t event = nrf_timer_compare_event_get(CC_COMPARE(ch));
	bool matched = false;

	if (cmp->loaded) {
		/* The register goes on matching, once in 268 s: that must not interrupt. */
		nrf_timer_int_disable(cfg->timer, nrf_timer_compare_int_get(CC_COMPARE(ch)));
		if (cmp->task != 0u) {
			nrfx_gppi_conn_disable(cmp->ppi);
		}
		matched = nrf_timer_event_check(cfg->timer, event);
		nrf_timer_event_clear(cfg->timer, event);
		if (cmp->out != NULL) {
			struct out_pin *out = cmp->out;

			/* The pin goes back to the GPIO port, which has to hold the new level. */
			if (matched) {
				nrf_gpio_pin_write(out->abs_pin, cmp->level ? 1u : 0u);
			}
			if (--out->armed == 0u) {
				nrf_gpiote_te_default(out->gpiote->p_reg, out->channel);
			}
		}
	}
	cmp->loaded = false;
	cmp->armed = false;
	return matched;
}

static int nrf_compare_cancel(const struct device *dev, uint8_t ch)
{
	const unsigned int key = irq_lock();

	(void)compare_unload(dev, ch);
	irq_unlock(key);
	return 0;
}

static int nrf_compare_set(const struct device *dev, uint8_t ch, uint64_t at_us, oblfw_hwtime_cb_t cb,
			   void *user)
{
	const struct nrf_config *cfg = dev->config;
	struct nrf_data *data = dev->data;
	struct compare *cmp = &data->compare[ch];
	const bool call = cmp->action.type == OBLFW_HWTIME_ACTION_CALL;
	const uint64_t at = at_us * TICKS_PER_US;
	const unsigned int key = irq_lock();
	uint64_t now;
	int ret = 0;

	(void)compare_unload(dev, ch);
	now = now_ticks(dev);
	if (at_us > UINT64_MAX / TICKS_PER_US) {
		ret = -EINVAL;
	} else if (at <= now) {
		ret = -ETIME;
	} else {
		cmp->at_us = at_us;
		cmp->cb = cb;
		cmp->user = user;
		cmp->fire = at - (call ? SPIN_TICKS : 0u);
		cmp->armed = true;
		if (cmp->fire <= now) {
			/* Inside the time by which the interrupt comes early. */
			irq_enable(cfg->irq);
			NVIC_SetPendingIRQ((IRQn_Type)cfg->irq);
		} else if (cmp->fire - now < ARM_TICKS) {
			compare_load(dev, ch, now);
			if (now_ticks(dev) >= cmp->fire &&
			    !nrf_timer_event_check(cfg->timer,
						   nrf_timer_compare_event_get(CC_COMPARE(ch)))) {
				/* The time went by before the register was set. */
				if (call && now_ticks(dev) < at) {
					NVIC_SetPendingIRQ((IRQn_Type)cfg->irq);
				} else {
					(void)compare_unload(dev, ch);
					ret = -ETIME;
				}
			}
		}
	}
	irq_unlock(key);
	return ret;
}

/* The armed compare that is due and comes first, or -1. With interrupts locked. */
static int due_first(const struct device *dev)
{
	const struct nrf_data *data = dev->data;
	const uint64_t now = now_ticks(dev);
	int first = -1;

	for (int ch = 0; ch < (int)OBLFW_HWTIME_COMPARE_COUNT; ch++) {
		const struct compare *cmp = &data->compare[ch];

		if (cmp->armed && cmp->fire <= now && (first < 0 || cmp->fire < data->compare[first].fire)) {
			first = ch;
		}
	}
	return first;
}

static void timer_isr(const struct device *dev)
{
	const struct nrf_config *cfg = dev->config;
	struct nrf_data *data = dev->data;
	const nrf_timer_event_t extend = nrf_timer_compare_event_get(CC_EXTEND);

	if (nrf_timer_event_check(cfg->timer, extend)) {
		const unsigned int key = irq_lock();
		uint64_t now;

		nrf_timer_event_clear(cfg->timer, extend);
		nrf_timer_cc_set(cfg->timer, CC_EXTEND, nrf_timer_cc_get(cfg->timer, CC_EXTEND) + EXTEND_TICKS);
		now = now_ticks(dev);
		for (uint8_t ch = 0u; ch < OBLFW_HWTIME_COMPARE_COUNT; ch++) {
			struct compare *cmp = &data->compare[ch];

			if (cmp->armed && !cmp->loaded && cmp->fire > now && cmp->fire - now < ARM_TICKS) {
				compare_load(dev, ch, now);
			}
		}
		irq_unlock(key);
	}

	while (true) {
		const unsigned int key = irq_lock();
		const int ch = due_first(dev);
		struct compare *cmp;
		oblfw_hwtime_cb_t cb;
		uint64_t at_us;
		void *user;

		if (ch < 0) {
			irq_unlock(key);
			break;
		}
		cmp = &data->compare[ch];
		if (cmp->action.type == OBLFW_HWTIME_ACTION_CALL) {
			while (now_ticks(dev) < cmp->at_us * TICKS_PER_US) {
			}
			cmp->action.call.run(cmp->action.call.user);
		}
		(void)compare_unload(dev, (uint8_t)ch);
		cb = cmp->cb;
		at_us = cmp->at_us;
		user = cmp->user;
		irq_unlock(key);
		if (cb != NULL) {
			cb(dev, (uint8_t)ch, at_us, user);
		}
	}
}

static int nrf_init(const struct device *dev)
{
	const struct nrf_config *cfg = dev->config;
	struct nrf_data *data = dev->data;
	int ret;

	/* The crystal, held for good: the oscillator that the chip starts with is off by up to 1.5 %. */
	if (!device_is_ready(cfg->hfclk)) {
		return -ENODEV;
	}
	ret = nrf_clock_control_request_sync(cfg->hfclk, NULL, K_MSEC(100));
	if (ret < 0) {
		return ret;
	}
	for (size_t i = 0; i < ARRAY_SIZE(data->capture); i++) {
		data->capture[i].dev = dev;
	}

	nrf_timer_mode_set(cfg->timer, NRF_TIMER_MODE_TIMER);
	nrf_timer_bit_width_set(cfg->timer, NRF_TIMER_BIT_WIDTH_32);
	nrf_timer_prescaler_set(cfg->timer, 0u); /* 16 MHz */
	nrf_timer_task_trigger(cfg->timer, NRF_TIMER_TASK_CLEAR);
	nrf_timer_cc_set(cfg->timer, CC_EXTEND, EXTEND_TICKS);
	/* The other compares interrupt only while they are loaded. */
	nrf_timer_int_enable(cfg->timer, nrf_timer_compare_int_get(CC_EXTEND));
	cfg->irq_connect();
	irq_enable(cfg->irq);
	nrf_timer_task_trigger(cfg->timer, NRF_TIMER_TASK_START);
	return 0;
}

static DEVICE_API(oblfw_hwtime, nrf_api) = {
	.now_us = nrf_now_us,
	.capture_start = nrf_capture_start,
	.compare_set = nrf_compare_set,
	.compare_cancel = nrf_compare_cancel,
	.compare_action_set = nrf_compare_action_set,
};

#define TIMER_NODE(inst) DT_INST_PHANDLE(inst, timer)

#define NRF_DEFINE(inst)                                                                                      \
	BUILD_ASSERT(DT_PROP(TIMER_NODE(inst), cc_num) >= 6 && DT_PROP(TIMER_NODE(inst), max_bit_width) == 32, \
		     "obl,hwtime-nrf needs a timer with 32 bits and six compare registers");                 \
	BUILD_ASSERT(!DT_NODE_HAS_STATUS_OKAY(TIMER_NODE(inst)),                                              \
		     "the timer of obl,hwtime-nrf must stay disabled for other drivers");                    \
	static void irq_connect_##inst(void)                                                                 \
	{                                                                                                     \
		IRQ_CONNECT(DT_IRQN(TIMER_NODE(inst)), DT_IRQ(TIMER_NODE(inst), priority), timer_isr,         \
			    DEVICE_DT_INST_GET(inst), 0);                                                     \
	}                                                                                                     \
	static struct nrf_data data_##inst;                                                                  \
	static const struct nrf_config config_##inst = {                                                     \
		.timer = (NRF_TIMER_Type *)DT_REG_ADDR(TIMER_NODE(inst)),                                     \
		.hfclk = DEVICE_DT_GET(DT_NODELABEL(hfclk)),                                                  \
		.irq_connect = irq_connect_##inst,                                                           \
		.irq = DT_IRQN(TIMER_NODE(inst)),                                                             \
		.pins = {                                                                                     \
			[OBLFW_HWTIME_CAPTURE_PPS] = GPIO_DT_SPEC_INST_GET_OR(inst, pps_gpios, {0}),          \
			[OBLFW_HWTIME_CAPTURE_RADIO] = GPIO_DT_SPEC_INST_GET_OR(inst, radio_gpios, {0}),      \
		},                                                                                            \
	};                                                                                                    \
	DEVICE_DT_INST_DEFINE(inst, nrf_init, NULL, &data_##inst, &config_##inst, POST_KERNEL,                \
			      CONFIG_KERNEL_INIT_PRIORITY_DEVICE, &nrf_api);

DT_INST_FOREACH_STATUS_OKAY(NRF_DEFINE)
