# obl-firmware: proposed firmware structure

Status: proposed on 20 December 2026. Basis: the research in `research/` (mainly `ARCHITECTURE.md` and `STACK.md`, with the corrections in `research/SUMMARY.md`), the decisions in `DECISIONS.md` and the structure of `obl-core`. Phase 1 builds this structure and turns sections 2 to 4 into `docs/architecture.md`. Points marked *open* are decided in the phase named next to them.

## 1. The idea in nine rules

1. **One Zephyr module, one thin application.** The repository is a west manifest repository and a Zephyr module at the same time, as in Zephyr's example application. All code lives in the module. `app/` holds only `main.c`, the per-board overlays and the image settings.
2. **Hardware facts live in devicetree. Nothing else knows a board.** Pins, chips, the added time pulse wire, the power amplifier and the calibration times are in `.dts`, `.dtsi` and overlays. Shared code names no board and has no board `#ifdef`.
3. **Every piece of hardware sits behind one small interface**, with one implementation per chip family and one simulated implementation for `native_sim`. Radio: SX126x, LR2021, simulated. Time: nRF, ESP32-S3, software, simulated. GNSS: Zephyr's GNSS interface, with an own driver only where it lacks a feature.
4. **Protocol logic stays in `obl-core`. The firmware is glue.** Events go in, actions come out. Only `subsys/engine`, `subsys/ports`, `subsys/caps` and the role folders include `obl-core` headers.
5. **One thread owns the protocol.** All inputs reach it through one bounded queue. Everything that needs microseconds is done by hardware (capture and compare on a free-running timer), never by threads or the kernel clock.
6. **Roles are plug-ins in one registry.** One folder per role, each registered by itself. The role is chosen on the device among the roles its board allows. Build options leave out roles a board never plays.
7. **Facts are derived, policy is explicit, a mismatch is a build error.** What a board can do is read from its devicetree nodes. Which roles it may play is a short list in one devicetree node. A listed role that the hardware cannot carry stops the build.
8. **Dependencies point one way.** Each folder may include only the folders below it. A script checks this on every commit, as in `obl-core`.
9. **Size is measured, not assumed.** Every build records flash and RAM per board and per set of roles, and fails above its budget.

## 2. Folder structure

