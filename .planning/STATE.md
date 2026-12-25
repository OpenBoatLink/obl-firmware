---
gsd_state_version: 1.0
milestone: v1.0
current_phase: 02
current_phase_name: Boards and flash map
status: executing
stopped_at: Plan 02-04 done, next 03-01
last_updated: "2026-12-25T18:00:00.000Z"
last_activity: 2026-12-25
last_activity_desc: Plan 02-04 done
state_head: dda3a7a31dbdf60e1d0d25170cccf5e9833beee6
progress:
  total_phases: 12
  completed_phases: 1
  total_plans: 48
  completed_plans: 12
---

# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-12-20); names and calls shared by the phases: .planning/CONTRACTS.md

**Core value:** Every OBL device carries out what `obl-core` decides at the exact moment it asks for, on every supported board, and keeps tracking without a phone.
**Current focus:** Phase 02 — Boards and flash map

## Current Position

Phase: 02 (Boards and flash map) — EXECUTING
Plan: 4 of 4 done; CI green on 25 December 2026 with the pinned obl-core; open: L2 Pro on hardware (BRD-07)
Status: Phase 1 complete (CI green on 21 December 2026); Phases 2 to 11 planned, plan 02-01 done: first image runs on a Wio Tracker L1; plan 02-02 done: T-Beam, e-ink variant and RAK4631 build, flash maps written and checked; plan 02-03 done: the Wio Tracker L2 builds from the maker's documents
Last activity: 2026-12-25 — Plan 02-04 done, three boards run the firmware

Progress: [███░░░░░░░] 25% (12 of 48 plans)

## Performance Metrics

**Velocity:**

- Total plans completed: 0
- Average duration: -
- Total execution time: 0 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| - | - | - | - |

*Updated after each plan completion*
**Per-Plan Metrics:**

| Plan | Duration | Tasks | Files |
|------|----------|-------|-------|
| Phase 01 P01 | 25 min | 3 tasks | 12 files |
| Phase 01 P02 | 10 min | 2 tasks | 5 files |
| Phase 01 P03 | 15 min | 3 tasks | 14 files |
| Phase 01 P04 | 12 min | 2 tasks | 9 files |
| Phase 01 P05 | 16 min | 3 tasks | 13 files |
| Phase 01 P06 | 40 min | 3 tasks | 14 files |
| Phase 01 P07 | 22 min | 2 tasks | 7 files |
| Phase 01 P08 | 20 min | 3 tasks | 9 files |

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table; device decisions also in DECISIONS.md.
Recent decisions affecting current work:

