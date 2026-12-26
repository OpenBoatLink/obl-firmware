# Decisions for the device firmware

Collected from 17 December 2026, while `obl-core` was being planned. Planning of this repository started on 20 December 2026: `PROJECT.md` takes up these points, and new device decisions are still written here.

Rules that every device needs are in `obl-core/.planning/ARCHITECTURE.md`, section 3. Antennas, server and sailing area agenda are in `obl-shore/.planning/`. An extended sailing area is a sailing area that needs more than one infrastructure point (antenna); a small sailing area is covered by one. "Sailing area" in names such as "sailing area agenda" means an extended one (19 December 2026).

## Decided

| Decision | Reason |
| --- | --- |
| The device with the radio runs the whole protocol. A phone is only display and interface, for a boat or the committee. | Tracking must not depend on a phone |
| Any microcontroller can be used. Drivers for radio, GNSS, Bluetooth and storage stay separate from the rest. | Boards and build systems can change later |
| Firmware updates over the air start only with a command from the phone. | No unexpected update |
| The device refuses an update while the boat is racing. | The phone may not know the race state |
| A track can be recorded at 0.1, 0.2, 0.5 or 1 Hz, or with every fix, as set for the event. | Races over 5 days |
| A device has at least a small screen (OLED or e-ink) or a few LEDs. A device with neither is operated from the phone once it is connected by Bluetooth (19 December 2026). | The crew must see whether the device has joined a regatta; `obl-core` NODE-09 |
| Every device has a button, or a connection to a phone whose app acts as its button (19 December 2026). | Joining a regatta on the device itself needs one action; `obl-core` NODE-09 |
| Every device carries its OBL address as a barcode or QR code, on a label or on its screen (19 December 2026). | A club scans it to invite a device without a phone to a regatta; `obl-core` SPEC-PROPOSALS P22 |
| A club or any individual can run a local regatta with its own radio modules and key, for example a club antenna and a module on the committee boat, using nothing the official agenda of the sailing area books (19 December 2026). | Local regattas and training need no sailing area infrastructure; `obl-core` NODE-10 |
| The Wio Tracker L1 gets a time pulse: one added wire joins the time pulse output of its GNSS receiver to a free pin of the microcontroller. The board files of this repository describe the board with that wire (20 December 2026). | The board has no time pulse as sold; with it the device keeps its own exact time instead of deriving it from received packets |
| A committee node without its own internet link (no Wi-Fi, no mobile network), such as the Wio Tracker L1, keeps its records in its own flash or passes them over Bluetooth to a phone app. The phone app either acts as the server itself or passes the records on to a shore server (20 December 2026). | The Wio Tracker L1 has Bluetooth but no internet link; the phone has one. This matches `obl-shore`, where a committee station is a microcontroller that keeps the slot timing plus a computer or phone that runs the station libraries |
| Every device runs this project's own bootloader, which takes updates over the air. It replaces the bootloader a board is sold with, such as the factory update bootloader of the Wio Tracker L1 (20 December 2026). | One update path for all devices; signed images and a return to the old image need a bootloader that this project controls |
| The own bootloader is put on the boards late, in Phase 8.1, just before the updates; until then the boards keep their factory bootloader (25 December 2026). No device leaves the bench before it carries our bootloader. | Development starts sooner and needs no probe; a board can always be loaded over USB. Fixed from the start: the addresses of the record, the image limit, and one build on the computer that proves the bootloader fits. Cost: the riskiest part, the image swap with a copy in the external flash, is seen on a board only later, and the test boards lose their settings once |
| The own bootloader is built on MCUboot: only signed images, a test boot that the new image must confirm, otherwise a return to the old image. This project supplies its configuration, the keys and a flash map per board (20 December 2026). | MCUboot is Apache 2.0, maintained with Zephyr and already safe against power cuts during an update; writing a bootloader from scratch would put that risk on every device |
| A station radio can also be updated by cable from the station program on its computer, besides over the air from a phone: signed images only, refused while racing, with the same return to the old image (20 December 2026). | A station has no phone of its own, and its computer is next to it |
| A committee node passes the phone the same records that a station passes its computer over USB (`obl-shore` Shore Link format), so the phone app uses the same station libraries (20 December 2026, also written in `obl-shore` ARCHITECTURE section 3). | One format from the radio to the server |
| The first version also has: long-race mode, crew actions on the device (assistance request, retirement, bearing and distance to an emergency for safety boats), a radio test in service mode, and read-out of the on-board record by a club station at the slipway (20 December 2026). | Chosen by the owner when the requirements were scoped |
| The first firmware is built on Zephyr. `obl-core` stays platform agnostic and comes in through its Zephyr module. A firmware on another system, such as PlatformIO or ESP-IDF, can be added later (19 December 2026). | Zephyr supports nRF, STM32 and ESP32; nothing was built yet, so the change costs nothing. The radio drivers stay own code in `drivers/radio/`, because Zephyr's LoRa interface has no sending at an exact time, no receive time stamp and no LR2021 driver. Zephyr 4.5 added GFSK to that interface (corrected 20 December 2026) |
| The firmware is based on specification v0.7.1 (first written v0.71): the draft v0.7 with the amendments listed in `obl-core`. `west.yml` pins an exact `obl-core` commit until `obl-core` tags its first release for v0.7.1. A fault in the Zephyr files of `obl-core` is fixed in `obl-core`, then the pin moves. | The amendments change fields the firmware records and sends; `obl-core` has no release yet; one build description, kept in `obl-core` (20 December 2026) |
| The RAK4631 is built in CI but not tested on hardware. | No board at hand; building it keeps the code portable to a second nRF52840 board at almost no cost (20 December 2026) |
| The T-Beam 1W gets a first, small board folder in Phase 1 (chip, flash, serial console, one LED), so the empty application builds and is measured from the start; Phase 2 adds radio, power amplifier, GNSS, time pulse, power chip and the flash map. | Zephyr has no board for it; the size check needs a real ESP32-S3 build early (20 December 2026) |
| On the Wio Tracker L1 the second image copy, which an update over the air downloads, lies in the external 2 MB flash; the image stays under about 640 KB. The size limit of every board is the largest image that leaves room for the bootloader, both copies and the record. | The internal 1 MB holds the bootloader and the running image; each KB of image in the external flash takes a KB from the track, and 640 KB leaves five days at one fix every 5 s (20 December 2026) |
| Shore Link is defined in specification v0.7.1 itself (Appendix H). The station side in this firmware is written from that text, unless the C code of `obl-shore` is published under a compatible licence first. | The firmware is public and `obl-shore` is not; the specification is the public reference (20 December 2026) |
| The typical committee devices are the Seeed Wio Tracker L2 Pro and the LILYGO T-Beam 1W2 (25 December 2026). Both have an ESP32-S3 with 16 MB flash and 8 MB PSRAM by the makers' and shops' pages. | A committee device checks the reports of every boat: about 210 KB RAM for 150 boats by estimate of `obl-core`, more than a boat device needs. Open: whether the time pulse of the GNSS receiver reaches the processor on the L2 Pro (no public pin list found that names it); on the T-Beam it is GPIO 7 by the maker's page |
| The first boards also include the Seeed Wio Tracker L2 Pro and the LILYGO T-Beam 1W2, besides the T-Beam 1W with LR2021 (25 December 2026). | They are the typical committee devices; by the research of Phase 2 the 1W2 is the shop name of the T-Beam 1W with LR2021, to be confirmed on the board. The maker's block diagram of the L2 Pro shows no time pulse line to the processor; without one it cannot be a committee device |
| The record rate is a setting of each race, chosen by the race committee and followed by the devices as far as their memory allows: a base rate for the race and at most 5 Hz around starts and marks. A device must be able to record five days (25 December 2026). | How much detail is needed depends on the race and its length; memory differs between devices. See "Record memory" below |
| A race of five days records one position every 5 seconds, and one per second near a mark. So recording below 1 Hz while racing is allowed when the race setting says so (25 December 2026). | Decided by the owner after the loss was explained: detail between the points cannot be added later |
| The committee role for a large class runs on boards with extra RAM (ESP32-S3 with PSRAM). The Wio Tracker L1 stays a committee device for small classes only (25 December 2026, follows `obl-core` D-75). | About 210 KB RAM for 150 boats by estimate |
| Bench tools: SWD debug probe, logic analyser and a Wio Tracker L1 with the time pulse wire are available (25 December 2026). | The factory bootloader is replaced by the probe (in Phase 8.1); an installer without a probe is not needed for the first devices |
| One button calls for help by press patterns: assistance 2 short, 2 long, 2 short; emergency (Code Red) 3 long; distress SOS (3 short, 3 long, 3 short). Without a screen, 2 short presses open pairing, and 5 short presses followed by a 3 s hold end a call. Power off is a hold of 5 s with a filling bar, the LED without a screen, confirmed by exactly one press after the release, also while racing, never while an own call is active. A hold never calls for help (25 December 2026). | Holds of different length on one button are easily mistaken: a panicked hold would have switched the device off, and the same hold would have ended the call it had started. Patterns need some practice, so they are printed on the case and tested with wet gloves |