```
obl-firmware/
├── README.md  LICENSE  CHANGELOG.md  VERSION  THIRD_PARTY.md
├── west.yml                    manifest: Zephyr v4.5.1 with a name allow-list, obl-core at a pinned version
├── CMakeLists.txt              module entry: adds drivers/, lib/, subsys/, roles/, third_party/
├── Kconfig                     module entry: menu "OBL firmware", sources the Kconfig of each folder
├── zephyr/
│   └── module.yml              module name, depends on obl-core; board_root, dts_root, snippet_root = .
│
├── app/                        THE APPLICATION: one image per board, no logic of its own
│   ├── CMakeLists.txt  prj.conf  Kconfig  VERSION
│   ├── src/main.c              starts the role registry and the engine
│   └── boards/                 one overlay and one conf per board target: what OBL does with that board
│
├── sysbuild/                   MCUBOOT AND SIGNING for every build with --sysbuild, app/ and tests/hil/ alike:
│   ├── Kconfig  CMakeLists.txt hooked in by zephyr/module.yml, so no build needs a file of its own
│   └── mcuboot/                MCUboot settings; the flash map comes from the board
│
├── boards/                     BOARDS ZEPHYR LACKS OR THAT OBL CHANGES (hardware model v2)
│   ├── seeed/wio_tracker_l1/   extension of Zephyr's own board: time pulse wire, e-ink variant, flash map with
│   │                           MCUboot and the second image slot in the flash chip; no copy of Zephyr's files
│   └── lilygo/t_beam_1w/       own board: ESP32-S3, LR2021, power amplifier, power chip, GNSS time pulse
│                               (RAK4631 and native_sim come from Zephyr; app/boards/ adds our overlay)
│
├── dts/bindings/               OUR DEVICETREE BINDINGS, one folder per kind, vendor prefix "obl"
│   ├── board/                  obl,board: the role list of a board
│   ├── radio/                  obl,sx126x  obl,lr2021  obl,radio-sim
│   ├── rffe/                   obl,rffe: antenna switch and power amplifier
│   ├── time/                   obl,hwtime-nrf  obl,hwtime-esp32s3  obl,hwtime-soft  obl,hwtime-sim
│   └── gnss/                   obl,gnss-l76k  obl,gnss-sim
│
├── include/oblfw/              PUBLIC HEADERS, one per component; the only headers other folders may include
│
├── lib/                        PLAIN C: no Zephyr and no obl-core header, tested on any PC
│   └── frame/                  framing of the USB link and of the Bluetooth pipe (frame check, sequence numbers)
│                               (ringlog/ follows only if the record overwrite order cannot be built on FCB: Phase 6)
│
├── third_party/                CODE OF OTHERS, unchanged, each folder with its licence (listed in THIRD_PARTY.md)
│   ├── semtech/sx126x_driver/  command layer of the SX126x family (Clear BSD)
│   ├── semtech/lr20xx_driver/  command layer of the LR2021, with its patch images and work-arounds (Clear BSD)
│   └── qrcodegen/              QR code encoder for the address (MIT)
│
├── drivers/                    ZEPHYR DEVICE DRIVERS: one interface, one folder per chip family
│   ├── radio/
│   │   ├── common/             shared by the families: power tables, packet staging
│   │   ├── sx126x/             our bus layer, state machine and timed send around the vendored command layer
│   │   ├── lr2021/             the same for the LR2021, with the trigger pin for the send instant
│   │   └── sim/                simulated radio for native_sim: packets between processes, scripted replay
│   ├── rffe/                   antenna switch and power amplifier: OFF, RX, TX; power table from devicetree
│   ├── hwtime/                 free-running microsecond counter, hardware capture, hardware compare
│   │   ├── nrf/                nRF52840: TIMER, GPIOTE and PPI through nrfx, no CPU between edge and capture
│   │   ├── esp32s3/            ESP32-S3: MCPWM capture, alarm interrupt in RAM
│   │   ├── soft/               kernel timer and GPIO interrupt, millisecond accuracy (tier 3 without pulse)
│   │   └── sim/                counter from the simulated clock
│   └── gnss/
│       ├── l76k/               receiver commands Zephyr's NMEA driver lacks: rate, constellations, sleep, pulse
│       └── sim/                fixes and pulses from recorded race tracks
│
├── subsys/                     SERVICES: threads and state, built on drivers and lib
│   ├── bus/                    event and action types, the engine's input queue, the read-only state snapshot
│   ├── gnss_feed/              fixes and UTC messages from Zephyr's GNSS interface, pulse captures, as events
│   ├── radio_exec/             carries out radio actions: stage, arm, fire, collect; owns the radio thread
│   ├── store/                  settings in three groups (ZMS), record log in flash (FCB), quiet windows
│   ├── outbox/                 records waiting for a sink, acknowledged by number ("the log is the outbox")
│   ├── link_usb/               USB serial link of a station; also the update by cable (open: Phase 10)
│   ├── link_ble/               phone link: pairing, the framed pipe, status out, commands in
│   ├── ui/                     status record, screen pages, LED patterns, button grammar, QR code
│   ├── power/                  battery, charging, ship mode, idle, long-race mode
│   ├── update/                 the gate of MCUmgr: refuses without a phone command, while racing, on low battery
│   ├── diag/                   device information, kept log, self-test, radio test, counters, shell
│   ├── caps/                   board abilities from devicetree, build checks of the role list, capability description for obl-core
│   ├── ports/                  obl-core ports: crypto, keystore, random, storage
│   ├── engine/                 THE GLUE: owns the obl-core node, turns events into core events and core actions into calls
│   └── role/                   role registry, stored role choice, start and stop
│
├── roles/                      ONE FOLDER PER ROLE, each registers itself
│   ├── boat/                   boat tracker: record, joining, crew actions
│   ├── committee/              committee node: records to the phone, phone commands, backlog
│   ├── station/                station radio: everything heard goes to the USB link
│   ├── mark/                   mark: operated from the phone, long autonomy
│   └── safety/                 safety boat: boat behaviour, strong alerts, bearing to an emergency
│
├── snippets/                   Zephyr snippets: diagnostics (shell, logging), simulation options
│
├── tests/
│   ├── unit/                   ztest on native_sim; mirrors lib/, subsys/, roles/
│   ├── contract/               one suite every radio, hwtime and gnss implementation must pass
│   ├── scenario/               native_sim: obl-core (or its stub), simulated radio and GNSS, replayed race tracks
│   ├── hil/                    on the boards: timing and radio, with a logic analyser or a second board
│   └── layout/                 small fixture trees that prove each layout rule fires
│
├── tools/
│   ├── lint/                   layout.toml (the one table of components) and layout.py (the check)
│   └── footprint/              measure.py and budgets.toml
│
├── docs/                       architecture.md  adding-a-board.md  adding-a-role.md  timing.md  adr/
└── .github/workflows/          layout check, builds with footprint, native_sim tests
```

