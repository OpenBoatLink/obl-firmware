# Roadmap: obl-firmware

## Overview

The firmware grows in layers, with a hardware test at the start of each layer that decides a design.

Phase 1 builds the structure and the automatic checks, so that all later code is well organised from the first commit. Phases 2 to 4 are the hardware layers: boards and flash map, then the time base, then the radio drivers. Up to Phase 8 the boards keep their factory bootloader; Phase 8.1 replaces it with our own, before updates (Phase 9) and before any device is given out (decided 25 December 2026). Phase 5 connects `obl-core`. Phase 6 adds storage, record and power. Phase 7 adds the phone link, status and controls. Phase 8 completes the boat tracker with joining, read-out and crew actions. Phase 9 adds updates and service. Phase 10 completes the station, committee, mark and safety boat devices. Phase 11 moves to Zephyr 4.6 LTS after April 2027.

`obl-core` has delivered its node (its Phases 1 to 7.1, checked on 25 December 2026), so the firmware uses the real node from Phase 5 on. A stub is written only for what is still missing when a plan runs: the on-board record and race reports (`obl-core` Phase 8) and the heading and display part (Phase 8.1). Each phase names what it waits for in its "Depends on" line. [CONTRACTS.md](CONTRACTS.md) fixes the names and calls that the phases share.

Inside a phase, interfaces and simulation come first and need no board; measurements on the boards come last. Phase 5 needs only the first plans of Phases 3 and 4, so it can run beside their measurements. Those first plans (03-01, 04-01) need no board of Phase 2 either. The pin of `obl-core` moves in 03-01, since the first pinned commit has an empty time base.

Twelve phases (Phase 8.1 included) carry 107 requirements and five kinds of device. This is more than the usual size for standard granularity, because the scope is the full set of devices (decided 20 December 2026).

### Hardware bench

There is no separate bench phase. The bench runs beside the phases:

- The rig (logic analyser, pulse generator, synthetic load for Bluetooth, recording and logging) starts in Phase 3 with the pulse capture test.
- Phase 4 owns the 1000-send test and the list of five hardware tests.
- Phases 6, 7 and 11 repeat the 1000-send test with the real load of their own work.

Where each hardware measurement requirement belongs:

| Requirement | Phase | Why there |
|-------------|-------|-----------|
| TIME-04 | Phase 4 | The send instant decides the radio design (hardware chain or interrupt) |
| TEST-02 | Phase 4 | The test method and the first runs of the 1000-send test |
| TEST-03 | Phase 4 | Collects the five results in `DECISIONS.md`. The update power-cut test runs in Phase 8.1, so its row stays open until then, and the holdover test in Phase 3. Send instant, full power on a low battery and internal flash stall run in Phase 4, before the record design of Phase 6 is fixed |
| PWR-05 | Phase 6 | The current per mode decides the long-race mode and the low-battery steps |
| CMT-07 | Phase 7 | Phone throughput decides the link design (L2CAP or GATT), which the committee node of Phase 10 uses |

## Phases

**Phase Numbering:**

- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Structure and checks** - Folders, west manifest, layout check, size gate, licence check and CI (CI green on 21 December 2026)
- [ ] **Phase 2: Boards and flash map** - The boards start our firmware on their factory bootloader, with a written flash map in which our MCUboot is proven to fit
- [ ] **Phase 3: Time base and GNSS** - Pulse capture, UTC second pairing, time quality and pulse loss detection
- [ ] **Phase 4: Radio drivers and timing bench** - SX126x and LR2021 drivers, exact send instant, arrival stamps, measured on the boards
- [ ] **Phase 5: obl-core integration and roles skeleton** - One queue to the real `obl-core` node, ports, derived time base, role registry, provisioning, scenario tests
- [ ] **Phase 6: Storage, record and power** - Signed-block record in flash, overwrite order, battery steps, long-race mode
- [ ] **Phase 7: Phone link, status and controls** - Pairing, framed pipe, one status on every display, one-button grammar, alerts
- [ ] **Phase 8: Boat tracker: joining, read-out and crew actions** - Join by phone or on the device, assistance and retirement, record read-out
- [ ] **Phase 8.1: Own bootloader** - Signed MCUboot on every board, trial and return, recovery, release keys, power cuts during an update
- [ ] **Phase 9: Updates and service** - Gated update over Bluetooth, self-test, device information, log, radio test, factory reset
- [ ] **Phase 10: Station, committee, mark and safety boat** - The four remaining devices, with Shore Link, certificates and emergency bearing
- [ ] **Phase 11: Move to Zephyr 4.6 LTS** - One move to the LTS release, with every result repeated

