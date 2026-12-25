# Phase 3: Time base and GNSS - Context

**Gathered:** 25 December 2026
**Status:** Ready for planning. Decisions marked [owner] are the owner's; [plan] marks a default chosen while planning, shown to the owner.

Read with: `CONTRACTS.md` (names and calls shared by the phases), `ARCHITECTURE.md`, `DECISIONS.md`.

## Boundary
In: `drivers/hwtime` (nRF, ESP32-S3, soft, sim), `drivers/gnss` (L76K, sim, and the receiver of the L2 Pro if it differs), `subsys/bus` (types and queue), `subsys/gnss_feed`. `gnss_feed` names the UTC second of each pulse. Not in: checking that second, rate of the crystal, uncertainty and send gates: these are `obl/timebase.h` of `obl-core`.

## Decisions
- **P3-01** [plan] Tests of this phase call `obl/timebase.h` directly to prove that the captures and messages the firmware supplies give the right second and quality (TIME-02).
- **P3-02** [plan] The firmware checks a pulse only for plausibility (interval 1 s within a limit, two missing intervals) and names its second; it never corrects the clock.
- **P3-03** [plan] First plan: interface, simulated and soft time, bus, simulated GNSS from recorded tracks, all on `native_sim`. Boards after it.
- **P3-04** [owner] Bench: a Wio Tracker L1 with the time pulse wire, a logic analyser. A spare board or the second Wio generates test pulses.
- **P3-05** [plan] Rate of the receiver: 1 Hz outside racing; up to 5 Hz while the record profile asks for detail (CONTRACTS section 6), 10 Hz only where a board's receiver can do it.