Changes against the placeholder folders that are in the repository today:

| Placeholder | Becomes | Why |
|-------------|---------|-----|
| `lib/` for `obl-core` | `obl-core` is a west project pinned in `west.yml`; `lib/` holds own plain C | No copy of the core in this repository |
| `src/app/` | `app/` (thin), `subsys/`, `roles/` | A flat application folder grows to dozens of files |
| `drivers/radio/lr11xx/` | dropped | No board of this project has one |
| `drivers/radio/mock/` | `drivers/radio/sim/` | A real driver with a binding, not a test double |
| `drivers/display/{sh1106,ssd1680,none}` | dropped | Zephyr has both display drivers; "no display" is an absent node |
| `boards/seeed_wio_tracker_l1_{oled,eink}/` | `boards/seeed/wio_tracker_l1/`, an extension of Zephyr's board | Zephyr 4.5 has the board; both displays are variants of one circuit board |
| `boards/lilygo_t_beam_1w_lr2021/` | `boards/lilygo/t_beam_1w/` | Hardware model v2 uses vendor folders |
| `README.md` (PlatformIO, `board.ini`) | rewritten in Phase 1 | Outdated |

## 3. Layers

```
        app
         |
       roles/<x>                 roles never touch drivers
         |
       role                      registry
         |
  engine   ports   caps          the glue: with the roles, the only places that include obl-core headers
         |
  gnss_feed radio_exec store outbox link_usb link_ble ui power update diag      services
         |
        bus                      event types, input queue, state snapshot
         |
      drivers                    radio, rffe, hwtime, gnss: one interface each
         |
   lib   third_party             plain C
```

| Level | Folder | May include | Must not include |
|-------|--------|-------------|------------------|
| 0 | `lib/`, `third_party/` | the C library, its own folder | any Zephyr header, any `obl-core` header |
| 1 | `drivers/<kind>/<family>/` | Zephyr, the driver interfaces in `oblfw/`, `lib/`, `third_party/`, its own folder, `drivers/<kind>/common/` | `obl-core`, `subsys/`, `roles/`, another family |
| 2 | `subsys/bus/` | Zephyr kernel headers, `lib/` | drivers, `obl-core` |
| 3 | `subsys/<service>/` | Zephyr, `lib/`, `bus`, public driver headers, the services `layout.toml` lists for it | `obl-core`, `engine`, `role`, `roles/`, services not listed |
| 4 | `subsys/engine`, `subsys/ports`, `subsys/caps` | level 3 through public headers, `obl-core` | `role`, `roles/` |
| 5 | `subsys/role/` | `engine`, `bus`, public headers of level 3 | `roles/<x>` (found through the registry) |
| 6 | `roles/<x>/` | `role`, `engine`, `bus`, public headers of services, `obl-core` | any driver interface, any `zephyr/drivers/*` header, another role |
| 7 | `app/` | everything public | private headers of any folder |
| – | `boards/`, `dts/` | no C code | |
| – | `tests/`, `tools/` | anything | |

