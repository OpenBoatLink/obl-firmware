# Phase 5: obl-core integration and roles skeleton - Context

**Gathered:** 25 December 2026
**Status:** Ready for planning. Decisions marked [owner] are the owner's; [plan] marks a default chosen while planning, shown to the owner.

Read with: `CONTRACTS.md` (names and calls shared by the phases), `ARCHITECTURE.md`, `DECISIONS.md`.

## Boundary
In: `subsys/engine`, `ports`, `caps`, `role`, minimal `store` (ZMS for identity and settings), `roles/boat` as a skeleton, scenario tests, provisioning tool, pin move of `obl-core`. Not in: record, screens, phone.

## Decisions
- **P5-01** [plan] The real `obl_node_t` from the first plan on; no stub. The pin of `obl-core` moves to a commit that is pushed and whose CI is green; 03-01 already moves it, because the first pin has an empty time base; Phase 5 moves it again to the state after `obl-core` Phase 8. Both need the owner to push.
- **P5-02** [plan] The engine turns UTC second, frame and slot of an action into `local_us` with `obl/plan.h` and `obl/timebase.h`.
- **P5-03** [plan] Needs only the first plans of Phases 3 and 4 (interfaces and simulation). The board run is the last plan.
- **P5-04** [plan] Provisioning (PRV-01): shell or host tool over USB; the device makes its key; the tool signs a certificate with a test issuer and writes address and certificate once.
- **P5-05** [plan] Private key in PSA persistent storage. On the nRF52840 and the ESP32-S3 without eFuses it is protected against software faults, not against a person with a probe; the document says so.
- **P5-06** [plan] Duty-cycle state is saved by the firmware (`obl/duty.h` state) at most once a minute and before a planned restart; after an unknown gap the counters are taken as they were saved.
- **P5-07** [plan] Measurement: time of `p256_verify` and of the key chain on the Cortex-M4; if a verification takes longer than 100 ms it runs in its own thread with the port call blocking only the engine step that tolerates it, else inline. The planner checks what `obl_node_step` allows.
