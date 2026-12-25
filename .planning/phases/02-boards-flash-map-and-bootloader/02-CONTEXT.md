# Phase 2: Boards and flash map - Context

**Gathered:** 25 December 2026
**Status:** Ready for planning. Decisions marked [owner] are the owner's; [plan] marks a default chosen while planning, shown to the owner.

Read with: `CONTRACTS.md` (names and calls shared by the phases), `ARCHITECTURE.md`, `DECISIONS.md`.

## Boundary
In: board files, flash maps, one build of MCUboot with the application as a fit check, a hello image that prints identity, checks LED and external flash and blinks. Not in: our bootloader on a board, signing, recovery, bootloader replacement (Phase 8.1); radio, GNSS or display drivers (their devicetree nodes are written, disabled if no driver exists yet), update over Bluetooth (Phase 9).

## Decisions
- **P2-01** [owner] Boards: Wio Tracker L1 (OLED, e-ink), T-Beam 1W with LR2021 (sold as T-Beam 1W2 by the research; one board definition), Wio Tracker L2 Pro, RAK4631 (CI only).
- **P2-02** [owner] MCUboot on every device; second image slot of the Wio Tracker L1 in the external flash; image at most 640 KiB.
- **P2-03** moved to Phase 8.1 (P8.1-02).
- **P2-04** [plan] The L2 Pro board file is written from the maker's documents; a pin that no document confirms is left out and listed as "to find on the board". Its hardware test is a task of its own, so nothing waits for it.
- **P2-05** [plan] First hardware step: look at the T-Beam and write down the model, the marking of the radio module and its frequency band; a difference to the research becomes a board variant.
- **P2-06** [plan] No eFuse is burnt; no secure boot and no flash encryption of the ESP32-S3 in this version.
- **P2-07** [plan] The flash map is a table in `docs/flash-maps.md` generated from or checked against the devicetree, with a partition for settings, one for identity (never erased by a factory reset), one for the confirmed ranges of the record and one for the record in 4 KB units.
- **P2-08, P2-09, P2-10** moved to Phase 8.1 (P8.1-04 to P8.1-06).
- **P2-11** [owner] Up to Phase 8 every board runs on its factory bootloader and is flashed over USB; the ESP32-S3 boards are started directly by the chip, which replaces the start-up code of the factory (a full backup is taken first). Our bootloader comes in Phase 8.1, and no device leaves the bench before it has it.
- **P2-12** [plan] What is fixed now, so that the later change is small: the map of the external flash of the Wio Tracker L1, the addresses of the record, the outbox and the kept RAM, the image limit of 640 KiB, and one build of MCUboot with the application in the final map. Settings and identity move at the replacement, so the test boards are provisioned again.

## Hardware checks carried over
- Phase 1 acceptance item 2: LED and console of the T-Beam.
