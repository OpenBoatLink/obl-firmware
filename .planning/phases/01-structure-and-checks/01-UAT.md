---
status: testing
phase: 01-structure-and-checks
source: [01-VERIFICATION.md]
started: 2026-12-20T16:00:00Z
updated: 2026-12-20T16:00:00Z
---

## Current Test

number: 1
name: Push obl-core dev, then obl-firmware dev, and read the first CI run end to end
expected: |
  Job checks and the three build jobs (native_sim, Wio Tracker L1, T-Beam 1W) are green,
  and the job zephyr of obl-core is green. The open assumptions A1, A3, A4, A5, A6, A8, A9
  and A11 are each confirmed or fixed forward. Then STR-03, STR-05 and STR-07 are ticked.
awaiting: user response

## Tests

### 1. Push obl-core dev, then obl-firmware dev, and read the first CI run end to end
expected: Job checks and the three build jobs green; job zephyr of obl-core green; the open assumptions A1, A3, A4, A5, A6, A8, A9 and A11 each confirmed or fixed forward; then STR-03, STR-05 and STR-07 ticked in REQUIREMENTS.md
result: [pending]

### 2. T-Beam 1W hardware: LED on GPIO18 and console over the USB serial port
expected: The LED switches with a high level on GPIO18; the console appears on the USB serial port, or the board file is corrected (the wiring is marked unconfirmed). A first-hardware item for Phase 2, recorded here so it is not lost.
result: [pending]

## Summary

total: 2
passed: 0
issues: 0
pending: 2
skipped: 0
blocked: 0

## Gaps