## Phase Details

### Phase 1: Structure and checks

**Goal**: A developer can set up the workspace with one command, find every part of the firmware in its folder, and have the layout rules, the size budget and the licences checked automatically from the first commit
**Depends on**: Nothing (first phase)
**Requirements**: STR-01, STR-02, STR-03, STR-04, STR-05, STR-06, STR-07
**Success Criteria** (what must be TRUE):

  1. One `west` command sets up the workspace; `west.yml` pins Zephyr v4.5.1 and `obl-core` to exact versions, and CI fails when the manifest drifts
  2. A deliberate violation (a board name in shared code, an include in the wrong direction, a role that touches a driver, an `#ifdef` on a role, a heap call) is rejected by the layout check on the PC and in CI, and each rule has a test file that proves it
  3. `obl-core` builds as a Zephyr module inside the firmware, and the empty application builds in CI on every push to `dev` and `main` for `native_sim`, the Wio Tracker L1 and the T-Beam 1W (a first, small board folder); the RAK4631 is named in the same job file and switched on in Phase 2
  4. Every build prints flash and RAM per board and per set of roles, and CI fails when a build is over its budget
  5. Every source file has an SPDX tag, third-party code lies in `third_party/` and is listed in `THIRD_PARTY.md`, code under a copyleft licence is refused, and `ARCHITECTURE.md` gives every folder a one-line purpose with at most 20 files in it

**Plans**: 8/8 plans executed in 7 waves

Plans:

- [x] 01-01-PLAN.md — Tracer: placeholders removed, `layout.toml`, the layout check with its first rule and test, generated `docs/architecture.md`
- [x] 01-02-PLAN.md — In obl-core: a Zephyr CI job on v4.5.1 and the notes of its Zephyr files (wave 1, parallel to 01-01)
- [x] 01-03-PLAN.md — `west.yml` with exact pins, the empty application, the board binding, `THIRD_PARTY.md`, a required local ARM build
- [x] 01-04-PLAN.md — Minimal T-Beam 1W board folder
- [x] 01-05-PLAN.md — Layout rules for folders, includes, roles, boards and heap calls, one test file each
- [x] 01-06-PLAN.md — Remaining layout rules, SPDX and licence checks; all 17 rules exist
- [x] 01-07-PLAN.md — Size check against `budgets.toml` and the manifest drift check
- [x] 01-08-PLAN.md — CI workflow, devcontainer, README setup block and the check that keeps them equal; first-build results in DECISIONS.md

**Research flag**: Researched on 20 December 2026 (01-RESEARCH.md). Both first-build checks passed on Zephyr 4.4.2: `obl-core` builds as a Zephyr module, and a Kconfig default taken from a devicetree property works; CI repeats them on v4.5.1. `native_sim` runs on Linux only, so the developer PC needs WSL2 or a container.

### Phase 2: Boards and flash map

