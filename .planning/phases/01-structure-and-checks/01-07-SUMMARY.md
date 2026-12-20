---
phase: 01-structure-and-checks
plan: 07
subsystem: infra
tags: [python-stdlib, size-check, budgets, manifest-drift, west-manifest, unittest]

requires:
  - phase: 01-structure-and-checks
    provides: "plan 03 west.yml and THIRD_PARTY.md; plan 05 and 06 layout check, fixture API (REPO), layout.toml and the folder-table generator"
provides:
  - "tools/footprint/measure.py: size check (rules B000 to B002); reads the last Memory region table of a build log and compares the summed regions with budgets.toml"
  - "tools/footprint/budgets.toml: limits with reasons and a provisional list for wio_tracker_l1/nrf52840 and t_beam_1w/esp32s3/procpu (role set base)"
  - "tools/lint/manifest_check.py: manifest drift check, layer A (text) and layer B (--workspace); rules M000 to M010"
  - "tools/footprint/test_measure.py (45 tests) and tests/layout/test_manifest_check.py (43 tests)"
  - "layout.toml row tools/footprint and the regenerated folder table"
affects: [01-08]

actuals:
  tokens: 17000
  tasks: 2
  commits: 2

tech-stack:
  added: []
  patterns:
    - "A budget file is validated as a whole before use: schema version, every entry, every limit a positive whole number with a non-empty reason, unknown keys refused; any violation is exit 2 with one B000 line"
    - "The check never passes by finding nothing: no table, an empty table, a log of 0 bytes, an unknown board or role set and a missing region are each exit 2"
    - "west.yml is read with a strict line grammar (no YAML library); filter keys are recognised on their own and give M005, any other unknown line aborts with the line number"
    - "Layer B builds the folder from the manifest only after a safe-relative-path check, and runs git with an argument list and no shell; a tag pin is compared through <tag>^{commit}"

key-files:
  created:
    - tools/footprint/measure.py
    - tools/footprint/budgets.toml
    - tools/footprint/test_measure.py
    - tools/lint/manifest_check.py
    - tests/layout/test_manifest_check.py
  modified:
    - tools/lint/layout.toml
    - docs/architecture.md

key-decisions:
  - "Wio flash limit 655360 B (640 KiB) with the D-10 rule in words (bootloader, both image copies, record); Wio RAM limit 24576 B and both T-Beam limits (1048576 B flash, 131072 B RAM) are provisional with the headroom rule (measured size rounded up to the next KiB plus 25 percent) written in the reason"
  - "The T-Beam flash reason says the value is not a D-10 value and cannot be derived before the Phase 2 flash map (no flash map, bootloader size or record size, D-09)"
  - "measure.py validates every entry of the budgets file, not only the selected one, so a bad limit anywhere is exit 2; a region that appears twice in the last table is exit 2 instead of being overwritten"
  - "manifest_check.py: duplicate keys inside a project, a section out of order and any unknown line are exit 2; a block list under a forbidden key is absorbed so it gives one M005 and no wrong allow-list entries"
  - "Layer B requires a .git entry in the project folder, so a folder inside some other repository is never read through its parent"

requirements-completed: [STR-03, STR-04]

coverage:
  - id: D1
    description: "measure.py compares the summed flash and RAM regions of the last Memory region table with the limits of the board and role set; a tiny limit exits 1 with B001 or B002; equal to the limit passes and one byte more fails, in bytes and after unit conversion (640 KB against 655360 B, 641 KB fails)"
    requirement: "STR-04"
    verification:
      - kind: unit
        ref: "tools/footprint/test_measure.py (PassAndFailTests: 9 tests; python -B -m unittest discover -s tools/footprint -t tools/footprint, 45 tests)"
        status: pass
    human_judgment: false
  - id: D2
    description: "A log without a table, a log of 0 bytes, a header without rows, an unknown board, an unknown role set, a missing region, a limit of 0 or below, a limit that is not an integer, a missing or empty reason, an unknown key and a missing budgets file each exit 2 with one B000 line; two tables use the last; output is identical on two runs and holds no absolute path"
    requirement: "STR-04"
    verification:
      - kind: unit
        ref: "tools/footprint/test_measure.py (LogParsingTests, BudgetErrorTests, OutputTests)"
        status: pass
    human_judgment: false
  - id: D3
    description: "The real budgets.toml: Wio flash limit 655360, every limit positive with a reason, both flash reasons name D-10 and the words image copies, the T-Beam flash reason says it is provisional and replaced by the flash map of Phase 2, native_sim has no entry, a synthetic log of 1 B per region passes for each board"
    requirement: "STR-04"
    verification:
      - kind: unit
        ref: "tools/footprint/test_measure.py#RealBudgetsTests (9 tests)"
        status: pass
    human_judgment: false
  - id: D4
    description: "manifest_check layer A refuses revisions of 39 or 41 digits, uppercase digits, branch names and a tag for zephyr (M002), a missing or malformed zephyr version comment (M003), a missing or empty name-allowlist (M004), filter keys (M005), a missing or non-https url (M006), duplicate names (M007), a missing self path (M008), a missing revision (M001); the real west.yml passes; empty, comments-only, no-project and unparsable files exit 2 with M000"
    requirement: "STR-03"
    verification:
      - kind: unit
        ref: "tests/layout/test_manifest_check.py (LayerARevisionTests, LayerAStructureTests, LayerAUnreadableTests)"
        status: pass
      - kind: command
        ref: "python -B tools/lint/manifest_check.py (exit 0, manifest: ok (2 projects))"
        status: pass
    human_judgment: false
  - id: D5
    description: "manifest_check layer B finds a project HEAD that differs from the pin or a missing folder (M009), a zephyr VERSION that disagrees with or is missing from the version comment (M010), compares a tag pin with the commit of the tag, never follows an unsafe path, and exits 2 when git or the workspace folder is missing; proven on temporary git repositories outside the repository, no network"
    requirement: "STR-03"
    verification:
      - kind: unit
        ref: "tests/layout/test_manifest_check.py#LayerBTests (13 tests)"
        status: pass
    human_judgment: false
  - id: D6
    description: "The region names of the T-Beam table, the second-pass total of the T-Beam link, and the provisional RAM and flash values match what the first CI build on Zephyr v4.5.1 prints; layer B is wired into CI after west update (plan 08)"
    verification: []
    human_judgment: true
    rationale: "Assumptions A6, A7 and A12 stay open until the first CI log exists; the wiring belongs to plan 08. Both tools fail loudly (exit 2) on a wrong region name."

