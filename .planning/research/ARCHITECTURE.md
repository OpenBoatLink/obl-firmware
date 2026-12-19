# Architecture Patterns

**Domain:** Multi-role, multi-board Zephyr firmware in C for sailing race tracking devices (LoRa and 2-GFSK radio, GNSS with time pulse, phone link over Bluetooth, USB link for stations)
**Project:** obl-firmware
**Researched:** 20 December 2026
**Overall confidence:** MEDIUM. The Zephyr mechanisms were read in the official documentation. The component design is reasoned from the project's rules and from `obl-core`, and not yet built. The timing path (section 7) is a design with open hardware questions.

> **Correction (20 December 2026, after the stack research).** Zephyr 4.5 already has the boards `seeed/wio_tracker_l1` and `rakwireless/rak4631`. The Wio Tracker L1 is not copied into this repository: the time pulse wire and the e-ink version are added on top of Zephyr's board, as a board extension (`extend:` in `board.yml`) or an overlay. Only the T-Beam 1W with LR2021 needs an own board. Where this file speaks of an own Wio Tracker L1 board folder, read it that way. The LR2021 has a hardware pin that starts a transmission (see `STACK.md` and `PITFALLS.md` C2), which answers part of the open question on timed sending.

## 1. Summary: the shape in nine rules

1. **One Zephyr module, one thin application.** The repository is a west manifest repository and a Zephyr module at the same time (the T2 layout of the Zephyr example application). All code lives in the module. `app/` only holds `main.c`, per-board overlays and image settings.
2. **Hardware facts live in devicetree. Nothing else knows a board.** Pins, chips, the added time pulse wire, the power amplifier, calibration times: all in `.dts`, `.dtsi` and overlays. Shared code has no board name and no board `#ifdef`.
3. **Every piece of hardware sits behind one small interface** (a Zephyr driver API class) with one implementation per chip family and one simulated implementation for `native_sim`. Radio: SX126x, LR2021, simulated. Time: nRF, ESP32-S3, simulated. GNSS: Zephyr's own GNSS API, with our own driver only where it lacks a feature.
4. **Protocol logic stays in `obl-core`. The firmware is glue.** Events go in, actions come out. The glue sits in exactly two folders: `subsys/engine/` and `subsys/ports/`. No other folder includes an `obl-core` header, except the role folders.
5. **One thread owns the protocol.** All inputs reach it through one bounded message queue. Everything that needs microseconds is done by hardware (capture and compare on a free-running timer), not by threads.
6. **Roles are plug-ins in one registry.** One folder per role, registered with `STRUCT_SECTION_ITERABLE`. The role is chosen at run time from the roles the board supports. Kconfig leaves out roles a board never plays.
7. **Facts are derived, policy is explicit, a mismatch is a build error.** What a board can do (time pulse, power amplifier, USB, flash) is read from its devicetree nodes. Which roles it may play is a short allow-list in one devicetree node. A role in the list that the hardware cannot carry stops the build.
8. **Dependencies point one way.** Eight folder types, each allowed to include only the folders below it. A script checks this on every commit, the same way `obl-core` does.
9. **Size is measured, not assumed.** Every build records flash and RAM per board and per role set and compares them with a budget.

## 2. What the research confirmed

Read directly in the official Zephyr documentation and repositories on 20 December 2026. The research tool classes all fetched web pages as LOW by its own rule. The pages are primary sources, but nothing here was built or run yet, so treat "verified" as "read in the docs".

| Finding | Where | Effect on the design |
|---------|-------|----------------------|
| Latest stable Zephyr is 4.5.0 (28 October 2026). 4.4.0 is still supported. The only long-term release is 3.7. | Zephyr release page | Pin the newest 4.5.x patch release. Bump only at phase boundaries. |
| Hardware model v2: a board folder holds `board.yml`, `<board>_<qualifiers>.dts` and `Kconfig.<board>`. Optional: `Kconfig.defconfig`, `*_defconfig`, `board.cmake`, a Twister `.yaml`. One `board.yml` can list several boards in one folder. | Zephyr board porting guide | One folder for the Wio Tracker L1 with two boards (OLED, e-ink) that share one `.dtsi`. |
| `zephyr/module.yml` can set `board_root`, `dts_root`, `soc_root`, `snippet_root`, `cmake`, `kconfig` and `depends`. | Zephyr modules page | The repository is a module that brings its own boards, bindings and Kconfig. It depends on `obl-core`. |
| The example application is a west manifest repository and a module. It imports Zephyr with `name-allowlist`, sets `board_root: .` and `dts_root: .`, and has `app/`, `boards/`, `drivers/`, `dts/bindings/`, `include/`, `lib/`, `scripts/`, `tests/`. Tests run with `west twister -T tests --integration`. | Example application repository | This layout is the base. |
| Kconfig can read devicetree: `dt_chosen_enabled`, `dt_nodelabel_enabled`, `dt_nodelabel_bool_prop`, `dt_nodelabel_has_prop`, `dt_node_has_prop`, `dt_compat_enabled`, `dt_compat_any_has_prop`. | Zephyr Kconfig functions page | Roles and drivers switch on from devicetree, with no `#ifdef` on boards. Nested use with `dt_chosen_path` is not verified. |
| `STRUCT_SECTION_ITERABLE` and `STRUCT_SECTION_FOREACH` give a registry without a hand-kept list. Entries are sorted by name. | Zephyr iterable sections page | Registry of roles, screens, record sinks. |
| Zero-latency interrupts exist, but only on Cortex-M. They must be direct ISRs and must not call kernel services. | Zephyr interrupts page | The nRF boards can have a zero-latency timing ISR. The ESP32-S3 cannot. |
| The nRF pattern "GPIOTE input event, then PPI/DPPI, then TIMER capture task" latches a timestamp with no CPU. The Zephyr GPIO driver already owns the GPIOTE interrupt. | Nordic and Zephyr nrfx sample and forum threads | Time capture on nRF is done by hardware. |
| The Espressif counter binding in Zephyr has `capture-gpios`: an edge on the pad goes through the Event Task Matrix to the timer capture task, only on SoCs with ETM for both. | Zephyr devicetree bindings | A hardware capture path probably exists on the ESP32-S3. To be confirmed on the T-Beam. |
| Zephyr has a GNSS API with `gnss_set_fix_rate()` (returns `-ENOSYS` when a driver lacks it) and a time pulse timestamp call in kernel ticks. The generic NMEA driver may not control fix rate or PPS. | Zephyr GNSS API docs | Use the Zephyr GNSS API for fixes. Add our own driver for the receiver on our boards. The kernel-tick pulse call is too coarse for timing. |
| Zephyr has display bindings for `sinowealth,sh1106` (I2C and SPI). An e-ink SSD1680 driver family is likely in tree. | Zephyr bindings | The old placeholders `drivers/display/*` are not needed. Confirm SSD1680 on the first e-ink build. |
| `rak4631/nrf52840` is an upstream board with an SX1262 node. | Zephyr board page | RAK4631 needs only an app overlay. No own board folder. |
| `native_sim`: simulated time runs decoupled from real time by default, which suits deterministic tests. Peripherals: GPIO emulator, SPI emulation controller, flash simulator, UART, Bluetooth over a host HCI socket. Default build is 32-bit. `native_sim/native/64` exists. | native_sim page | Tests are deterministic. A chip-level radio emulator is possible later. |
| `ram_report` and `rom_report` build targets exist. Exact Twister footprint option names were not confirmed. | Zephyr optimization tools | Own measure script reads the linker memory summary and the map. Twister options can be added after `--help` is read. |
| Semtech publishes `usp_zephyr` with LR20xx, LR11xx and SX126x drivers, validated on Zephyr 4.4.2. It has no mention of timed transmit or raw GFSK. Its licence was not readable on the page. | Semtech repository | Matches the project decision: own radio drivers. Licence check stays open. |
| A board maker's Zephyr repository for an ESP32-S3 with an LR2021 (out-of-tree board, Zephyr 4.4.0, `usp_zephyr` as module) exists. | Board maker's wiki | Precedent that the T-Beam 1W can be an out-of-tree board with the same chip pair. |
| The zbus software bus is not for hard real time. Subscribers can lose messages. | Zephyr zbus page | zbus only for status fan-out (UI, phone status). Never for the protocol path. |