- [Roadmap, 20 Dec 2026]: layers with early hardware spikes; 11 phases for the full-device scope
- [Roadmap, 20 Dec 2026]: no separate bench phase; the bench rig starts in Phase 3, Phase 4 owns TIME-04, TEST-02 and TEST-03, and Phases 6, 7 and 11 repeat the 1000-send test
- [Roadmap, 20 Dec 2026]: power (PWR-01 to PWR-05) sits with storage in Phase 6, because the critical low-battery step closes the open record block
- [Roadmap, 20 Dec 2026]: joining, read-out and crew actions are Phase 8, apart from Phase 7, because they wait for `obl-core` Phase 7
- [Phase 1 context, 20 Dec 2026]: based on specification v0.7.1, exact `obl-core` commit pinned; Phase 1 builds `native_sim`, the Wio Tracker L1 and a small T-Beam 1W board; the RAK4631 is built only, from Phase 2; the update copy lies in external flash on the Wio (image under about 640 KB); folders grow per phase; firmware version 0.1.0; container with the CI image for `native_sim`
- [Order, 25 Dec 2026]: the owner moved our own bootloader from Phase 2 to Phase 8.1; until then factory bootloader and USB; no device leaves the bench before Phase 8.1 is done
- [Planning, 25 Dec 2026]: Phases 2 to 11 planned in one go against the real `obl-core` node; choices that wait for the owner are marked in the CONTEXT files and in DECISIONS.md
- [Init, 20 Dec 2026]: MCUboot is the bootloader on every device; a station can also be updated by cable; the first version includes long-race mode, crew actions, radio test mode and slipway read-out
- [Phase 01]: layout.toml keys fixed (schema_version, [scan] skip_names and skip_prefixes, [[folder]] path and purpose); a rule is appended to RULES in the same commit as its test file
- [Phase 01]: obl-core CI job zephyr pins the Zephyr CI image by tag and digest and compares the fetched Zephyr commit with the pinned one; obl-core pin for plan 03 is 51095200887d310c56d6e58769d275778e7c513e (local, not pushed)
- [Phase 01]: picolibc row of THIRD_PARTY.md lists library licences only; its test source and helper script with copyleft notices are not built or copied (plan 03)
- [Phase 01]: Local build of the application on Zephyr 4.4.2 (nrf52840dk) accepted both modules without zephyr CMake or Kconfig files and found the obl,board binding; flash 23072 B, RAM 6080 B (plan 03)
- [Phase 01]: T-Beam 1W board: board.cmake includes boards/common/esp32.board.cmake (the espressif/common path of the research is absent in v4.5.1); vendor stock 16 MB partition file included as build plumbing only, BRD-04 replaces it; LED polarity from the maker example (plan 04)
- [Phase 01]: F006 leaves plain components to F005 and F001 leaves the role-to-driver pair to F007, so each violation is one line (plan 05)
- [Phase 01]: Component table loaded strictly (unknown key, path '.', shared path, bad header name exit 2); F006 allows the app component to include obl-core headers, with its reason in layout.toml, until Phase 5 (plan 05)
- [Phase 01]: layout.toml [licences] allow-list is exactly Apache-2.0, MIT, BSD-2-Clause, BSD-3-Clause and ISC with a written reason; widening it needs a written reason in that file (plan 06) — STR-06, research assumption A14
- [Phase 01]: F010, F011 and F013 are written now and vacuous on the real tree; proven by fixture trees. F010 asks a driver or a binding only for obl-prefixed compatibles; F013 counts _defconfig files as uses (plan 06) — STR-02 names all 17 rules
- [Phase 01]: Phase 1 limits: Wio flash 655360 B (D-10); Wio RAM, T-Beam flash and T-Beam RAM provisional, replaced after the first CI run by measured size rounded up to the next KiB plus 25 percent (plan 07) — Hand-written limits each carry a reason; measure.py exits 2 on a limit of 0 or without reason; from Phase 2 limits come from the flash map
- [Phase 01]: manifest_check.py layer A reads west.yml with a strict line grammar, layer B (--workspace) compares fetched HEADs and the Zephyr VERSION with the pins; plan 08 runs both in CI (plan 07) — STR-03: CI fails when the manifest drifts
- [Phase 01]: ci.yml names no shell and pipes nothing in a deciding step; setup_check.py (S000 to S012) keeps README, CI and dev container equal and also requires native_sim/native/64, the job checks and first-party actions (plan 08) — STR-03, STR-04, STR-05: the workflow is written and checked as text and YAML only; the first CI run after the user pushes obl-core and obl-firmware proves the builds

### Pending Todos

None yet.

### Blockers/Concerns

- Timing may work on the desk and fail under Bluetooth, flash and logging load; the 1000-send test in Phase 4 decides the radio design
- The image swap with the second slot in the external flash of the Wio Tracker L1 has no upstream example and is seen on a board only in Phase 8.1; if it fails there, updates over the air have to be thought over late
- The flash map cannot change over the air; it is written and checked by a build in Phase 2 and becomes final in Phase 8.1. The Wio Tracker L1 has 2 MB shared by bootloader, two slots and the record
- Phone throughput for a committee node with 150 boats is unproven (Phase 7 spike); it decides how useful the Wio Tracker L1 is as committee node
- Plan 03-01 needs `obl-core` pushed with green CI after its Phase 8 (record module); Phase 2 does not need it and can start
- Wanted from `obl-core`: (rates and short form of the record, LoRa positions and the crew event for leaving are there since 9aaa5ff) export and import of the duty counters, the number of the next record unit, removing one accepted phone, an emergency command from the phone for boards without a screen
- A node without a time pulse needs time within half a slot to name a heard packet; plan 05-04 measures whether the receiver's messages are steady enough
- The plans from 02-04 on were checked by reading; no Zephyr build and no hardware test of them has run

## Deferred Items

Items acknowledged and deferred at milestone close, most recent first:

| Category | Item | Status | Deferred At | Milestone |
|----------|------|--------|-------------|-----------|
| *(none)* | | | | |

## Session Continuity

Last session: 2026-12-25
Stopped at: own bootloader moved to Phase 8.1; Phase 2 plans done; next is 03-01
Resume file: None
