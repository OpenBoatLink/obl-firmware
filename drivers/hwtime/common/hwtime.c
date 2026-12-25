/* SPDX-License-Identifier: Apache-2.0 */
#include <errno.h>
#include <zephyr/kernel.h>
#include <oblfw/hwtime.h>

#define API(dev) DEVICE_API_GET(oblfw_hwtime, dev)

uint64_t oblfw_hwtime_now_us(const struct device *dev)
{
	return API(dev)->now_us(dev);
}

int oblfw_hwtime_capture_start(const struct device *dev, uint8_t ch, oblfw_hwtime_cb_t cb, void *user)
{
	if (ch >= OBLFW_HWTIME_CAPTURE_COUNT) {
		return -EINVAL;
	}
	return API(dev)->capture_start(dev, ch, cb, user);
}

int oblfw_hwtime_compare_set(const struct device *dev, uint8_t ch, uint64_t at_us, oblfw_hwtime_cb_t cb,
			     void *user)
{
	if (ch >= OBLFW_HWTIME_COMPARE_COUNT) {
		return -EINVAL;
	}
	return API(dev)->compare_set(dev, ch, at_us, cb, user);
}

int oblfw_hwtime_compare_cancel(const struct device *dev, uint8_t ch)
{
	if (ch >= OBLFW_HWTIME_COMPARE_COUNT) {
		return -EINVAL;
	}
	return API(dev)->compare_cancel(dev, ch);
}

int oblfw_hwtime_compare_action_set(const struct device *dev, uint8_t ch,
				    const struct oblfw_hwtime_action *action)
{
	static const struct oblfw_hwtime_action none = {.type = OBLFW_HWTIME_ACTION_NONE};

	if (ch >= OBLFW_HWTIME_COMPARE_COUNT) {
		return -EINVAL;
	}
	if (action == NULL) {
		action = &none;
	}
	switch (action->type) {
	case OBLFW_HWTIME_ACTION_NONE:
		break;
	case OBLFW_HWTIME_ACTION_PIN:
		if (action->pin.gpio.port == NULL) {
			return -EINVAL;
		}
		break;
	case OBLFW_HWTIME_ACTION_REG:
		if (action->reg.address == 0u || (action->reg.address % sizeof(uint32_t)) != 0u) {
			return -EINVAL;
		}
		break;
	case OBLFW_HWTIME_ACTION_CALL:
		if (action->call.run == NULL) {
			return -EINVAL;
		}
		break;
	default:
		return -EINVAL;
	}
	return API(dev)->compare_action_set(dev, ch, action);
}

void oblfw_hwtime_action_run(const struct oblfw_hwtime_action *action)
{
	unsigned int key;

	switch (action->type) {
	case OBLFW_HWTIME_ACTION_PIN:
		(void)gpio_pin_set_dt(&action->pin.gpio, action->pin.level);
		break;
	case OBLFW_HWTIME_ACTION_REG:
		*(volatile uint32_t *)action->reg.address = action->reg.value;
		break;
	case OBLFW_HWTIME_ACTION_CALL:
		key = irq_lock();
		action->call.run(action->call.user);
		irq_unlock(key);
		break;
	case OBLFW_HWTIME_ACTION_NONE:
	default:
		break;
	}
}