## 3. Recommended folder structure

One line per folder. A mark `(new)` means it does not exist in the placeholder tree. A mark `(drop)` means a placeholder that goes away.

```
obl-firmware/
├── README.md  LICENSE  CHANGELOG.md  VERSION
├── west.yml                    manifest: Zephyr 4.5.x with name-allowlist, obl-core at a pinned tag (later obl-shore link-c)
├── CMakeLists.txt              module entry: adds drivers/, lib/, subsys/, roles/
├── Kconfig                     module entry: menu "OBL firmware", sources the Kconfig of each folder
├── zephyr/
│   └── module.yml              name, depends obl-core; cmake ., kconfig Kconfig; board_root, dts_root, snippet_root = .
│
├── app/                        THE APPLICATION: one image per board. All logic comes from the module.
│   ├── CMakeLists.txt  prj.conf  Kconfig  VERSION
│   ├── src/main.c              starts the runtime (role registry, engine). No logic.
│   ├── boards/                 one overlay and one conf per board target: what OBL does with this board
│   ├── sysbuild.conf  sysbuild/   MCUboot image settings and signing reference (flash map comes from the board)
│   └── ...
│
├── boards/                     HARDWARE (new): out-of-tree boards, hardware model v2. Only boards Zephyr lacks.
│   ├── seeed/wio_tracker_l1/   one folder, two boards (oled, eink), common .dtsi, flash map, GNSS time pulse wire
│   └── lilygo/t_beam_1w/       ESP32-S3, LR2021, power amplifier, GNSS time pulse, USB
│                               (RAK4631 and native_sim come from Zephyr; app/boards/ adds our overlay)
│
├── dts/
│   └── bindings/               (new) our devicetree bindings, one folder per kind
│       ├── vendor-prefixes.txt prefix "obl"
│       ├── board/              obl,board: role allow-list and board facts that no other node holds
│       ├── radio/              obl,sx126x  obl,lr2021  obl,radio-sim
│       ├── rffe/               obl,rffe: antenna switch and power amplifier control
│       ├── time/               obl,hwtime-nrf  obl,hwtime-esp32s3  obl,hwtime-sim  obl,hwtime-soft
│       └── gnss/               obl,gnss-l76k  obl,gnss-sim
│
├── include/oblfw/              PUBLIC HEADERS: one per component, flat. The only headers other folders may include.
│
├── lib/                        PURE C, no Zephyr headers, testable on any PC (new)
│   ├── frame/                  byte framing for the USB link
│   ├── ringlog/                ring log algorithm over erase blocks, no flash calls (the flash is passed in)
│   ├── recblock/               layout of an on-board record block
│   └── qr/                     QR code encoder for the address label
│
├── drivers/                    ZEPHYR DEVICE DRIVERS: one interface, one folder per chip family
│   ├── CMakeLists.txt  Kconfig
│   ├── radio/
│   │   ├── common/             shared by the radio families: job-free helpers, power tables, packet staging
│   │   ├── sx126x/             SX1262 family: pure command encoder (sx126x_cmd.c) and the Zephyr device (sx126x.c)
│   │   ├── lr2021/             LR2021: same split
│   │   └── sim/                simulated radio for native_sim: loopback, scripted replay
│   ├── rffe/                   antenna switch and power amplifier: modes OFF, RX, TX; power table from devicetree
│   ├── hwtime/                 free-running microsecond counter, hardware capture, hardware compare
│   │   ├── nrf/                nRF52840: TIMER, GPIOTE, PPI, zero-latency alarm ISR
│   │   ├── esp32s3/            ESP32-S3: timer group, ETM capture, alarm in IRAM
│   │   ├── soft/               kernel-timer fallback for ms accuracy (tier 3 only)
│   │   └── sim/                native_sim: counter from the simulated clock
│   └── gnss/
│       ├── l76k/               receiver commands that Zephyr's generic NMEA driver lacks (rate, sleep, pulse)
│       └── sim/                scripted fixes and pulses for native_sim
│
├── subsys/                     SERVICES: threads and state, built on drivers and lib
│   ├── bus/                    event and action types, the engine's input queue, read-only device state snapshot
│   ├── gnss_feed/              Zephyr GNSS API plus time pulse capture, turned into events
│   ├── radio_exec/             carries out radio actions: stage, arm, fire, collect; owns the radio thread
│   ├── store/                  settings (identity, settings), record log in flash, storage for obl-core
│   ├── outbox/                 record outbox with sinks and acknowledgements ("the log is the outbox")
│   ├── link_usb/               USB serial station link
│   ├── link_ble/               Bluetooth Low Energy: phone commands in, status and records out
│   ├── ui/                     screens, LEDs, button, join states, address QR code
│   ├── power/                  battery, GNSS sleep, long-race mode, power management policy
│   ├── update/                 MCUboot confirm, update over Bluetooth, refusal while racing
│   ├── diag/                   shell commands, timing and queue counters (used by hardware tests)
│   ├── caps/                   capability facts from devicetree; build checks of the role allow-list
│   ├── ports/                  implementations of the obl-core ports: crypto, keystore, random, storage
│   ├── engine/                 THE GLUE: owns the obl-core node, event adapters, action dispatch
│   └── role/                   role registry, persisted role choice, start and stop
│
├── roles/                      ONE FOLDER PER ROLE (new). Each registers itself with OBLFW_ROLE_DEFINE.
│   ├── boat/                   boat tracker: on-board record, heading, join flow
│   ├── committee/              committee node: start and finish commands, phone bridge
│   ├── station/                station radio: everything heard goes to the USB link
│   ├── mark/                   mark: stationary beacon, low power
│   └── safety/                 safety boat: boat behaviour plus distress and relay screens
│
├── snippets/                   Zephyr snippets: diag (shell, logging, RTT), sim options
│
├── tests/
│   ├── unit/                   ztest on native_sim; mirrors lib/, subsys/, roles/
│   ├── contract/               one test suite that every radio, hwtime and gnss implementation must pass
│   ├── scenario/               native_sim: real obl-core, simulated radio and GNSS, scripted traffic and race tracks
│   ├── hil/                    on the boards: timing and radio tests with a second board or a logic analyser
│   └── layout/                 fixture trees that prove the layout check finds what it must find
│
├── tools/
│   ├── lint/                   layout.toml (the one table of components) and layout.py (the check)
│   └── footprint/              measure.py, budgets.toml, compare against the last main build
│
├── docs/                       architecture.md  adding-a-board.md  adding-a-role.md  timing.md  adr/
└── .github/workflows/          lint, build matrix with footprint, native_sim tests, nightly full matrix and hardware tests
```

Changes against the placeholder tree:

