# Phase 9: Updates and service - Context

**Gathered:** 25 December 2026
**Status:** Ready for planning. Decisions marked [owner] are the owner's; [plan] marks a default chosen while planning, shown to the owner.

Read with: `CONTRACTS.md` (names and calls shared by the phases), `ARCHITECTURE.md`, `DECISIONS.md`.

## Boundary
In: gate in front of MCUmgr, confirm after self-test, migration of stored data, device information, kept log, read-out over USB with a host tool, service mode with radio test, factory reset, watchdog. Not in: update of a station by cable (Phase 10 uses the same gate).

## Decisions
- **P9-01** [plan] `obl_node_firmware_update_allowed` decides about racing; the firmware adds battery (at least 30 %, or charging) and the accepted phone.
- **P9-02** [plan] The gate is asked at the start, at every block and before the swap.
- **P9-03** [plan] An image confirms itself after the self-test; checks that need the sky (GNSS fix, time pulse) report but do not block the confirmation, otherwise an update indoors would always be undone.
- **P9-04** [plan] The kept log holds codes and times, never positions.
