# Requirements: obl-firmware

**Defined:** 20 December 2026
**Core Value:** Every OBL device carries out what `obl-core` decides at the exact moment it asks for, on every supported board, and keeps tracking without a phone.

Requirements marked *waits for `obl-core`* or *waits for `obl-shore`* are built against a stub first and completed when the named part of that repository is delivered. The research behind this list is in `research/`.

## v1 Requirements

### Structure

- [x] **STR-01**: A developer finds every part of the firmware in one folder by kind (drivers, plain C libraries, services, roles, boards); each folder has a one-line purpose in `ARCHITECTURE.md` and holds at most 20 files
- [x] **STR-02**: A commit that breaks the layout rules is rejected by an automatic check on the PC and in CI: include direction between folders, a board name or board `#ifdef` in shared code, an `#ifdef` on a role, a role that touches a driver, a heap call
- [x] **STR-03**: A developer sets up the workspace with one `west` command; Zephyr v4.5.1 and `obl-core` are pinned to exact versions in `west.yml`, and CI fails when the manifest drifts
- [x] **STR-04**: Every build reports flash and RAM per board and per set of roles, and CI fails when a build exceeds its budget
- [x] **STR-05**: Every board and `native_sim` builds in CI on every push to `dev` and `main`
- [x] **STR-06**: Every source file carries an SPDX licence tag; third-party code lies in `third_party/` with its licence and is listed in `THIRD_PARTY.md`; code under a copyleft licence is refused
- [x] **STR-07**: `obl-core` builds as a Zephyr module inside the firmware
  - This also closes the open point of `obl-core` STR-03 (its Zephyr module was never built).
- [ ] **STR-08**: The firmware moves to Zephyr 4.6 LTS after its first bug-fix release (4.6 is planned for April 2027)

### Boards

- [x] **BRD-01**: The firmware builds and starts on the Wio Tracker L1 with OLED, using Zephyr's own board with an extension that adds the time pulse wire
- [x] **BRD-02**: The firmware builds and starts on the Wio Tracker L1 with e-ink, as a variant in the same extension
- [x] **BRD-03**: The firmware builds for the RAK4631 in CI, using Zephyr's own board with an overlay
  - No hardware tests: no board is at hand (20 December 2026).
- [x] **BRD-04**: The firmware builds and starts on the T-Beam 1W with LR2021, from this repository's own board definition (ESP32-S3, LR2021, power amplifier; it has no power management chip)
- [ ] **BRD-07**: The firmware builds and starts on the Wio Tracker L2 Pro, from this repository's own board definition
- [x] **BRD-08**: The T-Beam 1W2 is supported: by the research of Phase 2 it is the shop name of the T-Beam 1W with LR2021, so one board definition serves both; this is confirmed on the board, and a difference found there becomes a variant
- [x] **BRD-05**: Each board declares its hardware abilities (time pulse, power amplifier, USB link, screen, button, flash) and the roles it allows; a role its hardware cannot carry stops the build
- [x] **BRD-06**: Each board has a written flash map (bootloader, two image slots, settings, record) fixed before the first device is given out, and the map states the space left for records

### Bootloader and updates

- [ ] **UPD-01**: Every device starts through this project's MCUboot build, which runs only images signed with the project's key; a build signed with MCUboot's public test key cannot be released
- [ ] **UPD-02**: A new image runs on trial and must confirm itself after the self-test; otherwise the device returns to the old image at the next start
- [ ] **UPD-03**: A crew updates a device over Bluetooth only after an authenticated command from the accepted phone; the device refuses while racing or with a low battery and says why
  - *Waits for `obl-core`* for the answer to "is this boat racing" (NODE-07).
- [ ] **UPD-04**: A station's computer updates its station radio by cable with signed images; the radio refuses while racing
- [ ] **UPD-05**: A device that loses power at any moment of an update starts again with a working image
- [ ] **UPD-06**: Identity, settings and records survive an update; old formats are converted or dropped, never misread
- [ ] **UPD-07**: Before an update the device reports how many hours of record the phone has not yet copied, so the phone can fetch them first
- [ ] **UPD-08**: A developer recovers a device by holding the button at power-up and loading a signed image by cable
- [ ] **UPD-09**: The bootloader a board is sold with is replaced by a written one-time procedure for each board

### Time

