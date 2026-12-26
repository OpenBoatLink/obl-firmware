# Third-party parts

This file lists every west project of `west.yml` and every Zephyr module that
its name allow-list lets in. Code that is copied into this repository lives
only in `third_party/`, unchanged and with its own licence; no such folder
exists yet. Code under a copyleft licence is never copied in.

The licences below were read from the source repositories at the pinned
revisions (20 December 2026; `mcuboot` and `zcbor` 25 December 2026), not
recalled. The modules are fetched by
`west update` at the revisions that Zephyr v4.5.1 pins for them.

| Part | Version | Licence | Source | How it comes in |
| --- | --- | --- | --- | --- |
| `zephyr` | v4.5.1 (commit 4e66dbffab0d) | Apache-2.0 | https://github.com/zephyrproject-rtos/zephyr | west project |
| `cmsis_6` | as pinned by Zephyr v4.5.1 (1c1840af7a7e) | Apache-2.0 | https://github.com/zephyrproject-rtos/CMSIS_6 | name allow-list of the zephyr project |
| `hal_nordic` | as pinned by Zephyr v4.5.1 (c708b9fe1b7a) | BSD-3-Clause AND Apache-2.0 | https://github.com/zephyrproject-rtos/hal_nordic | name allow-list of the zephyr project |
| `hal_espressif` | as pinned by Zephyr v4.5.1 (cc81db002332) | Apache-2.0 | https://github.com/zephyrproject-rtos/hal_espressif | name allow-list of the zephyr project |
| `hal_xtensa` | as pinned by Zephyr v4.5.1 (60224c27bed1) | MIT | https://github.com/zephyrproject-rtos/hal_xtensa | name allow-list of the zephyr project |
| `picolibc` | as pinned by Zephyr v4.5.1 (01254932e8e8) | BSD-3-Clause AND BSD-2-Clause AND LicenseRef-picolibc-other-permissive | https://github.com/zephyrproject-rtos/picolibc | name allow-list of the zephyr project |
| `mcuboot` | as pinned by Zephyr v4.5.1 (d7a6b3d9f4e3) | Apache-2.0 AND BSD-3-Clause | https://github.com/zephyrproject-rtos/mcuboot | name allow-list of the zephyr project |
| `zcbor` | as pinned by Zephyr v4.5.1 (9164bd18dcd8) | Apache-2.0 | https://github.com/zephyrproject-rtos/zcbor | name allow-list of the zephyr project |
| `obl-core` | 0.7.0 (commit 708f5b2a1012) | Apache-2.0 | https://github.com/OpenBoatLink/obl-core | west project |

## Notes on single parts

- `zephyr`, `cmsis_6`: the `LICENSE` file of each repository is the Apache
  License 2.0, and the license API of the hosting service reports Apache-2.0.
- `hal_nordic`: the drivers of nrfx and of the 802.15.4 driver carry
  BSD-3-Clause style notices, and nrfs carries Apache-2.0 tags. The hosting
  service reports no licence for the repository as a whole, so the files were
  read. The module also describes binary blobs for one other chip family
  (nRF54H20) under a Nordic licence that restricts use to Nordic chips. Those
  blobs are not fetched in Phase 1 and are not listed as a part.
- `hal_espressif`: Apache-2.0 for the source and the blob licence text. The
  application uses no binary blob yet. The bench program `tests/hil/time` needs
  them on the ESP32-S3 for Bluetooth: `west blobs fetch hal_espressif` gets the
  files that the pinned module lists with their checksums, under the same
  licence. Zephyr wants all of them; the image links those of the ESP32-S3
  (`btdm_app`, `btbb`, `phy`, `coexist`, `core`, `net80211`, `espnow`, `pp`).
  They are never committed.
- `hal_xtensa`: the `LICENSE` file is a permissive MIT-style grant by the
  copyright holders named in it.
- `picolibc`: the hosting service reports "other" because the repository joins
  many permissive licences of its C library sources (BSD-3-Clause,
  BSD-2-Clause and a long tail of other permissive notices). Its copyright
  file also names two items that are not part of the library: a test source
  file (GPL-2.0-or-later) and a helper script (AGPL-3.0-or-later). Neither is
  compiled into any firmware image, and neither is copied into this
  repository. The licence column therefore lists the library licences only.
- `mcuboot`: the `LICENSE` file is the Apache License 2.0. The bootloader checks
  signatures with its own copy of TinyCrypt, which is BSD-3-Clause; its other
  bundled libraries are not built. `sysbuild/mcuboot/prj.conf` in this
  repository starts with the settings file of MCUboot at the pinned commit.
- `zcbor`: the `LICENSE` file is the Apache License 2.0. Used only by the
  recovery over USB of MCUboot.
- `obl-core`: the `LICENSE` file of `obl-core` is the Apache License 2.0; its
  files carry no per-file tag.
