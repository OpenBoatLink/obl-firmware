---
phase: 02-boards-flash-map-and-bootloader
plan: 01
subsystem: boards
tags: [zephyr, nrf52840, flash-map, caps, mcuboot, sysbuild]

provides:
  - "board target wio_tracker_l1/nrf52840/obl on the factory bootloader; shared wio_tracker_l1_obl_common.dtsi"
  - "dts/oblfw/: factory map and final map of the internal flash, final map of the external flash, 4 KiB of kept RAM"
  - "subsys/caps with include/oblfw/caps.h; a role the board cannot carry stops the build"
  - "app: identity, start check with watchdog, USB touch; sysbuild/ with our MCUboot on request"
affects: [02-02, 02-03, 02-04, 03-02, 05-01, 08.1-01]

requirements-completed: []
completed: 2026-12-25
---

# Phase 2 Plan 01 Summary

**The first image runs on a Wio Tracker L1 (OLED) on its factory bootloader, and our MCUboot fits the final flash map with half of its partition to spare.**

## Results (25 December 2026, Zephyr v4.5.1, SDK 1.0.1)

| What | Result |
| --- | --- |
| Application, Wio Tracker L1 | 53852 B flash of 655360 B, 15096 B RAM, linked at 0x27000 |
| Fit check: MCUboot with swap using offset, ECDSA P-256, recovery over USB | 71464 B of 131072 B, 32184 B RAM |
| Fit check: application in the final slot 0 | 54524 B, signature verifies with the developer key and not with MCUboot's public key |
| Fit build without a key, and with a public key of MCUboot | both stop at our message |
| Unit tests of caps | 8 of 8 (two boards: full and minimal) |
| Boards that must not build | 8 of 8 stop at their own message |
| T-Beam 1W, native_sim | build; native_sim runs |
| On the board | flashed over USB twice, the second time started by the 1200 baud touch of our own image; identity, all expected abilities, "start check: passed" (watchdog runs, both partitions of the external flash read at their first and last word) |

Requirements stay open until plan 02-04 has looked at the boards (LED, kept RAM, the other units).

## Deviations from the plan

- The board name for people is a property `board-name` of `obl_board`: Zephyr gives no access to `model` of the root node.
- `CONFIG_BOOT_MAX_IMG_SECTORS` is not set: MCUboot at this version works it out itself.
- The fit check needs the aliases `mcuboot-button0` and `mcuboot-led0`, so they exist already; the 3 s hold is still Phase 8.1.
- The boards that must not build have a script of their own (`tests/unit/subsys/caps/must_not_build.py`) that also checks the message, with four more cases than planned.
- The T-Beam lists no role until its radio and receiver are described in plan 02-02; before, it listed the boat role without having the parts.
- The USB console of Zephyr takes 64 characters and drops the rest until 1 ms has passed. The image pauses after each short piece. A log or shell over this port in later phases has to deal with the same limit.
- The fit check prints one harmless warning (`MCUBOOT_UPDATE_FOOTER_SIZE`): sysbuild sets it for an application that has no image manager yet.

## Not shown

- The CI workflow with its new steps has not run: nothing is pushed.
- The builds used the local `obl-core` checkout, not the commit pinned in `west.yml`.
- The image swap with the second slot in the external flash: Phase 8.1.
