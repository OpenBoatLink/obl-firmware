# Domain Pitfalls

**Domain:** Multi-role, multi-board Zephyr firmware in C for sailing race tracking devices (2-GFSK and LoRa radio with slot timing, GNSS with time pulse, Bluetooth LE phone link, flash recording, updates over the air)
**Researched:** 2026-12-20
**Overall confidence:** MEDIUM. Facts about Zephyr releases, the Semtech licence, the LR20xx radio, MCUboot and the Apple connection rules were checked in sources (HIGH). Behaviour under load on the real boards (timing jitter, brown-outs, BLE throughput, ESP32-S3 BLE) is reasoned from chip documents and common experience, and must be measured (MEDIUM to LOW). Each pitfall carries its own tag.

## How to read this file

Phase kinds used below. The roadmap can map them to its own phase names.

| Phase kind | What it covers |
|------------|----------------|
| structure | repository layout, west manifest, boards, CI, layout checks |
| board bring-up | devicetree, pins, the added time pulse wire, power rails |
| radio drivers | SX126x and LR2021 drivers, HB and LoRa, PA, regulatory limits |
| timing | time base, PPS capture, send and receive instants |
| GNSS | receiver driver, NMEA, time of day, power |
| storage | flash map, recording, settings, keys |
| phone link | Bluetooth LE service, committee bridge |
| updates | MCUboot, signing, confirm and rollback |
| roles | role selection, role code, integration with `obl-core` |
| power and display | screens, battery, long-race mode |
| testing | `native_sim`, hardware tests, CI |
| release | licences, signing, notices |

Confidence tags: [HIGH] checked in a source, [MEDIUM] consistent with documents but not measured here, [LOW] from memory or a single report; verify before relying on it.

The important rule from the project: `obl-core` decides, the firmware carries out. Most pitfalls below are ways in which the firmware either carries out too late, or starts to decide.

---

## Critical Pitfalls

Mistakes that cause rewrites or break the core value (exact timing on every board, tracking without a phone).

### C1: Slot timing built on Zephyr's normal clock, timers and threads

**What goes wrong:** The send instant is produced with `k_timer`, `k_sleep`, `k_uptime_get` or a thread that wakes up and then calls the SPI API. The system tick on a 32 kHz RTC has a step of 30.5 µs. Thread wake-up, the scheduler, the SPI driver's semaphore and any interrupt add tens of microseconds of jitter. The requirement is ±5 µs for HB (specification v0.7, section Timing). The result is a device that passes every desk test and still collides with its neighbours on the water.
**Why it happens:** The Zephyr APIs look precise (cycle counters, `k_busy_wait`), and a first test with a scope shows a good average. The jitter shows only under load (BLE connected, flash write, logging).
**Prevention:**
- Define the send instant end to end first: from the PPS edge, through a hardware timer count, to the first radio symbol on the air. Write down the budget per step (timer compare, command on the SPI, chip start-up, PA ramp).
- Use a free-running hardware timer clocked from the high-frequency crystal, captured on the PPS pin by hardware (timer capture or a PPI/DPPI-style event link). Never take the PPS timestamp inside a GPIO callback. The specification says this too: software time stamps are not enough.
- Keep a thin own layer (`timebase`) with one implementation per SoC. As far as known there is no common Zephyr API that gives "timestamp of this pin edge in a free-running timer" on nRF, STM32 and ESP32. Do not hide this behind the generic counter API without checking.
- Do the last step of every transmission in a short, bounded section: arm a compare event early, then spin on the timer with a known worst case, or let hardware issue the command (see C2).
- Add a test that measures the real instant: PPS edge on one scope channel, the radio's BUSY or RF-switch pin on another. Record min, max and standard deviation, with the phone link and recording running.
**Warning signs:** Jitter figures that are only quoted from software; tests that run with BLE off; `k_busy_wait` used as the precision tool; no scope or logic analyser in the plan.
**Confidence:** [HIGH] for the 30.5 µs tick and the specification rule, [MEDIUM] for the size of the jitter.
**Phase:** timing (first), radio drivers.

### C2: One radio interface over two chips that have different timing powers