**Goal**: Every first board starts this firmware over USB, declares its abilities and has a written flash map in which our own bootloader is proven to fit
**Depends on**: Phase 1
**Requirements**: BRD-01, BRD-02, BRD-03, BRD-04, BRD-05, BRD-06, BRD-07, BRD-08
**Success Criteria** (what must be TRUE):

  1. The Wio Tracker L1 (OLED and e-ink), the T-Beam 1W with LR2021 (also sold as 1W2) and the Wio Tracker L2 Pro each build in CI, those at hand start on the board, and the RAK4631 builds in CI (no board at hand for tests); the boards print their identity and blink an LED; each board declares its abilities and the roles it allows, and a role its hardware cannot carry stops the build
  2. Each board has a written flash map (bootloader, two image slots, settings, record) fixed before the first device is given out, and the map states the space left for records; on the Wio Tracker L1 the second slot lies in the external flash
  3. The record, the outbox and the kept RAM already have their final addresses, and MCUboot together with the application has been built once in the final map of the Wio Tracker L1, the smallest board, with both sizes recorded

**Plans**: 4 plans in 3 waves

Plans:

- [x] 02-01-PLAN.md — Wio Tracker L1 on its factory bootloader, board abilities, fit check with MCUboot on the computer (wave 1)
- [x] 02-02-PLAN.md — T-Beam, e-ink variant and RAK4631; flash maps written down and checked (wave 2)
- [x] 02-03-PLAN.md — Board definition of the Wio Tracker L2 Pro from the maker's documents (wave 3)
- [x] 02-04-PLAN.md — On the boards: start over USB, LED, console, external flash, module print (needs a person) (wave 3)

**Research flag**: Researched on 25 December 2026 (02-RESEARCH.md).

### Phase 3: Time base and GNSS

**Goal**: A device with a time pulse knows the UTC second and the instant inside each second, and says how good its time is, or that it has none
**Depends on**: Phase 2
**Requirements**: TIME-01, TIME-02, TIME-06, TIME-07
**Success Criteria** (what must be TRUE):

  1. Each pulse of the GNSS receiver is captured in hardware on the nRF52840 and on the ESP32-S3, a free-running clock follows it, and the capture jitter measured with a pulse generator and a logic analyser is written in `DECISIONS.md`
  2. Each pulse is paired with the right UTC second and checked as "previous second plus one", and the device claims good time only with a valid GPS-UTC offset, shown by replaying recorded GNSS output
  3. The device sets the receiver's rate, constellations, sleep and time pulse at start (L76K on the Wio Tracker L1)
  4. A pulled wire, a covered antenna or a glitch is detected within two pulse intervals and reported at once as a lower time quality; the holdover without pulses is measured and written in `DECISIONS.md`

**Plans**: 3 plans in 3 waves

Plans:

- [x] 03-01-PLAN.md — Time path without a board: interfaces, simulated time and receiver, queue, `gnss_feed`; pin of `obl-core` moves (wave 1)
- [x] 03-02-PLAN.md — Time and receiver drivers for both chips, bench program (wave 2)
- [ ] 03-03-PLAN.md — On the boards: pulse, pairing, holdover (needs a person) (wave 3)
**Research flag**: Needs research and hardware spikes before planning. ESP32-S3 pulse capture on the MCPWM unit (the S3 has no event matrix); chip select of the SPI master in hardware on the nRF52840; L76K command set; which receiver pin and which free microcontroller pin carry the added wire (`DECISIONS.md` test 6).

### Phase 4: Radio drivers and timing bench

**Goal**: Both radio families send a packet at an exact instant and give every received packet an exact arrival time, and the numbers are measured on the boards under load
**Depends on**: Phase 3
**Requirements**: RAD-01, RAD-02, RAD-03, RAD-04, RAD-06, TIME-04, TIME-05, TEST-02, TEST-03
**Success Criteria** (what must be TRUE):

  1. Code above the drivers uses one radio interface, and the SX126x driver, the LR2021 driver and the simulated radio pass the same contract tests
  2. The Wio Tracker L1 and the T-Beam 1W exchange HB (2-GFSK, 300 kbit/s) and LoRa (SF7, 250 kHz) packets with the settings of specification v0.7.1 (those of v0.7), in both directions; the RAK4631 builds with the same SX126x driver
  3. On a logic analyser, 1000 sends per board show the mean, spread and worst case of the send instant: within ±5 µs on boards with a time pulse, within ±0.7 ms for tier 3 devices, with synthetic Bluetooth, flash-write and logging load active; the report states what each test level (`native_sim`, board, logic analyser) can show
  4. Every received packet carries a hardware arrival stamp, calibrated per chip, and its error is measured against the ±30 µs rule of the derived time base
  5. The output power never exceeds the limit of the board and the region, sending stops when a board with a power amplifier overheats, and `DECISIONS.md` holds the results of the five hardware tests of TEST-03 (update with a power cut, open until Phase 8.1; holdover, send instant, full power on a low battery, internal flash stall)

