---
phase: 01-structure-and-checks
verified: 2026-12-20T15:00:00Z
status: gaps_found
score: 5/11 must-haves verified
behavior_unverified: 5
overrides_applied: 0
gaps:
  - truth: "F017 requires in every board overlay and board dts a node LABELLED obl_board that uses compatible obl,board (plan 01-06 must-have, layout.toml contract of F017)"
    status: failed
    reason: "F017 also accepts a node whose NAME is obl_board and that has no label. Reproduced on a fixture tree: an overlay with `/ { obl_board { compatible = \"obl,board\"; role-boat; }; };` gives `layout: ok`. The test test_F017_clean_tree_node_name_form asserts that wrong behaviour as correct. All Kconfig defaults that Phase 5 derives from the node use DT_NODELABEL / dt_nodelabel_bool_prop, which find labels only, so such a board would pass the check and silently get every role symbol = n."
    artifacts:
      - path: "tools/lint/layout.py"
        issue: "node_re in the F017 code (review: line 1448) accepts `obl_board {` as well as `obl_board:`"
      - path: "tests/layout/rules/test_F017_board_node.py"
        issue: "test_F017_clean_tree_node_name_form expects expect_clean(); it must expect an F017 finding"
      - path: "tests/layout/_fixtures.py"
        issue: "board_node(label=False) is used as a clean fixture in one test; it should only be the negative fixture"
    missing:
      - "Require the colon after the label in node_re, drop the `{` alternative, and make the test for the name-only form expect `F017 ... board file has no obl_board node`"
deferred: []
behavior_unverified_items:
  - truth: "SC1: one west command sets up the workspace, and CI fails when the manifest drifts"
    test: "Push obl-core dev (the pinned commit exists only on the developer PC), push obl-firmware, let the workflow `ci` run; or run `west init -m <repo> --mr dev ws && cd ws && west update` on a clean machine"
    expected: "west update fetches Zephyr v4.5.1, the five allow-listed modules and obl-core at the pinned hashes; `manifest_check.py --workspace` and `west manifest --validate` pass in job build"
    why_human: "Nothing is pushed (D-06). west.yml has never been read by west: the local ARM build used extra modules instead of a west workspace. The pinned obl-core commit is not on any remote, so west update fails today."
  - truth: "SC2: a deliberate violation is rejected by the layout check in CI"
    test: "After the first push, open the run of job checks"
    expected: "Steps Layout check, Folder table, Manifest check, Setup check and both test suites are green; optionally one throwaway violation commit on dev shows the job red"
    why_human: "The workflow text contains the steps and setup_check.py proves they exist, but no workflow run has ever happened."
  - truth: "SC3: obl-core builds as a Zephyr module inside the firmware on Zephyr v4.5.1"
    test: "First CI run: job zephyr of obl-core and job build of obl-firmware"
    expected: "Both modules accepted, CONFIG_OBL=y, obl_base_version linked, no CMake/Kconfig file needed in the firmware module (assumption A3)"
    why_human: "Only evidence is one local build on Zephyr 4.4.2 for the nRF52840 dev board (recorded in 01-03-SUMMARY.md and DECISIONS.md, commit 696920d in obl-core). There is no local build for v4.5.1, native_sim, the Wio Tracker L1 or the T-Beam 1W."
  - truth: "SC3: the empty application builds in CI for native_sim, the Wio Tracker L1 and the T-Beam 1W on every push to dev and main"
    test: "First CI run: matrix of job build"
    expected: "Three green builds; native_sim prints `oblfw 0.1.0 obl-core 0.7.0 spec 0.7.1`; the overlay file names (A11), the board qualifier spellings and the T-Beam board (usb_serial node, gpio0 status, Espressif blobs) are accepted"
    why_human: "Workflow and board files are checked as text only. Nothing in them has been executed by Zephyr v4.5.1."
  - truth: "SC4: every build prints flash and RAM per board and CI fails when a build is over budget"
    test: "First CI run: step Size check of the two board builds"
    expected: "measure.py reads the real `Memory region` table: names FLASH and RAM on the Wio Tracker L1 and irom0_0_seg, drom0_0_seg, iram0_0_seg, dram0_0_seg on the ESP32-S3 (assumption A6); the T-Beam limits are then re-set by the headroom rule"
    why_human: "The parser is proven only on synthetic logs and on the shape of one Zephyr 4.4.2 log. A wrong ESP32-S3 region name makes the check exit 2 (loud), but that is found only by the first run."
