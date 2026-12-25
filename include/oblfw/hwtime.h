/* SPDX-License-Identifier: Apache-2.0 */
/*
 * The clock of the device: 64-bit microseconds that never go backwards, the
 * time of an edge on a pin, and an action at a given time.
 */
#ifndef OBLFW_HWTIME_H_
#define OBLFW_HWTIME_H_

#include <stdint.h>
#include <zephyr/device.h>
#include <zephyr/drivers/gpio.h>

/* Inputs whose edges are timed. */
#define OBLFW_HWTIME_CAPTURE_PPS   0u /* time pulse of the receiver */
#define OBLFW_HWTIME_CAPTURE_RADIO 1u /* interrupt pin of the radio */
#define OBLFW_HWTIME_CAPTURE_COUNT 2u

/* Compare channels. */
#define OBLFW_HWTIME_COMPARE_TX    0u /* the send instant */
#define OBLFW_HWTIME_COMPARE_AUX   1u /* a second action, such as the start of listening */
#define OBLFW_HWTIME_COMPARE_COUNT 2u

/*
 * Runs in interrupt context: copy and post, nothing else. at_us is the time of
 * the edge, or the time that was set for the compare.
 */
typedef void (*oblfw_hwtime_cb_t)(const struct device *dev, uint8_t ch, uint64_t at_us, void *user);

/* What happens exactly at the compare, before its callback. */
enum oblfw_hwtime_action_type {
	OBLFW_HWTIME_ACTION_NONE = 0,
	OBLFW_HWTIME_ACTION_PIN,  /* set a pin to a logical level */
	OBLFW_HWTIME_ACTION_REG,  /* write a 32-bit register */
	OBLFW_HWTIME_ACTION_CALL, /* run a function with interrupts blocked: registers only, no kernel call */
};

struct oblfw_hwtime_action {
	enum oblfw_hwtime_action_type type;
	union {
		struct {
			struct gpio_dt_spec gpio;
			uint8_t level;
		} pin;
		struct {
			uintptr_t address;
			uint32_t value;
		} reg;
		struct {
			void (*run)(void *user);
			void *user;
		} call;
	};
};

/* For drivers. The functions below check the arguments first. */
__subsystem struct oblfw_hwtime_driver_api {
	uint64_t (*now_us)(const struct device *dev);
	int (*capture_start)(const struct device *dev, uint8_t ch, oblfw_hwtime_cb_t cb, void *user);
	int (*compare_set)(const struct device *dev, uint8_t ch, uint64_t at_us, oblfw_hwtime_cb_t cb,
			   void *user);
	int (*compare_cancel)(const struct device *dev, uint8_t ch);
	int (*compare_action_set)(const struct device *dev, uint8_t ch,
				  const struct oblfw_hwtime_action *action);
};

/* The time now, in microseconds since the start of the device. */
uint64_t oblfw_hwtime_now_us(const struct device *dev);

/*
 * Report every rising (active) edge of the input. A NULL callback stops it.
 * -ENOTSUP: the board has no such input.
 */
int oblfw_hwtime_capture_start(const struct device *dev, uint8_t ch, oblfw_hwtime_cb_t cb, void *user);

/*
 * Arm the channel once for the time at_us; a time set before is replaced. cb
 * may be NULL. -ETIME: at_us is not in the future, nothing is armed.
 */
int oblfw_hwtime_compare_set(const struct device *dev, uint8_t ch, uint64_t at_us, oblfw_hwtime_cb_t cb,
			     void *user);

/* Disarm the channel. No callback and no action after the return. */
int oblfw_hwtime_compare_cancel(const struct device *dev, uint8_t ch);

/*
 * The action of the channel, kept until it is set again; NULL for none.
 * -EBUSY: the channel is armed.
 */
int oblfw_hwtime_compare_action_set(const struct device *dev, uint8_t ch,
				    const struct oblfw_hwtime_action *action);

/* For drivers without a hardware path: carry out an action in interrupt context. */
void oblfw_hwtime_action_run(const struct oblfw_hwtime_action *action);

#endif /* OBLFW_HWTIME_H_ */
