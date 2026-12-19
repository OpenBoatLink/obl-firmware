# Technology Stack

**Project:** obl-firmware (Zephyr firmware for OBL radio devices)
**Researched:** 2026-12-20
**Method:** Zephyr source and docs read at tag v4.5.0, GitHub release lists, Semtech repositories and the LR20xx datasheet (rev 2.2). Nothing below is from memory unless marked LOW.

Confidence tags: HIGH = read in official source or docs at the pinned version. MEDIUM = partly verified, or inferred from verified facts. LOW = not verified, needs a spike.

## Read this first: findings that change project assumptions

1. **Zephyr 4.5 has 2-GFSK in its LoRa API and a native SX126x driver.** `include/zephyr/drivers/lora.h` at v4.5.0 has `struct lora_modem_config_gfsk` (bit rate, deviation, bandwidth, pulse shape, sync word, preamble, whitening, fixed length, CRC switch). The experimental native driver `drivers/lora/native/sx126x/` implements it (bit rate up to 300 kbit/s, which is the HB rate). The statement "Zephyr has no 2-GFSK" is out of date. **Still true:** no send at an exact time, no receive timestamp, no LR2021 driver (the only native LR driver is for the LR1121). The own-driver decision stays, but the reason is now timing, not modulation. (HIGH)
2. **The Wio Tracker L1 is upstream since Zephyr 4.5.0** as `wio_tracker_l1/nrf52840`. It has SX1262, SH1106 OLED, GNSS on UART, QSPI flash and battery divider in devicetree. It has no time pulse, no e-ink variant, no MCUboot layout and no partitions on the QSPI flash. Those four go into an out-of-tree board extension. (HIGH)
3. **The upstream Wio layout is for the board's UF2 bootloader, not for MCUboot.** The application gets 788 KiB at 0x27000, a 156 KiB SoftDevice area stays unused, and the bootloader sits at 0xF4000. Rollback and signed images need MCUboot, which replaces that bootloader (one SWD flash). This must be decided early. (HIGH for the layout, MEDIUM for the migration path)
4. **The LR2021 has a hardware TX trigger pin.** A DIO set to `TX_TRIGGER` starts a transmission when it is asserted, the same as `SetTx`. A timer compare can drive that pin with no CPU and no SPI. Start latency from standby is 76 us typical (XOSC) and 106 us typical (RC). This is the best fit for the +-5 us goal. The SX126x has nothing like it. (HIGH, datasheet 5.5 and timing table)
5. **The LR2021 needs a patch RAM image after every reset and after sleep without retention**, and has a sensitivity penalty with the DC-DC (SIMO) for FSK and LoRa. The patch and the work-arounds exist only in Semtech's driver. Do not hand-write the LR2021 command layer. (HIGH, driver README)
6. **No Zephyr GNSS driver reports the time pulse.** The API has `gnss_get_latest_timepulse()` (kernel ticks), but no driver in 4.5 implements it. Kernel ticks on nRF52840 are 30.5 us. PPS capture is own code on a hardware timer. (HIGH)
7. **The ESP32-S3 has no event matrix (ETM).** Hardware timer-to-pin chains like on the nRF52840 are not available. Use the MCPWM capture unit for PPS and an in-RAM timer interrupt that flips one pin (the LR2021 trigger). (HIGH for "no ETM", MEDIUM for the rest)
8. **The old USB device stack is marked deprecated in 4.5** (`USB_DEVICE_STACK [DEPRECATED]`). Use the new `usbd` stack only. (HIGH)
9. **`native_sim` runs on Linux only.** The developer PC is Windows: use WSL2 or a container for `native_sim`, and the ARM and Xtensa toolchains natively. Zephyr wants Python 3.12 and CMake 3.28 or newer. (HIGH for the docs, MEDIUM for WSL2 working well)
10. **Release timing:** the next LTS (Zephyr 4.6, "LTS4") is planned for April 2027. Pin 4.5.x now and plan one upgrade window. (HIGH)

## Recommended Stack

### Core platform

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| Zephyr RTOS | **v4.5.1** (released 2026-12-17; 4.5 supported to 2027-10-28) | Kernel, drivers, BLE, USB, storage | Only a release with the Wio Tracker L1 board and the GFSK LoRa API. 4.4.x lacks both. 3.7 LTS lacks both and is old. | HIGH |
| Zephyr SDK | **1.0.1** (2026-03-25) | ARM and Xtensa toolchains | The SDK that the official CI image and Semtech's module validation use. | HIGH |
| west | 1.5.0 | Workspace tool | Current release. Zephyr 4.5 needs west 0.14 or newer. | HIGH |
| Python / CMake | 3.12 / 3.28.0 or newer | Build host | Minimums from the Zephyr 4.5 getting-started page. Developer PC has Python 3.14 installed: use a 3.12 virtual environment. | HIGH |
| MCUboot | 2.5.0-dev as pinned by Zephyr 4.5 (last upstream tag v2.4.0) | Boot loader, signing, rollback | Zephyr's own module. Do not add a second copy. | HIGH |
| imgtool | from the MCUboot module | Image signing | Sysbuild calls it. `west sign` support for imgtool was removed in 4.5. | HIGH |
| nrfx | 4.6.0 (inside `hal_nordic`) | nRF52840 timers, GPIOTE, PPI | Needed for exact timing. BSD-3-Clause. | HIGH |
| Mbed TLS + TF-PSA-Crypto | 4.1.1 + 1.1.1 as pinned by Zephyr 4.5 | PSA Crypto | Zephyr's PSA Crypto API is implemented on it. Newer upstream releases exist (4.3.0, 1.3.0); do not override the pin. | HIGH |
| zcbor | 0.9.1 as pinned by Zephyr 4.5 (upstream latest 0.9.3) | CBOR for the Shore Link record format | Same schema language (CDDL) as the `obl-shore` contract. | HIGH |

Pin policy: pin Zephyr by tag (`v4.5.1`), `obl-core` by release tag, and everything else comes from Zephyr's own `west.yml` through `import`. Move to 4.6 (LTS) once it has had its first bug-fix release. Budget one phase for that move; the nrfx GPPI API and the LoRa API both changed in the last year.

### Boards (hardware model v2 names)