**Plans**: 5 plans in 5 waves

Plans:

- [ ] 04-01-PLAN.md — Radio interface, simulated radio, job executor (wave 1)
- [ ] 04-02-PLAN.md — SX126x driver on both chips (wave 2)
- [ ] 04-03-PLAN.md — LR2021 driver and front end of the T-Beam (wave 3)
- [ ] 04-04-PLAN.md — First bench: both radio families talk, arrival times calibrated (needs a person) (wave 4)
- [ ] 04-05-PLAN.md — 1000-send test and the tests that decide designs (needs a person) (wave 5)
**Research flag**: Needs research and hardware spikes before planning. Timed send on the SX126x under Bluetooth load (hardware chain from compare to SPI start on the nRF52840, or interrupt fallback); LR2021 trigger pin with a timer compare; LR2021 DC-DC versus LDO sensitivity; spectrum and heat of the 1 W board.

### Phase 5: obl-core integration and roles skeleton

**Goal**: Hardware events reach `obl-core` through one queue and its actions are carried out, so that a boat node runs end to end on `native_sim` and on a board, and a device never sends when its time does not allow it
**Depends on**: the first plans of Phases 3 and 4 (interfaces and simulation); its board run needs both phases complete. `obl-core` Phases 2 to 7.1 are delivered; the pin moves to a pushed commit with green CI
**Requirements**: CORE-01, CORE-02, CORE-03, CORE-04, PRV-01, TIME-03, RAD-05, ROLE-02, TEST-01
**Success Criteria** (what must be TRUE):

  1. On `native_sim`, a scenario with the simulated radio between processes and a replayed 1 Hz race track sends and receives the packets that the `obl-core` node asks for, the layout check shows that only the components listed for it use `obl-core` headers, and a review confirms that no firmware code decides message types, slots or race state
  2. One thread owns `obl-core`; time, fix, packet and command events reach it through one bounded queue, every event carries the device's own microsecond clock, and the engine turns the UTC second and slot of a send action into that clock
  3. The four ports (crypto, keystore, random, storage) work with PSA Crypto, Zephyr storage and the hardware random generator, and the time of one ECDSA P-256 check on the Wio Tracker L1 is measured
  4. A device without a time pulse works only as a tier 3 boat on the derived time base, shows "derived" and is never a time source; when a pulse is lost, sending stops as the specification requires, shown by removing the pulse on a board and in the simulation; a device with no known region never sends, and its duty-cycle counters per band survive a reset
  5. Build options leave out the roles a board never plays, and the size of each role set is reported per board
  6. A new device gets its address and certificate once from a host tool over USB, and its private key never leaves it

**Plans**: 4 plans in 4 waves

Plans:

- [ ] 05-01-PLAN.md — The real node sends its first HB packet on `native_sim`; four ports; first store (wave 1)
- [ ] 05-02-PLAN.md — Receive path, derived time, pulse loss, region, duty counters (wave 2)
- [ ] 05-03-PLAN.md — Role registry, boat role, size per role set, provisioning (wave 3)
- [ ] 05-04-PLAN.md — On two boards: signature time, step time, receiver jitter (needs a person) (wave 4)
**Research flag**: Standard patterns; the time contract is the one of `obl/node.h` (CONTRACTS section 1). One short measurement: ECDSA P-256 verify time on the Cortex-M4.

### Phase 6: Storage, record and power