human_verification:
  - test: "Push obl-core dev, then obl-firmware dev, and read the first CI run end to end"
    expected: "Job checks and the three build jobs green; job zephyr of obl-core green; open assumptions A1, A3, A4, A5, A6, A8, A9, A11 each confirmed or fixed forward"
    why_human: "Every success criterion that says `in CI` is unproven until this run. D-06 forbids the push without the user's request."
  - test: "Decide the status words of STR-03, STR-05 and STR-07 (and STR-04 for CI) in REQUIREMENTS.md"
    expected: "They read `Complete` today; honest wording is `locally checked, awaiting first CI run` until the run is green"
    why_human: "A planning decision about how to record unproven requirements."
  - test: "T-Beam 1W hardware: LED on GPIO18 and console over the USB serial port"
    expected: "LED works only if gpio0 is enabled (review IN-09); console wiring is marked unconfirmed in the board file"
    why_human: "No hardware test is part of Phase 1; this is a Phase 2 first-hardware item recorded here so it is not lost."
---

# Phase 1: Structure and checks - Verification Report

**Phase Goal:** A developer can set up the workspace with one command, find every part of the firmware in its folder, and have the layout rules, the size budget and the licences checked automatically from the first commit.
**Verified:** 2026-12-20
**Status:** gaps_found
**Re-verification:** No, initial verification

## Short verdict

The repository side of the goal is achieved and checked locally by me, not taken from the SUMMARY files: the layout check, the folder table, the licence check, the size gate, the manifest text check and the setup check all run, all 530 tests pass (485 layout, 45 size check), and deliberate violations of the roadmap list are rejected with the right rule, file and line.

Two things keep this from `passed`:

1. **One plan must-have fails (CR-01, F017).** It does not break any of the five roadmap success criteria, but it is a real defect, small to fix, and it should be fixed before Phase 2, which builds on the `obl_board` node.
2. **Nothing has ever run in CI, and west has never read `west.yml`.** Every criterion phrased "in CI" and the "one west command" are proven only by workflow text and local runs. They are listed below as present but not proven. Today `west update` would even fail, because the pinned `obl-core` commit (`5109520...`) exists only on the developer PC.

## What was run (all read-only, from the repository root)

| Check | Result |
|-------|--------|
| `python -B tools/lint/layout.py` | `layout: ok (15 folders, 59 files, 1 sources)`, exit 0 |
| `python -B tools/lint/manifest_check.py` | `manifest: ok (2 projects)`, exit 0 |
| `python -B tools/lint/setup_check.py` | `setup: ok`, exit 0 |
| `python -B tools/lint/gen_architecture.py --check` | exit 0 |
| `python -B -m unittest discover -s tests/layout -t tests/layout` | 485 tests, OK (122 s) |
| `python -B -m unittest discover -s tools/footprint -t tools/footprint` | 45 tests, OK |
| `python -B tools/lint/layout.py --list-rules` | F000 and F001 to F017; 17 `test_F0xx_*.py` files plus `__init__.py` in `tests/layout/rules` |
| `git status` afterwards | no tracked change; only the untracked `.planning/milestone.lock` that was there before |

Note: the real tree holds one source file (`app/src/main.c`). Rules F001 to F008, F010 to F014 therefore pass almost vacuously on the real tree; what proves them are the fixture trees. I did not rely on the test files alone and ran my own violations (next section).

### Deliberate violations, run by me on temporary fixture trees outside the repository

