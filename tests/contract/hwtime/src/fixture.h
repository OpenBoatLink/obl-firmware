/* SPDX-License-Identifier: Apache-2.0 */
/* What the contract test needs to know about one clock driver. */
#ifndef FIXTURE_H_
#define FIXTURE_H_

#include <stdint.h>

/* A compare may be this late. */
extern const uint32_t fixture_late_us;
/* Whether the radio input exists. */
extern const int fixture_has_radio_input;

/* One rising edge on the pulse input, now. */
void fixture_edge(void);

#endif /* FIXTURE_H_ */