Further rules:

- A header in `include/oblfw/` belongs to one component; `layout.toml` names it.
- A quoted include (`#include "x.h"`) does not leave its own folder. What is shared goes into `include/oblfw/`.
- Services talk to the engine only by posting events to the bus queue. The engine talks to services only through their public functions.
- A lower service that needs an answer from a higher one reads the state snapshot, which only the engine writes: "is this boat racing", role, join state, battery. The update service reads it to refuse an update, so `update` stays below `engine` without a cycle.

## 4. Components

| Component | Does | Talks to |
|-----------|------|----------|
| `drivers/radio` | Sets a chip for HB (2-GFSK) or LoRa, stages a packet, sends at an exact instant, listens in a window, reports packets with a hardware time stamp, RSSI and SNR. Returns raw bytes: CRC, BCH and whitening are `obl-core`'s | `hwtime`, `rffe`, SPI, GPIO |
| `drivers/rffe` | Switches antenna and power amplifier between OFF, RX and TX; maps a requested power to chip and amplifier settings | the radio driver, through a devicetree reference |
| `drivers/hwtime` | One monotonic microsecond counter, capture channels, compare channels | radio driver, `gnss_feed`, `radio_exec` |
| `drivers/gnss` | Receiver settings that Zephyr's driver lacks | `gnss_feed` |
| `subsys/bus` | Event and action types, one bounded queue into the engine, the state snapshot | every producer below the engine |
| `subsys/gnss_feed` | Turns fixes, UTC messages and pulse captures into events. It names the UTC second of each pulse; `obl-core` `air/timebase` checks that second (AIR-03) | `hwtime`, Zephyr GNSS, `bus` |
| `subsys/radio_exec` | Keeps a small time-ordered job table; stages each job early, arms the hardware compare, collects the result | `radio`, `hwtime`, `bus` |
| `subsys/store` | Settings in three groups with format versions, record log, quiet windows for internal flash | flash, `bus` state |
| `subsys/outbox` | Records waiting for a sink (USB, Bluetooth), acknowledged by log and sequence number, replayed after a lost link | `store`, `link_*` |
| `subsys/link_usb` | USB serial link of a station, framed with `lib/frame` | `outbox`, `bus` |
| `subsys/link_ble` | Pairing, one controlling phone, the framed pipe; commands become events | `outbox`, `bus` |
| `subsys/ui` | Status record shown on screen, LEDs and phone; button grammar; QR code | Zephyr display, LED and input interfaces, `bus` state |
| `subsys/power` | Battery, charging, ship mode, idle, long-race mode | `gnss`, `radio_exec`, `bus` state |
| `subsys/update` | Gate in front of MCUmgr; confirm after the self-test | MCUboot, `link_ble`, `diag`, `bus` state |
| `subsys/diag` | Device information, kept log without positions, self-test, radio test, counters | all, read only |
| `subsys/caps` | Board abilities from devicetree, build checks, the capability description for `obl-core` (NODE-05) | devicetree |
| `subsys/ports` | The four `obl-core` ports on PSA Crypto, ZMS and the hardware random generator | Zephyr crypto and entropy, `store` |
| `subsys/engine` | Owns the `obl-core` node, turns bus events into core events and core actions into calls | `bus`, `radio_exec`, `outbox`, `store`, `ports`, `caps`, `obl-core` |
| `subsys/role` | Registry, role chosen on the device, start and stop | `engine`, `roles/*` |
| `roles/<x>` | What makes a role different: its `obl-core` node settings, screens, commands | `role`, `engine` |

## 5. Boards, abilities and roles

Three questions, three places:

| Question | Answered by | Where |
|----------|-------------|-------|
| What does this board have? | its hardware nodes | `boards/`, `app/boards/` |
| What does a role need? | the role | `roles/<x>/` |
| Which roles may this board play? | one explicit list | the `obl_board` node of the board overlay |

Abilities read from devicetree:

| Ability | Read from | Needed by |
|---------|-----------|-----------|
| Time pulse | the GNSS node points at a capture channel of `hwtime` | committee, mark, station, any HB sender (TIME-03: without it only a tier 3 boat node) |
| HB, LoRa | the modulations listed in the radio node | HB senders; all |
| Power amplifier | an `rffe` node with a power limit above the chip's own | power guard (RAD-04) |
| USB link | the USB device controller is enabled | station |
| Bluetooth | the Bluetooth controller is chosen | every role that talks to a phone |
| Record flash | the record partition and its size | boat, safety boat, committee |
| Screen, LEDs, button | display, LED and key nodes | `ui` |

The role list is explicit because what a board *can* do is a fact, but which roles it *plays* is a decision: the Wio Tracker L1 plays committee only with the added wire, and that is reviewable in one line. A listed role whose needs the hardware does not meet fails the build with a `BUILD_ASSERT`. Kconfig turns on the roles of the list (the exact Kconfig form is a first-build check of Phase 1), and CMake chooses the role files; there is no `#ifdef` on roles.

The roles on a device:

```
roles in the image   = roles the board lists  AND  roles enabled in Kconfig
roles on the device  = roles in the image whose needs the hardware meets
role now running     = the stored choice, or the first role on the device
```

A change of role is stored and applied by a restart. Role contexts share one static area sized for the largest role in the image.

| Role | Needs | Role-only code |
|------|-------|----------------|
| `boat` | GNSS, LoRa; HB, keystore and record flash for tiers 1 and 2 | record, joining, crew actions |
| `committee` | time pulse, HB, phone link or USB | records to the phone, phone commands, backlog |
| `station` | USB link, receiver | Shore Link batches over USB |
| `mark` | time pulse, GNSS, LoRa | stationary schedule, low power, operated from the phone |
| `safety` | time pulse, GNSS, LoRa | boat behaviour, strong alerts, bearing to an emergency |

## 6. Boundary with obl-core

| obl-core side | Firmware side | Folder |
|---------------|---------------|--------|
| Events: pulse, UTC message, fix, packet, command | adapters from bus events to core events | `subsys/engine/` |
| Actions: send these bytes at that time on that channel; listen there | radio jobs, store writes, outbox records, status changes | `subsys/engine/`, then the services |
| Ports: crypto, keystore, random, storage | one file per port | `subsys/ports/` |
| Sizes and switches of `config.h` | `-D` flags from Kconfig, set once for all libraries | module `CMakeLists.txt` |
| Layer switches | selected by the role symbols | role Kconfig |
| Capability description (NODE-05) | built from devicetree | `subsys/caps/` |
| Context structures | static, in the role area | `subsys/role/` |

Rules for the engine: it never waits on hardware, flash or a link; it does a bounded amount of work per loop; it is the only writer of the state snapshot; it knows no board, chip or role by name.

**Time unit contract** (CORE-03): every event carries the device's own 64-bit microsecond count, and every action says "at" that count. `obl-core` `air/timebase` keeps the map between that count and UTC, from the pulse events, and also derives the time base of a device without a pulse (AIR-03, TIME-03). The firmware turns an action time into a hardware compare value without knowing UTC. The contract is settled with `obl-core` Phase 4 (air timing and time base).

## 7. Threads, queues and the timing path

| Context | Priority | Does | Never does |
|---------|----------|------|------------|
| Alarm interrupt (`hwtime`) | highest; zero-latency on the nRF52840, in RAM on the ESP32-S3 | starts the prepared send | kernel calls, logging, Zephyr's SPI interface |
| Capture | hardware, no CPU | latches the counter on a pin edge | |
| Radio thread (`radio_exec`) | very high | stages packets over SPI, handles the chip, fetches packets | flash, display, Bluetooth |
| Engine thread | high | the `obl-core` step | blocking calls |
| GNSS work | medium | reads the receiver, posts fix and UTC events | |
| Bluetooth and USB | medium | phone and computer commands to the bus, draining the outbox | |
| Store work queue | low | flash erase and write, in quiet windows | |
| UI thread | lowest | screen refresh (e-ink takes seconds), LEDs, button | |

