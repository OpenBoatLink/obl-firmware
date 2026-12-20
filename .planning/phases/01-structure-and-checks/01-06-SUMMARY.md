---
phase: 01-structure-and-checks
plan: 06
subsystem: infra
tags: [python-stdlib, layout-check, spdx, licence-allow-list, third-party, devicetree, kconfig, unittest]

requires:
  - phase: 01-structure-and-checks
    provides: "plan 05 source scanner, component table and fixture API (component, put_c, render_layout_toml, LayoutCase helpers); plan 03 THIRD_PARTY.md and west.yml; plan 04 board dts"
provides:
  - "tools/lint/layout.py: rules F010, F011, F013, F014, F015, F016 and F017, so all 17 rules F001 to F017 and F000 exist; SPDX expression parser and evaluator, west.yml name reader, Kconfig reader, board_files() and required_parts()"
  - "tools/lint/layout.toml: [limits], [boards] additions, [licences] with the exact five-identifier allow-list and its reason, [bindings], [roles], [kconfig]"
  - "tests/layout/_fixtures.py: clean tree with an overlay, a board dts, the board binding, complete role folders and test folders; board_node(), put_overlay(), fill(), drop_roles(), add_driver(); LayoutCase.boards_extra"
  - "seven rule test files (F010, F011, F013, F014, F015, F016, F017): 18, 16, 18, 13, 9, 42 and 24 tests"
affects: [01-07, 01-08]

actuals:
  tokens: 24800
  tasks: 3
  commits: 3

tech-stack:
  added: []
  patterns:
    - "Rules that check parts that do not exist yet (F010, F011, F013) are written now, pass vacuously on the real tree and are proven by fixture trees that make each finding kind fire"
    - "SPDX expressions are parsed by a small recursive-descent parser (WITH tightest, then AND, then OR, brackets) and evaluated against a predicate: the allow-list for third-party files, 'not copyleft' for THIRD_PARTY.md rows"
    - "Defaults of a new settings table live in layout.py and equal the table written in layout.toml; the real file is asserted by tests (allow-list, limits, no_driver)"
    - "Board files are read through the C scanner (code view for structure, strs view for strings), so comments never count"

key-files:
  created:
    - tests/layout/rules/test_F010_bindings_drivers.py
    - tests/layout/rules/test_F011_roles_register.py
    - tests/layout/rules/test_F013_kconfig_symbols.py
    - tests/layout/rules/test_F014_file_count.py
    - tests/layout/rules/test_F015_no_c_in_boards.py
    - tests/layout/rules/test_F016_spdx_licence.py
    - tests/layout/rules/test_F017_board_node.py
  modified:
    - tools/lint/layout.py
    - tools/lint/layout.toml
    - tests/layout/_fixtures.py
    - tests/layout/rules/test_F002_board_names.py
    - tests/layout/rules/test_F003_config_symbols.py
    - tests/layout/rules/test_F004_role_ifdef.py
    - tests/layout/test_scanner.py

key-decisions:
  - "F016 allow-list is exactly Apache-2.0, MIT, BSD-2-Clause, BSD-3-Clause and ISC, written in layout.toml with a reason comment; deny patterns match whole identifiers case-insensitively; a test reads the real file and asserts the five"
  - "F017 treats a reference such as &obl_board { } as not defining the node, and a binding file must carry a compatible: line with the string (a mention in its description does not count)"
  - "F010 asks a binding for a driver only for compatibles that start with the obl prefix and a driver source for a binding only when its DT_DRV_COMPAT starts with obl_; drivers of other vendors' compatibles have their binding elsewhere"
  - "F013 also counts _defconfig files as uses, flags an undefined bare name in a Kconfig depends, select, imply, if or default line, and ignores a CONFIG_OBLFW_ name that ends with an underscore (the front half of a pasted name)"
  - "An unparsable licence cell in a THIRD_PARTY.md row is a finding, not silently accepted"

requirements-completed: [STR-01, STR-02, STR-06]

