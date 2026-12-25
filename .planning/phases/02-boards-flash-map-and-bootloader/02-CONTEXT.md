# Phase 2: Boards, flash map and own bootloader - Context

**Gathered:** 25 December 2026
**Status:** Ready for planning. Decisions marked [owner] are the owner's; [plan] marks a default chosen while planning, shown to the owner.

Read with: `CONTRACTS.md` (names and calls shared by the phases), `ARCHITECTURE.md`, `DECISIONS.md`.

## Boundary
In: board files, flash maps, MCUboot, signing, recovery, bootloader replacement, a hello image that prints identity, blinks and confirms itself. Not in: radio, GNSS or display drivers (their devicetree nodes are written, disabled if no driver exists yet), update over Bluetooth (Phase 9).

## Decisions
- **P2-01** [owner] Boards: Wio Tracker L1 (OLED, e-ink), T-Beam 1W with LR2021 (sold as T-Beam 1W2 by the research; one board definition), Wio Tracker L2 Pro, RAK4631 (CI only).
- **P2-02** [owner] MCUboot on every device; second image slot of the Wio Tracker L1 in the external flash; image at most 640 KiB.
- **P2-03** [owner] A debug probe is available: the factory bootloader is replaced by the probe. The original flash content is saved first, so the way back exists.
- **P2-04** [plan] The L2 Pro board file is written from the maker's documents; a pin that no document confirms is left out and listed as "to find on the board". Its hardware test is a task of its own, so nothing waits for it.
- **P2-05** [plan] First hardware step: look at the T-Beam and write down the model, the marking of the radio module and its frequency band; a difference to the research becomes a board variant.
- **P2-06** [plan] No eFuse is burnt; no secure boot and no flash encryption of the ESP32-S3 in this version.
- **P2-07** [plan] The flash map is a table in `docs/flash-maps.md` generated from or checked against the devicetree, with a partition for settings, one for identity (never erased by a factory reset), one for the confirmed ranges of the record and one for the record in 4 KB units.
- **P2-09** [plan] Downgrade: MCUboot refuses an older version in release builds; developer builds allow it.
- **P2-10** [plan] Recovery on the L2 Pro uses the chip's own download mode (its only button is the strap pin), so holding the button at power-up does not reach our recovery there; the document says so.
- **P2-08** [plan] Keys: a test key of this project signs CI builds; the release key is kept offline; a release build with a test key or with MCUboot's public key stops with an error.

## Hardware checks carried over
- Phase 1 acceptance item 2: LED and console of the T-Beam.
