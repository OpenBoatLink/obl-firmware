---
phase: 01-structure-and-checks
fixed_at: 2026-12-20T17:00:00Z
review_path: .planning/phases/01-structure-and-checks/01-REVIEW.md
iteration: 1
findings_in_scope: 16
fixed: 15
skipped: 0
no_change_needed: 1
status: all_fixed
---

# Phase 1: Code Review Fix Report

**Fixed at:** 2026-12-20
**Source review:** .planning/phases/01-structure-and-checks/01-REVIEW.md
**Iteration:** 1

**Summary:**
- Findings in scope: 16 (CR-01, WR-01 to WR-06, IN-01 to IN-09)
- Fixed: 15 (in 14 commits; IN-01 and IN-02 share one commit because both change `measure.py`)
- No change needed: 1 (IN-09, the Zephyr file leaves `gpio0` enabled)
- Skipped: 0

Work was done in the main checkout on branch `dev` (no branch, no worktree). Every code fix has a test that failed before the fix and passes after it, added to the matching existing test file; no new rule-test file was created. REQUIREMENTS.md was not touched.

## Fixed Issues

### CR-01: F017 accepts an obl_board node without the label

**Files modified:** `tools/lint/layout.py`, `tests/layout/rules/test_F017_board_node.py`
**Commit:** 594869a
**Applied fix:** `node_re` now requires the colon after the label (`obl_board:`), and the `{` alternative is gone. `test_F017_clean_tree_node_name_form` became `test_F017_a_node_named_obl_board_without_the_label_is_refused` and asserts the finding `board file has no obl_board node` for both an overlay and a board dts. A second test covers the unlabelled form in one overlay as the only finding. Both failed before the fix.

### WR-01: Unknown keys in layout.toml are ignored

**Files modified:** `tools/lint/layout.py`, `tests/layout/test_real_tree.py`
**Commit:** c737d90
**Applied fix:** `_settings` rejects unknown keys of every settings table, `load_table` rejects unknown top-level tables and keys, and the `[scan]` table and the `[[folder]]` rows reject unknown keys too (same typo risk). All end in exit 2 with one F000 line. Three tests in `CannotRunTests` cover each settings table, the top level, `[scan]` and a folder row.

### WR-02: parse_west_names drops flush allow-list entries

**Files modified:** `tools/lint/layout.py`, `tests/layout/rules/test_F016_spdx_licence.py`
**Commit:** 8f6c299
**Applied fix:** Any list item inside the projects that no known line shape takes now raises `LayoutAbort`. This covers the flush-with-key list, an item that is not a name, and a list of another key. Three new cases in the existing "does not follow the line shapes" test. I chose the reviewer's abort guard and did not merge the two parsers (that would be a larger design change).

### WR-03: F012 heap list misses real Zephyr and C heap calls

**Files modified:** `tools/lint/layout.py`, `tools/lint/layout.toml`, `tests/layout/_fixtures.py`, `tests/layout/rules/test_F012_no_heap.py`
**Commit:** 699ee1a
**Applied fix:** Added `reallocarray`, `posix_memalign`, `memalign`, `strdup`, `strndup`, `k_realloc`, `k_aligned_alloc`, `k_heap_realloc`, `sys_heap_alloc`, `sys_heap_aligned_alloc`, `sys_heap_realloc`, `sys_heap_free` to the default and to layout.toml, with a reason comment. The test fixture takes the list from one constant (`GOOD_HEAP_NAMES`), the per-name test fires for every name, and a new test compares the real list, the default and the constant.

### WR-04: F003 does not see the architecture symbols

**Files modified:** `tools/lint/layout.py`, `tools/lint/layout.toml`, `tests/layout/rules/test_F003_config_symbols.py`
**Commit:** 24a3c27
**Applied fix:** New list `board_symbol_names` (exact names): `CONFIG_BOARD`, `CONFIG_SOC`, `CONFIG_ARCH`, `CONFIG_ARM`, `CONFIG_ARM64`, `CONFIG_XTENSA`, `CONFIG_RISCV`, `CONFIG_X86`. Two new prefixes: `CONFIG_ARMV` (for example `CONFIG_ARMV7_M_ARMV8_M_MAINLINE`) and `CONFIG_CPU_CORTEX_`. The old near-miss case `CONFIG_BOARD` now asserts a finding. Near misses such as `CONFIG_ARMOUR`, `CONFIG_SOCKETS`, `CONFIG_X860` stay clean. Reason comment in layout.toml; a test compares the real lists with the defaults.
**Note:** `CONFIG_ARMV` is my addition beyond the symbols named in the review (it is an architecture symbol family of Zephyr). Remove it from layout.toml and layout.py if you prefer the narrower list.

### WR-05: F005 knows only three Zephyr header prefixes