coverage:
  - id: D1
    description: "All 17 rules F001 to F017 exist: --list-rules prints 18 lines (F000 and F001 to F017), tests/layout/rules holds exactly 17 test_F0NN_*.py files plus __init__.py, and the real tree passes"
    requirement: "STR-02"
    verification:
      - kind: unit
        ref: "python -B -m unittest discover -s tests/layout -t tests/layout (354 tests, coverage guard test_coverage.py#test_rules_and_test_files_match_one_to_one)"
        status: pass
      - kind: command
        ref: "python -B tools/lint/layout.py --list-rules | wc -l (18); ls tests/layout/rules/test_F0*.py | wc -l (17); python -B tools/lint/layout.py (exit 0)"
        status: pass
    human_judgment: false
  - id: D2
    description: "F014 allows exactly 20 direct source files and rejects 21 with the folder and the count; other file types, subfolders and skipped folders do not count"
    requirement: "STR-01"
    verification:
      - kind: unit
        ref: "tests/layout/rules/test_F014_file_count.py (19, 20 and 21 files, each extension, subfolder, skip list, root folder, limit from layout.toml)"
        status: pass
    human_judgment: false
  - id: D3
    description: "F015 and F017: no C or C++ file below boards or dts; every board overlay and board dts has an obl_board node using obl,board, and every obl, compatible has a binding file; comments never count"
    requirement: "STR-02"
    verification:
      - kind: unit
        ref: "tests/layout/rules/test_F015_no_c_in_boards.py, tests/layout/rules/test_F017_board_node.py (24 tests; real tree has exactly 3 board files)"
        status: pass
    human_judgment: false
  - id: D4
    description: "F016: own files carry Apache-2.0 in the first 5 lines (line 5 passes, line 6 fails, a 0 byte file fails); third-party tags are evaluated with OR, AND, WITH and brackets against the five-identifier allow-list; copyleft is refused with its own message; THIRD_PARTY.md has a row for every west project, name-allowlist entry and third_party folder"
    requirement: "STR-06"
    verification:
      - kind: unit
        ref: "tests/layout/rules/test_F016_spdx_licence.py (42 tests, including the three copyleft families, the OR and AND cases, ordering and the concurrent run)"
        status: pass
    human_judgment: false
  - id: D5
    description: "F010, F011 and F013 fire on fixture trees for every finding kind although the real tree has no driver, role or CONFIG_OBLFW_ symbol yet"
    requirement: "STR-02"
    verification:
      - kind: unit
        ref: "tests/layout/rules/test_F010_bindings_drivers.py, test_F011_roles_register.py, test_F013_kconfig_symbols.py (18, 16 and 18 tests, each with a vacuous-clean case)"
        status: pass
    human_judgment: false
  - id: D6
    description: "The rule texts and the choices made where the plan leaves room (reference form of a node, scope of the driver and binding check, defconfig as a use) fit how the later phases will write drivers, roles and Kconfig files"
    verification: []
    human_judgment: true
    rationale: "No driver, role or Kconfig symbol exists yet; whether the text-level reading suits real Zephyr driver and Kconfig files is shown only when Phase 2 and later write them"

duration: 40min
completed: 2026-12-20
status: complete
---

# Phase 1 Plan 06: F010 to F017 Summary

**The layout check now implements all 17 rules: file count (F014), no C in boards and dts (F015), board node and bindings (F017), SPDX tags with an exact five-identifier allow-list, copyleft refusal and the THIRD_PARTY.md row check (F016), and the vacuous-for-now rules F010, F011 and F013, each proven by its own test file (354 tests in all).**

## Performance

- **Duration:** about 40 min (10:50 to 11:30 UTC)
- **Tasks:** 3 of 3
- **Files:** 7 modified, 7 created (outside `.planning`)
- **Commits:** 3 task commits

## Accomplishments