- [x] **TIME-01**: The device captures each GNSS time pulse in hardware and keeps a free-running clock corrected to it, with a time quality value passed to `obl-core`
- [x] **TIME-02**: The device pairs each pulse with the right UTC second, checks that it is the previous second plus one, and claims good time only with a valid GPS-UTC offset
  - The pairing logic is `obl-core` `air/timebase` (AIR-03); the firmware supplies the pulse captures and the receiver's UTC messages, and its tests prove the result.
- [ ] **TIME-03**: A device without a time pulse plays only a tier 3 boat node and uses the derived time base of specification v0.7.1 (Timing): the second from the arrival of the GNSS message, the slot timing from packets of nodes that have a time pulse. It sends HB only while within ±30 µs of those nodes, otherwise LoRa only by random access while it knows the start of the second within ±0.7 ms, otherwise nothing. It sets `time_derived` and is never a time source for others; its time state shows "derived"
  - The rules are `obl-core`'s (mandatory module `obl_sched`, derived time base); the firmware supplies the time stamps, the GNSS message arrival and the time quality, and never sends on its own.
- [ ] **TIME-04**: A packet leaves the antenna within ±5 µs of the requested instant on boards with a time pulse, and within ±0.7 ms on tier 3 devices, measured on hardware with Bluetooth, recording and logging active
- [ ] **TIME-05**: Every received packet carries a hardware time stamp of its arrival, calibrated per chip, precise enough for the ±30 µs rule of TIME-03 (target: a few microseconds)
- [x] **TIME-06**: The firmware sets the GNSS receiver's rate, constellations, sleep and time pulse (L76K on the Wio Tracker L1)
- [x] **TIME-07**: A missing or implausible time pulse (a broken wire, a covered antenna, a glitch) is detected within two pulse intervals; the firmware then passes no more pulses to `obl-core` and shows the loss, so that sending stops as the specification requires (a device in distress may go on for 60 s)

### Radio

- [ ] **RAD-01**: Code above the drivers uses one radio interface ("first symbol on air at T", "listen on this channel from T"), implemented for SX126x, LR2021 and a simulated radio
- [ ] **RAD-02**: The SX126x driver sends and receives HB (2-GFSK, 300 kbit/s) and LoRa (SF7, 250 kHz) with the settings of specification v0.7.1
- [ ] **RAD-03**: The LR2021 driver sends and receives HB and LoRa, and uses the chip's trigger pin for the exact send instant
- [ ] **RAD-04**: The output power never exceeds the limit of the board and the region; on boards with a power amplifier the requested level is mapped to chip and amplifier settings, and sending stops when the board overheats
- [ ] **RAD-05**: The device sends only with a known region, and its duty-cycle counters per band survive a reset
- [ ] **RAD-06**: Every radio driver passes the same contract tests as the simulated radio

### obl-core integration

- [ ] **CORE-01**: One thread owns `obl-core`; hardware events (time, fix, packet, command) reach it through one bounded queue, and the services carry out its actions. No firmware code decides message types, slots or race state
- [ ] **CORE-02**: The firmware implements `obl-core`'s four port interfaces (crypto, keystore, random, storage) with PSA Crypto, Zephyr storage and the hardware random generator
- [ ] **CORE-03**: Every event and action carries the device's own microsecond clock; this time unit contract is agreed with `obl-core`
  - *Waits for `obl-core`* Phase 4 (air timing and time base).
- [ ] **CORE-04**: The firmware runs the real `obl-core` node at a pinned commit; a feature `obl-core` has not delivered when its plan runs is built against a stub and named in `DECISIONS.md`
- [ ] **PRV-01**: A host tool gives a new device its OBL address and device certificate over USB, once; the device makes its own key pair, and the private key never leaves it

### Roles

- [ ] **ROLE-01**: A user chooses the role on the device, or from the phone on boards without a screen, among the roles its board allows; the role is stored, applied after a restart and refused while racing
- [ ] **ROLE-02**: Build options leave out the roles a board never plays
- [ ] **ROLE-03**: The active role shows on the home page and in the LED patterns
- [ ] **ROLE-04**: A committee, mark or station module acts as such only with a certificate from the race officer's phone; without one it only listens
  - *Waits for `obl-core`* SPEC-PROPOSALS P23.
- [ ] **ROLE-05**: A boat tracker works as a complete device: joins, sends its track, records, shows its status
- [ ] **ROLE-06**: A mark works as a complete device: operated from the phone, long autonomy, found on the water with the identify command
- [ ] **ROLE-07**: A safety boat works as a complete device: strong alerts, bearing and distance to an emergency (ACT-03)

### Joining a regatta

