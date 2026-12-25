# Phase 7: Phone link, status and controls - Research

**Researched:** 2026-12-25 (also covers the shared stacks of Phase 9 and the Phase 10 station link)
**Confidence:** MEDIUM. Code facts HIGH; phone behaviour LOW until measured.

No CONTEXT.md exists for this phase, so there are no locked user decisions beyond the fixed stack:
Zephyr v4.5.1, nRF52840 and ESP32-S3, C, no heap in own folders, own framing in `lib/frame`, MCUmgr gated by the firmware, `usbd` CDC ACM.

## Summary

**Primary recommendation:** GATT first (own service, write without response plus notify), one byte stream of COBS frames with CRC-32, the same on USB.
Add an L2CAP channel only if the measurement below fails. The phone proves its P-256 key once per connection with a signed challenge.
MCUmgr runs as its own GATT service on the same connection, gated in `MGMT_EVT_OP_CMD_RECV` and `..._DFU_CHUNK`.

Source tags: [core] = `obl-core` `include/obl/node.h` or `src/node/`; [z442] = read in a Zephyr 4.4.2 tree; [z451] = read at tag v4.5.1;
[spec] = specification v0.7.1; [built] = measured by a build made for this research; [ASSUMED] = not verified.

## Corrections to existing planning documents (act on these)

| # | Document says | Fact | Confidence |
|---|---------------|------|------------|
| 1 | STACK.md: refuse an update by returning an error from `MGMT_EVT_OP_IMG_MGMT_DFU_STARTED` | `img_mgmt.c` discards that return value `(void)`. Refuse in `MGMT_EVT_OP_IMG_MGMT_DFU_CHUNK` (status is used) and `MGMT_EVT_OP_CMD_RECV` [z451] | HIGH |
| 2 | ARCHITECTURE.md section 7: alarm interrupt is zero-latency on the nRF52840 | `BT_CTLR_ZLI` is `default y` once `ZERO_LATENCY_IRQS` is set, and its help says the application shall then not use zero-latency IRQs. Set `CONFIG_BT_CTLR_ZLI=n` [z451 `Kconfig.ll_sw_split`] | HIGH |
| 3 | STACK.md: QR of the address fits only at 1 pixel per module up to version 3 | A 24-bit address fits version 1 (21 x 21); at 2 px per module plus 4-module quiet zone = 58 px, inside 64 | HIGH (geometry) |
| 4 | LINK-01: bonded phones are listed and can be removed | `obl-core` has no call to list or remove its accepted keys; only `obl_node_phone_is_authorized`. A 5th phone overwrites the last slot [core `node_join.c`] | HIGH |
| 5 | STACK.md: keep `MCUMGR_TRANSPORT_BT_PERM_RW_AUTHEN` | AUTHEN needs a MITM-protected pairing. A board without a screen pairs "Just Works", which never satisfies it [ASSUMED from the LE security model] | MEDIUM |

## Phase requirements

| ID | Research support |
|----|------------------|
| LINK-01 | Pairing, bonding, key proof; gap 4 above |
| LINK-02, LINK-03 | Pipe, frame format, resume by record number |
| CMT-07 | Test tool, measurement M1 |
| UI-01..UI-08 | Display, input, QR sections |
| JOIN-01 | QR version 1 |
| ROLE-01, ROLE-03 | Phone command frames; refused while racing by the state snapshot (no new library) |
| Phase 9 UPD-03, DIAG-01/02; Phase 10 STN-01..04, CMT-01..05 | MCUmgr gate, retained log, USB ports |

## Architectural responsibility

| Capability | Owner |
|------------|-------|
| COBS, CRC, fragment, sequence | `lib/frame` (own CRC-32: `lib/` may not include Zephyr) |
| Advertising, bonding, pipe, credits | `subsys/link_ble` |
| Signature check of the phone key | `subsys/engine` through `subsys/ports` (`link_ble` posts the blob to the bus; it may not include `obl-core`) |
| Accepted-phone decision, pairing window, pairing code | `obl-core` |
| MCUmgr hooks | `subsys/update`, reading the state snapshot |
| Display, LEDs, button, QR | `subsys/ui` |
| Fault record | `subsys/diag` |

## L2CAP channel against GATT