**Goal**: A boat device keeps its track safely in flash within its storage budget and manages its battery, so that after a reset or a flat battery at most the open block is lost
**Depends on**: Phase 2 (flash map), Phase 5; `obl-core` Phase 8, plan 08-04 (module `app/log`: signed blocks, recovery, order of overwriting). The flash port, record profile and power plans do not wait for it
**Requirements**: REC-01, REC-02, REC-03, REC-04, REC-08, REC-09, REC-10, PWR-01, PWR-02, PWR-03, PWR-04, PWR-05
**Success Criteria** (what must be TRUE):

  1. Identity, settings and records live in three groups with a format version in every block; the record is never erased by accident: no erase while racing, and erasing unread blocks needs a separate confirmed action
  2. Power cuts at random points and wrap-around tests lose at most the open block; power on and off, restart, memory full, and GNSS lost and regained are passed to `obl-core` as gap events when they happen; the 1000-send test of Phase 4 repeated with record writes active stays inside its limits
  3. The record follows the profile of the race (base rate 0.1 to 1 Hz, at most 5 Hz around starts and marks), lowers it when the memory would not last, can cover five days, and nothing is recorded outside a regatta unless the crew opts in; when the record is full, blocks the server confirmed are overwritten first, then those a phone holds, then the rest, oldest first in each group; the device reports the hours left at the current rate and the time of its oldest unconfirmed block
  4. The device shows its battery in percent from a filtered voltage that is not read during a send burst, and its charging state; a low battery has two steps, and at the critical step the open record block is closed and the settings saved while tracking goes on until the cut-off; ship mode and a low-power idle that still listens for invitations work
  5. A LoRa-only tier 3 device in long-race mode takes one fix every 10 s with sleep in between and sends within ±0.7 ms from its own clock, with a time quality that says so; the current of each board in each mode is written in `DECISIONS.md`

**Plans**: 4 plans in 4 waves

Plans:

- [ ] 06-01-PLAN.md — Signed record blocks, power cuts, full memory (wave 1)
- [ ] 06-02-PLAN.md — Rate profile, gap events, erase guard, certificates over a restart (wave 2)
- [ ] 06-03-PLAN.md — Battery steps, off and idle, long-race mode (wave 3)
- [ ] 06-04-PLAN.md — On the boards: real flash, send test beside writes, currents (needs a person) (wave 4)
**Research flag**: No spike left: the overwrite order is part of `obl-core` `app/log`, so FCB is not used for the track. The quiet-window rule for internal flash comes from the Phase 4 flash stall result.

### Phase 7: Phone link, status and controls

**Goal**: A crew pairs a phone, sees the same status on the screen, the LEDs and the phone, and operates the device with one button
**Depends on**: Phase 6 (`obl-core` parts delivered: pairing NODE-08, display settings SVC-01)
**Requirements**: LINK-01, LINK-02, LINK-03, LINK-04, UI-01, UI-02, UI-03, UI-04, UI-05, UI-06, UI-07, UI-08, ROLE-01, ROLE-03, JOIN-01, CMT-07
**Success Criteria** (what must be TRUE):

  1. A crew opens a pairing window with the button, bonded phones are listed and can be removed, and the link is encrypted; one phone controls the device at a time through one framed pipe with fragmentation, flow control and resume; after a lost link the device keeps tracking and reconnects without losing state, and the 1000-send test stays inside its limits with the link active
  2. Bluetooth throughput to one iPhone and two Android phones is measured for a race with 150 boats, in the foreground and in the background, and the result is written in `DECISIONS.md`
  3. One status record has the same meaning on OLED, e-ink, LEDs and the phone; a screen has at most five pages, including the address as a QR code and as text; a board with LEDs only uses one fixed set of at most six patterns, documented on one page; e-ink refresh never delays a radio slot
  4. The button follows one grammar (short press moves on, long press selects, held while the start screen shows it enters service mode), every menu item is reachable with it, each call for help has its own press pattern, a hold never calls for help, and power off is a hold of 5 s with a filling bar, confirmed by exactly one press; the role is chosen on the device, or from the phone on a board without a screen, stored, applied after a restart, refused while racing, and shown on the home page and in the LED patterns
  5. "Ready to race" shows only when the device is joined, fix and time are good, battery and record space are enough and no update is pending; alerts (emergency, assistance asked, low battery, memory full, time lost) show on screen, LEDs and buzzer where present and are acknowledged with the button; while racing the screen shows only what the event's display settings allow; the phone can make a device blink and beep

