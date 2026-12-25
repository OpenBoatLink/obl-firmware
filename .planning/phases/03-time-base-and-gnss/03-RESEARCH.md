# Phase 3: Time base and GNSS - Research

Researched 25 December 2026 (quick pass). Requirements TIME-01, TIME-02, TIME-06, TIME-07.
Confidence tags: HIGH = read this session in source, header or datasheet; MEDIUM = official page, or source of another Zephyr version (4.4.2, nrfx of that tree; re-check names on v4.5.1); LOW = from memory, not checked.
No CONTEXT.md exists for this phase. Not repeated here: STACK.md "Exact timing", PITFALLS C1, C3, C4, M5, M6.

## Phase requirements

| ID | Research support |
|----|------------------|
| TIME-01 | sections 1 (nRF52840) and 2 (ESP32-S3) |
| TIME-02 | section 4 (pairing, GPS-UTC validity) |
| TIME-06 | section 5 (loss within two intervals, holdover) |
| TIME-07 | section 3 (receiver commands) |

## Architectural responsibility map

| Capability | Owner |
|------------|-------|
| Edge capture, 64-bit count, compare | `drivers/hwtime` |
| Naming the second of each pulse, UTC validity gate, pulse plausibility | `subsys/gnss_feed` |
| Second check, frequency calibration, uncertainty, send gate, holdover | `obl-core` `air/timebase` (exists) |
| Receiver settings | `drivers/gnss/l76k` |

## 1. nRF52840 hwtime

**Resources.** The Zephyr BLE controller uses TIMER0 (event timer) and TIMER1 (software tIFS switch, unless `BT_CTLR_SW_SWITCH_SINGLE_TIMER`), plus RTC0 and RADIO; one controller variant uses TIMER4 [MEDIUM: `radio_nrf5_resources.h`]. The kernel uses RTC1. Use **TIMER3**: it has 6 CC registers (`cc-num = <6>`), TIMER2 has 4 [HIGH: `nrf52840.dtsi`]. This changes STACK.md, which proposes TIMER2: five or six channels are needed.

| CC | Use |
|----|-----|
| 0 | capture: GNSS pulse |
| 1 | capture: radio interrupt pin (DIO) |
| 2 | software capture ("now") |
| 3 | compare: send instant |
| 4 | compare: second action (listen start, amplifier lead) |
| 5 | overflow / half-range compare for the 64-bit extension |

Disable the `timer3` devicetree node for other drivers (no `counter` driver on it).

**PPI.** Never choose channel numbers: `nrfx_gppi_conn_alloc(eep, tep, &handle)` then `nrfx_gppi_conn_enable(handle)`; the allocator already excludes `BT_CTLR_USED_PPI_CHANNELS` (`nrfx_reserved_resources.h`) [MEDIUM].

**Calls** (nrfx 4.x, instance style) [MEDIUM]:
```c
static nrfx_timer_t tmr = NRFX_TIMER_INSTANCE(NRF_TIMER3);      /* 16 MHz, 32 bit */
uint32_t eep = nrfx_gpiote_in_event_address_get(gpiote, pps_pin);
uint32_t tep = nrfx_timer_capture_task_address_get(&tmr, NRF_TIMER_CC_CHANNEL0);
/* input: nrfx_gpiote_channel_alloc(), nrfx_gpiote_input_configure() with an IN event, low-to-high */
uint32_t t = nrfx_timer_capture_get(&tmr, NRF_TIMER_CC_CHANNEL0);
uint32_t fire = nrfx_timer_compare_event_address_get(&tmr, NRF_TIMER_CC_CHANNEL3);
/* output pin: nrfx_gpiote_output_configure() with a task, then nrfx_gpiote_out_task_address_get() */
```
Share the GPIOTE instance with Zephyr's GPIO driver (take it from the port's devicetree node, do not initialise a second one); its 8 channels come from the same allocator. A pin captured this way must not also get a `gpio_pin_interrupt_configure`. The exact macro for the shared instance was not found: check on v4.5.1 [LOW].

**64-bit count without races.** 32 bits at 16 MHz wrap every 268 s. Do not count overflows with a flag. Keep `uint64_t last` updated at least every half period (CC5 interrupt or a kernel timer every 60 s) and extend any raw 32-bit value `c` (capture or now) as `last + (int32_t)(c - (uint32_t)last)`, `last` read under `irq_lock()`. Valid for values within +-134 s of `last`; works for captures older or newer than `last`. Report microseconds = ticks / 16; do the division after the extension. This is plain arithmetic: unit-test it in `tests/unit` with wrap cases [HIGH, design].

