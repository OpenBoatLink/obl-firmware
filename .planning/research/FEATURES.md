# Feature Landscape

**Domain:** Firmware of race tracking devices for sailing (boat tracker, committee node, station radio, mark, safety boat) on Zephyr, with LoRa and 2-GFSK radio, GNSS, Bluetooth LE, a small screen or LEDs, and a button
**Researched:** 2026-12-20
**Overall confidence:** MEDIUM

| Part | Confidence | Why |
|------|------------|-----|
| Project facts (requirements, decisions, proposals) | HIGH | Read from the planning files of `obl-core`, `obl-shore` and this repository |
| Wio Tracker L1 hardware | HIGH | Zephyr board documentation |
| T-Beam 1W hardware | MEDIUM | Vendor wiki and press; the LR2021 variant is listed under a separate product name, so check the exact board |
| RAK4631 hardware | LOW | Not checked; screen, button and LEDs depend on the base board |
| What users expect from device categories | MEDIUM | Knowledge of product categories (not one source per claim) |
| Zephyr and MCUboot facilities | MEDIUM | Checked on the project pages; details to confirm in the phase that builds each one |

## How to read this file

**Owner** says who does the work:

- **FW**: the firmware alone (drivers, storage, screen, button, power).
- **FW+core**: `obl-core` decides, the firmware shows the result or carries it out. No protocol logic goes into the firmware.
- **FW+shore**: the firmware uses a format of `obl-shore` (Shore Link, `link-c`). It supplies the transport and the flash.

**Roles:** boat (boat tracker), cmte (committee node), stn (station radio), mark, safe (safety boat).

**Board classes:**

| Class | What it is | Boards in this repository | Known facts |
|-------|-----------|---------------------------|-------------|
| small | Small battery board, no power amplifier, no internet link | Wio Tracker L1; RAK4631 | Wio: nRF52840, 1.3 inch OLED (132x64) or 2.13 inch e-ink, one user button plus a 5-way trackball, one user LED, a passive buzzer, battery divider, charger status inputs, 2 MB external flash, 792 KB for firmware, Bluetooth, USB. RAK4631: nRF52840 module; LEDs only unless the base board adds more (to verify) |
| pa | Power amplifier, larger battery | T-Beam 1W LR2021 | ESP32-S3, 16 MB flash, microSD slot, 1.3 inch OLED, a few buttons, Bluetooth and Wi-Fi, 1 W amplifier, battery on a separate cell (whether the board charges it is to verify) |
| usb | Station radio on USB power | Any board with a USB link | Powered and read out by a Linux computer; no battery features |

`native_sim` (PC, simulated radio) is a test target, not a class.

**Complexity:** LOW = one driver or one screen page. MEDIUM = several parts work together, or a state machine with timeouts. HIGH = storage, timing or safety questions that need design and tests on hardware.

## What the benchmark categories teach

No product is named. Five categories were looked at for what users expect of the device itself.

| Category | What users expect | Lesson for OBL |
|----------|-------------------|----------------|
| Race tracking pods and dinghy GNSS loggers | Switch on and forget; one button; a few LEDs; a full day of battery; read-out by cable or app | The usual failures are a flat battery, forgetting to start recording, and not knowing whether it records. OBL needs a clear "ready" state |
| Line-start sailing instruments | Large glanceable display; buttons that work with gloves and wet hands; long press for mode changes; updates through a phone app | One-button grammar with long presses; no precise double clicks |
| Sports watches and GNSS loggers | Recording indicator; storage-full warning; battery modes; power-off confirmation; update only with enough battery | Same expectations apply; add a battery threshold before an update |
| Consumer LoRa asset trackers and personal beacons | Pairing with an app; a code on the device or box; a "find my device" blink or beep; ship mode; a fixed LED vocabulary; update with rollback | Matches decisions 18 to 19 December 2026 (QR code, button, phone) |
| Industrial GNSS and radio nodes | Serial or USB protocol; device information; log; self-test; factory reset | Needed for the station radio and for the factory |

The unusual part of OBL is evidence: a signed on-board record that stands up in a protest (P19). No category above offers it. It is the differentiator of the product, although the requirements make it mandatory for tier 1 and 2 devices.

## Table Stakes

Table stakes are features that OBL requires or that users assume. Missing them makes the device feel broken.

### A. Identity and joining a regatta

| ID | Feature | Roles | Boards | Owner | Complexity | Notes |
|----|---------|-------|--------|-------|------------|-------|
| F-JOIN-1 | Show the OBL address as QR code and as text. Boards without a screen carry it on a label | all | all | FW | LOW | Needed by `obl-core` NODE-09 and P22 item 6. On a 132x64 OLED a small QR code is possible but hard to scan; e-ink is better. A QR encoder costs a few KB of flash. Reachable from the menu at any time, also while racing |
| F-JOIN-2 | Join through the phone: receive the signed regatta package over Bluetooth, hand it to `obl-core` to verify, store it, report the result to the phone | boat, safe, mark, cmte | all | FW+core | MEDIUM | The package is a few hundred bytes plus a certificate chain, so it needs fragmentation. Result codes: accepted, bad signature, expired, not for this device. Stored in the settings group (F-REC-8) and kept until the end date |
| F-JOIN-3 | Join on the device alone: list the regattas heard, pick one with the button | boat, safe | small and pa with screen | FW+core | MEDIUM | NODE-10, P23 item 3. The list is built by `obl-core`. The firmware draws a scrolling list and sends the choice back. A board with LEDs only cannot pick; it joins through the phone or by invitation |
| F-JOIN-4 | Accept an invitation with the button | boat, safe, mark | all with a button | FW+core | LOW | P22 item 6. The invitation arrives over Bluetooth or by radio. Show it on screen or with the "invitation" LED pattern. Short press accepts, long press rejects, a timeout drops it. Without a button the phone app acts as the button |
| F-JOIN-5 | Show the state of joining: not joined, invited, joined (short regatta name or last digits of the event ID), left | all | all | FW+core | LOW | `obl-core` reports a few fixed states (`obl-core` ARCHITECTURE section 3); the firmware only renders them |
| F-JOIN-6 | Leave the regatta by menu, with confirmation | boat, safe, mark | all | FW+core | LOW | The automatic leave after the end date is core logic |
| F-JOIN-7 | Receive the role certificate of a committee, mark or station module from the phone of the race officer | cmte, mark, stn | all | FW+core | MEDIUM | P23 item 2. Only from the accepted phone. Show "certified as committee until date". Selecting a role on the device gives no authority without this (see F-ROLE-3) |