| Placeholder | Becomes | Why |
|-------------|---------|-----|
| `lib/` for `obl-core` | `obl-core` is a west project, pinned in `west.yml`. `lib/` now holds pure C helpers. | No copy of the core in this repository. |
| `src/app/` | `app/` (shell), `subsys/`, `roles/` | A flat application folder is the weak pattern to avoid. |
| `drivers/radio/lr11xx/` | dropped | No target board has one. Add it when one appears. |
| `drivers/display/{sh1106,ssd1680,none}` | dropped | Zephyr ships display drivers. "No display" is an absent chosen node. |
| `drivers/radio/mock/` | `drivers/radio/sim/` | It is a real driver with a binding, not a test double. |
| `boards/lilygo_t_beam_1w_lr2021/` | `boards/lilygo/t_beam_1w/` | Hardware model v2 uses vendor folders. |
| `boards/seeed_wio_tracker_l1_{oled,eink}/` | `boards/seeed/wio_tracker_l1/` with two boards | Same circuit board, two display modules. They share most of the devicetree. |
| `README.md` (PlatformIO, `board.ini`) | rewritten | Outdated. |

## 4. Components and boundaries

### Layers

```
        app
         |
       roles/<x>            roles may not touch drivers
         |
       role                 registry
         |
  engine   ports   caps     the glue; the only places that include obl-core headers (with roles)
         |
  gnss_feed radio_exec store power link_usb link_ble ui update diag      services
  outbox (uses store)
         |
        bus                 event types, input queue, state snapshot
         |
      drivers  (radio, rffe, hwtime, gnss)     one interface each
         |
        lib                 pure C
```

| Level | Folder | May include | Must not include |
|-------|--------|-------------|------------------|
| 0 | `lib/` | the C library, its own folder | any Zephyr header, any `obl-core` header |
| 1 | `drivers/<kind>/<family>/` | Zephyr headers, `oblfw/` driver interfaces, `lib/`, own folder, `drivers/<kind>/common/` | `obl-core`, `subsys/`, `roles/`, another family, another kind's private files |
| 2 | `subsys/bus/` | Zephyr kernel headers, `lib/` | drivers, `obl-core` |
| 3 | `subsys/<service>/` | Zephyr, `lib/`, `bus`, public interface headers of drivers, the services that `layout.toml` lists for it | `obl-core`, `engine`, `role`, `roles/`, services not listed |
| 4 | `subsys/engine`, `subsys/ports`, `subsys/caps` | all of level 3 through public headers, `obl-core` | `role`, `roles/` |
| 5 | `subsys/role/` | `engine`, `bus`, level 3 public headers | `roles/<x>` (it finds them through the registry) |
| 6 | `roles/<x>/` | `role`, `engine`, `bus`, public headers of services, `obl-core` | any driver interface, any `zephyr/drivers/*` header, another role |
| 7 | `app/` | everything public | private headers of any folder |
| - | `boards/`, `dts/` | no C code at all | |
| - | `tests/`, `tools/` | anything | |

Other rules:

- A header in `include/oblfw/` belongs to one component. `layout.toml` names the owner.
- A quoted include (`#include "x.h"`) may not leave its own folder. Anything shared goes into `include/oblfw/`.
- The `bus` state snapshot answers questions that a lower service has about a higher one. The engine writes it: "is this boat racing", role, join state, battery. The update service reads it to refuse an update. This keeps `update` below `engine` with no cycle.
- Services talk to the engine only by posting events to the bus queue. The engine talks to services only through their public functions.

### Components

| Component | Responsibility | Talks to |
|-----------|---------------|----------|
| `drivers/radio` | Configure a chip for HB (2-GFSK) or LoRa, stage a packet, send at an exact instant, listen in a window, report packets with a hardware timestamp, RSSI, SNR | `hwtime` (alarm and capture), `rffe` (modes), SPI and GPIO |
| `drivers/rffe` | Switch antenna and power amplifier between OFF, RX and TX | the radio driver through a devicetree phandle |
| `drivers/hwtime` | One monotonic microsecond counter, hardware capture channels, hardware compare channels | radio driver, `gnss_feed`, `radio_exec` |
| `drivers/gnss` | Receiver control that Zephyr's driver lacks | `gnss_feed` |
| `subsys/bus` | Event and action types. One bounded queue into the engine. State snapshot | everyone below the engine posts here |
| `subsys/gnss_feed` | Read fixes and time messages. Turn time pulse captures into events | `hwtime`, Zephyr GNSS API, `bus` |
| `subsys/radio_exec` | Keep a small time-ordered job table. Stage each job early, arm the hardware alarm, fire, collect the result. Owns the radio thread | `radio`, `hwtime`, `bus` |
| `subsys/store` | Settings in three groups (identity, settings, records). Record log in flash. Write quiet windows | flash API, `bus` state |
| `subsys/outbox` | Records waiting for a sink (USB, Bluetooth, shore server). Acknowledgement by log and sequence number. Replays after a lost link | `store`, `link_*` |
| `subsys/link_usb` | USB serial link of a station. Framing | `outbox`, `bus` |
| `subsys/link_ble` | Phone link. Commands become events. Records and status go out | `outbox`, `bus` |
| `subsys/ui` | Screens, LEDs, button. Shows the join state. Shows the address as a QR code | Zephyr display, LED and input APIs, `bus` state |
| `subsys/power` | Battery reading, GNSS sleep, long-race mode | `gnss`, `radio_exec`, `bus` state |
| `subsys/update` | Receive a signed image, confirm it, refuse while racing | MCUboot, `link_ble`, `bus` state |
| `subsys/diag` | Shell commands and counters | all, read only |
| `subsys/caps` | Capability facts from devicetree. Build-time checks. The capability description for `obl-core` | devicetree only |
| `subsys/ports` | `obl-core` ports: crypto, keystore, random, storage | Zephyr crypto and entropy, `store` |
| `subsys/engine` | Owns the `obl-core` node. Turns bus events into core events. Turns core actions into radio, store, outbox and UI calls | `bus`, `radio_exec`, `outbox`, `store`, `ports`, `caps`, `obl-core` |
| `subsys/role` | Registry, run-time role choice, start and stop | `engine`, `roles/*` |
| `roles/<x>` | What makes the role different: its `obl-core` node configuration, its screens, its commands, its extra services | `role`, `engine` |

### Why the bus is a component

If `radio_exec` called the engine, and the engine called `radio_exec`, the layering would have a cycle. The bus breaks it. Producers (GNSS, radio, links, button, storage) only know the bus. The engine only reads from it. Nothing else changes when an input is added.

## 5. Roles, boards and capabilities

### Three questions, three places

| Question | Answered by | Where it lives |
|----------|-------------|----------------|
| What does this board have? | the hardware nodes themselves | `boards/.../*.dts`, `app/boards/*.overlay` |
| What does a role need? | the role | `roles/<x>/` (`.needs`) |
| Which roles may this board play? | an explicit allow-list | the `obl_board` node in the board overlay |

The effective set of roles on a device is the intersection of three sets:

```
roles in the image  =  roles the board allows (devicetree)  AND  roles enabled in Kconfig
roles on the device =  roles in the image whose needs the hardware meets
role now running    =  the persisted choice, or the first role on the device
```

### Facts are read from the nodes

| Capability | How it is derived | Used by |
|------------|-------------------|---------|
| `PPS` (own exact time) | the GNSS node has a `pps-capture` property that points at an `hwtime` capture channel | committee, mark, any HB sender |
| `HB` (2-GFSK) | a radio node lists `gfsk` in `modulations` | tier 1 and 2 boats, committee |
| `LORA` | a radio node lists `lora` | all |
| `PA` (power amplifier) | the radio node has an `rffe` phandle whose node has `max-tx-dbm` above the chip's own limit | committee, station that transmits |
| `USB_LINK` | `zephyr_udc0` is enabled | station |
| `BLE` | `zephyr,bt-hci` is chosen | all roles that talk to a phone |
| `RECORD_FLASH` | the `record_partition` fixed partition and its size | boat tier 1 and 2, committee |
| `KEYSTORE` | a secure key slot node (open: see section 12) | tier 1 and 2 |
| `DISPLAY`, `LED`, `BUTTON` | `zephyr,display`, `gpio-leds`, `gpio-keys` nodes | UI |
| `RECEIVERS` | number of radio nodes | capability description for `obl-core` (NODE-05) |
| `CLOCK_CLASS` | `hwtime` binding kind (`hard` or `soft`) and the pulse | capability description for `obl-core` |

