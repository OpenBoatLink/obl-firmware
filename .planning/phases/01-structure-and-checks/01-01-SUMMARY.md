---
phase: 01-structure-and-checks
plan: 01
subsystem: infra
tags: [python-stdlib, tomllib, layout-check, generator, unittest]

requires: []
provides:
  - "tools/lint/layout.py: layout check with F000 (cannot run, exit 2) and F009 (folders listed in both directions), --root and --list-rules"
  - "tools/lint/layout.toml: the one table, scan skip lists and one [[folder]] row (path, purpose) per folder that exists"
  - "tools/lint/gen_architecture.py: folder-table generator with --check, atomic write"
  - "docs/architecture.md: hand-written layers, rules and obl-core boundary plus the generated folder table"
  - "tests/layout: fixture API (LayoutCase, build_good_tree, run_tool), F009 proof, coverage guard, real-tree tests"
affects: [01-02, 01-03, 01-04, 01-05, 01-06, 01-07, 01-08]

actuals:
  tokens: 12525
  tasks: 3
  commits: 3

tech-stack:
  added: []
  patterns:
    - "One TOML table is the only source; tools print <RULE> <path>[:<line>]: <message> and exit 0, 1 or 2"
    - "Rule test per file in tests/layout/rules, coverage guard compares --list-rules with those files"
    - "Fixture trees built from strings in a temp folder outside the repository, mutate one thing, expect one rule"
    - "Generated block between marker lines, one render function for write and --check, write through temp file and os.replace"

key-files:
  created:
    - tools/lint/layout.py
    - tools/lint/layout.toml
    - tools/lint/gen_architecture.py
    - docs/architecture.md
    - .gitattributes
    - tests/layout/_fixtures.py
    - tests/layout/test_coverage.py
    - tests/layout/test_real_tree.py
    - tests/layout/test_gen_architecture.py
    - tests/layout/rules/__init__.py
    - tests/layout/rules/test_F009_folders_listed.py
  modified:
    - .gitignore

key-decisions:
  - "layout.toml keys fixed: schema_version, [scan] skip_names and skip_prefixes, [[folder]] path and purpose; a missing purpose key is an F009 finding, a wrong type is exit 2"
  - "A path with a space or other odd character passes layout.py (safe_rel) but is refused by the generator (segment whitelist); the generator is the stricter reader"
  - "The fixture module renders the folder table on its own, so the generator tests compare two independent readings of the sort and format rule"
  - "The test of a Python without tomllib blocks the module through sys.modules and runs both tools, so the exit-2 path is proven without a second interpreter"

patterns-established:
  - "Rules are appended to RULES in the same commit as their test file, so the coverage guard is green at every commit"
  - "Later folders add their [[folder]] row to layout.toml and GOOD_FOLDERS in _fixtures.py in the same commit as their files"

requirements-completed: [STR-01, STR-02]

coverage:
  - id: D1
    description: "Layout check runs on the repository (exit 0, last line layout: ok) and F009 fires in both directions on fixture trees, with exit 2 and F000 when the table is missing, invalid or empty"
    requirement: "STR-02"
    verification:
      - kind: unit
        ref: "python -B -m unittest discover -s tests/layout -t tests/layout (tests/layout/rules/test_F009_folders_listed.py, tests/layout/test_real_tree.py)"
        status: pass
    human_judgment: false
  - id: D2
    description: "Placeholder folders and files removed; layout.toml lists exactly the folders that exist; no empty folder and no placeholder file"
    requirement: "STR-01"
    verification:
      - kind: unit
        ref: "tests/layout/test_real_tree.py#test_no_placeholder_file_in_the_repository, #test_no_empty_folder_in_the_repository"
        status: pass
    human_judgment: false
  - id: D3
    description: "Folder table in docs/architecture.md generated from layout.toml; --check exits 0 clean and 1 with OUTDATED after a purpose change; atomic write; sorted output"
    requirement: "STR-01"
    verification:
      - kind: unit
        ref: "tests/layout/test_gen_architecture.py (18 tests)"
        status: pass
    human_judgment: false
  - id: D4
    description: "The hand-written text of docs/architecture.md is accurate and readable for a contributor"
    verification: []
    human_judgment: true
    rationale: "Prose quality and fit with .planning/ARCHITECTURE.md is a judgment no test asserts"

duration: 25min
completed: 2026-12-20
status: complete
---

# Phase 1 Plan 01: Layout Check Chain Summary

**Layout check on a TOML folder table (F000, F009), a marker-based folder-table generator for docs/architecture.md with --check, and 52 standard-library tests that prove them, with the placeholder folders gone.**

## Performance

- **Duration:** about 25 min
- **Tasks:** 3 of 3
- **Files:** 12 created or modified outside `.planning`, 14 placeholder files removed
- **Commits:** 3 task commits

## Accomplishments