### B. Status shown to the crew

| ID | Feature | Roles | Boards | Owner | Complexity | Notes |
|----|---------|-------|--------|-------|------------|-------|
| F-UI-1 | One abstract status record, rendered by several backends (OLED, e-ink, LEDs, phone over Bluetooth) | all | all | FW | MEDIUM | Fields: joined state, GNSS state, time state, battery and charging, recording state and hours left, radio activity, phone link, racing flag, active alert. Written once, so every board shows the same meaning. This is the main structural feature of this area |
| F-UI-2 | Screen pages for OLED and e-ink: home, regatta, identity (QR), power and record, device information. At most five pages, short press moves on | all with screen | small, pa | FW | MEDIUM | OLED: switch off after a timeout, wake with the button. E-ink: refresh only on change, use partial refresh, run it in a low-priority thread so that the long refresh never delays a radio slot |
| F-UI-3 | LED vocabulary for boards with LEDs only: at most six patterns, the same meaning on every board, documented on one page | all | small (LED-only), pa, usb | FW | LOW | See the draft vocabulary below. One LED is enough for the minimum; two or three make it clearer |
| F-UI-4 | GNSS state in three steps: no fix, fix, fix good enough (RTK or accuracy level where the receiver gives it) | all but stn | all | FW | LOW | Satellite count and accuracy on a page for the crew |
| F-UI-5 | Time state in three steps: no time, time derived from packets, time from the pulse of the receiver. Passes the quality value to `obl-core` | boat, cmte, safe, mark, stn | all | FW+core | MEDIUM | A committee node must not run with derived time, so it shows a warning |
| F-UI-6 | Recording state: recording, not recording, memory almost full, hours left at the current rate | boat, safe, mark | all with record | FW+core | LOW | P20 item 3: the device reports hours it can hold and the age of its oldest unconfirmed block |
| F-UI-7 | Radio activity: brief flicker for a received packet, a short flash for an own send. Rate-limited | all | all | FW | LOW | Proves to the crew that the radio lives. Must not cost battery or dazzle at night |
| F-UI-8 | Racing screen shows only what the display settings of the event allow | boat, safe | all with screen | FW+core | MEDIUM | v0.7 ARMS.9 forbids using the device to obtain other information while racing (`obl-core` SPEC-PROPOSALS P20, Limits). The display settings come from `obl-core`; the firmware must not add pages that leak more |
| F-UI-9 | Alerts: emergency, assistance asked, low battery, memory full, time lost. Invert screen or fast LED, short beep where a buzzer exists, acknowledge with the button | all | all | FW+core | MEDIUM | The emergency code and its position come from `obl-core` (P39). The firmware raises, shows and acknowledges |
| F-UI-10 | Brightness and screen timeout, night-friendly | all with screen | small, pa | FW | LOW | Fixed steps, not a settings page |

Draft LED vocabulary (to be fixed in the phase that builds it):

| Meaning | Pattern |
|---------|---------|
| Off, or sleeping | Dark; the button wakes it |
| On, not joined, no problem | One slow blink every 4 s |
| Ready: joined, fix good, time good, battery good | Two short blinks every 4 s |
| Joined, something missing | Three short blinks every 4 s; the status page or the phone says what |
| Invitation or pairing waiting | Fast blink until the press or the timeout |
| Alert | Fast alternate blink; a buzzer beeps where one exists |

### C. Button handling

| ID | Feature | Roles | Boards | Owner | Complexity | Notes |
|----|---------|-------|--------|-------|------------|-------|
| F-BTN-1 | One-button grammar: short press = wake or next, long press (about 1 s) = select or confirm, hold at power-up = service mode. Nothing else | all | all | FW | LOW | Feedback (a blink or a beep) at the moment the long-press threshold is reached. Debounce in the input driver. No double click, no timed windows shorter than a second: crews wear gloves |
| F-BTN-2 | Menu with at most six items per role, every item reachable with the one button | all | small, pa | FW | MEDIUM | Items: identity, join or leave, role, record read-out state, device information, service. A board with a 5-way trackball may offer shortcuts, but the one-button path must work alone |
| F-BTN-3 | Power off by long hold with an on-screen countdown; while racing it needs a second confirmation | all | all | FW+core | LOW | The racing state comes from `obl-core` (one answer to "is this boat racing?") |
| F-BTN-4 | Service mode at power-up (diagnostics, recovery), and factory reset from there with confirmation | all | all | FW | LOW | Not reachable during a race: a device that is powered up while racing skips it |
| F-BTN-5 | Wake from sleep on the button | all | all | FW | LOW | Needed for ship mode (F-PWR-4) |

### D. On-board recording