- [ ] **JOIN-01**: The device shows its OBL address as a QR code and as text on its screen; a board without a screen carries it on a label
- [ ] **JOIN-02**: A crew joins a regatta through the phone: the device receives the signed package over Bluetooth, `obl-core` checks it, and the device reports accepted or rejected with the reason
  - *Waits for `obl-core`* NODE-09 and SPEC-PROPOSALS P22.
- [ ] **JOIN-03**: A crew joins on the device alone, by choosing with the button a regatta heard on the radio
  - *Waits for `obl-core`* NODE-10.
- [ ] **JOIN-04**: A crew accepts or rejects an invitation with the button, or with the phone app acting as the button
- [ ] **JOIN-05**: The device shows its join state: not joined, invited, joined (with the regatta), left
- [ ] **JOIN-06**: A crew leaves a regatta from the menu, with confirmation

### Status and controls

- [ ] **UI-01**: One status record (joined, GNSS, time, battery, recording, radio activity, phone link, racing, alert) is shown with the same meaning by OLED, e-ink, LEDs and the phone
- [ ] **UI-02**: A screen has at most five pages (home, regatta, identity with QR code, power and record, device information); e-ink refreshes in a low-priority thread and never delays a radio slot
- [ ] **UI-03**: A board with LEDs only uses one fixed set of at most six LED patterns, the same on every board and documented on one page
- [ ] **UI-04**: The button follows one grammar: short press wakes or moves on, long press selects, held while the start screen shows it enters service mode; every menu item is reachable with the one button; each call for help has its own press pattern and is never ended by the same one; a hold never calls for help; power off is a hold of 5 s with a filling bar (the LED without a screen), confirmed by exactly one press, also while racing, and is refused while an own call is active
- [ ] **UI-05**: The device shows "ready to race" only when it is joined, its fix and time are good, battery and record space are enough, and no update is pending
- [ ] **UI-06**: While racing, the screen shows only what the event's display settings allow
  - *Waits for `obl-core`* (display settings; specification v0.7.1 ARMS.9).
- [ ] **UI-07**: Alerts (emergency, assistance asked, low battery, memory full, time lost) are shown on screen, LEDs and buzzer where present, and acknowledged with the button
- [ ] **UI-08**: The phone can make a device blink and beep, so a crew or race officer can identify it

### Crew actions

- [ ] **ACT-01**: A crew asks for assistance (2 short, 2 long, 2 short presses, with a cancel countdown), reports an emergency (3 long, with a cancel countdown) and sends a distress (SOS, at once) from the device, and ends each of them there, all without a phone
- [ ] **ACT-02**: A crew declares retirement from the device, with confirmation
- [ ] **ACT-03**: A safety boat sees the bearing and distance to an emergency position
  - The messages of ACT-01 to ACT-03 are delivered by `obl-core` (its Phase 7.1).

### On-board record

- [ ] **REC-01**: A boat or safety boat device records its track in flash in closed blocks; after a reset or brown-out at most the open block is lost
  - *Waits for `obl-core`* SPEC-PROPOSALS P19 (block layout and signature).
- [ ] **REC-02**: The record rate is a setting of each race, chosen by the race committee: a base rate (0.1, 0.2, 0.5 or 1 Hz) and at most 5 Hz around starts and marks. The device follows it as far as its memory allows, lowers the detail first, and can record five days; outside a regatta nothing is recorded unless the crew opts in
  - The base rate comes in the start sequence (`obl-core` D-91). *Waits for `obl-core`* for a rate of its own near marks; until then the phone or the device menu sets that one.
- [ ] **REC-03**: When the record is full, blocks are overwritten in this order: those the server confirmed, those a phone holds, then the rest, oldest first in each group
- [ ] **REC-04**: The device reports the hours left at the current rate and the time of its oldest unconfirmed block
- [ ] **REC-05**: A phone reads the record over Bluetooth, resumes after a break, and confirms what it holds
- [ ] **REC-06**: A club station at the slipway reads a boat's record over Bluetooth, without a phone on the boat
- [ ] **REC-07**: A computer reads the record over USB with a host tool
- [ ] **REC-08**: The record is never erased by accident: no erase while racing, erasing unread blocks needs a separate confirmed action, and a factory reset keeps it
- [ ] **REC-09**: Storage is kept in three groups (identity, settings, records), with a format version in every block
- [ ] **REC-10**: Gap events (power on and off, restart, memory full, GNSS lost and regained) are passed to `obl-core` when they happen

### Phone link