| Point | GATT (notify + write without response) | L2CAP CoC |
|-------|----------------------------------------|-----------|
| iOS | All versions | `openL2CAPChannel`, iOS 11+ [CITED: developer.apple.com/documentation/corebluetooth/cbl2capchannel] |
| Android | All | `createL2capChannel`, API 29+ [ASSUMED; third-party wrapper agrees]. One report of secure iOS-Android channels failing [CITED: developer.apple.com/forums/thread/675960] |
| Test without app | bleak, Web Bluetooth, nRF Connect | Web Bluetooth and (as far as known) bleak cannot [ASSUMED] |
| Flow control | Own credits needed phone to device | Built in |
| Speed | Lower overhead efficiency | Higher; Apple engineers advise it for throughput [CITED: developer.apple.com/forums/thread/773555] |

- Need: 14 KB/s live for 150 boats (FEATURES.md F-CMT-2). Expectation: GATT reaches this with data length 251, MTU 498 (iOS negotiates less) [ASSUMED].
- Zephyr host supports both (`BT_L2CAP_DYNAMIC_CHANNEL`; samples `l2cap_coc_acceptor`) [z442].
- Put a version and a PSM characteristic (PSM = 0 for "none") into the service from the start, so L2CAP can be added without breaking apps.
- Connection parameters: Apple wants interval minimum at least 15 ms, in multiples of 15 ms [CITED: developer.apple.com/library/archive/qa/qa1931/_index.html]. Request 15 to 30 ms while streaming, longer when idle; the phone may refuse.
- Background: an iOS app needs the `bluetooth-central` mode, is woken per event and gets about 10 s; state restoration covers termination [CITED: developer.apple.com, Core Bluetooth Background Processing]. Android background limits depend on the app using a foreground service [ASSUMED].
- Device side for LINK-03: keep advertising the service UUID after a lost link so a pending connect on the phone succeeds; `CONFIG_BT_MAX_CONN=1`, `CONFIG_BT_MAX_PAIRED=4`, 2M PHY.

## Pairing and the phone's public key

`obl-core` takes `phone_pubkey33` "authenticated by the caller" in `PHONE_PAIR_REQ`, `PHONE_CMD` and `REGATTA_PKG` [core]. BLE bonding authenticates a Bluetooth identity, not the app's key, so it is not enough alone.

Recommended, per connection:

1. LE Secure Connections, encrypted link. Bondable only while the core reports `ui.pairing_open` (`bt_set_bondable`). With a screen: register `passkey_confirm` (numeric comparison, button); without: Just Works.
2. Device sends HELLO: protocol version, device address, 32-byte random challenge, 32-bit pairing nonce.
3. Phone sends AUTH: public key and ECDSA P-256 signature over SHA-256("OBL-LINK-V1" || address(3) || challenge || pubkey33). The domain string is a new proposal to agree with the app and `obl-core`.
4. Firmware verifies once, binds the key to the connection, drops the binding on disconnect. All later `PHONE_CMD` and `REGATTA_PKG` events carry that key; the phone never puts a key inside a command.
5. Unknown key while the window is open: post `PHONE_PAIR_REQ{key, nonce}`. The core computes the code SHA-256("OBL-PAIR-V1" || addr || pubkey33 || nonce) mod 10^6 and asks for the button [core]. Without a screen, confirm by button alone.
6. Unknown key with the window closed: only HELLO, AUTH and device information are answered.

Facts for the planner:

- The phone cannot read BLE session secrets, so the signature cannot be tied to the BLE session [ASSUMED]. Protection against a relay rests on the MITM-protected BLE pairing.
- The OBL code alone does not stop a man in the middle: whoever chooses the nonce toward the phone can search about 10^6 values for a matching code. Keep the BLE numeric comparison. Consequence: two confirmations at first pairing (open question 1).
- PSA public-key import takes the 65-byte uncompressed point; use the same verify function as the `obl-core` crypto port so compressed keys are handled in one place [ASSUMED]. Phone secure hardware signs P-256 [spec P23].
- Store a table accepted key to BLE bond, so removing a phone removes both. Bond storage writes internal flash: pair only while not racing, inside a quiet window.
- Button gestures of the core: `SHORT`, `LONG_HOLD` (opens the 30 s pairing window), `CONFIRM`, `REJECT` [core]. The firmware maps presses to them.

## Frame format (`lib/frame`, USB and Bluetooth)

Wire: `COBS( hdr | payload | crc32 ) 0x00`. It is a byte stream, so ATT chunking, L2CAP SDUs and CDC reads need no special case, and a reader resynchronises at the next 0x00.

