---
phase: 01-structure-and-checks
plan: 08
subsystem: infra
tags: [github-actions, zephyr, devcontainer, python-stdlib, setup-check, readme, decisions]

requires:
  - phase: 01-structure-and-checks
    provides: "plan 02 container image reference with digest; plan 03 west.yml, app and module; plan 04 T-Beam board; plans 05 to 07 layout check, size check, manifest check and their commands"
provides:
  - ".github/workflows/ci.yml: job checks, then job build (needs: checks) for native_sim/native/64, wio_tracker_l1/nrf52840 and t_beam_1w/esp32s3/procpu in the Zephyr CI container; RAK4631 as a switched-off comment line"
  - ".devcontainer/devcontainer.json: same image string as CI, SDK folder of SDK 1.0.1"
  - "tools/lint/setup_check.py (rules S000 to S012) and tests/layout/test_setup_check.py (88 tests): README, CI and container kept equal, workflow rules enforced"
  - "README with the Phase 1 status, the setup block between the SETUP markers, build, size-check and check commands"
  - "DECISIONS.md section with the two first-build results and the Phase 1 decisions; CHANGELOG.md bullets under 0.1.0 (not released)"
affects: [phase-02, first-ci-run]

actuals:
  tokens: 17100
  tasks: 3
  commits: 3

tech-stack:
  added: []
  patterns:
    - "Workflow read as text with regular expressions and checked by a permanent stdlib tool; no YAML library in the repository"
    - "Build log written by redirection and printed afterwards, never piped, so a failed build fails the step"
    - "Matrix values reach run steps only through env; expression markers appear only in concurrency, if, env and with"

key-files:
  created:
    - .github/workflows/ci.yml
    - .devcontainer/devcontainer.json
    - tools/lint/setup_check.py
    - tests/layout/test_setup_check.py
  modified:
    - README.md
    - tools/lint/layout.toml
    - docs/architecture.md
    - CHANGELOG.md
    - .planning/DECISIONS.md

key-decisions:
  - "ci.yml names no shell and has no defaults block: its decisive steps contain no pipe, so bash -e is enough; the log of a build is written by redirection"
  - "S002 requires only west init -l, west update and west build in CI; west packages pip and west sdk install are README steps that CI does not run, because the container image carries the Python requirements and the SDK (the documented difference, written in the README and in ci.yml)"
  - "setup_check.py also requires native_sim/native/64 in the matrix and the job checks to exist, and refuses any action that is not first-party (owner actions), beyond the cases the plan names"
  - "A published run of the workflow is the only proof of the builds: nothing in this plan claims it works"

requirements-completed: [STR-03, STR-04, STR-05]

coverage:
  - id: D1
    description: "ci.yml has exactly the jobs checks and build, build needs checks, the container image carries tag v0.30.0 and the digest, the matrix is exactly the three board qualifiers, permissions are contents read, triggers are push (dev, main) and manual start, three action references are full commits, the RAK4631 appears once as a comment"
    requirement: "STR-05"
    verification:
      - kind: command
        ref: "plan Task 1 automated check (text layer; yaml parse: done) and tools/lint/setup_check.py exit 0"
        status: pass
    human_judgment: false
  - id: D2
    description: "The workflow builds the three targets on Zephyr v4.5.1 in the container, passes the size check on the two boards, and native_sim prints the line oblfw x.y.z obl-core x.y.z spec 0.7.1"
    requirement: "STR-05"
    verification: []
    human_judgment: true
    rationale: "No GitHub Actions run and no container are possible on the development PC; nothing is pushed (D-06). Only the first CI run after the push proves it."
  - id: D3
    description: "The workflow runs the manifest check workspace layer and west manifest --validate after west update, and the size check on each board build"
    requirement: "STR-03, STR-04"
    verification:
      - kind: command
        ref: "text of ci.yml (steps read by hand, S002 passes); the commands themselves are covered by tests/layout/test_manifest_check.py and tools/footprint/test_measure.py"
        status: pass
    human_judgment: true
    rationale: "The wiring is checked as text; its run on fetched sources happens in the first CI run."
  - id: D4
    description: "setup_check.py reports each of S001 to S012 and exit 2 for a missing or empty input, and keeps README, workflow and container equal"
    requirement: "STR-03"
    verification:
      - kind: unit
        ref: "tests/layout/test_setup_check.py (88 tests); python -B tools/lint/setup_check.py exit 0 on the real tree"
        status: pass
    human_judgment: false
  - id: D5
    description: "devcontainer.json is plain JSON with the same image string as ci.yml and the SDK folder"
    requirement: "STR-05"
    verification:
      - kind: unit
        ref: "json.load in the Task 1 check; S003, S004 and S009 in setup_check.py"
        status: pass
    human_judgment: false
  - id: D6
    description: "README states D-15, D-16 and D-17 with the setup block; DECISIONS.md and CHANGELOG.md record the Phase 1 results in neutral wording"
    verification:
      - kind: command
        ref: "grep counts of the markers and commands, path and name grep over README.md, DECISIONS.md, CHANGELOG.md (no hit), 12 bullets under 0.1.0"
        status: pass
    human_judgment: false