The zero-latency send interrupt must not call the extension function if it uses `irq_lock` (zero-latency interrupts are not masked by it): it only touches registers.

**HFXO policy.** Request HFXO through the clock-control onoff service when `hwtime` starts and hold it while a role needs PPS time (boat racing, committee, station). HFINT is far outside the 20 ppm that `obl-core` assumes, so never measure a second on it. Releasing it for long-race or idle modes invalidates the time base: re-request, then wait for two fresh pulses. Start-up of the crystal is well under 1 ms [LOW]. The current cost is a Phase 6 measurement.

## 2. ESP32-S3 hwtime

- Zephyr's `pwm_mc_esp32.c` has capture, but through the PWM capture API (period and pulse width), not edge timestamps [MEDIUM]. Write the driver on `hal_espressif` MCPWM (`mcpwm_ll_capture_*`); do not enable Zephyr's driver on the same unit.
- One MCPWM group has one 32-bit capture timer (80 MHz APB, wraps every 53.7 s) and 3 capture channels [LOW]. Channel 0 pulse, channel 1 radio IRQ, channel 2 software-triggered capture to read "now". Extend to 64 bits as above with an update period of 10 s.
- **No common compare.** The capture timer has no alarm. Use a GPTimer (alarm) clocked from the same APB source and relate the two by reading both back to back with interrupts off (software capture, then GPTimer latch); repeat 5 times and keep the pair with the smallest spread. Same clock source means a constant offset and no drift; re-check it once a second as a self-test. Disable APB frequency scaling (power management) while time is in use [LOW].
- **Alarm interrupt.** Allocate with `esp_intr_alloc(..., ESP_INTR_FLAG_IRAM | level 3)`, as Zephyr's `counter_esp32_tmr.c` and `gpio_esp32.c` do [MEDIUM]. Handler and all data it touches in IRAM/DRAM (`IRAM_ATTR`, no const tables in flash, no kernel calls, no logging, direct register writes). Without the flag the interrupt is held off during flash erase and write. `hwtime` should not sit on Zephyr's `counter` API: its driver adds a callback layer that is not guaranteed to be in IRAM.
- To lower jitter, fire the alarm 20 to 50 us early and spin on the GPTimer count in the ISR, then write the pin (W1TS register).
- Alternative not to plan first: MCPWM operator comparator driving the pin in hardware (16-bit timer, needs its own phase relation to the capture timer). Try only if the ISR fails the limit [LOW].

## 3. GNSS: Zephyr API and L76K

**API (v4.5.1)** [MEDIUM: header on GitHub]: `gnss_set_fix_rate`, `gnss_set_navigation_mode`, `gnss_set_enabled_systems`, `gnss_get_latest_timepulse` (kernel ticks, unusable). `GNSS_DATA_CALLBACK_DEFINE` delivers `struct gnss_data` = `nav_data`, `info` (satellites, hdop, geoid, `fix_status`, `fix_quality`), `utc` (`hour, minute, millisecond, month_day, month, century_year`). There is **no leap-second or UTC-validity field**, and `century_year` is 0..99.

**Command set** (CASIC `$PCAS`, NMEA checksum, no PMTK). Source document: "Quectel L76K & L26K GNSS Protocol Specification" (V1.1 English / V1.2 Chinese, on the Quectel forum). It could not be downloaded in this session: the first plan task must fetch it and check every line below.

| Need | Sentence | Confidence |
|------|----------|------------|
| Fix interval | `PCAS02,<ms>` (1000, 500, 200; 100 for 10 Hz) | MEDIUM: same in Zephyr's Air530Z driver |
| Constellations | `PCAS04,<mask>` | MEDIUM for the sentence; the bit order is **disputed**: the Air530Z driver uses bit0 GPS, bit1 GLONASS, bit2 BeiDou; the CASIC documents I remember use bit1 BeiDou, bit2 GLONASS |
| Sentences | `PCAS03,GGA,GLL,GSA,GSV,RMC,VTG,ZDA,ANT,...` | MEDIUM |
| Baud | `PCAS01,<n>` (1 = 9600, 5 = 115200) | LOW |
| Restart | `PCAS10,<0 hot, 1 warm, 2 cold, 3 factory>` | LOW |
| Standby | `PCAS12,<seconds>`; alternative: wake/enable pin | LOW |
| Save | `PCAS00` | LOW |
| Time pulse width and on-without-fix | CASIC binary CFG-TP | LOW |