| Board | Upstream in 4.5.0? | Board target | What to do | Confidence |
|-------|--------------------|--------------|------------|------------|
| Seeed Wio Tracker L1 (OLED) | **Yes**, new in 4.5.0 | `wio_tracker_l1/nrf52840` | Use as base. Add a board extension (see below) for the time pulse pin, QSPI partitions and the MCUboot layout. | HIGH |
| Seeed Wio Tracker L1 (e-ink) | **No** | none | Own variant of the same board: replace the SH1106 node by an SSD1680 e-paper node (122 x 250). The earlier radio test program used an SSD1680 panel on a second SPI bus; check pins in the schematic. Zephyr has `solomon,ssd1680`. | MEDIUM |
| RAKwireless RAK4631 | **Yes** | `rak4631/nrf52840` (needs a base-board shield, `rakwireless_rak19007` in the docs) | Use as is for radio and BLE tests. Its devicetree already has MCUboot at 0 (64 KB), two 384 KB slots and 192 KB storage on 1 MB internal flash, and no external flash. No GNSS node: a GNSS module and its PPS pin depend on the chosen base board. | HIGH for layout, LOW for GNSS |
| LilyGo T-Beam 1W with LR2021 | **No** | own: `tbeam_1w_lr2021/esp32s3/procpu` | Out-of-tree board. Upstream `ttgo_tbeam` is the old ESP32 T-Beam, not this board. Copy the pattern of `esp32s3_devkitc` (MCUboot default through `Kconfig.sysbuild`, `zephyr,bt-hci`, USB OTG as UDC). Needs own binding `semtech,lr2021` (upstream has only `semtech,lr1121`). Board has an AXP2101 power chip (Zephyr has MFD, charger and fuel gauge drivers for it), an SH1106 OLED and an L76K-class GNSS module (LilyGo wiki; confirm on the unit). | MEDIUM |
| ESP32-S3 DevKitC | Yes | `esp32s3_devkitc/esp32s3/procpu` | Use as the cheap bring-up board for the ESP32-S3 timing spike before the T-Beam board exists. | HIGH |
| `native_sim` | Yes | `native_sim/native/64` | Use the 64-bit target (no 32-bit libraries needed). Linux only. | HIGH |
| nRF52840 DK | Yes | `nrf52840dk/nrf52840` | Optional: cheap place to prove the PPI timing chain with a logic analyser before the PPS wire is soldered. | HIGH |

Board extension (Zephyr 4.x): a `board.yml` with `board: extend: wio_tracker_l1` adds variants to an upstream board from our own repository, without copying the upstream files. Use it for `wio_tracker_l1/nrf52840/obl` (time pulse pin, QSPI partitions, MCUboot layout) and `.../obl_eink`. If the extension cannot delete the upstream UF2 partition nodes cleanly, fall back to a full copy of the three upstream files under our own board name (Apache-2.0, keep the notices). (MEDIUM)