| ID | Feature | Roles | Boards | Owner | Complexity | Notes |
|----|---------|-------|--------|-------|------------|-------|
| F-REC-1 | Append-only record in flash. Blocks of at most one minute, closed and flushed; after a reset or brownout the record resumes and at most the open block is lost | boat, safe (tier 1 and 2 must; tier 3 optional); mark, cmte optional | small, pa | FW+core | HIGH | The block format, hash chain and signature are `obl-core` (P19, `app/log`; the signature goes through the keystore port). The firmware supplies the storage port: raw flash partition, sector allocation, power-fail safety |
| F-REC-2 | Take the rate from the event: 0.1, 0.2, 0.5, 1 Hz or every fix. Outside a regatta record nothing by default | boat, safe, mark | all with record | FW+core | LOW | The rate changes only what is stored, not what is sent (`obl-core` ARCHITECTURE section 3). Positions outside an event are private, so recording while not joined is an opt-in menu item, not the default |
| F-REC-3 | Overwrite only when full, in this order: blocks the server confirmed, blocks a phone holds, the others, oldest first in each group | boat, safe | small, pa | FW+core | HIGH | P20 item 1. The order is not first-in-first-out, so storage needs a per-sector state. NOR flash allows clearing bits without an erase, so a state flag can be written in place; this needs a design and a wear check |
| F-REC-4 | Report capacity: hours the record can hold at the current rate, and the time of the oldest unconfirmed block | boat, safe | small, pa | FW+core | LOW | P20 item 3. Shown on the device (F-UI-6) and sent to the phone |
| F-REC-5 | Read-out over Bluetooth: stream blocks by number, resume after a break at the next number, the phone confirms, the device marks the blocks "held by phone" | boat, safe | all with Bluetooth | FW+core | MEDIUM | P20 item 4. A club read-out point ashore uses the same exchange |
| F-REC-6 | Read-out over USB cable with a host tool | boat, safe, mark | small, pa | FW | MEDIUM | "Handing over the device" in the draft sailing instruction of P20 item 2. CSV is made on the host from the binary record; it is open whether `obl-core` APP-04 means a CSV export on the device |
| F-REC-7 | Never erase the record by accident. No erase while racing; erasing unread blocks needs a separate confirmed action; factory reset keeps the record unless asked | boat, safe | all | FW | LOW | The draft rule says a boat "shall not reset or erase the device" before the read-out |
| F-REC-8 | Three storage groups with a format version in every block: identity (always kept), settings (kept or converted), records (may be dropped after read-out or retention) | all | all | FW | MEDIUM | `obl-core` NODE-07. The firmware owns the layout of the flash partitions and the migration at start-up |
| F-REC-9 | Gap events: power on and off, restart, memory full, GNSS lost and regained, passed to `obl-core` to record | boat, safe | all with record | FW+core | LOW | P19 item 2. The firmware raises the events at the moment they happen |

Storage budget per board (calculated; the 16 or 35 bytes per fix come from the planning files):

| Board | Memory for records | What it holds |
|-------|-------------------|---------------|
| Wio Tracker L1 | 2 MB external flash, less the room for updates | At 16 B per fix: 0.1 Hz for 5 days (0.7 MB) fits; 0.2 Hz fits only if no 800 KB is kept for updates; 0.5 Hz and 1 Hz do not. With signed blocks at about 35 B per fix every figure is 2.2 times higher |
| T-Beam 1W | 16 MB flash, less firmware and update room | At 35 B per fix and 10 Hz one race day of 8 hours needs about 10 MB, so one day fits and five days do not. Five days need the microSD card or an offload to a phone each day. At 1 Hz five race days (about 5 MB) fit |

### E. Committee node without internet

| ID | Feature | Roles | Boards | Owner | Complexity | Notes |
|----|---------|-------|--------|-------|------------|-------|
| F-CMT-1 | Store-and-forward log of Shore Link records in flash: received, sent, status. Power-fail safe, freed up to the log number the phone confirms | cmte | small, pa | FW+shore | HIGH | Record encoding comes from `obl-shore` `link-c`, not from the firmware. Size, from the figures of `obl-shore` ARCHITECTURE section 3: 2 MB holds about 30 minutes of a 30-boat race but only about 3 minutes with 150 boats. A 16 MB board holds eight times as much |
| F-CMT-2 | Pass the same records over Bluetooth that a station passes over USB: framing, flow control, resume after a lost link | cmte | small, pa | FW+shore | HIGH | DECISIONS "same records over USB and Bluetooth". A 150-boat race is about 14 KB/s (calculated: 360 packets/s, about 40 B each); Bluetooth can carry that, but phone background rules and connection intervals must be tested (DECISIONS test 7) |
| F-CMT-3 | Receive commands from the phone as events for `obl-core`, return the result | cmte | all | FW+core | MEDIUM | NODE-06. Only from the accepted phone. The race officer's signature on race messages is checked by `obl-core` and the station library, not by the firmware |
| F-CMT-4 | Show the link and the backlog: phone linked, minutes of flash left before the oldest records are overwritten | cmte | small, pa | FW | LOW | The one number a race officer needs when the phone is lost |
| F-CMT-5 | Backlog policy when flash is full: decisions and sent records are kept longest | cmte | small, pa | FW+shore | MEDIUM | Decisions are small and cannot be rebuilt. The rule is defined by `obl-shore`; the firmware keeps the log in two classes |
| F-CMT-6 | Time warning: the node runs as committee only with the pulse of the receiver | cmte | small (with the added wire), pa | FW+core | LOW | See F-UI-5 |

### F. Station radio on USB power