- Zephyr's `gnss_luatos_air530z.c` is the closest model (same chip family): own `obl,gnss-l76k` driver on modem-chat with the NMEA0183 helpers, implementing rate and systems, plus standby through the PM action.
- Quectel forum users report that commands may get no reply [LOW]. Verify each setting by its effect (sentence rate, talker IDs), not by an acknowledgement.
- Send settings at every start (the backup supply may or may not keep them). Raise the baud rate first: at 9600 baud (960 bytes/s) GGA+RMC fits 1 to 5 Hz, not 10 Hz. Use 115200, output only GGA, RMC (and GSA at most). After a baud change try both rates at the next start.

## 4. Pairing, UTC validity and what `obl-core` already does

Read in `obl/timebase.h`, `timebase.c:307-350` and `node.c:736-750` [HIGH]:
- `OBL_NODE_EV_PPS` carries `local_us` of the edge **and `unix_s` of the second it starts**. The core does **not** work out the second: it takes the caller's and checks it. With a fresh GNSS second (10 s) a pulse more than 500 ms away is rejected, the third in a row resets the lock; without one, a second not after the locked one is rejected.
- `OBL_NODE_EV_GNSS_FIX` with `fix.whole_second` feeds that second; `cfg.gnss_delay_us` is subtracted from its `local_us`. The message must arrive within 0.5 s of its second.
- Frequency measurement (60 s window), drift growth, uncertainty limits 5 / 30 / 700 us, the send gate, the 60 s distress grace and "a pulse keeps a node valid about two seconds" are all inside the core. The firmware builds none of it.

So `gnss_feed` must **name** each pulse (contradicts ARCHITECTURE section 4, "It pairs nothing"):
1. On the message with a whole second S, remember (S, local arrival).
2. For a pulse at `t`: `unix_s = S + round((t - t_of_S_pulse) / 1 s)`; after the first pairing count from the previous pulse: previous second + 1 (+n for n missed intervals).
3. First pairing: the message of second S follows the pulse of S; `0 < t_msg - t_pulse < 900 ms`, then pulse second = S.
4. Require two agreeing pairs before the first `EV_PPS`. On disagreement drop the pairing and start over; never "fix" a second silently.

**Event order** [HIGH: `node.h` header, `timebase.c:317`]: `local_us` must never go backwards between events, except RX packets. A tick stamped after the edge but queued before the PPS event makes the core reject the pulse. The engine must stamp ordinary events when it takes them from the queue, or `gnss_feed` must post the pulse before any later-stamped event (single queue, stamp at post time under one lock).

**GPS-UTC offset.** RMC status `A` does not prove that the receiver has the current leap-second count; NMEA carries no flag. The core has no validity input, so the gate is in the firmware: no `EV_PPS` and `whole_second = false` until UTC is trusted. Candidates, in order: (a) a CASIC binary time message with a UTC-valid flag (to find in the protocol document) [LOW]; (b) receiver built-in default equals the current offset (18 s since 2017) [LOW]; (c) wait 12.5 min of continuous tracking after a cold start, then store "offset confirmed" in settings.

## 5. Plausibility, loss, fallback

- Accept an edge if the interval to the previous accepted one is `n * 1 s +- 100 us` (n = 1, or small n after a gap). 20 ppm crystal = 20 us; the rest is margin. A shorter interval is a glitch: discard, count, do not move the reference. Two bad edges in a row: drop the pairing.
- Loss: a compare or kernel timer at `last + 1.1 s`; a second miss at `last + 2.1 s` at the latest reports "pulse lost" to the state snapshot and `ui`. The core lowers quality itself (`obl_timebase_uncertainty_us`), so report from that call as well. Keep ticking the core (`EV_TICK` at least once a second).
- Covered antenna: many receivers keep the pulse running without fix. Treat `fix_status == no fix` as "pulse not trusted": stop `EV_PPS`, so the core goes to holdover. Also configure the pulse to stop without fix if CFG-TP allows.
- Glitch with a plausible interval but offset > 5 us: compare with the predicted edge (measured ticks per second); reject if off by more than 3 us plus drift.
- **No fix or no pulse wire (tier 3):** no `EV_PPS`. Send `EV_GNSS_FIX` with `whole_second` (set `cfg.gnss_delay_us` from measurement) and give `rx.rx_unc_us` on received packets: the core derives its time base (HB within 30 us, LoRa random access within 0.7 ms). Without any fix and packets, the device only listens.

## 6. Jitter and holdover measurement

