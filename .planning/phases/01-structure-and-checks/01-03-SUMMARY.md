---
phase: 01-structure-and-checks
plan: 03
subsystem: infra
tags: [west, zephyr-module, devicetree, obl-core, third-party, nrf52840]

requires:
  - phase: 01-structure-and-checks
    provides: "plan 01 layout check and folder table; plan 02 obl-core tip (the pin)"
provides:
  - "west.yml: Zephyr v4.5.1 and obl-core pinned by full commit hash, Zephyr limited by a five-name allow-list"
  - "zephyr/module.yml: this repository as a Zephyr module that depends on obl-core, board_root and dts_root at the repository root"
  - "THIRD_PARTY.md: one row per west project and allow-listed Zephyr module with a licence read from the source"
  - "app/: empty application (CONFIG_OBL=y, version 0.1.0) that prints oblfw <fw> obl-core <lib> spec 0.7.1"
  - "dts/bindings: obl,board binding (five role properties) and vendor prefix obl"
  - "app/boards: obl_board node for native_sim/native/64 (five roles) and the Wio Tracker L1 (role-boat)"
affects: [01-04, 01-05, 01-06, 01-07, 01-08]

actuals:
  tokens: 2300
  tasks: 3
  commits: 4

tech-stack:
  added: []
  patterns:
    - "Manifest with only fixed line shapes (comments, projects, revision of 40 hex with an optional trailing comment, name-allowlist, self path)"
    - "Board node as label obl_board, node name obl-board, compatible obl,board, one boolean property per role"
    - "Module description without cmake or kconfig keys when nothing needs them"

key-files:
  created:
    - west.yml
    - zephyr/module.yml
    - THIRD_PARTY.md
    - CHANGELOG.md
    - app/CMakeLists.txt
    - app/prj.conf
    - app/VERSION
    - app/src/main.c
    - app/boards/native_sim_native_64.overlay
    - app/boards/wio_tracker_l1_nrf52840.overlay
    - dts/bindings/vendor-prefixes.txt
    - dts/bindings/board/obl,board.yaml
  modified:
    - tools/lint/layout.toml
    - docs/architecture.md

key-decisions:
  - "picolibc row lists the library licences only (BSD-3-Clause AND BSD-2-Clause AND LicenseRef-picolibc-other-permissive); its copyright file also names a test source (GPL-2.0-or-later) and a helper script (AGPL-3.0-or-later) that are not part of the library, not built and not copied; written in the notes under the table, kept out of the licence column so the copyleft check of plan 06 does not refuse a part that is not copyleft"
  - "hal_nordic row is BSD-3-Clause AND Apache-2.0 (nrfx and the 802.15.4 driver, nrfs); the Nordic-only blob licence of the nRF54H20 blobs is stated in the notes, those blobs are not fetched"
  - "GOOD_FOLDERS of the layout test fixtures was not changed: the new folders belong to the real tree, the fixture tree is its own clean tree and all 52 tests pass"

requirements-completed: [STR-03, STR-06, STR-07]

coverage:
  - id: D1
    description: "west.yml pins Zephyr to the peeled v4.5.1 commit and obl-core to the plan 02 pin, with the five-name allow-list and no branch, tag name, path-allowlist, group-filter or version key"
    requirement: "STR-03"
    verification:
      - kind: unit
        ref: "Task 1 automated python check (revisions, pin equal to the plan 02 record, git cat-file in obl-core, allow-list order, forbidden keys, THIRD_PARTY rows, module.yml keys)"
        status: pass
    human_judgment: false
  - id: D2
    description: "THIRD_PARTY.md has a row for each of the seven parts with a licence read from the source and none copyleft-only"
    requirement: "STR-06"
    verification:
      - kind: unit
        ref: "Task 1 python check (row names); licence reads by gh api and raw file text, listed below"
        status: pass
    human_judgment: false
  - id: D3
    description: "The application builds against obl-core through its module on Zephyr 4.4.2 for nrf52840dk/nrf52840: both modules accepted, binding found, obl_base_version linked"
    requirement: "STR-07"
    verification:
      - kind: integration
        ref: "required local build and the artefact check at the end of the Task 3 verify command"
        status: pass
    human_judgment: false
  - id: D4
    description: "The same wiring builds on Zephyr v4.5.1 for native_sim, the Wio Tracker L1 and the T-Beam 1W"
    requirement: "STR-07"
    verification: []
    human_judgment: true
    rationale: "No v4.5.1 or native_sim build can run on the developer PC; only the first CI run after the user pushes obl-firmware and obl-core proves it (D-06)"
  - id: D5
    description: "The pin can be fetched by CI"
    requirement: "STR-03"
    verification: []
    human_judgment: true
    rationale: "The obl-core commit exists only on the developer PC until the user pushes obl-core dev; the first CI run fails at west update until then"

