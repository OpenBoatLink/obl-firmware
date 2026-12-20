---
phase: 01-structure-and-checks
reviewed: 2026-12-20T14:00:00Z
depth: standard
files_reviewed: 58
files_reviewed_list:
  - .devcontainer/devcontainer.json
  - .gitattributes
  - .github/workflows/ci.yml
  - .gitignore
  - CHANGELOG.md
  - README.md
  - THIRD_PARTY.md
  - app/CMakeLists.txt
  - app/VERSION
  - app/boards/native_sim_native_64.overlay
  - app/boards/wio_tracker_l1_nrf52840.overlay
  - app/prj.conf
  - app/src/main.c
  - boards/lilygo/t_beam_1w/Kconfig
  - boards/lilygo/t_beam_1w/Kconfig.t_beam_1w
  - boards/lilygo/t_beam_1w/board.cmake
  - boards/lilygo/t_beam_1w/board.yml
  - boards/lilygo/t_beam_1w/t_beam_1w_procpu.dts
  - boards/lilygo/t_beam_1w/t_beam_1w_procpu.yaml
  - boards/lilygo/t_beam_1w/t_beam_1w_procpu_defconfig
  - docs/architecture.md
  - dts/bindings/board/obl,board.yaml
  - dts/bindings/vendor-prefixes.txt
  - tests/layout/_fixtures.py
  - tests/layout/rules/__init__.py
  - tests/layout/rules/test_F001_include_direction.py
  - tests/layout/rules/test_F002_board_names.py
  - tests/layout/rules/test_F003_config_symbols.py
  - tests/layout/rules/test_F004_role_ifdef.py
  - tests/layout/rules/test_F005_plain_c_includes.py
  - tests/layout/rules/test_F006_obl_core_headers.py
  - tests/layout/rules/test_F007_roles_no_drivers.py
  - tests/layout/rules/test_F008_quoted_includes.py
  - tests/layout/rules/test_F009_folders_listed.py
  - tests/layout/rules/test_F010_bindings_drivers.py
  - tests/layout/rules/test_F011_roles_register.py
  - tests/layout/rules/test_F012_no_heap.py
  - tests/layout/rules/test_F013_kconfig_symbols.py
  - tests/layout/rules/test_F014_file_count.py
  - tests/layout/rules/test_F015_no_c_in_boards.py
  - tests/layout/rules/test_F016_spdx_licence.py
  - tests/layout/rules/test_F017_board_node.py
  - tests/layout/test_coverage.py
  - tests/layout/test_gen_architecture.py
  - tests/layout/test_manifest_check.py
  - tests/layout/test_real_tree.py
  - tests/layout/test_scanner.py
  - tests/layout/test_setup_check.py
  - tools/footprint/budgets.toml
  - tools/footprint/measure.py
  - tools/footprint/test_measure.py
  - tools/lint/gen_architecture.py
  - tools/lint/layout.py
  - tools/lint/layout.toml
  - tools/lint/manifest_check.py
  - tools/lint/setup_check.py
  - west.yml
  - zephyr/module.yml
findings:
  critical: 1
  warning: 6
  info: 9
  total: 16
status: issues_found
---

# Phase 1: Code Review Report

**Reviewed:** 2026-12-20
**Depth:** standard
**Files Reviewed:** 58
**Status:** issues_found

## Summary

All four lint tools exit 0 on the repository and both test suites pass (layout: 485 tests, footprint: 45 tests). The tools are carefully written: the scanner handles splices, comments, trigraphs and raw include operands, every tool fails closed with exit 2, and the tests are mostly real mutation tests (the fixtures prove their own mutation changed something).

The weak points are in what the rules do not see, and in one rule that disagrees with its own written contract:

- F017 accepts a `obl_board` node that has no label, although layout.toml, the research notes and the later consumers (`DT_NODELABEL`, `dt_nodelabel_bool_prop`) all need the label. A test asserts the wrong behaviour as correct (CR-01).
- Settings tables in layout.toml ignore unknown keys, so a typo silently loosens a rule (WR-01).
- The west.yml line reader in layout.py silently drops allow-list entries written in a valid YAML style, against its own docstring (WR-02).
- The heap, architecture-symbol and header-prefix lists have gaps that I demonstrated with fixture trees (WR-03 to WR-05).
- A pathological SPDX tag crashes layout.py with a traceback and exit 1, which the contract reserves for "findings" (WR-06).

