# Phase 8: Boat tracker: joining, read-out and crew actions - Context

**Gathered:** 25 December 2026
**Status:** Ready for planning. Decisions marked [owner] are the owner's; [plan] marks a default chosen while planning, shown to the owner.

Read with: `CONTRACTS.md` (names and calls shared by the phases), `ARCHITECTURE.md`, `DECISIONS.md`.

## Boundary
In: everything that makes `roles/boat` a complete device: joining by phone, by invitation and on the device, leaving, crew actions, read-out by a phone and at the slipway, race reports of `obl-core` shown to the crew. Not in: committee side.

## Decisions
- **P8-01** [plan] All rules are in the node (questions, choice of a regatta, retirement, check-in and check-out, emergency); the firmware maps menu entries to `OBL_NODE_EV_CREW` and button answers to `OBL_NODE_EV_BUTTON` and shows `ui.*`.
- **P8-02** [plan] The course (line and marks) reaches the node by `obl_node_set_course` from what `obl-core` offers; if nothing supplies it, the rate falls back as the node does.
- **P8-03** [plan] Slipway read-out: a station with Bluetooth reads with the same record channel as a phone; reading needs no pairing for signed blocks only if the event allows it, else a paired reader. Default: a paired reader. The owner is asked, because the record holds positions.
- **P8-04** [plan] Check-in, check-out and emergency are in the menu although no requirement named them; `obl-core` Phase 7.1 delivers them.
- **P8-05** [plan] The end of the phase is a trial on the water or on land with two devices, from joining to read-out, against a written list.