- Tracer: `layout.toml` -> `layout.py` (F009 both ways, F000 exit 2) -> 14 F009 tests -> generated table. It passed end to end before the generator and guards were added.
- Placeholders of D-12 removed: the three `boards/` placeholder folders, `drivers/`, `lib/`, `src/` and the workflows placeholder file. No empty folder and no `.gitkeep` outside `.planning` remains.
- `gen_architecture.py` writes the table through `tempfile.mkstemp` in the same folder and `os.replace`; `--check` writes nothing; CRLF is read and named in the OUTDATED line; rows in any order give identical bytes.
- `docs/architecture.md` (103 lines): what the firmware is, layers with include direction, rules of the code, the obl-core boundary, how to run the checks, and the generated table.
- `.gitignore` now ignores `build/`, `build-*/`, `twister-out*/`, `__pycache__/`, `*.pyc` and `.DS_Store`; `.gitattributes` holds `* text=auto eol=lf`.
- Guards: `test_coverage.py` (one test file per listed rule, with its own tests proving the guard fires) and `test_real_tree.py` (real repository passes, no absolute path in output, exit 2 cases, a missing `tomllib`, no placeholder file, snapshot of the repository equal before and after).

## Task Commits

1. **Task 1 (tracer): one rule end to end** - `2506f15` (feat)
2. **Task 2: generator and architecture text** - `a539f5b` (feat)
3. **Task 3: git settings, coverage guard, real-tree tests** - `1f6a39a` (test)

## Checks Run

| Check | Result |
|-------|--------|
| `python -B tools/lint/layout.py` | exit 0, `layout: ok (5 folders, 14 files)` |
| `python -B tools/lint/layout.py --list-rules` | two lines, F000 and F009 |
| `python -B tools/lint/gen_architecture.py --check` | exit 0, no output |
| `python -B -m unittest discover -s tests/layout -t tests/layout` | 52 tests, OK (F009: 14, generator: 18) |
| layout.py on a tree without layout.toml | exit 2, `F000 tools/lint/layout.toml is missing` |
| markers in docs/architecture.md | BEGIN 1, END 1 |
| `grep -c 'os.replace('` in gen_architecture.py | 1 |
| `wc -l docs/architecture.md` | 103 |
| `.gitignore` pattern count (5 expected) | 5 |
| `.gitattributes` exact line count | 1 |
| SPDX tag in every own source file | present in each |
| neutrality grep (local paths, drive letters, place or project names) over new files | no hits |

## Decisions Made

See `key-decisions` above. None of them needs `DECISIONS.md`; they are structure details of the check tools.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Misleading message when layout.toml has no [[folder]] key at all**
- **Found during:** Task 3 (the `test_F000_layout_toml_lists_no_folder` test)
- **Issue:** with no `[[folder]]` key the check printed `folder must be an array of tables` instead of `lists no folder`
- **Fix:** an absent or empty `folder` value is reported as `lists no folder` before the type check
- **Files modified:** tools/lint/layout.py
- **Commit:** 1f6a39a

### Acceptance criterion read literally

`git ls-files | grep -c '\.gitkeep'` prints 1, not 0: the only hit is `.planning/phases/.gitkeep`, a planning scaffold file outside this plan's scope and inside the skipped `.planning` folder. D-12 does not list it and it was left alone. The repository itself holds no placeholder file (tested by `test_no_placeholder_file_in_the_repository`).

### Tracer gate

The plan is `mode: interactive`, so the tracer gate asks for a human check after Task 1. `workflow.human_verify_mode` is `end-of-phase` and the tracer's `<verify>` is fully automated, so the executor re-ran that `<verify>` command after the Task 1 commit (passed: check exit 0, two rules listed, 14 tests) and continued, as the orchestrator asked for the complete plan. The human check stays with the end-of-phase verification.

**Total deviations:** 1 auto-fixed (1 bug), 1 criterion read with an explanation, 1 gate note. **Impact:** none on scope.

## Issues Encountered

- Git on the developer PC prints "LF will be replaced by CRLF" warnings on `git add` because of its line-ending setting. Files are LF in the working tree and in the commits; `.gitattributes` (Task 3) removes the cause for new checkouts.

## Known Stubs

None.

## Threat Flags

None. Mitigations of the plan's threat model are in place and tested: T-01-01 (unsafe paths exit 2 in both tools), T-01-02 (no absolute path in output, asserted in `expect` and `test_real_tree`), T-01-03 (only the marker block changes, atomic write).

## Next Phase Readiness

Ready for plan 01-02. Later plans append rules to `RULES` together with `tests/layout/rules/test_<ID>_*.py`, add their `[[folder]]` rows to `layout.toml` and `GOOD_FOLDERS`, and run `gen_architecture.py` in the same commit. F014 counts will need the file counts of `tests/layout` (4 files plus the rule files in `rules/`).

Nothing was pushed (D-06); no remote was contacted.

## Self-Check: PASSED

- Created files exist: layout.py, layout.toml, gen_architecture.py, docs/architecture.md, .gitattributes, _fixtures.py, test_coverage.py, test_real_tree.py, test_gen_architecture.py, rules/__init__.py, rules/test_F009_folders_listed.py (all present, tests run from them).
- Commits exist: 2506f15, a539f5b, 1f6a39a (`git log` on dev).
- All acceptance criteria of the three tasks re-run after the last commit; plan-level verification (layout check, `--check`, unittest discover) passes.