- [ ] **LINK-01**: A crew opens a pairing window with the button; bonded phones are listed and can be removed; the link is encrypted
  - *Waits for `obl-core`* for how a phone is accepted (NODE-08).
- [ ] **LINK-02**: One phone controls the device at a time, through one framed pipe with fragmentation, flow control and resume; the firmware carries what `obl-core` and `obl-shore` define and does not look inside
- [ ] **LINK-03**: The device keeps working when the link is lost and reconnects without losing state
- [ ] **LINK-04**: An accepted phone gets the position of the device about once a second, so that an app can use it in place of its own GPS; heading, speed and course only when the display settings of the event permit them

### Committee node

- [ ] **CMT-01**: A committee node keeps received, sent and status records in flash in the `obl-shore` Shore Link format, safe against power loss, and frees them up to the number the phone confirms
  - *Waits for `obl-shore`* (Shore Link in C).
- [ ] **CMT-02**: A committee node passes the phone over Bluetooth the same records a station passes its computer over USB, and resumes after a lost link
- [ ] **CMT-03**: A committee node takes commands from the accepted phone as `obl-core` events and returns the result
- [ ] **CMT-04**: A committee node shows the phone link state and the minutes of flash left before the oldest records are overwritten
- [ ] **CMT-05**: When the flash of a committee node is full, decisions and sent records are kept longest
- [ ] **CMT-06**: A device runs as committee node only with a time pulse
- [ ] **CMT-07**: Bluetooth throughput from a committee node to one iPhone and two Android phones is measured for a race with 150 boats, in the foreground and in the background, and written in `DECISIONS.md`

### Station radio

- [ ] **STN-01**: A station radio passes everything it hears and sends to its computer over USB as Shore Link batches, with frame check, sequence numbers and acknowledgements
  - *Waits for `obl-shore`* (Shore Link in C, USB framing).
- [ ] **STN-02**: A station radio carries out commands from its computer (send, listen, apply a plan, report status) through `obl-core`
- [ ] **STN-03**: A station radio tells its computer its address (also its USB serial number), role, versions and time quality
- [ ] **STN-04**: Without its computer a station radio keeps time and keeps listening, holds a short ring of records, and resumes the sequence when the computer returns
- [ ] **STN-05**: LEDs on a station radio show whether its computer is connected and when packets are heard

### Power

- [ ] **PWR-01**: The device shows its battery level in percent, from a filtered voltage that is not read during a send burst, and its charging state
- [ ] **PWR-02**: Low battery comes in two steps: a warning, then a critical level at which the open record block is closed and the settings saved; tracking goes on until the cut-off
- [ ] **PWR-03**: A device can be put in ship mode (off, woken by the button), and when not racing it idles at low power while still listening for invitations
- [ ] **PWR-04**: A LoRa-only tier 3 device has a long-race mode: one fix every 10 s with sleep in between, sending within ±0.7 ms from its own clock, and a time quality that says so
- [ ] **PWR-05**: The current of each board in each mode is measured and written in `DECISIONS.md`

### Diagnostics and service

- [ ] **DIAG-01**: Device information (address, board, role, firmware and `obl-core` versions, bootloader and image slot state, reset reason, flash use) is shown on screen and given over Bluetooth and USB
- [ ] **DIAG-02**: A log kept across resets holds the reason of the last fault, is readable from the phone or USB, and contains no positions
- [ ] **DIAG-03**: A self-test at power-up and on demand checks radio, GNSS, time pulse, flash, display and battery
- [ ] **DIAG-04**: In service mode a radio test sends a burst at low power, scans signal strength and counts packets; it is refused while racing and stays within the power limit
- [ ] **DIAG-05**: A factory reset, confirmed twice and refused while racing, leaves the regatta and clears settings and phone pairings, but keeps identity, keys and the record
- [ ] **DIAG-06**: A watchdog restarts a stalled device, and the record resumes

### Tests

- [ ] **TEST-01**: The whole firmware runs on `native_sim` with a simulated radio between processes and GNSS replayed from recorded 1 Hz race tracks
- [ ] **TEST-02**: Each test level states what it can show; timing and radio are tested on the boards with a logic analyser (1000 sends: mean, spread, worst case) under Bluetooth, recording and logging load
- [ ] **TEST-03**: Hardware tests on the boards run before the design they decide is fixed (send instant, holdover, full-power sending on a low battery, update with a power cut, internal flash stall), and their results are written in `DECISIONS.md`

## v2 Requirements

Deferred. Tracked but not in the current roadmap.

