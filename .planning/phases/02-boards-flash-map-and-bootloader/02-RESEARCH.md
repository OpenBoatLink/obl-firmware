# Phase 2: Boards, flash map and own bootloader - Research

**Researched:** 25 December 2026
**Confidence:** HIGH for pins of the T-Beam and Wio L1 and for upstream file facts; MEDIUM for flash maps and MCUboot settings (nothing built yet); LOW for the Wio L2 Pro beyond the maker's block diagram.

Sources used below (tags):
`[TB-SCH]` maker schematic T-Beam_1W_V1.1; `[TB-DOC]` maker page `docs/en/t_beam_1w_lr2021` and `examples/*/utilities.h` in `LilyGo-LoRa-Series`; `[BENCH]` bench test program; `[W1-SCH]` maker schematic Wio Tracker L1 rev v1.3; `[L2-BD]` maker block diagram of the Wio Tracker L2 (files.seeedstudio.com/wiki/SenseCAP/Wio_Tracker_L2/SchematicDiagram9.7(1).png); `[L2-WIKI]` maker wiki, L2 introduction page; `[Z]` Zephyr tag v4.5.1 on GitHub; `[MB]` MCUboot at the commit `west.yml` of v4.5.1 pins (d7a6b3d9); `[LR-DS]` LR20xx data sheet V2.2; `[ASSUMED]` not checked.

## User Constraints (no CONTEXT.md; from DECISIONS.md and the task)

- Zephyr v4.5.1, MCUboot through sysbuild, ECDSA P-256.
- Wio Tracker L1: slot 1 in the external 2 MB QSPI flash, image at most 640 KiB, swap using offset.
- Boards: Wio Tracker L1 (OLED, e-ink), T-Beam 1W LR2021 / "1W2", Wio Tracker L2 Pro, RAK4631 (CI only).
- No eFuse is burnt in any plan.
- Bench: SWD probe, logic analyser, a Wio with the time pulse wire.

## Phase requirements

BRD-01/02 (Wio OLED, e-ink) -> section 3. BRD-03 (RAK4631: upstream board, its own MCUboot partitions) [Z via STACK.md]. BRD-04 (T-Beam) -> 1. BRD-05 (abilities) -> pin tables in 1-3. BRD-06 (flash map) -> 4. UPD-01/02/05 -> 4, 5, 7. UPD-08 (button recovery) -> 4, 5. UPD-09 (replace factory bootloader) -> 6. The L2 Pro (section 2) needs a requirement ID of its own.

## Findings that change existing documents

| Old statement | Correct | Source |
|---|---|---|
| T-Beam 1W has an AXP2101 power chip (STACK.md; ROADMAP and BRD-04 "power chip") | **No PMU.** Two discrete buck converters, ADC battery divider, no charger, no fuel gauge | [TB-SCH] p.3 |
| T-Beam PA/LNA enable lines are MCU pins (STACK.md) | LR2021 model: the radio's own DIOs switch PA/antenna; the MCU has only the radio supply enable | [TB-SCH] p.4, [TB-DOC] |
| No upstream example for MCUboot slot 1 on nRF52840 QSPI (STACK.md, ROADMAP) | MCUboot ships `nrf52840dk_nrf52840_qspi_nor.overlay` + `.conf` | [MB] `boot/zephyr/boards/` |
| Zephyr default on ESP32 is swap using move (STACK.md) | True in 4.4; v4.5.1 removed the Espressif override, default is swap using offset for all | [Z] `share/sysbuild/images/bootloader/Kconfig` |
| `fixed-partitions` under `flash0` | v4.5.1 uses `compatible = "zephyr,mapped-partition"` per partition of internal flash | [Z] board and partition files |

## 1. T-Beam 1W / "1W2"