A tier is a capability class that follows from these facts. It is not a role.

### The allow-list: one node per board

```dts
/* app/boards/wio_tracker_l1_oled_nrf52840.overlay (illustrative) */
/ {
	chosen {
		obl,radio0 = &radio0;
		obl,gnss   = &gnss0;
		obl,hwtime = &hwtime0;
	};

	obl_board: obl-board {
		compatible = "obl,board";
		role-boat;
		role-mark;
		/* committee only with the added pulse wire: the allow-list says so, the build checks it */
		role-committee;
	};
};
```

The binding `obl,board` has one boolean property per role and nothing else for now. A role in the list without the capability stops the build:

```c
/* subsys/caps/caps_check.c */
#define OBL_BOARD DT_NODELABEL(obl_board)
BUILD_ASSERT(!DT_PROP(OBL_BOARD, role_committee) || OBLFW_CAP_PPS,
	     "role-committee needs a GNSS time pulse (pps-capture)");
```

Why an explicit list and not only derivation:

- Derivation says what is possible. The list says what has been decided and tested for the board. `DECISIONS.md` says the Wio Tracker L1 has no power amplifier and no internet. Whether it plays committee is a decision, not a fact.
- The list is reviewable in one line of a pull request.
- A rejected alternative is a capability table in C with board names. It breaks the rule that shared code names no board.

### Leaving roles out of the image

```kconfig
config OBLFW_ROLE_COMMITTEE
	bool "Committee role"
	default y if $(dt_nodelabel_bool_prop,obl_board,role-committee)
	select OBL_LAYER_APP
```

(The exact form of the default needs a first test. Fallback: a small `Kconfig.defconfig` per board.)

Role files are chosen by CMake, not by `#ifdef`:

```cmake
# roles/CMakeLists.txt
zephyr_library_sources_ifdef(CONFIG_OBLFW_ROLE_BOAT       boat/boat.c)
zephyr_library_sources_ifdef(CONFIG_OBLFW_ROLE_COMMITTEE  committee/committee.c committee/bridge.c)
zephyr_library_sources_ifdef(CONFIG_OBLFW_ROLE_STATION    station/station.c)
```

`obl-core` has Kconfig switches per layer (`CONFIG_OBL_LAYER_APP` and so on). The roles select the layers they need. A board that plays only tier 3 roles builds without `app`. Smaller steps than a layer (for example `app/rc` alone) need module-level switches in `obl-core`. This is a request to that repository (section 12).

### The role registry

```c
/* include/oblfw/role.h */
struct oblfw_role {
	const char *name;
	uint32_t    needs;                       /* OBLFW_CAP_* mask */
	size_t      ctx_size;
	int  (*start)(void *ctx, const struct oblfw_role_env *env);
	void (*stop)(void *ctx);
	void (*on_event)(void *ctx, const struct oblfw_event *ev);
};

#define OBLFW_ROLE_DEFINE(_id, ...) \
	STRUCT_SECTION_ITERABLE(oblfw_role, oblfw_role_##_id) = { .name = #_id, __VA_ARGS__ }
```

```c
/* roles/station/station.c */
OBLFW_ROLE_DEFINE(station,
	.needs    = OBLFW_CAP_LORA | OBLFW_CAP_USB_LINK,
	.ctx_size = sizeof(struct station_ctx),
	.start    = station_start,
	.stop     = station_stop,
	.on_event = station_on_event);
```

`subsys/role` walks the list with `STRUCT_SECTION_FOREACH`, drops roles whose `needs` the hardware does not meet, reads the persisted choice from settings, and starts one.

### Changing the role at run time

Recommended: store the choice, then restart the device (a warm reboot). It is simple, it leaves no state behind, and `obl-core` has no heap to clean up. The GNSS receiver keeps its own clock across the restart. Role contexts share one static arena. Its size is the largest `ctx_size` of the roles in the image, with a `BUILD_ASSERT` per role. This keeps RAM down on the smallest board.

### Role overview (proposed; reconcile with the six node roles of OBL v0.7)

| Role | Needs | Role-only code |
|------|-------|----------------|
| `boat` | GNSS, LoRa. Tier 1 and 2 add HB, keystore, record flash | on-board record writer, heading input, join flow |
| `committee` | time pulse, HB, phone link or USB | start and finish commands, bridge of records to the phone |
| `station` | USB link, receive | USB emitter of Shore Link records. LEDs only |
| `mark` | GNSS, LoRa | stationary beacon schedule, low-power policy |
| `safety` | GNSS, LoRa | boat behaviour plus distress and relay screens |

A committee node without internet, such as the Wio Tracker L1, keeps records in the `outbox` ring in flash. `link_ble` drains it to the phone app, which is the server or a bridge to a shore server. The same `outbox` feeds `link_usb` on a station. One mechanism, two sinks.

## 6. Boundary with obl-core

`obl-core` is a C99 library with no platform code. It takes events and returns actions. The firmware implements its ports. The seam sits in three places.

| obl-core side | Firmware side | Folder |
|---------------|---------------|--------|
| Event: time (pulse and UTC), fix, packet, command | Adapters from bus events to core events | `subsys/engine/` |
| Action: send these bytes at that time on that channel; listen on that channel in that window | Executors that create radio jobs, store writes, outbox records and UI changes | `subsys/engine/` then `subsys/radio_exec/` |
| Ports: `crypto`, `keystore`, `random`, `storage` (`obl/port/*.h`) | One file per port | `subsys/ports/` |
| `config.h` sizes and switches | Generated from Kconfig as `-D` flags, applied to every library | `CMakeLists.txt` of the module |
| Layer switches `CONFIG_OBL_LAYER_*` | Selected by the role symbols | role Kconfig |
| Capability description (receivers, modulations, clock accuracy; NODE-05) | Built from devicetree | `subsys/caps/` |
| Context structures, allocated by the product | Static, inside the role arena | `subsys/role/` |

The `-D` flags must reach the core and the firmware alike (`obl-core` porting guide). `zephyr_compile_definitions()` is global to all Zephyr libraries, so one place in the module CMake file is enough.

### The engine

```c
/* subsys/engine/engine.c, sketch */
static void engine_thread(void *a, void *b, void *c)
{
	struct oblfw_event ev;

	for (;;) {
		k_timeout_t wait = next_core_deadline();      /* from the last core step */
		if (k_msgq_get(&oblfw_bus_q, &ev, wait) == 0) {
			feed_core(&ev);                      /* event adapter */
		} else {
			feed_core_tick();
		}
		while (core_has_action()) {
			dispatch_action(core_next_action()); /* never blocks */
		}
		publish_state_if_changed();
	}
}
```

Rules for the engine:

- It never waits on hardware, the radio, flash or a link. It posts a job and returns.
- It does a bounded amount of work per loop, as `obl-core` does.
- It is the only writer of the state snapshot.
- It does not know a board, a chip or a role by name. A role registers hooks.

### Time unit contract (to freeze with obl-core)

Recommended: every event carries `local_us`, a 64-bit count of microseconds of the device's own monotonic clock. Every action says "at `local_us`". `obl-core` (`air/timebase`) keeps the map between local time and UTC from the pulse events. The firmware then converts an action time to a hardware compare value with no knowledge of UTC. This keeps the clock model in one place. The alternative is that the firmware does the conversion. That puts protocol knowledge into the glue. It is not recommended. The decision belongs in `obl-core` phase 2.

## 7. Threads, queues, interrupts and the timing path

### Execution contexts

