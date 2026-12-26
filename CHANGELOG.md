# Change log

## 0.1.0 (not released)

Phase 1 puts the structure of the repository in place. No firmware function
exists yet.

- West manifest with exact pins: Zephyr v4.5.1 and `obl-core`, each by full
  commit hash, with the Zephyr modules limited by a name allow-list.
- Zephyr module description of this repository (`zephyr/module.yml`).
- Third-party list (`THIRD_PARTY.md`) with the licence of every fetched part.
- Layout check (`tools/lint/layout.py`) with its 17 rules F001 to F017: include
  direction, board names and symbols, role conditions, plain C, obl-core
  headers, role and driver separation, quoted includes, folders and file
  counts, heap calls, SPDX tags and the licence allow-list, bindings and the
  board node. Every rule has its own test file that shows it fires.
- Generated folder table in `docs/architecture.md`, from the purposes in
  `tools/lint/layout.toml`, with a `--check` mode for CI.
- Size check (`tools/footprint/measure.py`) with the first budgets in
  `budgets.toml`: a build above its flash or RAM limit fails; the limits that
  are not derived yet are marked provisional, each with its reason.
- Manifest drift check (`tools/lint/manifest_check.py`): a text layer for
  `west.yml` (full commit pins only) and a workspace layer that compares every
  project named in `west.yml` with its pin (the allow-listed modules take the
  pins of Zephyr's own manifest and are not compared).
- CI workflow: the checks first, then the empty application for `native_sim`,
  the Wio Tracker L1 and the T-Beam 1W, the two boards with the size check;
  the `native_sim` build also runs and must print its version line. Not run yet.
- Dev container with the same image as CI.
- T-Beam 1W board definition, minimal: chip, flash, serial console, one LED and
  the board node.
- Empty application that prints the firmware, `obl-core` and specification
  versions.
- README setup steps, build and check commands, and a setup check
  (`tools/lint/setup_check.py`) that keeps README, workflow and container
  description equal.
- Wio Tracker L1 as an extension of Zephyr's own board (`wio_tracker_l1/nrf52840/obl`)
  on its factory bootloader, with the final map of the external flash and 4 KiB
  of RAM that survives a reset.
- Board abilities (`subsys/caps`) with the check that a board carries the roles
  it lists.
- First image: versions, board, abilities, roles, reset cause, check of the
  external flash, watchdog, blinking LED; a computer can start the USB mode of
  the factory bootloader without a touch of the board.
- Settings for our own MCUboot, built on request (`SB_CONFIG_BOOTLOADER_MCUBOOT=y`)
  to prove that it fits; it refuses to build without a key or with a public one.
- Time path in the PC simulation: clock (`hwtime.h`), receiver (`gnss.h`), event
  queue (`bus.h`) and `gnss_feed`, which names the UTC second of each time pulse
  (`docs/timing.md`). Simulated clock and receiver with faults and track replay,
  a clock from the kernel time, and contract tests for the drivers to come.
- Clock drivers for the nRF52840 and the ESP32-S3: edges stored by the hardware,
  actions at a given time. The time pulse pin is now named on the clock node.
- Driver for the L76K receiver, which finds the receiver, sets it up and starts
  over after a silence.
- The application starts the time path on boards that have both, and prints its state.
- Bench program for clock and receiver (`tests/hil/time`). Clock, receiver and time
  path are measured on the Wio Tracker L1 and the T-Beam 1W.
- Fixed: the clock of the nRF52840 hung the board 268 s after the start.
- Fixed: false edges on the time pulse input of the T-Beam 1W; every pulse input has
  a pull-down now.