- "T-Beam 1W2" is the maker's shop name for the 1W with LR2021 instead of SX1262: same ESP32-S3, 16 MB flash, 8 MB octal PSRAM, OLED, battery holder, fan. MEDIUM [lilygo.cc/products/t-beam-1w2; linuxgizmos.com/lilygo-updates-t-beam-1w-with-fourth-generation-semtech-lora-radio/]. The maker repository calls it `T-Beam-1W-LR2021` and links the same V1.1 schematic [TB-DOC].
- **Recommendation: one Zephyr board `t_beam_1w`, LR2021 only, no variants.** Add a variant only if an SX1262 1W is ever supported.
- Telling them apart: I2C scan does not help (same OLED, no PMU). Use the radio module's print (`XY16E3A...` = LR2021; `XY16P35...` = SX1262; `XY16E_...` = LR1121; `_4_` 433 MHz, `_8_` 868 MHz) [TB-SCH p.4], or an SPI version read of the radio (the bench program running on a board is already proof of LR2021).

| Function | GPIO | Notes (source [TB-SCH]+[TB-DOC]+[BENCH] unless said) |
|---|---|---|
| SPI SCK / MISO / MOSI | 13 / 12 / 11 | shared by radio and SD |
| Radio CS / RESET / BUSY | 15 / 3 / 38 | |
| Radio DIO10 | 1 | IRQ in the bench program |
| Radio DIO11 | 21 | maker net name `CTL`; **use as TX trigger** (`DIO_FUNCTION_TX_TRIGGER`, any of DIO5-DIO11, rising edge = SetTx) [LR-DS 5.5, 6.8.1] |
| Radio DIO9 | - | resistor R44 to the DIO10 line not fitted |
| Radio supply enable | 40 | high = on; enables the 5 V buck of radio and fan |
| RF switch / PA | radio DIO5-8 | [TB-DOC] table: sub-GHz TX = DIO8 high, 2.4 GHz RX = DIO6, 2.4 GHz TX = DIO7, RX sub-GHz and standby all low |
| Fan | 41 | high = on |
| NTC ADC | 14 | 10k NTC to 3V3, 10k to GND |
| Battery ADC | 4 | 300k/150k divider (x3); 7.4 V pack; program adds 0.25 V diode offset |
| GNSS UART | ESP RX 5, ESP TX 6 | L76K, 9600 baud |
| GNSS PPS | 7 | **through series diode D1**; same net drives a PPS LED via 1k |
| GNSS WAKE_UP | 16 | module supply is 3V3, not switchable; coin cell on V_BCKP |
| I2C SDA / SCL | 8 / 9 | OLED SH1106 at 0x3C; QWIIC socket |
| Buttons | 0 (BOOT), 17 (user) | plus RST; use 17 for recovery |
| LED | 18 | high = on |
| SD CS | 10 | |
| USB | 19 / 20 | native USB; current `usb_serial` console is right |
| External UART | TX 43, RX 44 | usable console for power-cut tests |

- **Power safety:** maker: never above 8 dBm chip setting at 2.4 GHz (PA damage), sub-GHz maximum 22 dBm, board output about 30 dBm, antenna before transmit [TB-DOC]. The `rffe` node must carry these caps from the first radio build.
- Two IPEX connectors (sub-GHz, 2.4 GHz); which is which: verify on the board before transmitting.
- PPS level after D1 is about 2.7 V against an ESP32-S3 input-high of 2.48 V [ASSUMED values]: measure on the scope.

## 2. Wio Tracker L2 Pro

Not in Zephyr v4.5.1 or `main` (`boards/seeed/` listing) [Z]: needs own board `boards/seeed/wio_tracker_l2/`.

