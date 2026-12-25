---
phase: 02-boards-flash-map-and-bootloader
plan: 04
subsystem: boards
tags: [bench, nrf52840, esp32s3, retained-ram]

provides:
  - "both Wio Tracker L1 and the T-Beam 1W run the firmware; results in DECISIONS.md, Phase 2 bench results"
  - "kept RAM measured over software, watchdog, button and power-off"
affects: [04-01, 06-02, 08.1-01]

requirements-completed: [BRD-01, BRD-02, BRD-04, BRD-08]
completed: 2026-12-25
---

# Phase 2 Plan 04 Summary

**The two Wio Tracker L1 and the T-Beam start this firmware over USB, print who they are, pass the start check and blink.**

The figures are in DECISIONS.md, "Phase 2 bench results". In short: the T-Beam keeps the reserved RAM completely over a software or watchdog reset; the factory bootloader of the Wio overwrites its last 120 bytes; after a power-off the content reads as invalid.

## Changes that came out of the run

- The image prints "reset: unknown" when Zephyr gives no cause; the line was empty after a reset of the T-Beam over USB.
- 06-02 takes RESTART only from the causes that are sure, because the button and a power-on look the same.
- docs/flashing.md: what to do when a full read of the flash stops, and how to compare a backup.

## Deviations from the plan

- The T-Beam was not read twice. Reads of the whole flash stopped with a transfer error, so each piece of one copy was compared with the checksum computed by the chip.
- The kept RAM was tested on the Wio with the OLED only; both boards have the same bootloader maker and flash map.
- The LEDs of the OLED board and the T-Beam were seen to blink while the test program ran. It drives the same pin through the same board file.

## Open

- Closed after the run: the antenna sockets of the T-Beam, seen from the side of the OLED screen, are left 2.4 GHz and top right LoRa. The stickers ("T-BEAM 1W", "LR2021 830-945MHz") confirm that 1W and 1W2 are one board.
- Reset polarity of the e-ink screen: needs the first screen code.
- Wio Tracker L2 Pro: not there yet (BRD-07).
- Closed after the run: CI is green for all six targets, built with the pinned `obl-core` (25 December 2026).
