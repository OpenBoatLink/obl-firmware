# Phase 6: Storage, record and power - Context

**Gathered:** 25 December 2026
**Status:** Ready for planning. Decisions marked [owner] are the owner's; [plan] marks a default chosen while planning, shown to the owner.

Read with: `CONTRACTS.md` (names and calls shared by the phases), `ARCHITECTURE.md`, `DECISIONS.md`.

## Boundary
In: `subsys/store` in full, the unit storage port for `obl/log.h`, record profile, gap events, `subsys/power`, current measurements. Not in: read-out over a link (Phase 8), update (Phase 9).

## Decisions
- **P6-01** [plan] The record is `obl-core` `app/log`: blocks, signature, recovery, overwrite order, hours, race check. The firmware writes the flash port (4 KB units), feeds fixes and events, and keeps the confirmed ranges in the atomic part. No FCB.
- **P6-02** [owner] The record rate is a setting of the race: base rate and at most 5 Hz around starts and marks, best effort, five days possible (CONTRACTS section 6). A five-day race: one fix every 5 s, one per second near a mark (25 December 2026).
- **P6-03** [plan] Depends on `obl-core` plan 08-04. If it is not delivered when this phase starts, the flash port, the profile and the power plans go first.
- **P6-04** [plan] Units are erased ahead in quiet windows, so a write never waits for an erase.
- **P6-05** [plan] The certificates of the regatta are kept by `store` and given back to the node after a restart. The package itself comes back with the node's own storage (`obl_node_storage_load`).
- **P6-06** [plan] Long-race mode only for LoRa-only tier 3 devices: one fix every 10 s, receiver asleep in between, own crystal within ±0.7 ms.
- **P6-07** [plan] Low battery: warning at 20 %, critical at 7 %, both to be corrected by the measured discharge curve.