| ID | Feature | Roles | Boards | Owner | Complexity | Notes |
|----|---------|-------|--------|-------|------------|-------|
| F-STN-1 | USB serial link to the Linux computer carrying Shore Link batches, with a frame check, sequence numbers and acknowledgements from the host | stn | usb | FW+shore | MEDIUM | `obl-shore` says a batch goes out at the end of F1 and F3 (twice per second), and an urgent packet at once. A host that comes back asks for the sequence number it missed |
| F-STN-2 | Commands from the host: send these bytes at that time, listen on this channel, apply this plan, report status | stn | usb | FW+core | MEDIUM | Packets are built and signed on the radio device from host commands (`obl-core` NODE-06 and `obl-shore` section 9). The firmware only carries the commands to `obl-core` |
| F-STN-3 | Handshake and device information: address, role, versions, time quality. The USB serial number is the OBL address | stn | usb | FW | LOW | The host program finds and recognises the device by it |
| F-STN-4 | Stand-alone behaviour: keep time and keep listening without a host, hold a short ring of records, resume the sequence when the host returns | stn | usb | FW+shore | MEDIUM | `obl-shore` ARCHITECTURE section 3: a small station keeps a ring buffer and state in flash, saved every 60 s |
| F-STN-5 | Time quality in every batch header | stn | usb | FW+shore | LOW | Shore Link batch field "quality of the time" |
| F-STN-6 | Update by cable from the host | stn | usb | FW | MEDIUM | The rule "update only on a command from the phone" is about over-the-air updates. A cable update from the station program needs its own, explicit decision |
| F-STN-7 | LED activity for host connected and packets heard | stn | usb | FW | LOW | A station without a screen still needs to show life |

### G. Updates over the air

| ID | Feature | Roles | Boards | Owner | Complexity | Notes |
|----|---------|-------|--------|-------|------------|-------|
| F-OTA-1 | Signed images only. The bootloader checks the signature with a key that the application cannot change | all | all | FW | MEDIUM | MCUboot signs with a private key and checks against public keys built into the bootloader. Check downgrade protection in the phase that builds it |
| F-OTA-2 | Test boot, then confirm. If the new image does not confirm, the bootloader returns to the old one | all | all | FW | MEDIUM | MCUboot reverts an image that is not marked "ok" before the next reboot. The application confirms only after the self-test (F-DIAG-3) and a run of some minutes |
| F-OTA-3 | Start only on an authenticated command from the phone; refuse while racing; refuse below a battery threshold; report the reason | all | small, pa | FW+core | MEDIUM | DECISIONS and NODE-07. The racing answer comes from `obl-core`. The threshold is open (DECISIONS "proposed") |
| F-OTA-4 | Transfer over Bluetooth with Zephyr's standard management protocol (SMP), behind the gate of F-OTA-3 | all | small, pa | FW | MEDIUM | SMP has a Bluetooth transport and phone libraries exist. The gate means the image upload is not reachable without the command. Flash cost on the small board must be measured |
| F-OTA-5 | Identity, settings and records survive an update; old formats are converted or dropped, never misread | all | all | FW | MEDIUM | Needs F-REC-8 |
| F-OTA-6 | Report unconfirmed record hours before accepting the update, so that the phone can fetch the record first | boat, safe | all with record | FW+core | LOW | DECISIONS "proposed": the phone fetches the track first |
| F-OTA-7 | Recovery in the bootloader: hold the button at power-up, accept signed images only | all | all | FW | LOW | MCUboot serial recovery over UART or USB, entered with a button. DECISIONS test 2: what the Wio bootloader does when an update breaks off |

The small board is the hard case. The Wio Tracker L1 has about 792 KB for firmware, so two images side by side get about 396 KB each, and `obl-core` alone is sized at 256 KB. A secondary slot in the external 2 MB flash would give more room to the application, but it takes room from the records. MCUboot notes that different sector sizes in the two slots need the slower scratch-based swap. The choice belongs to the phase that measures the build size.

### H. Power

| ID | Feature | Roles | Boards | Owner | Complexity | Notes |
|----|---------|-------|--------|-------|------------|-------|
| F-PWR-1 | Battery level in percent, from a filtered voltage and a battery curve, not read during a send burst | all battery roles | small, pa | FW | MEDIUM | The Wio has a divider on an ADC pin that must be switched on for the read. The level goes to the screen, the phone and the status record of stations |
| F-PWR-2 | Charging indication: charging, full, no battery | all battery roles | small, pa | FW | LOW | The Wio charger is hardware controlled; the firmware only reads its two status inputs. On the T-Beam it depends on the power chip and the battery used |
| F-PWR-3 | Low battery in two steps: warning, then a critical level at which the open record block is closed and the settings saved. Tracking goes on until the cut-off | all battery roles | small, pa | FW | MEDIUM | A tracker that goes quiet is worse than one that warns. The thresholds are draft values to measure |
| F-PWR-4 | Ship mode: off with button wake, and a low-power idle state when not racing (screen off, GNSS in standby, Bluetooth advertising slowly) | all battery roles | small, pa | FW | MEDIUM | Zephyr device power management; the Wio GNSS driver supports standby and resume. A device that is not racing must still listen for the invitation and the event settings, so idle is not off |
| F-PWR-5 | Long-race mode: the receiver gives one fix every 10 s and sleeps between | boat, mark | small | FW+core | HIGH | DECISIONS "proposed". A 32 kHz crystal of 20 ppm drifts 20 microseconds per second, so about 0.2 ms in 10 s, inside the 0.7 ms of a LoRa-only tier 3 device (calculated; the crystal value is to be checked). It cannot meet the 5 microseconds of HB. The time quality has to tell `obl-core` that the time comes from holdover. Needs DECISIONS tests 1 and 4 |
| F-PWR-6 | On USB power run at full rate and show "external power" | all | pa, usb | FW | LOW | |
| F-PWR-7 | Output power guard: a power limit per board and region; the requested level is mapped to the amplifier setting and never exceeds the limit | boat, cmte, mark, safe | pa | FW | MEDIUM | A 1 W amplifier is a regulatory and heat risk. Default to a conservative limit; a temperature check switches sending off above a limit. The vendor warns that the antenna must be fitted before power |

### I. Diagnostics