There is no heap in the firmware's own folders: queues, stacks and buffers are static. The Bluetooth and USB stacks keep their own Zephyr buffers.

The timing path:

```
GNSS time pulse pin ──hardware capture──> hwtime count ──> gnss_feed ──> bus ──> engine ──> obl-core (air/timebase)
                                                                                    │
                                                               action: send {bytes, channel, at count}
                                                                                    ▼
radio_exec: about 2 ms before, stage bytes and channel over SPI; arm the hardware compare at (at - tx latency)
   LR2021: the compare drives the chip's trigger pin, no CPU and no SPI in between
   SX126x: the compare starts the prepared SPI command (hardware chain on the nRF52840, or the alarm interrupt)
                                                                                    ▼
air ──> chip ──> interrupt pin edge, captured in hardware ──> radio thread: arrival = capture - rx offset ──> bus ──> engine
```

The send latency and the receive offset of each chip and modulation are devicetree properties of the board, measured on the bench (Phase 4). The protocol never sees them. Kernel time is for coarse waits only; protocol time is the `hwtime` count. Internal flash is erased only in a quiet window that `radio_exec` grants, because an erase stalls the CPU. Records go to the external flash chip where a board has one.

## 8. Automatic checks

**Layout check** (`tools/lint/layout.py`), built like the `obl-core` lint: one table, `tools/lint/layout.toml`, lists every component with its folder, level, public header and allowed includes. The script prints `<RULE> <path>:<line>: <message>`, exits 1 on findings and 2 when it cannot run, and uses the Python standard library only.

| Rule | Checks |
|------|--------|
| F001 | Include direction follows the table of section 3 |
| F002 | No board name in shared code (names taken from `boards/`, `app/boards/` and a short list in `layout.toml`) |
| F003 | No `CONFIG_BOARD_*`, `CONFIG_SOC_*` or `CONFIG_ARCH_*` in C; chip-specific code is a separate file chosen by CMake |
| F004 | No `#if` or `#ifdef` on a role symbol |
| F005 | `lib/` and `third_party/` include no Zephyr and no `obl-core` header |
| F006 | `obl-core` headers only in `engine`, `ports`, `caps` and `roles/` |
| F007 | Roles include no driver interface |
| F008 | A quoted include stays in its folder; private headers are not named from outside |
| F009 | Every folder is listed in `layout.toml` and every listed folder exists |
| F010 | Every `obl,*` binding has a driver and a Kconfig symbol, and every driver has a binding |
| F011 | Every role folder registers itself, has its Kconfig symbol and a test folder |
| F012 | No `malloc`, `k_malloc`, `k_heap_alloc` or `free` in our folders |
| F013 | Every `CONFIG_OBLFW_*` symbol used is defined, and every defined one is used |
| F014 | A folder holds at most 20 source files |
| F015 | `boards/` and `dts/` hold no C code |
| F016 | Every own source file has the SPDX tag `Apache-2.0`; files in `third_party/` keep their own tag; a copyleft tag fails |
| F017 | Every board overlay has an `obl_board` node, and every `obl,*` entry it uses has a binding |

`tests/layout/` proves that each rule fires. Two further checks run in the build: the `BUILD_ASSERT` of the role list, and a check that every radio node has its send latency and receive offset (a warning until measured, an error for a release).

**Size check** (`tools/footprint/measure.py`): after every board build it reads the linker summary and the map file and writes flash and RAM per component folder. The available flash comes from the board's image slot, never typed by hand. It builds per board the set of all listed roles, a base without roles, and one build per role, so the cost of each role is a number. `budgets.toml` sets a limit per board and role set; a build above it fails.

