---
phase: 03-time-base-and-gnss
plan: 02
subsystem: time
tags: [zephyr, nrf52840, esp32s3, gnss, l76k]

provides:
  - "clock drivers obl,hwtime-nrf and obl,hwtime-esp32s3, receiver driver obl,gnss-l76k, lib/tick64"
  - "clock, pulse pin, radio interrupt pin and receiver in the board files of the Wio Tracker L1, T-Beam 1W and Wio Tracker L2"
  - "the application starts the time path and prints its state"
  - "bench program tests/hil/time for 03-03 and Phase 4"
affects: [03-03, 04-01, 04-02, 05-01, 07-01]

requirements-completed: []
completed: 2026-12-26
---

# Phase 3 Plan 02 Summary

**The drivers for both chips and the receiver exist and build for every board. None of them has run on a board: that is 03-03.**

## Results

| Image | Flash | RAM |
| --- | --- | --- |
| Wio Tracker L1, OLED and e-ink, application | 70028 B | 20088 B |
| T-Beam 1W, application | 136900 B | 111556 B |
| Wio Tracker L2, application | 136308 B | 99028 B |
| Wio Tracker L1, bench program | 207340 B | 49424 B |

- 97 test cases pass on native_sim, 12 of them new: 4 for `lib/tick64` and 8 for the L76K driver against a model of the receiver on an emulated serial port.
- The interrupt handler of the ESP32-S3 actions lies in RAM and calls nothing in flash, checked in the linked image.

## Names marked "to check"

| Name in the plan | Result on Zephyr v4.5.1 |
| --- | --- |
| `GPIOTE_NRFX_INST_BY_NODE` | exists; used instead: `gpio_nrf_gpiote_by_port_get(port)`, the instance of the port at run time |
| `nrfx_gppi_conn_alloc`, `nrfx_gppi_conn_enable` | confirmed |
| `z_nrf_clock_control_get_onoff` | deprecated; used instead: `nrf_clock_control_request_sync` on the `hfclk` device |
| `PCAS02`, `03`, `04`, `01`, `10` | confirmed in the maker's document. `PCAS02` knows only 1000, 500 and 200 ms. `PCAS04`: bit 0 GPS, bit 1 BeiDou, bit 2 GLONASS |
| `PCAS12` (standby), `PCAS00` (save), pulse message, message about UTC | not in the document: not used, -ENOTSUP |
| `ESP_INTR_FLAG_IRAM` with levels 2 and 3 | confirmed; the second action handler does not mask level 3. That the levels really nest is to see on the board |
| MCPWM and timer calls of `hal_espressif` | confirmed; the smallest divider of the timers is 2, so actions have steps of 25 ns |

## Deviations from the plan

- No `reset-gpios`, `hwtime` or `pps-channel` property on the receiver node: no board has a confirmed reset pin, and `gnss_feed` takes the clock from the chosen node.
- The receiver driver has a thread of its own. The message parser of Zephyr runs in the system work queue, which must not wait for the receiver.
- The serial buffer is twice the usual size: the test showed that 128 bytes overflow when messages come in one burst.
- The satellite systems cannot be checked by their effect with GGA and RMC messages only.
- The receiver of the Wio Tracker L2 stays disabled, because the direction of its two serial lines is not known. Its application therefore starts the clock but not the time path.
- `oblfw_gnss_feed_restart` also takes the pulse input again, for bench commands that borrow it.
- Test pins are the Grove connector of the Wio Tracker L1 (no soldering) and GPIO 43 and 44 of the T-Beam. The test input takes the place of the radio interrupt pin. The steps of 03-03 are changed accordingly.
- The provisional RAM limit of both Wio images is raised from 19200 to 25600 B by the headroom rule.

## To carry on

- **Crypto library for Bluetooth on the ESP32-S3 (07-01):** Zephyr's Bluetooth host needs a crypto library there, which is not in `west.yml`. The bench program does without encryption. Phase 7 has to add the library, and a new package needs the owner's check first. The nRF52840 does not need it.
- 07-01 also has to fetch the binary Bluetooth libraries in CI. They are only in the bench program now.
- A kernel lock on the ESP32-S3 longer than 5 us makes a send late. 04-01 measures it and may raise `OBLFW_HWTIME_SPIN_US`.
- On the nRF52840 a function as action can be delayed by another interrupt; a pin or a task cannot. Phase 4 uses a pin or a task for the send instant.

## Not shown

- Nothing has run on hardware: capture, actions, receiver commands and sleep.
- The contract test of the clock runs only on native_sim; on a board it needs wires.
- The changed CI workflow input (new tests and boards files) has not run: nothing is pushed.