| Field | Size | Meaning |
|-------|------|---------|
| ver_type | 1 | version 1; DATA, ACK, HELLO, AUTH |
| channel | 1 | 0 control, 1 commands, 2 records, 3 status, 4 files (regatta package, certificates, log); station: Shore Link topics up, state, ack, plan, send |
| flags | 1 | FIRST, LAST (fragments of one message) |
| seq | 2 | per direction, detects loss |
| credit | 2 | frames the receiver can still take |
| payload | 0..512 | static buffers |
| crc32 | 4 | IEEE, over header and payload |

- No retransmission in this layer: BLE and USB deliver in order; a gap means "reconnect and resume".
- Resume belongs to the records, not the frames: Shore Link already numbers batches and confirms with `ack` (`upto`, `gaps`) [spec H]; boat read-out resumes at a block number [spec P20]. The `outbox` replays from the last confirmed number.
- Shore Link payloads are one canonical CBOR item, version first; a batch holds up to 1024 records [spec H], so fragmentation is required and batches built by the device should be capped at what static buffers hold.
- Test vectors for frames live in this repository, so the phone app and the host program can check against them.

## Phone-side test tool (no app)

- PC: Python `bleak` script (connect, subscribe, count bytes, check sequence numbers). Package check verdict SUS only because download figures are unknown; repository github.com/hbldh/bleak [ASSUMED]. The planner adds a human check before install.
- Android: a single Web Bluetooth page in Chrome. iOS Safari has no Web Bluetooth; third-party browsers such as Bluefy do [CITED: caniuse.com/web-bluetooth]. nRF Connect works on both for manual checks.
- Device side: a test command streams N bytes of numbered frames; the firmware counts completed notifications and prints KB/s and the negotiated MTU, data length, PHY and interval. The phone tool then matters little.
- Background: the page is not a valid background test. Use nRF Connect with notifications on and the app in the background, read the device counter. Whether it then behaves like a real app is [ASSUMED]; a tiny native app settles it.

## ESP32-S3 Bluetooth blobs

- Step: `west update` then `west blobs fetch hal_espressif` (CI too). v4.5.1 pins `hal_espressif` at `cc81db00233af6020f2fea9fbb0d0098fb3d0d86` [z451 `west.yml`].
- ESP32-S3 needs `lib/esp32s3/libbtdm_app.a` and `libbtbb.a`, licence path `zephyr/blobs/license.txt` in the module [CITED: that `module.yml`]. STACK.md records an Apache-2.0 text; closed binaries. List both in `THIRD_PARTY.md` and have the licence check cover blobs.
- Bluetooth without Wi-Fi: no coexistence setup needed [ASSUMED].

## Effect on radio slot timing