| Item | Value | Confidence / source |
|---|---|---|
| SoC | Wio-S3 module: ESP32-S3R8 (8 MB octal PSRAM, so GPIO33-37 unusable), 16 MB flash | HIGH [L2-BD], [L2-WIKI] |
| Radio | SX1262, 863-928 MHz, max 22 dBm; NSS 21, SCK 4, MISO 5, MOSI 6, RST 7, BUSY 8, DIO1 9 | HIGH [L2-BD] |
| RF switch via DIO2, TCXO via DIO3 (voltage unknown) | | **to verify on the board** (module data sheet) |
| PA/FEM | diagram shows a match filter only, no external PA | MEDIUM [L2-BD] |
| Display | IPS 240x320, QSPI: CLK 42, D0-D3 41,40,39,38, CS 46; enable = expander P05, reset = P06; e-ink option shares the pins | HIGH [L2-BD] |
| Display controller | NV3031B | **to verify** (panel flex print; no Zephyr driver known [ASSUMED]) |
| Touch | I2C bus 0; GT911 at 0x5D | bus HIGH [L2-BD]; chip/address **to verify** by scan |
| Board I2C | SDA 47, SCL 48: IO expander, ADC, backlight, codec, touch | HIGH [L2-WIKI], [L2-BD] |
| Expander | type and address unknown (16 lines P00-P17 style) | 0x21, TCA9535-like: **to verify** by scan and chip print |
| GNSS | L76K; ESP RX 18, ESP TX 17; enable = P15, reset = P11 | HIGH [L2-BD] |
| GNSS PPS | **not shown in diagram or wiki; treat as not connected** | see below |
| Buttons | BOOT/user = GPIO0; wake-up = expander P00; RST; power switch | HIGH [L2-BD] |
| Buzzer | none shown (I2S codec + speaker: MCLK 10, BCLK 11, LRCK 12, DIN 16, DOUT 15) | HIGH [L2-BD] |
| LEDs | GPIO43 (also UART0 TX), expander P12 | HIGH [L2-BD] |
| Battery | 3000 mAh Li-ion; level through I2C ADC (ADS1115 at 0x48 **to verify**); charger chip unnamed; USB-C and solar input | [L2-WIKI]; ADC **to verify** |
| USB | native, GPIO 19/20, behind a data switch tied to the power switch | HIGH [L2-BD] |
| SD | CLK 2, CMD 3, D0 1; detect = P02 | HIGH [L2-BD] |
| Grove | GPIO13, GPIO14; enable = P07 | HIGH [L2-BD] |

**Finding the unknowns** (the maker publishes a block diagram and component pictures, no full schematic found):
1. I2C scan on 47/48; read chip prints.
2. PPS: scope on L76K module pad 4 (1PPS) with a fix; then continuity from that pad to vias/test pads and, with a test program, toggle-watch all free GPIOs and expander inputs. A PPS on an expander line is useless for timing.
3. No PPS at the MCU: wire module pad 4 to GPIO14 or 13 (Grove connector pin). Check for level shifting or series parts on those lines first. Do not use 43 (boot log output).
4. Until the board arrives: plan this board as a later plan with a checkpoint; build-only in CI with verified pins.

## 3. Wio Tracker L1

Upstream files [Z] `boards/seeed/wio_tracker_l1/`: `board.yml`, `wio_tracker_l1.dts`, `wio_tracker_l1-pinctrl.dtsi`, `wio_tracker_l1_defconfig`, `wio_tracker_l1.yaml`, `Kconfig.wio_tracker_l1`, `Kconfig.defconfig` (CDC ACM console), `board.cmake`, `pre_dt_board.cmake`. Target `wio_tracker_l1/nrf52840`.

