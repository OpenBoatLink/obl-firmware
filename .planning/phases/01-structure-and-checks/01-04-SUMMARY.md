---
phase: 01-structure-and-checks
plan: 04
subsystem: infra
tags: [board, esp32-s3, devicetree, zephyr, t-beam-1w, hardware-model-v2]

requires:
  - phase: 01-structure-and-checks
    provides: "plan 01 layout check and folder table; plan 03 board_root in zephyr/module.yml and the obl,board binding"
provides:
  - "boards/lilygo/t_beam_1w: seven-file minimal board, qualifier t_beam_1w/esp32s3/procpu, for the CI build of plan 08"
  - "obl_board node (label obl_board, node name obl-board, compatible obl,board, role-boat only) in the board devicetree"
  - "layout.toml row boards/lilygo/t_beam_1w and regenerated docs/architecture.md"
affects: [01-06, 01-07, 01-08]

actuals:
  tokens: 1100
  tasks: 2
  commits: 2

tech-stack:
  added: []
  patterns:
    - "Board of this repository: vendor folder, board folder, hardware model v2; found through board_root of zephyr/module.yml"
    - "Unconfirmed hardware facts are marked in a comment next to the line they affect; unstated facts are left out"

key-files:
  created:
    - boards/lilygo/t_beam_1w/board.yml
    - boards/lilygo/t_beam_1w/Kconfig.t_beam_1w
    - boards/lilygo/t_beam_1w/Kconfig
    - boards/lilygo/t_beam_1w/t_beam_1w_procpu_defconfig
    - boards/lilygo/t_beam_1w/t_beam_1w_procpu.yaml
    - boards/lilygo/t_beam_1w/board.cmake
    - boards/lilygo/t_beam_1w/t_beam_1w_procpu.dts
  modified:
    - tools/lint/layout.toml
    - docs/architecture.md

key-decisions:
  - "board.cmake includes boards/common/esp32.board.cmake of Zephyr v4.5.1 (HTTP 200); the path boards/espressif/common/esp32.board.cmake named in the research does not exist in v4.5.1 (HTTP 404). No debug-probe lines."
  - "The vendor's stock 16 MB partition file is included only as build plumbing: soc/espressif/common/CMakeLists.txt reads the image offset from zephyr,code-partition (or the label boot_partition when CONFIG_ESP_SIMPLE_BOOT is on); both labels come from that file. BRD-04 replaces it."
  - "LED polarity is taken from the maker's example for this board (LED_ON defined as HIGH for GPIO18); the maker's page alone says only that a high or low level turns the LED on or off"

requirements-completed: []

coverage:
  - id: D1
    description: "The seven board files exist, each with an Apache-2.0 SPDX first line, qualifier t_beam_1w/esp32s3/procpu, SoC selection, console symbols and the common Espressif board include"
    requirement: "STR-05"
    verification:
      - kind: unit
        ref: "Task 1 automated python check, then layout.py and gen_architecture.py --check"
        status: pass
    human_judgment: false
  - id: D2
    description: "The devicetree has the two includes, five chosen entries, 16 MB flash, usb_serial enabled, one obl_board node with role-boat only and none of the Phase 2 parts"
    requirement: "STR-05"
    verification:
      - kind: unit
        ref: "Task 2 automated python check (includes, chosen, obl_board, one role line, flash size, usb_serial, forbidden words, balanced braces)"
        status: pass
    human_judgment: false
  - id: D3
    description: "The board builds on Zephyr v4.5.1 for t_beam_1w/esp32s3/procpu"
    requirement: "STR-05"
    verification: []
    human_judgment: true
    rationale: "No Xtensa toolchain and no v4.5.1 workspace on the developer PC; only the first CI run after the user pushes proves the build (D-06). Open assumptions A4 (console wiring) and A5 (blob need) are decided by that run and by the first hardware check"

duration: 12min
completed: 2026-12-20
status: complete
---

# Phase 1 Plan 04: Minimal T-Beam 1W board Summary

**Seven-file ESP32-S3 board `t_beam_1w/esp32s3/procpu` in hardware model v2: SoC include, 16 MB flash, USB serial console (wiring marked unconfirmed), one LED on GPIO18 and the `obl_board` node with `role-boat` only; checked by text only, the first CI run is the build proof.**

## Performance

