---
phase: 01-structure-and-checks
plan: 05
subsystem: infra
tags: [python-stdlib, layout-check, source-scanner, component-table, unittest]

requires:
  - phase: 01-structure-and-checks
    provides: "plan 01 layout check, folder table and fixture API; plan 03 application source app/src/main.c"
provides:
  - "tools/lint/layout.py: source scanner (read_source, scan_text, owner_of, iter_sources) and the rules F001 to F008 and F012 next to F000 and F009"
  - "tools/lint/layout.toml: [rules] and [boards] settings and the component table with the one component app"
  - "tests/layout/_fixtures.py: clean tree with ten components, component(), put_c(), render_layout_toml(folders, components, extra, boards), LayoutCase helpers expect_at, expect_only, expect_cannot_run, comp, add_folder, write_table"
  - "tests/layout/test_scanner.py and nine rule test files"
affects: [01-06, 01-07, 01-08]

actuals:
  tokens: 25100
  tasks: 3
  commits: 3

tech-stack:
  added: []
  patterns:
    - "Splice first, then scan: backslash-newline pairs are removed with a line number kept per character, so tokens, directives and comments are read as the compiler reads them and every finding names the original line"
    - "Two views of one file: code (comments, strings and include operands blanked) and strs (comments blanked, strings kept); rules pick the view they need"
    - "Component table loaded and validated at start; every violation raises LayoutAbort and the tool exits 2 with one F000 line"
    - "A rule is appended to RULES in the same commit as its test file"

key-files:
  created:
    - tests/layout/test_scanner.py
    - tests/layout/rules/test_F001_include_direction.py
    - tests/layout/rules/test_F002_board_names.py
    - tests/layout/rules/test_F003_config_symbols.py
    - tests/layout/rules/test_F004_role_ifdef.py
    - tests/layout/rules/test_F005_plain_c_includes.py
    - tests/layout/rules/test_F006_obl_core_headers.py
    - tests/layout/rules/test_F007_roles_no_drivers.py
    - tests/layout/rules/test_F008_quoted_includes.py
    - tests/layout/rules/test_F012_no_heap.py
  modified:
    - tools/lint/layout.py
    - tools/lint/layout.toml
    - tests/layout/_fixtures.py

key-decisions:
  - "F006 leaves plain components to F005: an obl-core include in lib/ or third_party/ is one F005 line, not an F005 and an F006 line; F005 has no allowance, so nothing is weakened"
  - "A role including a driver interface is reported by F007 only; F001 skips the (role, driver) pair, as the plan asks"
  - "A quoted include is resolved relative to the including file's folder, then to the component folder, and the file name must match in letter case on every system (directory listing, not the file system's own lookup); a quoted include that is written with a backslash never resolves; any quoted include in a public header is a finding (a public header names other headers with angle brackets)"
  - "F012 also catches (malloc)(n), __builtin_malloc(n) and a define whose whole body is a heap name; a member call (obj.free, p->free, also over a line break) is not a heap call"
  - "Component rows are checked strictly: an unknown key, a path of '.', two components with one path, '*' mixed with names, or a public header that is not a plain header file name exits 2"
  - "A board name shorter than four characters exits 2 whether it comes from the short list or from boards/ and app/boards; the board dir and overlay roots are read from [boards] overlay_dirs and dts_roots with the defaults of the plan 06 contract, so plan 06 can add those keys without a clash"
  - "The success line now ends with the number of scanned source files: layout: ok (12 folders, 43 files, 1 sources)"

requirements-completed: [STR-02]

