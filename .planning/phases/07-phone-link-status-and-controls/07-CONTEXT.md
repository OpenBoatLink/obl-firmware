# Phase 7: Phone link, status and controls - Context

**Gathered:** 25 December 2026
**Status:** Ready for planning. Decisions marked [owner] are the owner's; [plan] marks a default chosen while planning, shown to the owner.

Read with: `CONTRACTS.md` (names and calls shared by the phases), `ARCHITECTURE.md`, `DECISIONS.md`.

## Boundary
In: `lib/frame`, `subsys/link_ble`, `subsys/outbox` (interface), `subsys/ui`, pages, LEDs, button, role choice, throughput measurement. Not in: join flow and read-out (Phase 8), update (Phase 9), station and committee records (Phase 10). The phone app is another project; a small test tool in `tools/` stands in for it.

## Decisions
- **P7-01** [plan] The phone proves that it holds the private key of `phone_pubkey33` before any event with that key is posted; Bluetooth bonding alone is not enough.
- **P7-02** [plan] Pairing follows `obl-core`: window of 30 s, 6-digit code on a screen, four phones, one controlling at a time.
- **P7-03** [plan] Crew events come only from the device's own button and screen. A phone acts through phone commands.
- **P7-04** [plan] The status record is built from the snapshot, `OBL_NODE_ACT_UI_STATE` and `OBL_NODE_ACT_ALERT`; screens, LEDs and phone render it and decide nothing.
- **P7-05** [plan] Display settings of the event (what may be shown while racing) are read from `obl/settings.h` through the engine.
- **P7-06** [plan] No separate UI design document: the page list, LED table and button grammar are the first task and become `docs/controls.md`, which the owner approves before the screens are drawn.
- **P7-07** [owner, 25 December 2026] Calls for help have their own press patterns: assistance 2 short, 2 long, 2 short; emergency (Code Red) 3 long; distress SOS. Assistance and emergency have a cancel countdown, distress goes out at once. Without a screen, 2 short presses open pairing, and 5 short presses with a 3 s hold end a call. On every board a hold of 5 s with a filling bar (LED without a screen) and then exactly one press powers off, also while racing, never while an own call is active. A hold never calls for help. Never the same gesture to start and to end a call.
- **P7-08** [plan, 26 December 2026] A linked phone app may use the position of the device in place of its own GPS. The device sends it live on channel 5. The specification counts data passed to a phone as showing (Display settings), at all times and not only while racing: position, time and accuracy always go out; heading (bit 0) and speed and course (bit 2) are sent as unknown when withheld, and the message carries the permitted bits, so that the app shows nothing it could compute itself from positions.
