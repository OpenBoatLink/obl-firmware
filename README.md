# obl-firmware

obl-firmware is the firmware of every [OpenBoatLink (OBL)](https://github.com/OpenBoatLink/OpenBoatLink) device that has a radio: boat trackers, committee nodes, station radios, marks and safety boats. It is written in C on Zephyr. The protocol itself comes from [obl-core](https://github.com/OpenBoatLink/obl-core); the firmware adds what a real device needs around it: radio drivers, exact timing, GNSS, storage, the phone link, screen and button, power and updates.

## Status

Phase 1 (structure, automatic checks, CI) is done. Phase 2 (boards and flash map) has begun: the first image starts on a Wio Tracker L1 (25 December 2026). There is no radio, no GNSS and no protocol on a board yet.

What exists today:

- the west manifest `west.yml`, which pins Zephyr v4.5.1 and `obl-core` to exact commits, and the Zephyr module description of this repository;
- a first application in `app/` that prints its versions, the board, its abilities and roles, checks the external flash and blinks;
- the board abilities (`subsys/caps`): a role that the hardware of a board cannot carry stops the build;
- the Wio Tracker L1 as an extension of Zephyr's own board, on its factory bootloader, and settings for our own MCUboot, so far only built to prove that it fits;
- a minimal board definition for the T-Beam 1W (chip, flash, serial console, one LED);
- the layout check (`tools/lint/layout.py`, rules F001 to F017), the size check (`tools/footprint/measure.py`), the manifest check and the setup check, each with tests;
- the CI workflow `.github/workflows/ci.yml` and the dev container `.devcontainer/devcontainer.json`.

While the firmware is developed, the boards keep the bootloader they are sold with. Our own comes in Phase 8.1, and no device is given out before that.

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
| LilyGo T-Beam 1W with LR2021, also sold as 1W2 | ESP32-S3 | LR2021 with power amplifier | Board definition in this repository |
| `native_sim` | PC | simulated | Tests without hardware |

The board's hardware decides which roles it may play: a time pulse, a power amplifier, a USB link and enough flash.

## How the firmware works

- **Events in, actions out.** Hardware events (time pulse, fix, packet, command) go to `obl-core` through one queue. `obl-core` returns actions, such as "send these bytes at that time", and the firmware carries them out. The firmware makes no protocol decisions.
- **Hardware does the microseconds.** A packet must leave within ±5 µs of its slot. The time pulse is captured by a hardware timer, and a hardware compare starts the transmission. Threads and the kernel clock are never in that path.
- **Own radio drivers.** Zephyr's LoRa interface cannot send at an exact time or time-stamp a received packet, and it has no LR2021 driver. The drivers in this repository are built around Semtech's own command layers.
- **Own bootloader.** Every device that is given out runs this project's MCUboot build. It starts only signed images and returns to the old image when a new one does not confirm itself. An update starts only on a command from the phone and never while the boat is racing.

## Folders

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

This is the target tree. The folders that exist today, and the purpose of each, are generated into [docs/architecture.md](docs/architecture.md) from `tools/lint/layout.toml`; a folder appears in the repository when the code that fills it is written.

Each folder may use only the folders below it. A script checks this on every commit, and every build reports its flash and RAM use per board and role and fails above its budget. The full structure is in [.planning/ARCHITECTURE.md](.planning/ARCHITECTURE.md).

## Build

Board builds and flashing run directly on your PC, on any operating system, with Zephyr SDK 1.0.1. Only `native_sim` and the tests need Linux or the container: `.devcontainer/` describes a container with the same image as CI (on Linux it is optional), so the PC and CI have the same versions. The container mounts the folder above the repository as `ws`, so the repository must lie in `ws/obl-firmware` (the layout that `west init` creates); git trusts only that folder.

Install `west` first (`pip install west`; the check tools need Python 3.11 or newer and use the standard library only). Then set up the workspace:

<!-- BEGIN SETUP -->
```sh
west init -m https://github.com/OpenBoatLink/obl-firmware --mr dev ws
cd ws
west update
west packages pip --install
west sdk install --version 1.0.1
```
<!-- END SETUP -->

`west update` fetches every pinned source: Zephyr v4.5.1, the allow-listed Zephyr modules and `obl-core`, each at the exact commit named in `west.yml`. The repository itself lies in `ws/obl-firmware`.

CI runs the same steps. Where it differs, it says so: it has the checkout already, so it uses `west init -l` instead of `west init -m`, and the container image carries the Python requirements and the SDK, so it has no pip and no SDK step. `tools/lint/setup_check.py` fails when the README, the workflow and the container description drift apart.

Build the application for a target, from the folder `ws`:

```sh
west build -p always --sysbuild -b wio_tracker_l1/nrf52840/obl obl-firmware/app
west build -p always --sysbuild -b t_beam_1w/esp32s3/procpu obl-firmware/app
west build -p always --sysbuild -b wio_tracker_l2/esp32s3/procpu obl-firmware/app
west build -p always --sysbuild -b native_sim/native/64 obl-firmware/app
```

`native_sim` runs on Linux or in the container: `build/app/zephyr/zephyr.exe` prints the versions, the board, its abilities and its roles every 5 seconds; stop it with Ctrl-C. How a board is flashed over USB is in [docs/flashing.md](docs/flashing.md).

The size check reads the build log of a board and fails above the limit of that board in `tools/footprint/budgets.toml`:

```sh
west build -p always --sysbuild -b wio_tracker_l1/nrf52840/obl obl-firmware/app > build.log 2>&1
python obl-firmware/tools/footprint/measure.py --log build.log --board wio_tracker_l1/nrf52840/obl --image app
```

The checks run from the repository folder `ws/obl-firmware`:

```sh
python tools/lint/layout.py
python tools/lint/gen_architecture.py --check
python tools/lint/manifest_check.py
python tools/lint/setup_check.py
python -m unittest discover -s tests/layout -t tests/layout
python -m unittest discover -s tools/footprint -t tools/footprint
```

After `west update`, `python tools/lint/manifest_check.py --workspace ..` also compares every project named in `west.yml` (Zephyr and `obl-core`) with its pin. The allow-listed Zephyr modules take the pins of Zephyr's own manifest and are not compared.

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