No finding concerns the pinned-but-unpushed obl-core commit (decision D-06) or the unconfirmed console wiring (D-09). No local path, user name, or lake/place detail appears in the reviewed files.

## Structural Findings (fallow)

Not provided for this review.

## Narrative Findings (AI reviewer)

## Critical Issues

### CR-01: F017 accepts an obl_board node without the label, and a test asserts that as correct

**File:** `tools/lint/layout.py:1448` (also `tests/layout/rules/test_F017_board_node.py:29-32`, `tests/layout/_fixtures.py:105-114`)
**Issue:** The written contract of F017 is "a node with the label `node_label`" (`tools/lint/layout.toml:117-118`), and the consumers planned in `.planning/research/ARCHITECTURE.md:292,308` and the pitfall at `01-RESEARCH.md:541` use `DT_NODELABEL(obl_board)` and `$(dt_nodelabel_bool_prop,obl_board,...)`, which find labels only. `node_re` is `(?<![...])obl_board[ \t\n]*(?P<end>:|\{)`, so it also matches a node whose *name* is `obl_board` (`obl_board { ... }`). I confirmed with a fixture tree: an overlay containing `/ { obl_board { compatible = "obl,board"; role-boat; }; };` gives `layout: ok`. Such a board would pass the check, and every role Kconfig default derived from the node would silently be `n` (the exact pitfall the research warns about). `test_F017_clean_tree_node_name_form` asserts `expect_clean()` for this form, so the test suite locks the defect in.
**Fix:** Accept only the label form: require a colon after the label.
```python
node_re = re.compile(r"(?<![A-Za-z0-9_,.+@&#?-])%s[ \t\n]*:" % label)
# then drop the "end" group: the brace is always found with _open_brace(code, m.end())
```
Change `test_F017_clean_tree_node_name_form` to expect an F017 finding ("board file has no obl_board node"), and keep `board_node(label=False)` as the negative fixture.

## Warnings

### WR-01: Unknown keys in the settings tables of layout.toml are ignored, so a typo loosens a rule silently

**File:** `tools/lint/layout.py:326-343` (`_settings`)
**Issue:** `_load_components` rejects unknown keys, but `_settings` only walks the defaults and never looks at what else the table holds. I confirmed that `[limits] max_source_file = 1`, `[licences] alow = ["MIT"]` and a whole `[nonsense]` table give `layout: ok` with the defaults. A misspelled `allow`, `deny`, `heap_names`, `no_c_roots` or `extra_names` therefore falls back to the default list without a word. This contradicts the stated aim "the check can never pass by checking nothing" and the file's own rule that an allowance is never added silently. (The same holds for unknown top-level tables and keys.)
**Fix:** Reject unknown keys in `_settings`, and unknown top-level keys in `load_table`:
```python
unknown = sorted(set(raw) - set(defaults))
if unknown:
    raise LayoutAbort(f"{TOML_PATH}: [{key}] has the unknown key {unknown[0]}")
...
# in load_table, after reading data:
known = {"schema_version", "scan", "folder", "component", "rules", "boards", "limits",
         "licences", "bindings", "roles", "kconfig"}
extra = sorted(set(data) - known)
if extra:
    raise LayoutAbort(f"{TOML_PATH}: unknown table or key {extra[0]}")
```
Add a test in `test_real_tree.py` (`test_F000_*`) for one misspelled key.

### WR-02: `parse_west_names` silently drops allow-list entries written flush with their key, against its docstring

**File:** `tools/lint/layout.py:667-691`
**Issue:** The docstring promises "A manifest in another shape raises LayoutAbort, so a part can never be skipped silently". For
```yaml
        name-allowlist:
        - cmsis_6
        - hal_nordic
```
(valid YAML, list items at the indent of the key) `in_allow` requires `indent > allow_indent`, so the items are not read, fall through, match no shape and are ignored. I confirmed `parse_west_names` returns an empty allow-list for this input and raises nothing. F016 then requires no THIRD_PARTY.md row for those modules. In CI `manifest_check.py` would reject the same file with exit 2 (its grammar wants exactly ten spaces), so the gap is covered only by the second tool; the two tools read the same file with two different hand-written parsers of different strictness.
**Fix:** In the loop, after leaving `in_allow`, abort on any line that looks like a list item but matched nothing while inside a project:
```python
elif in_projects and re.match(r"-[ \t]", body) and not name:
    raise LayoutAbort(f"{WEST_YML} is not in the line shapes that the check reads")
```
Better, let `layout.py` call the strict parser of `manifest_check.py` (import it, or move the grammar to one shared module) so there is one reader of west.yml.