**Plans**: 5 plans in 5 waves

Plans:

- [ ] 07-01-PLAN.md — Framed pipe, one session, resume by record number, test tool (wave 1)
- [ ] 07-02-PLAN.md — Controls and the one status record, LEDs, buzzer, alerts (wave 2)
- [ ] 07-03-PLAN.md — Screens, QR code, menu, role choice (wave 3)
- [ ] 07-04-PLAN.md — Pairing, key proof, accepted phones, live position, Bluetooth on the ESP32-S3 (wave 4)
- [ ] 07-05-PLAN.md — With real phones: throughput and send timing with the link active (needs a person) (wave 5)
**Research flag**: Needs research and a hardware spike before planning. Throughput with one iPhone and two Android phones in the foreground and the background; L2CAP channel against GATT; Bluetooth blob build step and licence on the ESP32-S3; QR code readability on the 128 x 64 OLED. The spike needs a phone-side test tool (the phone app is another project).
**UI hint**: yes

### Phase 8: Boat tracker: joining, read-out and crew actions

**Goal**: A boat tracker is a complete device: a crew joins a regatta by phone or on the device, asks for help or retires from the device, and the record is read out afterwards
**Depends on**: Phase 7 (`obl-core` parts delivered: joining, crew actions; start and finish reports come with `obl-core` Phase 8)
**Requirements**: JOIN-02, JOIN-03, JOIN-04, JOIN-05, JOIN-06, ACT-01, ACT-02, ROLE-05, REC-05, REC-06
**Success Criteria** (what must be TRUE):

  1. A crew joins a regatta through the phone: the device receives the signed package over Bluetooth, `obl-core` checks it, and the device reports accepted or rejected with the reason
  2. A crew joins on the device alone by choosing with the button a regatta heard on the radio, and accepts or rejects an invitation with the button or with the phone app acting as the button
  3. The device shows its join state (not joined, invited, joined with the regatta, left), and a crew leaves a regatta from the menu with a confirmation
  4. A crew asks for assistance, reports an emergency and sends a distress by three different press patterns and ends each of them on the device, without a phone, and declares retirement with a confirmation
  5. A phone reads the record over Bluetooth, resumes after a break and confirms what it holds, a club station at the slipway reads the record without a phone on the boat, and a boat tracker works from joining through track, record and status to read-out on every board that allows the role

**Plans**: 3 plans in 3 waves

Plans:

- [ ] 08-01-PLAN.md — Join, leave and remember a regatta by phone, invitation or device (wave 1)
- [ ] 08-02-PLAN.md — Crew actions and race wiring without a phone (wave 2)
- [ ] 08-03-PLAN.md — Record read-out by phone and at the slipway; trial with two devices (wave 3)
**Research flag**: Standard patterns.
**UI hint**: yes

### Phase 8.1: Own bootloader

**Goal**: Every board starts through this project's own signed bootloader, and a device never ends up without a working image
**Depends on**: Phase 8 (moved here from Phase 2 by the owner on 25 December 2026). No device leaves the bench before this phase is done
**Requirements**: UPD-01, UPD-02, UPD-05, UPD-08, UPD-09
**Success Criteria** (what must be TRUE):

  1. A device runs only images signed with the project key; an unsigned image, a wrong signature and an image signed with MCUboot's public test key are refused, and a release build cannot use the test key
  2. A new image runs on trial and returns to the old one when it does not confirm; power cuts at many random points of an update always leave a working image, and the result is written in `DECISIONS.md`
  3. A developer recovers a device by holding the button at power-up and loading a signed image by cable (Wio Tracker L2 Pro: by the download mode of its chip), and the one-time procedure that replaces each factory bootloader is written and has been done on one device of each board at hand

