# obl-firmware

## What This Is

The firmware of every OpenBoatLink (OBL) device that has a radio: boat trackers, committee nodes, the radio part of stations, and marks and safety boats. It runs on Zephyr and is written in C. The protocol itself comes from `obl-core`; this firmware supplies what `obl-core` leaves to the platform: radio and GNSS drivers, exact timing, storage, the phone link, display, button, power and updates.

## Core Value

Every OBL device carries out what `obl-core` decides at the exact moment it asks for, on every supported board, and keeps tracking without a phone.

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] One repository and one Zephyr application for all roles: boat, committee, station, mark and safety boat. Code that roles share lives in common folders; code that only one role needs lives in that role's folder
- [ ] The role is chosen on the device, among the roles its board can play. The board's hardware decides which roles those are (time pulse, power amplifier, USB link, flash size); build options leave out roles a board never plays
- [ ] Whether all roles fit into the flash of the smallest board is measured on every build, not assumed
- [ ] Boards: Seeed Wio Tracker L1 (OLED and e-ink), LilyGo T-Beam 1W LR2021, RAK4631 (built in CI only, no hardware tests), and Zephyr's `native_sim` on a PC with a simulated radio
- [ ] Own radio drivers for the SX126x and LR2021 families: HB (2-GFSK) and LoRa, sending and listening at an exact time
- [ ] GNSS with time pulse where the board has one; the Wio Tracker L1 gets it through one added wire. A board without a time pulse derives its time from received packets
- [ ] `obl-core` comes in as a pinned dependency through its Zephyr module; the firmware turns hardware events into `obl-core` events and carries out its actions, and implements its port interfaces (crypto, keystore, random, storage)
- [ ] On-board recording in flash, within a storage budget per board
- [ ] Phone link over Bluetooth Low Energy; a device joins a regatta through the phone or by actions on the device itself. A committee node without its own internet link (such as the Wio Tracker L1) keeps its records in flash and passes them over Bluetooth to the phone app, which acts as the server or passes them on to a shore server
- [ ] A small screen (OLED or e-ink) or a few LEDs, and a button
- [ ] Power management, including a long-race mode for LoRa-only tier 3 devices
- [ ] Crew actions on the device with a cancel countdown (assistance request, retirement), and bearing and distance to an emergency for safety boats
- [ ] A radio test in service mode, and read-out of the on-board record by a club station at the slipway
- [ ] Every device runs this project's own bootloader instead of the one it is sold with. Updates over the air: signed images, return to the old image if the new one does not start, only on a command from the phone (a station also by cable from its computer), refused while the boat is racing. The bootloader is built on MCUboot
- [ ] Station role: everything the radio hears goes over USB to the station program of `obl-shore`, in its record format
- [ ] Every device shows its OBL address as a barcode or QR code, on a label or on its screen
- [ ] Every board builds automatically; tests run without hardware on `native_sim` and, for timing and radio, on the boards
- [ ] The code layout is checked automatically: shared code names no board, and each part uses only the parts it may use

### Out of Scope

- Protocol logic: packets, slots, timing decisions, settings, security — `obl-core`
- Station and server programs on Linux, Fleet API, sailing area agenda — `obl-shore`
- Race logic: passages, ranking, scoring — `obl-ranking`
- The phone app — its own project; this firmware offers the device side of the phone link
- PlatformIO and Arduino builds — Zephyr is the first target; another build can be added later, because `obl-core` is platform agnostic
- Hardware design (circuit boards, cases, antennas)

## Context

- `obl-core` is the C99 reference library of the protocol. Its phase 1 (structure) is done; protocol code starts in its phase 2. It never touches hardware: it receives events (time, fix, packet, command) and returns actions (send these bytes at that time, listen there). Its `docs/porting.md` lists which of its layers each kind of device needs.
- `obl-shore` defines how a station works: a microcontroller with the radio passes records over USB to a Linux computer, in the same record format that runs to the server.
- Specification: the firmware is based on v0.7.1, the draft text of 20 December 2026 kept outside this repository: v0.7 with the amendments listed in `obl-core` applied, proposed ones marked. HB: 2-GFSK at 300 kbit/s in 1 ms slots. LoRa: SF7, 250 kHz. A device sends within ±5 µs of its slot, a tier 3 device that sends only LoRa within ±0.7 ms.
- `.planning/DECISIONS.md` holds what was decided for devices from 17 to 19 December 2026, the proposals not yet decided, the facts of the Wio Tracker L1 (with the time pulse wire added on 20 December 2026) and a list of things to test on hardware. It stays the place for device decisions.
- Zephyr's LoRa interface has GFSK since Zephyr 4.5, but no sending at an exact time, no receive time stamp and no LR2021 driver, so the radio drivers are this project's own code. Semtech's C drivers for SX126x and LR20xx and its Zephyr module are under the Clear BSD licence, which is permissive but grants no patent rights (research of 20 December 2026).
- An earlier radio test program, not part of this repository, exchanged HB and LoRa packets between a T-Beam 1W LR2021 and a Wio Tracker L1 with the v0.7 radio settings. It is a reference for the drivers, not the start of this firmware.
- `.planning/ARCHITECTURE.md` holds the proposed folder structure, layers, layout check and size check (20 December 2026); Phase 1 builds it.
- The current `README.md` still describes a PlatformIO layout (`board.ini`, `extra_configs`); it is rewritten when the structure is built.

