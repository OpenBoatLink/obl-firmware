---
gsd_state_version: 1.0
milestone: v1.0
current_phase: 1
current_phase_name: Structure and checks
status: planning
last_updated: "2026-12-20"
last_activity: 2026-12-20
last_activity_desc: Roadmap created
progress:
  total_phases: 11
  completed_phases: 0
  total_plans: 0
  completed_plans: 0
  percent: 0
---

# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-12-20)

**Core value:** Every OBL device carries out what `obl-core` decides at the exact moment it asks for, on every supported board, and keeps tracking without a phone.
**Current focus:** Phase 1 — Structure and checks

## Current Position

Phase: 1 of 11 (Structure and checks)
Plan: 0 of TBD in current phase
Status: Ready to plan
Last activity: 2026-12-20 — Roadmap created: 11 phases, 103 of 103 requirements mapped

Progress: [░░░░░░░░░░] 0%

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

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table; device decisions also in DECISIONS.md.
Recent decisions affecting current work:

- [Roadmap, 20 Dec 2026]: layers with early hardware spikes; 11 phases for the full-device scope
- [Roadmap, 20 Dec 2026]: no separate bench phase; the bench rig starts in Phase 3, Phase 4 owns TIME-04, TEST-02 and TEST-03, and Phases 6, 7 and 11 repeat the 1000-send test
- [Roadmap, 20 Dec 2026]: power (PWR-01 to PWR-05) sits with storage in Phase 6, because the critical low-battery step closes the open record block
- [Roadmap, 20 Dec 2026]: joining, read-out and crew actions are Phase 8, apart from Phase 7, because they wait for `obl-core` Phase 7
- [Init, 20 Dec 2026]: MCUboot is the bootloader on every device; a station can also be updated by cable; the first version includes long-race mode, crew actions, radio test mode and slipway read-out

### Pending Todos

None yet.

### Blockers/Concerns

- Timing may work on the desk and fail under Bluetooth, flash and logging load; the 1000-send test in Phase 4 decides the radio design
- The flash map cannot change over the air; it is fixed in Phase 2. The Wio Tracker L1 has 2 MB shared by bootloader, two slots and the record
- Phone throughput for a committee node with 150 boats is unproven (Phase 7 spike); it decides how useful the Wio Tracker L1 is as committee node
- Features of Phases 5 to 10 wait for `obl-core` (Phases 2, 4, 5, 7, 8) and `obl-shore` (Phase 3, Shore Link in C); they run against stubs until then
- The time unit contract (CORE-03) is settled with `obl-core` Phase 4 (air timing and time base), before this repository's Phase 5 is planned
- Research flags: Phases 2, 3, 4 and 7 need research and a hardware spike before planning; Phase 6 needs a short design spike

## Deferred Items

Items acknowledged and deferred at milestone close, most recent first:

| Category | Item | Status | Deferred At | Milestone |
|----------|------|--------|-------------|-----------|
| *(none)* | | | | |

## Session Continuity

Last session: 2026-12-20
Stopped at: Roadmap created, waiting for the owner's approval
Resume file: None