| Context | Priority (high to low) | Does | Never does |
|---------|------------------------|------|------------|
| Alarm ISR (`hwtime`) | zero-latency on Cortex-M, highest level on ESP32-S3 | Fires the prepared "go" for one transmission. Register-level access only | Kernel calls, logging, SPI through the Zephyr driver |
| Capture hardware | no CPU | Latches the counter on a pin edge | |
| Other ISRs (GPIO, UART, USB, flash) | normal | Read a register, post work | Long work |
| `radio` thread (in `radio_exec`) | cooperative or very high | Stage packets over SPI, handle chip interrupts, fetch received packets, post `PACKET` events | Anything slow: flash, display, Bluetooth |
| `engine` thread | high | The `obl-core` step | Blocking calls |
| `gnss` work (in `gnss_feed`) | medium | Read the receiver, post `FIX` and `UTC` events | |
| Bluetooth and USB threads | medium | Phone commands to the bus. Drain the outbox | |
| `store` work queue | low | Flash erase and write, in quiet windows | |
| `ui` thread | lowest | Display refresh (the e-ink full refresh takes seconds), LEDs, button | |
| System work queue | default | Battery sampling, power policy | |

Queues:

| Queue | Type | Direction | Full means |
|-------|------|-----------|-----------|
| `oblfw_bus_q` | `k_msgq` of fixed-size events | all producers to the engine | counted in `diag`; `PACKET` events are never dropped silently |
| radio job table | array sorted by time, owned by `radio_exec` | engine to radio thread | the engine learns it from the `JOB_REJECTED` event |
| outbox | ring in flash with a RAM tail | engine to sinks | oldest unconfirmed block is overwritten last (obl-core P20 order) |
| status fan-out | zbus channel | engine to UI, phone status, LEDs | a late subscriber reads the latest value; loss is fine |

There is no heap in the protocol path. All queues, stacks and buffers are static, as in `obl-core`. The Bluetooth and USB stacks have their own Zephyr buffers. That is why a lint rule forbids `k_malloc` only in our own folders.

### The timing path

```
GNSS time pulse pin
   │ hardware capture (nRF: GPIOTE -> PPI -> TIMER capture; ESP32-S3: GPIO -> ETM -> timer capture)
   ▼
hwtime capture value (local microseconds, 64 bit)
   │ driver callback in ISR or a thread, no SPI, no logging
   ▼
gnss_feed ── EV_PPS{local_us}  ─┐
GNSS serial ── EV_UTC{second, quality}, EV_FIX{...} ─┤
                                 ▼
                          bus queue ──> engine thread ──> obl-core
                                                         (air/timebase: local time <-> UTC)
                                                              │ action: TX{bytes, channel, local_us}
                                                              ▼
                                       radio_exec: job table
                                         1. at T - lead (about 2 ms): radio thread stages bytes and sets channel
                                            and mode over SPI, rffe to TX
                                         2. arms the hwtime compare channel at T - tx_latency
                                         3. alarm ISR fires the prepared go command
                                         4. radio chip sends; DIO1 edge on TX done is captured, EV_TX_DONE
                                                              │
air ──> radio chip (sync word / receive done) ──> DIO1 edge
   │ hardware capture of the edge
   ▼
radio thread: read status, read bytes over SPI, rx_us = capture - rx_offset(modulation)
   ▼
EV_PACKET{bytes, rx_us, channel, rssi, snr, corrected bits} ──> bus queue ──> engine ──> obl-core
```

Where the error comes from and who owns each step:

| Step | Source of error | Owner | How it is handled |
|------|-----------------|-------|-------------------|
| Pulse edge to capture | hardware latch, under one counter tick | `hwtime` | counter at 1 MHz or faster |
| Pulse accuracy | the receiver's own pulse | receiver | board choice, data sheet |
| Counter oscillator drift between pulses (a 20 ppm crystal moves 20 µs per second) | crystal | `obl-core` `air/timebase` | rate estimate from consecutive pulses |
| Alarm to "go" | interrupt entry, then 4 bytes at 8 MHz is 4 µs of SPI | `hwtime` and radio driver fast path | zero-latency ISR on nRF; ISR in IRAM on ESP32-S3; measured |
| "Go" to antenna | fixed delay of the chip and the power amplifier ramp | board | `tx-latency-ns` in the radio node, per modulation, measured on the bench |
| Antenna to DIO1 edge on receive | fixed delay in the chip | board | `rx-offset-ns` in the radio node, per modulation |

The two calibration values are properties of the board and are devicetree properties. The radio driver reads them. The protocol never sees them.

Constraints that follow:

- **No kernel service in the alarm ISR.** Zero-latency interrupts forbid it. The ISR touches only the radio's SPI registers and a flag.
- **The ESP32-S3 has no zero-latency interrupts in Zephyr.** The ISR there must live in IRAM, and no flash operation may stall it. Flash writes are scheduled away from transmit instants (the quiet window rule below).
- **Reserve timer resources.** The Bluetooth controller on the nRF uses RADIO, a timer and an RTC, and PPI channels. Our `hwtime` needs its own timer instance and its own PPI channels. Mark the others `reserved` in the board devicetree. (To be verified on the first build.)
- **Bluetooth radio activity can delay a software-triggered "go" by tens of microseconds.** This is the main risk for the Wio Tracker L1 as a committee node (HB transmit plus phone link). Mitigation to test first: a hardware chain (compare event over PPI starts a prepared SPI transfer), so the CPU is not in the path. If that is not possible, a committee node on a board with a shared controller must be limited. See section 12.
- **Quiet window rule.** `store` asks `radio_exec` for a quiet window before an erase on internal flash (it stalls the CPU on nRF and the cache on ESP32-S3). Records go to the external flash chip where the board has one. Settings are written rarely and not while racing.
- **Kernel time is not protocol time.** `k_uptime_get()` and kernel timers are for coarse waits (the lead time). Protocol time is the `hwtime` counter only.
- **The hardware counter must run from the crystal.** On the nRF the timer needs the high-frequency crystal clock, not the internal RC oscillator. Keeping it on costs current in sleep. The effect on battery is not measured (DECISIONS test list).

Tier 3 boats (LoRa only, ±0.7 ms) can use `hwtime/soft`. It builds the same interface from a kernel timer and a GPIO interrupt. It is the path for a board without a pulse. Such a board gets its time from received packets (`obl-core` derived time base).

## 8. Interfaces

Each interface is a Zephyr driver API class (`DEVICE_API`) with a public header in `include/oblfw/`. Sketches below show intent, not final signatures.

### Radio

```c
/* include/oblfw/radio.h */
enum oblfw_mod { OBLFW_MOD_HB_GFSK, OBLFW_MOD_LORA };

struct oblfw_radio_mode {
	enum oblfw_mod mod;
	uint32_t freq_hz;
	uint32_t bitrate_bps;       /* HB */
	uint32_t deviation_hz;      /* HB */
	uint8_t  sf, cr;            /* LoRa */
	uint32_t bw_hz;
	uint8_t  sync[4], sync_len;
	int8_t   tx_dbm;
	uint8_t  fixed_len;         /* raw packets: the frame (CRC, BCH, whitening) is built by obl-core */
};

struct oblfw_rx_event { const uint8_t *buf; uint8_t len; uint64_t rx_us; int16_t rssi_dbm; int8_t snr_q2; };

struct oblfw_radio_api {
	int (*configure)(const struct device *, const struct oblfw_radio_mode *);
	int (*stage_tx)(const struct device *, const uint8_t *buf, uint8_t len);   /* load FIFO, no air time */
	int (*arm_tx)(const struct device *, uint64_t t_air_us);                   /* hardware alarm */
	int (*tx_now)(const struct device *);
	int (*rx)(const struct device *, uint64_t from_us, uint64_t until_us);     /* 0 = continuous */
	int (*standby)(const struct device *);
	int (*sleep)(const struct device *);
	int (*set_callback)(const struct device *, oblfw_radio_cb_t cb, void *user); /* thread context */
	const struct oblfw_radio_caps *(*caps)(const struct device *);
};
```