### Record memory (25 December 2026)

The Wio Tracker L1 has about 1384 KiB for the record after the second image slot. `obl-core` measured 17 to 27 bytes per fix with stored differences, on recorded tracks at about 1 Hz, and about 41 bytes for a full fix. Planning figure: 26 bytes, so about 54 000 fixes. No figure exists yet for 5 Hz.

| Use | Mean rate that fits |
| --- | --- |
| One race day of 8 hours | 1.9 Hz |
| 36 hours (minimum of the draft) | 0.42 Hz |
| 5 days of 8 hours | 0.38 Hz |
| 5 days without a break | 0.13 Hz |

The table takes 26 bytes per fix and is too good for the lower rates, see "Long race" below. These figures replace the table with 16 bytes per fix further down.

**Limit found with `obl-core`.** Every fix that is sent on the air has to be in the record, whatever the record rate, because a reader checks the record against the sent packets. A boat that sends HB more often than about every 2.6 s on average over five days of 8 hours therefore does not fit five days into this memory, however low the base rate is. Then the blocks a phone or the server already holds go first; without a copy the oldest are lost.

**Long race, decided by the owner on 25 December 2026.** One fix every 10 s, one per second near a mark: `rec_rate` 2 and `rec_rate_mark` 5, which the committee has to set, else every fix is recorded (first 5 s; 10 s as the owner confirmed it in the work on `obl-core` the same day). The race is sailed without a break, 120 hours (owner, 25 December 2026). Every position sent on the air is recorded too, but none twice (owner, 25 December 2026: repeats on the air are for redundancy, which the record does not need). `obl-core` already works so: a fix with the time of the one recorded last is not written again, and the points of a LoRa track are not stored for being sent. The step counts from the fix recorded last, sent ones included (`obl-core` D-95, commit f540c63, not pushed yet, accepted by the owner). With HB every 4 s and LoRa tracks these are 15 to 20 fixes a minute. By a model of `obl-core` on 24 recorded tracks a minute then takes 510 to 610 bytes, because the block of each minute weighs about 170 bytes: 161 to 193 hours on the 16 MB boards, 39 to 46 on the Wio Tracker L1, before the detail near marks. The figure of 26 bytes per fix holds at about 1 Hz only. The owner wants the five days to fit on the Wio Tracker L1 too, so the record has a short form on the open course of a race with a set rate (`obl-core` D-96, commit 5482df1, not pushed yet, approved by the owner on 25 December 2026): time and position of every recorded fix, every field once a minute, blocks signed every ten minutes. Around the start, near marks and lines and on an unknown course every field is recorded in blocks of a minute. Measured by `obl-core` with its writer on 24 recorded tracks, the Wio Tracker L1 then holds 126 to 148 hours at 5 s and 127 to 184 at 10 s, less about 3 percent for starts and marks. In the lowest case about 2 hours are left, so the memory has to be free before the start, or held by a phone or server, and the warning must work. Proposed, not confirmed by the owner: 1 Hz stays the default, the start counts like a mark, and every fix that was sent is recorded whatever the rate.