Each tree was the clean fixture tree of `tests/layout/_fixtures.py` with one change. All exited 1 with the named rule, file and line.

| Violation | Result |
|-----------|--------|
| `lib` file includes `<oblfw/svc_a.h>` (wrong direction) | `F001 lib/frame/frame.c:3: lib_frame must not include svc_a` |
| board name `t_beam_1w` in a service | `F002 subsys/svc_a/svc_a.c:3` and `:4` |
| `#ifdef CONFIG_BOARD_T_BEAM_1W` in a service | `F003 ...:3` |
| `#if defined(CONFIG_OBLFW_ROLE_X)` in a service | `F004 ...:3` |
| role includes the driver header `<oblfw/radio.h>` | `F007 roles/x/role_x.c:4` |
| `malloc(4)` in a service | `F012 ...:3: heap call malloc` |
| `lib` file includes `<zephyr/kernel.h>` | `F005 lib/frame/frame.c:2` |
| service includes `<obl/base.h>` | `F006 ...:3` |
| quoted include that leaves its folder | `F008 ...:2` |
| 21 source files in one folder | `F014 tools/lint: 21 source files, at most 20 allowed` |
| folder with a file but not in `layout.toml` | `F009 newdir: folder holds files but is not listed` |
| own source file without SPDX tag | `F016 ...: no SPDX-License-Identifier in the first 5 lines` |
| third-party file tagged `GPL-2.0-only` | `F016 ...: GPL-2.0-only is a copyleft licence, refused` |
| overlay with no `obl_board` node | `F017 ...: board file has no obl_board node` |

Size gate, run on synthetic logs against the real `budgets.toml`: 600000 B flash on `wio_tracker_l1/nrf52840` passes (exit 0); 700000 B fails with `B001 ... exceeds the limit 655360 B by 44640 B` (exit 1).

## Goal Achievement

### Observable Truths