The app repository doubles as a Zephyr module: a `zephyr/module.yml` with `board_root: .` and `dts_root: .` makes `boards/` and `dts/bindings/` visible to the build. (MEDIUM; this is the pattern of Zephyr's example application.)

### Radio

| Component | Recommendation | Licence | Confidence |
|-----------|----------------|---------|------------|
| Radio API | Own API, own drivers in `drivers/radio/`: `obl_radio_tx_at(time)`, `obl_radio_rx(...)` with a receive timestamp, HB and LoRa modes. Zephyr's `lora` API is not used in the product (`CONFIG_LORA=n`). Use `lora_shell` only for bring-up. | Apache-2.0 (own) | HIGH |
| SX126x command layer | Semtech `sx126x_driver` **v2.5.0**, vendored with its LICENSE under `third_party/semtech/sx126x_driver/`, plus an own HAL (about six functions) and an own state machine. Reference only: Zephyr's native SX126x driver (read its GFSK register code and bandwidth table, do not depend on it). | Clear BSD (`BSD-3-Clause-Clear`) | HIGH |
| LR2021 command layer | Semtech `lr20xx_driver` **v2.1.0**, vendored from the `Lora-net/usp` repository (path `smtc_rac_lib/smtc_radio_interface/radio_drivers/lr20xx_driver`) under `third_party/semtech/lr20xx_driver/`. Contains the patch RAM images (`lr20xx_pram_lr2021.h`) and the work-arounds. Own HAL and own state machine on top. | Clear BSD | HIGH |
| Semtech Zephyr module `usp_zephyr` (v1.3.0, validated with Zephyr 4.4.2 and SDK 1.0.1) | **Do not add as a dependency.** It brings the whole USP/LoRa Basics Modem scheduler (a second radio arbiter) and is validated against 4.4.2, not 4.5. Use it as a reading reference for LR2021 board shields (PA table, RF switch settings). | Clear BSD for Semtech code; the file `LICENSES.txt` lists third-party parts (AES by Gladman, nanopb in zlib style) | HIGH |

Why vendor and not write the LR2021 layer: the LR2021 will not reach its stated performance without the patch RAM, and the LoRa receive-single mode can hang without the driver's work-around. These live only in Semtech's driver. Why vendor and not use `west`: the driver is a folder inside a large repository; vendoring a pinned copy with a script that diffs it against the upstream tag keeps the workspace small. The Clear BSD licence allows this if the copyright and licence text stay in the files and in `THIRD_PARTY.md`.

Licence compatibility with Apache-2.0: Clear BSD is permissive and can sit inside an Apache-2.0 project. Two points: (a) it states that it grants no patent rights, so the Apache-2.0 patent grant of this project does not cover those files; (b) keep SPDX tags per file (`BSD-3-Clause-Clear` on Semtech files, `Apache-2.0` on ours) so a REUSE check can pass. Zephyr's native SX126x and LR1121 drivers are Apache-2.0 and may be copied from with attribution, but they are marked experimental and are shaped around the blocking `lora_send` API, so they are a reference, not a base.

Radio design points for the roadmap (all from the datasheet or Zephyr source):
- **DT bindings:** the own SX126x driver can reuse the upstream binding `semtech,sx1262` (properties: reset, busy, dio1, rx-enable, `dio2-tx-enable`, `dio3-tcxo-voltage`, TCXO start delay). The Wio and RAK4631 board files then stay valid. Keep `CONFIG_LORA` off so Zephyr's drivers do not bind to the same node. (MEDIUM: binding reuse checked in the upstream board file, not yet built)
- **LR2021 trigger rules:** configure the DIO function only in standby RC mode (datasheet 5.2); the trigger is dropped, and `CHIP_BUSY` set, if a mode-change command is running when it arrives, so keep SPI quiet around the TX instant; fill the TX FIFO before the trigger (a FIFO write after the trigger is also allowed for long packets).
- **LR2021 timestamps:** `SetTimestampSource` and `GetTimestampValue` give event times (last bit sent, last bit received, FSK sync detected, LoRa header detected) in 32 MHz ticks relative to the NSS edge of the request. Use them for receive time on boards without PPS.
- **SX126x receive time:** no timestamp command. Wire DIO1 (sync word or header detected) to a timer capture (see Timing).
- **LR2021 DC-DC:** the SIMO regulator costs FSK and LoRa sensitivity. Decide per board whether to run on the LDO for receive-critical roles. Needs a bench test.
- **PA control on T-Beam 1W:** the discrete power amplifier and LNA enable lines are board pins, not radio pins. They must follow the same timer as the TX trigger.

### Exact timing (+-5 us)

Time model: the GNSS time pulse is the only source of exact time. A free-running hardware timer captures every pulse edge. The crystal error (up to about 20 ppm, so up to 20 us per second) is removed by measuring timer ticks between two pulses. A TX instant is `last pulse capture + slot offset x measured ticks per microsecond - fixed radio latency`. The fixed latency is measured once per board. Between pulses nothing but the hardware timer runs; the 32.768 kHz real-time counter is far too coarse (30.5 us per tick) and is used only for sleep, tier 3 timing (+-0.7 ms) and holdover bookkeeping.

**nRF52840 (Wio Tracker L1, RAK4631): all in hardware, no CPU in the path**

| Job | Chain | Resolution |
|-----|-------|------------|
| Capture the PPS edge | pin, GPIOTE IN event, PPI, TIMER CAPTURE task | 62.5 ns at 16 MHz |
| Capture a radio event (SX126x DIO1) | same chain with the DIO1 pin | 62.5 ns |
| Start LR2021 TX | TIMER compare event, PPI, GPIOTE OUT task, DIO pin with `TX_TRIGGER` function | 62.5 ns plus a constant 76 us radio latency |
| Start SX126x TX | TIMER compare, PPI, SPIM START with a prepared DMA buffer holding `SetTx` (needs the chip-select handled by hardware or a second GPIOTE task) | about 1 us plus a constant radio latency |
| Fallback for SX126x | TIMER compare interrupt at the highest priority that sends `SetTx` by SPI | a few us, but exposed to CPU stalls (see pitfalls) |

- Use `nrfx_timer`, `nrfx_gpiote` and `nrfx_gppi` (`nrfx_gppi_conn_alloc()` and `nrfx_gppi_conn_enable()`) directly. Zephyr's `counter` API for the nRF TIMER has alarms but no capture. The `nrfx_gppi` allocator already excludes the PPI channels that the Bluetooth controller uses (`NRFX_PPI_CHANNELS_USED_BY_BT_CTLR`). (HIGH)
- The Bluetooth controller uses RTC0, TIMER0 and the RADIO peripheral. Take TIMER2 for the time base and keep TIMER3 spare; mark them in devicetree so no other driver claims them. (MEDIUM: resource file read at 4.5.0; confirm TIMER numbers in the nRF52840 devicetree when the first spike is built)
- The TIMER runs from HFCLK. Keep the crystal oscillator (HFXO) requested through the clock-control API while the timer is in use. This costs current: the long-race mode needs a design that runs the timer only around pulses and slots. Measure it (DECISIONS test list items 1 and 4).
- SPIM3 on the nRF52840 may offer hardware chip select; this was not confirmed in the product specification. Verify before choosing between the SPIM-start chain and the interrupt fallback. (LOW)
- Internal flash erase on the nRF52840 halts the CPU for a long time (the data sheet page erase is in the tens of ms). Hardware chains keep running, interrupt code does not. This is the strongest reason to log tracks to the QSPI flash, not the internal flash, and to prefer the LR2021 trigger.
- Zephyr's system clock on the nRF52840 is the RTC at 32768 Hz. `k_uptime_get()`, `k_timer` and `counter` on the RTC cannot meet +-5 us. They are fine for everything slower.

**ESP32-S3 (T-Beam 1W)**

| Job | Approach | Confidence |
|-----|----------|------------|
| PPS capture | MCPWM capture channel (hardware timestamp, driven by the 80 MHz bus clock). Zephyr's `pwm_configure_capture()` returns period and pulse width in cycles, not an edge time, so write a thin driver on the ESP HAL (`hal_espressif`, MCPWM low-level layer). Fallback: GPIO interrupt in RAM that reads a general-purpose timer (jitter of a microsecond or two). | MEDIUM |
| LR2021 TX | General-purpose timer alarm in an interrupt that lives in RAM (not flash) and writes one GPIO register: the `TX_TRIGGER` pin. No SPI in the time-critical path. | MEDIUM |
| ETM | Not available on the ESP32-S3 (`SOC_ETM_SUPPORTED` is set only on newer chips such as the C6). | HIGH |
| Counter API | `counter_esp32_tmr` (timer group) gives alarms only, no capture. | HIGH |

Pitfall specific to the ESP32-S3: flash operations disable the cache, and an interrupt handler in flash cannot run then. All time-critical code and data must sit in internal RAM, and flash writes must be kept away from slot times. The Bluetooth controller and Wi-Fi blobs run interrupts at high priority and can delay the timer interrupt. Measure the jitter on a logic analyser (1000 TX triggers, report the spread) before promising +-5 us on this chip. (MEDIUM)

### GNSS

| Component | Recommendation | Why | Confidence |
|-----------|----------------|-----|------------|
| NMEA parsing and fix data | Zephyr GNSS subsystem (`gnss_nmea0183` helpers, `GNSS_DATA_CALLBACK_DEFINE`, `gnss_data` with UTC and fix quality) | Maintained, small, testable with `gnss_emul` on `native_sim` | HIGH |
| Driver for the Wio L1's L76K | Upstream node uses `gnss-nmea-generic` at 9600 baud: it only parses. It sends no configuration. Write a small own driver (`quectel,l76k` style) that sets fix rate, constellations and PPS behaviour with the module's vendor commands, using the NMEA helpers. Contribute it upstream later if wanted. | The long-race mode (one fix every 10 s) and the 10 Hz question need configuration | MEDIUM (command set of the L76K to be read from its protocol manual) |
| u-blox | Zephyr has `u-blox,m8`, `m10` and `f9p` drivers; M10 and F9P can set rates and systems. | Use if a board carries one. | HIGH |
| Quectel LC26G / LC76G / LC86G | Drivers exist and configure PPS mode and pulse width from devicetree (`pps-mode`, `pps-pulse-width`). | Pattern to copy for our PPS properties | HIGH |
| PPS | Not from the subsystem. Own module `time/pps` (see Timing) with a devicetree node (`pps-gpios`) per board. Optionally implement `get_latest_timepulse` in our GNSS driver for API completeness, but do not rely on its tick type. | No upstream driver implements it | HIGH |
| PPS to UTC | The pulse marks the start of a second; the next NMEA/UBX message names which second it was. Own state machine "pulse N belongs to second S" with a plausibility check (age of the message, jump detection). | Classic pitfall; no library does it | HIGH |

### Bluetooth LE

| Topic | Recommendation | Confidence |
|-------|----------------|------------|
| nRF52840 | Zephyr's own link layer (split controller) plus Zephyr host. 2M PHY, data length extension (251), extended advertising and LE Secure Connections are supported by the controller. Tune with `BT_CTLR_DATA_LENGTH_MAX=251`, `BT_L2CAP_TX_MTU=498`, `BT_BUF_ACL_RX_SIZE=502` as the SMP sample does. | HIGH |
| Throughput | Between two nRF52840 boards the Nordic throughput sample reports about 1.2 to 1.4 Mbit/s with a 400 ms interval. A phone as central, a 15 to 50 ms interval and iOS limits give far less. Plan 100 to 300 kbit/s as the working figure and measure it with the real phone app. Worst case radio traffic (526 packets/s at about 30 bytes) is about 126 kbit/s before overhead. | MEDIUM |
| Bulk record stream | Evaluate L2CAP connection-oriented channels (credit based) against GATT notifications for the record stream; both are supported by the Zephyr host. Decide by a throughput test on iOS and Android. | MEDIUM |
| Pairing | LE Secure Connections with bonding. A device with a screen can show a passkey; a device without one is only protected by "Just Works", which a man in the middle can attack. The role (committee, mark) decides which is acceptable. | MEDIUM |
| ESP32-S3 | Supported through `BT_ESP32` (HCI to Espressif's controller, a binary library `libbtdm_app.a` fetched with `west blobs fetch hal_espressif`; the driver enables 2M PHY and data length update on S3). Not listed in the board's supported-feature list. Treat as a spike; the station role does not need BLE. | MEDIUM |
| Blob licence | Espressif blobs carry an Apache-2.0 licence text in `zephyr/blobs/license.txt`, but are closed binaries. Record this in `THIRD_PARTY.md`; a source-only policy would exclude BLE on the ESP32-S3. | HIGH |

### Updates over the air

| Topic | Recommendation | Confidence |
|-------|----------------|------------|
| Boot loader | MCUboot built by sysbuild (`SB_CONFIG_BOOTLOADER_MCUBOOT=y`). Boards get a `Kconfig.sysbuild` that makes it the default, as the upstream ESP32-S3 DevKitC does. | HIGH |
| Swap mode | `SB_CONFIG_MCUBOOT_MODE_SWAP_USING_OFFSET` (the 4.5 default): no scratch area, one extra sector in the second slot, rollback if not confirmed. Both slots need the same sector size (4 KB on the nRF52840 internal and the QSPI chips). Not DirectXIP (no execute-in-place from the external chip), not overwrite-only (no rollback), not scratch (older; MCUboot says it may be removed). On ESP32 targets Zephyr's default is `SWAP_USING_MOVE`: keep the per-family default there. | HIGH |
| Signing | ECDSA P-256 (`SB_CONFIG_BOOT_SIGNATURE_TYPE_ECDSA_P256`) with our own key file. **The default key is MCUboot's public test key (RSA 2048). Never ship with it.** Production key lives outside the repository; CI signs with a test key and a check fails if the test key is found in a release build. Image encryption is optional and costs boot loader size; do not enable it at first. Matches the P-256 and SHA-256 primitives of specification v0.7, so one crypto set serves both. | HIGH |
| Image in external flash (Wio L1) | Slot 0 in internal flash, slot 1 in a `fixed-partitions` node under the QSPI flash node. MCUboot then needs the QSPI NOR driver in its own build, which grows it; plan 64 KB for MCUboot. Upstream Zephyr has no in-tree example for the nRF52840, and the DevKit's QSPI chip is only described, not used as a slot. MCUboot's `flash_area` layer allows slots on different devices. | MEDIUM: spike needed |
| Confirm and rollback | Application confirms with `boot_write_img_confirmed()` after self-checks (radio answers, GNSS alive, storage mounted), never at the top of `main()`. A new image that does not confirm is swapped back at the next reset. A watchdog bounds a hung test image. | HIGH |
| Over BLE | MCUmgr SMP over BLE: `MCUMGR_TRANSPORT_BT`, `MCUMGR_GRP_IMG`, `MCUMGR_GRP_OS`, `IMG_MANAGER`, `STREAM_FLASH`. Set `MCUMGR_TRANSPORT_BT_PERM_RW_AUTHEN` (it is the default when the security manager is on) so only a bonded phone can write; the sample's "unauthenticated" setting is not acceptable here. | HIGH |
| "Only on command, never while racing" | MCUmgr notification hooks: register a callback for `MGMT_EVT_OP_IMG_MGMT_DFU_STARTED` and return an error (access denied) when `obl-core` says a race is on, the battery is low, or no command was given. The Zephyr docs show this exact pattern. | HIGH |
| Serial recovery | `MCUBOOT_SERIAL` with `BOOT_SERIAL_CDC_ACM` over USB, entered by the `mcuboot_button0` alias (the Wio's user button on P0.08), replaces the UF2 drag-and-drop recovery. | HIGH |
| Bring-up order | Phase 1 builds with the board's own UF2 bootloader and the upstream layout. A later phase switches boards to MCUboot (SWD probe needed once; the SWD pads exist on the Wio). Whether the UF2 bootloader can host MCUboot as a chained "application" at 0x27000 is untested; that is DECISIONS test 2 and is worth one day. | MEDIUM |

Proposed flash layouts (proposals, not decisions):

| Board | Internal flash | External flash |
|-------|----------------|----------------|
| Wio Tracker L1, MCUboot | MCUboot 0x00000 to 0x10000 (64 KB), slot 0 from 0x10000 (size S), settings (ZMS) 32 KB at the top | QSPI 2 MB: slot 1 (S + one 4 KB sector), track log in the rest |
| RAK4631 (upstream layout) | MCUboot 64 KB, slot 0 384 KB, slot 1 384 KB, storage 192 KB | none |
| T-Beam 1W | MCUboot, slot 0, slot 1, ZMS storage, track log partition in the 16 MB chip (large, no pressure) | n/a |

Wio budget: track space on the QSPI chip is about `2048 KB - (S + 4 KB)`. With S = 512 KB: about 1.5 MB. S = 640 KB: about 1.4 MB. S = 768 KB: about 1.27 MB. The DECISIONS file needs about 1.4 MB for 0.2 Hz over 5 days at 16 bytes per fix, so S must stay at or below about 640 KB; measure the real image size first (`rom_report`). (HIGH arithmetic, estimates)

### Storage

| Data | Use | Why | Confidence |
|------|-----|-----|------------|
| Track log (append-only, power loss) | **FCB** (`subsys/fs/fcb`), one FCB per log, on the QSPI flash (or a large internal partition) | Each entry carries its length and a checksum; entries with a bad checksum are skipped after a power cut; whole sectors are erased oldest first. Exactly an append-only ring. Write fixes in batches of 64 to 256 bytes to save write cycles and time. | HIGH |
| Settings, device identity, slot plan | **ZMS** (`subsys/kvss/zms`), on a 2-sector or larger internal partition; optionally behind the `settings` API | ZMS is the current key-value store from Zephyr (NVS stays supported). It is also a store for the secure-storage subsystem. | HIGH |
| PSA persistent keys | Zephyr `secure_storage` (ITS store on ZMS) | See Crypto. | HIGH |
| Not used | LittleFS, FAT | A file system costs RAM and flash and gains nothing for a record ring. Keep LittleFS out of `import` unless a later feature needs files. | HIGH |

Record format on flash: keep it the on-board record format of `obl-core` (WIRE-06); the firmware only stores opaque frames in FCB entries. Put a version byte and a boot counter in each sector's first entry so a format change can be detected.

### Display, button, QR code

| Component | Recommendation | Licence | Confidence |
|-----------|----------------|---------|------------|
| Display API | Zephyr `display` API; SH1106 and SSD1306 OLED through the `ssd1306` driver family (compatible `sinowealth,sh1106`), e-paper through the `ssd16xx` driver (`solomon,ssd1680` and siblings). | Apache-2.0 | HIGH |
| Text and drawing | Character framebuffer (CFB, `subsys/fb`) for text screens. It is small, in tree, and enough for status screens. | Apache-2.0 | HIGH |
| LVGL | **Do not use** at first. It is a large dependency for a handful of screens; the module is not in the allow-list. Revisit only if a graphical map or chart screen becomes a requirement. | MIT | HIGH |
| QR code | **Nayuki QR-Code-generator, C version** (`qrcodegen.c`, about one source file, no heap use with caller buffers, selects the smallest version that fits). Vendor it as `third_party/qrcodegen/`. Draw the modules into the CFB or a raw frame buffer. | MIT | HIGH |
| Alternative QR | ricmoo `QRCode` (MIT) is smaller but less maintained (last push 2023). | MIT | HIGH |
| E-paper refresh | The e-paper variant needs a refresh policy (partial vs full refresh, no refresh while racing at high rate). Zephyr's `ssd16xx` driver does the controller commands; the policy is application code. | n/a | MEDIUM |

The OBL address on the label is a printed barcode or QR; on screen use the QR generator. Version 2 to 4 QR codes are enough for an address and fit a 128 x 64 screen at one pixel per module only up to about version 3 (29 x 29): check readability on the OLED early, and prefer a Code 128 style barcode if the scanner has trouble. (MEDIUM)

### Crypto, keys, randomness (`obl-core` port interfaces)

| Port interface | Implementation | Notes | Confidence |
|----------------|----------------|-------|------------|
| `crypto` | PSA Crypto API (`psa/crypto.h`) on Mbed TLS 4.1.1 and TF-PSA-Crypto 1.1.1 (software). Needed algorithms from specification v0.7: ECDSA P-256, SHA-256, HMAC-SHA-256, AES-128 | Enable only what is used (`MBEDTLS_PSA_*` auto-config from `PSA_WANT_*` symbols) to keep the image small. Time ECDSA P-256 verify on the Cortex-M4 early (software, no hardware help): the answer decides whether tier 3 boats verify certificates on the device or only check MACs. | HIGH for the API, LOW for timing |
| `keystore` | PSA persistent keys, stored by `CONFIG_SECURE_STORAGE` (ITS over ZMS). Optionally the AEAD transform of the subsystem encrypts entries, but Zephyr warns that without a hardware key this gives no real protection. | nRF52840: no secure element. Protection is the debug-port lock (`NRF_APPROTECT_*` settings) plus the fact that the chip must be opened. ESP32-S3: flash encryption and secure boot exist in the silicon; Zephyr's sample for flash encryption targets the plain ESP32, so S3 support is unproven. A private signing key on the boat is a risk to weigh in `obl-core`, not here. | MEDIUM |
| `random` | `entropy_get_entropy()` (nRF52840 RNG peripheral through `entropy_nrf5`, ESP32-S3 hardware RNG) feeds the PSA random generator. | The ESP32-S3 RNG is only strong with radio on or a bootloader-enabled entropy source; check before generating keys on device. | MEDIUM |
| `storage` | ZMS for settings and keys, FCB for records (see Storage). | | HIGH |
| CryptoCell-310 on nRF52840 | **Not used.** Upstream Zephyr has no PSA driver for it (the Nordic crypto accelerators in 4.5 are for newer chips). The vendor SDK supports it, but that SDK is not part of this stack. | | HIGH |
| TF-M | **Not used** (nRF52840 has no TrustZone). | | HIGH |

Mbed TLS and TF-PSA-Crypto are dual licensed (Apache-2.0 or GPL-2.0-or-later). Choose Apache-2.0 explicitly in `THIRD_PARTY.md`.

### Power

| Topic | Recommendation | Confidence |
|-------|----------------|------------|
| System power | `CONFIG_PM=y` for idle; the nRF52840 sleeps between events with the RTC running. Use `pm_device_runtime` for SPI, UART, QSPI, display and the GNSS supply switch. Deep power down of the QSPI chip is described in the Wio devicetree (`has-dpd`, enter 3 ms, exit 8 ms): use it between log flushes. | MEDIUM |
| Battery on Wio and RAK | The Wio devicetree has a `voltage-divider` node on ADC input 7 with a gated enable pin (P0.04). Read it with the ADC API and convert with a per-cell discharge curve in application code. Do not sample while the radio transmits. | HIGH |
| Fuel gauge | Zephyr has a `fuel_gauge` API and an AXP2101 driver set (MFD, charger, fuel gauge). Use it on the T-Beam 1W if that chip is present on the unit. | HIGH |
| Long-race mode | Cannot be settled by research: GNSS duty cycle, HFXO policy and BLE connection interval trade against each other. It is a measurement phase (DECISIONS tests 1, 4, 5). | LOW |

### Tests and CI

| Topic | Recommendation | Confidence |
|-------|----------------|------------|
| Unit and logic tests | `ztest` run by `twister` on `native_sim/native/64`. `obl-core` itself is tested in its own repository; here only glue, drivers' logic, record log, update guard and role logic. | HIGH |
| Simulated devices | `native_sim` offers SPI emulation (`zephyr,spi-emul-controller`), GPIO emulation (`zephyr,gpio-emul`), a fake LoRa device, a `gnss_emul` driver and offloaded host sockets (NSOS). Build an own `obl,sim-radio` driver that exchanges frames between several `native_sim` processes over a host UDP socket, with the simulated air time stamped by the sender. | MEDIUM |
| Emulating the real radio chip | Write an SX126x SPI emulator only if a bug class needs it (command ordering, BUSY handling). For most tests the sim-radio is cheaper. | MEDIUM |
| Hardware timing tests | `twister --device-testing --hardware-map` on a bench with a logic analyser or a second board as reference. Jitter tests are the gate for the "+-5 us" requirement: report mean, spread and worst case over at least 1000 triggers. | HIGH for the tool, MEDIUM for the setup |
| Size gate | `west build -t rom_report ram_report` per board, and `twister --footprint-report`, `--compare-report` and `--footprint-threshold` against the last release to fail a build that grows too much. The "do all roles fit the smallest board" requirement is checked in CI, not by hand. | HIGH |
| Layout check | A script (or CMake check) that fails if `src/shared/` includes a board header or if a role folder includes another role's folder. Not a Zephyr feature; plain script in CI. | HIGH |
| CI image | `ghcr.io/zephyrproject-rtos/ci:v0.30.0` (2026-11-09; its Dockerfile pins SDK 1.0.1 at the time of reading; confirm the SDK inside the tag you use). Alternative: the `zephyrproject-rtos/action-zephyr-setup@v1` action. Prefer the image: the toolchain is the same on every run. | MEDIUM |
| CI jobs | (1) layout check and licence check; (2) twister on `native_sim`; (3) one build job per board with sysbuild; (4) size report as an artifact and a comment; (5) a `west update` job on a clean checkout to catch manifest drift. | HIGH |
| Windows | Run toolchains natively, run `native_sim` in WSL2. Do not make CI depend on Windows. | MEDIUM |

### USB (station role)

| Topic | Recommendation | Confidence |
|-------|----------------|------------|
| Stack | New `usbd` stack only (`CONFIG_USB_DEVICE_STACK_NEXT` family), CDC ACM class, `zephyr,cdc-acm-uart` in devicetree. The Wio board file already includes the CDC ACM node. nRF52840 uses its `nordic,nrf-usbd` controller driver. The ESP32-S3 uses the DesignWare driver (`udc_dwc2` with an ESP32 OTG wrapper) and the DevKitC devicetree maps `usb_otg` as UDC. | HIGH for nRF, MEDIUM for ESP32-S3 |
| Framing | CDC ACM is a byte stream. Use COBS or a length prefix plus CRC-32 around each CBOR record, and the same framing in `obl-shore/link-c`. Decide the framing together with `obl-shore`. | MEDIUM |
| Bandwidth | Full speed USB carries about 1 MB/s of CDC data in practice; the worst-case record rate (about 526 packets/s of about 40 bytes) is about 21 KB/s. No pressure. | HIGH |
| Not used | The legacy `usb_device` stack (deprecated). | HIGH |

### CBOR

zcbor 0.9.1 comes with Zephyr (`CONFIG_ZCBOR`). Licence Apache-2.0. It reads CDDL and generates C encoders and decoders, which fits the `obl-shore` contract (`contract/shore-link/` is CDDL with CBOR examples). Use the generated code for decoding (it checks every rule) and the library or generated code for encoding. Add a CI test that encodes and decodes the contract's example vectors with the generated code; that proves the firmware and `obl-shore` agree. Keep to the integer-only subset the contract already uses. Alternatives (TinyCBOR, QCBOR) have no CDDL generator and are not in Zephyr's `west.yml`. (HIGH for the tool and licence, MEDIUM that every CDDL construct in the contract is accepted: check on the first schema)

## Workspace layout (T2, application is the manifest repository)

```
obl-workspace/
  obl-firmware/        this repository; holds west.yml, never changed by west
  zephyr/              Zephyr v4.5.1
  modules/...          hal_nordic, hal_espressif, hal_xtensa, mcuboot, mbedtls, tf-psa-crypto, zcbor, ...
  obl-core/            pinned release tag; has zephyr/module.yml
```

`obl-firmware/west.yml` (starting point; adjust the allow-list until all four targets build):

```yaml
manifest:
  projects:
    - name: zephyr
      url: https://github.com/zephyrproject-rtos/zephyr
      revision: v4.5.1
      import:
        name-allowlist:
          - cmsis
          - cmsis_6
          - hal_nordic
          - hal_espressif
          - hal_xtensa
          - mcuboot
          - mbedtls
          - tf-psa-crypto
          - tf-psa-crypto-drivers
          - zcbor
          - picolibc
    - name: obl-core
      url: <git url of obl-core>
      revision: <release tag>
      path: modules/lib/obl-core
  self:
    path: obl-firmware
```

- `name-allowlist` keeps the clone small (Zephyr's own manifest has dozens of HAL modules) and keeps `lora-basics-modem` and `loramac-node` out. The cost: every Zephyr upgrade needs a check of the list. CI builds all four targets, so a missing module shows at once. (MEDIUM: the list is untested)
- First definition wins in west: a project named in our manifest overrides the same name from the import. Use that, rarely, for a hot-fix pin.
- Fetch blobs once: `west blobs fetch hal_espressif` (needed for ESP32-S3 BLE).
- `obl-core` is found as a Zephyr module by its `zephyr/module.yml` (`CONFIG_OBL`, one switch per layer). Its page says this path is not yet verified: the first Zephyr build in this project is its first test; budget a fix in `obl-core` for it. (HIGH)
- Use sysbuild for every build: `west build --sysbuild -b <board> obl-firmware`. A board with `Kconfig.sysbuild` gets MCUboot by default.

## Alternatives considered

| Category | Recommended | Alternative | Why not |
|----------|-------------|-------------|---------|
| Zephyr version | 4.5.1 now, then 4.6 LTS | 4.4.3 | No Wio Tracker L1 board, no GFSK LoRa API. 4.4 ends 2027-04-12. |
| Zephyr version | 4.5.1 now | 3.7 LTS (to 2029) | No Wio board, old APIs, old USB stack default, MCUboot and PSA changes missing. |
| Zephyr version | 4.5.1 now | Wait for 4.6 LTS | Work cannot wait four months. Cost of moving is one phase. |
| Radio API | Own API and drivers | Zephyr `lora` API | No timed TX, no receive timestamp, blocking send model, no LR2021. GFSK now exists but is not enough. |
| Radio base | Semtech command layers (Clear BSD) + own state machine | Hand-written from datasheets | LR2021 patch RAM and work-arounds cannot be re-derived. SX126x is easy to write, but one pattern for both chips costs less. |
| Radio base | Vendored driver folders | Semtech `usp_zephyr` module | Second scheduler, validated on 4.4.2, large, extra licences inside. |
| Radio base | Own layer | Zephyr native SX126x driver as base | Experimental, shaped for `lora_send`; still the best reference for GFSK register setup. Apache-2.0, so copying with notice is allowed. |
| Track log | FCB | ZMS | ZMS is a key-value store that garbage-collects by copying; wrong shape for an append-only ring. |
| Track log | FCB | LittleFS | RAM and flash cost, no gain. |
| Settings | ZMS | NVS | NVS still works; ZMS is the newer store and the secure-storage backend. Either is fine. |
| Display text | CFB | LVGL | Footprint and extra module. |
| QR | Nayuki C | ricmoo QRCode | Less maintained. |
| Boot loader | MCUboot, swap-using-offset | Direct-XIP | Needs execute-in-place from both slots; external QSPI is not. |
| Boot loader | MCUboot | Keep the UF2 bootloader | No signatures, no rollback; requirement says both. |
| Crypto | PSA on Mbed TLS | Hardware CryptoCell | Not supported upstream on nRF52840. |
| CBOR | zcbor | TinyCBOR, QCBOR | No CDDL code generation, not in Zephyr's manifest. |
| USB | `usbd` (new stack) | Legacy `usb_device` | Deprecated in 4.5. |
| ESP32-S3 timing | MCPWM capture + RAM timer interrupt | GPIO interrupt only | More jitter; fine as fallback. |

## What NOT to use

- **Zephyr's LoRa subsystem in the product** (`CONFIG_LORA`): two drivers would claim the same devicetree node. Leave it off.
- **LoRa Basics Modem / `usp_zephyr` scheduler:** it arbitrates the radio by itself and fights with a protocol that owns every slot.
- **The legacy USB device stack, `west sign` with imgtool, and `CONFIG_BT_CUSTOM`:** removed or deprecated in 4.5.
- **MCUboot's default RSA test key:** a public key anyone can sign with.
- **Anything that writes internal flash during a slot** (settings writes, DFU chunks): CPU stalls break the timing. Use QSPI for logs and defer settings writes to idle time.
- **`k_timer` or RTC counter for HB timing:** 30.5 us ticks and interrupt latency.
- **The Wio's `CONFIG_BUILD_OUTPUT_UF2` upstream layout as the final layout.** Fine for bring-up only.
- **Python 3.14 for the Zephyr tools:** the docs name 3.12.

## Installation (development PC, Windows, and CI, Linux)

```bash
# once per machine (Windows: use the winget steps of the Zephyr getting-started page)
python3.12 -m venv .venv && . .venv/bin/activate     # Windows: py -3.12 -m venv .venv
pip install west

mkdir obl-workspace && cd obl-workspace
git clone <obl-firmware git url> obl-firmware
west init -l obl-firmware
west update
pip install -r zephyr/scripts/requirements.txt
west sdk install --version 1.0.1 -t arm-zephyr-eabi -t xtensa-espressif_esp32s3_zephyr-elf   # Linux/Windows
west blobs fetch hal_espressif

# build and test
west build --sysbuild -b wio_tracker_l1/nrf52840 obl-firmware
west twister -p native_sim/native/64 -T obl-firmware/tests --inline-logs
```

The exact SDK toolchain names should be checked with `west sdk install --help` on the first run. (MEDIUM)

## Licence register

| Component | Licence | Notes |
|-----------|---------|-------|
| Zephyr kernel, drivers, subsystems | Apache-2.0 | Zephyr's `LICENSING.rst` lists a few GPL files (CI scripts, one OpenOCD config) that are never linked into firmware; do not copy them. |
| `hal_nordic` / nrfx | BSD-3-Clause | |
| `hal_espressif` | Apache-2.0, plus closed binary libraries (BLE, Wi-Fi) with an Apache-2.0 text | Fetched by `west blobs fetch`. |
| MCUboot, imgtool | Apache-2.0 | |
| Mbed TLS, TF-PSA-Crypto | Apache-2.0 OR GPL-2.0-or-later | Choose Apache-2.0. |
| zcbor | Apache-2.0 | |
| Semtech `sx126x_driver`, `lr20xx_driver`, `usp_zephyr` | Clear BSD (`BSD-3-Clause-Clear`) | No patent grant. Keep notices. |
| Nayuki QR-Code-generator | MIT | |
| LVGL (not used) | MIT | |
| LittleFS (not used) | BSD-3-Clause | |
| C library (picolibc, Zephyr default) | BSD-style, not copyleft | Confirm in Zephyr's licensing page when the SBOM step is built. (MEDIUM) |
| `obl-core` | Apache-2.0 (project licence) | |

CI step: run a licence scan (`west spdx` or a REUSE check; Zephyr 4.5 ships SPDX 3 SBOM generation) and fail on a copyleft licence in the linked set.

## Open spikes (each needs hardware or a first build)

1. nRF52840 chain: PPS capture and LR2021 trigger at 16 MHz, 1000-sample jitter, with BLE active and with a QSPI write in progress.
2. SX126x timed TX: SPIM-start chain versus interrupt fallback (and whether SPIM3 has hardware chip select).
3. ESP32-S3: MCPWM capture driver on the HAL; timer-interrupt jitter with BLE active and flash writes nearby.
4. MCUboot on the Wio with the second slot in the QSPI chip: boot size, swap time, power-cut test; and the UF2-bootloader chain option.
5. ECDSA P-256 verify time on Cortex-M4 and on the S3; flash and RAM of the PSA build.
6. Out-of-tree T-Beam 1W LR2021 board: pins, PA enable, RF switch, AXP2101 rails, USB.
7. BLE throughput with real phones on both platforms; L2CAP channel against GATT.
8. L76K configuration commands (rate, constellations, PPS) and the SSD1680 pins of the e-ink variant (from the schematic).
9. `obl-core` Zephyr module: first real build (noted as unverified in `obl-core/docs/porting.md`).

## Sources

- Zephyr release list and supported-release table: https://github.com/zephyrproject-rtos/zephyr/releases and https://docs.zephyrproject.org/latest/releases/index.html (4.5.0 on 2026-10-28, 4.5.1 on 2026-12-17, LTS4 planned April 2027)
- Zephyr release wiki (4.6 LTS plan): https://github.com/zephyrproject-rtos/zephyr/wiki/Release-Management
- Zephyr v4.5.0 sources read: `boards/seeed/wio_tracker_l1/`, `boards/rakwireless/rak4631/`, `boards/espressif/esp32s3_devkitc/`, `include/zephyr/drivers/lora.h`, `drivers/lora/native/sx126x/`, `include/zephyr/drivers/gnss.h`, `drivers/gnss/`, `modules/Kconfig.mcuboot`, `share/sysbuild/images/bootloader/Kconfig`, `subsys/mgmt/mcumgr/transport/Kconfig.bluetooth`, `subsys/fs/fcb/`, `subsys/kvss/`, `subsys/secure_storage/`, `subsys/usb/device/Kconfig`, `west.yml`, `SDK_VERSION` (https://github.com/zephyrproject-rtos/zephyr/tree/v4.5.0)
- West workspaces (T2) and manifest imports: https://docs.zephyrproject.org/west/latest/workspaces.html and https://docs.zephyrproject.org/west/latest/manifest.html
- Board porting, board extensions, hardware model v2: https://docs.zephyrproject.org/latest/hardware/porting/board_porting.html
- Zephyr getting started (Python 3.12, CMake 3.28): https://docs.zephyrproject.org/latest/develop/getting_started/index.html
- `native_sim`: https://docs.zephyrproject.org/latest/boards/native/native_sim/doc/index.html
- MCUboot design and Zephyr notes: https://docs.mcuboot.com/design.html and https://docs.mcuboot.com/readme-zephyr.html
- MCUmgr callbacks (refuse a DFU): `doc/services/device_mgmt/mcumgr_callbacks.rst` at v4.5.0
- Zephyr CI image releases (v0.30.0): https://github.com/zephyrproject-rtos/docker-image/releases ; SDK releases (1.0.1): https://github.com/zephyrproject-rtos/sdk-ng/releases
- Semtech repositories: https://github.com/Lora-net/usp_zephyr (v1.3.0, Clear BSD), https://github.com/Lora-net/usp (LR20xx driver v2.1.0), https://github.com/Lora-net/sx126x_driver (v2.5.0)
- LR2021 / LR2022 / LR2012 datasheet rev 2.2: sections 5.5 (DIO Rx/Tx triggers), 7.3.6 and 7.3.7 (timestamps), start-up timing table (STDBY_RC to TX 106 us, STDBY_XOSC to TX 76 us typical)
- nrfx 4.6.0 and `nrfx_gppi.h` in `hal_nordic` (revision pinned by Zephyr 4.5.0): https://github.com/zephyrproject-rtos/hal_nordic
- ESP-IDF chip capability headers for the ESP32-S3 (no ETM): https://github.com/espressif/esp-idf/tree/master/components/soc/esp32s3/include/soc
- Nordic throughput sample figures (1.2 to 1.4 Mbit/s): https://developer.nordicsemi.com/nRF_Connect_SDK/doc-legacy/2.1.1/nrf/samples/bluetooth/throughput/README.html (MEDIUM, older SDK, same controller design)
- zcbor: https://github.com/NordicSemiconductor/zcbor (Apache-2.0, 0.9.3 released 2026-12-02)
- Nayuki QR-Code-generator: https://github.com/nayuki/QR-Code-generator (MIT)
- LilyGo T-Beam 1W page: https://wiki.lilygo.cc/get_started/en/LoRa_GPS/T-Beam-1W/T-Beam-1W.html (MEDIUM; LR2021 variant not described there)