### Storage

- **V2-01**: Records on a microSD card where a board has one (five days at 10 Hz on the T-Beam 1W)
- **V2-02**: Read-out as a USB drive that shows the record as files

### Updates

- **V2-03**: Updates over Wi-Fi where a board has it, after the Bluetooth path is proven
- **V2-04**: Delta updates

### Crew

- **V2-05**: Battery check against the regatta dates ("enough for 8 h")
- **V2-06**: Start countdown on the racing screen, where the display settings allow it
- **V2-07**: A map of the other boats, perhaps on the Wio Tracker L2 only, within the display settings. The code that works out where to draw a boat (smooth moves, stale, gone, past track) was finished in `obl-core` commit e1f6440, module `track`, and then removed there (D-110); it needs an `obl-core` of that commit or later
- **V2-08**: A collision alert, only an idea so far. It would use the position prediction that stays in `obl-core` (`obl_ebr_predict_mm`). Open: how to avoid false alarms between boats that race close together

## Out of Scope

| Feature | Reason |
|---------|--------|
| Protocol logic (messages, slots, race state, cryptography rules) | Lives in `obl-core`; the firmware only carries out its actions |
| Station and server programs on the computer | Live in `obl-shore` |
| Race logic, ranking, scoring | Lives in `obl-ranking`; also not allowed on a boat while racing |
| The phone app | Own repository |
| PlatformIO, Arduino, ESP-IDF firmware | Zephyr is the first firmware target; another can be added later |
| Hardware design | Existing boards only; the time pulse wire on the Wio Tracker L1 is the only change |
| Messaging and free text between crews | Not race tracking; costs airtime in slots planned in advance |
| Routing between user devices (mesh) | Breaks the slot plan; relaying is `obl-core` logic with its own slots |
| Wi-Fi configuration portal or web server on the device | A security surface that fails on a boat without network; the phone configures over Bluetooth |
| Maps, routes and navigation on the device | Memory and display cost; ARMS.9 limits what a boat may see while racing |
| Radio settings changed by the crew | Settings come from the signed regatta package; a wrong setting disturbs other events |
| Remote administration of devices over the radio | A new attack path; certified committee commands of `obl-core` only |
| Automatic updates without a phone command | Contradicts the decision that an update starts only on a command and never while racing |
| Several phones controlling one device at once | Conflicting commands and unclear trust; a second phone may only read |
| Translated menus, local clock and time zones | Flash on the small board; the device works in UTC, the phone shows local time |
| Scripts or plugins on the device | Safety, size and the evidence value of the record |
| Cloud accounts or user profiles on the device | The regatta package links the device to its entry |
| Position sharing outside a regatta | Positions outside an event are private |
| Fitness statistics and track browsing on the device | Not the product; the read-out takes the record to the phone |
| Satellite or mobile emergency link | Hardware outside the product; OBL emergency messages go to committee and safety boats |

## Traceability

Created with the roadmap on 20 December 2026. Hardware measurement requirements sit in the phase whose design they decide (see the table in `ROADMAP.md`): TIME-04, TEST-02 and TEST-03 in Phase 4, PWR-05 in Phase 6, CMT-07 in Phase 7.