**CI** (`.github/workflows/`): layout check and its tests first; then `native_sim` with all roles and the unit, contract and scenario tests (`west twister`); then every board with the size check. Timing and radio tests on the boards run on a bench with the boards attached; their results go into `DECISIONS.md`.

## 9. Rules for the code

- C at the standard the pinned Zephyr sets. No heap in our folders; everything static.
- No board name and no board, chip or architecture `#ifdef` in shared code. Chip-specific code is a separate file in its own folder, chosen by CMake.
- No `#ifdef` on roles. CMake chooses the role files.
- No firmware code decides message types, slots or race state; `obl-core` does.
- In the alarm interrupt: no kernel call, no logging, no Zephyr SPI call. No floating point in the timing path.
- Public names start with `oblfw_`; one public header per component in `include/oblfw/`.
- A function in the engine never waits.
- Logs never contain positions.
- Signing keys are never in the repository. CI signs with a test key, and a release build refuses it.
- Every own file carries `SPDX-License-Identifier: Apache-2.0`. Third-party code is kept unchanged in `third_party/`, with its licence, and listed in `THIRD_PARTY.md`.

## 10. Third-party code

| Part | Version | Licence | How it comes in |
|------|---------|---------|-----------------|
| Zephyr | v4.5.1 | Apache-2.0 | west project, name allow-list |
| MCUboot | Zephyr's pinned copy | Apache-2.0 | west project, built with sysbuild |
| Mbed TLS and TF-PSA-Crypto (PSA Crypto) | as pinned by Zephyr | Apache-2.0 or GPL-2.0-or-later; used under Apache-2.0 | west project |
| zcbor | as pinned by Zephyr | Apache-2.0 | west project; generates encoders from the Shore Link contract |
| Semtech SX126x command layer | 2.5.0 | BSD-3-Clause-Clear (no patent grant) | `third_party/semtech/` |
| Semtech LR20xx command layer | 2.1.0 | BSD-3-Clause-Clear (no patent grant) | `third_party/semtech/` |
| QR code encoder (Nayuki) | current release | MIT | `third_party/qrcodegen/` |
| `obl-core` | pinned version | the licence of `obl-core` | west project |

Code under a copyleft licence is never copied in. Zephyr's own drivers may be read as a reference; a small copied part keeps its SPDX tag and is named in `THIRD_PARTY.md`.

## 11. Versions

| What | Rule |
|------|------|
| Firmware version | in `VERSION`; reported in the device information (DIAG-01) |
| Zephyr | v4.5.1 pinned by tag; one planned move to 4.6 LTS (Phase 11) |
| `obl-core` | pinned to an exact version; a change runs the `obl-core` conformance tests against the firmware's ports |
| Image version | the firmware version, checked by MCUboot; the downgrade rule is set in Phase 8.1 |
| Flash map | one per board; it cannot change over the air, so a change needs a cable |
| Stored data | a format version in every block (REC-09); an update converts or drops, never misreads (UPD-06) |

## 12. Open points

| Point | Decided in |
|-------|-----------|
| Board extension or overlay for the Wio Tracker L1 changes (time pulse wire, e-ink, flash map) | Phase 2 |
| Second image slot in the Wio's flash chip, and the image size limit it sets for records | Phase 2 |
| Kconfig default from a devicetree property for the role list | Phase 1 (first build) |
| `obl-core` as a Zephyr module, never built before | Phase 1 (first build) |
| Timed send on the SX126x: hardware chain or interrupt | Phase 4 |
| Record overwrite order on FCB or an own layer in `lib/` | Phase 6 |
| Bluetooth pipe on L2CAP or GATT | Phase 7 |
| USB link shared between Shore Link and the update by cable | Phase 10 |
| Shore Link is defined in specification v0.7.1 itself (Appendix H, decided 20 December 2026), so the firmware can write the station side from the text. The C code of `obl-shore` stays an option only once it is published under a compatible licence; until Phase 10 the firmware builds against a stub | before Phase 10 |