- **Duration:** about 12 min
- **Tasks:** 2 of 2
- **Files:** 7 created, 2 modified
- **Commits:** 2 production commits

## Accomplishments

- Six build and configuration files written for this board, modelled on the upstream board `lilygo/tdongle_s3` at Zephyr v4.5.1 (file set and symbol pattern only; text written new, Apache-2.0 SPDX tag, no upstream copyright line).
- Devicetree with the SoC include, the vendor's stock 16 MB partition file (build plumbing), 16 MB flash, USB serial console, LED and the `obl_board` node. No radio, amplifier, positioning receiver, time pulse, power chip, wireless node, external memory node or flash map of its own.
- Layout row `boards/lilygo/t_beam_1w` and the regenerated architecture table, in the first commit.

## Task Commits (branch dev, not pushed)

1. **Task 1: build and configuration files, layout row** - `11a3971`: `boards: add the T-Beam 1W build and configuration files`
2. **Task 2: devicetree** - `c368222`: `boards: add the T-Beam 1W devicetree with console, LED and the obl_board node`

## What the maker document says (T-Beam 1W page in docs/en of the LilyGo-LoRa-Series repository, default branch master)

| Fact | In the document | Used in the board file |
|------|-----------------|------------------------|
| LED | Pin table row "On Board LED: 18". LED description: "IO18 LED, connect to GPIO18, you can turn the LED on or off by writing high or low level." The page does not say which level is on. | `led0` on `&gpio0 18`, active high. Polarity from the maker's example for this board in the same repository: `#define BOARD_LED (18)` and `#define LED_ON HIGH`. Both cited in a comment. |
| Flash | Arduino settings table: Flash Size 16MB (128Mb) | `&flash0` 16 MB |
| USB connector | "Connect the board to the computer USB-C"; "Micro-USB is used for module firmware upgrade"; Arduino table "USB CDC On Boot: Enable". Not stated: how the USB-C connector reaches the SoC (native USB pins or a bridge chip). | Console on `usb_serial` as the upstream model board does; comment says the wiring is unconfirmed until the first hardware check (A4). |
| Pins GPIO43/44 | "Uart1 TX/RX on the external QWIIC socket", free | not used; console is not wired to them |
| PSRAM, flash chip type, other pins | PSRAM is named only as an Arduino option; no size; no flash chip type | nothing written |

The schematic named by the page was not read. Reading it is the way to close A4.

## Labels used and where they are defined (Zephyr v4.5.1, read over the network)

| Label | Defined in |
|-------|------------|
| `sram0`, `flash0`, `usb_serial`, `gpio0` | `dts/xtensa/espressif/esp32s3/esp32s3_common.dtsi` (reached through `esp32s3.dtsi`); `usb_serial` is `status = "disabled"` there, so the board sets it `okay` |
| `slot0_partition`, `boot_partition` | `dts/vendor/espressif/partitions_0x0_amp_16M.dtsi` (included as `<espressif/partitions_0x0_amp_16M.dtsi>`) |
| `led0` | this file (`led0: led_0`, referenced by the `led0` alias) |
| `obl_board` | this file; binding `dts/bindings/board/obl,board.yaml` of plan 03 |
| `GPIO_ACTIVE_HIGH` | `zephyr/dt-bindings/gpio/gpio.h` (included) |

Why the partition include: `soc/espressif/common/CMakeLists.txt` at v4.5.1 sets `image_part_path` from `zephyr,code-partition` (or the `boot_partition` label with CONFIG_ESP_SIMPLE_BOOT) and then calls `dt_reg_addr(image_off PATH ${image_part_path})`; without a partition node the configuration step fails.

## Checks Run

| Check | Result |
|-------|--------|
| Task 1 automated python check (six files, SPDX first lines, identifier, arch, board symbol, SoC, board name and vendor, console symbol, board.cmake include) | pass |
| `python -B tools/lint/gen_architecture.py --check` after each commit | exit 0 |
| `python -B tools/lint/layout.py` after each commit | exit 0 (`layout: ok (12 folders, 33 files)` at the end) |
| `grep -r -n -i -E 'lr2021\|sx126\|gnss\|bluetooth\|wifi\|openocd' boards/lilygo/t_beam_1w` after Task 1 | no hits |
| Task 2 automated python check (SPDX first line, two includes, five chosen entries, obl_board, one role line, 16 MB flash override, usb_serial okay, no forbidden word, balanced braces) | pass |
| `grep -c 'gpio0 18 GPIO_ACTIVE_HIGH'` on the dts | 1; the comment above cites the maker page and example |
| `grep -r -n -E '\b[A-Za-z]:\\|/Users/\|/home/' boards` | no hits |
| `git ls-files boards/lilygo/t_beam_1w` and `git ls-files boards` | exactly the seven files |
| `python -B -m unittest discover -s tests/layout -t tests/layout` | 52 tests, OK |
| Post-commit deletion check, both commits | no deletions |
| `git log` | both commits on `dev`; `origin` unchanged, nothing pushed; `obl-core` untouched |

