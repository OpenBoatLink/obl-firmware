---
phase: 02-boards-flash-map-and-bootloader
plan: 03
subsystem: boards
tags: [zephyr, esp32s3, sx1262]

provides:
  - "board wio_tracker_l2/esp32s3/procpu (Wio Tracker L2 and L2 Pro), boat role only"
  - "docs/board-wio-tracker-l2.md: source of every pin, list of what is to find on the board"
affects: [02-04, 03-02, 04-02, 07-03]

requirements-completed: []
completed: 2026-12-25
---

# Phase 2 Plan 03 Summary

**The Wio Tracker L2 builds from the maker's documents and shares the flash map of the T-Beam. No image has run on it.**

## Results (25 December 2026, Zephyr v4.5.1, SDK 1.0.1)

| Target | Flash | RAM | Flash map check |
| --- | --- | --- | --- |
| wio_tracker_l2/esp32s3/procpu | 136148 B of 3129344 B | 97708 B | ok |

## What the maker's documents gave beyond the research

- The data sheet of the Wio-S3 module now recommends 3.0 V at DIO3 and shows that DIO2 switches the antenna. So the radio node is complete and not disabled, as the plan foresaw for a known voltage. No driver is built in yet, so nothing transmits.
- "GNSS_RX 18, GNSS_TX 17" does not say from whose side. The research took it as certain that the processor receives on 18. The serial port is therefore switched off in the board file until the direction is seen on the board.
- Still no time pulse in any document.

## Deviations from the plan

- The start time of the radio's oscillator (5 ms) has no source. It is marked as to check on the board.
- The board is named Wio Tracker L2, because the L2 Pro is the same board with housing and battery by the maker's page.

## Not shown

- Nothing about behaviour on the board. BRD-07 also asks for a start and stays open until plan 02-04.
- The CI workflow with its new row has not run: nothing is pushed.
- The build used the local `obl-core` checkout, not the commit pinned in `west.yml`.