| Requirement | Phase | Status |
|-------------|-------|--------|
| STR-01 | Phase 1 | Complete |
| STR-02 | Phase 1 | Complete |
| STR-03 | Phase 1 | Complete (CI run of 21 December 2026) |
| STR-04 | Phase 1 | Complete |
| STR-05 | Phase 1 | Complete (CI run of 21 December 2026) |
| STR-06 | Phase 1 | Complete |
| STR-07 | Phase 1 | Complete (CI run of 21 December 2026) |
| STR-08 | Phase 11 | Pending |
| BRD-01 | Phase 2 | Complete |
| BRD-02 | Phase 2 | Complete |
| BRD-03 | Phase 2 | Complete |
| BRD-04 | Phase 2 | Complete |
| BRD-05 | Phase 2 | Complete |
| BRD-06 | Phase 2 | Complete |
| BRD-07 | Phase 2 | Pending |
| BRD-08 | Phase 2 | Complete |
| UPD-01 | Phase 8.1 | Pending |
| UPD-02 | Phase 8.1 | Pending |
| UPD-03 | Phase 9 | Pending |
| UPD-04 | Phase 10 | Pending |
| UPD-05 | Phase 8.1 | Pending |
| UPD-06 | Phase 9 | Pending |
| UPD-07 | Phase 9 | Pending |
| UPD-08 | Phase 8.1 | Pending |
| UPD-09 | Phase 8.1 | Pending |
| TIME-01 | Phase 3 | Complete |
| TIME-02 | Phase 3 | Complete |
| TIME-03 | Phase 5 | Pending |
| TIME-04 | Phase 4 | Pending |
| TIME-05 | Phase 4 | Pending |
| TIME-06 | Phase 3 | Complete |
| TIME-07 | Phase 3 | Complete |
| RAD-01 | Phase 4 | Pending |
| RAD-02 | Phase 4 | Pending |
| RAD-03 | Phase 4 | Pending |
| RAD-04 | Phase 4 | Pending |
| RAD-05 | Phase 5 | Pending |
| RAD-06 | Phase 4 | Pending |
| CORE-01 | Phase 5 | Pending |
| CORE-02 | Phase 5 | Pending |
| CORE-03 | Phase 5 | Pending |
| CORE-04 | Phase 5 | Pending |
| PRV-01 | Phase 5 | Pending |
| ROLE-01 | Phase 7 | Pending |
| ROLE-02 | Phase 5 | Pending |
| ROLE-03 | Phase 7 | Pending |
| ROLE-04 | Phase 10 | Pending |
| ROLE-05 | Phase 8 | Pending |
| ROLE-06 | Phase 10 | Pending |
| ROLE-07 | Phase 10 | Pending |
| JOIN-01 | Phase 7 | Pending |
| JOIN-02 | Phase 8 | Pending |
| JOIN-03 | Phase 8 | Pending |
| JOIN-04 | Phase 8 | Pending |
| JOIN-05 | Phase 8 | Pending |
| JOIN-06 | Phase 8 | Pending |
| UI-01 | Phase 7 | Pending |
| UI-02 | Phase 7 | Pending |
| UI-03 | Phase 7 | Pending |
| UI-04 | Phase 7 | Pending |
| UI-05 | Phase 7 | Pending |
| UI-06 | Phase 7 | Pending |
| UI-07 | Phase 7 | Pending |
| UI-08 | Phase 7 | Pending |
| ACT-01 | Phase 8 | Pending |
| ACT-02 | Phase 8 | Pending |
| ACT-03 | Phase 10 | Pending |
| REC-01 | Phase 6 | Pending |
| REC-02 | Phase 6 | Pending |
| REC-03 | Phase 6 | Pending |
| REC-04 | Phase 6 | Pending |
| REC-05 | Phase 8 | Pending |
| REC-06 | Phase 8 | Pending |
| REC-07 | Phase 9 | Pending |
| REC-08 | Phase 6 | Pending |
| REC-09 | Phase 6 | Pending |
| REC-10 | Phase 6 | Pending |
| LINK-01 | Phase 7 | Pending |
| LINK-02 | Phase 7 | Pending |
| LINK-03 | Phase 7 | Pending |
| LINK-04 | Phase 7 | Pending |
| CMT-01 | Phase 10 | Pending |
| CMT-02 | Phase 10 | Pending |
| CMT-03 | Phase 10 | Pending |
| CMT-04 | Phase 10 | Pending |
| CMT-05 | Phase 10 | Pending |
| CMT-06 | Phase 10 | Pending |
| CMT-07 | Phase 7 | Pending |
| STN-01 | Phase 10 | Pending |
| STN-02 | Phase 10 | Pending |
| STN-03 | Phase 10 | Pending |
| STN-04 | Phase 10 | Pending |
| STN-05 | Phase 10 | Pending |
| PWR-01 | Phase 6 | Pending |
| PWR-02 | Phase 6 | Pending |
| PWR-03 | Phase 6 | Pending |
| PWR-04 | Phase 6 | Pending |
| PWR-05 | Phase 6 | Pending |
| DIAG-01 | Phase 9 | Pending |
| DIAG-02 | Phase 9 | Pending |
| DIAG-03 | Phase 9 | Pending |
| DIAG-04 | Phase 9 | Pending |
| DIAG-05 | Phase 9 | Pending |
| DIAG-06 | Phase 9 | Pending |
| TEST-01 | Phase 5 | Pending |
| TEST-02 | Phase 4 | Pending |
| TEST-03 | Phase 4 | Pending |

**Coverage:**

- v1 requirements: 107 total
- Mapped to phases: 107
- Unmapped: 0

---
*Requirements defined: 20 December 2026*
*Last updated: 25 December 2026, with the plans of Phases 2 to 11*