- DTS includes `nordic/nrf52840_partition_uf2_sdv7.dtsi` (SoftDevice 0-0x27000, app 0x27000/0xC5000, storage 0xEC000/0x8000, UF2 0xF4000/0xC000; node labels `reserved_partition_0`, `code_partition`, `storage_partition`, `boot_partition`). QSPI node `p25q16h` (`nordic,qspi-nor`, `size = <16777216>` bits), no partitions [Z].
- Upstream has `led0`, `button0` (P0.08), aliases `sw0`, `lora0`, `gnss`; **no** `mcuboot-button0`/`mcuboot-led0` aliases, no `slot0/slot1_partition` [Z].
- **Board extension works for the partitions** (MEDIUM, first build check): `board.yml` with `board: extend: wio_tracker_l1`, variants `obl` and `obl_eink` (`qualifier: nrf52840`) [Zephyr porting guide]. Each variant needs its own `..._nrf52840_obl.dts` and `_defconfig` (no `CONFIG_BUILD_OUTPUT_UF2`). The DTS starts with `#include <../boards/seeed/wio_tracker_l1/wio_tracker_l1.dts>` (same include style upstream uses for `../boards/common/...`; no second `/dts-v1/;`), then `/delete-node/` of the four partition labels and new ones, `zephyr,code-partition = &slot0_partition`. The base `board.cmake` stays, so UF2 remains the default runner: pass `--runner` or set the default. Fallback if it fails: full copy under an own board name.

**E-ink variant** [W1-SCH p.1,5,6]: SSD1680 250x122 (GDEY0213B74): SCK P0.13, MOSI P0.15, CS P0.19, DC P0.16, RST P0.14, BUSY P0.17. Use `spi2` with `zephyr,mipi-dbi-spi` + `solomon,ssd1680` [ASSUMED binding shape]; delete the `oled` node and `zephyr,display`. Schematic rev v1.1 changed e-ink reset to active low: check polarity on the unit. OLED variant: SH1106 at 0x3D [Z].

**Time pulse wire** [W1-SCH p.4,6]:
- L76KB pin 4 (1PPS) goes **only to test point TP14**. Solder the wire there.
- MCU end: **P0.02** (alternative P0.29), both free, brought to the unfitted 2x4 header J6 through 0 ohm links, ESD parts fitted. Not P0.09/P0.10 (NFC pins). Same 3.3 V rail, no divider needed. Describe as `pps-gpios = <&gpio0 2 GPIO_ACTIVE_HIGH>`.
- Other GNSS lines: MCU P0.27 to module RXD, P0.26 from module TXD, WAKE_UP P1.09, RESET P1.06 **inverted by a MOSFET** (MCU high = reset).
- SWD: unfitted 1x5 header J17, order in the drawing: 3V3, RESET, SWDIO, SWCLK, GND (ring out with a meter before wiring).

## 4. MCUboot with slot 1 on QSPI (nRF52840)

Files (MEDIUM; per-image sysbuild rules [ASSUMED from Zephyr sysbuild docs]):

```
app/sysbuild.conf                     SB_CONFIG_BOOTLOADER_MCUBOOT=y
                                      SB_CONFIG_MCUBOOT_MODE_SWAP_USING_OFFSET=y
                                      SB_CONFIG_BOOT_SIGNATURE_TYPE_ECDSA_P256=y
app/sysbuild/mcuboot/prj.conf         replaces MCUboot's own prj.conf: start from a copy
app/sysbuild/mcuboot/boards/<target>.conf / .overlay
```
A `sysbuild/mcuboot/` directory replaces MCUboot's configuration; a single `sysbuild/mcuboot.conf` only adds a fragment but cannot be per board. The overlay must set `chosen { zephyr,code-partition = &boot_partition; }` (MCUboot's `app.overlay` does this [MB]); check the generated `mcuboot/zephyr/zephyr.dts`.

Wio MCUboot `.conf`:
```
CONFIG_NORDIC_QSPI_NOR=y                              # [MB] example
CONFIG_NORDIC_QSPI_NOR_FLASH_LAYOUT_PAGE_SIZE=4096    # [MB]; default 65536 breaks the swap
CONFIG_NORDIC_QSPI_NOR_STACK_WRITE_BUFFER_SIZE=16     # [MB]
CONFIG_MULTITHREADING=y                               # USB stack [ASSUMED]
CONFIG_MCUBOOT_SERIAL=y
CONFIG_BOOT_SERIAL_CDC_ACM=y                          # selects USB_DEVICE_STACK_NEXT [MB]
CONFIG_BOOT_SERIAL_ENTRANCE_GPIO=y
CONFIG_BOOT_SERIAL_NO_APPLICATION=y                   # stay in recovery if no valid image
CONFIG_UART_CONSOLE=n
CONFIG_CONSOLE=n
```
Overlay aliases: `mcuboot-button0 = &button0; mcuboot-led0 = &led0;` (build error without the button alias [MB] `io.c`).