**What goes wrong:** A "send at time T" interface is written against the SX126x and then made to fit the LR2021, or the other way round. The SX126x starts a transmission only through an SPI command (SetTx). The LR2021 can start a transmission from a DIO pin trigger, with the chip's own default timeouts (LR20xx datasheet rev 2.2, section 5.5). If the interface assumes the command route, the LR2021 board wastes its best feature. If it assumes the trigger, the SX126x boards cannot meet it.
**Why it happens:** "Same Semtech family" suggests the same behaviour. The command sets of SX126x and LR20xx are different, and so are the BUSY rules: on the LR20xx, BUSY stays high after SetTx until the PA has ramped up and the preamble starts, and a DIO trigger does not raise BUSY.
**Consequences:** Latency constants that are right on one board and wrong on the other; a driver full of `if (chip == ...)`; time spent on a jitter problem that the other chip does not have.
**Prevention:**
- Make the driver interface about intent: "start a packet whose first symbol is on the air at time T", "listen from T", "report when the sync word was seen, as a hardware time stamp". Each chip implements it its own way and publishes its own measured fixed latency from command to first symbol.
- Do not share register-level code between the families. Share only the interface and the test suite.
- On the SX126x, plan the SetTx command to leave the host hardware-timed (timer compare starts the SPI transfer through the SoC's event system, with chip select handled in hardware or by a second event). This is more work than a thread, but it is the only way to stay clear of BLE and flash interrupts. Prove it on the Wio Tracker L1 before the design is fixed.
- On the LR2021, use the trigger pin for the send instant and the BUSY falling edge as a free measurement of the real start.
- Calibrate the fixed latency of each chip, per modulation, per ramp time, and store it in the board description, not in code.
**Warning signs:** A single `radio_send_at()` with one latency constant for all boards; no list of what the two chips cannot both do.
**Confidence:** [HIGH] for the trigger and BUSY behaviour (datasheet), [MEDIUM] for the SX126x hardware-timed SPI route.
**Phase:** radio drivers, timing.

### C3: No frequency discipline; PPS loss ruins HB within a second

**What goes wrong:** The time base is set from a PPS edge and then simply counted. A typical crystal (without a TCXO) is off by some tens of ppm. At 20 ppm the error grows by 20 µs per second, four times the whole ±5 µs budget. A missing pulse (GNSS antenna under water, a loose wire, no fix) leaves the device transmitting at the wrong instant, and nothing says so.
**Why it happens:** The time base is checked with a good pulse and a short test. Holdover is not tested. The 32 kHz clock (also tens of ppm, and a 30.5 µs step) is used between pulses because it is "already running".
**Prevention:**
- Measure the number of timer ticks between two good pulses on every pulse. Filter it to estimate the real frequency of the crystal, and correct all slot times with it. Reject a pulse whose interval is far from the estimate.
- Keep a quality value for the time base (age of the last good pulse, estimated error). `obl-core` needs it: devices without a valid time base must not transmit, apart from the distress exception in specification v0.7, section Timing. Pass it as an input event, do not decide it in the driver.
- Compute how long holdover can last at the measured drift. At 1 ppm and a 5 µs budget, about 5 s. At 20 ppm, about 250 ms. Set the rule for "stop sending HB" from this number, not by feeling.
- Do not use the 32 kHz RTC as the source for slot instants. Use it only to sleep (see M4), and re-synchronise to a PPS pulse before transmitting after a sleep.
- Treat the radio's own TCXO as a separate thing: it keeps the carrier frequency right, not the host timer.
**Warning signs:** A single `pps_timestamp` variable and no interval statistics; holdover never tested by unplugging the PPS wire.
**Confidence:** [MEDIUM]. The drift arithmetic is exact; the actual crystal figures per board must be measured.
**Phase:** timing.

### C4: NMEA time matched to the wrong pulse; leap seconds and the integer second

**What goes wrong:** The sub-second timing comes from the pulse. The second comes from the NMEA text. Two mistakes are typical. First, the text for second N is paired with the pulse of second N+1 or N-1, so every slot is a full second wrong, which still looks "synchronised" to the device. Second, the receiver reports UTC with a stale or missing GPS-UTC offset (the offset is only known after the receiver has read it from the satellites, which can take minutes after a cold start). The sub-second grid is then right, but the integer Unix second is wrong by the offset (18 s today).
**Why it matters here:** The HB hop index is 2 × the Unix second (plus one for F2), and the cycle phase is the Unix second modulo 8 (specification v0.7, sections Channel plan and Medium access control). A device with the wrong integer second hops on the wrong channel and uses the wrong occupancy phase, with perfect microsecond timing.
**Why it happens:** On a 9600 baud link, a full set of sentences can take more than half a second. The sentence with the time may arrive before the pulse, or well after it, depending on the receiver and its settings. Leap seconds are rare, so the code path is never run.
**Prevention:**
- Pair by rule, not by order: the time sentence belongs to the pulse that came last before it, and only if it arrives inside a window learned for this receiver. Check the result against the previous second plus one. A step of more than one second is an error, not a new time.
- Ask the receiver to send only the sentences needed (time and fix), and use the highest baud rate it supports, so the time sentence is early and short. Verify with the receiver's own command manual.
- Do not accept a time as valid until the receiver says the UTC offset is valid. If the receiver has no such flag, hold the device in a "time not trusted" state for a defined period after a cold start and check against heard packets of devices that have a time pulse.
- Handle the 61-second minute (`23:59:60`) in the parser and in the timebase, and test it with a simulated sentence. The International Bureau has no leap second announced as far as known, but the code must not crash if one is announced; a possible future end of leap seconds does not remove the need for the offset.
- Add a sanity check on the date as well (some receivers roll the week number wrongly).
**Warning signs:** The timebase takes the second from the first RMC it sees after a pulse; no test with a sentence that arrives before the pulse.
**Confidence:** [HIGH] for the dependence of hop index and phase on the integer second (specification), [MEDIUM] for receiver behaviour (the receiver on the Wio Tracker L1 is a Quectel L76K per the Zephyr board page; its exact command set must be read from its manual).
**Phase:** GNSS, timing.

### C5: Bluetooth and other interrupt load on the same CPU as the timing (nRF52840)

**What goes wrong:** On the nRF52840 boards the BLE controller (Zephyr's own link layer in the upstream tree) runs high-priority radio interrupts around every connection event, and it may use zero-latency interrupts that `irq_lock()` does not mask. A transmit command or a receive time stamp that is handled in software then gets delayed by the duration of that interrupt. Logging in interrupts, flash operations and a slow display transfer add more.
**Why it happens:** The 2.4 GHz radio of the nRF52840 and the sub-GHz Semtech chip are separate radios, so "no radio conflict" is assumed. The conflict is in the CPU, the interrupt priorities and the bus, not in the air.
**Consequences:** Jitter that appears only when a phone is connected, which is the committee node's normal state.
**Prevention:**
- Put everything that has a deadline in hardware (C1, C2): capture, compare, DIO time stamp, hardware-timed SPI.
- Write the thread and interrupt priority table once, with the reason for each line. Timing interrupts above everything except the BLE controller's own; protocol thread above phone link, recording and display.
- No logging, no `printk`, no heap, no mutex in a timing interrupt. Deferred logging only.
- Run the timing measurement of C1 as a regression test with: BLE connected at the shortest interval the phone allows and streaming at full rate, recording to flash, display refresh, and logging at debug level.
- Check the BLE controller settings: the number of connections (one), the event length, and the data length, so the controller does not hold the radio longer than needed.
**Warning signs:** Timing tests only run with the phone link off; a "works when BLE is disabled" comment.
**Confidence:** [MEDIUM]. A Nordic forum report also shows that RTOS thread latency can break microsecond-level radio timeslots, which fits the mechanism.
**Phase:** timing, phone link.

### C6: Internal flash erase and write stall the CPU

**What goes wrong:** On the nRF52840 the internal flash erase of one page takes up to about 85 ms, and the CPU is held while it runs when code is executed from flash. Any write to internal flash during racing (settings, bond storage of BLE, an NVS or settings entry, the MCUboot confirm flag, a counter saved "now and then") can swallow a PPS pulse or a slot. On the ESP32-S3 a flash write stops the cache, and interrupt code placed in flash cannot run.
**Why it happens:** Zephyr's settings subsystem makes writing easy and invisible. The BLE stack stores bonds by default. The duty-cycle counter or the "last known state" is saved every 60 s (a figure that `obl-shore` uses for microcontroller stations) to the first flash that is configured.
**Prevention:**
- Decide per board which flash holds which data. Anything written often goes to the external flash (on the Wio Tracker L1 the 2 MB chip), where an erase blocks the calling thread but not the CPU.
- Keep a "no internal flash write" window around slot-critical work, and queue writes for the gaps. The controller-aware flash driver option reduces the clash with BLE but does not remove the CPU stall.
- On ESP32-S3, place interrupt handlers and the code they call in internal RAM, and test with a flash write in the loop.
- Keep the duty-cycle and state counters in retained RAM across soft resets, and save to flash rarely (once per minute or on a trigger), never inside a timing window.
**Warning signs:** `CONFIG_SETTINGS` enabled with the default flash backend; BLE bonding enabled without a decision on where the bond is stored; "save every N seconds" in a plan.
**Confidence:** [HIGH] for the erase time (nRF52840 product specification), [MEDIUM] for the effect on the full firmware.
**Phase:** storage, timing.

### C7: The 1 W power amplifier board: supply collapse, brown-out, heat

**What goes wrong:** At full power, a 1 W PA draws on the order of an ampere from the battery or the boost converter for the whole transmission. A weak battery, a long thin supply trace, a cold cell or a USB supply with a long cable makes the voltage sag. The result is a reset or a brown-out of the host or the radio during transmission (which looks like "random reboots on the water"), a corrupted flash write, or a transmission with a distorted spectrum. The PA ramp of the draft slot plan is only 15 µs, so the current steps are steep. Heat builds up in a closed case in the sun.
**Why it happens:** Bench tests run from a lab supply or a full battery. The spec's duty cycles are low, so thermal limits seem far away. The ramp time in the draft is "to be confirmed" (specification v0.7, section Timing).
**Prevention:**
- Measure with the real battery at low charge and at cold, not only the supply: capture the supply rail and the host reset line during a burst at full power.
- Set the brown-out detector thresholds and the radio's own low-voltage detection on purpose. Refuse to transmit above a power level when the supply is low, and reduce power instead of resetting.
- Keep the PA enable and the supply on a known sequence: bias on, ramp, packet, ramp down, off. Test with the longest packet and the shortest ramp.
- Do not write to flash while transmitting.
- Limit the average power by the duty-cycle counter and by a thermal estimate; log the temperature if the board has a sensor.
- Choose the ramp time from the chip's list of values (the nearest to the draft 15 µs), verify the occupied bandwidth with a spectrum analyser or a reference receiver, and report the real value back to the specification.
**Warning signs:** Resets that only occur at full power; log lines "reset reason: brown-out"; a battery gauge that drops sharply during a transmission.
**Confidence:** [MEDIUM]. Mechanisms are standard; the actual board has not been measured.
**Phase:** board bring-up, radio drivers.

### C8: Wrong transmit power and wrong duty-cycle accounting in Europe

**What goes wrong:** The register value for "22 dBm" is taken as the power at the antenna. On a board with an external PA and a filter, the output is another number, and the antenna gain adds to it. The specification's draft limits for Europe are 25 mW ERP and 1 % duty cycle for the HB band, and up to 500 mW ERP and 10 % for the LoRa channel (specification v0.7, section Channel plan). A 1 W board used at full power in the HB band breaks the first limit by more than ten times. Duty-cycle counters that reset at every restart allow more transmit time than allowed. Using the wrong region (the region comes from GNSS position, so before a fix there is none) transmits under the wrong rules.
**Why it happens:** Power is configured once, per chip, in a header. Duty cycle is added late as a counter in the protocol code. National variants of the band plan are forgotten.
**Prevention:**
- Hold a table keyed by region and band: maximum conducted power, antenna assumptions, duty cycle limit. The limits belong to `obl-core` configuration; the firmware owns the calibration from "requested dBm" to "register value" per board and per band, measured on the board.
- Take the conducted power, the antenna gain and the cable loss into account when converting between ERP and register value. State the assumed antenna gain in the board description.
- Before a valid region is known, do not transmit, except as the distress rule of the specification allows.
- Count actual on-air time (packet time plus ramps) per band over a rolling hour. Keep the counter across a soft reset, and start a cold boot conservatively, for example with an assumed partly used budget. Relays and repeats count too.
- Treat other sub-bands and countries as "verify against the current regulation" items. Do not copy limits from forum posts. This file does not give legal figures beyond those in the specification draft.
**Warning signs:** One `TX_POWER` constant; no unit test for the table; duty cycle not visible on the status output.
**Confidence:** [HIGH] for the limits as written in the draft specification, [LOW] for any figure beyond that.
**Phase:** radio drivers, roles.

### C9: Zephyr version drift, and following vendor-SDK advice in an upstream-Zephyr project

**What goes wrong:** Zephyr has a six-month release cadence. Zephyr 4.5.0 was released on 2026-10-28; 4.4.0 on 2026-04-14 (end of life 2027-04-12); the next long-term release, LTS4, is planned as 4.6 in April 2027. A project that begins on a release and does not move meets a migration guide of devicetree, Kconfig and API changes at the worst time: when it has its own drivers, an out-of-tree board and an external module (`obl-core`) that all depend on it. A project that tracks `main` is broken weekly.
A second trap: many answers for MCUboot, external flash and sysbuild on the web belong to the nRF Connect SDK (a vendor distribution of Zephyr with its own Partition Manager and its own `SB_CONFIG_PM_...` options). They do not apply to upstream Zephyr, where partitions come from devicetree.
**Prevention:**
- Decide "upstream Zephyr" explicitly in the structure phase. Write down that vendor-SDK-only options are not used, and that advice from vendor forums is checked against the upstream documentation before use.
- Pin the exact release in the west manifest with a commit hash, never a branch. Do the same for `obl-core`, MCUboot and the hardware abstraction layers. Keep the manifest in this repository.
- Start on the latest stable release (4.5) and plan one scheduled move to 4.6 (LTS4) soon after it appears, while the code base is small. After that, stay on the long-term line and take only its point releases. Put the move on the roadmap as a phase, not as a surprise.
- Read the migration guide of each release against a list of the project's own touch points: SPI and GPIO API use, devicetree bindings of its own, board names, MCUboot options, BLE API.
- Own drivers use only the stable device APIs and wrap the few calls that change often. Do not copy driver code from the Zephyr tree into the project; link to it.
- Keep a small build-all-boards job that runs the next Zephyr release candidate against the project as a warning, not as a gate.
**Warning signs:** `revision: main` in the manifest; unexplained `west update` differences between two machines; a build that works only on one developer's setup.
**Confidence:** [HIGH] for the release dates and the cadence (official release page).
**Phase:** structure; then a dedicated move to the LTS release.

### C10: Partition map and bootloader decided too late (external flash, factory bootloader)

**What goes wrong:** The flash map is the one thing that cannot be changed by an update: the bootloader and its partition table are written once, and a field device cannot be moved to a different layout by an over-the-air update. A layout chosen without the final image size, the log budget and the swap algorithm needs a reflash by cable of every device.
Specific traps here:
- The Wio Tracker L1 is sold with a factory UF2 bootloader that occupies the top 48 KB of the internal flash (per the Zephyr board page). MCUboot cannot sit behind it as a second stage; it must own the reset vector. Replacing it needs an SWD probe, and a board without a probe loses its USB recovery path if the replacement is wrong. The "792 KB for firmware" figure of `DECISIONS.md` assumes the factory layout; the figure changes with MCUboot in its place.
- The secondary slot in the external 2 MB chip must be as large as the primary slot, and the log shares that chip. At the 0.2 Hz recording rate, 1.4 MB for five days does not fit beside an 800 KB slot (see `DECISIONS.md`).
- MCUboot's swap with "offset" (introduced in MCUboot 2.2.0) puts the new image one sector into the secondary slot, so the slot must be one sector larger or the sector sizes of both flash devices must match. Reports show that some download paths do not apply that offset and then the bootloader rejects the image. The default swap mode may differ between Zephyr releases. [LOW] on the default; check the release in use.
- The bootloader needs the external flash driver and the pins too, so it grows (budget more than the bare minimum), and the QSPI peripheral on the nRF52840 draws current if it is left on.
**Prevention:**
- Make the flash map an early, written decision for every board, produced from a table: bootloader, primary, secondary, settings, log, spare. Reserve room for growth (images only get larger) and for a second signing key (C12).
- Run an update spike with the real chip: swap, power cut in the middle of the copy, power cut at the first start, an image that does not boot. Time the swap (several tens of seconds is possible for 400 KB because each internal page erase takes 85 ms) and decide what the user sees during it.
- Choose the swap mode on measured behaviour, and test the download path with the offset.
- Decide whether the factory bootloader stays on Wio Tracker L1 devices (then there is no MCUboot and no confirm or rollback) or goes. This is a product decision, not an implementation detail: record it in `DECISIONS.md`.
**Warning signs:** A partition map described only in prose; an update test that never cuts power; a log budget calculated without the slot size.
**Confidence:** [HIGH] on the factory bootloader size and on the offset swap history; [MEDIUM] on swap timing.
**Phase:** structure and updates (map), board bring-up (bootloader).

### C11: Update safety: refusing while racing, interruption, confirm and rollback, data format

**What goes wrong:**
- The "no update while racing" rule is implemented only in the phone app, or only as a check at the start of the transfer, and the race state changes during a long transfer. `DECISIONS.md` states the reason: the phone may not know the race state.
- The confirm step (the new image tells MCUboot it is good) depends on something the new image cannot reach indoors, such as a GNSS fix or a phone. Either every new image is rolled back (no update ever sticks) or the confirm is unconditional (a broken radio is confirmed).
- A new image reads and rewrites the settings or log format, then fails its test and rolls back. The old image cannot read the new format.
- The device appears dead during the swap. The user pulls the battery.
- A very weak battery is allowed to start an update, and dies in the middle of the copy.
**Prevention:**
- The device itself refuses: before accepting the first block, at every block, before the swap request, and at the first start of the new image. Race state comes from `obl-core`, not from a firmware flag.
- Define the confirm test: boots, radio initialises and answers on SPI, flash opens, BLE comes up, no watchdog reset for a set time. Do not require a GNSS fix or a phone. Confirm only after the test, within a time limit.
- Never migrate stored data before the image is confirmed. Give every stored format a version and keep the old reader in the new image for one release.
- Require a minimum battery level and, if possible, an external power source, before an update starts; this is already in `DECISIONS.md` as a proposal.
- Show "updating" on the screen before the reset, and keep the update state in flash so that a restart in the middle resumes or reports.
- Test: cut power at random points of a transfer and of a swap; send a block with a wrong signature; send an image for another board; send an older image (downgrade) to see if it is refused.
**Warning signs:** No test with a power cut; confirm call placed at the end of `main()`; the update check lives in one file of the phone link.
**Confidence:** [HIGH] for the mechanisms of test and confirm in MCUboot; [MEDIUM] for the specific rules.
**Phase:** updates.

### C12: Signing key handling for a public repository

**What goes wrong:** MCUboot ships with sample signing keys in its tree. A project that builds with the default key has devices that accept images signed by anyone who reads the public repository. A real key kept in the repository, or on one laptop, is lost or leaked. A key that cannot be changed means a recall if it leaks, because the public key is in the bootloader, which cannot be updated over the air (see C10).
**Prevention:**
- Build release images only in a controlled step, with the private key held outside the repository and outside the normal CI (an offline key or a signing service). Debug and CI builds use a clearly different test key, and a device with the test key is marked as such in its status.
- Plan the second key at the start: the bootloader can hold more than one public key, so a replacement is possible without a reflash. Check that the MCUboot version in use supports it for the chosen algorithm.
- Use image version numbers and a security counter so that downgrade is refused.
- Write a short key policy: who holds the key, how a signature is made, what happens if it is lost. Keep it in the repository without secrets.
- Keep key material for `obl-core`'s keystore (device keys) apart from the image signing key. They have different owners and different loss costs.
- Production devices need readback protection on the debug port, otherwise keys in flash can be read with a probe. Check the setting for each chip family.
**Warning signs:** A `.pem` file in the tree; `imgtool` called with no `--key` argument documented; one person holds the only copy.
**Confidence:** [HIGH] for the existence of sample keys; [MEDIUM] for multi-key support details.
**Phase:** updates, release.

### C13: Everything fits "on paper" and not on the smallest board

**What goes wrong:** The firmware holds all roles, the BLE host and controller, the crypto of `obl-core`, a file system or flash log, a display driver, MCUboot's slots, the logging system and the shell. The sum is checked only at the end. The smallest board (nRF52840, 792 KB for firmware as sold, or less with MCUboot in front) has no margin, and the last features are cut or the BLE stack features are stripped late.
**Why it happens:** `obl-core` is sized for 256 KB flash and 64 KB RAM for a complete node (PROJECT.md). BLE with a phone link, an update service and bond storage can be of a similar size, and every role is compiled in because the role is chosen on the device.
**Prevention:**
- Add a size gate to every build of every board. Fail the build if the image grows past a stated budget. Print the largest symbols, by role and by subsystem (`rom_report` and `ram_report` targets), and keep the numbers in the CI log of each commit.
- Keep a budget table: obl-core, BLE, crypto, drivers, roles (each), logging, bootloader. Agree the budget per line, not for the whole.
- Use the compiler to drop unused role code: function and data sections, link-time optimisation, and `-Os` as the default, while keeping the timing-critical code in a separate speed-optimised file.
- Use hardware crypto where the chip has it and the `obl-core` port allows it. Software crypto is large.
- Decide early what leaves first when the budget is tight (logging, shell, optional roles on the smallest board), and write it down.
- Static allocation only after start-up. Check that the stack and heap sizes are real (see M12).
**Warning signs:** The first full build of all roles is in the last phase; no size report in CI; the shell and verbose logging stay enabled in "release".
**Confidence:** [HIGH] for the method; the numbers must be measured.
**Phase:** structure (gate from the first build), roles.

### C14: Glue code that decides, board `#ifdef`s in shared code, one object that knows everything, radio code in protocol code

**What goes wrong:** All four are the same disease: layers that leak.
- The firmware contains protocol logic that belongs to `obl-core` (slot choice, duty-cycle rules, message building, "if the race has started then..."). Two implementations drift, and the vectors that `obl-core` shares with `obl-shore` and `obl-ranking` no longer cover what actually runs.
- `#ifdef BOARD_X` or `#ifdef CONFIG_BOARD_...` appears in shared code. Each new board edits many files, and tests never cover the combinations.
- A central `device` or `app` structure holds the radio, GNSS, display, phone link and role state, and every module reaches into it. A change in one place breaks another. Nothing can be tested alone.
- The protocol layer calls SPI commands or chip registers directly, or a driver calls the protocol. Moving to the other chip then needs a rewrite.
- Roles drift: code copied between role folders, fixed in one and not the other.
**Prevention:**
- Hold the rule "the firmware turns hardware events into `obl-core` events and carries out its actions". If a function in the firmware has an `if` on message types, slot numbers or race state, it probably belongs in `obl-core`; raise it there.
- Board differences come only from devicetree, Kconfig and a board capability description (what the board has: PPS, PA, USB, flash size, display kind). Shared code asks for a capability, never for a board name. Check this in CI with a script that fails on board names in shared folders.
- Check the include rules in CI: drivers may not include protocol code, role code may not include drivers directly, shared code may not include role code. The project already asks for this check; make it the first CI job, before there is much code.
- Use small interfaces between modules (message queues or the zbus channel mechanism) with typed messages, not a shared structure. One owner per piece of state.
- Share role code by composition: roles are small sets of rules over the same parts. If two role files share more than a few lines, move them to shared code.
- Review each new port function of `obl-core` (crypto, keystore, random, storage) for logic that crept in.
**Warning signs:** Growing `common.h`; a function named `handle_everything`; a pull request that edits three drivers to add one board; tests that need the whole device.
**Confidence:** [HIGH] for the pattern; [MEDIUM] for exact tooling.
**Phase:** structure first; roles and every later phase keep it in force.

### C15: `native_sim` gives false confidence; timing and radio have no automatic test

**What goes wrong:** All tests pass on `native_sim` with the simulated radio, which has perfect timing, no BUSY pin, no SPI latency, no interrupts, no crystal drift and no BLE load. The first real timing problem appears on the water. Timing tests on shared CI runners are flaky and are switched off. A test that depends on wall-clock time fails once in fifty runs, and nobody trusts it.
**Prevention:**
- Say in the test plan what each level can show. `native_sim`: protocol flow, parsers, storage format, role logic, size gate for the logic. Not: latency, jitter, drift, brown-out, BLE throughput, current.
- Keep timing tests free of wall-clock dependence: drive the code with a simulated clock and injected events, so the logic can be tested on any runner. Test the real jitter only on hardware, with a measurement setup (logic analyser or the BUSY pin captured on a second board).
- Build a small hardware-in-the-loop bench: one board of each family on a USB hub, a script that flashes, runs the timing test, and records the result. One reference board generates a PPS and a slot pattern, so a second one is judged against it. Run it nightly and before releases, not on every push.
- Record real GNSS output (NMEA with pulse time stamps) and radio traces and replay them in `native_sim`.
- Mark hardware tests as measurements with thresholds and history, not as pass or fail alone, so a slow drift in jitter is seen.
- Keep CI times down: cache the Zephyr toolchain and the west workspace, use `ccache`, build boards in parallel, run only changed boards on pull requests and all boards on merges and nightly. Sysbuild with a bootloader doubles the build per board, so count it.
**Warning signs:** "Timing tested" in a status without a hardware name; tests disabled with `skip`; CI over fifteen minutes so that people stop waiting for it.
**Confidence:** [HIGH] for the limits of simulation.
**Phase:** testing (the plan), then in every phase.

### C16: Committee bridge over Bluetooth LE: no flow control, no resume, throughput assumed

**What goes wrong:** A committee node without internet (the Wio Tracker L1) must pass everything it hears to the phone app. The load, from the `obl-shore` estimates, is roughly 11 kB/s for a race of 150 boats and up to about 16 kB/s with every slot in use. That is near the limit of what a phone connection delivers reliably when the app is in the background, when the phone is busy, or when the phone picks a long connection interval. GATT notifications have no flow control. When the controller or host buffers are full, the call blocks or fails, which can stall a thread that matters. Data is lost without anybody noticing, and the phone has a hole in the log it cannot detect.
**Prevention:**
- The device records first; the phone link is a copy. Every record carries the log number and sequence number of Shore Link, so the phone can ask for "everything after N". Use a pull or acknowledged push, not "fire and forget".
- Give the phone link its own thread with a bounded queue and a clear drop rule: live display data may be dropped, recorded data never. The protocol thread must never wait for the phone.
- Choose the transport on measurement: notifications against an L2CAP credit-based channel, which has flow control. Measure with one phone of each system, in foreground and background, over a full-race-length run.
- Negotiate the largest MTU, the data length extension and, where the phone agrees, the 2M PHY. Treat all of them as optional, since the phone decides.
- Know the Apple rules: a minimum interval of 15 ms (and a multiple of 15), a spread of at least 15 ms between minimum and maximum, a latency of at most 30, and a supervision timeout of 2 to 6 s per Apple's guideline note; a request outside these rules is ignored or rejected. A forum thread suggests later guidance has different numbers, so use the current Accessory Design Guidelines and test. Android is more permissive but varies by maker.
- Size the flash buffer for a lost phone link from the `obl-shore` figures. Four MB bridges about an hour for a club race and only six minutes for 150 boats, so the 2 MB chip, shared with the update slot and the track log, is much less. Decide the policy when the buffer is full (stop, or overwrite the oldest) and show it on the screen.
**Warning signs:** `bt_gatt_notify` called from the protocol thread; no sequence numbers in the phone records; only a desk test with the phone next to the device.
**Confidence:** [MEDIUM]. Apple rules from the 2016 Apple Q&A note are quoted at [MEDIUM] because newer guidance is reported to differ.
**Phase:** phone link.

---

## Moderate Pitfalls

### M1: Devicetree and Kconfig mistakes that fail silently

**What goes wrong:** A node stays disabled because `status = "okay"` is missing. A Kconfig option is dropped without error because a dependency is missing, so the build runs with the feature off. Overlays and `.conf` files are applied in an order the developer did not expect. A board revision suffix means a board-specific `.conf` file is not picked up. A pin chosen for the PPS wire is already used by another peripheral on that board, or the number of GPIO event channels is used up. A driver's init priority is wrong, and a driver uses a device that is not ready yet.
**Prevention:**
- In CI, read the final generated `.config` and devicetree output and assert the options that matter (a short list per board). Treat "Kconfig symbol ignored" warnings as errors.
- Use `DEVICE_DT_GET` and check `device_is_ready()` everywhere, and fail loudly at start.
- Keep a pin table per board in the repository, with the owner of each pin, and a check that no two nodes claim the same pin. The added PPS wire on the Wio Tracker L1 goes into this table first, with the exact receiver pin and microcontroller pin (still an open test in `DECISIONS.md`).
- Keep the project's own bindings small and documented. Prefer vendor-neutral names such as capability flags.
**Warning signs:** "It built, but the feature is not there"; a `prj.conf` with hundreds of lines nobody reads.
**Phase:** structure, board bring-up.

### M2: Out-of-tree boards and the Zephyr hardware model v2

**What goes wrong:** Zephyr's board naming changed (board, revision, SoC, CPU cluster, variant, qualifiers). Documentation and answers from before the change use the old names. The upstream tree already has a Wio Tracker L1 board. A forked copy diverges from it, and each Zephyr update means merging by hand. Board files for the modified device (with the added wire) get the same board name as the unmodified one, and two physically different devices run the same build.
**Prevention:**
- Use the upstream board where there is one, and add the wire through an overlay or a named revision or variant of your own. Do not copy the upstream board folder. Give the modified device a distinct name that shows in the device's status, so a support request can tell which hardware it is.
- Keep your own boards in one `boards/` root, registered through the application's board root, using the current naming format. Check the layout against the board porting guide of the pinned release when you change release.
- Add a small check that each board folder has a documentation file, a capability description, and a default configuration.
**Warning signs:** Build commands with `-DBOARD=` strings found in old posts that fail on the pinned release; two folders that share most of a name.
**Confidence:** [MEDIUM]; confirm the exact naming rules in the pinned release's board porting guide.
**Phase:** structure, board bring-up.

### M3: Sysbuild, the bootloader image and the application drift apart

**What goes wrong:** With sysbuild the bootloader is a separate image with its own Kconfig and overlay files. Options set in the application's `prj.conf` do not reach MCUboot. The partition names, the signing key path and the flash driver for the external chip must be right in both. A change that works in the application breaks the bootloader build. `native_sim` and some boards do not build the bootloader at all, so the CI matrix has two kinds of builds.
**Prevention:**
- One place for the flash map (devicetree fixed partitions) that both images read. Never define the map twice.
- Put bootloader settings under the sysbuild folder of the application, board by board, and test the combined build for every board in CI, with a boot test on hardware at least nightly.
- Know which target produces the merged image to flash and which produces the signed update file; use the same names in scripts and documents.
**Warning signs:** The bootloader works only when built by hand; "MCUboot cannot open flash area" at start.
**Confidence:** [MEDIUM]. A Nordic forum report shows that MCUboot failed to open an external slot until the partitions were set in devicetree overlays rather than a vendor partition tool.
**Phase:** updates, structure.

### M4: Sleeping on the 32 kHz clock, waking the high-frequency oscillator in time

**What goes wrong:** Sleep and long-race mode use the low-frequency clock, which has a coarse step and a drift of tens of ppm. After a sleep, the high-frequency crystal needs time to start (a fraction of a millisecond on the nRF52840), and the radio's own oscillator and TCXO need time too (the LR20xx datasheet lists warm and cold starts of milliseconds from sleep to standby). A device that sleeps "until just before the slot" wakes late or early.
In addition, a 1 ms HB slot spacing cannot be bridged with sleep states of the chip: the radio stays in standby with the crystal on, or in a fast state, between slots.
**Prevention:**
- Define the sleep policy per mode: during a race window the high-frequency timer runs; between windows the device may sleep, wakes with margin, and re-locks to a PPS pulse before it sends.
- Request the high-frequency clock early and check that it is stable, using the clock-control API with its latency in the budget.
- Make the radio's low-power states a table: which state is used between which events, its current, and its wake time. Use the measured time, not the typical figure.
**Warning signs:** One "sleep until" function that all roles share; a long-race mode that was never tested together with transmitting.
**Confidence:** [MEDIUM].
**Phase:** timing, power and display.

### M5: PPS wire and pulse quality

**What goes wrong:** The wire added to the Wio Tracker L1 is a hand-made part. It can pick up noise from the SPI lines or the PA, or break through vibration and salt. Many receivers emit no pulse before a fix (or emit a different pulse), and the pulse width, polarity and configuration are set by commands. A false edge, or a pulse without a valid time, is taken as good.
**Prevention:**
- Validate each pulse: expected interval (with the frequency estimate from C3), pulse width, and the receiver's own fix state. Count rejected pulses as a health value.
- Capture with a hardware edge and a defined polarity. Do not debounce in software with a delay, because it adds latency; use a width and interval check after the capture.
- Make the PPS-missing state visible to the user (screen, LED) and to `obl-core` (no valid time base).
- Write the build instruction for the wire (receiver pin, microcontroller pin, strain relief, routing away from the antenna and the PA) in the repository as a hardware note, and have the firmware check at start that a pulse arrives within a defined time of a fix.
- Check the receiver's time-pulse settings by command at each start, because a factory default after a reset may differ.
**Warning signs:** Time quality that is good on the desk and bad on a boat; no counter for rejected pulses.
**Confidence:** [MEDIUM].
**Phase:** board bring-up, GNSS, timing.

### M6: NMEA parsing and the receiver's serial line

**What goes wrong:** Checksum errors are ignored, talker IDs differ between constellations (`GP`, `GN`, `BD`), empty fields are read as zero, a sentence is cut at the end of a buffer, a UART overrun drops bytes at 9600 baud while another thread is busy, a status flag "no fix" still carries a time (from the last fix) that is taken as current, and a new sentence order breaks a state machine.
**Prevention:**
- Parse with fixed-size buffers, check length and checksum before any field, and keep time and position in separate validity flags. Use interrupt or asynchronous UART with a ring buffer large enough for a full burst.
- Evaluate Zephyr's own GNSS subsystem and its NMEA parser before writing a new one, and keep the pairing with the pulse in your own code. Fuzz the parser with truncated and corrupted sentences, and with recorded files from each receiver.
- Count parse errors and show them in the status record.
- Do not use the position of a fix without the receiver's fix-quality indicator; `obl-core` needs the accuracy class, not only the coordinates.
**Warning signs:** `sscanf` on sentences; a parser test file with one clean sentence.
**Confidence:** [HIGH] for the failure modes in general.
**Phase:** GNSS.

### M7: GNSS start-up and power: always-on against periodic fixes

**What goes wrong:** The time to first fix depends on how the receiver starts: a hot start takes seconds; a warm start (ephemeris older than a few hours) and a cold start take tens of seconds or more. A receiver that is switched off between fixes loses the time pulse in the off period, so exact timing is gone exactly when long-race mode is on. The receiver's backup supply may not exist on a small board, so every power-up is a cold start. A current of 45 to 50 mA with the receiver always on is an estimate in `DECISIONS.md`, not a measurement; a 10 Hz receiver's extra current is also only from data sheets.
**Prevention:**
- Measure the current on the board in each mode (always on, one fix every 10 s, standby), and the time to first fix after each off period. Put the table in `DECISIONS.md`. That settles the open tests 1, 4 and 5 there.
- Treat long-race mode as a timing mode: with no pulse the time base is in holdover (C3), so the rule for when a device may send must be written for this mode.
- Check whether the receiver keeps its data between power cycles on the board (a backup supply, or a command that saves the state), and test what a hot start really needs.
- Do not let the phone's time or position substitute for the receiver without a flag in the data (the spec has the `time_derived` flag only for a derived time base).
**Warning signs:** A battery estimate with no measurement; timing tests that were only run with the receiver always on.
**Confidence:** [MEDIUM].
**Phase:** GNSS, power and display.

### M8: Radio chip set-up details that cost a day each

**What goes wrong:**
- The TCXO supply through a DIO pin: voltage and start delay must be set before the first calibration. A too short delay makes the oscillator-start error appear and the first transmission after sleep fail. The Wio Tracker L1 uses a 1.8 V TCXO supply through DIO3, an RF switch through DIO2 and a separate LNA enable line (per the Zephyr board page); the T-Beam board uses other lines.
- Switch settings (DIO2 or DIO rf-switch tables, external PA enable) are lost or reset when the chip goes through a cold sleep or reset, so they are applied after every wake.
- The BUSY line must be low before any command. Waiting for BUSY without a time limit hangs the thread forever if the chip is stuck after a brown-out; waiting inside a timing window blocks everything.
- Changing the packet type (HB to LoRa and back) every 250 ms resets modulation and packet parameters. The full sequence, with BUSY waits, must fit in the retune slot (slot 0 of an HB frame is 1 ms, specification v0.7, section Timing). The same applies in the other direction.
- The SX126x datasheet lists register-level workarounds (for example around PA clamping, 500 kHz bandwidth, implicit header timeout, inverted IQ). Take them from the Semtech datasheet and apply those that match the used mode. The US channel uses a 500 kHz bandwidth for LoRa.
- DMA-based SPI on the nRF52840 needs buffers in RAM, not in flash constants, and the fast SPI instance of that chip has had errata that depend on RAM placement. Check the chip errata list for the instance the board uses.
**Prevention:**
- A bring-up checklist per board with the lines above. A start-up self-test that reads back a known register and the chip's error flags.
- A timeout on every BUSY wait with a recovery path (reset the chip, re-run configuration, count it in status).
- Precompute the register image for each frame type and send it as one batch where the chip allows. Measure the retune time with the scope on the first board.
**Warning signs:** The radio works after a reset button press but not after a sleep; first packet after a long idle is lost.
**Confidence:** [MEDIUM]. The DIO and TCXO set-up is from the Zephyr board page; errata should be read from the datasheets.
**Phase:** radio drivers, board bring-up.

### M9: RX/TX turnaround and PA ramp against the draft slot plan

**What goes wrong:** The draft HB slot plan has 140 µs for receive-to-transmit turnaround and 15 µs of PA ramp (specification v0.7, section Timing). The LR20xx datasheet lists the time to leave receive (tens of microseconds, about 80 to 100) and to enter transmit from standby (about 75 to 105), so the sum can be above 140 µs, and the ramp setting has fixed steps. The draft says a device that needs more time must start earlier, in the guard time of the previous slot. This also means it stops receiving the end of the previous slot. On a real chip, some combinations cannot be done in time.
**Prevention:**
- Measure the real values on both chips: receive to transmit with the chosen ramp, standby to transmit, with the oscilloscope. Give the numbers back to the specification, which says its values are to be confirmed with reference transceivers.
- Make the driver refuse to transmit late, never to send "as soon as possible". A late packet in someone else's slot is worse than a missing one.
- Keep a table of which slot sequences (receive in slot n, send in slot n+1) are possible on each chip, and let `obl-core` know through a capability flag.
**Warning signs:** Packets that are heard but starting late by one fixed amount; neighbour devices report timing errors at the same offset.
**Confidence:** [MEDIUM]; the datasheet table was read from text extraction of a layout PDF, so check the figures on the original page.
**Phase:** radio drivers, timing.

### M10: Per-slot RSSI, receive time stamps and carrier sense

**What goes wrong:**
- The occupancy map needs a power reading for each 1 ms slot (specification v0.7, section Medium access control). That is a stream of SPI reads while the receiver also decodes packets. Reads can collide with the packet-ready interrupt.
- A tier 3 device that derives its time from received packets needs reception instants good to ±30 µs (specification v0.7, section Timing). Taking the time stamp in the interrupt routine after the packet is complete gives much worse accuracy. A hardware time stamp of the sync-word event is needed.
- Channel activity detection (CAD) is tempting for "polite" sending. The specification does not use carrier sense, because all devices start at the same instant. CAD takes milliseconds and changes the radio's state, so it can make the next slot late.
**Prevention:**
- Map the chip's sync or preamble detection to a pin that goes to the timer capture, and keep the receive time stamp in hardware on every board.
- Prove the per-slot RSSI scheme on a bench with a signal generator before coding the occupancy map; if the chip cannot give it, tell the protocol team early.
- Leave CAD out of the transmit path. If it is used for diagnostics, it runs outside slot-critical windows.
**Warning signs:** An RSSI map that updates only a few slots per frame; receive times with a spread that follows the interrupt load.
**Confidence:** [MEDIUM].
**Phase:** radio drivers, timing, roles.

### M11: Coexistence and RF side effects of the 1 W stage

**What goes wrong:** A strong transmitter close to a 2.4 GHz BLE radio, a GNSS antenna and the added PPS wire disturbs them: GNSS sensitivity falls while the PA is on (receiver desense), BLE drops, harmonics of the sub-GHz carrier land in the BLE or GNSS band. A bodge wire acts as an antenna.
**Prevention:**
- Test GNSS lock quality (carrier-to-noise values or fix accuracy) with the PA on at full power on the T-Beam; test BLE throughput during transmission.
- Keep the PPS wire away from the antenna feed, and short.
- Where the hardware allows, keep GNSS and BLE traffic away from transmit instants, and log the values that show interference (number of satellites, error counters) in the status record.
**Warning signs:** The fix gets worse when the radio sends; BLE reconnects at each burst.
**Confidence:** [LOW] to [MEDIUM]; this is a hardware matter that shows only in testing.
**Phase:** board bring-up, testing.

### M12: Stack sizes, heap, log buffers, watchdog, crash information

**What goes wrong:** A thread's stack overflows silently (small default stack for a thread that calls a file system or a crypto function). The deferred logger drops messages when its buffer is full, and then the one log line that mattered is missing. The heap becomes fragmented during a five-day run. An unhandled fault restarts the device with no record of why. A watchdog that is fed by a timer rather than by progress hides a stuck protocol thread.
**Prevention:**
- Enable stack guards and stack-usage reporting in development; log the high-water mark of each thread in the status record and fail CI if it exceeds 75 % of the size on a test run.
- No dynamic allocation after start-up. If `obl-core` or a library needs it, give it a static pool and report its high-water mark.
- Size the log buffer by measurement and count dropped messages. Turn the default level down on release builds, and move log output out of timing paths.
- Keep the reset reason and a short crash record in memory that survives a restart (not cleared at boot), and report it in the next status.
- Feed the watchdog from a supervisor that checks that each important thread has made progress. Keep it running through flash operations (long erases need a margin) and sleep.
**Warning signs:** A thread stack set to a round number "just in case"; a log with the line "dropped N messages"; a device that recovers from a fault and nobody knows.
**Confidence:** [HIGH].
**Phase:** structure, roles, every phase.

### M13: Track log in flash: file system or raw log, power loss, wear

**What goes wrong:**
- Auto-format: a file system that cannot be mounted after a power cut gets formatted by the mount call, and the five-day track is erased.
- A file system's cache and look-ahead buffers take RAM, its code takes flash, its calls need a larger stack than a default work queue has, and its mount time grows with its size.
- Syncing after every fix writes metadata at each step. At 1 Hz that is 86 400 commits per day to the same blocks; wear is levelled but the write load is high.
- Torn writes: a power cut in the middle of a page leaves a half record.
- A full log is not handled: it stops silently, or overwrites the start of the race.
- The external flash chip shares the flash map with the update slot (C10); the log area is smaller than assumed.
- The QSPI peripheral on the nRF52840 can leave the device drawing current after use if it is not put to sleep with the chip's deep power-down state.
**Prevention:**
- Use a plain append-only log for the track: fixed-size records with a sequence number and a CRC, written page by page into a ring of erase blocks. On boot, find the head by scanning for the last valid record. This has no format step to fail, little code and a known worst case. Use a file system, or Zephyr's own small storage layers, only for settings and small files.
- Never mount with auto-format on a partition that holds race data. Mount read-only first and copy out.
- Flush the open page at a fixed small interval (a few seconds) and accept the loss of the last interval on a power cut; document it.
- Give the log a version header and write the record format into `obl-core` or a shared document, because the on-board record is read by `obl-shore` and by `obl-core`'s decoder.
- Decide the full-log policy for each rate in `DECISIONS.md`'s table (0.7 MB at 0.1 Hz, 1.4 MB at 0.2 Hz, 3.5 MB at 0.5 Hz, 6.9 MB at 1 Hz, five days without a break at 16 bytes a fix), and show a warning before the log is full.
- Power the flash chip down between writes when the board allows it, and measure the idle current.
- Test with power cuts at random points, a full log, and a log that wraps.
**Warning signs:** A track of five days tested only as a short run; "mount failed, formatting" in a log; no log wrap test.
**Confidence:** [MEDIUM].
**Phase:** storage.

### M14: Bluetooth LE details: bonding, security without a screen, MTU and priorities

**What goes wrong:** Bond storage writes to internal flash (C6). A device with LEDs only cannot show a pairing passkey, so a "just works" pairing is used, and a bystander can connect and send commands. Updates and race commands need protection that does not rest on the BLE link alone. A phone asks for connection parameters that make the device wake more often than the battery plan allows. Some phones keep only a few connections.
**Prevention:**
- Protect commands at the application level (signed or authenticated commands from the registered phone, the project's key rules in `obl-core`), and treat BLE pairing as a convenience layer.
- Decide where bonds are stored and keep the writes out of racing windows.
- Fix the allowed parameter range on the device side and refuse requests outside it, so battery planning holds.
- Test with at least one iPhone and two Android makers.
**Warning signs:** Pairing that needs no action on the device; commands that are accepted from an unbonded phone.
**Confidence:** [MEDIUM].
**Phase:** phone link.

### M15: ESP32-S3 under Zephyr: BLE, flash, interrupts and cores

**What goes wrong:** On Espressif chips under Zephyr, BLE depends on binary radio libraries that must be fetched with a separate west step (the Zephyr board pages list this under binary blobs), so the build, CI and licence checks need an extra step and the blob is not open source. The BLE feature set may be smaller than on the nRF52840. Flash operations stop the cache; interrupt handlers must live in RAM. Dual-core support in Zephyr for this chip may be less mature than single-core. A hardware time stamp for the PPS pin needs a capture-capable peripheral and the matching Zephyr support, which may not exist as a ready driver.
**Prevention:**
- Make a spike on the T-Beam board before committing roles to it: BLE at the committee data rate, PPS capture with a hardware timer, an interrupt-while-flash-write test, and an update test.
- Start single-core, and place timing code deliberately.
- Record in the board description what is not supported, and let the role-selection rule use it (for example, no phone link on that board until proven).
- Check the blob licence terms before putting them in a public build or a release file.
**Warning signs:** The board "builds" but BLE is untested; a timing test not run on this board.
**Confidence:** [MEDIUM] on the blob step (Zephyr board pages); [LOW] on feature gaps, which must be tested on the pinned release.
**Phase:** board bring-up, phone link, timing.

### M16: A shared SPI bus, shared lines, and one long transfer at the wrong moment

**What goes wrong:** An e-ink or other peripheral on the same SPI bus as the radio, or the same chip-select group, takes the bus for the length of a display refresh transfer. A radio command at the slot instant waits. A shared power rail makes the display refresh current spike disturb the radio or the GNSS.
**Prevention:**
- Give the radio its own bus where the board allows, and where it cannot, give the radio priority at the bus lock and never start a long transfer when a slot window is near. Know the bus map of every board in the pin table (M1).
- Run display drawing in a low-priority thread, with the refresh triggered from a quiet period, never from a slot window.
**Warning signs:** Late packets that coincide with the display refresh.
**Confidence:** [MEDIUM].
**Phase:** board bring-up, power and display.

### M17: Display, battery and long-race power

**What goes wrong:**
- E-ink: a full refresh takes seconds, uses a high current for that time, and leaves ghosts after many partial refreshes. Cold weather slows it a lot. A device that blocks on the refresh stops everything else, if the call is made in an important thread. Showing the countdown on e-ink is impractical at the update rate that the start sequence needs. The specification wants the time and the countdown never to be withheld (specification v0.7, section on display settings).
- OLED: static content (a countdown frame, the address) burns in over a multi-day event. Dimming and a moving layout reduce it; turning it off conflicts with always-visible items.
- Battery measurement: the voltage divider reading falls during a transmission, a charger changes the reading, and a lithium cell's curve is flat in the middle. A percentage derived from a single reading jumps and may trigger false alarms in the telemetry (the system status carries a 1 % battery value). A low-battery decision made during a transmission is wrong.
- Long-race mode: the estimate of 5 race days of 8 hours in 1800 to 2000 mAh and 5 days without a break at over 5400 mAh (`DECISIONS.md`) leaves no reserve; each added feature (BLE streaming, display) takes from it.
- The label with the OBL address as a barcode or a QR code on a small screen: small modules, contrast and the pulse width modulation of an OLED can make it hard to scan.
**Prevention:**
- Display in its own thread, never in a slot window, with a defined refresh policy per panel type; use the e-ink for the slow screens (identity, status), and the OLED or LEDs for the time-critical ones, or accept a coarse countdown.
- OLED: contrast low by default, pixel shifting, and a defined blank time for non-critical content.
- Battery: sample at defined quiet moments, average, apply a temperature and load correction, count charge from the measured current of each mode as a second estimate, and show a trend, not a number that jumps.
- Make a power budget table by mode, from measurements, and re-check on every feature that touches the radio, GNSS, BLE or display.
- Test the barcode or QR code with real scanners, on both screen types, at sunlight and indoor brightness.
**Warning signs:** Battery percent that falls during a send and recovers; a device in a cold chamber that "hangs" for seconds at each screen change.
**Confidence:** [MEDIUM]; panel numbers depend on the part.
**Phase:** power and display.

### M18: Cryptographic ports: random numbers, key storage, hardware crypto

**What goes wrong:** The `random` port of `obl-core` is fed from something predictable (a time value, an unseeded generator). On ESP32 chips the hardware random generator only gives true randomness while the radio subsystem is running, according to Espressif's documents; at other times the numbers are weaker. Keys stored in plain flash are readable with a debug probe unless readback protection is set. Software crypto is slow and large, and it is slow inside a timing path.
**Prevention:**
- Implement the `random` port from the chip's hardware generator and verify how it behaves in the board's modes; run the generator's health tests where the platform offers them.
- Implement the `keystore` port with a clear statement of what protects the keys on each board, and enable debug-port protection in production images.
- Take all crypto out of the timing path (precompute or run at lower priority), and measure its time on the smallest chip.
**Warning signs:** `k_uptime_get()` anywhere near a key or nonce.
**Confidence:** [MEDIUM].
**Phase:** roles (integration with `obl-core`), release.

### M19: Multi-board CI cost and the board matrix

**What goes wrong:** Four boards, several roles, a bootloader build for each, and tests make the CI take too long. People stop waiting for it or turn off parts of it. A matrix that builds every role on every board builds roles that a board never plays.
**Prevention:**
- Generate the matrix from the capability description: each board builds only the roles it can play.
- Cache the toolchain and the west workspace. Run a quick job (layout checks, size gate on one board, `native_sim` tests) on each push, the full matrix on merges to the main branches and nightly.
- Keep a table of the build time of each job; when one passes ten minutes, split it.
**Warning signs:** Pull requests merged before CI is finished; skipped boards.
**Confidence:** [MEDIUM].
**Phase:** testing, structure.

### M20: Layering check built late, so the code is already tangled

**What goes wrong:** The layout rule ("shared code names no board, each part uses only the parts it may use") is checked automatically only after much code exists, and the first run of the check finds hundreds of violations that are then waived.
**Prevention:** Make the check one of the first things committed, with an empty repository, and require it to pass from then on. See C14.
**Phase:** structure.
**Confidence:** [HIGH].

---

## Minor Pitfalls

### m1: Windows development with a Linux CI

**What goes wrong:** Long paths hit the path length limit in deep Zephyr build folders; line-ending conversion breaks shell scripts and signing scripts; toolchain paths differ.
**Prevention:** Build in a short root folder, set the repository to keep line endings as they are, run scripts in the same shell in both places, and make CI the reference.

### m2: Licence and notice files not kept

**What goes wrong:** The firmware is Apache 2.0, and Zephyr, MCUboot and the Nordic hardware layer are permissive. Semtech's Zephyr module and its driver code carry the Clear BSD licence (checked: the licence file of the module states "The Clear BSD License", and its third-party file lists further permissive licences for parts such as the Zephyr integration, an Apache-licensed component, a message-authentication code file and a small serialisation library). Clear BSD is permissive, but it states that no patent rights are granted by the licence, and it requires the notice to be kept in source and in the documentation of binary distributions. Notices get lost when files are copied.
**Prevention:**
- Use SPDX headers on every file and a licence check in CI. Keep a notices file that lists each third-party part, its licence and its version, and update it at each release.
- Check any module licence file before using the module, including binary blobs for ESP32 (C9, M15). Do not assume.
- This is engineering guidance, not legal advice.
**Confidence:** [HIGH] for the Clear BSD text of the Semtech module; the module also offers a driver for the LR20xx family, which `PROJECT.md` marks to be checked.
**Phase:** release, structure.

### m3: Copyleft code copied "for reference"

**What goes wrong:** A driver or a state machine is lifted from a project under a copyleft licence, or rewritten from memory so closely that it is a derived work. The Apache 2.0 licence of this repository is then wrong. Code generated from examples or forum posts can carry the same risk.
**Prevention:**
- Write drivers from the chip data sheets and from the project's own test-program findings. Keep notes of the source (data sheet section) in the code comments.
- Do not open copyleft projects while writing the same function. The earlier radio test program is a reference for settings, not for code, and it is outside this repository.
- Run a licence and snippet scan in CI where a tool is available, and ask for the origin of any code that looks foreign in review.
**Phase:** every phase; check at release.

### m4: SPI buffers, const data and chip errata

**What goes wrong:** The nRF SPI peripheral uses DMA, which cannot read from flash. Constant command arrays passed to a transfer can fail or be copied depending on options. Some SPI instances have errata.
**Prevention:** Keep command buffers in RAM, read the errata list of the used chip revisions at bring-up, and put the used revision in the board description.

### m5: Hardware revision and unique identity

**What goes wrong:** Devices of different hardware revisions, or with and without the added PPS wire, run the same image. The status gives no way to tell them apart, so a field problem cannot be tied to a variant.
**Prevention:** Put the hardware variant and the build identifier in the status record and on the screen's about page; read the variant from a strap or a stored value set at assembly.

### m6: Time zone and local time on screens

**What goes wrong:** The screen shows a time derived from a wrong or missing UTC offset, or from the receiver's local-time field, and the crew reads it as a start time.
**Prevention:** Show UTC or the event's declared local offset, never the receiver's guess, and mark time that is not trusted.

---

## Phase-Specific Warnings

| Phase kind | Likely pitfall | Mitigation |
|------------|----------------|------------|
| structure | Layers leak from the first commit (C14, M20); size gate missing (C13); Zephyr pinned loosely or vendor-SDK advice used (C9) | Layout check and size report in the first CI job; manifest with hashes; note "upstream Zephyr" in decisions |
| structure | Flash map decided by accident (C10) | Written partition table per board before the first bootloader build |
| board bring-up | Wrong pins, silent Kconfig drops (M1); out-of-tree board copies upstream (M2); brown-out on the 1 W board (C7); bodge wire quality (M5) | Pin table, config assertions, scope and current measurement, hardware note for the wire |
| radio drivers | One interface hides two chips (C2); chip set-up details (M8); turnaround and ramp (M9); power and duty tables (C8) | Intent-level interface; bring-up checklist; measure turnaround; region and band table with calibration |
| timing | Normal Zephyr clock (C1); no drift correction (C3); BLE and flash load (C5, C6); sleep policy (M4) | Hardware capture and compare; interval-based frequency estimate; priority table; no internal flash writes in windows; measured jitter test with load |
| GNSS | Wrong second or wrong offset (C4); parser errors (M6); power and TTFF (M7) | Pairing rule with windows; leap-second tests; recorded NMEA replay; measured power table |
| storage | CPU stall by internal flash (C6); log design (M13) | Frequent data to external flash; append-only log with CRC; power-cut tests |
| phone link | Throughput and flow control (C16); security and bonds (M14); ESP32-S3 BLE (M15) | Sequence numbers and pull model; test on two phone systems; spike on T-Beam |
| updates | Partition map (C10); refusal and confirm (C11); keys (C12); sysbuild drift (M3) | Spike with power cuts; own confirm test not tied to GNSS; offline release key; flash map in one file |
| roles | Protocol logic in firmware (C14); crypto ports (M18); duty-cycle accounting (C8) | Review rule: "if it decides, it belongs in obl-core"; port tests; counters kept across reset |
| power and display | E-ink timing and current, OLED burn-in, battery error (M17); sleep and PPS (M4, M7) | Display thread; measurement table per mode; battery trend and averaging |
| testing | Simulation is too kind (C15); flaky timing tests; CI too slow (M19) | Test levels stated; simulated clock for logic; hardware bench for jitter; matrix from capabilities |
| release | Licences and notices (m2, m3); key custody (C12); second Zephyr move to LTS (C9) | SPDX and notices in CI; offline signing; scheduled migration phase |

## Hardware spikes to schedule first

These measurements decide design choices that are expensive to change later. Each should be a short, early phase with a result written into `DECISIONS.md`.

1. **End-to-end send instant** on the Wio Tracker L1 (SX126x, with the PPS wire) and on the T-Beam 1W LR2021: PPS edge to first symbol on the air, with the phone link and recording active. Decides C1, C2, C5.
2. **Time base holdover and pulse quality**: interval statistics, frequency estimate, behaviour when the wire is removed. Decides C3, M5.
3. **Receiver output timing**: when the time sentence arrives relative to the pulse at the real baud rate, after a cold start and after a hot start; when the offset becomes valid. Decides C4, M6, M7.
4. **Full-power transmission on the 1 W board** from a low battery, in the cold and in a closed case: supply, reset line, temperature, spectrum with the shortest ramp. Decides C7, C8, M9.
5. **Update spike on the Wio Tracker L1**: replace the factory bootloader, secondary slot in the external chip, swap time, power cut during swap, offset handling. Decides C10, C11.
6. **Phone throughput**: one iPhone and two Android phones at the committee data rate, in foreground and background, with sequence-number resume. Decides C16, M14.
7. **ESP32-S3 spike**: BLE, PPS capture, interrupt during flash write, binary blob step in CI. Decides M15 and the roles of the T-Beam.
8. **Internal flash stall**: measure the interruption of a PPS capture or a slot during an internal erase. Confirms C6.

## Open questions for deeper research in later phases

- Exact time-pulse and NMEA configuration commands of the Quectel L76K, and whether it can keep ephemeris between power-ups on the Wio Tracker L1 (from its command manual and the schematic).
- Whether the SX126x family can start a transmission by a hardware event with chip select under hardware control on each target SoC, and the true command-to-air latency (spike 1).
- Whether Zephyr's upstream BLE controller on the nRF52840 can be configured to keep its interrupts below a stated length (for C5), or whether the vendor controller would be needed; this is the only case in which leaving upstream Zephyr might be considered.
- Which MCUboot swap mode is the default in the pinned Zephyr release, and whether offset swap works with the chosen download path and an external secondary slot.
- National variants of the European band plan and the correct ERP and duty-cycle values for the HB and LoRa channels in each target country (a regulatory check, to be done before field use).
- The licence of the Espressif binary radio libraries for public redistribution.

## Sources

- Zephyr releases page (4.5.0 released 2026-10-28, 4.4.0 EOL 2027-04-12, 4.6 planned as LTS4 in April 2027, migration guide policy): https://docs.zephyrproject.org/latest/releases/index.html [HIGH]
- Zephyr board page for the Wio Tracker L1 (nRF52840, Quectel L76K on UART at 9600 baud, SX1262 with TCXO on DIO3 and RF switch on DIO2, 2 MB external QSPI flash, factory bootloader in the top 48 KB): https://docs.zephyrproject.org/latest/boards/seeed/wio_tracker_l1/doc/index.html [HIGH]
- Semtech Zephyr module (licence file "The Clear BSD License", third-party licence list, validated Zephyr version 4.4.2): https://github.com/Lora-net/usp_zephyr and its raw `LICENSE.txt` and `LICENSES.txt` [HIGH]
- LR2021/LR2022/LR2012 datasheet rev 2.2: section 5.2 (BUSY behaviour), section 5.5 (DIO Rx and Tx triggers), table 3-23 (mode switching times). The project keeps a copy in its documentation folder. [HIGH, table text extraction MEDIUM]
- MCUboot release notes (swap using offset introduced in 2.2.0, later fixes in 2.3.0 and 2.5.2): https://docs.mcuboot.com/release-notes.html [HIGH]
- Nordic DevZone threads on external-flash secondary slots, offset swap with download targets, and MCUboot failing to open an external slot (vendor SDK context; used as evidence of the traps only): https://devzone.nordicsemi.com/f/nordic-q-a/128463/swap_using_offset-support-in-ncs-dfu-target-fota-download/567987 , https://devzone.nordicsemi.com/f/nordic-q-a/124667/nf5340-mcuboot-never-launch-my-app-after-moving-mcuboot_secondary-to-external-flash [MEDIUM]
- Nordic DevZone thread on RTOS thread latency and microsecond radio timeslots on the nRF52832: https://devzone.nordicsemi.com/f/nordic-q-a/128833/nrf52832-rtos-thread-latency-causing-total-failure-of-mpsl-timeslots-for-micro-second-timesync-application/569656 [MEDIUM]
- Apple developer Q&A on Bluetooth LE connection parameters: https://developer.apple.com/library/archive/qa/qa1931/_index.html [MEDIUM, newer guidance may differ]
- Zephyr ESP32-S3 board pages (binary blobs fetched with a west step; Bluetooth HCI driver for Espressif): https://docs.zephyrproject.org/latest/boards/espressif/esp32s3_devkitc/doc/index.html [MEDIUM]
- OBL specification draft v0.7, sections Timing, Channel plan, Medium access control, Regulatory duty cycle (own paraphrase only); `obl-core/docs/porting.md`; `obl-shore/.planning/ARCHITECTURE.md` sections 3 and 4 (storage and rate figures); `.planning/DECISIONS.md` (Wio Tracker L1 facts, open tests). [HIGH for project facts]
- General engineering knowledge, not verified in a source in this research: nRF52840 flash erase time (about 85 ms per page, from the chip's product specification), high-frequency crystal start time, crystal tolerance of tens of ppm, e-ink and OLED behaviour, ESP32 random generator note (Espressif documentation). [MEDIUM to LOW; verify at the phase that uses them]