Rules:

- The driver returns raw bytes. It does no CRC, BCH or whitening. `obl-core` owns the frame (`wire/hb_frame`).
- The callback runs in the radio thread, not in an ISR.
- `sx126x` and `lr2021` each have a pure command encoder file with no Zephyr include. It is unit-tested on the PC with a fake bus.
- `sim` is a real driver with a binding (`obl,radio-sim`). It supports loopback and scripted replay of packet lists, including real 1 Hz race tracks. A chip-level emulator of the SX126x on the Zephyr SPI emulation controller can come later. It would test the real driver code on the PC.
- Zephyr's own LoRa API is not used. It has no 2-GFSK and no timed send (project decision of 19 December 2026). `CONFIG_LORA` stays off.
- Semtech's `usp_zephyr` is a reference and a possible source of chip knowledge. Its licence is checked before any code use.

### Time

```c
/* include/oblfw/hwtime.h */
uint64_t oblfw_hwtime_now(const struct device *);
int  oblfw_hwtime_capture_cb(const struct device *, uint8_t ch, oblfw_capture_cb_t cb, void *user);
int  oblfw_hwtime_alarm_set(const struct device *, uint8_t ch, uint64_t at_us, oblfw_alarm_fn_t isr_fn);
```

- Capture channels are named in devicetree (`pps`, `radio0-irq`) and wired to pins there. A consumer asks for a channel by its phandle.
- The alarm handler is a plain function called from the driver's own ISR. The contract says what it may do.
- `hwtime/sim` takes time from the simulated clock. A test advances time and fires pulses on purpose.

### GNSS

- Use `zephyr/drivers/gnss.h` for fixes. The new driver `l76k` adds only what Zephyr's driver lacks, behind the same API.
- The pulse is not taken from Zephyr's pulse timestamp, which is in kernel ticks. The pulse goes through `hwtime` capture.
- `gnss_feed` pairs nothing. It sends `EV_PPS` and `EV_UTC` separately. Pairing is the job of `obl-core` `air/timebase`.

### Antenna switch and power amplifier

`rffe` has modes OFF, RX, TX and a table from requested output power to chip power and amplifier setting. It is referenced from the radio node by phandle. The radio driver knows nothing about the pins of the amplifier. The T-Beam 1W describes one in devicetree. The Wio Tracker L1 and the RAK4631 have none (a switch only).

### Storage, link, display, power, update

| Part | Built on | Notes |
|------|----------|-------|
| Settings | Zephyr settings with the NVS or ZMS backend | Three groups: identity, settings, records. Every block has a format version (NODE-07). |
| Record log | `lib/ringlog` over a `record_partition` | The partition is a devicetree fixed partition. On the Wio Tracker L1 it sits in the 2 MB external flash. |
| Phone link | Zephyr Bluetooth host and a GATT service | Frame format is the same record format as USB (DECISIONS: proposed). Message definitions come from the contract with the phone app. |
| Station link | Zephyr USB device stack, serial class | Carries Shore Link records from `obl-shore` (CBOR). `lib/frame` frames them. |
| Display | Zephyr display API | OLED is the SH1106 binding. E-ink is the SSD1680-class driver. No display is an absent chosen node. |
| Button, LEDs | Zephyr input and LED APIs | |
| Update | MCUboot with sysbuild, update over Bluetooth (SMP) | `update` refuses while the state snapshot says racing. |
| Power | Zephyr power management, regulators, ADC | Policy only in `subsys/power`. |

## 9. Data flow

| Flow | Path |
|------|------|
| Pulse and time | pin, hardware capture, `hwtime`, `gnss_feed`, bus, engine, `obl-core` `air/timebase` |
| Fix | GNSS serial, Zephyr GNSS API, `gnss_feed`, bus, engine, `obl-core` (and `store` for the on-board record) |
| Receive | air, radio chip, DIO1 capture, radio thread, bus, engine, `obl-core`; then record to `outbox`, display to `ui` |
| Transmit | `obl-core` action, engine, `radio_exec` job table, stage, arm, alarm ISR, radio chip, air, `TX_DONE` event |
| Phone command | phone, `link_ble`, bus, engine, `obl-core` (command event); the result goes back through the bus state and `link_ble` |
| Records out | engine, `outbox` (flash ring), sink (USB or Bluetooth), acknowledgement from the other side, `outbox` frees the block |
| Settings and records to flash | `obl-core` storage port, `ports`, `store`, flash API, in quiet windows |
| Update | phone, `link_ble`, `update`, MCUboot; refused while the snapshot says racing |
| Status for people | engine writes state snapshot and posts to zbus, `ui` and `link_ble` read |

Direction rule: events go up (drivers to services to bus to engine). Actions go down (engine to services to drivers). State for lower levels goes through the snapshot, never through an include.

## 10. Automatic checks

### The layout check (`tools/lint/layout.py`)

Modelled on the `obl-core` lint script. One table, `tools/lint/layout.toml`, lists every component: folder, level, public header, allowed includes, allowed `obl-core` use. The script reads it as its only source. It prints `<RULE> <path>:<line>: <message>`, exits 1 on findings and 2 when it cannot run (so it can never pass by checking nothing). Python standard library only.

| Rule | What it checks |
|------|----------------|
| F001 | Include direction: every `#include` resolves to a component. The target must be allowed for the including component (table in section 4). |
| F002 | No board names in shared code. The forbidden words are generated from `boards/*/board.yml`, the file names in `app/boards/`, and a short list of upstream boards in `layout.toml`. Allowed only in `boards/`, `app/boards/`, `docs/`, `tests/hil/`. |
| F003 | No `CONFIG_BOARD_*`, and no `CONFIG_SOC_*` or `CONFIG_ARCH_*` in C files. SoC-specific code is a separate file in a SoC folder chosen by CMake, never an `#ifdef`. |
| F004 | No `#if` or `#ifdef` on `CONFIG_OBLFW_ROLE_*` in C. `IS_ENABLED(CONFIG_OBLFW_ROLE_*)` is allowed in `roles/` and `app/` only. |
| F005 | `lib/` includes no Zephyr header and no `obl-core` header. |
| F006 | `<obl/...>` headers are included only from `subsys/engine`, `subsys/ports`, `subsys/caps` and `roles/`. |
| F007 | Roles include no driver interface and no `zephyr/drivers/*` header. |
| F008 | A quoted include does not leave the including folder. A private header (not in `include/oblfw/`) is not named from outside. |
| F009 | Every folder under `lib/`, `drivers/*/`, `subsys/`, `roles/` is listed in `layout.toml`, and every listed folder exists. No unlisted folder (the same idea as L014 to L016 in `obl-core`). |
| F010 | Every compatible in `dts/bindings/obl,*` has a driver, or is marked `consumer-only` in `layout.toml`. Every driver has a binding and a Kconfig symbol. |
| F011 | Every role folder has a `OBLFW_ROLE_DEFINE`, a Kconfig symbol `CONFIG_OBLFW_ROLE_<NAME>` and a test folder in `tests/unit/roles/`. |
| F012 | No `malloc`, `k_malloc`, `k_heap_alloc` or `free` in our folders, except listed ones. Keeps the RAM measure honest. |
| F013 | Every `CONFIG_OBLFW_*` symbol used in C or CMake is defined in a Kconfig file, and every defined symbol is used. |
| F014 | A folder holds at most 20 source files. This is the guard against a flat folder of 60 files. The limit is a value in `layout.toml`. |
| F015 | `boards/` and `dts/` hold no `.c` or `.h` file, except files listed in `layout.toml`. |
| F016 | Every source file has an SPDX line with `Apache-2.0`. A text pattern for other licences fails. |
| F017 | Every board overlay in `app/boards/` has an `obl_board` node, and every `obl,*` chosen entry it uses exists in `dts/bindings`. |