- Keep `BOOT_VALIDATE_SLOT0` on (default) so an unsigned image written by probe is refused [ASSUMED]. `BOOT_MAX_IMG_SECTORS_AUTO` is default y [MB]; the MCUboot QSPI example sets 256, which also covers 162 sectors.
- **Swap using offset** [MB design.md]: all sectors 4 KB in both slots; slot 1 = slot 0 + one sector; an update image starts at the **second** sector of slot 1 (MCUmgr/`img_mgmt` handles it when built through sysbuild); trailer takes the end of slot 0, so maximum image is slot minus at least one sector.
- Bootloader size: **unmeasured**. MCUboot's `nrf52840dk..._usb_cdc_acm.overlay` reserves 64 KiB without QSPI [MB]. The internal flash has room to spare and the map is fixed for good: **reserve 128 KiB**.
- Recovery: hold the user button (P0.08) at power-up; upload over USB CDC with an SMP client (`mcumgr`) [ASSUMED tool]. Recovery writes slot 0 directly.
- Swap time estimate 20-40 s for 640 KiB (internal erase up to 85 ms per page, QSPI erase unknown) [ASSUMED]: measure; blink an LED; watchdog feed is default on Nordic [MB].

### Proposed map, Wio Tracker L1 (proposal, MEDIUM)

Internal 1 MB (`flash0`):

| Partition | Offset | Size |
|---|---|---|
| `boot_partition` (MCUboot) | 0x000000 | 0x020000 (128 KiB) |
| `slot0_partition` | 0x020000 | 0x0A1000 (644 KiB) |
| reserved, unused | 0x0C1000 | 0x02F000 (188 KiB) |
| `storage_partition` (ZMS settings) | 0x0F0000 | 0x008000 (32 KiB) |
| `factory_partition` (address, certificate, keys) | 0x0F8000 | 0x002000 (8 KiB) |
| reserved | 0x0FA000 | 0x006000 (24 KiB) |

External 2 MB (`p25q16h`):

| Partition | Offset | Size |
|---|---|---|
| `slot1_partition` | 0x000000 | 0x0A2000 (648 KiB) |
| `record_state_partition` (small atomic) | 0x0A2000 | 0x004000 (16 KiB) |
| `record_partition` (4 KB units) | 0x0A6000 | 0x15A000 (1384 KiB, 346 units) |

- Image budget: keep `budgets.toml` at 640 KiB (slot 644 KiB less the trailer sector).
- At about 35 B/fix the record holds about 40 000 fixes: 11 h at 1 Hz, 2.2 h at 5 Hz. Five days without a break needs one fix per 11 s or an encoding saving (see DECISIONS "Record memory").

### Proposed map, 16 MB ESP32-S3 (T-Beam, L2 Pro)

| Partition | Offset | Size |
|---|---|---|
| `boot_partition` | 0x000000 | 0x020000 (128 KiB) |
| `slot0_partition` | 0x020000 | 0x300000 (3 MiB) |
| `slot1_partition` | 0x320000 | 0x301000 (3 MiB + 4 KiB) |
| reserved | 0x621000 | 0x00F000 |
| `factory_partition` | 0x630000 | 0x010000 |
| `storage_partition` (ZMS) | 0x640000 | 0x010000 |
| `record_state_partition` | 0x650000 | 0x010000 |
| `record_partition` | 0x660000 | 0x9A0000 (9856 KiB) |

Slot offsets must be 64 KiB aligned (ESP32-S3 flash MMU page) [ASSUMED]. Do not include the stock `partitions_0x0_amp_16M.dtsi` any more. PSRAM is not flash and needs no entry.