**Answered by `obl-core` (its D-91 and D-92, 25 December 2026, commit 7cced76, not pushed yet).** The start sequence carries the base rate of the race: every fix, 0.1, 0.2, 0.5 or 1 Hz. Without it every fix is recorded, so the default is the rate of the receiver. Every fix is recorded around the start, near marks and lines, and while the device does not know the course. The crew can leave a regatta from the menu. The two points left open then are decided (its D-93 and D-94, commit 4a7e684, not pushed yet): the start sequence carries a second rate for the start, the marks and an unknown course, never lower than the first; and of a LoRa track packet only its position has to be in the record, not the points of the track. The firmware uses all this once the pin of `obl-core` has moved to 708f5b2 or later.

**A boat that hardly moves (`obl-core` D-97, commit 708f5b2, not pushed yet, decided by the owner in the work on `obl-core`).** Within 15 m for a minute, and not over 1 kn for 3 s, she gets no higher rate near a mark: HB and the record stay as on the open course. The firmware does nothing for it. Not before 5 minutes after the starting signal. The fixes on both sides of the time of each start, finish, zone or reference report are recorded with every field, so that a hearing can repeat the report.

### Phase 2 bench results (25 December 2026)

First run of the firmware on three boards, on the factory bootloader (Wio Tracker L1) or started directly by the chip (T-Beam).