### WR-03: F012 heap list misses real Zephyr and C heap calls, although layout.toml says it closes the gaps

**File:** `tools/lint/layout.py:90-91` and `tools/lint/layout.toml:94-97`
**Issue:** The comment in layout.toml says the extra names "close the obvious gaps of the C library and of the Zephyr kernel heaps". I confirmed that a component file containing `k_aligned_alloc(4,8)`, `k_realloc(p,8)`, `sys_heap_alloc(h,8)`, `k_heap_realloc(h,p,8,K_NO_WAIT)`, `posix_memalign(&p,8,8)` and `strdup(s)` gives `layout: ok`. `k_aligned_alloc` and `k_realloc` are Zephyr's system-heap API and `sys_heap_*` is the raw heap. The architecture rule is "No heap in our folders: queues, stacks and buffers are static".
**Fix:** Extend `heap_names` in `RULE_DEFAULTS` and in layout.toml (and keep the test fixture list in sync):
```toml
heap_names = ["malloc", "calloc", "realloc", "reallocarray", "free", "aligned_alloc", "posix_memalign",
              "memalign", "strdup", "strndup", "k_malloc", "k_calloc", "k_realloc", "k_free",
              "k_aligned_alloc", "k_heap_alloc", "k_heap_aligned_alloc", "k_heap_realloc", "k_heap_free",
              "sys_heap_alloc", "sys_heap_aligned_alloc", "sys_heap_realloc", "sys_heap_free"]
```
Add a case per new name to `test_F012_every_heap_name_is_a_finding_at_its_line`.

### WR-04: F003 does not see the architecture symbols Zephyr really uses

**File:** `tools/lint/layout.py:93` (`board_symbol_prefixes`), `tools/lint/layout.toml:101`
**Issue:** The code rule (ARCHITECTURE section 9, `docs/architecture.md`) is "no board, chip or architecture `#ifdef` in shared code". F003 refuses only the prefixes `CONFIG_BOARD_`, `CONFIG_SOC_`, `CONFIG_ARCH_`. In Zephyr the architecture symbols are `CONFIG_ARM`, `CONFIG_XTENSA`, `CONFIG_RISCV`, `CONFIG_X86` and the CPU symbols `CONFIG_CPU_CORTEX_M4`; `CONFIG_ARCH_` matches almost none of them. I confirmed that `CONFIG_BOARD`, `CONFIG_SOC`, `CONFIG_ARM` and `CONFIG_CPU_CORTEX_M4` in a component file give `layout: ok`. The firmware targets exactly an ARM and an Xtensa chip, so the architecture half of the rule is in practice unenforced.
**Fix:** Make the symbols a list of exact names plus prefixes and add them to `board_symbol_prefixes`/a new `board_symbol_names` (`CONFIG_BOARD`, `CONFIG_SOC`, `CONFIG_ARCH`, `CONFIG_ARM`, `CONFIG_ARM64`, `CONFIG_XTENSA`, `CONFIG_RISCV`, `CONFIG_X86`, `CONFIG_CPU_CORTEX`...). A whole-identifier regex (`(?<![A-Za-z0-9_])(?:CONFIG_ARM|CONFIG_XTENSA|...)(?![A-Za-z0-9_])`) avoids false hits on `CONFIG_ARMV7...` if those should stay allowed, or use the prefix form `CONFIG_CPU_CORTEX_` for the CPU family.

### WR-05: F005 and F007 recognise only three Zephyr header prefixes

**File:** `tools/lint/layout.py:86` (`zephyr_prefixes`), `tools/lint/layout.toml:88`
**Issue:** F005 ("`lib/` and `third_party/` include no Zephyr header") tests angle includes against `zephyr/`, `nrfx` and `hal/`. I confirmed that a plain-C file under `lib/frame` with `#include <esp_rom_sys.h>`, `<soc/soc.h>`, `<nrf52840.h>`, `<soc.h>` and `<autoconf.h>` gives `layout: ok`. These are the headers of the two chip families this firmware builds for (hal_espressif, hal_nordic) and of Zephyr's generated configuration (`autoconf.h`, `soc.h`). The plain-C layer is the one whose point is to build on any PC, so a leak here is only found when the host build fails.
**Fix:** Add `esp_`, `soc/`, `soc.h`, `autoconf.h`, `nrf`, `cmsis_`, `driver/` to `zephyr_prefixes` (the check is `startswith`, so `nrf` also covers `nrfx`), or invert the rule for plain components: allow only C-library headers and `oblfw/` headers (`C_LIBRARY_HEADERS` already exists) and flag every other angle include.

