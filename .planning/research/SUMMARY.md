# Research Summary: obl-firmware

**Domain:** Zephyr firmware in C for sailing race tracking devices (boat tracker, committee node, station radio, mark, safety boat)
**Researched:** 2026-12-20
**Overall confidence:** MEDIUM-HIGH. Zephyr, board, driver and datasheet facts were read in sources. Timing jitter, power, phone throughput and ESP32-S3 behaviour are reasoned and must be measured on hardware.

Where this summary differs from a single research file, the section "Conflicts between research files and how they were resolved" says why. Owner decisions in `PROJECT.md` and `DECISIONS.md` override research.

## Executive Summary

This is firmware for radio devices that must send within +-5 us of a slot on the HB (2-GFSK) channel, keep tracking without a phone, and record a signed track on board. The protocol lives in `obl-core`. The firmware is glue: it turns hardware events (time pulse, fix, packet, command) into `obl-core` events and carries out its actions (send these bytes at that time). The right shape is one Zephyr module with a thin app, one thread that owns the protocol, hardware facts in devicetree, one small interface per piece of hardware with a simulated twin for `native_sim`, and a layout check that fails the build when a layer leaks. Exact timing is done by hardware (timer capture and compare), never by threads or the 32 kHz kernel clock.

The recommended approach: pin Zephyr v4.5.1 now and plan one move to the 4.6 LTS in spring 2027. Use the upstream boards (`wio_tracker_l1`, `rak4631`) and extend them; write an own board only for the T-Beam 1W with LR2021. Write own radio drivers on top of vendored Semtech command layers (Clear BSD, permissive, no patent grant). Use the LR2021 hardware TX trigger pin for exact sending. On the SX126x, where only an SPI command starts a send, drive it from a hardware timer chain on the nRF52840 and prove the jitter on a logic analyser. Run this project's own MCUboot-based bootloader on every device, with signed images, rollback, and update only on a phone command and never while racing. Store tracks with FCB on external flash and settings with ZMS.

The main risks are: timing that works on the desk and fails under Bluetooth, flash and logging load; a flash map and bootloader decided too late (it cannot be changed over the air); the smallest board (Wio Tracker L1) running out of flash and storage once MCUboot, a second slot and the track share 2 MB; a committee node that depends on a phone link whose throughput is unproven; and layers that leak into each other. Mitigations are to measure first (hardware spikes), to put the layout check, size gate and CI in the very first phase, and to decide the flash map in the board phase.

## Key Findings

### Recommended Stack (from STACK.md)

