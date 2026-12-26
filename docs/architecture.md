# Architecture of obl-firmware

This document is for a contributor who has only this repository. It describes
the structure the firmware is built to. Folders appear in the repository when
the code that fills them is written, so the table at the end lists what exists
today and this text describes where each part belongs.

## What the firmware is

obl-firmware is the device firmware of OpenBoatLink: boat trackers, committee
nodes, station radios, marks and safety boats. It is built on Zephyr, with one
Zephyr module that holds all code and one thin application that selects it.

- The repository is a west manifest repository and a Zephyr module at the same
  time. `west.yml` pins Zephyr and `obl-core` to exact versions.
- `app/` holds only `main.c`, the per-board overlays and the image settings.
- Hardware facts (pins, chips, the time pulse wire, calibration times) live in
  devicetree. Nothing else knows a board.
- Protocol logic lives in `obl-core`. The firmware is the glue between its
  events and actions and the hardware.

## Layers

Each folder may include only the folders below it. A script checks this on
every commit.

| Level | Folder | May include |
|-------|--------|-------------|
| 0 | `lib/`, `third_party/` | the C library and its own folder; no Zephyr and no `obl-core` header |
| 1 | `drivers/<kind>/<family>/` | Zephyr, driver interfaces, level 0, its own folder |
| 2 | `subsys/bus/` | Zephyr kernel headers, level 0, the clock `hwtime.h` |
| 3 | `subsys/<service>/` | Zephyr, level 0, `bus`, public driver headers; no `obl-core` |
| 4 | `subsys/engine`, `ports`, `caps` | level 3 through public headers, `obl-core` |
| 5 | `subsys/role/` | `engine`, `bus`, public headers of level 3 |
| 6 | `roles/<x>/` | `role`, `engine`, `bus`, public service headers, `obl-core`; no driver, no other role |
| 7 | `app/` | every public header |

Further rules: one public header per component in `include/oblfw/`; a quoted
include never leaves its own folder; services talk to the engine only by
posting events to the bus queue.

## Rules of the code

- No heap in our folders: queues, stacks and buffers are static.
- No board name and no board, chip or architecture `#ifdef` in shared code.
  Chip-specific code is a separate file chosen by CMake.
- No `#ifdef` on roles. CMake chooses the role files.
- No firmware code decides message types, slots or race state; `obl-core` does.
- In the alarm interrupt: no kernel call, no logging, no Zephyr SPI call.
- Logs never contain positions. Signing keys are never in the repository.
- Every own source file carries `SPDX-License-Identifier: Apache-2.0`.
  Third-party code is kept unchanged in `third_party/` with its licence.

## Boundary with obl-core

`obl-core` takes events in and gives actions out. The firmware turns bus events
into core events, and core actions into radio jobs, store writes and status
changes.

- Only `subsys/engine`, `subsys/ports`, `subsys/caps` and the role folders
  include `obl-core` headers.
- The four core ports (crypto, keystore, random, storage) are one file each in
  `subsys/ports/`.
- Every event carries the device's own 64-bit microsecond count, and every
  action says "at" that count. The firmware never converts to UTC.
- The engine never waits on hardware, flash or a link, and it is the only
  writer of the state snapshot.

## Checks

Run both from the repository root (the command is `python3` on Linux):

    python tools/lint/layout.py
    python tools/lint/gen_architecture.py --check

`layout.py` reads `tools/lint/layout.toml`, the one table of folders, and
prints `<RULE> <path>: <message>`. It exits 0 when clean, 1 on findings and 2
when it cannot run. `--list-rules` prints the rules it implements. A test for
each rule proves that the rule fires; run them with:

    python -B -m unittest discover -s tests/layout -t tests/layout

`gen_architecture.py` writes the table below from the `purpose` fields of
`layout.toml`; with `--check` it writes nothing and exits 1 when the table is
outdated. The check tools need Python 3.11 or newer and use the standard
library only.

## Folders

The table is generated from `tools/lint/layout.toml` and must not be edited by
hand. Change a purpose in `layout.toml` and run `python tools/lint/gen_architecture.py`.

<!-- BEGIN GENERATED: folders (tools/lint/gen_architecture.py) -->