`tests/layout/` holds small fixture trees, one per rule, to prove that each rule fires. The build also contains two checks that the script cannot do alone: the `BUILD_ASSERT` of the role allow-list (section 5) and a devicetree check that every radio node has `tx-latency-ns` and `rx-offset-ns` (a warning until the numbers are measured, an error for a release).

### Flash and RAM measure (`tools/footprint/measure.py`)

- Runs after every board build. It reads the linker's memory region summary and `zephyr.map`, then writes `footprint.json`: board, role set, flash used, flash available, static RAM used, top symbols grouped by component folder.
- The available flash is read from the board's `slot0_partition` in the generated devicetree. Nobody types it by hand.
- Build matrix per board: `all-allowed` (what the device ships), `base` (no role), and one build per role. The cost of a role is its build minus `base`. This answers "do all roles fit into the smallest board" with a number.
- `budgets.toml` holds a maximum per board and role set. A build above its budget fails. A growth of more than a set percentage against the last `main` result is a warning in the pull request.
- The pull request builds `all-allowed` and `base` for each board. The nightly job builds the full matrix.
- Stack high-water marks are read at run time (`diag` shell, hardware test).

A flash budget needs attention early. `DECISIONS.md` gives the Wio Tracker L1 792 KB of firmware space and about 396 KB if two images sit side by side. `obl-core` sizes a complete node at 256 KB flash. A Bluetooth stack and the other services can be large. The numbers will show soon whether a second image slot belongs in the external flash chip instead. The flash map is a board decision, so it is made in the first board phase.

### Other automatic checks

| Check | Where |
|-------|-------|
| Lint, then lint tests | first CI job; fast |
| Build for `native_sim`, all roles | every pull request |
| Build for each board, `all-allowed`, with footprint | every pull request |
| Unit, contract and scenario tests on `native_sim` | `west twister -T tests --integration`, every pull request |
| Radio contract suite on hardware (two boards in a loop) | nightly, self-hosted runner |
| Timing tests on hardware: pulse to transmit within ±5 µs, receive timestamp offset | nightly or on demand, with a logic analyser or a second board |
| `obl-core` conformance run against the firmware's ports | on every `obl-core` pin change |

## 11. Patterns to follow, patterns to avoid

### Pattern 1: interface, one implementation per family, one simulation

**What:** Each piece of hardware has a Zephyr API class. The folders `sx126x`, `lr2021` and `sim` implement the same one. A contract test suite runs against every implementation.
**When:** Radio, time, GNSS, antenna front end.
**Why:** A new chip is a new folder and a binding. Nothing else changes.

### Pattern 2: pure core in the driver folder

**What:** The chip command encoder has no Zephyr include and no hardware call. The device file wires it to SPI and GPIO.
**When:** Radio drivers first.
**Why:** The encoder is tested on the PC with byte-exact expectations, and the real driver on a board later.

### Pattern 3: registry by iterable section

**What:** Roles, screens and sinks register themselves into a linker section. Code walks the section.
**When:** Anything that is "one of several, chosen by configuration".
**Why:** Adding a role is a new folder, a Kconfig symbol and a CMake line. No central list is edited.

### Pattern 4: facts in devicetree, policy next to them, check at build time

**What:** Hardware is described once. The allow-list is a few lines in one node. `BUILD_ASSERT` joins them.
**Why:** The board file is the only place that changes when hardware changes (the pulse wire on the Wio Tracker L1 is a one-line edit with an effect on the roles).

### Pattern 5: one owner for the protocol

**What:** One thread owns the `obl-core` context. All others post events.
**Why:** No locks around the protocol, and the same input gives the same output in tests.

### Pattern 6: hardware does the microseconds

**What:** Capture and compare on a free-running counter. Threads work in milliseconds and stage everything early.
**Why:** Thread scheduling and interrupt latency cannot give ±5 µs. Hardware can.

### Anti-pattern 1: a flat application folder

**What:** All files in one `src/`.
**Why bad:** No boundaries. Nothing can be checked.
**Instead:** The folders in section 3 and rule F014.

### Anti-pattern 2: board `#ifdef` in shared code

**What:** `#if defined(CONFIG_BOARD_...)` or a board name in a shared file.
**Why bad:** Each new board edits shared code.
**Instead:** Devicetree, Kconfig defaults, a SoC-specific file chosen by CMake. Rule F002 and F003.

### Anti-pattern 3: radio driver in the protocol folder

**What:** Chip code beside packet code.
**Why bad:** A chip change touches the protocol, and the protocol cannot be tested without the chip.
**Instead:** `obl-core` has no radio. The driver has no protocol. Rule F006.

### Anti-pattern 4: one object that knows everything

**What:** A central "device" struct with every driver handle and every state.
**Why bad:** Every component depends on every other.
**Instead:** The bus carries events. The state snapshot is read-only and small. Each service keeps its own state.

### Anti-pattern 5: roles that call drivers

**What:** The committee code toggles a radio or reads a GNSS pin.
**Why bad:** The role then works on one board only.
**Instead:** A role asks a service. Rule F007.

### Anti-pattern 6: logging, kernel calls or the Zephyr SPI API in the alarm ISR

**Why bad:** It adds microseconds of unknown size, and zero-latency interrupts forbid kernel calls.
**Instead:** Stage early. The ISR writes a prepared command to registers.

### Anti-pattern 7: choosing the role in Kconfig alone

**Why bad:** It needs one image per role and removes the run-time choice that the project decided on.
**Instead:** Kconfig leaves out roles the board never plays. The device picks among the rest.

## 12. Scalability

This table is about growth of the code base, not of users.

| Concern | Now (3 boards, 5 roles, 2 chip families) | About 10 boards | About 25 boards |
|---------|------------------------------------------|-----------------|-----------------|
| New board | A folder in `boards/` or only an overlay. No shared code edit | Same. Board folders grouped by vendor | Consider a `boards/` repository of its own through a second module |
| New radio chip | New `drivers/radio/<chip>/`, binding, contract tests | Same | Same |
| New role | New `roles/<x>/`, one Kconfig symbol, one CMake line | Check arena size and footprint budgets | Roles may need optional sub-features. Add feature Kconfig inside the role |
| Build time | One `native_sim` plus 4 boards. Minutes | Matrix with caching. Footprint full matrix nightly only | Split the matrix by changed folders |
| Footprint | Measured for each board and role | Budgets per board | Budgets per board tier |
| Review of layout | Script plus fixture tests | Same | Same |

## 13. Suggested build order

Dependencies decide the order. Items on the same line can go in parallel. The roadmap reaches complete devices. Protocol-dependent work waits for `obl-core`, but everything on the hardware side does not.