- nRF52840 (Zephyr's controller, `BT_LL_SW_SPLIT`): it uses RADIO, TIMER0, RTC0 and PPI channels; radio interrupt `BT_CTLR_LLL_PRIO` 0 by default [z451]. With `BT_CTLR_ZLI=n` our zero-latency alarm preempts it and `irq_lock` does not delay ours. Keep that ISR to a few microseconds and watch for link drops. A PPI chain without any interrupt stays the better path (Phase 4 result decides).
- ESP32-S3: blob interrupts can delay the timer interrupt; code and data of the alarm in internal RAM; measure. LR2021 trigger pin keeps the error to one pin write.
- Repeat the 1000-send test with: connected, streaming at full rate, advertising, MCUmgr upload (not allowed while racing, but shows the flash effect), e-ink refresh.

## Flash and RAM cost on nRF52840

[built] on `nrf52840dk`, Zephyr 4.4.2, Zephyr's controller, one connection, LE SC only:

| Image | Flash | RAM |
|-------|-------|-----|
| `bluetooth/peripheral` sample + SMP (MTU 65, data length 69) | 197 136 B | 34 605 B |
| `mcumgr/smp_svr` with `bt.conf` (MCUmgr, MTU 498, data length 251, AUTHEN) | 244 172 B | 66 748 B |

- Planning budget: about 200 KB flash and 35 KB RAM for a small peripheral, about 250 KB and 70 KB with MCUmgr and large buffers. Both include kernel, console and logging, so the increment over the firmware without Bluetooth is smaller.
- The second figure is near a third of 256 KB RAM in part because of buffers. It matters for a committee node on a board without extra RAM: size `BT_BUF_*` from the measurement, not from the sample.

## MCUmgr gate and SMP on the same connection (Phases 7 and 9)

- SMP keeps its standard GATT service beside the pipe service on the one connection. Do not tunnel SMP through `lib/frame`; standard mcumgr clients and phone libraries then work.
- Enable `MCUMGR_MGMT_NOTIFICATION_HOOKS`, `MCUMGR_GRP_IMG_UPLOAD_CHECK_HOOK`, the SMP command hooks [z442].
- Gate (one function `update_allowed()`: accepted key on this connection, explicit update command still valid, not racing, battery above limit):

| Moment | Hook | Note |
|--------|------|------|
| Every request | `MGMT_EVT_OP_CMD_RECV` (has group, id, op) | refuse all write ops, including OS reset and shell or fs groups (do not build them) |
| Start and every block | `MGMT_EVT_OP_IMG_MGMT_DFU_CHUNK` | first block is offset 0; racing may begin mid-upload |
| Before swap | `CMD_RECV` for image group, state write (test or confirm) | once marked, any reset (also watchdog) swaps |

- Permission flag: `PERM_RW_ENCRYPT` plus the application gate, so screenless boards can update (correction 5). Never serve SMP on a connection without the key proof.
- Self-confirm after self-test is the application's own `boot_write_img_confirmed()`; refuse the client's confirm.
- UPD-07 (hours not yet copied) is a status field the phone reads before sending the update command.

## Retained fault log (Phase 9)

- Do not use the coredump subsystem (memory dumps can hold positions, DIAG-02) and do not write flash in the fault handler.
- Override `k_sys_fatal_error_handler`: store magic, reason, PC, LR, thread name, uptime, firmware version, CRC in retained RAM; at next boot add `hwinfo` reset cause and move it to settings in a quiet window. Keep the last few.
- nRF52840: `zephyr,retained-ram` + `zephyr,retention` over a reserved piece of SRAM [z442 bindings]; the same reservation in the MCUboot build, or the bootloader may overwrite it.
- ESP32-S3: RTC slow or fast RAM (`rtc_slow_ram`, `rtc_fast_ram` in `esp32s3_common.dtsi`) [z442].
- Retained RAM survives soft and watchdog resets, not power loss [ASSUMED]; test on both chips through MCUboot.

## Display, button, QR

- OLED: `ssd1306` driver with compatible `sinowealth,sh1106` or `solomon,ssd1306*`; text through CFB (`subsys/fb`) [z442; STACK.md]. CFB handles both bit orders and tilings.
- E-ink SSD1680: `ssd16xx` driver. Partial refresh is off unless the devicetree node has a `partial` profile child next to `full` [z442 binding]. `blanking_on`, write, `blanking_off` gives a full refresh; writes with blanking off refresh partially. Do a full refresh every N partials [N: ASSUMED 10 to 20] and on page change. Calls wait on BUSY: UI thread only.
- One status struct, renderers for OLED, e-ink, LED patterns and a status frame on channel 3.
- QR: `qrcodegen` (vendored, static buffers). Version 1, error level M: 20 alphanumeric characters [ISO 18004 table, ASSUMED]; 2 px per module. Draw a lit background with dark modules (inverted codes scan badly on some readers [ASSUMED]). Show the address as text on the same page. Content: the specification names no QR payload (only "barcode or QR code", [spec P22]); proposal: the address in hex with a short upper-case prefix (open question 3).
- Button: `zephyr,input-longpress` gives separate codes for short and long with `long-delay-ms` [z442]. One threshold only: power-off countdown and assistance hold need their own timer on the raw key press and release events in `subsys/ui`. Hold at power-up: read the pin at init (MCUboot reads it first for recovery, so service mode and recovery need different timing or order).

## USB: station link and update by cable (Phase 10)

Use two CDC ACM ports:

| Port | Content | Host tool |
|------|---------|-----------|
| 1 | Shore Link in `lib/frame` | own station program |
| 2 | SMP (`MCUMGR_TRANSPORT_UART`, chosen `zephyr,uart-mcumgr`) | stock `mcumgr` clients |

- Why: stock tools work, the binary stream stays clean, updating does not need the station program. Same hooks gate it (refuse while racing; the phone-command rule does not apply to cable, a decision to record).
- Endpoints: two CDC ACM need 4 IN endpoints plus control. nRF52840 has enough; ESP32-S3 (`num-in-eps = 6` [z442]) is near its limit, so no third USB class [datasheet limit of 5 active IN: ASSUMED].
- USB serial number = OBL address (STN-03); name the two interfaces so the host can tell them apart. On ESP32-S3, `usbd` takes the USB pins from the built-in serial/JTAG port [ASSUMED].
- MCUboot serial recovery (button at power-up) stays as the rescue path, not the station update.

## Standard stack

Zephyr host and controller (ESP32-S3: Espressif controller), BT SMP with SC only, settings for bonds, MCUmgr (IMG, OS), PSA Crypto, `usbd` CDC ACM, `ssd1306`, `ssd16xx`, CFB, input longpress, retention, vendored `qrcodegen` (MIT). No new external firmware packages.

## Don't hand-roll

Update protocol (MCUmgr), pairing (BT SMP), signature (PSA), QR encoder, display drivers. Own code is only framing, the key proof, gates, status and menus.

## Pitfalls

1. Just Works on screenless boards can be attacked in the 30 s window; keep the window button-opened and record the accepted risk.
2. Phones cache the GATT table; bonded clients need Service Changed after a firmware update that alters services.
3. A bond removed on one side only loops on encryption failure: handle `security_changed` errors, tell the user, never auto-overwrite bonds.
4. Never call `bt_gatt_notify` in a tight loop without using the sent callback; it blocks or returns `-ENOMEM`.
5. Bluetooth system threads and settings writes must not preempt the radio thread; bond or CCC writes are flash writes.
6. Do not verify signatures in the Bluetooth RX thread: stack depth and latency.
7. The core holds one question at a time and returns `ERR_SIZE` for a second pairing request [core]: answer the phone "busy".
8. The pairing deadline is 30 s; BLE pairing with button plus key proof plus core confirmation must fit, so open the window first.
9. MCUboot and application must agree on the retained RAM region and the button pin.

## Must be proven on hardware (decision rules)

| # | Measurement | Rule |
|---|-------------|------|
| M1 | GATT throughput, device to phone, 1 iPhone + 2 Android, foreground, 60 s | If every phone at least 28 KB/s: GATT only. Else add L2CAP CoC (same frames) and repeat |
| M2 | Same in background, 10 minutes | If at least 14 KB/s and no drop: done. Else if L2CAP does better: add it. Else live view needs the app in front; the flash backlog covers the gap (CMT-04) |
| M3 | 1000 sends with link streaming, `BT_CTLR_ZLI=n` | If within Phase 4 limits: keep. Else move to the PPI chain (nRF) or lower connection rate around slots and repeat |
| M4 | Committee image RAM on the smallest committee board | If free RAM below 20 %: MTU 247 and fewer buffers, repeat M1. Else keep 498 |
| M5 | Key verify time on nRF52840 | If below 0.5 s: verify per connection. Else raise the UI "connecting" state and run it in a low-priority thread |
| M6 | QR on OLED with 3 phones at 20 cm, in sun | If all read within 3 s: keep. Else 3 px per module without quiet zone margin trimmed, else text plus printed label |
| M7 | E-ink partial refresh, 50 updates | If readable: full refresh every 10. Else full refresh only, on page change |
| M8 | Retained record after watchdog reset and fault, through MCUboot | If intact on both chips: keep. Else write at the next boot from a smaller GPREGRET or RTC register code |
| M9 | ESP32-S3 build with blobs, connect, pair | If stable 30 minutes: ship. Else T-Beam uses USB only and the finding goes to the owner |

## Open questions for the owner

1. Two confirmations at first pairing (Bluetooth number, then OBL code), or one? One needs a decision that the OBL code adds nothing over BLE numeric comparison, or a change in `obl-core`.
2. Who adds list and remove of accepted phones to `obl-core` (correction 4)? Without it LINK-01 cannot be met and factory reset is the only way.
3. QR content: address only, or an app link? It must be the same for label and screen.
4. Is a small native test app (iOS and Android) acceptable for M2? Without it the background figure is indicative only.
5. Is a button confirmation enough for screenless boards (Just Works risk)?

## Metadata

Valid until: 30 days for Zephyr facts; phone behaviour until M1 and M2. Not verified in this session: `bleak` L2CAP support, nRF Connect L2CAP support, Android documentation for CoC, sizes on v4.5.1 and on the ESP32-S3.