duration: 15min
completed: 2026-12-20
status: complete
---

# Phase 1 Plan 03: Manifest, module, empty application and board binding Summary

**West manifest with Zephyr v4.5.1 (peeled commit) and obl-core pinned by full hash, the repository as a Zephyr module, an empty application that prints `oblfw <fw> obl-core <lib> spec 0.7.1`, the `obl,board` binding with two overlays, and a licence list; the module wiring built locally on Zephyr 4.4.2 for an ARM board with both modules accepted and the binding found.**

## Performance

- **Duration:** about 15 min (the local build took about 3 min of it)
- **Tasks:** 3 of 3
- **Files:** 12 created, 2 modified
- **Commits:** 4 (Task 1 has two)

## obl-core pin in west.yml

51095200887d310c56d6e58769d275778e7c513e

Subject of that commit: `docs: Zephyr module notes and change log say it builds`

Equal to the hash under "obl-core pin for plan 03" in `01-02-SUMMARY.md`, and equal to the local `dev` tip of `obl-core` when this plan ran. The working tree of `obl-core` held no tracked change. Zephyr: `git ls-remote ... 'refs/tags/v4.5.1^{}'` printed `4e66dbffab0d56bca34990519c5d1cdcc98dcf36`, the same as the revision line.

## Accomplishments

- `west.yml` in the fixed line shapes: Zephyr by peeled commit with the trailing comment `# v4.5.1`, `name-allowlist` with `cmsis_6`, `hal_nordic`, `hal_espressif`, `hal_xtensa`, `picolibc`; `obl-core` by commit at path `modules/lib/obl-core`; `self` path `obl-firmware`. No `version`, `path-allowlist` or `group-filter` key. The header comment gives the reason for each pin (D-02).
- `zephyr/module.yml` with `name: obl-firmware`, `build.depends: obl-core`, `board_root: .`, `dts_root: .`, and no `cmake` or `kconfig` key (assumption A3 is written into the file as a comment).
- `THIRD_PARTY.md` with seven rows and notes; `CHANGELOG.md` with `0.1.0 (not released)`.
- `app/`: four files. The program prints `oblfw 0.1.0 obl-core 0.7.0 spec 0.7.1` (format checked against the regular expression of plan 08 with sample values 0.1.0, 0.7.0, 0.7.1).
- `dts/bindings/`: vendor prefix `obl<TAB>OpenBoatLink`, binding with the five role properties; two overlays define the `obl_board` node.
- Six folder rows added to `layout.toml` (`zephyr`, `app`, `app/src`, `app/boards`, `dts/bindings`, `dts/bindings/board`), `docs/architecture.md` regenerated in each commit.

## Task Commits (branch dev, not pushed)

1. **Task 1a: manifest and module description** - `ffd73ce` (build): `build: pin Zephyr v4.5.1 and obl-core in the west manifest`
2. **Task 1b: third-party list and change log** - `272f82d` (docs): `docs: list third-party parts and start the change log`
3. **Task 2: empty application** - `ed888ca` (app): `app: add the empty application that prints its versions`
4. **Task 3: binding, prefix, overlays** - `95087b9` (dts): `dts: add the board binding, the vendor prefix and the first overlays`

