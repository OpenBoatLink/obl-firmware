# Phase 4: Radio drivers and timing bench - Context

**Gathered:** 25 December 2026
**Status:** Ready for planning. Decisions marked [owner] are the owner's; [plan] marks a default chosen while planning, shown to the owner.

Read with: `CONTRACTS.md` (names and calls shared by the phases), `ARCHITECTURE.md`, `DECISIONS.md`.

## Boundary
In: `drivers/radio` (SX126x, LR2021, sim), `drivers/rffe`, `subsys/radio_exec`, contract tests, the measurements of TEST-02 and TEST-03. Not in: which packet is sent when (engine, Phase 5). CRC, BCH and whitening of HB are done by `obl-core`; drivers carry raw bytes.

## Decisions
- **P4-01** [plan] First plan: `radio.h`, the simulated radio between processes, `radio_exec` and the contract tests on `native_sim`. Phase 5 can start after it.
- **P4-02** [owner, 25 December 2026 measurement] LR2021 mode change: own minimal command list, crystal kept running in standby: 0.53 to 0.63 ms measured; the specification leaves 1 ms.
- **P4-03** [plan] SPI clock to the SX1262 at most 8 MHz (at 16 MHz reception failed on both bench boards).
- **P4-04** [plan] SX126x timed start: hardware chain is tried first, the interrupt in RAM is the fallback; the rule that decides is the ±5 µs of TIME-04 under load.
- **P4-05** [plan] First transmissions into a dummy load or with an antenna fitted and at low power; the 1 W stage is enabled only after the temperature guard works.
- **P4-06** [plan] Semtech command layers come in unchanged under `third_party/`; the licence list in `layout.toml` gains `BSD-3-Clause-Clear` with a written reason in the same commit.
