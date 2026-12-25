/* SPDX-License-Identifier: Apache-2.0 */
/*
 * Simulated clock. local = local0 + (true - true0) * (1 + ppb / 10^9); the pair
 * (true0, local0) moves when the rate changes, so the clock never jumps.
 */
#define DT_DRV_COMPAT obl_hwtime_sim

#include <errno.h>
#include <zephyr/kernel.h>
#include <oblfw/hwtime.h>
#include <oblfw/hwtime_sim.h>

#define PPB INT64_C(1000000000)

struct capture {
	oblfw_hwtime_cb_t cb;
	void *user;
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

struct sim_data {
	uint64_t true0_us;
	uint64_t local0_us;
	int32_t ppb;
	struct capture capture[OBLFW_HWTIME_CAPTURE_COUNT];
	struct compare compare[OBLFW_HWTIME_COMPARE_COUNT];
	struct oblfw_hwtime_sim_fired fired[OBLFW_HWTIME_SIM_FIRED_MAX];
	uint32_t fired_count;
};

uint64_t oblfw_hwtime_sim_true_us(void)
{
	return k_ticks_to_us_floor64((uint64_t)k_uptime_ticks());
}

uint64_t oblfw_hwtime_sim_local_at(const struct device *dev, uint64_t true_us)
{
	const struct sim_data *data = dev->data;
	const int64_t d = (int64_t)(true_us - data->true0_us);

	/* In two parts, so that days at a large rate error stay inside 64 bits. */
	return data->local0_us + (uint64_t)(d + (d / PPB) * data->ppb + ((d % PPB) * data->ppb) / PPB);
}

/* The first true time at which the clock shows at least local_us. */
static uint64_t true_at(const struct device *dev, uint64_t local_us)
{
	const struct sim_data *data = dev->data;
	uint64_t t = data->true0_us + (local_us - data->local0_us);

	/* The rate error is small, so each round leaves a far smaller rest. */
	for (int i = 0; i < 4; i++) {
		t += local_us - oblfw_hwtime_sim_local_at(dev, t);
	}
	while (oblfw_hwtime_sim_local_at(dev, t) < local_us) {
		t++;
	}
	return t;
}

static uint64_t sim_now_us(const struct device *dev)
{
	const unsigned int key = irq_lock();
	const uint64_t now = oblfw_hwtime_sim_local_at(dev, oblfw_hwtime_sim_true_us());

	irq_unlock(key);
	return now;
}

void oblfw_hwtime_sim_rate_error_set(const struct device *dev, int32_t ppb)
{
	struct sim_data *data = dev->data;
	const unsigned int key = irq_lock();
	const uint64_t now = oblfw_hwtime_sim_true_us();

	data->local0_us = oblfw_hwtime_sim_local_at(dev, now);
	data->true0_us = now;
	data->ppb = ppb;
	irq_unlock(key);
}

static int sim_capture_start(const struct device *dev, uint8_t ch, oblfw_hwtime_cb_t cb, void *user)
{
	struct sim_data *data = dev->data;
	const unsigned int key = irq_lock();

	data->capture[ch] = (struct capture){.cb = cb, .user = user};
	irq_unlock(key);
	return 0;
}

int oblfw_hwtime_sim_edge(const struct device *dev, uint8_t ch, uint64_t true_us)
{
	const struct sim_data *data = dev->data;
	unsigned int key;
	int ret = 0;

	if (ch >= OBLFW_HWTIME_CAPTURE_COUNT || true_us > oblfw_hwtime_sim_true_us() ||
	    true_us < data->true0_us) {
		return -EINVAL;
	}
	key = irq_lock();
	if (data->capture[ch].cb != NULL) {
		data->capture[ch].cb(dev, ch, oblfw_hwtime_sim_local_at(dev, true_us),
				     data->capture[ch].user);
	} else {
		ret = -EAGAIN;
	}
	irq_unlock(key);
	return ret;
}

static void compare_expired(struct k_timer *timer)
{
	struct compare *cmp = CONTAINER_OF(timer, struct compare, timer);
	struct sim_data *data = cmp->dev->data;
	const uint8_t ch = (uint8_t)(cmp - data->compare);
	struct oblfw_hwtime_sim_fired *fired;

	if (!cmp->armed) {
		return;
	}
	cmp->armed = false;
	oblfw_hwtime_action_run(&cmp->action);
	fired = &data->fired[data->fired_count % OBLFW_HWTIME_SIM_FIRED_MAX];
	*fired = (struct oblfw_hwtime_sim_fired){
		.ch = ch,
		.type = cmp->action.type,
		.at_us = cmp->at_us,
		.true_us = oblfw_hwtime_sim_true_us(),
	};
	data->fired_count++;
	if (cmp->cb != NULL) {
		cmp->cb(cmp->dev, ch, cmp->at_us, cmp->user);
	}
}

static int sim_compare_cancel(const struct device *dev, uint8_t ch)
{
	struct sim_data *data = dev->data;
	const unsigned int key = irq_lock();

	data->compare[ch].armed = false;
	k_timer_stop(&data->compare[ch].timer);
	irq_unlock(key);
	return 0;
}

static int sim_compare_set(const struct device *dev, uint8_t ch, uint64_t at_us, oblfw_hwtime_cb_t cb,
			   void *user)
{
	struct sim_data *data = dev->data;
	struct compare *cmp = &data->compare[ch];
	const unsigned int key = irq_lock();
	int ret = 0;

	cmp->armed = false;
	k_timer_stop(&cmp->timer);
	if (at_us <= sim_now_us(dev)) {
		ret = -ETIME;
	} else {
		cmp->at_us = at_us;
		cmp->cb = cb;
		cmp->user = user;
		cmp->armed = true;
		k_timer_start(&cmp->timer, K_TIMEOUT_ABS_US(true_at(dev, at_us)), K_NO_WAIT);
	}
	irq_unlock(key);
	return ret;
}

static int sim_compare_action_set(const struct device *dev, uint8_t ch,
				  const struct oblfw_hwtime_action *action)
{
	struct sim_data *data = dev->data;
	const unsigned int key = irq_lock();
	int ret = -EBUSY;

	if (!data->compare[ch].armed) {
		data->compare[ch].action = *action;
		ret = 0;
	}
	irq_unlock(key);
	return ret;
}

uint32_t oblfw_hwtime_sim_fired_count(const struct device *dev)
{
	const struct sim_data *data = dev->data;

	return data->fired_count;
}

int oblfw_hwtime_sim_fired_get(const struct device *dev, uint32_t n, struct oblfw_hwtime_sim_fired *out)
{
	const struct sim_data *data = dev->data;
	const unsigned int key = irq_lock();
	int ret = -ENOENT;

	if (n < data->fired_count && data->fired_count - n <= OBLFW_HWTIME_SIM_FIRED_MAX) {
		*out = data->fired[n % OBLFW_HWTIME_SIM_FIRED_MAX];
		ret = 0;
	}
	irq_unlock(key);
	return ret;
}

static int sim_init(const struct device *dev)
{
	struct sim_data *data = dev->data;

	for (size_t i = 0; i < ARRAY_SIZE(data->compare); i++) {
		data->compare[i].dev = dev;
		k_timer_init(&data->compare[i].timer, compare_expired, NULL);
	}
	return 0;
}

static DEVICE_API(oblfw_hwtime, sim_api) = {
	.now_us = sim_now_us,
	.capture_start = sim_capture_start,
	.compare_set = sim_compare_set,
	.compare_cancel = sim_compare_cancel,
	.compare_action_set = sim_compare_action_set,
};

#define SIM_DEFINE(inst)                                                                                      \
	static struct sim_data data_##inst;                                                                  \
	DEVICE_DT_INST_DEFINE(inst, sim_init, NULL, &data_##inst, NULL, POST_KERNEL,                          \
			      CONFIG_KERNEL_INIT_PRIORITY_DEVICE, &sim_api);

DT_INST_FOREACH_STATUS_OKAY(SIM_DEFINE)
