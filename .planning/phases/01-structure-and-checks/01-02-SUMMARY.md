---
phase: 01-structure-and-checks
plan: 02
subsystem: infra
tags: [github-actions, zephyr, native_sim, container, obl-core]

requires: []
provides:
  - "obl-core CI job zephyr: native_sim/native/64 build of tests/consumers/zephyr on Zephyr v4.5.1 in the Zephyr CI container, all layers and base only, symbol check for obl_base_version"
  - "Container image reference ghcr.io/zephyrproject-rtos/ci:v0.30.0@sha256:33c6750afa47ca84f95b8938022d93473434579c2a9b9aafb6d1fc838a5fe07e (reused by plan 08)"
  - "Notes of obl-core zephyr/ files and its change log that state the first build and the CI job"
  - "obl-core tip hash for the firmware pin of plan 03"
affects: [01-03, 01-08]

actuals:
  tokens: 6500
  tasks: 2
  commits: 2

tech-stack:
  added: []
  patterns:
    - "Container job with the image pinned by tag and digest, the Zephyr commit compared with the pinned peeled commit after the fetch"
    - "Symbol check with nm and grep without -q, as in the existing host job"

key-files:
  created: []
  modified:
    - ../obl-core/.github/workflows/ci.yml
    - ../obl-core/zephyr/module.yml
    - ../obl-core/zephyr/CMakeLists.txt
    - ../obl-core/zephyr/Kconfig
    - ../obl-core/CHANGELOG.md

key-decisions:
  - "The digest is the index digest of the tag (multi-platform), so it also works on an arm64 runner"
  - "The job runs steps in separate named steps (fetch, build all, symbol check, build base, symbol check) so a failure names the stage"
  - "No functional change in zephyr/: the first build on 4.4.2 showed no fault (D-03)"

requirements-completed: [STR-07]

coverage:
  - id: D1
    description: "obl-core CI file holds a job zephyr with the pinned container, the Zephyr commit comparison, two native_sim builds and two symbol checks; the other jobs, the permissions and the checkout pins are unchanged"
    requirement: "STR-07"
    verification:
      - kind: unit
        ref: "text and YAML checks of the plan on ../obl-core/.github/workflows/ci.yml (jobs checks, host, cross, zephyr; 7 steps; permissions contents: read; image with digest)"
        status: pass
    human_judgment: false
  - id: D2
    description: "obl-core builds as a Zephyr module on Zephyr v4.5.1 (job zephyr runs green)"
    requirement: "STR-07"
    verification: []
    human_judgment: true
    rationale: "No v4.5.1 build can run on the developer PC; the job first runs after the user pushes obl-core. Built by hand on Zephyr 4.4.2 only (obl-core 696920d)."
  - id: D3
    description: "Notes of the three zephyr/ files and one change log line say the module builds and a CI job exists, with no functional change"
    requirement: "STR-07"
    verification:
      - kind: unit
        ref: "git diff --numstat HEAD~1 HEAD in obl-core: 4 files, 1 line added and 1 removed each; first lines contain CI job and native_sim"
        status: pass
    human_judgment: false

duration: 10min
completed: 2026-12-20
status: complete
---

# Phase 1 Plan 02: Zephyr CI job of obl-core Summary

**A `zephyr` job in the obl-core CI that builds the module for `native_sim/native/64` on Zephyr v4.5.1 (commit-checked) inside the digest-pinned Zephyr CI container, with all layers and with base only, plus the rewritten module notes; two local commits, nothing pushed.**

## Performance

- **Duration:** about 10 min
- **Tasks:** 2 of 2
- **Files:** 5 changed in `obl-core`, none in this repository besides this summary
- **Commits:** 2 task commits in `obl-core`

## Accomplishments

- Container digest resolved with `docker buildx imagetools inspect`: `sha256:33c6750afa47ca84f95b8938022d93473434579c2a9b9aafb6d1fc838a5fe07e` (index digest of `ghcr.io/zephyrproject-rtos/ci:v0.30.0`, looked up 20 December 2026). The job uses `image: ...:v0.30.0@sha256:...`.
- Job `zephyr (native_sim)`: checkout (pinned SHA, no credentials kept), `safe.directory`, `west init -m ... --mr v4.5.1` and `west update --narrow -o=--depth=1` followed by a hard comparison with `4e66dbffab0d56bca34990519c5d1cdcc98dcf36`, build with all layers, `nm | grep ' T obl_base_version$'`, build with `-DCONFIG_OBL_LAYER_WIRE=n`, the same symbol check. `ZEPHYR_SDK_INSTALL_DIR=/opt/toolchains/zephyr-sdk-1.0.1` in the job env, `--entrypoint /bin/bash` as container option.
- Top comment of `ci.yml` lists the image digest and the Zephyr commit as pinned items (looked up 20 December 2026), says the `zephyr` job uses the container and west, compares the fetched commit, and has not run yet.
- First lines of `zephyr/module.yml`, `zephyr/CMakeLists.txt` and `zephyr/Kconfig` now say: built once on 4.4.2 (nrf52840dk/nrf52840, qemu_cortex_m3, all layers and base only), CI job `zephyr` for native_sim on 4.5.1, not run yet. One line of `CHANGELOG.md` changed.