Roadmap success criteria first (the contract), split where one criterion has a local part and a CI part. Plan-level truths follow.

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | SC1 (pins): `west.yml` pins Zephyr v4.5.1 and `obl-core` to exact versions, and a drift check refuses anything else | VERIFIED (locally) | `west.yml`: Zephyr by peeled commit `4e66dbff...` with comment `# v4.5.1`, `obl-core` by 40-hex commit, five-name allow-list, no branch or tag name, no `path-allowlist`. `manifest_check.py` exits 0 on it; its tests cover 39/41 digits, uppercase, branch, tag, empty file, and layer B on temporary git repositories. |
| 2 | SC1 (setup and CI gate): one `west` command sets up the workspace; CI fails when the manifest drifts | PRESENT_BEHAVIOR_UNVERIFIED | README block `west init -m ... --mr dev ws` / `west update` and CI steps exist and `setup_check.py` keeps them equal. West has never parsed this manifest (assumptions A1, A8). The `obl-core` pin is not on any remote (`git branch -r --contains` prints nothing; obl-core dev is 15 commits ahead of `origin/dev`), so `west update` fails until the user pushes. |
| 3 | SC2 (PC): a board name in shared code, an include in the wrong direction, a role that touches a driver, an `#ifdef` on a role, a heap call are each rejected on the PC, and each rule has a test file | VERIFIED | My own violations above; `test_coverage.py` ties `--list-rules` to the 17 test files; 485 tests pass. Warnings WR-03 to WR-05 below limit how complete the heap, architecture-symbol and header lists are. |
| 4 | SC2 (CI): the same rejection happens in CI | PRESENT_BEHAVIOR_UNVERIFIED | `ci.yml` job `checks` runs layout check, generator `--check`, manifest check, setup check and both test suites; `setup_check.py` checks that `needs: checks` is on the build job. Never run. |
| 5 | SC3 (module): `obl-core` builds as a Zephyr module inside the firmware (STR-07) | PRESENT_BEHAVIOR_UNVERIFIED | `zephyr/module.yml` (depends on `obl-core`, `board_root`, `dts_root`), `app/prj.conf` `CONFIG_OBL=y`, `app/src/main.c` calls `obl_base_version()`. Behavioural evidence is only one local build on Zephyr 4.4.2 for `nrf52840dk/nrf52840` (01-03-SUMMARY.md, DECISIONS.md "First builds"), which I could not repeat because no build output is kept. The obl-core job `zephyr` on v4.5.1 has not run. |
| 6 | SC3 (CI builds): the empty application builds in CI on every push to `dev` and `main` for `native_sim`, the Wio Tracker L1 and the T-Beam 1W; the RAK4631 is named and switched off | PRESENT_BEHAVIOR_UNVERIFIED | Workflow triggers on push to `dev`/`main`; matrix has the three exact qualifiers `native_sim/native/64`, `wio_tracker_l1/nrf52840`, `t_beam_1w/esp32s3/procpu`; RAK4631 is a comment line `# - { board: rak4631/nrf52840 ... }` (D-08). No build for these targets on v4.5.1 exists locally. The matrix half (RAK4631 named, off) is verified as text. |
| 7 | SC4 (gate logic): a build over its budget fails the size check | VERIFIED | My synthetic logs (above): under limit exit 0, over limit `B001` exit 1; tests cover equal-to-limit, one byte over, unit conversion, missing region, zero limit, empty log, no table (all exit 2, never a pass). Limits carry reasons; the Wio flash limit is 655360 B with the D-10 reason; ESP32-S3 limits are marked provisional. |
| 8 | SC4 (every build, in CI): every build prints flash and RAM per board and per set of roles, and CI fails over budget | PRESENT_BEHAVIOR_UNVERIFIED | Step `Size check` follows each board build; `native_sim` prints its executable size instead. Only the base role set exists (D-10: role sets come with the roles in Phase 5). The ESP32-S3 region names are an unconfirmed assumption (A6). |
| 9 | SC5: SPDX tag on every source file, third-party in `third_party/` and listed in `THIRD_PARTY.md`, copyleft refused, every folder has a one-line purpose, at most 20 files | VERIFIED | F016 and F014 proven by my fixtures; `THIRD_PARTY.md` has the 7 rows (zephyr, cmsis_6, hal_nordic, hal_espressif, hal_xtensa, picolibc, obl-core) and F016 reads the part names from `west.yml`; no `third_party/` folder exists (none needed); `docs/architecture.md` table is generated from `layout.toml` purposes, 15 folders, `--check` exits 0. |
| 10 | Plan-level truths (D-09 to D-14, STR-01): placeholders removed, folders listed both ways (F009), `VERSION` 0.1.0 and `CHANGELOG.md` heading, minimal T-Beam board of exactly 7 files with no radio, amplifier, GNSS, power chip or flash map of its own, `obl_board` binding and overlays, results recorded in `DECISIONS.md`, nothing pushed, neutral content | VERIFIED | File listing shows none of the old placeholder folders; `boards/lilygo/t_beam_1w` holds 7 files; its `.dts` carries only chip include, 16 MB flash, USB serial console (marked unconfirmed), LED GPIO18 (cited), `obl_board` with `role-boat`. `.gitignore` has the build/test output folders. Only branches `dev` and `main`, no worktree. `origin/dev` is 55 commits behind local `dev` (D-06 honoured). No local path, user name or other tracker name found by grep in tracked files outside `.planning`; the only hits in `.planning` are the word PlatformIO in planning prose. |
| 11 | Plan 01-06 truth: F017 requires a node labelled `obl_board` with compatible `obl,board` in every board overlay and board dts | FAILED | CR-01 reproduced: a node named `obl_board` without label gives `layout: ok`. See Gaps. |

**Score:** 5/11 truths verified (5 present but not behaviourally proven, 1 failed).

### Is CR-01 a blocker for the phase?