duration: 22min
completed: 2026-12-20
status: complete
---

# Phase 1 Plan 07: Size check and manifest drift check Summary

**`measure.py` reads the last linker table of a build log and fails over a per-board flash or RAM limit from `budgets.toml` (B001, B002, never passing on missing data), and `manifest_check.py` refuses a `west.yml` with a moving pin in text and a fetched workspace whose HEAD or Zephyr version differs from it, 88 tests in all.**

## Performance

- **Duration:** about 22 min (11:23 to 11:45 UTC)
- **Tasks:** 2 of 2
- **Files:** 5 created, 2 modified (outside `.planning`)
- **Commits:** 2 task commits

## Accomplishments

- **Size check (STR-04).** `python -B tools/footprint/measure.py --log FILE --board QUALIFIER [--set base] [--budgets FILE]` finds the last line that starts with `Memory region`, reads the following rows (`NAME: used unit size unit percent%`, units B, KB, MB, GB in steps of 1024, CRLF and invalid UTF-8 tolerated), sums the regions that the board entry names and prints one report line per build, for example `wio_tracker_l1/nrf52840/base: flash 23072 B of 655360 B (3.5%), ram 6080 B of 24576 B (24.7%) (provisional)`, then the findings sorted by rule and `footprint: ok (...)` or `footprint: <k> finding(s)`. Exit 0, 1 (B001 flash, B002 RAM) or 2 (B000).
- **Budgets (D-10).** `budgets.toml` holds the Wio flash limit 655360 B (640 KiB) with the D-10 rule in words, and provisional values for the Wio RAM (24576 B, about four times the 6080 B measured), the T-Beam flash (1 MiB, not a D-10 value, replaced by the Phase 2 flash map) and the T-Beam RAM (128 KiB), each with a reason and the headroom rule (measured size rounded up to the next KiB plus 25 percent). `native_sim` has no entry. The file is validated as a whole at every run.
- **Manifest layer A (STR-03).** `python -B tools/lint/manifest_check.py` reads `west.yml` with a strict line grammar and gives M001 to M008 as listed in the plan; the real file passes (`manifest: ok (2 projects)`). Findings are sorted by line and rule; two runs print the same bytes; CRLF gives the same result.
- **Manifest layer B.** With `--workspace DIR` it runs `git rev-parse HEAD` in each project folder (argument list, no shell, folder below the workspace only after a safe-relative-path check), compares it with the pin (a tag pin through `<tag>^{commit}`) and compares `VERSION` of zephyr with the version comment (M009, M010). Plan 08 runs it after `west update`, together with `west manifest --validate`.
- **Real linker output.** One run of `measure.py` against the table of the first-build check (Zephyr 4.4.2, `nrf52840dk/nrf52840`, empty application) read it correctly: FLASH 23072 B of 1 MB and RAM 6080 B of 256 KB, giving 3.5 percent of the Wio flash limit and 24.7 percent of the provisional RAM limit, exit 0. This proves the row format for an ARM target on the older Zephyr only; the Wio and T-Beam builds on v4.5.1 are proven by CI.

## Task Commits

1. **Task 1: Size check and budgets** - `8cd7060`
2. **Task 2: Manifest drift check, layers A and B** - `7207805`

## Checks Run

