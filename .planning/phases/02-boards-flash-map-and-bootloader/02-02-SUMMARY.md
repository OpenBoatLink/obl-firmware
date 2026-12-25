---
phase: 02-boards-flash-map-and-bootloader
plan: 02
subsystem: boards
tags: [zephyr, esp32s3, nrf52840, flash-map, ci]

provides:
  - "complete board t_beam_1w/esp32s3/procpu with the 16 MB flash map, kept RAM and all five roles"
  - "variant wio_tracker_l1/nrf52840/obl_eink; rak4631/nrf52840 with overlay and conf in app/boards"
  - "docs/flash-maps.md and tools/flash/check_map.py: document, devicetree and budgets.toml must agree"
affects: [02-03, 02-04, 04-03, 06-01, 08.1-01, 10-03]

requirements-completed: []
completed: 2026-12-25
---

# Phase 2 Plan 02 Summary

**Every board of the first version except the L2 Pro builds with its flash map, and a check stops a build whose map differs from the written one.**

## Results (25 December 2026, Zephyr v4.5.1, SDK 1.0.1)

| Target | Flash | RAM | Flash map check |
| --- | --- | --- | --- |
| wio_tracker_l1/nrf52840/obl | 53852 B of 655360 B | 15096 B | ok |
| the same with MCUboot (fit check) | 54524 B; MCUboot 71464 B of 131072 B | 15096 B; MCUboot 32184 B | ok, both images |
| wio_tracker_l1/nrf52840/obl_eink | 53852 B of 655360 B | 15096 B | ok |
| t_beam_1w/esp32s3/procpu | 136196 B of 3129344 B | 98256 B | ok |
| rak4631/nrf52840 | 46544 B of 389120 B | 14904 B | ok |

- T-Beam: direct start by the chip (`CONFIG_ESP_SIMPLE_BOOT=y`, address 0). The map file shows 36 bytes in the slow RTC memory, all below 0x50001000, so the kept 4 KiB are free.
- Tests: check_map 15, size check 56, layout 510, caps 8 of 8, boards that must not build 8 of 8. Layout, manifest and setup checks pass.

## Deviations from the plan

- The flash of the T-Beam is measured by the linker region `FLASH`, the whole image, instead of the sum of three code regions, which leaves out the padding between them.
- The rule S006 of setup_check.py, which kept the RAK4631 switched off, is removed with its two tests. S005 already compares the matrix with budgets.toml in both directions.
- check_map.py also refuses partitions that overlap. While a board has its factory bootloader, the size of that bootloader's partition is not compared with the limit of ours.
- The fan of the T-Beam is a second switched supply in the devicetree. The memory card slot has its chip select and no node.
- The amplifier's temperature sensor is an ADC channel only, because its curve is not known.
- The reserve of 16 KiB at the end of slot 0 on the ESP32-S3 is an estimate until Phase 8.1.

## Decided on the same day

A race of five days records one fix every 5 s and one per second near a mark (DECISIONS "Record memory"). `docs/flash-maps.md` gives the hours (these figures left out the positions sent by radio and were corrected later the same day). A race of five days without a break does not fit on the Wio Tracker L1 at that rate.

## Not shown

- None of the new images has run on a board. The pins come from documents until plan 02-04. Marked in the files as to check on the board: polarity of the e-ink reset, offsets of the T-Beam screen, level of its time pulse, curve of its temperature sensor, diode in its battery path.
- The CI workflow with its new rows and steps has not run: nothing is pushed.
- The builds used the local `obl-core` checkout, not the commit pinned in `west.yml`.
- The build of the RAK4631 prints one warning about a debug output (`USE_SEGGER_RTT`) that Zephyr's board file asks for and our manifest does not fetch.