Decision: **it breaks a plan must-have (01-06, truth on F017 and the written contract in `tools/lint/layout.toml`), it breaks no roadmap success criterion, and nothing in Phase 1 uses the label yet.** The real tree is compliant (both overlays and the T-Beam board write `obl_board: obl-board {`), F017 still fires when the node is missing, and the five violations named in success criterion 2 are all caught. The damage is in the future: Phase 5 derives role symbols with `DT_NODELABEL(obl_board)`, so a board written in the accepted-but-wrong form would build with every role off and no warning. Because it is a failed must-have it makes the status `gaps_found`; because it is a regex and one test, it belongs in the same fix pass as the other review findings, before Phase 2 starts (BRD-05 puts abilities and roles on that node).

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `west.yml` | exact pins, allow-list | VERIFIED | read and checked by `manifest_check.py`; not yet read by west |
| `zephyr/module.yml` | module description | VERIFIED (text) | `board_root: .`, `dts_root: .`, depends on `obl-core`; no `cmake`/`kconfig` key (A3 unproven on 4.5.1) |
| `app/` (`CMakeLists.txt`, `prj.conf`, `VERSION`, `src/main.c`, two overlays) | empty application | VERIFIED (text), build unproven on 4.5.1 | `main.c` prints versions only; no stub |
| `dts/bindings/board/obl,board.yaml`, `vendor-prefixes.txt` | board binding | VERIFIED | five role booleans |
| `boards/lilygo/t_beam_1w/` (7 files) | minimal board | VERIFIED (text) | build unproven |
| `tools/lint/layout.py`, `layout.toml`, 17 rule tests | layout check | VERIFIED with CR-01 and warnings | 1644 lines, fails closed with exit 2 |
| `tools/lint/gen_architecture.py`, `docs/architecture.md` | generated table | VERIFIED | `--check` exit 0 |
| `tools/footprint/measure.py`, `budgets.toml`, `test_measure.py` | size gate | VERIFIED | my synthetic runs |
| `tools/lint/manifest_check.py` | drift check | VERIFIED | layer B proven with temporary git repositories only |
| `tools/lint/setup_check.py` | README/CI/container equality | VERIFIED | exit 0 |
| `.github/workflows/ci.yml`, `.devcontainer/devcontainer.json` | CI and container | PRESENT, never run | actions pinned by commit, image pinned by digest, `contents: read` |
| `THIRD_PARTY.md`, `CHANGELOG.md`, `README.md` | lists and setup | VERIFIED | |
| `.planning/DECISIONS.md` first-build section | results recorded | VERIFIED | says plainly that nothing ran on v4.5.1 |

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `ci.yml` | `measure.py` | step `Size check` after each board build | WIRED (text) | |
| `ci.yml` | `manifest_check.py` | text layer in `checks`, workspace layer after `west update` | WIRED (text) | |
| `setup_check.py` | `budgets.toml` | matrix boards equal budget keys plus `native_sim` | WIRED | exit 0 on the real files |
| `west.yml` obl-core pin | obl-core commit | local checkout has it (`git cat-file -t` = commit) | WIRED locally, NOT on any remote | CI cannot fetch it yet |
| `zephyr/module.yml` | `dts/bindings`, `boards/` | `dts_root`, `board_root` | WIRED (text) | CMake warning about `board_root` without `boards/` was cleared by plan 04 per summary |
| `gen_architecture.py` | `layout.toml` | purposes | WIRED | `--check` exit 0 |

### Data-Flow Trace (Level 4)

Not applicable: no component renders dynamic data. The one runtime value is `obl_base_version()` printed by `main.c`; its end-to-end link (core library to printed line) is proven only by the never-run `native_sim` step and by the one 4.4.2 local build.

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| layout check on real tree | `python -B tools/lint/layout.py` | `layout: ok` | PASS |
| violations rejected | 13 fixture runs (table above) | exit 1 with right rule and line | PASS |
| size gate | `measure.py --log ... --board wio_tracker_l1/nrf52840` with 600000 B and 700000 B | exit 0 / exit 1 (B001) | PASS |
| generator staleness | `gen_architecture.py --check` | exit 0 | PASS |
| F017 label | overlay with name-only node | `layout: ok` (should fail) | FAIL (CR-01) |
| F012 on Zephyr heap API | `k_aligned_alloc(4,8)` in a service | `layout: ok` | WARNING (WR-03 confirmed) |
| F003 on architecture symbol | `CONFIG_ARM` in a service | no finding (`CONFIG_SOC_NRF52840` is found) | WARNING (WR-04 confirmed) |