| Board | Identity, abilities, roles | Start check | 30 s without a restart | LED |
| --- | --- | --- | --- | --- |
| Wio Tracker L1 with OLED | right | passed, external flash answers | yes | blinks |
| Wio Tracker L1 with e-ink | right | passed, external flash answers | yes | blinks |
| T-Beam 1W | right, console over USB | passed | yes | blinks |

Kept RAM, measured with a test program that writes a pattern into all 4074 bytes of `retained_log`:

| Reset | Wio Tracker L1, factory bootloader | T-Beam 1W |
| --- | --- | --- |
| Software | the last 120 bytes overwritten, reads as invalid | complete, valid |
| Watchdog | the last 120 bytes overwritten, reads as invalid | complete, valid |
| Reset button | the last 120 bytes overwritten, reads as invalid | lost, reads as invalid |
| Load over USB | the last 500 bytes overwritten, reads as invalid | not measured |
| Power off | lost, reads as invalid | not measured apart: the button acts as a power-off |

- The factory bootloader of the Wio uses the top of the RAM. Phase 8.1 repeats the test with our bootloader, which must leave these 4 KiB alone.
- **The reset cause does not tell a power-on from the reset button.** On the Wio both read "pin", on the T-Beam the button reads "power-on". Only software and watchdog are sure on both. A reset of the T-Beam over USB has no cause in Zephyr; the image prints "unknown".
- Way back: the Wio boards take their former program through the factory bootloader. The flash of the T-Beam is saved completely, and every piece was compared with the checksum the chip computes itself. Writing it back has not been tried.

- **T-Beam 1W and 1W2 are one board** (P2-05, BRD-08). The board was ordered as T-Beam 1W2. Its stickers say "T-BEAM 1W" and, for the radio, "LR2021 830-945MHz". That covers 868 MHz, so one board definition serves both names and no variant is needed.
- **Antenna sockets of the T-Beam**, seen from the side of the OLED screen, as the owner read them on the board: left 2.4 GHz, top right LoRa (below 1 GHz). Never transmit on a socket without an antenna.

Open:

- The reset polarity of the e-ink screen. No part of this image drives the screen; it shows with the first screen code.
- The Wio Tracker L2 Pro has not arrived.

### Proposed while planning Phases 2 to 10 (25 December 2026), to be confirmed by the owner

- **Provisioning.** A device needs an OBL address, a key pair made on the device and a device certificate before it can sign its record or authenticate. No requirement covered this. New requirement PRV-01: a host tool sets the address and stores the certificate over USB, once; the private key never leaves the device.
- **Record.** The record is written by the module `app/log` of `obl-core`; the firmware supplies a flash port with 4 KB units. FCB is not used for the track.
- **No eFuse is burnt** on any ESP32-S3 board in this version. Images are checked by MCUboot, but a person with the device and a cable can replace the bootloader.

## First builds and Phase 1 decisions (20 December 2026)