**Plans**: 3 plans in 3 waves

Plans:

- [ ] 08.1-01-PLAN.md — MCUboot by default on every board, final flash map, trial and confirm (wave 1)
- [ ] 08.1-02-PLAN.md — Recovery by button and cable, release keys, release check, test tools for updates (wave 2)
- [ ] 08.1-03-PLAN.md — On the boards: bootloader installed, updates, power cuts, recovery (needs a person) (wave 3)

**Research flag**: Researched on 25 December 2026 (02-RESEARCH.md, sections 4 to 7). The largest open risk is the image swap with a slot in the external flash of the Wio Tracker L1, which has no upstream example; it is seen on a board only here.

### Phase 9: Updates and service

**Goal**: A crew or a developer can update, inspect and test a device safely, by phone over the air or by cable
**Depends on**: Phase 8.1 (`obl-core` part delivered: `obl_node_firmware_update_allowed`)
**Requirements**: UPD-03, UPD-06, UPD-07, REC-07, DIAG-01, DIAG-02, DIAG-03, DIAG-04, DIAG-05, DIAG-06
**Success Criteria** (what must be TRUE):

  1. A crew starts an update over Bluetooth only with an authenticated command from the accepted phone; the device refuses while racing or with a low battery and says why, and before the update it reports the hours of record the phone has not yet copied
  2. A self-test at power-up and on demand checks radio, GNSS, time pulse, flash, display and battery; a new image confirms itself only after the self-test passes, otherwise the device returns to the old image at the next start; a power cut during an update over Bluetooth still leaves a working image; identity, settings and records survive the update, and old formats are converted or dropped, never misread
  3. Device information (address, board, role, firmware and `obl-core` versions, bootloader and image slot state, reset reason, flash use) is shown on the screen and given over Bluetooth and USB; a log kept across resets holds the reason of the last fault, contains no positions and is readable from the phone or USB; a computer reads the record over USB with a host tool
  4. In service mode a radio test sends a burst at low power, scans signal strength and counts packets, is refused while racing and stays within the power limit
  5. A factory reset, confirmed twice and refused while racing, leaves the regatta and clears settings and phone pairings but keeps identity, keys and the record; a watchdog restarts a stalled device and the record resumes

**Plans**: 3 plans in 3 waves

Plans:

- [ ] 09-01-PLAN.md — Self-test, device information, kept log, watchdog (wave 1)
- [ ] 09-02-PLAN.md — Gated update over Bluetooth, confirm, factory reset (wave 2)
- [ ] 09-03-PLAN.md — Service by cable and radio test (wave 3)
**Research flag**: Standard patterns (gated MCUmgr transfer over Bluetooth, confirm after self-test). The power-cut test of Phase 8.1 is repeated through the Bluetooth path.

### Phase 10: Station, committee, mark and safety boat

**Goal**: A station radio, a committee node, a mark and a safety boat each work as a complete device
**Depends on**: Phases 7, 8 and 9; Shore Link as defined in specification v0.7.1, Appendix H (written here from the text); `obl-core` Phase 8 for the answers of a committee node (certificates and emergency messages are delivered)
**Requirements**: STN-01, STN-02, STN-03, STN-04, STN-05, CMT-01, CMT-02, CMT-03, CMT-04, CMT-05, CMT-06, ROLE-04, ROLE-06, ROLE-07, ACT-03, UPD-04
**Success Criteria** (what must be TRUE):

  1. A station radio passes everything it hears and sends to its computer over USB as Shore Link batches with frame check, sequence numbers and acknowledgements, carries out the computer's commands (send, listen, apply a plan, report status) through `obl-core`, and tells the computer its address (also its USB serial number), role, versions and time quality
  2. Without its computer a station radio keeps time and keeps listening, holds a short ring of records and resumes the sequence when the computer returns; LEDs show whether the computer is connected and when packets are heard; the computer updates the radio by cable with signed images, and the radio refuses while racing
  3. A device runs as a committee node only with a time pulse; it keeps received, sent and status records in flash in the Shore Link format, safe against power loss, frees them up to the number the phone confirms, and when the flash is full keeps decisions and sent records longest
  4. A committee node passes the phone over Bluetooth the same records a station passes its computer over USB, resumes after a lost link, takes commands from the accepted phone as `obl-core` events and returns the result, and shows the link state and the minutes of flash left before the oldest records are overwritten
  5. A committee, mark or station module acts as such only with a certificate from the race officer's phone and otherwise only listens; a mark is operated from the phone, has long autonomy and is found on the water with the identify command; a safety boat gives strong alerts and shows bearing and distance to an emergency position