**Files modified:** `tools/lint/layout.py`, `tools/lint/layout.toml`, `tests/layout/rules/test_F005_plain_c_includes.py`
**Commit:** 7dfafbc
**Applied fix:** `zephyr_prefixes` is now `zephyr/`, `hal/`, `nrf` (covers `nrfx` and `nrf52840.h`), `esp_`, `soc/`, `soc.h`, `autoconf.h`, `cmsis_`, `driver/`, with a reason in layout.toml. C library headers stay allowed; near misses (`socket.h`, `drivers.h`, `esp.h`, `autoconfig.h`, `cmsis.h`) stay clean.
**Note:** F007 uses its own list (`zephyr_driver_prefixes`, only `zephyr/drivers/`). The review's text for WR-05 describes F005 only, so F007 was not changed. If roles must also be kept from the Espressif `driver/` headers, add `driver/` there.

### WR-06: A pathological SPDX tag crashes layout.py with a traceback and exit 1

**Files modified:** `tools/lint/layout.py`, `tools/lint/manifest_check.py`, `tools/lint/setup_check.py`, `tools/lint/gen_architecture.py`, `tools/footprint/measure.py`, `tests/layout/_fixtures.py`, `tests/layout/test_real_tree.py`, `tests/layout/test_manifest_check.py`, `tests/layout/test_setup_check.py`, `tests/layout/test_gen_architecture.py`, `tests/layout/rules/test_F016_spdx_licence.py`, `tools/footprint/test_measure.py`
**Commit:** 2fb1e88
**Applied fix:** Two layers. (1) `parse_licence` refuses nesting deeper than 50 brackets, so a 3000-bracket tag or table row is an ordinary F016 finding ("cannot be parsed"), exit 1, no traceback. (2) Every tool (`layout.py`, `manifest_check.py`, `setup_check.py`, `measure.py`, and `gen_architecture.py`) turns `RecursionError` and `MemoryError` into exit 2 with one line (F000, M000, S000, B000, or the generator's stderr line). Tests: the deep tag and row, moderate nesting still parses, and a forced limit in each of the five tools (shared helper `main_that_hits_a_limit`).
**Note:** For the 3000-bracket case the result is a finding (exit 1) and not exit 2, following the review ("return None above 50 brackets"). The exit-2 path is for limits that nobody foresaw.

### IN-01: measure.py ends the table at the first row it cannot parse

**Files modified:** `tools/footprint/measure.py`, `tools/footprint/test_measure.py`
**Commit:** 8416450
**Applied fix:** The percentage may be any text (`-nan%`). A line with a name, a colon and a trailing percent sign that cannot be read no longer ends the table: it is skipped, and the check exits 2 with "row of region X named in the ... budget ... cannot be read" only when the budget needs that region. A text line without a percent sign still ends the table. Four new tests.

### IN-02: measure.py reads the last table, which can be a bootloader's

**Files modified:** `tools/footprint/measure.py`, `tools/footprint/test_measure.py`
**Commit:** 8416450 (same commit as IN-01)
**Applied fix:** A log of one image is read from its last table as before (a two-pass link prints more than one; A7). A log that holds the CMake line `Performing build step for '<image>'` for more than one image (a sysbuild log) is never measured by chance: without `--image` the check exits 2 and names the images; `--image NAME` reads the last table after a step line of that image; an unknown image, or `--image` on a log without step lines, is exit 2. The rule is written in the module text and in the `--help` epilog. Eight new tests, including two images in both orders.
**Needs human verification:** The marker line is my understanding of what CMake prints for each image of a sysbuild build; it is not confirmed against a real sysbuild log (Phase 1 has none). The help text says this. Confirm it with the first build that uses sysbuild.

### IN-03: Literal U+FEFF in setup_check.py

**Files modified:** `tools/lint/setup_check.py`, `tests/layout/test_real_tree.py`
**Commit:** 6788181
**Applied fix:** The character is now written as a backslash-u escape sequence in the source. A new test refuses a byte order mark or a zero-width character in any Python source under `tools` and `tests`.

### IN-04: Dev container disables git's ownership check for every folder

**Files modified:** `.devcontainer/devcontainer.json`, `README.md`, `tests/layout/test_setup_check.py`
**Commit:** e118d1c
**Applied fix:** `postCreateCommand` is now `git config --global --add safe.directory /workspaces/ws/obl-firmware` (the `workspaceFolder`). README says the repository must lie in `ws/obl-firmware` for the container, which mounts the folder above it. `setup_check.py` needed no change (it does not read this command, and the setup check passes). New tests read the real container file and the README.
**Note:** Git in the container trusts only the repository itself. If a later `west update` inside the container reports "dubious ownership" for a folder that the host created under `ws/`, that folder would need its own entry; CI has the same single-folder setting.

### IN-05: Documentation says every fetched project is compared with its pin

**Files modified:** `README.md`, `.github/workflows/ci.yml`, `CHANGELOG.md`, `tools/lint/manifest_check.py`
**Commit:** 58087e5
**Applied fix:** Wording now says "every project named in `west.yml`" and that the allow-listed modules take the pins of Zephyr's own manifest and are not compared (README, workflow comments, change log, module text and `--workspace` help). No behaviour change, so no new test; setup check, manifest check and both suites pass.

### IN-06: F010 accepts any substring of the compatible in the Kconfig text

**Files modified:** `tools/lint/layout.py`, `tests/layout/rules/test_F010_bindings_drivers.py`
**Commit:** da86590
**Applied fix:** The Kconfig text must define a `config` or `menuconfig` symbol and name the compatible as a whole token (`obl,sx` is no longer found in `obl,sxl`; a bare `DT_COMPAT_... := obl,sx` line with no symbol no longer counts). Two new tests.
**Note:** This is the "at least" variant of the review. A compatible that appears only in a prompt string of an unrelated `config` block is still accepted; requiring `depends on DT_HAS_<COMPAT>_ENABLED` would need block parsing and was not done.

### IN-07: Tests that cannot fail for the reason they name

**Files modified:** `tests/layout/test_gen_architecture.py`, `tools/footprint/test_measure.py`, `tests/layout/rules/test_F016_spdx_licence.py`
**Commit:** 4c34267
**Applied fix:**
- `test_write_goes_through_replace` is replaced by a test that makes `os.replace` fail and asserts that the old document stays and no temporary file is left, and one that checks `main` ends in exit 2 then.
- `RealBudgetsTests` no longer pins prose or values (D-10 wording, "25 percent", `flash_max == 655360`, provisional lists). It reads the boards and limits from `budgets.toml` and tests structure: positive limits with a reason, provisional list names limits once, region names read from a log, a log without the regions exits 2 for every entry, each limit enforced to the byte where flash and RAM regions are separate. The test that builds a log from the budget's own region names is renamed and says it proves only the reading of names.
- The F016 test of the required parts takes its expected names from a fixture manifest and fixture folders; a second test only asserts that the real list is sorted, non-empty and without repeats.
**Not done:** a fixture log copied from a real Zephyr build (none exists until the first CI run, and the review says "once CI has produced one").

### IN-08: Repository-level tests do not skip the folders layout.toml skips

**Files modified:** `tests/layout/test_real_tree.py`
**Commit:** 9d4170b
**Applied fix:** The skip names and prefixes are read from `[scan]` of layout.toml; the empty-folder test, the placeholder test and the snapshot share one `walk`. A new test builds a temporary tree with `build`, `build-*`, `twister-out*` and the other skipped names (empty inside) and shows they are skipped while a real empty folder is still found.

## No Change Needed

### IN-09: T-Beam `gpio0` possibly disabled

**File:** `boards/lilygo/t_beam_1w/t_beam_1w_procpu.dts`
**Commit:** none
**What I read (Zephyr v4.5.1, over the network, treated as data):** `dts/xtensa/espressif/esp32s3/esp32s3.dtsi` only includes `esp32s3_common.dtsi`. In `esp32s3_common.dtsi` the `gpio` bus node and its two controllers `gpio0: gpio@60004000` and `gpio1: gpio@60004800` (`compatible = "espressif,esp32-gpio"`) carry no `status` property, so they are enabled by the devicetree default. Many other peripherals in that file have `status = "disabled"`, but not the GPIO controllers. The `esp32s3_devkitc` board file still writes `&gpio0 { status = "okay"; };` explicitly, which is redundant. The comment in that dtsi says occupied pins are reserved at part-number level (`gpio-reserved-ranges`); the T-Beam board includes the SoC-level file only, and pin 18 of its LED is not a flash pin.
**Decision:** `&gpio0` is not disabled, so, as instructed, the board file was not changed. The LED on GPIO18 still needs the first hardware check.

## Skipped Issues

None. No finding needed a design decision that I could not derive.

## Open points for the user

1. IN-02: confirm the sysbuild step line (`Performing build step for '<image>'`) and the application's image name with the first sysbuild build (Phase 2).
2. WR-04: `CONFIG_ARMV` was added beyond the named symbols; keep or drop.
3. WR-05: should F007 (roles) also refuse the Espressif `driver/` headers? Left unchanged; the review names F005 only.
4. REQUIREMENTS.md wording for STR-03, STR-05, STR-07 (and the CI half of STR-02 and STR-04) was not changed, as instructed.

## Verification (run in the main checkout, after the last commit)

- `python -B tools/lint/layout.py`: `layout: ok (15 folders, 59 files, 1 sources)`
- `python -B tools/lint/gen_architecture.py --check`: exit 0
- `python -B tools/lint/manifest_check.py`: `manifest: ok (2 projects)`
- `python -B tools/lint/setup_check.py`: `setup: ok`
- Layout suite (`python -B -m unittest discover -s tests/layout -t tests/layout`): 512 tests, OK (before the fixes: 485)
- Footprint suite (`python -B -m unittest discover -s tools/footprint -t tools/footprint`): 56 tests, OK (before: 45)

All four tool checks were also run after each commit. Tests ran in the main checkout, not in a worktree, so the numbers are reproducible from the tree.

---

_Fixed: 2026-12-20_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 1_