1. **Skeleton and checks.** `west.yml`, `module.yml`, `app/` shell, `native_sim` build, `layout.toml` and `layout.py` with fixture tests, `measure.py` on the empty image, CI. First check that the `obl-core` Zephyr module builds (its status says "not yet verified"). Pin Zephyr 4.5.x.
2. **Boards and flash map.** `wio_tracker_l1` (with the pulse wire in devicetree), RAK4631 overlay, `t_beam_1w`. Each board prints a line and blinks an LED. The flash map and bootloader choice are made here because they fix the image size. Includes the first update test (interrupted update on the Wio, DECISIONS test 2) and the first footprint numbers.
3. **`hwtime` and its tests.** nRF first, then `sim`, then ESP32-S3, then `soft`. Measure capture jitter with a pulse generator. This unblocks everything in the timing path. **Research flag: timed transmit trigger (section 7).**
4. **`radio` interface, `sim`, contract tests, `sx126x`.** Untimed HB and LoRa first (reproduce what the earlier radio test program did). Then the time-stamped receive. Then timed transmit with the calibration values. Then `rffe`. Then `lr2021` on the T-Beam. The SX126x and LR2021 branches run in parallel after the interface is frozen.
5. **`gnss`: `l76k` driver, `gnss/sim`, `gnss_feed`.** Needs `hwtime`. Pulse events end to end on a board.
6. **`bus`, `engine`, `ports`, `caps`, `role`, first role `boat` (tier 3), `radio_exec`.** Against the current `obl-core`, with a stub node until the protocol lands. Scenario tests on `native_sim` with the simulated radio and recorded 1 Hz race tracks. Freeze the time unit contract with `obl-core` here.
7. **`store`, `outbox`, `lib/ringlog`, `lib/recblock`.** Record in flash within the storage budget per board.
8. **`ui`, `power`, `link_ble`, `diag`.** Display, button, address QR code, long-race mode, phone link. The join flow needs `obl-core` NODE-08 and NODE-09.
9. **Roles `station`, `committee`, `mark`, `safety`.** Station needs `link_usb` and the Shore Link record format. Committee needs `link_ble`, `outbox`, a pulse and, for HB, the timed transmit from step 4.
10. **`update`.** Signed images, rollback, refusal while racing. Needs the flash map from step 2 and the state snapshot.
11. **Hardware test suite in CI.** Nightly timing and radio tests. A parallel track from step 4 on, not a last step.

What depends on what:

```
skeleton ──> boards/flash map ──> hwtime ──> radio (timed) ──> radio_exec ──> engine ──> roles
                  │                   └──> gnss_feed ───────────────────────┘
                  └──> update (late)                   store/outbox ─────────┘
bus ──> (all services)            obl-core phases ──> engine content, ports, NODE-08/09, record format
```

## 14. Open questions and research flags

| # | Question | Why it matters | When to decide |
|---|----------|----------------|----------------|
| 1 | How is a transmission started within ±5 µs on SX126x and LR2021? Candidates: zero-latency ISR plus a short SPI command; a hardware chain from compare to SPI start on the nRF; a chip trigger pin if one exists (check the data sheets of both chips; not known today). | The whole timing path, and the most likely cause of a redesign. | Step 3 and 4. Bench measurement is the gate. |
| 2 | Does the Bluetooth controller on the nRF52840 break the ±5 µs in item 1? What happens on the ESP32-S3 with its Bluetooth stack? | Wio Tracker L1 as committee node. | Step 4, with Bluetooth running during the test. |
| 3 | Can the ESP32-S3 in Zephyr capture a pad edge by ETM and run an alarm ISR from IRAM? The binding suggests the capture. The alarm path is unverified. | T-Beam 1W as committee. | Step 3. |
| 4 | Flash map of the Wio Tracker L1: bootloader, optional SoftDevice gap, two image slots in internal or external flash? | Image size and the update plan. | Step 2. |
| 5 | Time unit contract: local microseconds from the firmware, conversion inside `obl-core`. | Interface of the engine. | `obl-core` phase 2. |
| 6 | Module-level Kconfig switches in `obl-core` (more than layers) | Flash on the smallest board. | When the first footprint is known. |
| 7 | Keystore: where do private keys live on nRF52840 (no secure partition) and ESP32-S3? | Tier 1 and 2, port `keystore`. | Before step 6 for those tiers. |
| 8 | Who owns Shore Link in C (`obl-shore/link-c`), and does it ship a Zephyr module file? | Station and committee records. | Before step 9. |
| 9 | Does `Kconfig default y if $(dt_nodelabel_bool_prop,...)` work as sketched, and do nested devicetree functions work? | Role switches. | Step 1, first hour. |
| 10 | Licence of Semtech's Zephyr module | Whether any chip code can be reused. | Step 4, before reading code for reuse. |
| 11 | Are SSD1680 and SH1106 drivers in the pinned Zephyr release enough for both Wio Tracker L1 variants? | UI scope. | Step 8. |
| 12 | Role names against the six node roles of OBL v0.7 and `obl-shore/contract/infrastructure/nodes.toml` | Naming of `roles/` folders. | Step 6. |
| 13 | Multi-node simulation: `obl-core` already has a many-nodes simulation. The firmware simulation covers one node with scripted traffic. A two-process mode over a socket is possible later. | Test strategy. | After step 6. |

## 15. Sources

Official documentation and repositories, read on 20 December 2026 (fetch tier LOW by the research tool's rule; primary sources):

- Zephyr release page: 4.5.0 latest stable, 4.4.0 stable, 3.7 long-term release. `docs.zephyrproject.org/latest/releases/`
- Zephyr board porting guide (hardware model v2 layout, `board.yml`, qualifiers): `docs.zephyrproject.org/latest/hardware/porting/board_porting.html`
- Zephyr modules (`module.yml` keys, `EXTRA_ZEPHYR_MODULES`): `docs.zephyrproject.org/latest/develop/modules.html`
- Zephyr application types (repository, workspace, freestanding; T2): `docs.zephyrproject.org/latest/develop/application/index.html`
- Zephyr example application, `west.yml`, `zephyr/module.yml`, root `CMakeLists.txt`: `github.com/zephyrproject-rtos/example-application`
- Kconfig preprocessor functions for devicetree: `docs.zephyrproject.org/latest/build/kconfig/preprocessor-functions.html`
- Iterable sections: `docs.zephyrproject.org/latest/kernel/iterable_sections/index.html`
- Device driver model and API classes: `docs.zephyrproject.org/latest/kernel/drivers/index.html`
- Interrupts, zero-latency interrupts: `docs.zephyrproject.org/latest/kernel/services/interrupts.html`
- Zephyr counter binding for Espressif with `capture-gpios` (ETM): `docs.zephyrproject.org/latest/build/dts/api/bindings/counter/espressif%2Cesp32-counter.html`
- Zephyr GNSS API: `docs.zephyrproject.org/apidoc/latest/group__gnss__interface.html`
- zbus: `docs.zephyrproject.org/latest/services/zbus/index.html`
- native_sim: `docs.zephyrproject.org/latest/boards/native/native_sim/doc/index.html`
- Optimization tools (`ram_report`, `rom_report`): `docs.zephyrproject.org/latest/develop/optimizations/tools.html`
- RAK4631 board in Zephyr: `docs.zephyrproject.org/latest/boards/rakwireless/rak4631/doc/index.html`
- Display bindings `sinowealth,sh1106`: Zephyr devicetree bindings
- Semtech `usp_zephyr` (LR20xx, LR11xx, SX126x drivers, Zephyr 4.4.2): `github.com/Lora-net/usp_zephyr`
- Board maker's Zephyr page for an ESP32-S3 board with an LR2021 (out-of-tree board precedent): `wiki.seeedstudio.com/wio_lr2021_dev_kit_zephyr_getting_started/`
- nRF GPIOTE, PPI and TIMER capture pattern: Nordic developer forum threads and the Zephyr nrfx sample

Project documents: `.planning/PROJECT.md`, `.planning/DECISIONS.md`, `obl-core/.planning/ARCHITECTURE.md`, `obl-core/docs/porting.md`, `obl-core/docs/architecture.md`, `obl-core/docs/adr/0001` and `0002`, `obl-shore/.planning/ARCHITECTURE.md`, the Zephyr module files of `obl-core`.

Not read and therefore open: the data sheets of the radio chips (timed transmit), the Wio Tracker L1 schematic, the T-Beam 1W schematic, the Zephyr source for ESP32-S3 interrupt levels.