The board was not built: there is no Xtensa toolchain on the developer PC and no v4.5.1 workspace. All checks are text checks. The first CI run decides assumption A4 (console wiring: a build passes either way, a runtime check needs hardware) and A5 (whether a plain ESP32-S3 build without wireless needs a blob; if so, a CI step, a `THIRD_PARTY.md` row and a licence check go into their own commit, T-04-04).

## Deviations from Plan

**1. [Rule 1 - Bug] Plan check and plan text disagree on naming the maker document's path**
- **Found during:** Task 2
- **Issue:** The plan asks the comment above the LED to cite the maker document and its path. The path `docs/en/t_beam_1w_lr2021/t_beam_1w_lr2021.md` contains the radio part name, and the Task 2 automated check (and its acceptance criterion) rejects that name anywhere in the dts, comments included.
- **Fix:** The comment cites the maker's public repository (LilyGo-LoRa-Series), the T-Beam 1W document under `docs/en`, and the table row and example by name, without the radio part name. The full path is recorded in this SUMMARY.
- **Files modified:** boards/lilygo/t_beam_1w/t_beam_1w_procpu.dts
- **Commit:** c368222

**2. [Rule 1 - Bug] board.cmake path in the research does not exist in v4.5.1**
- **Found during:** Task 1
- **Issue:** Research Pattern 8 names `boards/espressif/common/esp32.board.cmake`; at v4.5.1 that path answers HTTP 404. The plan's own action text and the upstream model board use `boards/common/esp32.board.cmake` (HTTP 200).
- **Fix:** `board.cmake` includes `${ZEPHYR_BASE}/boards/common/esp32.board.cmake`, as the plan's action and the acceptance check (`esp32.board.cmake`) require. Not a change to the plan.
- **Commit:** 11a3971

**3. [Note] Commit attribution line**
The commits end with `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`, the line the session's attribution rule prescribes for the model that did the work. The orchestrator prompt and the plan text name `Claude Opus 5.5`. If the repository wants the other line, it needs a user decision; commits were not rewritten.

**Total deviations:** 2 auto-fixed (2 Rule 1), 1 note. **Impact:** none on scope or on any file list.

## Issues Encountered

None.

## Open Items

- The first CI run on Zephyr v4.5.1 is the build proof for `t_beam_1w/esp32s3/procpu`. Things it can show: a missing blob (A5), a Kconfig or devicetree error in a file that was only read against the upstream model, a need for a partition label not in the vendor file.
- A4: the console wiring of the USB connector is unconfirmed; the board schematic named by the maker page is not read yet.
- `usb_serial` as console and the vendor's partition file are Phase 1 placeholders; BRD-04 (Phase 2) owns both and the real flash map.
- STR-05 stays open: plan 08 declares it too (CI matrix) and finishes it.

## Known Stubs

None.

## Threat Flags

None. Mitigations of the plan's threat model: T-04-01 (LED pin and polarity cited from the maker page and example; nothing else written), T-04-03 (neutrality greps clean), T-04-04 (no wireless node, no blob), T-04-05 (files written new, SPDX tag only). T-04-02 is accepted (console unconfirmed, marked in the file).

## Next Phase Readiness

Ready for plan 01-05. Board identifier for plans 07 and 08: `t_beam_1w/esp32s3/procpu`. Node contract kept: label `obl_board`, node name `obl-board`, compatible `obl,board`, `role-boat;` only.

## Self-Check: PASSED

- Files exist: the seven files under boards/lilygo/t_beam_1w, tools/lint/layout.toml (row present), docs/architecture.md (row present).
- Commits exist on dev: 11a3971, c368222.
- Acceptance criteria of both tasks and the plan-level verification were re-run after the last commit and passed.
