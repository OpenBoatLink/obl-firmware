/* SPDX-License-Identifier: Apache-2.0 */
#ifndef TIME_REPORT_H_
#define TIME_REPORT_H_

/*
 * Until the engine exists nobody takes the events of the time path. This takes
 * and counts them; call it at least once a second.
 */
void time_report_poll(void);

/* One line: the state of the time pulse and the counts. */
void time_report_print(void);

#endif /* TIME_REPORT_H_ */
