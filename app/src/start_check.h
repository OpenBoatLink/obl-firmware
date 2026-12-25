/* SPDX-License-Identifier: Apache-2.0 */
#ifndef START_CHECK_H_
#define START_CHECK_H_

/*
 * Starts the hardware watchdog, then checks that the external flash answers
 * and that both of its partitions can be read. Returns NULL when all passed,
 * else the name of the first part that failed.
 */
const char *start_check_run(void);

/* Feeds the watchdog. Call it at least every 10 seconds. */
void start_check_feed(void);

#endif /* START_CHECK_H_ */
