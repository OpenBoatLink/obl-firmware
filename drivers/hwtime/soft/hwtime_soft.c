/* SPDX-License-Identifier: Apache-2.0 */
/* Clock from the kernel time. An action is late by the timer interrupt, never early. */
#define DT_DRV_COMPAT obl_hwtime_soft

#include <errno.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/kernel.h>
#include <oblfw/hwtime.h>

struct capture {
	struct gpio_callback gpio_cb;
	const struct device *dev;
	oblfw_hwtime_cb_t cb;
	void *user;
	bool added;
};

struct compare {
	struct k_timer timer;
	const struct device *dev;
	struct oblfw_hwtime_action action;
	oblfw_hwtime_cb_t cb;
	void *user;
	uint64_t at_us;
	bool armed;
};

struct soft_config {
	struct gpio_dt_spec pins[OBLFW_HWTIME_CAPTURE_COUNT];
};

struct soft_data {
	struct capture capture[OBLFW_HWTIME_CAPTURE_COUNT];
	struct compare compare[OBLFW_HWTIME_COMPARE_COUNT];
};

static uint64_t soft_now_us(const struct device *dev)
{
	ARG_UNUSED(dev);
	return k_ticks_to_us_floor64((uint64_t)k_uptime_ticks());
}

static void pin_edge(const struct device *port, struct gpio_callback *gpio_cb, gpio_port_pins_t pins)
{
	const uint64_t at_us = soft_now_us(NULL);
	struct capture *cap = CONTAINER_OF(gpio_cb, struct capture, gpio_cb);
	struct soft_data *data = cap->dev->data;

	ARG_UNUSED(port);
	ARG_UNUSED(pins);
	if (cap->cb != NULL) {
		cap->cb(cap->dev, (uint8_t)(cap - data->capture), at_us, cap->user);
	}
}

static int soft_capture_start(const struct device *dev, uint8_t ch, oblfw_hwtime_cb_t cb, void *user)
{
	const struct soft_config *cfg = dev->config;
	const struct gpio_dt_spec *pin = &cfg->pins[ch];
	struct soft_data *data = dev->data;
	struct capture *cap = &data->capture[ch];
	unsigned int key;
	int ret;

	if (pin->port == NULL) {
		return -ENOTSUP;
	}
	if (!gpio_is_ready_dt(pin)) {
		return -ENODEV;
	}
	if (!cap->added) {
		ret = gpio_pin_configure_dt(pin, GPIO_INPUT);
		if (ret != 0) {
			return ret;
		}
		gpio_init_callback(&cap->gpio_cb, pin_edge, BIT(pin->pin));
		ret = gpio_add_callback_dt(pin, &cap->gpio_cb);
		if (ret != 0) {
			return ret;
		}
		cap->added = true;
	}
	key = irq_lock();
	cap->cb = cb;
	cap->user = user;
	irq_unlock(key);
	return gpio_pin_interrupt_configure_dt(pin, cb != NULL ? GPIO_INT_EDGE_TO_ACTIVE : GPIO_INT_DISABLE);
}

static void compare_expired(struct k_timer *timer)
{
	struct compare *cmp = CONTAINER_OF(timer, struct compare, timer);
	struct soft_data *data = cmp->dev->data;

	if (!cmp->armed) {
		return;
	}
	cmp->armed = false;
	oblfw_hwtime_action_run(&cmp->action);
	if (cmp->cb != NULL) {
		cmp->cb(cmp->dev, (uint8_t)(cmp - data->compare), cmp->at_us, cmp->user);
	}
}

static int soft_compare_cancel(const struct device *dev, uint8_t ch)
{
	struct soft_data *data = dev->data;
	const unsigned int key = irq_lock();

	data->compare[ch].armed = false;
	k_timer_stop(&data->compare[ch].timer);
	irq_unlock(key);
	return 0;
}

static int soft_compare_set(const struct device *dev, uint8_t ch, uint64_t at_us, oblfw_hwtime_cb_t cb,
			    void *user)
{
	struct soft_data *data = dev->data;
	struct compare *cmp = &data->compare[ch];
	const unsigned int key = irq_lock();
	int ret = 0;

	cmp->armed = false;
	k_timer_stop(&cmp->timer);
	if (at_us <= soft_now_us(dev)) {
		ret = -ETIME;
	} else {
		cmp->at_us = at_us;
		cmp->cb = cb;
		cmp->user = user;
		cmp->armed = true;
		k_timer_start(&cmp->timer, K_TIMEOUT_ABS_US(at_us), K_NO_WAIT);
	}
	irq_unlock(key);
	return ret;
}

static int soft_compare_action_set(const struct device *dev, uint8_t ch,
				   const struct oblfw_hwtime_action *action)
{
	struct soft_data *data = dev->data;
	const unsigned int key = irq_lock();
	int ret = -EBUSY;

	if (!data->compare[ch].armed) {
		data->compare[ch].action = *action;
		ret = 0;
	}
	irq_unlock(key);
	return ret;
}

static int soft_init(const struct device *dev)
{
	struct soft_data *data = dev->data;

	for (size_t i = 0; i < ARRAY_SIZE(data->capture); i++) {
		data->capture[i].dev = dev;
	}
	for (size_t i = 0; i < ARRAY_SIZE(data->compare); i++) {
		data->compare[i].dev = dev;
		k_timer_init(&data->compare[i].timer, compare_expired, NULL);
	}
	return 0;
}

static DEVICE_API(oblfw_hwtime, soft_api) = {
	.now_us = soft_now_us,
	.capture_start = soft_capture_start,
	.compare_set = soft_compare_set,
	.compare_cancel = soft_compare_cancel,
	.compare_action_set = soft_compare_action_set,
};

#define SOFT_DEFINE(inst)                                                                                     \
	static struct soft_data data_##inst;                                                                 \
	static const struct soft_config config_##inst = {                                                    \
		.pins = {                                                                                     \
			[OBLFW_HWTIME_CAPTURE_PPS] = GPIO_DT_SPEC_INST_GET_OR(inst, pps_gpios, {0}),          \
			[OBLFW_HWTIME_CAPTURE_RADIO] = GPIO_DT_SPEC_INST_GET_OR(inst, radio_gpios, {0}),      \
		},                                                                                            \
	};                                                                                                    \
	DEVICE_DT_INST_DEFINE(inst, soft_init, NULL, &data_##inst, &config_##inst, POST_KERNEL,               \
			      CONFIG_KERNEL_INIT_PRIORITY_DEVICE, &soft_api);

DT_INST_FOREACH_STATUS_OKAY(SOFT_DEFINE)