**Core technologies**
- **Zephyr v4.5.1** (released 17 December 2026; supported to 28 October 2027): the first release with the Wio Tracker L1 board and GFSK in the LoRa API. Move to 4.6 LTS (planned April 2027) once it has its first bug-fix release.
- **Zephyr SDK 1.0.1, west 1.5.0, Python 3.12, CMake 3.28+:** build host. The developer PC has Python 3.14, so use a 3.12 virtual environment. `native_sim` runs on Linux only (WSL2 or a container on the developer PC; CI is Linux).
- **MCUboot (Zephyr's pinned copy), sysbuild, imgtool:** the own bootloader. ECDSA P-256 signing with an own key kept outside the repository. Swap mode "using offset" (4.5 default; the per-family default on ESP32 targets).
- **nrfx 4.6.0 (`hal_nordic`):** timer, GPIOTE and PPI chains for capture and compare on the nRF52840. Zephyr's own counter API has no capture.
- **Mbed TLS 4.1.1 + TF-PSA-Crypto 1.1.1 (PSA Crypto):** behind the `obl-core` ports (ECDSA P-256, SHA-256, HMAC, AES-128). Choose the Apache-2.0 option.
- **zcbor 0.9.1:** CBOR code from the `obl-shore` CDDL contract, for the record format.
- **FCB (track log), ZMS (settings, keys):** FCB is an append-only ring with per-entry checksums; ZMS is the current key-value store.
- **Display:** Zephyr display API, `ssd1306`/SH1106 family for OLED, `ssd16xx` (SSD1680) for e-ink, CFB for text. No LVGL. QR code from the MIT-licensed Nayuki C encoder (vendored).
- **Radio:** own API in `drivers/radio/`; vendored Semtech `sx126x_driver` v2.5.0 and `lr20xx_driver` v2.1.0 (with patch RAM images and work-arounds) under `third_party/`. Do not use Semtech's `usp_zephyr` module (a second radio scheduler, validated on 4.4.2) and keep `CONFIG_LORA` off.
- **Tests:** ztest and twister on `native_sim/native/64`, an own `obl,sim-radio` driver (frames between processes), hardware timing tests with a logic analyser, size gate with `rom_report`/`ram_report` and twister footprint compare. CI image `ghcr.io/zephyrproject-rtos/ci:v0.30.0`.

**Board status (Zephyr 4.5.x)**

| Board | Status | Work |
|-------|--------|------|
| Wio Tracker L1 (OLED) | upstream `wio_tracker_l1/nrf52840` | board extension: time pulse wire, MCUboot flash map, QSPI slot 1 |
| Wio Tracker L1 (e-ink) | not upstream | variant in the same extension (SSD1680 node, pins from the schematic) |
| RAK4631 | upstream `rak4631/nrf52840` | overlay only; layout already has MCUboot slots; GNSS and PPS depend on the base board |
| T-Beam 1W LR2021 | not upstream | own board (ESP32-S3), own binding `semtech,lr2021`, PA and RF switch pins, AXP2101 power chip |
| `native_sim` | upstream | 64-bit target, simulated radio and GNSS |

**Key technical facts**
- The LR2021 has a hardware TX trigger pin. A timer compare can drive it with no CPU and no SPI (76 us typical start latency, constant). The SX126x starts only by SPI command.
- No Zephyr GNSS driver implements the time pulse call, and kernel ticks are 30.5 us. PPS capture is own code on a hardware timer. The ESP32-S3 has no event matrix: use the MCPWM capture unit plus an interrupt in RAM that flips the LR2021 trigger pin.
- A crystal off by 20 ppm drifts 20 us per second. Measure timer ticks between pulses on every pulse and correct slot times; keep a time-quality value for `obl-core`.
- The LR2021 needs patch RAM after every reset and a work-around for receive-single. Do not hand-write its command layer.
- The old USB device stack is deprecated in 4.5: use `usbd` only (CDC ACM) for the station.

### Expected Features (from FEATURES.md)

**Must have (table stakes, v1)**
- One status record rendered by every backend (OLED, e-ink, LEDs, phone), one LED vocabulary, at most five screen pages, one-button grammar (short press next, long press select, hold at power-up for service).
- Joining: address as QR code and text, join through the phone, by invitation, and on the device alone. Needs `obl-core` NODE-08/09 and P22.
- Storage in three groups with format versions (identity, settings, records).
- On-board record for boat and safety boat: append-only, power-fail safe, rate from the event, capacity report, read-out over Bluetooth and USB, never erased by accident.
- Battery, charging, low-battery steps, ship mode, output power guard on the 1 W board.
- Diagnostics: device information, kept log, self-test (also the update confirm test), factory reset, watchdog, `native_sim` with replayed race tracks.
- Updates: signed images, test boot then confirm, recovery by button, gated Bluetooth transfer, refused while racing or on low battery.
- Station: USB link carrying Shore Link batches with frame check and sequence numbers, handshake, stand-alone behaviour.
- Committee: store-and-forward log in flash, same records over Bluetooth as a station sends over USB, commands from the phone, backlog display. Needs the added time pulse wire.
- Role selection from the board's declared abilities; role is not authority (certificate needed).

**Differentiators (cheap, high value)**
- Ready check ("ready to race" only when joined, fix good, time good, battery and space enough). Identify command (blink and beep). Signed evidence-quality record for tier 1 and 2.

**Defer**
- v1.x: long-race mode (needs measurements), certificate-based roles (needs `obl-core` P23), racing screen limits, crew actions, emergency bearing, battery check against regatta dates, radio test in service mode, committee backlog policy, cable update for station, slipway read-out point.
- v2+: microSD records, USB drive read-out, Wi-Fi updates, delta updates.

**Anti-features (never build):** messaging, mesh routing, Wi-Fi portal or web server on the device, maps and navigation, ranking on the device, crew-editable radio settings, remote administration over radio, automatic updates, several controlling phones, scripting, cloud accounts, position sharing outside a regatta.

### Architecture Approach (from ARCHITECTURE.md, corrected)

Nine rules: one module plus thin app; hardware facts only in devicetree; one interface per hardware kind with a sim twin; protocol stays in `obl-core`, glue only in `subsys/engine` and `subsys/ports`; one thread owns the protocol and everything reaches it through one bounded queue; roles are plug-ins in an iterable-section registry; a board allows roles through one devicetree node and a mismatch is a build error; dependencies point one way (checked by script); size is measured on every build.

**Major components**
1. **`drivers/radio` (sx126x, lr2021, sim)**: raw bytes in and out, send at a time, receive with hardware time stamp. Pure command encoder files with no Zephyr include are unit-tested on the PC.
2. **`drivers/hwtime` (nrf, esp32s3, soft, sim)**: free-running counter, hardware capture, hardware compare. Calibration values (`tx-latency-ns`, `rx-offset-ns`) live in devicetree.
3. **`drivers/gnss` + `subsys/gnss_feed`**: receiver commands Zephyr lacks (rate, sleep, pulse) and pairing of pulse N to second S with plausibility checks.
4. **`subsys/bus`, `engine`, `ports`, `caps`, `role`**: the glue and registry. Time unit contract: every event carries `local_us`; `obl-core` owns the map to UTC.
5. **`subsys/store`, `outbox`**: settings, record log, and one outbox that feeds USB (station) or Bluetooth (committee) with acknowledgement by log and sequence number. "The log is the outbox."
6. **`subsys/link_usb`, `link_ble`, `ui`, `power`, `update`, `diag`**: services. `update` reads a state snapshot ("is this boat racing") written by the engine, so there is no include cycle.
7. **`roles/{boat,committee,station,mark,safety}`**: role-only code; roles never touch drivers.

**Patterns:** interface with one implementation per family plus a sim and a contract test suite; pure core in each driver folder; registry by iterable section; facts in devicetree with `BUILD_ASSERT`; hardware does the microseconds.

**Checks:** layout script with rules F001 to F017 and fixture tests, and a footprint measure per board and role set with budgets, both in the first CI job.

**Folder layout change from the corrected research:** `boards/` holds only the T-Beam board and the Wio extension (`board.yml` with `extend:`), not a copy of the upstream Wio files.

### Critical Pitfalls (from PITFALLS.md)

1. **Timing built on Zephyr clocks, timers or threads (C1, C5, C6).** Prevent with hardware capture and compare, a priority table, no internal flash writes or logging near slots, and a jitter test (1000 triggers, mean, spread, worst) run with Bluetooth, recording and logging active.
2. **One radio interface hiding two chips with different timing powers (C2).** Make the interface about intent ("first symbol on air at T"), keep register code per family, publish a measured fixed latency per chip, modulation and ramp.
3. **No frequency discipline, wrong second paired with the pulse (C3, C4).** Estimate crystal rate from pulse intervals, keep a time-quality value, pair by rule and check "previous second plus one", wait for a valid UTC offset. A wrong integer second gives a wrong hop channel with perfect microsecond timing.
4. **Flash map and bootloader decided late (C10, C11, C12, C13).** The map cannot change over the air. Decide it per board in the board phase from a written table, spike power cuts during swap, keep the release key offline, never ship MCUboot's test key, and size-gate every build.
5. **Layers that leak (C14, M20).** Check includes and board names from the first commit. If a firmware function decides on message types, slots or race state, it belongs in `obl-core`.
6. **Committee bridge over Bluetooth with no flow control or resume (C16).** The device records first; the phone gets a copy with log and sequence numbers; pull or acknowledged push; the protocol thread never waits for the phone.
7. **1 W amplifier (C7, C8):** brown-out under load, region and duty-cycle limits. Measure on a low, cold battery; transmit only with a known region; keep duty-cycle counters across resets.
8. **`native_sim` false confidence (C15):** state what each test level can show; jitter only on hardware.

Also moderate: silent devicetree or Kconfig drops (check the final `.config`), ESP32-S3 Bluetooth blobs and flash/cache stalls (spike first), pulse validation on the hand-soldered wire, NMEA parsing, e-ink refresh in its own low-priority thread, and a plain append-only log with no auto-format.

## Conflicts between research files and how they were resolved

| # | Conflict | Resolution |
|---|----------|-----------|
| 1 | ARCHITECTURE planned an own `boards/seeed/wio_tracker_l1/` folder; PITFALLS M2 warned against copying; STACK found the board upstream. | Use the upstream board. Add a board extension (`board.yml` `extend:`) or overlay for the time pulse wire, e-ink variant, QSPI partitions and MCUboot layout. Only the T-Beam 1W LR2021 gets an own board. Fallback if the extension cannot remove the upstream UF2 partitions: a full copy under an own name with notices kept. The modified board gets a distinct name shown in the device status. |
| 2 | ARCHITECTURE pinned "4.5.x" and said 3.7 is the only LTS; PITFALLS said start on 4.5 and move to LTS4. | Pin v4.5.1 by tag. Schedule one phase to move to 4.6 LTS (planned April 2027) after its first bug-fix release. Never track `main`. |
| 3 | ARCHITECTURE listed timed transmit as an unknown ("chip trigger pin if one exists"); STACK found the LR2021 trigger pin. | LR2021: timer compare drives the trigger pin, no SPI in the time-critical path. SX126x: hardware chain (compare to SPIM start) on nRF52840 if it proves out, else highest-priority interrupt fallback, with the jitter measured under load. The interface stays intent-level. |
| 4 | ARCHITECTURE assumed ESP32-S3 pad capture through the event matrix; STACK found the S3 has none. | MCPWM capture for PPS and an interrupt in RAM for the trigger pin; GPIO interrupt reading a timer is the fallback. Spike before the T-Beam is promised for committee. |
| 5 | ARCHITECTURE had `hwtime` alarm firing "a prepared SPI go command" in a zero-latency ISR; STACK uses nrfx PPI chains directly. | `hwtime/nrf` uses `nrfx_timer`, `nrfx_gpiote` and `nrfx_gppi` directly. The ISR path is the fallback, not the base. |
| 6 | Record log: ARCHITECTURE had own `lib/ringlog`; PITFALLS M13 wanted a plain append-only log; STACK chose FCB; FEATURES F-REC-3 needs overwrite in an order that is not oldest first. | FCB on external flash is the base (settings in ZMS, not NVS). If the confirmed-first overwrite order cannot be built on FCB, add a thin own layer in `lib/` over per-sector state flags. Decide in the storage phase from the `obl-core` block layout (P19). |
| 7 | Bootloader: FEATURES and PITFALLS C10 left "keep the factory bootloader or replace it" open; STACK suggested starting on UF2 and switching later. | Decided by the owner on 20 December 2026: own bootloader on every device. Proposed, not confirmed: build it on MCUboot. Plan it as MCUboot from the board phase, because the flash map depends on it. The UF2 layout is only a bring-up convenience for first boards; flashing MCUboot needs an SWD probe once (the pads exist). The "chain MCUboot behind UF2" test is a one-day fallback for devices without a probe, not the plan. |
| 8 | Swap mode: FEATURES said different sector sizes force a slow scratch swap; STACK and PITFALLS C10 differ on defaults. | Use swap-using-offset with 4 KB sectors in both slots (internal nRF52840 and the QSPI chip both have them), keep the per-family default on ESP32. Verify default and offset behaviour at the pinned release in the update spike. |
| 9 | Wio flash budget: DECISIONS says 792 KB firmware space; STACK shows the MCUboot layout changes it; PITFALLS says 1.4 MB track does not fit beside 800 KB. | Treat 792 KB as obsolete. Plan MCUboot 64 KB, slot 0 of size S, slot 1 of S plus 4 KB on QSPI. Track space is about 2048 KB minus (S + 4 KB), so S must stay at or below about 640 KB for 0.2 Hz over 5 days. Measure the real image with `rom_report` first. |
| 10 | Copying from Zephyr: PITFALLS C9 said do not copy driver code from the tree; STACK allowed copying Zephyr's Apache-2.0 SX126x GFSK code with notice. | Read Zephyr's native drivers as a reference. Small copied parts are allowed with SPDX and attribution in `THIRD_PARTY.md`. Never copy code under another licence. |
| 11 | Semtech licence: ARCHITECTURE left it open; PITFALLS and STACK found Clear BSD. | Vendor the two command layers with licence and notices. Keep SPDX `BSD-3-Clause-Clear` on those files and note that the licence grants no patent rights. |
| 12 | Committee on the Wio: FEATURES and ARCHITECTURE doubted Bluetooth interference and storage; the owner decided the wire and the phone bridge. | Committee is allowed on the Wio with the wire. The `obl_board` allow-list and a `BUILD_ASSERT` enforce the pulse. Flash holds minutes only (2 MB bridges about 30 minutes at 30 boats and about 3 minutes at 150). The phone app is the server or the bridge to shore; this makes Bluetooth throughput a gated risk (spike 6). |
| 13 | Role name `safety` (ARCHITECTURE) against `safe` (FEATURES). | Cosmetic. Use `safety` for folders and Kconfig; settle names against `obl-shore` `nodes.toml` when the role registry is built. |
| 14 | FEATURES scoped all of the protocol-adjacent features into v1; PROJECT says protocol phases wait for `obl-core`. | Split every protocol-dependent feature (join, certificates, record blocks, racing state) behind a stub node until the matching `obl-core` phase lands. |

## Implications for Roadmap

Planning is preparation only, so the order is: structure, then boards and flash map, then timing and radio, then the glue and roles, then phone link and storage, then complete devices. Hardware spikes run early because they change design choices.

### Phase 1: Structure and checks
**Rationale:** Everything else depends on it, and a layer check added late finds hundreds of violations (C14, M20). Size problems must show from the first build (C13).
**Delivers:** `west.yml` (Zephyr v4.5.1 with name-allowlist, `obl-core` at a tag), `zephyr/module.yml`, folder layout, `layout.toml` and `layout.py` with fixture tests, size gate (`measure.py`, budgets per board and role set), CI (image, `native_sim` job, per-board build, manifest drift job), SPDX and licence scan, rewritten `README.md`, `THIRD_PARTY.md`, key policy text, `native_sim` build in WSL2 or a container.
**Addresses:** F-ROLE-1 scaffolding, D-10, F-DIAG-7 start.
**Avoids:** C9, C13, C14, M1, M19, M20, m1, m2.
**First test:** does `obl-core` build as a Zephyr module (unverified); does the Kconfig default from devicetree work (ARCHITECTURE question 9).

### Phase 2: Boards, flash map and own bootloader
**Rationale:** The flash map and bootloader cannot change over the air and fix image size; the time pulse pin and pin table are needed before timing work.
**Delivers:** Wio extension (OLED and e-ink, pulse pin, QSPI slot 1, MCUboot layout), RAK4631 overlay, T-Beam 1W board with `semtech,lr2021` binding, pin table per board, hello-and-blink per board, MCUboot with signing (test key in CI, release key offline), serial recovery by button, update spike (swap time, power cut at random points, wrong signature, downgrade), one-time SWD flashing procedure, first footprint numbers, written flash map table per board.
**Uses:** MCUboot, sysbuild, board extension.
**Avoids:** C10, C11 (map part), C12, M2, M3, M5 (wire note), C7 (first measurements).
**Research flag: needs research.** MCUboot with a slot in the QSPI chip has no upstream example; replacing the factory bootloader; T-Beam pins, PA enable and AXP2101 rails from the schematic.

### Phase 3: Time base and GNSS
**Rationale:** Every send and receive instant hangs on it. Spikes here decide the radio design.
**Delivers:** `hwtime` for nRF (capture, compare, PPI chains), sim and soft variants, ESP32-S3 MCPWM capture spike, L76K driver (rate, constellations, pulse), `gnss_feed` with pulse-to-second pairing, frequency estimate and time quality, pulse validation, replay of recorded NMEA, jitter measurement with Bluetooth, QSPI and internal flash writes active.
**Addresses:** F-UI-5 inputs, F-CMT-6.
**Avoids:** C1, C3, C4, C5, C6, M4, M5, M6, M7.
**Research flag: needs research.** ESP32-S3 capture on the HAL, nRF52840 SPIM chip-select in hardware, L76K command set.

### Phase 4: Radio drivers
**Rationale:** Depends on timing; the SX126x and LR2021 branches run in parallel after the interface is frozen.
**Delivers:** intent-level radio API, `sim` driver and contract tests, SX126x driver (untimed HB and LoRa first, then receive time stamp from DIO1 capture, then timed send), `rffe`, LR2021 driver with trigger-pin send and timestamps on the T-Beam, calibration values in devicetree, power table and output power guard, region gate, duty-cycle counters kept across reset, turnaround and ramp measurement, BUSY timeouts.
**Addresses:** F-PWR-7, F-DIAG-4 (service only).
**Avoids:** C2, C7, C8, M8, M9, M10, M11.
**Research flag: needs research.** SX126x timed send under Bluetooth load, LR2021 DC-DC versus LDO sensitivity, 1 W board spectrum.

### Phase 5: Engine, ports, roles skeleton
**Rationale:** The glue is needed before any complete device; it can start against a stub node and then follow `obl-core` phases.
**Delivers:** `bus`, `engine`, `ports` (PSA crypto, keystore, random, storage), `caps`, `role` registry with the allow-list `BUILD_ASSERT`, `radio_exec` job table, `boat` role (tier 3) end to end, scenario tests on `native_sim` with simulated radio and replayed 1 Hz race tracks, time unit contract frozen with `obl-core`.
**Avoids:** C14, M12, M18.
**Dependency:** `obl-core` phase 2 and later. Research flag: standard patterns once the contract is agreed; ECDSA P-256 verify time on Cortex-M4 needs a short measurement.

### Phase 6: Storage and recording
**Rationale:** Needs the flash map (phase 2) and the `obl-core` record block layout (P19). The outbox is shared by station and committee.
**Delivers:** ZMS settings in three groups with format versions, FCB track log on QSPI, optional own layer for confirmed-first overwrite, capacity report, outbox with acknowledgement, quiet-window rule for internal flash, power-cut and wrap tests, deep power down of the QSPI chip.
**Addresses:** F-REC-1 to F-REC-9, F-CMT-1, F-CMT-5.
**Avoids:** C6, M13.
**Research flag:** standard patterns for FCB and ZMS; the overwrite order needs a short design spike.

### Phase 7: Phone link, UI and power
**Rationale:** Needs the engine and storage. The committee bridge turns on Bluetooth throughput, so measure it early in this phase.
**Delivers:** pairing and bonded phones, framed pipe with resume, L2CAP versus GATT decision from phone tests, SMP over Bluetooth with authentication, status record and renderers (OLED, e-ink, LEDs), one-button grammar and menu, QR code of the address, join flows (as far as `obl-core` allows), battery and ship mode, ready check, identify command, diagnostics and watchdog.
**Addresses:** F-UI-*, F-BTN-*, F-LINK-*, F-JOIN-1 to F-JOIN-6, F-PWR-1 to F-PWR-4, D-1, D-5, F-DIAG-*.
**Avoids:** C16, M14, M15, M16, M17.
**Research flag: needs research.** Throughput with one iPhone and two Android phones, in foreground and background; ESP32-S3 Bluetooth blob step; QR readability on the 128 x 64 OLED.

### Phase 8: Updates over the air (application side)
**Rationale:** The bootloader exists from phase 2; this phase adds the service on top of the engine state snapshot.
**Delivers:** gated MCUmgr transfer (refuse at start, at each block and before swap, when racing, on low battery, with no command), confirm after self-test, migration only after confirm, unconfirmed-record report before accepting, update progress shown, tests with power cuts and bad images.
**Addresses:** F-OTA-1 to F-OTA-7.
**Avoids:** C11, M3.
**Research flag:** standard patterns.

### Phase 9: Complete devices (roles)
**Rationale:** Each role is small once the services exist.
**Delivers:** `station` (USB CDC with framing agreed with `obl-shore`, handshake, stand-alone ring, LED activity), `committee` (outbox over Bluetooth, phone commands, backlog display, requires pulse), `mark`, `safety`; role selection with certificates when `obl-core` P23 lands; measured size per role on the Wio.
**Addresses:** F-STN-*, F-CMT-*, F-ROLE-*, F-JOIN-7.
**Dependency:** `obl-shore` Shore Link in C (`link-c`) and `obl-core` phases.

### Phase 10: Hardware bench and measurement (parallel track from phase 3)
**Delivers:** nightly timing and radio tests on boards, current per mode table in `DECISIONS.md` (tests 1, 4, 5), long-race mode design (F-PWR-5), 1 W board thermal and supply tests, slot-sequence table per chip, regression of jitter under load.
**Avoids:** C15, C7, M7.

### Phase 11: Move to Zephyr 4.6 LTS, release hardening
**Delivers:** migration against the release guide (LoRa API, nrfx GPPI, board names), manifest pin update, licence and SBOM scan, release key custody check, test key refused in release builds, readback protection on production devices.
**Avoids:** C9, C12, m2, m3.
**Timing:** after April 2027 and the first 4.6 bug-fix release.

### Phase ordering rationale
- Structure before everything because layer rules and size gates cannot be added late.
- Boards and flash map before timing and storage because the map is permanent and the pulse pin must exist.
- Timing before radio because the radio design (trigger pin or chain) depends on measured jitter.
- Engine and roles after radio and `obl-core` phase 2; storage after both the flash map and the block layout.
- Updates last in the stack but the bootloader first, so signing and recovery are tested from the start.
- The hardware bench runs beside phases 3 to 9, not at the end.

### Research flags summary
- **Needs deeper research or a spike:** phase 2 (MCUboot with QSPI slot, bootloader replacement, T-Beam pins), phase 3 (ESP32-S3 capture, L76K, SPIM chip-select), phase 4 (SX126x timed send, LR2021 power mode, PA), phase 7 (phone throughput, ESP32-S3 Bluetooth, QR size).
- **Standard patterns, skip research:** phase 1 (except two first-build checks), phase 5 once the time unit contract is settled, phase 6 for FCB and ZMS, phase 8, phase 9 for station USB.

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | Zephyr v4.5.0 sources, release lists, Semtech repositories and the LR20xx datasheet rev 2.2 were read. Python 3.14 note, ESP32-S3 Bluetooth, SPIM chip-select and ECDSA timing are LOW or MEDIUM and listed as spikes. |
| Features | MEDIUM | Project facts are HIGH (planning files of the three sibling repositories). User expectations come from product categories, not a source survey. RAK4631 base-board features were not checked. |
| Architecture | MEDIUM | Zephyr mechanisms read in docs; the component design is reasoned and not yet built. Timing path and Kconfig-from-devicetree defaults are unverified until the first build. |
| Pitfalls | MEDIUM | Release facts, Semtech licence, MCUboot history and datasheet behaviour are HIGH. Jitter under load, brown-out, phone throughput, ESP32-S3 behaviour and battery figures are reasoned and must be measured. |

**Overall confidence:** MEDIUM-HIGH for structure and stack choices; MEDIUM for anything that depends on measurement.

### Gaps to address
- **Timed send on the SX126x:** whether a hardware chain (compare to SPI start with hardware chip select) works on the nRF52840 and what jitter the interrupt fallback gives. Spike in phase 3 and 4.
- **ESP32-S3 timing and Bluetooth:** MCPWM capture driver, interrupt in RAM during flash writes, Bluetooth blob build step and licence recording. Spike before committing roles to the T-Beam.
- **MCUboot in the Wio:** boot size with the QSPI driver, swap time, power cut at each stage, and the one-time replacement of the factory bootloader on devices without a probe.
- **Wio flash budget:** real image size (`rom_report`), which decides S and so the track space.
- **Phone throughput:** about 14 KB/s for 150 boats against 100 to 300 kbit/s working figure; L2CAP channel against GATT; iOS background rules. Decides whether the Wio committee node is more than a small-race device.
- **Pulse wire:** which receiver pin and which free microcontroller pin (DECISIONS test 6), and pulse quality on a boat.
- **L76K configuration:** command set for rate, constellations, pulse and backup supply; SSD1680 pins of the e-ink variant (from the schematic).
- **Battery and long-race mode:** no measured current exists (DECISIONS tests 1, 4, 5). HFXO policy, GNSS duty cycle and Bluetooth interval trade against each other.
- **Open points in sibling repositories:** how a phone is accepted (`obl-core`), uncertified role behaviour, whether APP-04 means CSV on the device, record block layout (P19), Shore Link in C and its Zephyr module file (`obl-shore/link-c`), USB framing agreed with `obl-shore`, per-feature Kconfig switches in `obl-core` for the smallest board.
- **Decisions still open here:** build the bootloader on MCUboot (proposed, not confirmed), cable update for the station, battery threshold for an update, region and duty-cycle limits per country (a regulatory check before field use).

## Sources

### Primary (HIGH)
- Zephyr v4.5.0 sources and docs: boards for `wio_tracker_l1`, `rak4631`, `esp32s3_devkitc`; `lora.h` and native SX126x driver; GNSS API; MCUboot and sysbuild Kconfig; MCUmgr Bluetooth and callbacks; FCB, ZMS, secure storage; USB; release page and release-management wiki (4.5.1 on 2026-12-17, 4.6 LTS planned April 2027).
- LR2021/LR2022/LR2012 datasheet rev 2.2: DIO triggers (section 5.5), timestamps, start-up timing, BUSY behaviour (section 5.2).
- Semtech repositories: `sx126x_driver` v2.5.0, `usp` (LR20xx driver v2.1.0), `usp_zephyr` v1.3.0 (Clear BSD).
- nrfx 4.6.0 in `hal_nordic`; ESP-IDF chip capability headers for the ESP32-S3 (no event matrix); MCUboot release notes and design pages.
- Project documents: `.planning/PROJECT.md`, `.planning/DECISIONS.md`, `obl-core/.planning/*`, `obl-core/docs/porting.md`, `obl-shore/.planning/ARCHITECTURE.md`.

### Secondary (MEDIUM)
- Vendor wikis for the Wio Tracker L1 and the T-Beam 1W (the LR2021 variant is not described there; check the unit).
- Apple connection parameter guidance (older note; newer guidance may differ) and vendor forum threads on external-flash MCUboot slots and thread latency.
- Nordic throughput sample figures (older SDK, same controller design).

### Tertiary (LOW)
- Crystal tolerance, e-ink and OLED behaviour, ESP32 random generator note, high-frequency crystal start time: general knowledge to be verified in the phase that uses it.

---
*Research completed: 2026-12-20*
*Ready for roadmap: yes*
