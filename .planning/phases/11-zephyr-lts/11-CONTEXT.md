# Phase 11: Move to Zephyr 4.6 LTS - Context

**Gathered:** 25 December 2026
**Status:** Ready for planning. Decisions marked [owner] are the owner's; [plan] marks a default chosen while planning, shown to the owner.

Read with: `CONTRACTS.md` (names and calls shared by the phases), `ARCHITECTURE.md`, `DECISIONS.md`.

## Boundary
One move of the pin after the first bug-fix release of Zephyr 4.6, with every hardware result repeated.

## Decisions
- **P11-01** [plan] One plan only, written as a gate list, because the release does not exist yet; it is checked against the release notes on the day it starts.
- **P11-02** [plan] The bootloader on given-out devices stays; new images have to boot from it.