## Licence reads (gh api repos/<owner>/<repo>/license, then source files at the pinned revision)

| Part | Result |
|------|--------|
| zephyr | spdx_id Apache-2.0 |
| cmsis_6 (repository CMSIS_6) | spdx_id Apache-2.0 |
| hal_nordic | API answered 404 (no top-level licence file). Read the files: nrfx and the 802.15.4 driver BSD-3-Clause style, nrfs Apache-2.0 tags; `zephyr/LICENSE.txt` is a Nordic-only licence for the binary blobs of the module (nRF54H20), not fetched |
| hal_espressif | spdx_id Apache-2.0 (`LICENSES/` holds only Apache-2.0; blob licence text is Apache-2.0) |
| hal_xtensa | spdx_id MIT |
| picolibc | spdx_id NOASSERTION; read `COPYING.picolibc`: BSD-3-Clause, BSD-2-Clause and other permissive notices for the library; GPL-2.0-or-later only for a test source and AGPL-3.0 only for a helper script, neither built nor copied |
| obl-core | public API gave no licence id; read `LICENSE`: Apache License 2.0 |

No part is copyleft-only.

## Checks Run

| Check | Result |
|-------|--------|
| Task 1 automated python check (two revisions, pin equal to the plan 02 record, `git cat-file -e` in obl-core, trailing comment, allow-list order, no forbidden key, seven THIRD_PARTY rows, module.yml keys) | pass |
| `git ls-remote` peel of v4.5.1 | `4e66dbffab0d...`, equal to west.yml |
| `grep -c '0.1.0 (not released)' CHANGELOG.md` | 1 |
| neutrality grep (drive letters, `/Users/`, `/home/`) over west.yml, zephyr, THIRD_PARTY.md, CHANGELOG.md, app, dts | no hits |
| Task 2 automated python check (SPDX first line, three includes, format string, `OBLFW_SPEC_VERSION` 0.7.1 with D-01, no `#if`, four assignments in VERSION, `CONFIG_OBL=y`, CMake project and source) | pass |
| output line pattern `^oblfw [0-9]+\.[0-9]+\.[0-9]+ obl-core [0-9]+\.[0-9]+\.[0-9]+ spec 0\.7\.1$` with sample values | pass |
| `git ls-files app dts` | exactly the eight files the plan lists |
| Task 3 static python check (prefix line, binding, both overlays, role line counts 5 and 1) | pass |
| `python -B tools/lint/layout.py` after each commit | exit 0 (last: `layout: ok (11 folders, 26 files)`) |
| `python -B tools/lint/gen_architecture.py --check` after each commit | exit 0 |
| `python -B -m unittest discover -s tests/layout -t tests/layout` | 52 tests, OK |
| no tracked file under drivers, subsys, roles, lib, include, third_party | 0 |
| artefact check of the local build (`OBL_LOCAL_BUILD_DIR` set) | `local build proof: ok` |
| `git remote -v` and `origin` | unchanged, nothing pushed; `obl-core` working tree unchanged (only the untracked milestone lock) |

## Local build (STR-07, required)

