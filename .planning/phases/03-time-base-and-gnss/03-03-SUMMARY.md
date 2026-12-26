---
phase: 03-time-base-and-gnss
plan: 03
subsystem: time
tags: [bench, nrf52840, esp32s3, gnss, l76k]

provides:
  - "measured clock, time path and receiver on the Wio Tracker L1 and the T-Beam 1W"
  - "pull-down on the time pulse inputs"
affects: [04-01, 05-04, 06, 08.1-01]

requirements-completed: [TIME-01, TIME-02, TIME-06, TIME-07]
completed: 2026-12-26
---

# Phase 3 Plan 03 Summary

**Clock, time path and receiver work on the boards. The measurements found one serious fault, which is fixed.** All numbers: `DECISIONS.md`, "Time base measurements".

## Answers to the questions of the research

| # | Result |
| --- | --- |
| H1, H2 | 1000 pulses under load, each within one step of the clock (1 us), on both chips |
| H4 | the offset of the T-Beam did not change in 19 minutes; the check once a second stays |
| H5 | rate, systems, speed, sleep and wake work |
| H6 | bit 1 BeiDou, bit 2 GLONASS |
| H7 | no pulse without a fix, seen after a change of the systems; a covered antenna is not shown |
| H8 | UTC right in 3 of 3 cold starts by command; the wait stays until a start without any supply is measured |
| H9 | message 86 ms (T-Beam) and about 122 ms (Wio) after the pulse |
| H10 | below 5 us after 60 s at a steady temperature, 16 us while warming up; `holdover_drift_ppm` stays |

## Fixed

- The clock driver of the nRF52840 hung the board 268 s after the start.
- The T-Beam counted false edges, because its pulse input had no pull-down.
- `cap log` of the bench program counted false edges as pulses.

## Deviations from the plan

- No wires, no pulse generator, no logic analyser: the pulses of the receivers did the work. Dropped at the owner's suggestion: pulled jumper and added false pulse.
- `s3 offset` for 19 minutes instead of one hour.
- Holdover while warming up only on the Wio.

## To carry on

- 04-01 and every later board test of the clock: run for longer than 5 minutes.
- 05-04: message delay 122 ms (Wio) and 86 ms (T-Beam) as start values.
- Phase 6: receiver messages while the record is written, on the ESP32-S3.
- Phase 8.1: the bootloader feeds a watchdog that is already running.
- Owner: a start of the Wio after hours without battery and cable, then decide on the wait of 750 s.