- **F014, F015, F017.** F014 counts the direct children of every folder with a file whose extension is in `[limits] source_extensions` (limit 20, case-insensitive extension, skip lists applied) and prints `F014 <folder>: <n> source files, at most <max> allowed`. F015 refuses `.c .h .cc .cpp .hpp .S` below `boards` and `dts`. F017 reads every `.overlay` under `app/boards` and every `.dts` under `boards` through the C scanner (comments blanked, strings kept), finds the node `obl_board` in label form or node-name form, matches the closing brace by counting, requires `compatible = "obl,board"` on the node itself (a child node does not count), and requires `dts/bindings/**/<compatible>.yaml` with a `compatible:` line for every other `obl,` string the file uses.
- **F016.** Own files of the listed types, names and globs must carry exactly `Apache-2.0` in the first 5 lines (hash, slash-slash and block comment forms, closing marker removed); a 0 byte file has no tag. Files below `third_party` keep their own tag: an SPDX expression parser (WITH tightest, then AND, then OR, brackets) evaluates it, OR needs one allowed alternative, AND needs all, the WITH exception is dropped; a first failing identifier that matches a deny pattern gives a copyleft message, any other gives a not-on-the-allow-list message, and a syntax error gives a cannot-be-parsed finding. `THIRD_PARTY.md` needs a row (first cell the name in backticks, third cell the licence) for every west project, every `name-allowlist` entry and every folder directly below `third_party`; an empty, missing or copyleft-only licence cell is refused. `west.yml` is read by line shape and any other shape exits 2.
- **F010, F011, F013.** F010 matches `obl,*.yaml` bindings with `DT_DRV_COMPAT` defines in driver components (comma and hyphen become underscore) and with a Kconfig file in the driver folder that names the compatible; `obl,board` is in `no_driver`. F011 asks every component of kind `role` for `OBLFW_ROLE_REGISTER(...)` in a `.c` file (comments and strings ignored), a `config` or `menuconfig` line for `OBLFW_ROLE_<FOLDER>` and a file below `tests/unit/roles/<folder>`. F013 collects `CONFIG_OBLFW_*` uses from C and header code, overlays, `.cmake`, `CMakeLists.txt`, `.conf` and `_defconfig` files and bare names in Kconfig `depends`, `select`, `imply`, `if` and `default` lines, and matches them with the definitions; Kconfig help text and comments are skipped.
- **Real tree.** All 39 own source files of the repository already carried the tag, so no tag had to be added and no exempt type was added. THIRD_PARTY.md has rows for `zephyr`, `cmsis_6`, `hal_nordic`, `hal_espressif`, `hal_xtensa`, `picolibc` and `obl-core`. F010, F011 and F013 find nothing to check, as planned.

## Task Commits

1. **Task 1: F014, F015 and F017** - `3277b30`
2. **Task 2: F016** - `eb211a2`
3. **Task 3: F010, F011 and F013** - `b137b64`

## Checks Run

| Check | Result |
|-------|--------|
| `python -B tools/lint/layout.py` after each commit | exit 0, `layout: ok (12 folders, 50 files, 1 sources)` after the last |
| `python -B tools/lint/gen_architecture.py --check` after each commit | exit 0 (no folder row added) |
| `python -B -m unittest discover -s tests/layout -t tests/layout` | after Task 1: 260 OK; after Task 2: 302 OK; after Task 3: 354 OK |
| tests first (RED) | Task 1: 46 failures and 3 errors; Task 2: 67 failures and 2 errors; Task 3: 41 failures and 1 error; all green after the code |
| `python -B tools/lint/layout.py --list-rules \| wc -l` | 18 (F000, F001 to F017) |
| `ls tests/layout/rules/test_F0*.py \| wc -l` | 17, one per rule F001 to F017; `tests/layout/rules/__init__.py` exists |
| tests per new file | F010 18, F011 16, F013 18, F014 13, F015 9, F016 42, F017 24 |
| F014 boundary | 19 and 20 files clean, 21 gives `F014 tools/extra: 21 source files, at most 20 allowed` |
| F016 boundary | tag on line 5 passes, line 6 fails; 0 byte file fails; GPL, LGPL and AGPL each refused with `copyleft`; `Apache-2.0 OR GPL-2.0-or-later` clean, `GPL-2.0-or-later AND MIT` refused |
| concurrent run | two processes started at once print identical bytes and exit code, and a size and mtime snapshot of the tree is unchanged |
| `grep -c 'allow = ' tools/lint/layout.toml` | 1; the list holds exactly the five identifiers (also asserted from the real file) |
| mutation spot checks (compare, tag line count, evaluation result, F011 Kconfig, F013 unused, F010 driver without binding) | each made its test file fail; the file was restored byte for byte |
| neutrality grep (user names, drive letters, local paths, other firmware names) over the changed files | no hit |
| line endings of the changed files | LF only |
| `git status --short` after the checks | only `.planning/milestone.lock` (untracked, left alone) |

## Decisions Made