### WR-06: A pathological SPDX tag crashes layout.py with a traceback and exit 1

**File:** `tools/lint/layout.py:555-625` (`parse_licence`), `tools/lint/layout.py:1616-1640` (`main`)
**Issue:** `main` catches only `LayoutAbort`. `parse_licence` is recursive, so a third-party file (or THIRD_PARTY.md row) whose licence expression is, say, 3000 opening brackets raises `RecursionError`. I confirmed it: the process prints a Python traceback (which holds absolute paths) and exits 1, the code that means "findings". The contract (module docstring and the other tools) is exit 2 and one `F000` line. The same applies to any other unforeseen exception, so a tool bug looks like an ordinary finding in CI.
**Fix:** Cap the nesting depth in `parse_licence` (return `None` above, say, 50 brackets) and turn unexpected exceptions into exit 2:
```python
    except LayoutAbort as exc:
        print(f"F000 {exc}")
        return 2
    except (RecursionError, MemoryError):
        print("F000 internal limit reached while reading a file")
        return 2
```
The other three tools (`manifest_check.py`, `setup_check.py`, `measure.py`) have the same `except <Abort>` only shape and the same property; apply the same guard there.

## Info

### IN-01: measure.py ends the table at the first row it cannot parse

**File:** `tools/footprint/measure.py:58-59,94-98`
**Issue:** `ROW_RE` requires a numeric percentage. If the linker prints a non-numeric percentage for a region (for example a zero-length region), `last_table` hits `break`, silently drops that row and every row after it. The failure is loud (a missing region gives exit 2), but the message will blame the region name and not the row that stopped the parse, which is exactly the situation of the first ESP32-S3 CI run (region names are an open assumption A6).
**Fix:** Accept `\S+%` as the percentage, and `continue` past a row that has a name and a colon but unreadable numbers only if the region is not one the budget needs; otherwise raise `Abort("row of region X cannot be read")`.

### IN-02: measure.py reads the last table of the log, which is the wrong image once a bootloader is built in the same run

**File:** `tools/footprint/measure.py:84-92`
**Issue:** "The last Memory region table" is right for the single-image Phase 1 build. ARCHITECTURE section 10 plans MCUboot built with sysbuild; a sysbuild log holds one table per image and the last one may be the bootloader's, which would be measured against the application limit without any error.
**Fix:** Before Phase 2, take the table that follows the application's link line (or build the application's log separately), and add a test with two tables of different images.

### IN-03: A literal U+FEFF character sits in setup_check.py

**File:** `tools/lint/setup_check.py:109`
**Issue:** `if text.startswith("<U+FEFF written as a literal character>"):` contains an invisible byte order mark character. It works, but it cannot be seen in an editor or a review and can be removed by any tool that normalises text.
**Fix:** Write it as an escape: `if text.startswith("<U+FEFF written as a literal character>"):`.

### IN-04: The dev container disables git's ownership check for every folder and mounts the parent folder

**File:** `.devcontainer/devcontainer.json:7,9`
**Issue:** `git config --global --add safe.directory '*'` switches off the safe-directory protection for all paths in the container, whereas CI limits it to one folder (`ci.yml:115`). `workspaceMount` binds `${localWorkspaceFolder}/..` into the container: if the repository is cloned on its own (not as `ws/obl-firmware`) the container sees every sibling folder of the clone.
**Fix:** Use the exact folder (`/workspaces/ws/obl-firmware`) in `safe.directory`, and state in the README that the repository must lie in `ws/obl-firmware` for the container to be useful.

### IN-05: Documentation says every fetched project is compared with its pin; only the projects of west.yml are