| ID | Feature | Roles | Boards | Owner | Complexity | Notes |
|----|---------|-------|--------|-------|------------|-------|
| F-DIAG-1 | Device information: address, board and hardware revision, role, firmware version and commit, `obl-core` version, specification version, bootloader and slot state, uptime, reset reason, flash use per group | all | all | FW | LOW | On screen, over Bluetooth and over USB. The first thing a support person asks for |
| F-DIAG-2 | Log kept over a reset, with the reason of the last fault and of watchdog resets; readable from the phone or USB. Contains no positions | all | all | FW | MEDIUM | Zephyr logging with a retained buffer. Positions outside an event are private, so logs stay free of them |
| F-DIAG-3 | Self-test at power-up and on demand: radio chip answers, GNSS sends valid data, time pulse seen, flash read and write, display found, battery sane | all | all | FW | MEDIUM | Short result on the LED or screen, details on the phone. It is also what confirms an update (F-OTA-2) |
| F-DIAG-4 | Radio test in service mode only: send a burst at low power on a test channel, scan RSSI, count packets. Refused while racing | all | all | FW | MEDIUM | Needed to bring up boards and drivers (DECISIONS: earlier test program). Obeys the power guard of F-PWR-7 |
| F-DIAG-5 | Factory reset: leave the regatta, clear settings and phone pairings. Identity and keys stay; the record stays unless erased separately | all | all | FW | LOW | Confirmed twice; not while racing |
| F-DIAG-6 | Watchdog and fault recovery: a task watchdog, restart, and the record resumes | all | all | FW | MEDIUM | A frozen tracker on a race day is the worst case |
| F-DIAG-7 | Build for `native_sim` with a simulated radio, and GNSS input replayed from recorded 1 Hz race tracks | all | native_sim | FW | MEDIUM | Required by PROJECT. The replay also allows an indoor demonstration |

### K. Phone link over Bluetooth

| ID | Feature | Roles | Boards | Owner | Complexity | Notes |
|----|---------|-------|--------|-------|------------|-------|
| F-LINK-1 | Pairing window opened by the button; bonded phones listed and removable; an encrypted link with secure connections | all | all | FW+core | MEDIUM | NODE-08: commands only from a phone the crew accepted. How a phone is accepted is open in `obl-core`. A device with a screen can show a passkey; a device without one needs a code on its label |
| F-LINK-2 | One generic framed pipe: fragmentation, flow control, resume. The firmware does not look inside | all | all | FW | MEDIUM | The content (package, record blocks, commands, Shore Link records) is defined by `obl-core` and `obl-shore`. This keeps protocol logic out of the firmware |
| F-LINK-3 | The device keeps working when the link is lost; reconnect without loss of state | all | all | FW | LOW | NODE-06 |
| F-LINK-4 | One controlling phone at a time | all | all | FW | LOW | Simplest safe rule |

### L. Role selection

| ID | Feature | Roles | Boards | Owner | Complexity | Notes |
|----|---------|-------|--------|-------|------------|-------|
| F-ROLE-1 | Each board declares its abilities: time pulse, amplifier, USB link, flash size, screen, button. The abilities decide which roles the menu offers | all | all | FW | MEDIUM | PROJECT: build options leave out roles a board never plays; the build size is measured on every build |
| F-ROLE-2 | Choose the role on the device, or from the phone for boards without a screen. Stored, applied after a restart, refused while racing | all | all | FW+core | MEDIUM | A change of role leaves the regatta. NODE-02: the role is a configuration of the node |
| F-ROLE-3 | Show the active role on the home page and in the LED vocabulary | all | all | FW | LOW | A committee module left in the boat role is a typical mistake |
| F-ROLE-4 | Role is not authority: a committee, mark or station module acts as such only with a certificate from the organizer (P23 item 2) | cmte, mark, stn | all | FW+core | MEDIUM | Without a certificate it listens only. To be confirmed with `obl-core` |

## Differentiators

Features that are not required but set the product apart. They fit the core value: the device does its job without a phone and delivers trustworthy data.

| ID | Feature | Value | Roles | Boards | Owner | Complexity | Notes |
|----|---------|-------|-------|--------|-------|------------|-------|
| D-1 | Ready check: one screen or one LED state that says "ready to race" only when joined, fix good, time good, battery enough for the day, record space enough, no pending update | The most common race-day failures are a flat battery and a device that is not joined | boat, safe, mark, cmte | all | FW | MEDIUM | Comes almost free from the status record (F-UI-1). Highest value for its cost |
| D-2 | Battery check against the regatta dates: hours left at the current mode against the race day, using the package dates | Avoids flat batteries before the last race | boat, safe, mark | small, pa | FW+core | MEDIUM | Needs the measured current per mode (DECISIONS test 1). Show "enough for 8 h", not a prediction to the minute |
| D-3 | Signed record of evidence quality, with the head anchored on the air | A record that counts in a protest | boat, safe (tier 1 and 2) | small, pa | FW+core | HIGH | Required for tier 1 and 2 by the planning; no device category offers it. The firmware must keep signing fast enough (one signature a minute) and the flash safe |
| D-4 | Read-out at the slipway by a club station over Bluetooth, without a phone on the boat | Dinghies carry no phone | boat | small, pa | FW+core | MEDIUM | P20. Same exchange as F-REC-5 |
| D-5 | Identify command: the device blinks and beeps on request of the phone | Match a device to an entry at registration; find a mark on the water | all | all | FW | LOW | Cheap and loved in consumer trackers |
| D-6 | Bearing and distance to an emergency position | A safety boat gets to the incident without a map | safe, boat | small, pa | FW+core | MEDIUM | P39 gives the position of the incident. Bearing and distance need only the own fix and course. Replaces any map |
| D-7 | Crew actions on the device with confirmation: assistance request (long hold with a cancel countdown), retire, check in and out | A dinghy without a phone can still ask for help | boat, safe | small, pa | FW+core | MEDIUM | The messages are defined by `obl-core` (P32, P39). The risk is a false alarm, so a countdown with cancel is part of the feature |
| D-8 | Start countdown or time to start on the racing screen | Familiar from sailing watches | boat | small, pa | FW+core | LOW | Only if the display settings of the event allow it (F-UI-8) |
| D-9 | Extended record storage on microSD | Five days at 10 Hz on the T-Beam | boat, safe | pa | FW | HIGH | A removable card can stall writes and can be pulled out. Same block format, buffered writes. See the storage table |
| D-10 | Per-feature flash footprint report on every build | Shows early what fits the small board | all | all | FW | LOW | PROJECT already asks to measure whether all roles fit |
| D-11 | Update while ashore: the phone offers the update when the device is not racing, charged and read out | Fewer old firmware versions in a fleet | all | small, pa | FW+core | LOW | Builds on F-OTA-3 and F-OTA-6; the offer itself is in the phone app |
| D-12 | Station counters on a small screen: packets per second, last RSSI, host state | A race officer sees at a glance that the station hears | stn | usb | FW | LOW | Only where a screen exists |
| D-13 | Read-only drive for read-out (the device appears as a USB drive with the record) | Plug in and copy, no app | boat, safe | small, pa | FW | HIGH | A drive must be built on the fly from the record. Defer; F-REC-6 covers the need |

