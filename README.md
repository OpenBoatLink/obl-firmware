# obl-firmware

Multi-board embedded firmware for [OpenBoatLink (OBL)](https://github.com/OpenBoatLink/OpenBoatLink).

## Target Boards

| Board Folder | Hardware | MCU | Radio | Display |
| :--- | :--- | :--- | :--- | :--- |
| `boards/lilygo_t_beam_1w_lr2021/` | LilyGo T-Beam 1W LR2021 | ESP32-S3 | LR2021 + PA | SH1106 OLED |
| `boards/seeed_wio_tracker_l1_oled/` | Seeed Wio Tracker L1 (OLED) | nRF52840 | SX1262 | 1.3" OLED |
| `boards/seeed_wio_tracker_l1_eink/` | Seeed Wio Tracker L1 (E-Paper) | nRF52840 | SX1262 | 2.13" E-Ink |

## Structure

- `lib/` — `obl-core` dependency (pinned release / submodule).
- `src/app/` — Shared OBL application loop.
- `drivers/radio/` — Transceiver adapters (`sx126x/`, `lr11xx/`, `lr2021/`, `mock/`).
- `drivers/gnss/` — GNSS NMEA/UBX + PPS capture drivers.
- `drivers/display/` — Display controller drivers (`sh1106/`, `ssd1680/`, `none/`).
- `boards/` — Per-board pinouts and `board.ini` target configs (selected automatically via `extra_configs`).
- `.planning/` — GSD planning workspace.

## License

Apache License 2.0 (see `LICENSE`).