- **Pulse generator from a spare board:** TIMER compare through PPI to a GPIOTE toggle (nRF) or the RMT/MCPWM generator (S3): 1 Hz, 100 us high. Wire it, the board's test pin and the logic analyser to common ground, 3.3 V.
- **Capture check:** the board toggles nothing on capture (no CPU). It logs the 32-bit capture of 1000 edges; report the spread of successive differences (after removing the mean: that is the crystal offset). This measures capture jitter plus generator jitter; the analyser shows the generator's own.
- **End-to-end check:** the board sets a compare at `capture + 500 ms` driving a pin through PPI (S3: the ISR). The analyser measures generator edge to pin edge, 1000 times. Sample rate at least 16 MS/s (62.5 ns).
- **Holdover:** receiver locked, then cut the wire (or inhibit the edges in software after capture), continue to predict edges for 10, 60, 600 s; compare the predicted pin with the still running pulse on the analyser. Indoor and with a temperature change.

## Don't hand-roll

| Problem | Use |
|---------|-----|
| NMEA parsing | Zephyr `gnss_nmea0183` and `gnss_nmea0183_match` |
| Time base filter, drift, uncertainty, send gate | `obl-core` `air/timebase` |
| PPI and GPIOTE channel numbers | nrfx allocators |
| Calendar to Unix seconds | `timeutil_timegm64` of Zephyr |

## Common pitfalls

1. Time of the message used as time of the second (C4): only the pulse gives the instant.
2. `century_year` 0..99: add 2000; reject dates before the build date.
3. PPS event rejected because a later-stamped event reached the core first (section 4).
4. `gnss-nmea-generic` left bound to the same UART node on the Wio board: replace its compatible in the overlay.
5. L76K pulse on the Wio is not wired; the free MCU pin and receiver pin are still open (DECISIONS test 7) and must be read from the schematic.
6. Added boards: the L2 Pro wiki pin list shows no pulse line from receiver to MCU [MEDIUM]. Treat it as tier 3 (soft `hwtime`) until the schematic says otherwise; it cannot be a committee node without the pulse.
7. L2 Pro receiver enable and reset sit on an I/O expander, not on MCU pins [MEDIUM]: the GNSS node needs that expander driver.

## Environment

Zephyr v4.5.1, SWD probe and logic analyser are available to the owner. No new external package.

## Validation and security

`nyquist_validation` is off. Still plan: unit tests for the 64-bit extension, pairing and plausibility with recorded GNSS output on `native_sim`; contract tests for `hwtime`. Security: GNSS input is untrusted (bounds-check every field; no sentence may set settings); spoofed time is limited by the core's second check, not prevented.

## Must be proven on hardware (with decision rules)

| # | Measurement | If | Then | Else |
|---|-------------|----|------|------|
| H1 | nRF capture and compare jitter, BLE advertising + connection and QSPI writes active | worst < 1 us | design of section 1 stands | find the PPI/GPIOTE fault; CPU is not in the path |
| H2 | S3 capture jitter (MCPWM) | worst < 1 us | MCPWM driver | check APB scaling and clock source |
| H3 | S3 alarm-to-pin, BLE and flash writes active | worst deviation from mean < 3 us over 1000 | RAM interrupt with spin | MCPWM comparator output in hardware; if that fails, keep flash writes out of send windows and pin the interrupt to the core without BLE |
| H4 | Capture/GPTimer offset on S3 | constant within 2 ticks over 1 h | read once at start | re-read every second |
| H5 | L76K settings (rate, systems, baud, standby) | effect visible | driver as planned | power the receiver with the enable pin; lower the rate |
| H6 | PCAS04 mask: talker IDs in GSV | GLONASS appears with bit1 | Air530Z order | CASIC order |
| H7 | Pulse without fix (antenna covered) | pulse stops | edge loss handles it | gate on `fix_status` |
| H8 | Cold start: receiver UTC against a reference during the first 15 min | always right | trust RMC `A` with fix | binary valid flag, else the 12.5 min wait |
| H9 | Message delay after pulse at chosen rate and baud | < 400 ms, spread < 100 ms | set `gnss_delay_us` to the median | fewer sentences or higher baud |
| H10 | Holdover 60 s without pulse | error < 5 us | note in DECISIONS.md | keep core defaults (2 ppm growth) and report the measured limit; consider `holdover_drift_ppm` |

## Assumptions log (all LOW items)

PCAS01/10/12/00 and CFG-TP; MCPWM capture clock and channel count; HFXO start time; default leap count; shared GPIOTE macro. None may be locked before the named check.

## Sources

Zephyr 4.4.2 tree (controller resource headers, `nrf52840.dtsi`, `drivers/gnss`, `drivers/pwm`, `drivers/counter`); `gnss.h` of v4.5.1 (github.com/zephyrproject-rtos/zephyr); `obl-core` `timebase.h`, `timebase.c`, `node.h`, `node.c`; Quectel forum threads on L76K (PCAS only, replies uncertain); Seeed wiki, Wio Tracker L2 introduction.

Valid until about 30 days; re-check names when v4.5.1 is pinned in the workspace.
