---
phase: 03-time-base-and-gnss
plan: 01
subsystem: time
tags: [zephyr, native_sim, gnss, timebase]

provides:
  - "hwtime.h, gnss.h, bus.h, gnss_feed.h: interfaces for Phases 3 to 5"
  - "simulated clock and receiver with faults and track replay; clock from the kernel time"
  - "gnss_feed: names the UTC second of each pulse; docs/timing.md holds the rules"
  - "contract tests that the drivers of 03-02 have to pass"
affects: [03-02, 03-03, 04-01, 05-01, 05-04]

requirements-completed: []
completed: 2026-12-26
---

# Phase 3 Plan 01 Summary

**The time path works from a simulated receiver to the time base of obl-core. No board is involved yet.**

`obl-core` is pinned at 708f5b2a1012 (dev, 25 December 2026, CI green).

## Results (native_sim, crystal error of 15 ppm)

- After four pulses the time is within 5 µs of the truth, the uncertainty is at most 5 µs and HB sending is allowed.
- Cases a to j of the plan pass, also with a UTC wait of 0.
- The synthetic track of 600 rows replays from memory and with `--gnss-track=<file>`.

## Deviations from the plan

- The allowed error of the interval grows by 20 µs for each further second. With a fixed 100 µs a crystal of 20 ppm would be refused from a gap of 6 seconds on, although the plan lets the count go on for 10.
- Edges within 150 ms of another edge are ignored while no second is sure. Otherwise a start inside a pulse could take its end for the pulse, with an error of 100 ms that nobody would see.
- Added: 3 s without a message counts as no fix, so a pulse is not reported when the serial line breaks. A pulse that never came at all is reported as lost.
- Added: `oblfw_gnss_feed_restart`, a counter of refused messages, tests of the track tool, and the test folder `tests/unit/drivers/gnss_sim`.
- The bus reads the clock (`hwtime.h`) to give a time to events without one; the level table in docs/architecture.md says so.

## To carry on

- 03-03 measures the delay of the message. `obl-core` refuses every pulse when the message is more than 0.5 s late and `gnss_delay_us` is not set (05-01), while `gnss_feed` pairs up to 0.9 s.
- `pos_acc_mm` is 0 (unknown): the receiver gives only a dilution value.
- A leap second is not handled: the second jumps by one, and a receiver that cannot say whether it knows UTC waits 750 s again.

## Not shown

- Nothing about the boards: capture hardware, receiver driver and measured jitter come in 03-02 and 03-03.
- The CI workflow with the new tests has not run: nothing is pushed.