| Check | Result |
|-------|--------|
| tests first (RED) | Task 1: 32 failures and 10 errors with no tool; Task 2: 51 failures with no tool; green after the code |
| `python -B -m unittest discover -s tools/footprint -t tools/footprint` | 45 tests OK (plan asks for at least 18) |
| `python -B -m unittest discover -s tests/layout -t tests/layout -p test_manifest_check.py` | 43 tests OK (plan asks for at least 24) |
| `python -B -m unittest discover -s tests/layout -t tests/layout` (whole suite, after Task 1 and after Task 2) | 354 OK, then 397 OK |
| `python -B tools/lint/layout.py` after each commit | exit 0, `layout: ok (13 folders, 55 files, 1 sources)` after the last |
| `python -B tools/lint/gen_architecture.py --check` after each commit | exit 0 (the table was regenerated in the Task 1 commit) |
| `measure.py --list-rules` | B000, B001, B002 |
| `manifest_check.py --list-rules \| wc -l` | 11 (M000 to M010) |
| `manifest_check.py` on the real tree | exit 0, `manifest: ok (2 projects)` |
| `grep -c flash_max_reason budgets.toml` / `ram_max_reason` | 2 / 2 |
| `grep -n 'flash_max = 655360'` and `grep -n '_max = 0'` | one hit (Wio) / none |
| `ls tests/layout/*.py \| wc -l` (F014 limit 20) | 6 source files |
| mutation spot checks | `>` to `>=` in the limit test: 4 tests fail; `head != want` made inert: 2 fail; hash pattern widened to upper case: 1 fails; each file restored byte for byte |
| neutrality grep (user names, drive or user paths, other firmware names, place names) over the new files | no hit |
| line endings | LF only |
| `git status --short` after the checks | only `.planning/milestone.lock` (untracked, left alone) |

## Decisions Made

See `key-decisions`. For `DECISIONS.md` (plan 08): the Phase 1 limits and the rule that they are replaced by measured values plus 25 percent after the first CI run (and, from Phase 2, by values derived from the flash map).

## Deviations from Plan

### Readings inside the plan's scope

**1. [Reading] Whole-file budget validation.** The plan names the cases that exit 2; the tool validates every entry of the file at each run, not only the selected one, because a zeroed or reasonless limit for another board is the same tampering (T-07-01). It also refuses unknown keys, a wrong `schema_version`, an empty or duplicated region list and a region that appears twice in the last table.

**2. [Reading] Layer A strictness.** Besides the cases in the plan, a duplicate key inside a project, a section out of order and a project path outside the grammar's value shapes are exit 2. A block list under a forbidden key is absorbed so that it yields exactly one M005 and no false allow-list entries.

**3. [Reading] Layer B details.** A project folder must hold a `.git` entry (a folder without it gets M009, so a checkout inside some other repository is never read through its parent); M010 is reported only when the zephyr folder exists and the version comment parses (otherwise M009 or M003 already say so); a tag that does not exist in the folder is M009.

**4. [Attribution]** The plan text names another model in its commit trailer rule; the commits carry the trailer of the model that wrote them, as the repository rules ask.

**Total deviations:** 0 auto-fixes, 3 readings, 1 attribution note. **Impact:** none on scope; every acceptance criterion of both tasks is met.

## Issues Encountered

- The whole layout suite now takes about 150 seconds (397 tests); plan 08 should run it once in CI.
- The plan's Task 2 verify command ends with the full suite after a filtered one; both were run.

## Known Stubs

None.

## Threat Flags

None. T-07-01 is covered by the whole-file validation and the test over the real file; T-07-02 by M002 and the HEAD comparison of layer B; T-07-03 by tolerant log decoding and exit 2 on any line outside the grammar; T-07-04 by the safe-path check, the argument-list git call and a test that an unsafe path is never followed; T-07-05 by relative paths and base names, asserted in tests.

## Next Phase Readiness

Ready for plan 01-08 (CI). Its jobs call `python3 -B tools/footprint/measure.py --log LOG --board QUALIFIER [--set base] [--budgets FILE]` once per board key of `budgets.toml` (`wio_tracker_l1/nrf52840`, `t_beam_1w/esp32s3/procpu`; `native_sim` has no entry) and `python3 -B tools/lint/manifest_check.py` in the checks job and again with `--workspace` after `west update`, next to `west manifest --validate`. Open until the first CI log: A6 (T-Beam region names; a wrong name is exit 2), A7 (last table counts for a two-pass link) and A12 (provisional values).

Nothing was pushed (D-06); no remote was contacted, and no branch or worktree was created.

## Self-Check: PASSED

- Files exist: tools/footprint/measure.py, budgets.toml, test_measure.py, tools/lint/manifest_check.py, tests/layout/test_manifest_check.py.
- Commits exist on dev: 8cd7060, 7207805.
- All acceptance criteria of both tasks re-run after the last commit; plan-level verification (both suites OK, layout check exit 0, `--list-rules` outputs, commits on dev only) passes.