The results of the two first-build checks, and what Phase 1 decided on top of the table above. None of it was run on Zephyr v4.5.1. The two checks ran on Zephyr 4.4.2, the newest Zephyr available on the development machine without a download. They prove the wiring; the CI of this repository and the job `zephyr` of `obl-core` repeat the module build on v4.5.1 after the first push (D-06).

### The two first-build checks

- **`obl-core` as a Zephyr module: passed on Zephyr 4.4.2.**
  - The consumer of `obl-core` was built as a module for an nRF52840 board and for a Cortex-M3 emulation board, with all layers and with the base layer only.
  - The module was found; all 27 sources compiled with all layers, and only `src/base/base_version.c` with the wire layer off, because the layers above it are hidden by their `depends on` chain. `obl_base_version` is linked into the image and no warning came from `obl-core`.
  - Sizes of the empty consumer: nRF52840 22924 B flash and 6080 B RAM; Cortex-M3 emulation 9472 B flash and 4104 B RAM.
  - No change to the Zephyr files of `obl-core` was needed (D-03). `obl-core` commit 696920d records the result.
  - This repository's empty application, built the same way with both modules given as extra modules (nRF52840 development board, Zephyr 4.4.2): flash 23072 B, RAM 6080 B. The module of this repository was accepted without any CMake or Kconfig file of its own, and the `obl,board` binding was found.
- **A Kconfig default taken from a devicetree property: passed on Zephyr 4.4.2.**
  - These forms follow an overlay and fall back to the plain default when the node is absent: `$(dt_node_int_prop_int,/node,prop)` guarded by `$(dt_node_has_prop,/node,prop)`, `$(dt_nodelabel_int_prop,label,prop)`, `$(dt_chosen_path,...)`, `$(dt_compat_enabled,...)` and `$(dt_node_bool_prop,...)`.
  - A change of the overlay in an existing build folder was picked up without a clean build. A `prj.conf` value overrides a symbol that has a prompt; a symbol without a prompt keeps the devicetree value. The application `Kconfig` must end with the source line for `Kconfig.zephyr`, and the binding is found in the application's `dts/bindings/`.
  - **Pitfall: commas.** The Kconfig preprocessor splits arguments at commas, so a compatible or chosen name such as `obl,...` fails with "bad number of arguments". Put the name into a Kconfig variable first (`OBL_COMPAT := obl,...`, then `$(OBL_COMPAT)`), as Zephyr's own LED strip driver does.
  - `menuconfig` was not tested. Phase 1 itself uses no such default; the roles of Phase 5 will.
- **Not covered by either check:** Zephyr v4.5.1, `native_sim`, the Wio Tracker L1 board, the T-Beam 1W board and the west workspace itself (`west init`, `west update`, the name allow-list, the overlay file names). Only the first CI run proves those.

### Decisions of Phase 1

- **Specification version and pins.** The firmware is based on specification v0.7.1 (D-01). `west.yml` pins Zephyr at the commit that the tag v4.5.1 points to (4e66dbffab0d56bca34990519c5d1cdcc98dcf36, the peeled commit, not the tag object) and `obl-core` at 51095200887d310c56d6e58769d275778e7c513e, the local tip of `obl-core` `dev` at the time ("docs: Zephyr module notes and change log say it builds"). A tag replaces the `obl-core` hash once `obl-core` makes its first release for v0.7.1. Every move of a pin is its own commit, and its message gives the reason (D-02).
- **Nothing is pushed (D-06).** The `obl-core` pin exists only in the local clone, so the first CI run of this repository fails at the fetch of `obl-core` until `obl-core` `dev` is pushed before or together with `obl-firmware`. This is expected and not a fault of the workflow.
- **The application may include `obl-core` headers.** Rule F006 of the layout check allows the component `app` to include `obl-core` headers, with the reason written in `layout.toml`, because the Phase 1 application prints the library version through the base header. The allowance goes in Phase 5, when `subsys/caps` provides the version. No other component has it.
- **Licence allow-list.** Third-party code may enter only under Apache-2.0, MIT, BSD-2-Clause, BSD-3-Clause or ISC (rule F016, `[licences]` in `layout.toml`). Widening the list needs a written reason in that file, in the commit that adds the part. The Semtech command layers of Phase 4 are under BSD-3-Clause-Clear, which grants no patent rights; they need that identifier added with a written reason.
- **T-Beam stock partition include.** The T-Beam 1W board includes the SoC vendor's stock 16 MB partition file only because Zephyr's Espressif build reads the image offset from a partition node and fails without one. It is build plumbing, not this project's flash map, and BRD-04 replaces it in Phase 2. The flash map is fixed in Phase 2 and cannot change over the air.
- **Provisional budgets.** The Wio Tracker L1 flash limit is 640 KiB (D-10). The Wio RAM limit and both T-Beam limits are provisional, written in `tools/footprint/budgets.toml` with a reason each. The headroom rule: after the first CI run of a board, the new limit is the measured size rounded up to the next KiB plus 25 percent, and the commit that changes it names the measurement. From Phase 2 the limits come from the flash map. The ESP32-S3 region names of the size check and the console wiring of the T-Beam board are unconfirmed until the first CI log and the first check on hardware; a wrong region name makes the size check exit 2, so it cannot pass silently.
- **What is proven where.**
  - On the development PC, by tests: the layout rules, the size check, the manifest text layer and the setup check.
  - Built locally on Zephyr 4.4.2 for an ARM board: the module wiring of this repository and `obl-core`.
  - Only by the first CI run after the push: the Zephyr builds of the three targets, the module on v4.5.1, the container and its digest, the pinned actions, the workspace layer of the manifest check and the workflow itself.