## Task Commits (repository obl-core, branch dev, not pushed)

1. **Task 1: zephyr job in the CI** - `4c403df` (ci): `ci: add a Zephyr job that builds the module for native_sim`
2. **Task 2: notes and change log** - `5109520` (docs): `docs: Zephyr module notes and change log say it builds`

## obl-core pin for plan 03

51095200887d310c56d6e58769d275778e7c513e

Subject of that commit: `docs: Zephyr module notes and change log say it builds`

This is the local tip of `obl-core` `dev` after this plan (`git -C ../obl-core rev-parse dev`). `origin/dev` of `obl-core` is still `7038458458edf06216ed6f87bc4cdf9a1d219364`, so the pin cannot be fetched by CI before the user pushes `obl-core` (D-06). Plan 03 compares `west.yml` with this record, not with the live tip.

## Checks Run

| Check | Result |
|-------|--------|
| plan Task 1 text checks (jobs exactly checks, host, cross, zephyr; `permissions: contents: read`; image line; at least 6 steps) | pass, 7 steps in the new job |
| `yaml parse: done` (PyYAML was importable; `safe_load` of the whole file, `jobs.zephyr.container` read: image with digest, options `--entrypoint /bin/bash`) | pass |
| `grep -c 'uses: actions/checkout@3d3c42e5...'` | 4 |
| `grep -c '4e66dbffab0d56bca34990519c5d1cdcc98dcf36'` | 2 |
| `grep -c 'github\.event'` | 0 |
| `grep -c 'native_sim/native/64'` | 3 (two builds and one comment) |
| `grep -c 'CONFIG_OBL_LAYER_WIRE=n'` | 1 |
| `python -B tools/lint/lint.py` in obl-core (after each commit) | exit 0, `lint: ok (25 modules, 58 files)` |
| `python -B tools/gen/gen_modules.py --check` in obl-core | exit 0 |
| `git show --stat HEAD` after Task 1 | only `.github/workflows/ci.yml` |
| Task 2 `git diff --numstat HEAD~1 HEAD` | 4 files, each 1 added and 1 removed |
| first lines of the three zephyr files contain `CI job` and `native_sim`; none contains `no CI job builds` | 3, 3, 0 |
| `git -C ../obl-core status --short` | only `?? .planning/milestone.lock` |
| `git -C ../obl-core rev-parse origin/dev` | `7038458...`, unchanged (nothing pushed) |
| neutrality grep over the added lines (local paths, user names, other projects) | no hits |
| Co-Authored-By line in both commits | present |

The CI job itself was not run; no GitHub Actions run is possible here. It was checked as text and parsed as YAML only.

## Decisions Made

See `key-decisions` above. None needs `DECISIONS.md` now; plan 08 records the v4.5.1 result in `DECISIONS.md` once the job has run.

## Deviations from Plan

None - plan executed exactly as written. The first lines of the three zephyr files already named the 4.4.2 first build and the missing CI job (commit 696920d), so the rewrite only replaced the "no CI job builds this project yet (D-14)" clause as the plan asked.

## Follow-up for the obl-core owner

These files stay unchanged on purpose (D-03 limits the change to `zephyr/` and its notes) and still say "not yet verified" or "no CI job":

- `tests/consumers/zephyr/*`
- `cmake/obl.cmake`
- `README.md`
- `docs/porting.md`

## Open Items

- The job `zephyr` has not run. Unknown until the first push: whether `west update --narrow` fetches enough for `native_sim` in the image, whether the image's preinstalled Python requirements match Zephyr v4.5.1 (Pitfall 11 and Open Question 5 of the research), and whether `native_sim/native/64` links without 32-bit libraries (assumed A9).
- The v4.5.1 build is unconfirmed until the user pushes `obl-core`.

## Known Stubs

None.

## Threat Flags

None. Mitigations of the plan's threat model are in place: T-02-01 (image pinned by digest), T-02-02 (fetched commit compared with the pinned one), T-02-03 (`contents: read`, `persist-credentials: false`, no secret), T-02-04 (no `github.event` text in any run line, count 0), T-02-05 (files staged by name, the milestone lock untracked, no push).

## Next Phase Readiness

Plan 01-03 can read the pin above. Plan 01-08 reuses the image reference with digest and `ZEPHYR_SDK_INSTALL_DIR`.

## Self-Check: PASSED

- Commits exist in obl-core: `4c403df`, `5109520`.
- Files changed as listed; the tip hash above equals `git -C ../obl-core rev-parse dev`.