duration: 20min
completed: 2026-12-20
status: complete
---

# Phase 1 Plan 08: CI, container, README and setup check Summary

**A CI workflow (checks, then three board builds in the Zephyr container with size check, manifest workspace layer and a native_sim run), the matching dev container, a README with the setup block, and a stdlib setup check with 88 tests that keeps the three equal; written and checked as text and YAML only, it has not run.**

## Performance

- **Duration:** about 20 min (11:47 to 12:07 UTC)
- **Tasks:** 3 of 3
- **Files:** 4 created, 5 modified (outside this summary)
- **Commits:** 3 task commits

## Accomplishments

- **Workflow (STR-05, STR-03, STR-04).** `ci.yml` triggers on push to `dev` and `main` and on manual start only, with `contents: read`, a concurrency group and no secret. Job `checks` runs the Python version guard, `layout.py`, `gen_architecture.py --check`, `manifest_check.py` (text layer), `setup_check.py` and the two test suites. Job `build` (`needs: checks`, image `ghcr.io/zephyrproject-rtos/ci:v0.30.0@sha256:33c6750a...` copied character for character from the `zephyr` job of obl-core) runs a matrix of `native_sim/native/64`, `wio_tracker_l1/nrf52840` and `t_beam_1w/esp32s3/procpu`. Each entry: checkout at `ws/obl-firmware`, `safe.directory`, `west init -l` and `west update --narrow -o=--depth=1`, the manifest check workspace layer and `west manifest --validate`, the build with its log written by redirection, then the size check (the two boards) or the executable size, a run under `timeout 10` and a `grep -E` for the version line (`native_sim`), and an artifact upload of the build log. The RAK4631 is one commented matrix line, switched off until Phase 2 (D-08).
- **Container (D-15).** `devcontainer.json` is plain JSON: the same image string, `ZEPHYR_SDK_INSTALL_DIR` at the SDK 1.0.1 folder, the parent folder of the repository mounted as the west workspace, `*` as a git safe directory.
- **Setup check (D-17).** `tools/lint/setup_check.py` has S000 to S012 (13 lines from `--list-rules`): README block and its four commands, CI commands, image equality, SDK version equality, matrix boards against `budgets.toml` as exact strings, the commented RAK4631 line, triggers and branches, event data and expressions in run text, container JSON, full-commit action pins, permissions, and `needs: checks`. It exits 2 on any missing or empty input and never passes by finding nothing. 88 tests, five mutation spot checks each made 1 to 7 tests fail.
- **README (D-16, D-17).** Status of Phase 1, board notes (RAK4631 "built in CI from Phase 2, not tested on hardware"; T-Beam minimal), folders (pointing to the generated table), the setup block between `<!-- BEGIN SETUP -->` and `<!-- END SETUP -->` with the five commands, the three build commands, how to run `native_sim`, the size check, the six check commands, and the one documented difference between README and CI.
- **Records (D-01, D-02, D-09, D-10, D-14).** `DECISIONS.md` has the section "First builds and Phase 1 decisions" (two first-build results on Zephyr 4.4.2 with sizes and the comma pitfall, pin policy with the full `obl-core` hash, the F006 allowance of `app`, the licence allow-list and the Clear BSD note for Phase 4, the T-Beam stock partition include, the provisional budgets with the headroom rule, what is proven where). `CHANGELOG.md` holds 12 bullets under 0.1.0 (not released).