## Proposed, not yet decided

- **Update:**
  - transfer over Bluetooth from the phone, or over Wi-Fi where the device has it;
  - only with a sufficiently charged battery;
  - the phone fetches the track first;
  - signed images, return to the old version and MCUboot: decided on 20 December 2026, see above.
- **Own LoRa packets as the track of small trackers:** about 0.5 MB for 5 days at one packet every 30 s. They mark the turns, which 0.1 Hz cuts off: at 8 knots a boat sails about 40 m in 10 s.
- **Radio modules of a local regatta:** the race officer's phone scans the code on a module and certifies it over Bluetooth as committee or mark; the module then takes commands only from that phone (`obl-core` SPEC-PROPOSALS P23).
- **Long-race mode (in the first version since 20 December 2026; the design is still open):** the GNSS receiver itself gives only one fix every 10 s and sleeps in between. The effect on timing and on the LoRa track has to be tested. Research of 20 December 2026: it suits only LoRa-only tier 3 devices, because HB needs the continuous time pulse.

## Seeed Wio Tracker L1

| Topic | Value | Source |
| --- | --- | --- |
| Data storage | 2 MB flash chip, no SD card | block diagram |
| Space for firmware | 792 KB with the factory bootloader; the test firmware uses 121 KB. Changes when the own bootloader replaces it | linker script, build |
| Old and new firmware side by side | up to about 396 KB | calculated |
| GNSS time pulse | not connected as sold, as far as the block diagram shows; added with one wire (20 December 2026) | block diagram, test firmware, decision above |
| Battery | 2300 mAh | owner, shop pages |
| Current with GNSS and receiver always on | 45 to 50 mA | estimated, **not measured** |

What follows from this:

- As sold it suits only a tier 3 boat: without a time pulse it derives its timing from received packets, so it does not suit a committee boat.
- With the added wire it has its own time pulse, so timing no longer rules out other roles. Which roles it plays is still decided by its other hardware: it has no power amplifier, runs on a battery and has no internet link of its own.
- As a committee node it needs a phone for more than a small race. On its own it keeps its records only in its 2 MB flash: `obl-shore` estimates that 4 MB in a microcontroller bridge about one hour of a club race but only 6 minutes with 150 boats.
- 5 race days of 8 hours need 1800 to 2000 mAh, so one charge is enough, with little reserve.
- 5 days without a break need 5400 to 6000 mAh. The battery would be empty after about 2 days. One charge is enough only below 19 mA on average.

Storage with 16 bytes per fix, an early estimate, replaced by "Record memory" above:

| Rate | 5 days without a break | Fits into 2 MB |
| --- | --- | --- |
| 0.1 Hz | 0.7 MB | yes |
| 0.2 Hz | 1.4 MB | yes, but not if 800 KB are reserved for updates |
| 0.5 Hz | 3.5 MB | no, about 3 days |
| 1 Hz | 6.9 MB | no, about 1.5 days |