### Probe Execution

SKIPPED: the phase declares no `probe-*.sh`; the `tools/lint` scripts and test suites above are its runnable checks.

### Requirements Coverage

All seven IDs of the phase are claimed by at least one plan, and none is orphaned (REQUIREMENTS.md maps STR-01 to STR-07 to Phase 1 and no other ID to it; STR-08 is Phase 11).

| Requirement | Source plans | Description | Status | Evidence |
|-------------|--------------|-------------|--------|----------|
| STR-01 | 01-01, 01-06 | every part in a folder, purpose in the architecture file, at most 20 files | SATISFIED | truths 9, 10 |
| STR-02 | 01-01, 01-05, 01-06 | breaking commit rejected on PC and in CI | PARTIAL | PC proven; CI unproven; F017 label gap (CR-01); list gaps WR-03 to WR-05 |
| STR-03 | 01-03, 01-07, 01-08 | one west command, exact pins, CI fails on drift | NEEDS FIRST CI RUN | pins and drift logic verified; west and CI never ran |
| STR-04 | 01-07, 01-08 | every build reports flash and RAM, CI fails over budget | SATISFIED locally, CI step unproven | truths 7, 8 |
| STR-05 | 01-04, 01-08 | every board and `native_sim` builds in CI on push | NEEDS FIRST CI RUN | truth 6 |
| STR-06 | 01-03, 01-06 | SPDX tag, `third_party/`, `THIRD_PARTY.md`, copyleft refused | SATISFIED | truth 9 |
| STR-07 | 01-02, 01-03 | `obl-core` builds as a Zephyr module | NEEDS FIRST CI RUN | one local build on 4.4.2 only |

`REQUIREMENTS.md` and its traceability table currently show STR-01 to STR-07 as complete. For STR-03, STR-05 and STR-07 (and the CI half of STR-02 and STR-04) that is ahead of the evidence.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| (repository outside `.planning`) | - | TBD, FIXME, XXX, TODO, HACK | none found | the debt-marker gate is clear |
| `tools/lint/layout.py` | ~1448 | F017 regex accepts name-only node | BLOCKER (failed must-have, CR-01) | see Gaps |
| `tools/lint/layout.py` | 326-343 | unknown keys in settings tables ignored (WR-01) | WARNING | a typo in `layout.toml` can loosen a rule silently |
| `tools/lint/layout.py` | 667-691 | west.yml line reader drops some valid allow-list styles (WR-02) | WARNING | covered in CI by the stricter `manifest_check.py` |
| `tools/lint/layout.py`, `layout.toml` | 90-91 | heap list lacks `k_aligned_alloc`, `k_realloc`, `sys_heap_*`, `posix_memalign`, `strdup` (WR-03, confirmed by me for `k_aligned_alloc`) | WARNING | roadmap SC2 names "a heap call"; the common calls are caught, the rest of Zephyr's heap API is not |
| `tools/lint/layout.py`, `layout.toml` | 93, 101 | F003 prefixes miss `CONFIG_ARM`, `CONFIG_XTENSA`, `CONFIG_CPU_CORTEX_*` (WR-04, confirmed by me) | WARNING | the "architecture" half of the written code rule is not enforced |
| `tools/lint/layout.py`, `layout.toml` | 86, 88 | F005 knows three Zephyr header prefixes (WR-05) | WARNING | `esp_*`, `soc/`, `nrf*.h`, `autoconf.h` slip into plain C |
| `tools/lint/layout.py` | 555-625, 1616-1640 | pathological SPDX expression raises `RecursionError`, traceback, exit 1 (WR-06, not re-run by me) | WARNING | exit 1 means "findings"; still fails CI, but is a tool bug |
| `.devcontainer/devcontainer.json` | 7, 9 | `safe.directory '*'` and a parent-folder mount (IN-04) | INFO | local developer convenience only |
| `boards/lilygo/t_beam_1w/t_beam_1w_procpu.dts` | 56-60, 76-78 | `gpio0` not enabled; LED may not work (IN-09) | INFO | build is unaffected; found at first hardware test |
| `tools/footprint/measure.py` | 58-59, 84-98 | stops at first unreadable row; reads last table (IN-01, IN-02) | INFO | IN-02 must be handled before Phase 2 builds MCUboot in the same log |

