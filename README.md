# obl-firmware

obl-firmware is the firmware of every [OpenBoatLink (OBL)](https://github.com/OpenBoatLink/OpenBoatLink) device that has a radio: boat trackers, committee nodes, station radios, marks and safety boats. It is written in C on Zephyr. The protocol itself comes from [obl-core](https://github.com/OpenBoatLink/obl-core); the firmware adds what a real device needs around it: radio drivers, exact timing, GNSS, storage, the phone link, screen and button, power and updates.

## Status

The planning is done (20 December 2026). No firmware code exists yet.

Phase 1 of 11 comes next. It builds the folder structure, the version pins, the automatic checks and CI, so that all later code is organised from the first commit. The folders `boards/`, `drivers/`, `lib/` and `src/` that exist today are placeholders of an earlier layout; Phase 1 replaces them.

## Devices

One application serves all devices. The role is chosen on the device, among the roles its board allows.

| Role | What it does |
|---|---|
| Boat tracker | Sends the boat's track, records it on board, joins a regatta through the phone or on the device |
| Committee node | Runs the committee's radio; without its own internet link it keeps its records in flash and passes them to a phone over Bluetooth |
| Station radio | Passes everything it hears to its computer over USB |
| Mark | A mark on the water, operated from the phone |
| Safety boat | Boat behaviour plus strong alerts and the bearing to an emergency |

## Boards

| Board | Chip | Radio | Notes |
|---|---|---|---|
| Seeed Wio Tracker L1, OLED and e-ink | nRF52840 | SX1262 | Zephyr's own board, extended here; the GNSS time pulse is added with one wire |
| RAKwireless RAK4631 | nRF52840 | SX1262 | Zephyr's own board; built in CI, not tested on hardware |
| LilyGo T-Beam 1W with LR2021 | ESP32-S3 | LR2021 with power amplifier | Board definition in this repository |
| `native_sim` | PC | simulated | Tests without hardware |

The board's hardware decides which roles it may play: a time pulse, a power amplifier, a USB link and enough flash.

## How the firmware works

- **Events in, actions out.** Hardware events (time pulse, fix, packet, command) go to `obl-core` through one queue. `obl-core` returns actions, such as "send these bytes at that time", and the firmware carries them out. The firmware makes no protocol decisions.
- **Hardware does the microseconds.** A packet must leave within ±5 µs of its slot. The time pulse is captured by a hardware timer, and a hardware compare starts the transmission. Threads and the kernel clock are never in that path.
- **Own radio drivers.** Zephyr's LoRa interface cannot send at an exact time or time-stamp a received packet, and it has no LR2021 driver. The drivers in this repository are built around Semtech's own command layers.
- **Own bootloader.** Every device runs this project's MCUboot build. It starts only signed images and returns to the old image when a new one does not confirm itself. An update starts only on a command from the phone and never while the boat is racing.

## Folders (planned)

| Folder | Purpose |
|---|---|
| `app/` | The application: `main.c`, the settings per board, the bootloader settings. No logic of its own |
| `boards/` | Boards that Zephyr lacks or that OBL changes |
| `dts/bindings/` | Devicetree descriptions of the radio, time, GNSS and board nodes |
| `drivers/` | Radio (SX126x, LR2021, simulated), antenna switch and amplifier, hardware time, GNSS |
| `subsys/` | Services: the link to `obl-core`, radio scheduling, storage, phone and USB links, screen, power, updates, diagnostics |
| `roles/` | One folder per role |
| `lib/` | Plain C without Zephyr, tested on any PC |
| `third_party/` | Code of others, unchanged, each with its licence |
| `tests/` | Unit, contract, scenario and hardware tests, and tests of the layout check |
| `tools/` | The layout check and the size check |

Each folder may use only the folders below it. A script checks this on every commit, and every build reports its flash and RAM use per board and role and fails above its budget. The full structure is in [.planning/ARCHITECTURE.md](.planning/ARCHITECTURE.md).

## Build

The build instructions come with Phase 1. The workspace will be set up with Zephyr's `west` tool, with Zephyr v4.5.1 and `obl-core` pinned to exact versions in `west.yml`.

## Planning

| File | Content |
|---|---|
| [.planning/PROJECT.md](.planning/PROJECT.md) | What the firmware is, its requirements in brief and the key decisions |
| [.planning/REQUIREMENTS.md](.planning/REQUIREMENTS.md) | The requirements of the first version |
| [.planning/ROADMAP.md](.planning/ROADMAP.md) | The 11 phases |
| [.planning/ARCHITECTURE.md](.planning/ARCHITECTURE.md) | Folder structure, layers, timing path and automatic checks |
| [.planning/DECISIONS.md](.planning/DECISIONS.md) | Device decisions, board facts and the list of hardware tests |
| [.planning/research/](.planning/research/) | Research on the software stack, features, architecture and pitfalls |

## License

Apache License 2.0 (see `LICENSE`). Third-party code in `third_party/` keeps its own licence, listed in `THIRD_PARTY.md`.