## Anti-Features

Features to deliberately NOT build.

| Anti-feature | Why requested | Why problematic | Alternative |
|--------------|---------------|-----------------|-------------|
| Messaging, free text, chat between crews | Common on LoRa devices | Out of scope for race tracking; adds a message path, storage, a keyboard and abuse; competes for airtime in slots planned in advance | Race management messages come from the committee through `obl-core`, nothing else |
| Routing between user devices (mesh) | "Extend the range" | Slots are planned in advance; free routing breaks the plan and the collision model. The relay role of the protocol is `obl-core` logic with its own slots, not firmware routing | Use stations and the agenda; relay only as `obl-core` defines it |
| Wi-Fi configuration portal, captive portal, web server on the device | The T-Beam has Wi-Fi | Needs a web stack and a security surface, and it breaks on a boat with no network | Configure through Bluetooth and the phone app. If a Wi-Fi link is ever used, the phone gives it the credentials over Bluetooth |
| Maps, tiles, tracks, waypoints, routes, navigation on the device | Sailors like charts | Memory and display cost, and ARMS.9 limits what a boat device may show while racing | Show only the display settings; bearing and distance for an emergency (D-6) |
| Ranking, leaderboard, scoring or rule decisions on the device | "Where am I in the fleet?" | Race logic belongs to `obl-ranking`; information beyond the display settings is not allowed while racing | Results on the phone or the committee screen |
| Radio settings editable by the crew (frequency, power, spreading factor, channel) | Familiar from radio hobby devices | Breaks the plan of the sailing area and the regulation; a wrong setting disturbs other events | Settings come from the signed regatta package; a limited service mode for factory and developers |
| Remote administration of other devices over the radio | "Fix a mark from the shore" | A new attack path | Certified committee commands defined in `obl-core` only; changes over Bluetooth |
| Automatic update, or update when charging, without a phone command | Easy for the user | Conflicts with the decision that an update starts only on a phone command and is refused while racing | F-OTA-3; the phone may offer an update (D-11) |
| Delta or compressed over-the-air images | Smaller transfer | Complexity and a new failure mode on a small bootloader | Full signed images; revisit when the transfer time hurts |
| Several phones controlling at once | Two crew members | Conflicting commands and unclear trust | One controlling phone (F-LINK-4); a second phone may be paired to read |
| Wide localization and free-text menus | Users in many countries | Fonts and translations cost flash on the small board | Symbols, numbers and short codes; text only in the phone app |
| Local clock or time zone settings | Sailors read the time | The device works in UTC and the committee runs the start | The phone shows local time |
| Scripts, plugins or an app platform on the device | Flexible products | Safety, size and the evidence value of the record | Fixed firmware roles |
| Cloud accounts, logins or user profiles on the device | Common in consumer products | Not needed: the entry is linked by the address and the registration code | The package of P22 |
| Position sharing outside a regatta | "Live tracking of my boat" | Positions outside an event are private; safety only, 48 h (`obl-shore` section 6) | Only inside an event |
| Fitness or activity statistics (maximum speed, laps, calories) | Sports watches have them | Not the product; display and memory cost | Out |
| On-device browsing of the track | Look at the track after the race | Screen and memory cost; the read-out takes the record to the phone | Read-out (F-REC-5, F-REC-6) |
| Satellite or cellular emergency link | "Real safety" | Hardware and cost outside the product | The emergency messages of OBL to the committee and safety boats |

## Feature Dependencies

```
Board abilities (F-ROLE-1) --> role menu (F-ROLE-2) --> certificates (F-JOIN-7, F-ROLE-4)

Storage groups and format versions (F-REC-8)
    --> settings and package store (F-JOIN-2)
    --> record in flash (F-REC-1) --> overwrite order (F-REC-3) --> capacity report (F-REC-4, F-UI-6)
    --> update migration (F-OTA-5)
    --> committee log (F-CMT-1)

Status record (F-UI-1) --> screen pages (F-UI-2), LED vocabulary (F-UI-3), alerts (F-UI-9)
    --> Ready check (D-1) --> battery check (D-2)

Time pulse and clock (F-UI-5) --> exact sending (core) --> committee role (F-CMT-6)
                                  --> long-race mode (F-PWR-5)

Bluetooth link and accepted phone (F-LINK-1, F-LINK-2)
    --> package transfer (F-JOIN-2), role certificate (F-JOIN-7)
    --> record read-out (F-REC-5) --> read-out point (D-4)
    --> committee records (F-CMT-2), commands (F-CMT-3)
    --> update transfer (F-OTA-4)

Shore Link framing (obl-shore link-c) --> station USB link (F-STN-1)
                                      --> committee Bluetooth link (F-CMT-2)

Racing state from obl-core --> update refusal (F-OTA-3), erase refusal (F-REC-7),
                               radio test refusal (F-DIAG-4), role change (F-ROLE-2),
                               power-off confirmation (F-BTN-3), racing screen (F-UI-8)

Self-test (F-DIAG-3) --> update confirmation (F-OTA-2)
Output power guard (F-PWR-7) --> radio test (F-DIAG-4)
Key store port (core) --> signed record blocks (F-REC-1) and package check (F-JOIN-2)

Wi-Fi portal or open configuration --conflicts--> signed regatta package
Free routing between devices --conflicts--> slots planned in advance
```