The other review findings (IN-03, IN-05 to IN-08) are documentation and test-quality notes and do not affect any must-have.

### Human Verification Required

#### 1. First CI run

**Test:** The user pushes `obl-core` `dev` (the pin must be fetchable), then `obl-firmware` `dev`, and reads the workflow run.
**Expected:** Job `checks` and the three board builds are green; job `zephyr` of `obl-core` is green; the open assumptions (A1 `west.yml` without version key, A3 module without CMake/Kconfig files, A4/A5 T-Beam board, A6 ESP32-S3 region names, A8 allow-list complete, A9 `native_sim` links, A11 overlay file names) are each confirmed or fixed forward.
**Why human:** D-06 forbids a push without the user's request; the result needs a real runner and the Zephyr container.

#### 2. How to word the not-yet-proven requirements

**Test:** Decide whether STR-03, STR-05 and STR-07 stay `Complete` in REQUIREMENTS.md and ROADMAP.md.
**Expected:** `locally checked, awaiting first CI run` until the run is green.
**Why human:** Planning wording, not code.

#### 3. T-Beam 1W first hardware check

**Test:** Flash the minimal board when it is first used (Phase 2).
**Expected:** Console on the USB serial port and the GPIO18 LED work (needs `gpio0` enabled, IN-09).
**Why human:** Needs hardware; the board file marks the console wiring as unconfirmed.

### Needs first CI run (summary list)

Proven locally: layout rules and their tests, generated folder table, manifest text check, setup check, size-gate logic, licence and SPDX checks, folder and file-count rules, board binding in text, minimal T-Beam files in text, pins as text.

Wait for the first CI run (not passed, not failed): `west init`/`west update` on `west.yml`; the `obl-core` pin being fetchable; manifest workspace layer and `west manifest --validate`; `obl-core` as a module on v4.5.1; builds for `native_sim`, the Wio Tracker L1, the T-Beam 1W; the `native_sim` version line; real size-check logs and ESP32-S3 region names; the Zephyr container, its Python version and SDK path; the obl-core `zephyr` job.

### Note for the Phase 2 decision (amendments)

Since the pinned `obl-core` commit, `obl-core` `dev` has five more commits (docs and notes of the v0.7.1 amendments). I compared them with the pin: they change no file under `zephyr/`, `include/` or `.github/`, only documentation and a comment line in `tests/consumers/zephyr/`. Nothing in them requires a change in Phase 1; the pin may stay where it is until the user wants it moved (its own commit, with the reason, D-02).

### Gaps Summary

One failed must-have (CR-01, F017 accepts a node without the label) with a two-line fix and one test change; it does not endanger the five roadmap criteria but should be closed before Phase 2. Six review warnings (WR-01 to WR-06) are confirmed or plausible and weaken, but do not negate, rules named in the roadmap (heap calls, board and architecture symbols, plain-C headers); fix them in the same pass. The larger open item is not a defect: the CI-dependent criteria and the "one west command" cannot be called passed until the user pushes both repositories and the first run is read.

---

_Verified: 2026-12-20_
_Verifier: Claude (gsd-verifier)_
