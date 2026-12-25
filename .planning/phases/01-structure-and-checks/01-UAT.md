---
status: complete
phase: 01-structure-and-checks
source: [01-VERIFICATION.md]
started: 2026-12-20T16:00:00Z
updated: 2026-12-25T06:00:00Z
---

## Current Test

[testing complete]

## Tests

### 1. Push obl-core dev, then obl-firmware dev, and read the first CI run end to end
expected: Job checks and the three build jobs green; job zephyr of obl-core green; the open assumptions A1, A3, A4, A5, A6, A8, A9 and A11 each confirmed or fixed forward; then STR-03, STR-05 and STR-07 ticked in REQUIREMENTS.md
result: passed. obl-firmware run of 21 December 2026: checks and the three builds green on Zephyr v4.5.1, region names of the ESP32-S3 confirmed by the size check; job zephyr of obl-core green on 20 December 2026. Measured: Wio Tracker L1 44928 B flash, 14776 B RAM; T-Beam 1W 119284 B flash, 80152 B RAM

### 2. T-Beam 1W hardware: LED on GPIO18 and console over the USB serial port
expected: The LED switches with a high level on GPIO18; the console appears on the USB serial port, or the board file is corrected (the wiring is marked unconfirmed). A first-hardware item for Phase 2, recorded here so it is not lost.
result: moved to Phase 2 (02-CONTEXT.md, hardware checks carried over)

## Summary

total: 2
passed: 1
issues: 0
pending: 0
skipped: 1
blocked: 0

## Gaps