## Constraints

- **Language**: C, as Zephyr builds it — the same language as `obl-core` and Zephyr, no glue code
- **Build**: Zephyr with west; `obl-core` and Zephyr are pinned by version in the west manifest
- **Timing**: the send instant within ±5 µs on boards with HB, ±0.7 ms for tier 3 — set by the specification
- **Memory**: the smallest board decides what fits; a complete `obl-core` node is sized for 256 KB flash and 64 KB RAM
- **Licence**: Apache 2.0; no code from projects under other licences
- **Content**: the repository names no particular sailing area, place, race or person, and nothing about a developer's computer
- **Branches**: only `dev` and `main`

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Zephyr is the first firmware target; `obl-core` comes in through its Zephyr module | Supports nRF, STM32 and ESP32; nothing was built yet (19 December 2026) | ✓ Decided |
| Radio drivers are own code | Zephyr's LoRa interface has no sending at an exact time, no receive time stamp and no LR2021 driver (19 December 2026; reason corrected 20 December 2026, Zephyr 4.5 has GFSK) | ✓ Decided |
| The firmware is written in C | Same language as `obl-core` and Zephyr (20 December 2026) | ✓ Decided |
| One application for all roles, with shared and role folders | The roles share most of their code (20 December 2026) | ✓ Decided |
| The role is chosen on the device, among the roles the board can play | One image per board; a module can change role without reflashing; boards without a needed feature are limited to some roles (20 December 2026) | ✓ Decided |
| First boards: Wio Tracker L1, T-Beam 1W LR2021, RAK4631, `native_sim` | Test boards at hand, a common board with Zephyr support, and tests without hardware (20 December 2026) | ✓ Decided |
| Every device runs this project's own bootloader, with updates over the air, replacing the factory one | One update path for all devices, with signed images and return to the old image (20 December 2026) | ✓ Decided |
| The bootloader is built on MCUboot | Apache 2.0, maintained with Zephyr, already safe against power cuts during an update (20 December 2026) | ✓ Decided |
| A station radio can also be updated by cable from its computer | A station has no phone of its own (20 December 2026) | ✓ Decided |
| First version also has long-race mode, crew actions, a radio test mode and slipway read-out | Chosen when the requirements were scoped (20 December 2026) | ✓ Decided |
| The Wio Tracker L1 gets its GNSS time pulse through one added wire; its board files describe it with that wire | The board has none as sold; with it the device keeps its own exact time (20 December 2026) | ✓ Decided |
| A committee node without internet keeps its records in flash or passes them over Bluetooth to the phone app, which acts as the server or bridges to a shore server | The Wio Tracker L1 has no Wi-Fi or mobile network; the phone has (20 December 2026) | ✓ Decided |
| The roadmap reaches complete devices; protocol phases wait for `obl-core` | Drivers and structure first, the protocol when `obl-core` delivers it (20 December 2026) | ✓ Decided |
| Based on specification v0.7.1; `west.yml` pins an exact `obl-core` commit until `obl-core` tags its first release for v0.7.1 | The amendments of v0.7.1 change fields the firmware records and sends; no release of `obl-core` exists yet (20 December 2026) | ✓ Decided |
| RAK4631 built in CI only, no hardware tests | No board at hand; the build keeps the code portable to a second nRF52840 board at almost no cost (20 December 2026) | ✓ Decided |
| On the Wio Tracker L1 the second image copy for updates lies in the external flash; an image stays under about 640 KB | The internal 1 MB holds the bootloader and the running image; each KB of image in the external 2 MB takes a KB from the track, and 640 KB leaves five days at one fix every 5 s (20 December 2026) | ✓ Decided |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-12-20 after initialization*
