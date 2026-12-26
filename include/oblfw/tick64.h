/* SPDX-License-Identifier: Apache-2.0 */
/* The 64-bit value of a hardware counter that has only 32 bits. */
#ifndef OBLFW_TICK64_H_
#define OBLFW_TICK64_H_

#include <stdint.h>

/*
 * count is a value of the counter, less than 2^31 steps before or after the
 * known 64-bit value ref. The caller takes a new ref at least once in 2^31
 * steps. A value before step 0 is not possible.
 */
uint64_t oblfw_tick64_extend(uint64_t ref, uint32_t count);

#endif /* OBLFW_TICK64_H_ */