**Plans**: 5 plans in 5 waves

Plans:

- [ ] 10-01-PLAN.md — Station: Shore Link batches to its computer (wave 1)
- [ ] 10-02-PLAN.md — Commands of the computer, role certificate, update by cable (wave 2)
- [ ] 10-03-PLAN.md — Committee node: outbox in flash, link to the accepted phone, large fleets (wave 3)
- [ ] 10-04-PLAN.md — Committee answers, mark and safety boat (wave 4)
- [ ] 10-05-PLAN.md — The four roles on boards (needs a person) (wave 5)
**Research flag**: Standard patterns for the station USB link, with the framing agreed with `obl-shore`. The committee node uses the Phase 7 throughput result. Open: how the USB link is shared between Shore Link and the update by cable. Plans are one per role: station first (needs only USB), then committee (needs the Phase 7 link and the time pulse), then mark and safety boat.

### Phase 11: Move to Zephyr 4.6 LTS

**Goal**: The firmware runs on Zephyr 4.6 LTS with every result unchanged, and devices already given out take the new images
**Depends on**: Phase 10, and the calendar: after April 2027 (planned release of Zephyr 4.6) and its first bug-fix release
**Requirements**: STR-08
**Success Criteria** (what must be TRUE):

  1. `west.yml` pins Zephyr 4.6 LTS at an exact version, every board and `native_sim` builds in CI, the layout check and the size gate pass with budgets re-set from measured sizes, and the licence list in `THIRD_PARTY.md` is up to date
  2. The hardware tests (1000 sends, holdover, update with a power cut) are repeated on every board with results inside the same limits, written in `DECISIONS.md`
  3. An image built on Zephyr 4.6 is accepted by the bootloader of devices already given out (built on Zephyr 4.5.1), and keeps their identity, settings and record

**Plans**: 1 plan in 1 wave

Plans:

- [ ] 11-01-PLAN.md — Move to Zephyr 4.6 LTS as a list of gates (wave 1)
**Research flag**: Read the Zephyr 4.6 release and migration notes first (LoRa API, nrfx GPPI, board names). The bootloader cannot be changed over the air, so image compatibility with the old bootloader is a gate.

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 8.1 → 9 → 10 → 11

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Structure and checks | 8/8 | Complete | 2026-12-21 |
| 2. Boards and flash map | 1/4 | In progress | - |
| 3. Time base and GNSS | 0/3 | Planned | - |
| 4. Radio drivers and timing bench | 0/5 | Planned | - |
| 5. obl-core integration and roles skeleton | 0/4 | Planned | - |
| 6. Storage, record and power | 0/4 | Planned | - |
| 7. Phone link, status and controls | 0/5 | Planned | - |
| 8. Boat tracker: joining, read-out and crew actions | 0/3 | Planned | - |
| 8.1. Own bootloader | 0/3 | Planned | - |
| 9. Updates and service | 0/3 | Planned | - |
| 10. Station, committee, mark and safety boat | 0/5 | Planned | - |
| 11. Move to Zephyr 4.6 LTS | 0/1 | Planned | - |