### Dependency notes

- **F-REC-3 requires F-REC-8:** the overwrite order needs a state per sector and a format version per block.
- **F-OTA-2 requires F-DIAG-3:** a new image is confirmed only after a self-test, otherwise a broken image would be kept.
- **F-CMT-2 requires F-LINK-2 and Shore Link from `obl-shore`:** the firmware does not define the records. Both repositories must fix the format before this feature starts.
- **F-ROLE-4 depends on a decision in `obl-core`:** what an uncertified module does.
- **D-1 requires F-UI-1:** every ready condition is already a field of the status record.
- **F-PWR-5 conflicts with F-UI-5 for HB:** HB sending needs the continuous pulse; long-race mode is for tier 3 LoRa-only devices.

## Features per role

| Role | Needs from the device | Does not need |
|------|----------------------|---------------|
| boat (tier 3, small) | F-JOIN, F-UI, F-BTN, F-LINK, F-OTA, F-PWR (long-race mode useful), F-DIAG, F-ROLE; record optional at a low rate | USB link, committee features |
| boat (tier 1 and 2, pa) | The same, plus F-REC in full (signed record, overwrite order, read-out), F-PWR-7, D-3, D-4, D-9 | Station features |
| cmte | F-JOIN-7, F-CMT (log, Bluetooth records, commands, backlog display), time pulse warning, F-UI, F-OTA | Long-race mode; recording of its own track is optional |
| stn | F-STN, F-DIAG, LED activity, cable update, device information | Screen pages, button menu beyond service, battery features, record |
| mark | Long autonomy (F-PWR-4, F-PWR-5), operation by phone because a sealed mark has no reachable button, D-5 (find it on the water), certificate (F-JOIN-7), acknowledgement LED for mark commands | Record read-out menus |
| safe | Boat features, plus alert reception with strong indication (F-UI-9), D-6, D-7; often powered by the boat, so F-PWR-6 | Long-race mode |

## Features per board class

| Feature area | small with screen (Wio) | small, LEDs only (RAK4631) | pa (T-Beam) | usb (station) |
|--------------|-------------------------|----------------------------|-------------|---------------|
| QR code of the address | On screen | Label | On screen | Label |
| Join on device alone | Yes, with the button | Only by invitation or phone | Yes | Not needed |
| Status | Screen and LED | LEDs | Screen and LED | LED |
| Button menu | Yes | Phone acts as button if no button | Yes | Service only |
| Record | Low rate, 2 MB | Low rate, small | Full, flash plus microSD | None |
| Committee records | Flash plus phone, minutes only | Not a committee board | Flash plus phone, longer | Over USB |
| Power features | Full | Full | Full, plus output power guard | External power only |
| Updates over the air | Yes, tight image room | Yes, tight image room | Yes | By cable (open decision) |
| Roles offered | boat tier 3, mark, safe; cmte only with the time pulse wire | boat tier 3, mark | boat, cmte, mark, safe | stn |

## MVP Definition

The roadmap reaches complete devices, but `obl-core` delivers its protocol later. The firmware can start with everything that does not need the protocol, and add the protocol-dependent parts as `obl-core` phases land.

### Launch with (v1)

- [ ] Status record, LED vocabulary and screen pages (F-UI-1 to F-UI-7, F-UI-9) — proves every board and is the base of all other features
- [ ] One-button grammar and menu (F-BTN-1 to F-BTN-5) — needed by every role
- [ ] Storage groups with format versions (F-REC-8) — everything stores on it
- [ ] Battery, charging, ship mode and low-battery steps (F-PWR-1 to F-PWR-4, F-PWR-6, F-PWR-7)
- [ ] Device information, log, self-test, factory reset, watchdog, `native_sim` with replay (F-DIAG-1 to F-DIAG-3, F-DIAG-5 to F-DIAG-7)
- [ ] Bluetooth link: pairing, bonded phones, framed pipe (F-LINK-1 to F-LINK-4)
- [ ] Join through the phone, by invitation and on the device (F-JOIN-1 to F-JOIN-6) — depends on `obl-core` NODE-09 and P22
- [ ] Signed images, test and confirm, recovery, gated Bluetooth transfer (F-OTA-1 to F-OTA-5, F-OTA-7)
- [ ] Record in flash with read-out over Bluetooth and USB (F-REC-1 to F-REC-7, F-REC-9)
- [ ] Station USB link and information (F-STN-1 to F-STN-5, F-STN-7)
- [ ] Committee log and Bluetooth records (F-CMT-1 to F-CMT-4, F-CMT-6)
- [ ] Role selection (F-ROLE-1 to F-ROLE-3)
- [ ] Ready check (D-1) — cheap and prevents the common failures
- [ ] Identify command (D-5)

### Add after validation (v1.x)