## 5. MCUboot on ESP32-S3 (v4.5.1)

- MCUboot is the Zephyr port built by sysbuild; bootloader at 0x0. `ESP_SIMPLE_BOOT` is only for builds without MCUboot [Z] `soc/espressif/common/Kconfig`.
- Add `boards/.../Kconfig.sysbuild` with `choice BOOTLOADER default BOOTLOADER_MCUBOOT` (as `esp32s3_devkitc`) [Z].
- v4.5.1 `socs/esp32s3_procpu.conf` only silences console and log and sets the heap [MB]. The 4.4 overrides (overwrite only, signature none, no slot-0 check) are gone, so **do not test ESP32 behaviour on a 4.4 tree**.
- Modes: the generic MCUboot modes; choose swap using offset, same as nRF, one update path. Trial boot and revert: standard MCUboot; app calls `boot_write_img_confirmed()` after the self-test (`CONFIG_IMG_MANAGER`). Not yet proven on S3: spike.
- Serial recovery: `CONFIG_MCUBOOT_SERIAL=y`, `CONFIG_BOOT_SERIAL_UART=y`, chosen `zephyr,uart-mcumgr = &usb_serial` (USB-Serial-JTAG, no USB stack in the bootloader) [MEDIUM, spike]. The `ESP_MCUBOOT_SERIAL_USB_SERIAL_JTAG` options in MCUboot's Espressif readme belong to the ESP-IDF port, not to this one.
- Button: T-Beam `mcuboot-button0` = GPIO17. L2 Pro has only GPIO0 on a direct pin, and GPIO0 held at reset enters ROM download mode: use `CONFIG_BOOT_SERIAL_DETECT_DELAY` (press after reset). UPD-08 wording "hold at power-up" needs this exception. The expander button is not usable in the bootloader without extra code.
- ROM download mode (`esptool`, BOOT held at reset) always works while no eFuse is burnt: the last-resort recovery, and also the reason signatures do not protect against someone with a cable (already in DECISIONS).

## 6. Factory bootloader, runners, power-cut tests

**Wio (SWD), written procedure** (MEDIUM/[ASSUMED] details):
1. Connect probe; try to read flash 0x0-0x100000 and UICR (0x10001000, 4 KB). Save two identical reads; keep outside the repository (maker binaries).
2. If access port protection blocks reading, only a mass erase works (`nrfjprog --recover` or the pyOCD/OpenOCD equivalent); the way back is then the maker's published bootloader hex. Download it and note its version **before** erasing.
3. Mass erase, then `west flash --runner pyocd|jlink|openocd` (all in the upstream `board.cmake` [Z]); sysbuild flashes MCUboot and the signed app.
4. Return: mass erase, program the flash backup and the UICR words (bootloader address 0x10001014, MBR page 0x10001018), reset. **Rehearse the return once on one device** before calling the procedure done.
- `&uicr { gpio-as-nreset; }` in the board DTS rewrites UICR at first boot. VDD and VDDH are tied on this board [W1-SCH], so no REGOUT0 setting is needed.

**ESP32-S3 boards:** no probe needed. `esptool read_flash 0 0x1000000 backup.bin` first; return with `write_flash 0 backup.bin`.

**Power-cut test (UPD-05), proposed harness:**
- Test images A (confirmed, slot 0) and B (slot 1, uploaded once by MCUmgr). A requests `boot_request_upgrade(BOOT_UPGRADE_TEST)` at boot after a random delay; B never confirms; MCUboot swaps back. Endless swaps without re-upload. Each image prints its version; a host script cuts and checks "A or B came up".
- Cut 1, real power: relay or MOSFET in the supply (Wio: battery connector J2 with USB unplugged, or a switched USB hub with no battery; T-Beam: battery input, console on GPIO43/44 adapter with no back-feed). Needed for the result: a probe reset leaves the QSPI chip powered and finishing its erase.
- Cut 2, probe reset at random times: fast, many cycles, supplementary only.
- Target: at least several hundred real cuts on the Wio, spread over the whole swap and the revert [ASSUMED number].