## Time pulse and radio timing

First measurement on 25 December 2026: Wio Tracker L1 (nRF52840, SX1262) with the added wire from test point TP14 to P0.02, and T-Beam 1W (ESP32-S3, LR2021), side by side at a window, 9 to 11 satellites. A bench program, not this firmware: pulse, radio interrupt and chip select captured by hardware timers (62.5 ns and 12.5 ns steps), sends from FS mode. Each board measures against its own time pulse, so the figures between boards contain the errors of both receivers and both radios. No common reference was wired, so a constant offset between the boards is not known.

| Measured | Wio Tracker L1 | T-Beam 1W | Limit |
| --- | --- | --- | --- |
| Next pulse against the prediction from the one before, worst of about 100 | 0.06 us | 0.04 us | 5 us |
| Crystal error, room temperature | -6.2 ppm | -1.2 ppm | |
| Time error after 60 s without pulse, worst, steady room temperature | 0.7 us | 0.6 us | 5 us |
| Send command against the requested instant, worst (T-Beam once at 0.57 us, else 0.02 us) | below 0.06 us | 0.57 us | 5 us |
| HB sent by this board, send command to arrival on the other board, worst deviation from the mean (860 and 959 packets) | 0.8 us | 1.0 us | 5 us |
| LoRa, the same (96 packets each way) | 0.2 us | 1.6 us | |

- The start delay is constant and has to be subtracted by the driver: the packet begins at most about 117 us (SX1262, 40 us ramp), 287 us (SX1262, 200 us ramp) and 124 us (LR2021, 48 us ramp) after the send command; the figures include the delay of the receiver.
- The LR2021 lost 16 % of the HB packets of the SX1262 (37 of 225) at a very strong signal while its preamble detector was set to the full 16 bits; with 8 bits it lost 2 of 301, with the detector off 0 of 225. The driver uses 8 bits; "off" is to be compared at a weak signal, where it may cause false starts.
- The time pulse input of the T-Beam sees false rising edges when the pulse ends, 100 ms after the true edge. Cause found on 26 December 2026: the pulse comes through a diode and nothing drew the line low. With a pull-down in the board file there are none.
- Not measured: the constant offset between two receivers, weak signals, a moving boat, temperature changes, the moment when the power amplifier is really off.

### Time base measurements (26 December 2026)

The firmware's own drivers, bench program `tests/hil/time`, two Wio Tracker L1 with the added wire and one T-Beam 1W, at a window. The source of the pulses is the receiver of each board. No pulse generator and no logic analyser were used: the figures contain the error of the receiver, so the capture is at least this good. The clock reports whole microseconds.

| Measured | Wio Tracker L1 | T-Beam 1W | Wanted |
| --- | --- | --- | --- |
| Pin of the pulse | P0.02 | GPIO7 | |
| Seconds between 1000 pulses, with advertising, flash writing and 100 log lines a second: mean | 999994.006 us | 1000000.022 us | |
| Standard deviation | 0.13 us | 0.23 us | |
| Least and most | 999993 and 999995 us | 999999 and 1000001 us | 1 us, the step of the clock |
| Clock against its action timers, changes of more than 25 ns in 1156 checks (19 minutes) | not applicable | 0 | 0 |
| Pulse stopped (receiver put to sleep): `PPS_LATE`, `PPS_LOST` after the last pulse | 1.100 s, 2.100 s | not measured | 2 intervals |
| Message after its pulse at 1 Hz: median, 99 of 100, most | 121 to 123 ms, 201 ms, 241 ms | 86 ms, 117 ms, 122 ms | median below 400 ms |
| The same at 5 Hz | 120 ms, 194 ms, 375 ms | not measured | |

Error of the time without pulses, after 5 minutes with pulses (the T-Beam after 2.5 minutes):

| Conditions | 10 s | 60 s | 300 s | 600 s |
| --- | --- | --- | --- | --- |
| Wio Tracker L1, steady room temperature, two boards, worst | 1 us | 2 us | 9 us | 24 us |
| T-Beam 1W, steady room temperature | 1 us | 1 us | 2 us | 5 us |
| Wio Tracker L1 warming from 36 to 43 degrees C in 10 minutes | 1 us | 16 us | 191 us | 569 us |
| Uncertainty that `obl-core` states | 23 us | 123 us | 603 us | 1205 us |