## Task Commits

1. **Task 1: CI workflow and dev container** - `3f7a406` (ci)
2. **Task 2: README setup block, setup check and its tests** - `83653bc` (docs); tests written first and seen to fail (86 of 88 failed with no tool), then green apart from the two real-repository tests, which pass once the README had its block
3. **Task 3: Results, change log, battery** - `6a7ded5` (docs)

## Checks Run

| Check | Result |
|-------|--------|
| Task 1 automated check (jobs exactly checks and build, needs, image prefix, three boards, permissions, triggers, SDK env, JSON equality) | `text checks: ok` |
| `yaml parse` of `ci.yml` (PyYAML importable) | `yaml parse: done`; `jobs` = build, checks; triggers push (dev, main) and workflow_dispatch; 8 steps in build |
| `grep -n rak4631 ci.yml` | one line (104), a comment |
| `grep -c -E 'uses: .*@[0-9a-f]{40}' ci.yml` | 3, no tag reference |
| expression markers | only in `concurrency`, `env` and `with` keys; none in a run step (read by hand, and S008 passes) |
| line endings of ci.yml, devcontainer.json, README.md, DECISIONS.md, CHANGELOG.md | LF only |
| `tools/lint/setup_check.py` on the real tree | exit 0, `setup: ok` |
| `setup_check.py --list-rules \| wc -l` | 13 |
| `tests/layout/test_setup_check.py` | 88 tests OK |
| `grep -c 'BEGIN SETUP' README.md`, `grep -c 'END SETUP' README.md` | 1, 1; block holds `west packages pip --install` and `west sdk install --version 1.0.1` |
| `ls tests/layout/*.py \| wc -l` (F014 limit 20) | 7 |
| path and name grep over README.md, DECISIONS.md, CHANGELOG.md, ci.yml, devcontainer.json (drive letters, home folders, user names, other firmware projects) | no hit |
| CHANGELOG bullets under 0.1.0 | 12 |
| Task 3 battery: `layout.py` | exit 0, `layout: ok (15 folders, 59 files, 1 sources)` |
| `gen_architecture.py --check` | exit 0 |
| `manifest_check.py` | exit 0, `manifest: ok (2 projects)` |
| `setup_check.py` | exit 0 |
| `python -B -m unittest discover -s tests/layout -t tests/layout` | exit 0, 485 tests OK (173 s); also after Task 1 (397 OK) and after Task 2 (485 OK) |
| `python -B -m unittest discover -s tools/footprint -t tools/footprint` | exit 0, 45 tests OK |
| `git status --short` after the battery | only the two edited files before the last commit, then only `.planning/milestone.lock` (untracked, left alone) |
| remotes | `origin/dev` 2b17161 and `origin/main` 7de3d1e, unchanged; nothing pushed; `git -C ../obl-core status --short` shows only `?? .planning/milestone.lock` |
| action commits re-resolved with `gh api repos/<owner>/<repo>/commits/<tag> --jq .sha` | checkout v7.0.1 = 3d3c42e5aac5ba805825da76410c181273ba90b1 and upload-artifact v7.0.2 = cf430e030ddbb5b0abf93d22962f4752f3646cd9, both equal to the plan's facts (read-only lookups) |

## What the first CI run must prove

The workflow has **not run**. Its first run happens after the user pushes obl-core and obl-firmware (D-06), and obl-core `dev` must be pushed first or together, or `west update` fails at the pinned obl-core commit. That run decides:

1. A3: a Zephyr module without CMake and Kconfig files of its own is accepted on v4.5.1.
2. A4 and A5: the T-Beam board builds on v4.5.1 for `esp32s3/procpu`, and whether a build without wireless needs a blob.
3. A6, A7 and A12: the ESP32-S3 region names of `budgets.toml` match the linker table (a wrong name is exit 2), the last table counts for a two-pass link, and the provisional limits are replaced by measured size plus the headroom rule.
4. A11: the overlay file names `native_sim_native_64.overlay` and `wio_tracker_l1_nrf52840.overlay` are picked up.
5. The container: the digest resolves, SDK 1.0.1 is found through `ZEPHYR_SDK_INSTALL_DIR`, checkout and upload actions run inside it (they need Node), and the image's Python requirements fit Zephyr v4.5.1.
6. `west update --narrow -o=--depth=1` fetches a pinned commit by hash, and the manifest check workspace layer and `west manifest --validate` pass.
7. The `native_sim` step: the executable runs on the runner, its output reaches the redirected file before the timeout ends it, and the version line matches.
8. The pinned actions and the whole workflow syntax as GitHub reads it.

## Decisions Made

See `key-decisions`. For STATE: the first CI run is the proof for every item above.

## Deviations from Plan

### Readings inside the plan's scope

**1. [Reading] README versus CI commands.** The plan's must-have says the README commands "exist in CI"; the behaviour list asks S002 only for `west init -l`, `west update` and `west build`, and research question 6 says CI does not run pip or the SDK step because the image carries them. The tool follows the behaviour list; the README and the workflow header state the difference.

**2. [Reading] Extra strictness.** `setup_check.py` also requires the entry `native_sim/native/64` in the matrix, the job `checks`, and first-party actions (owner `actions`); each has a test. A job-level `permissions` block must also be exactly `contents: read`. None of this changes a case the plan names.

**3. [Reading] No shell and no defaults in ci.yml.** The plan says the workflow names no shell; obl-core's file sets `defaults: run: shell: bash`. This file follows the plan, and its decisive steps use no pipe.

**4. [Attribution]** The plan text names another model in its commit trailer rule; the commits carry the trailer of the model that wrote them, as the repository rules ask.

No action commit was re-resolved to a different value, no step failed, and no auto-fix was needed. **Total deviations:** 0 auto-fixes, 4 readings.

## Issues Encountered

None. The whole layout suite now runs 485 tests in about 170 s.

## Authentication Gates

None. Only read-only `gh api` lookups were made.

## Known Stubs

None.

## Threat Flags

None. T-08-01 (moved tags): all three action references are full commits (S010), the image carries tag and digest, and layer B compares every fetched project with its pin after `west update`. T-08-02: `contents: read`, no secret, `persist-credentials: false` (S011). T-08-03: no event data anywhere in the file and no expression in run text (S008). T-08-04: build log by redirection, no pipe in a deciding step. T-08-05: neutrality grep with no hit. T-08-06: `setup_check.py` compares commands, image, SDK version, boards and triggers. T-08-SC: no package install is run by this plan or by CI.

## Next Phase Readiness

Phase 1 has all eight plans. The user pushes obl-core `dev` and then obl-firmware `dev` to start the first CI run (D-06); the items above are what to read in its log. Phase 2 (flash map, bootloader, radio and board spikes) switches the RAK4631 on with its overlay and replaces the provisional limits.

Nothing was pushed, and no branch, worktree or copy was created.

## Self-Check: PASSED

- Files exist: `.github/workflows/ci.yml`, `.devcontainer/devcontainer.json`, `tools/lint/setup_check.py`, `tests/layout/test_setup_check.py`, README, CHANGELOG, DECISIONS.
- Commits exist on dev: 3f7a406, 83653bc, 6a7ded5.
- All acceptance criteria of the three tasks re-run after the last commit; the plan-level verification passes.