coverage:
  - id: D1
    description: "Each deliberate violation of the roadmap list is rejected with its own rule: wrong include direction F001, board name F002, board symbol F003, role condition F004, Zephyr or obl-core header in plain C F005, obl-core header outside the allowed components F006, role with a driver include F007, quoted include that leaves its folder F008, heap call F012"
    requirement: "STR-02"
    verification:
      - kind: unit
        ref: "python -B -m unittest discover -s tests/layout -t tests/layout (tests/layout/rules/test_F001 to test_F008 and test_F012, 126 tests)"
        status: pass
    human_judgment: false
  - id: D2
    description: "Every rule fires exactly at its boundary: free( vs freed(, my_free(, obj.free(, p->free(; malloc ( with a space; names in comments and strings; frame.h vs frame2.h; a board name as an identifier part vs inside a longer word"
    requirement: "STR-02"
    verification:
      - kind: unit
        ref: "tests/layout/rules/test_F012_no_heap.py, test_F001_include_direction.py#test_F001_boundary_frame_h_is_claimed_and_frame2_h_is_not, test_F002_board_names.py"
        status: pass
    human_judgment: false
  - id: D3
    description: "Encoding and line precision: BOM, CRLF and lone CR give the findings of LF text; invalid UTF-8 or NUL exits 2 with an F000 line that names the file; the finding line is the original line after a block comment, a continued line comment, a continued directive and CRLF"
    requirement: "STR-02"
    verification:
      - kind: unit
        ref: "tests/layout/test_scanner.py (ScannerTests, ReaderTests), F003, F004 and F012 line tests"
        status: pass
    human_judgment: false
  - id: D4
    description: "The check never passes by scanning nothing: no [[component]] row exits 2, a component whose folder is missing is an F009 finding, a source file in no component is an F001 finding"
    requirement: "STR-02"
    verification:
      - kind: unit
        ref: "tests/layout/test_scanner.py#ComponentTableTests"
        status: pass
    human_judgment: false
  - id: D5
    description: "The real repository passes: app/src/main.c is clean under all nine rules, with app allowed to include obl/base.h through its written reason"
    requirement: "STR-02"
    verification:
      - kind: unit
        ref: "python -B tools/lint/layout.py (exit 0); tests/layout/test_real_tree.py#test_repository_passes_the_check"
        status: pass
    human_judgment: false
  - id: D6
    description: "The scanner reads C the way a compiler does in every corner a real tree may meet (digraphs, trigraph, comments between # and include, splices inside tokens)"
    verification: []
    human_judgment: true
    rationale: "The scanner is exact for the cases the tests name; whether the set of cases is enough for future source files is a judgment that only grows clearer when real code arrives"

duration: 16min
completed: 2026-12-20
status: complete
---

# Phase 1 Plan 05: Source Scanner and Nine Source Rules Summary

**A UTF-8, splice-aware C scanner and a validated component table in the layout check, with the rules F001, F002, F003, F004, F005, F006, F007, F008 and F012, each proven by its own test file (214 tests in all).**

## Performance

- **Duration:** about 16 min (10:31 to 10:47 UTC)
- **Tasks:** 3 of 3
- **Files:** 3 modified, 10 created (outside `.planning`)
- **Commits:** 3 task commits

## Accomplishments

- **Scanner.** `read_source` decodes strict UTF-8 after removing one byte order mark, turns CRLF and lone CR into LF, and exits 2 with `F000 <path>: ...` on a NUL byte or invalid UTF-8. `scan_text` first removes backslash-newline pairs and remembers the original line of every character, then runs one state machine that yields the `code` view, the `strs` view and the include list `(line, form, operand)`. Include operands are read raw (an apostrophe inside `<...>` is not a character literal), and a comment between `#` and `include`, a `%:` digraph and the trigraph for the number sign are read as directives.
- **Component table.** `layout.toml` holds `[rules]` (prefixes, public folder, heap names, role and board symbol prefixes, folders that are not scanned), `[boards]` (the short list and the chip tokens) and one `[[component]]` row: `app`, level 7, kind `app`, `may_include = ["*"]`, `allow_obl_core = true` with a written reason (Phase 1 only, because `main.c` prints the library version through `obl/base.h`). Loading validates names, paths, levels, kinds, header names (one owner each), `may_include` (known names of the same or a lower level, or the single `"*"`), `share_with` and the reason that a non-glue, non-role allowance needs.
- **Rules.** F001 (direction by table, unclaimed header include, unclaimed header file, source in no component, computed include target), F002 (board names derived from `boards/<vendor>/<board>`, the overlay names without chip tokens and the short list, matched as identifier parts, case-insensitive, in code and strings), F003 (board, chip and architecture symbols), F004 (conditions on role symbols, on the logical directive line), F005, F006, F007, F008 (quoted include resolution, private header named from outside) and F012 (heap calls).
- **Fixtures.** The clean test tree now has ten components over the level table (library, two driver folders with a shared include, bus, two services, engine, two roles, app), six public headers and one clean source per component. Plan 06 builds on `component()`, `put_c()`, `LayoutCase.comp/add_folder/write_table` and `expect_at/expect_only`.

## Task Commits

1. **Task 1: scanner, component table, F005 and F008** - `dc3bb8e`
2. **Task 2: F001, F006 and F007** - `4b66587`
3. **Task 3: F002, F003, F004 and F012** - `67dc3fa`

## Checks Run