- Below 5 us after 60 s holds at a steady temperature, not while the board warms up. The rate changed by at most 1.5 ppm there. The default of `obl-core` (2 ppm) was never exceeded and stays. **A faster change, such as a device from the sun into cold water, is not measured and could exceed it.**
- **Fault found and fixed:** the clock of the nRF52840 hung the board 268 s after the start, when the 32-bit counter passed 0 and the unused compare registers matched. Compares now interrupt only while they are in use. No test on the computer can show this; every board test of the clock therefore runs for longer than 5 minutes.
- The application itself ran for 16 minutes on a Wio Tracker L1 without a restart and reported pulses after the wait of 750 s.
- **Pull-down on every time pulse input.** It ends the false edges of the T-Beam and keeps the input quiet on a Wio without the wire.
- Receiver (L76K): 1, 2 and 5 positions a second, the systems (bit 1 BeiDou, bit 2 GLONASS, as in the maker's document), 115200 baud, sleep and wake by the pin all work. Lock on the pulse 17 s after the wake-up. A change of the systems cost the T-Beam its fix for minutes at a weak signal, so they are set at the start only.
- Without a fix the receiver gives no pulse (seen on the T-Beam after a change of the systems). A metal cover over the receiver did not take the fix away, so the covered antenna itself is not shown; the firmware reports no pulse without a fix in either case.
- UTC after a cold start by command: right from the first pulse on in 3 of 3 runs (15 minutes each, 2318 pulses, first pulse after 2 to 3 minutes). The receiver kept its supply, so it may have kept the difference between GPS time and UTC too. The wait of 750 s stays until a start after hours without any supply is measured and the owner agrees.
- Flash writing without a pause on the T-Beam (a sector about every 0.15 s) loses messages of the receiver, and the time state falls back for about 2 s. The pulses are not touched. To repeat in Phase 6 with the write rate of the real record.
- **The watchdog of the nRF52840 goes on through a software restart.** The application starts one of 30 s, so a program that is started from it has to feed it. Our bootloader (Phase 8.1) must feed it during a swap or an update over the cable.
- Dropped at the owner's suggestion: pulses made by a second board, the pulled jumper and the added false pulse. The sleep of the receiver shows the loss, the T-Beam showed real false edges, and the simulation covers both.

## To test

1. Current of the Wio Tracker with GNSS always on, and with one fix every 10 s.
2. What its bootloader does when an update is interrupted.
3. Whether the pin header is fitted, in case an SD card module is needed.
4. Timing and LoRa track with one fix every 10 s.
5. Reception right after a fast mode change of the LR2021. Measured on 25 December 2026 (T-Beam, ESP32-S3, SPI at 16 MHz, receive mode only, 200 changes each way): 0.63 ms from LoRa to HB and 0.53 ms from HB to LoRa, slowest 0.633 ms and 0.538 ms, until the chip reports that it receives. The specification leaves 1 ms. This needs an own driver that sends only the 15 commands that matter and keeps the crystal running in standby; with the crystal off in standby the change takes 1.6 to 1.7 ms, which is too long, and the general Arduino radio library needs 9 to 11 ms. Not tested yet: that packets are received without loss straight after such a change, and the change into transmission.
6. Current of a 10 Hz receiver at 1 Hz and at 10 Hz. The specification assumes only 10 % more at 10 Hz, from data sheets. If that holds, a slower rate saves memory but hardly any battery (19 December 2026, `obl-core` SPEC-PROPOSALS P20).
7. The added time pulse wire: which pin of the GNSS receiver and which free pin of the microcontroller, and whether the pulse arrives with the precision the timing needs. Answered on 25 December 2026: see "Time pulse and radio timing".
8. Whether Bluetooth to a phone carries everything a committee node hears in a race with many boats, and how long its flash bridges a lost phone link.
9. How the factory bootloader is replaced on each board (debug probe, or a one-time installer through the factory bootloader), and the flash map with the own bootloader.
