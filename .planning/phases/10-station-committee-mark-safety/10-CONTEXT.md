# Phase 10: Station, committee, mark and safety boat - Context

**Gathered:** 25 December 2026
**Status:** Ready for planning. Decisions marked [owner] are the owner's; [plan] marks a default chosen while planning, shown to the owner.

Read with: `CONTRACTS.md` (names and calls shared by the phases), `ARCHITECTURE.md`, `DECISIONS.md`.

## Boundary
In: `roles/station`, `committee`, `mark`, `safety`, `subsys/link_usb`, outbox in flash. Not in: server, scoring, the phone app.

## Decisions
- **P10-01** [plan] Shore Link is written from Appendix H of the specification; the CDDL there is the source for the encoder. Nothing is copied from a repository that is not public.
- **P10-02** [plan] A station is the gateway role of `obl-core`, a safety boat is a boat that does not race with stronger alerts; the names of the firmware stay.
- **P10-03** [owner] Large classes: boards with PSRAM. The tables of the committee node are sized by Kconfig (number of boats), and a board without PSRAM limits it at build time.
- **P10-04** [plan] The committee answers of `obl-core` Phase 8 (start, finish) are used as delivered; the list of boats with their certificate chains comes over the phone link.
- **P10-05** [plan] Forwarding through a phone (a boat as a small gateway, off by default) uses the outbox of the committee; it is included because `obl-core` has it and no requirement names it.
- **P10-06** [plan] Order: station, committee, mark, safety boat.