| Check | Result |
|-------|--------|
| `python -B tools/lint/layout.py` after each commit | exit 0, last line `layout: ok (12 folders, 43 files, 1 sources)` |
| `python -B tools/lint/layout.py --list-rules` | 11 lines: F000, F001 to F008, F009, F012 |
| `python -B tools/lint/gen_architecture.py --check` after each commit | exit 0 |
| `python -B -m unittest discover -s tests/layout -t tests/layout` | after Task 1: 117 tests OK; after Task 2: 158 OK; after Task 3: 214 OK |
| tests first (RED) | Task 1: 51 failures and 20 errors before the code; Task 2: 23 failures; Task 3: 81 failures; all green after the code |
| test counts per file | scanner 36, F001 18, F002 15, F003 10, F004 12, F005 10, F006 13, F007 10, F008 19, F012 19 |
| coverage guard (one test file per listed rule) | passes (in the suite) |
| `grep -c '^\[\[component\]\]' tools/lint/layout.toml` | 1; the `app` row has a non-empty `obl_core_reason` |
| import lines of `layout.py` | argparse, os, posixpath, re, sys, pathlib, tomllib: standard library only (also asserted in test_scanner.py) |
| Python without `tomllib` | both tools exit 2 with one line naming 3.11 (existing test in test_real_tree.py, still green) |
| neutrality grep (user names, drive letters, local paths) over the changed files | no hit |
| line endings of the changed files | LF only |
| role includes a driver header | exactly one finding line, rule F007 (asserted with `expect_only`) |
| two components claim one public header | exit 2, `F000` line names the header (asserted) |

## Decisions Made

See `key-decisions`. The one exception that plan 08 writes into `DECISIONS.md`: F006 allows the component `app` to include obl-core headers, with the reason in the table, until Phase 5.

## Deviations from Plan

### Auto-fixed Issues

None needed: every plan step could be done as written.

### Reading and additions inside the plan's scope

**1. [Rule 2 - missing critical checks] Table and scanner strictness beyond the listed cases**
- **Found during:** Task 1 and Task 3
- **Issue:** the plan lists the component and scanner checks but leaves some ways open to hide a violation or to misread a table (T-05-01, T-05-02, T-05-05).
- **Fix:** an unknown component key, a component path of `.`, two components with one path, a public header name that is not a plain `.h` file name, a board name under four characters from any source, `(malloc)(n)`, `__builtin_malloc(n)` and a define whose body is a heap name, and a letter-case mismatch in a quoted include are all refused; none of them changes a case that the plan names.
- **Files modified:** tools/lint/layout.py (tests in the matching test files)
- **Commits:** dc3bb8e, 67dc3fa

**2. [Reading] F006 and plain components**
- The plan's F006 text does not say what happens to an obl-core include in a plain component, which F005 already refuses. F006 skips plain components so a line is reported once (asserted in both the F005 and the F006 test files).

**3. [Reading] F001 text before F001 is listed**
- Task 1 prints two F001 messages (a source file in no component, a computed include target) as the plan says, but `F001` is appended to `RULES` in Task 2 together with its test file, so the coverage guard was green at every commit.

**4. [Attribution]** The plan text names another model in its commit trailer rule; the commits carry the trailer for the model that wrote them, as the repository rules ask.

**Total deviations:** 1 addition of strictness (Rule 2), 3 readings. **Impact:** none on scope; every plan acceptance criterion is met.

## Issues Encountered

- My first edit scripts wrote CRLF into the working tree on Windows; I rewrote the six files with LF before the first commit (git also normalises through `.gitattributes`). Later edits wrote LF directly.
- The fixture folder name `b1` in one F003 test tripped the new four-character rule for derived board names; the test now uses `b1_board`.

## Known Stubs

None.

## Threat Flags

None. T-05-01 (hiding a violation) is covered by the splice-first scanner, both views, line-ending and BOM handling, and exit 2 on undecodable files, each with a test and a near miss; T-05-02 by the strict table loader and the written reason of the `app` allowance; T-05-04 by relative paths only (asserted in every `expect_*` helper); T-05-05 by exit 2 without a component row, the F009 finding for a missing component folder and the F001 finding for a source file in no component.

## Next Phase Readiness

Ready for plan 01-06. It reads the component table through the names `Table.components`, `Table.rules`, `Table.boards`, `Component.kind/path/level/...`, `read_source`, `scan_text` (views `code` and `strs`, `line_at`, `includes`), `owner_of` and `iter_sources`, and it extends the fixtures with `component()`, `put_c()` and the `LayoutCase` helpers. `COMPONENT_KEYS` in `layout.py` lists the allowed component keys; add a key there if a later rule needs one. `non_component_roots` makes the files below `tests`, `tools`, `boards`, `dts` and `docs` unscanned by the source rules (F015 and F016 walk them on their own).

Nothing was pushed (D-06); no remote was contacted, and no branch or worktree was created.

## Self-Check: PASSED

- Files exist: tools/lint/layout.py, tools/lint/layout.toml, tests/layout/_fixtures.py, tests/layout/test_scanner.py and the nine rule test files (all present, run by the suite).
- Commits exist on dev: dc3bb8e, 4b66587, 67dc3fa.
- All acceptance criteria of the three tasks re-run after the last commit; plan-level verification (layout check exit 0, `--list-rules` with F000, F001 to F009 and F012, 214 tests OK, one test file per rule id) passes.