| Folder | Purpose |
| --- | --- |
| `.` | Repository root: licence, readme and git settings. |
| `.devcontainer` | The container description with the same image as CI. |
| `.github/workflows` | The CI workflow: checks first, then the board builds with the size check. |
| `app` | The thin application: one image per board, no logic of its own. |
| `app/boards` | One overlay per board that Zephyr defines and OBL does not change: what OBL does with that board. |
| `app/src` | Source of the application. |
| `boards/lilygo/t_beam_1w` | The T-Beam 1W board with LR2021 (also sold as 1W2), ESP32-S3: pins, supplies, roles. |
| `boards/seeed/wio_tracker_l1` | Variants of Zephyr's own Wio Tracker L1: flash map, clock, time pulse wire, receiver, roles. |
| `boards/seeed/wio_tracker_l2` | The Wio Tracker L2 and L2 Pro board, ESP32-S3 with SX1262: pins from the maker's documents, boat role only. |
| `docs` | Hand-written architecture text with the generated folder table. |
| `drivers` | Hardware drivers, one folder per kind. |
| `drivers/gnss` | Build files of the receiver drivers. |
| `drivers/gnss/common` | The calls of gnss.h, the same for every receiver driver. |
| `drivers/gnss/l76k` | The L76K receiver: finds it, sets it up at every start and again after a silence. |
| `drivers/gnss/sim` | Simulated receiver with time pulse, faults and track replay, for tests. |
| `drivers/hwtime` | Build files of the clock drivers. |
| `drivers/hwtime/common` | The calls of hwtime.h, the same for every clock driver. |
| `drivers/hwtime/esp32s3` | Clock of the ESP32-S3: the capture unit for edges and two timers for actions. |
| `drivers/hwtime/nrf` | Clock of the nRF52840: a timer that stores edges and sets pins without the processor. |
| `drivers/hwtime/sim` | Simulated clock with a rate error, for tests. |
| `drivers/hwtime/soft` | Clock from the kernel time and pin interrupts, for boards without a time pulse. |
| `dts/bindings` | OBL devicetree bindings and the vendor prefix list. |
| `dts/bindings/board` | Binding of the obl_board node, the role list of a board. |
| `dts/bindings/gnss` | Bindings of the receivers. |
| `dts/bindings/time` | Bindings of the clocks. |
| `dts/oblfw` | Flash maps and the RAM that survives a reset, one file per chip and layout. |
| `include/oblfw` | Public headers, one per component; the only headers other folders may include. |
| `lib` | Build files of the plain C parts, which know nothing of Zephyr. |
| `lib/tick64` | The 64-bit value of a 32-bit hardware counter. |
| `subsys` | Services and glue, one folder per component. |
| `subsys/bus` | The one event queue from the services to the engine, and the order of its events. |
| `subsys/caps` | What the board can do, which roles it may play, and the versions of the image. |
| `subsys/gnss_feed` | Names the UTC second of each time pulse; posts pulses, positions and the state of the pulse. |
| `sysbuild` | Settings for every build with --sysbuild; builds our MCUboot only on request until Phase 8.1. |
| `sysbuild/mcuboot` | Settings of our MCUboot for every board. |
| `sysbuild/mcuboot/boards` | Settings of our MCUboot per board. |
| `tests/contract/gnss` | Test that every receiver driver passes. |
| `tests/contract/gnss/src` | Source of that test. |
| `tests/contract/hwtime` | Test that every clock driver passes, with one fixture for each. |
| `tests/contract/hwtime/src` | Source of that test and its fixtures. |
| `tests/data/tracks` | Synthetic tracks for the simulated receiver; recorded tracks are never committed. |
| `tests/hil/time` | Bench program for the clock and the receiver of a board, with commands on the USB console. |
| `tests/hil/time/boards` | Test pins and settings of that program per board. |
| `tests/hil/time/src` | Source of that program. |
| `tests/layout` | Shared helpers and guards of the tests that prove the layout check. |
| `tests/layout/rules` | One test file per layout rule, each showing that the rule fires. |
| `tests/unit/drivers/gnss_l76k` | Test of the L76K driver against a model of the receiver. |
| `tests/unit/drivers/gnss_l76k/src` | Source of that test and the model. |
| `tests/unit/drivers/gnss_sim` | Test of the replay of a track by the simulated receiver. |
| `tests/unit/drivers/gnss_sim/src` | Source of that test. |
| `tests/unit/lib/tick64` | Test of the 64-bit counter value. |
| `tests/unit/lib/tick64/src` | Source of that test. |
| `tests/unit/subsys/bus` | Test of the order of the events. |
| `tests/unit/subsys/bus/src` | Source of that test. |
| `tests/unit/subsys/caps` | Test of the board abilities, with the overlays of boards that must not build. |
| `tests/unit/subsys/caps/src` | Source of that test. |
| `tests/unit/subsys/gnss_feed` | Test of the time path from the simulated receiver to the time base of obl-core. |
| `tests/unit/subsys/gnss_feed/src` | Source of that test. |
| `tools/flash` | Check that docs/flash-maps.md, the devicetree of a build and budgets.toml agree, with its tests. |
| `tools/footprint` | Flash and RAM size check of a board build against budgets.toml, with its tests. |
| `tools/lint` | The layout check, its table (layout.toml), and the generator of the folder table in docs/architecture.md. |
| `tools/sim` | Tool that makes tracks for the simulated receiver, with its tests. |
| `zephyr` | The Zephyr module description of this repository. |

<!-- END GENERATED: folders -->