- [ ] Certificate-based role authority (F-JOIN-7, F-ROLE-4) — when `obl-core` fixes P23
- [ ] Long-race mode (F-PWR-5) — after DECISIONS tests 1 and 4
- [ ] Racing screen limited by display settings (F-UI-8), crew actions (D-7), emergency bearing (D-6), start countdown (D-8)
- [ ] Battery check against regatta dates (D-2)
- [ ] Radio test in service mode (F-DIAG-4)
- [ ] Committee backlog policy (F-CMT-5)
- [ ] Cable update for the station (F-STN-6)
- [ ] Read-out point at the slipway (D-4), update offer ashore (D-11)

### Future consideration (v2+)

- [ ] microSD record storage (D-9) — when the 16 MB of the T-Beam proves too small
- [ ] USB drive read-out (D-13) — only if the host tool is not enough
- [ ] Update over Wi-Fi where a board has it — not before the Bluetooth path is proven
- [ ] Delta updates

## Feature Prioritization Matrix

| Feature | User value | Implementation cost | Priority |
|---------|------------|---------------------|----------|
| Status record and renderers (F-UI-1 to F-UI-3) | HIGH | MEDIUM | P1 |
| One-button grammar, menu | HIGH | LOW | P1 |
| Storage groups (F-REC-8) | HIGH | MEDIUM | P1 |
| Join and invitation (F-JOIN-1 to F-JOIN-6) | HIGH | MEDIUM | P1 |
| Record in flash and read-out (F-REC-1 to F-REC-7) | HIGH | HIGH | P1 |
| Station USB link (F-STN-1 to F-STN-5) | HIGH | MEDIUM | P1 |
| Committee log and Bluetooth records (F-CMT-1 to F-CMT-4) | HIGH | HIGH | P1 |
| Signed updates with revert (F-OTA-1 to F-OTA-5) | HIGH | MEDIUM | P1 |
| Battery and charging (F-PWR-1 to F-PWR-4) | HIGH | MEDIUM | P1 |
| Self-test, log, device information (F-DIAG-1 to F-DIAG-3) | MEDIUM | MEDIUM | P1 |
| Ready check (D-1) | HIGH | LOW | P1 |
| Output power guard (F-PWR-7) | HIGH | MEDIUM | P1 for pa |
| Long-race mode (F-PWR-5) | MEDIUM | HIGH | P2 |
| Crew actions on the device (D-7) | MEDIUM | MEDIUM | P2 |
| Emergency bearing (D-6) | MEDIUM | MEDIUM | P2 |
| Battery check against dates (D-2) | MEDIUM | MEDIUM | P2 |
| Radio test (F-DIAG-4) | MEDIUM | MEDIUM | P2 |
| microSD record (D-9) | MEDIUM | HIGH | P3 |
| USB drive read-out (D-13) | LOW | HIGH | P3 |

**Priority key:** P1 = needed for launch, P2 = add when possible, P3 = later.

## Open points for other repositories

These decide how some features are built. They are not decided here.

1. **`obl-core`:** how a phone is accepted (button press, code on a device without a button). Needed by F-LINK-1.
2. **`obl-core`:** what a module without a certificate does when its role is committee, mark or station (F-ROLE-4).
3. **`obl-core`:** whether APP-04 "exports CSV" means an export on the device or a host-side conversion (F-REC-6).
4. **`obl-core`:** the record block layout, block length and field resolutions (P19 open points). The storage design of F-REC-1 depends on the block size.
5. **`obl-core` and `obl-shore`:** the message content on the phone link, so that F-LINK-2 stays a pure pipe. The proposal in DECISIONS: the same records over USB and Bluetooth.
6. **Decision in this repository:** whether the station may be updated by cable (F-STN-6).
7. **Decision in this repository:** battery threshold for an update (F-OTA-3), and the place of the second image slot on the small board.
8. **Hardware tests (DECISIONS):** tests 1, 2, 4, 6 and 7 gate F-PWR-5, F-OTA-7, F-CMT-2 and the committee role of the Wio.

## Sources

- `obl-firmware/.planning/PROJECT.md` and `DECISIONS.md` (project facts, HIGH)
- `obl-core/.planning/REQUIREMENTS.md`: NODE-01 to NODE-10, APP-04 (HIGH)
- `obl-core/.planning/ARCHITECTURE.md` section 3: one device runs the protocol, recording rate, firmware updates, phone and regatta (HIGH)
- `obl-core/.planning/SPEC-PROPOSALS.md`: P19 signed record, P20 records and phone copies, P22 regatta package and invitation, P23 trust from joining, P39 safety messages (HIGH; proposals, not yet in the specification)
- `obl-core/docs/porting.md`: layers per product (HIGH)
- `obl-shore/.planning/ARCHITECTURE.md`: station, committee station, Shore Link, storage sizes (HIGH)
- Zephyr documentation, Wio Tracker L1 board page: https://docs.zephyrproject.org/latest/boards/seeed/wio_tracker_l1/doc/index.html (HIGH)
- Seeed Studio wiki, Wio Tracker L1: https://wiki.seeedstudio.com/wio_tracker_l1_node/ (MEDIUM)
- LilyGo wiki, T-Beam 1W: https://wiki.lilygo.cc/get_started/en/LoRa_GPS/T-Beam-1W/T-Beam-1W.html (MEDIUM)
- CNX Software, T-Beam 1W: https://www.cnx-software.com/2026/01/12/lilygo-t-beam-1w-an-esp32-s3-sx1262-high-power-lora-dev-board-with-32-dbm-output-gnss-support/ (MEDIUM)
- MCUboot for Zephyr (image signing, swap modes, test and confirm, serial recovery): https://docs.mcuboot.com/readme-zephyr.html (MEDIUM)
- Zephyr SMP protocol page (Bluetooth transport): https://docs.zephyrproject.org/latest/services/device_mgmt/smp_protocol.html (MEDIUM; image management commands to confirm)
- User expectations of device categories: knowledge of product categories, not a source-by-source survey (MEDIUM)

---
*Feature research for: firmware of sailing race tracking devices*
*Researched: 2026-12-20*