- **Result:** built, exit 0.
- **Zephyr version used:** 4.4.2, board `nrf52840dk/nrf52840`, no sysbuild, this repository and `obl-core` given as extra modules, the Wio overlay given as overlay file.
- **Modules accepted:** yes. `.config` holds `CONFIG_ZEPHYR_OBL_CORE_MODULE=y` and `CONFIG_ZEPHYR_OBL_FIRMWARE_MODULE=y`, so the firmware module without any CMake or Kconfig file was accepted (assumption A3 holds on 4.4.2). `CONFIG_OBL=y`.
- **Binding found:** yes. The generated devicetree header holds `DT_N_S_obl_board_P_role_boat`, the generated devicetree shows the `obl_board` node with `compatible = "obl,board"` and `role-boat`. The build log has no line about a vendor prefix.
- **Linked:** `obl_base_version` and `main.c.obj` are in the link map; all `obl-core` sources compiled (199 build steps).
- **Size:** flash 23072 B of 1 MB (2.20 %), RAM 6080 B of 256 KB (2.32 %).
- **Warnings from this repository's files:** one. CMake warns that the BOARD_ROOT element (the repository root, set by `board_root: .`) has no `boards` subdirectory. That is expected until plan 04 adds the first board folder; no action now. No warning came from `obl-core`.
- The log was UTF-16 from the shell redirect; it was converted for reading. Nothing from the build is kept in any repository.

This build was **not** made on Zephyr v4.5.1, not for `native_sim`, not for the Wio Tracker L1 board and not for the T-Beam 1W: only ARM and RISC-V toolchains and Zephyr 4.4.2 exist on the developer PC, and `native_sim` needs Linux. The manifest itself (`west init`, `west update`, assumption A1 that no `version` key is accepted, A8 allow-list complete, A11 overlay file names) was not exercised by this build, which used extra modules instead of the west workspace. The first CI run proves those.

## Decisions Made

See `key-decisions`. None needs `DECISIONS.md` now; plan 08 records the v4.5.1 build result there.

## Deviations from Plan

None - plan executed exactly as written.

One reading to note: the plan's note on the shared fixtures says a new folder row must also go into `GOOD_FOLDERS` of `tests/layout/_fixtures.py`. That list is the clean fixture tree of the tests, not a copy of the real tree, and `tests/layout/_fixtures.py` is not in this plan's file list; all 52 tests pass without a change, so it was left alone.

## Issues Encountered

None that blocked work. The CMake `board_root` warning above is expected and clears with plan 04.

## Open Items

- **The pin cannot be fetched by CI yet.** The obl-core commit exists only on the developer PC. Until the user pushes `obl-core` `dev`, the first CI run of `obl-firmware` fails at `west update`. This is expected (D-06) and was not worked around; nothing was pushed.
- Not proven until the first CI run on Zephyr v4.5.1: the module build on `native_sim`, the Wio Tracker L1 and the T-Beam 1W, and assumptions A1, A3 on v4.5.1, A8 and A11.
- The `picolibc` row uses a `LicenseRef-` identifier for its "other permissive" notices. Plan 06's allow-list check applies to files below `third_party/` only; for table rows only the copyleft check applies, so this passes. If plan 06 wants a stricter reading, the notes under the table are the place to adjust.

## Known Stubs

None. `OBLFW_SPEC_VERSION` is a deliberate single define (assumption A13), not a stub.

## Threat Flags

None. The mitigations of the plan's threat model are in place: T-03-01 (only 40-hex revisions, Zephyr checked against the tag peel), T-03-02 (exact https URLs of the two organisations), T-03-03 (allow-list with five names, no path-allowlist or group-filter), T-03-04 (every licence read from the source; none copyleft-only), T-03-05 (neutrality grep clean). T-03-06 is accepted and recorded under Open Items.

## Next Phase Readiness

Ready for plan 01-04. `app/boards/` and the `obl_board` node contract (label `obl_board:`, node name `obl-board`, compatible `obl,board`, boolean `role-*` properties) are in place for plans 04 and 06. The `west.yml` and `THIRD_PARTY.md` line shapes follow the contract that plans 06 and 07 read.

## Self-Check: PASSED

- Files exist: west.yml, zephyr/module.yml, THIRD_PARTY.md, CHANGELOG.md, app/CMakeLists.txt, app/prj.conf, app/VERSION, app/src/main.c, both overlays, vendor-prefixes.txt, obl,board.yaml.
- Commits exist on dev: ffd73ce, 272f82d, ed888ca, 95087b9.
- All acceptance criteria of the three tasks re-run after the last commit; plan-level verification passed.