**File:** `README.md:116`, `.github/workflows/ci.yml:126-127`, `CHANGELOG.md` (manifest check entry), `tools/lint/manifest_check.py:17-20`
**Issue:** `layer_b` iterates the projects written in west.yml (`zephyr`, `obl-core`). The modules brought in by the name allow-list (`cmsis_6`, `hal_*`, `picolibc`) are pinned by Zephyr's own manifest and are not compared. The text "every fetched project" is stronger than what is checked.
**Fix:** Say "every project of west.yml" (and that the allow-listed modules take Zephyr's pins), or add a layer-B step that compares the imported modules with the revisions in `zephyr/west.yml` of the checkout.

### IN-06: F010 accepts any occurrence of the compatible string in the driver's Kconfig text as "a Kconfig symbol"

**File:** `tools/lint/layout.py:1245`
**Issue:** `compat in text` is a substring test over the comment-free Kconfig lines. A prompt string, a `DT_COMPAT_obl_x := obl,x` line alone, or a longer compatible (`obl,sx` inside `obl,sxl`) satisfies it with no `config` symbol defined.
**Fix:** Require a `config` symbol in the same file whose `depends on` line names `DT_HAS_<COMPAT>_ENABLED`, or at least match the compatible as a whole token: `re.search(r"(?<![A-Za-z0-9,_])%s(?![A-Za-z0-9,_])" % re.escape(compat), text)`.

### IN-07: Several tests check text or restate data and cannot fail for the reason they name

**File:** `tests/layout/test_gen_architecture.py:140-143`, `tools/footprint/test_measure.py:359-366,368-402`, `tests/layout/rules/test_F016_spdx_licence.py:262-266`
**Issue:**
- `test_write_goes_through_replace` only asserts that the strings `os.replace(` and `mkstemp(` occur in the source file; it passes if they sit in dead code and says nothing about an interrupted write.
- `test_a_synthetic_log_of_one_byte_per_region_passes_for_each_board` builds its log rows from the region names of budgets.toml itself, so it can never detect a wrong region name, which is the open risk (A6).
- The `RealBudgetsTests` prose tests (`assertIn("D-10", reason)`, `"25 percent"`, `flash_max == 655360`) pin wording and values; Phase 2 replaces the limits by flash-map values ("never typed by hand") and will have to rewrite them.
- `test_F016_the_real_parts_are_read_from_west_yml...` hard-codes the seven real part names, so every manifest change breaks an F016 test.
**Fix:** For the first, simulate a failure (patch `os.replace` to raise) and assert the old file is unchanged. Keep the synthetic-log test but rename it "region names of the budget are read"; add a fixture log copied from a real Zephyr build once CI has produced one. Move the prose and value assertions out of the test suite (or restrict them to "reason is non-empty", which exists). Compute the expected parts in the F016 test from a fixture manifest instead of the real one.

### IN-08: Repository-level tests do not skip the folders that layout.toml and .gitignore skip

**File:** `tests/layout/test_real_tree.py:19,66-79`
**Issue:** `SNAPSHOT_SKIP` is `.git`, `.planning`, `__pycache__`. `layout.toml` also skips `build`, `build-*` and `twister-out*`, and `.gitignore` lists them. If a developer builds inside the repository folder (a normal `west build` default), `test_no_empty_folder_in_the_repository` and the snapshot comparison see the build tree (empty folders, changing mtimes) and fail without any real defect.
**Fix:** Build the skip list from `layout.toml` (`skip_names` and `skip_prefixes`) in the test, or add `build`, `twister-out` and the prefixes to `SNAPSHOT_SKIP`.

### IN-09: The T-Beam devicetree enables the USB serial port but not the GPIO controller of its LED (to verify at the first CI run)

**File:** `boards/lilygo/t_beam_1w/t_beam_1w_procpu.dts:56-60,76-78`
**Issue:** `led0` uses `&gpio0 18`, and the file sets `status = "okay"` for `&usb_serial` only. In Zephyr's ESP32 board files the GPIO controllers are normally enabled in the board file (`&gpio0 { status = "okay"; };`); I could not read the pinned `esp32s3.dtsi` offline, so I cannot prove that `gpio0` is disabled there. If it is, the build still succeeds (nothing uses the LED), but the "one LED" claimed in README, CHANGELOG and layout.toml would not work on the first hardware test.
**Fix:** Check `dts/xtensa/espressif/esp32s3/esp32s3.dtsi` at the pinned Zephyr commit; if `gpio0` has `status = "disabled"`, add `&gpio0 { status = "okay"; };` to the board file.

---

_Reviewed: 2026-12-20_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