## 7. Signing keys

- **Default of sysbuild is MCUboot's public key** `root-ec-p256.pem` (RSA file for RSA) [Z] sysbuild `Kconfig`; MCUboot's CMake only **warns** [MB]. Set `SB_CONFIG_BOOT_SIGNATURE_KEY_FILE` from the command line or environment; never leave it unset.
- CI: generate a throwaway key per run (`imgtool keygen -k ci.pem -t ecdsa-p256`); commit no private key. Developer key: local file, git-ignored. Production key: outside the repository, with an offline backup; losing it means SWD/USB reflash of every device (the public key sits in the bootloader).
- Release check, tool-based: `imgtool verify -k release.pem zephyr.signed.bin` must pass; `verify` with every `root-*.pem` of the MCUboot module must fail; compare `imgtool getpub` of the configured key against the deny list too, so the bootloader cannot carry a test key.
- Version: `app/VERSION` feeds `imgtool --version`.
- Downgrade: `CONFIG_MCUBOOT_DOWNGRADE_PREVENTION` is implemented for swap using offset in `loader.c` [MB] (design.md still says overwrite only). Proposed: on; an older image over the air is refused, the revert of an unconfirmed image and cable recovery are unaffected ([ASSUMED] for both; test them). Owner to confirm.

## 8. Pitfalls and proof on hardware

Pitfalls:
1. QSPI page size left at 64 KiB: sector sizes differ, the swap fails.
2. MCUboot overlay without `zephyr,code-partition = &boot_partition`, or with a map that differs from the application's. Put partitions in one `.dtsi` included by both.
3. `west flash` with the base board's UF2 runner after the bootloader is gone.
4. Writing a test image to slot 1 at offset 0 instead of one sector in.
5. ESP32: 4.4-era knowledge (overwrite, unsigned) is wrong for 4.5.1, in both directions.
6. QSPI deep power down (`has-dpd`): check the app still reaches the chip after MCUboot used it, and the reverse after a warm reset.
7. T-Beam radio supply off (GPIO40 low) looks like a dead radio; high power settings can destroy the PA.
8. The first image must self-confirm only after a self-test that can actually fail; OTA tests must include a hang (watchdog reset) before confirm.

**Must be proven on hardware:** extension build replaces partitions; MCUboot size per board; boot from internal with slot 1 on QSPI; swap, revert, swap time, ECDSA verify time; power-cut run; unsigned, wrong-key and test-key images refused; downgrade refused; USB recovery by button on each board (ESP32 over USB-Serial-JTAG); Wio bootloader backup and return; PPS on TP14 to P0.02 and T-Beam GPIO7 edge shape; all L2 Pro "to verify" rows.

## Validation

| Req | Check | Kind |
|---|---|---|
| BRD-01..04 | sysbuild build per target in CI; identity print and LED | CI + bench |
| BRD-05 | a listed role without hardware fails the build | CI fixture |
| BRD-06 | script compares the generated DT of app and MCUboot with the written map | CI (new) |
| UPD-01 | `imgtool verify` release check above; unsigned/wrong key refused | CI + bench |
| UPD-02/05 | swap/revert loop with power cuts | bench, result in DECISIONS.md |
| UPD-08/09 | written procedures done once per board | manual |

Security (ASVS V6/V10 level): signed images only, no own crypto, test keys refused in release, no private key in the repository; accepted risks: open SWD/ROM download (no lock in this version). No new third-party package is added.

## Open questions

1. Owner: is the T-Beam at hand marked 868 MHz LR2021 (module print)?
2. Owner: downgrade prevention on?
3. Owner: recovery on L2 Pro by pressing BOOT just after reset is acceptable?
4. L2 Pro PPS: decided only with the board in hand.