See `key-decisions`. For `DECISIONS.md` (plan 08): the licence allow-list is the five identifiers named above and widening it needs a written reason in `layout.toml`.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - blocking] Existing tests changed by the new rules**
- **Found during:** Tasks 1, 2 and 3
- **Issue:** the new rules make some earlier test cases wrong, because the clean tree changed or because the case now breaks a rule it did not know: F002 tests wrote overlays without an `obl_board` node; the F002 case "no board folder" now has a board overlay in the clean tree; an F003 case puts a C header under `boards`, which F015 now refuses; F003 and F004 cases use `CONFIG_OBLFW_*` symbols without a Kconfig definition on purpose, which F013 now reports; scanner and F014 cases write files of tagged types without a tag, and an empty `.c` file is now an F016 finding.
- **Fix:** F002 uses `put_overlay` and removes the board files in the one case that needs none; the F003 `boards` case asserts that F015 is the only finding (so F003 did not scan the file); F003 and F004 set `[kconfig] prefix` to a name that does not occur, with a comment that F013 is not under test there; the other cases write tagged files with `put_source`; the empty-file scanner case now expects exactly the missing-tag finding. No assertion about the old rules was weakened.
- **Files modified:** tests/layout/rules/test_F002_board_names.py, test_F003_config_symbols.py, test_F004_role_ifdef.py, tests/layout/test_scanner.py
- **Commits:** 3277b30, eb211a2, b137b64

### Readings inside the plan's scope

**2. [Reading] F017 node and binding details.** A reference such as `&obl_board { }` does not define the node (a file with only that form has no node). A binding file counts only when it holds a `compatible:` line with the string, as the plan's "whose compatible line differs is a finding" asks; a mention of the string in its description is not enough.

**3. [Reading] F010 scope.** A driver source needs a binding only when its `DT_DRV_COMPAT` starts with `obl_` (the compatible prefix), because a driver of another vendor's compatible has its binding outside `dts/bindings`. The missing-Kconfig finding is given only when a driver exists (the Kconfig file lives in the driver folder); without a driver there is the one missing-driver finding. Kconfig text is read without comments and help blocks.

**4. [Reading] F013 additions.** `_defconfig` files count as uses; a bare undefined name in a Kconfig `depends`, `select`, `imply`, `if` or `default` line is reported like an undefined `CONFIG_` use; a `CONFIG_OBLFW_` token that ends with an underscore (the front half of a pasted name, as in the F004 prefix) is ignored; a symbol defined in several places is reported once when unused.

**5. [Rule 2 - missing critical checks] Stricter loading and one more finding.** `[limits]`, `[licences]`, `[bindings]`, `[roles]` and `[kconfig]` are validated (a whole-number limit of at least 1, extensions that start with a dot, safe relative paths, identifier and upper-case forms); a licence cell of a THIRD_PARTY.md row that cannot be parsed is its own finding (`row <name> licence <expr> cannot be parsed`), so an odd cell cannot pass by being unreadable. None of this changes a case the plan names.

**6. [Attribution]** The plan text names another model in its commit trailer rule; the commits carry the trailer of the model that wrote them, as the repository rules ask.

**Total deviations:** 1 blocking (tests adapted, Rule 3), 1 addition of strictness (Rule 2), 4 readings. **Impact:** none on scope; every acceptance criterion of the three tasks is met.

## Issues Encountered

- The whole suite now takes about 140 seconds because every case starts the tool as a subprocess; the plan's verify commands still work, but plan 08 may want to run the suite once in CI rather than per rule.
- No SPDX tag was missing in the real tree, so step 6 of Task 2 added nothing.

## Known Stubs

None.

## Threat Flags

None. T-06-01 (copyleft entering) is covered by the deny patterns on files and rows, the OR and AND tests and one test per copyleft family; T-06-02 (allow-list widened) by the exact five-identifier list, its reason comment and the test that reads the real file; T-06-03 (tag hidden or empty file) by the line 5 and line 6 pair and the 0 byte test; T-06-04 (part without a row) by `required_parts` from `west.yml` and `third_party`.

## Next Phase Readiness

Ready for plan 01-07. The tool prints findings sorted by rule, path, line and message (unchanged `main`), reads only (no file is written), and the layout tests run with `python -B -m unittest discover -s tests/layout -t tests/layout`. Plan 07 and 08 may rely on `required_parts()` and `board_files()` in `layout.py`, the `[licences]`, `[limits]`, `[bindings]`, `[roles]` and `[kconfig]` tables of `layout.toml`, and the new fixture helpers `fill`, `add_driver`, `drop_roles`, `board_node` and `put_overlay`.

Nothing was pushed (D-06); no remote was contacted, and no branch or worktree was created.

## Self-Check: PASSED

- Files exist: tools/lint/layout.py, tools/lint/layout.toml, tests/layout/_fixtures.py and the seven new rule test files.
- Commits exist on dev: 3277b30, eb211a2, b137b64.
- All acceptance criteria of the three tasks re-run after the last commit; plan-level verification (layout check exit 0 with no finding, 354 tests OK, `--list-rules` with F000 and F001 to F017) passes.
