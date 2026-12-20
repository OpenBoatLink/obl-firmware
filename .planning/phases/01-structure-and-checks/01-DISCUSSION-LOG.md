# Phase 1: Structure and checks - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-12-20
**Phase:** 01-structure-and-checks
**Areas discussed:** obl-core version, Boards in CI now, Folder skeleton, Developer PC setup

---

## obl-core version

| Option | Description | Selected |
|--------|-------------|----------|
| Exact dev commit | `west.yml` names the full hash of `obl-core` `dev`; moving it is a deliberate commit; tags come with the first release | ✓ (after clarification) |
| Pre-release tag now | Tag `obl-core` `dev` now and pin the tag | |
| You decide | | |

**User's choice:** "I think we need to base the firmware on the v0.7.1 (badly named 0.71) which introduces some amendments to v0.7". This was then confirmed: the firmware implements specification v0.7.1, and `west.yml` pins an exact `obl-core` commit until `obl-core` tags its first release for v0.7.1.

| Option | Description | Selected |
|--------|-------------|----------|
| In obl-core, then bump | Fix the Zephyr files in `obl-core` (only `zephyr/` and its notes), then move the pin | ✓ |
| Stop and ask me | Phase 1 stops and reports | |
| Workaround in firmware | Own CMake file for `obl-core` in the firmware | |

| Option | Description | Selected |
|--------|-------------|----------|
| Firmware CI is the proof | `obl-core` CI stays free of Zephyr | |
| Both | `obl-core` CI also gets a small Zephyr job | ✓ |

| Option | Description | Selected |
|--------|-------------|----------|
| Rename everywhere | v0.71 becomes v0.7.1 in every file, file name and the PDF | ✓ |
| Text only, keep file names | | |

| Option | Description | Selected |
|--------|-------------|----------|
| Keep rule, report spec apart | Library 0.7.N; exact specification version reported apart | ✓ |
| Library number = spec number | Library 0.7.1 for spec 0.7.1, fixes get a fourth number | |
| Own library number | Independent library numbers | |

**Notes:** Mid-discussion the user asked for an agent to implement the v0.7.1 amendments too. The choices were "Spec text and obl-core plan" and "Decided + proposed, marked". A Sonnet agent wrote the v0.7.1 draft text outside the repositories and moved the `obl-core` plan to v0.7.1. The user also chose to make the v0.7.1 draft neutral (no names of places or other projects).

---

## Boards in CI now

| Option | Description | Selected |
|--------|-------------|----------|
| Wio + RAK now, T-Beam in Phase 2 | Both upstream boards build from the first commit | |
| native_sim only | Boards switched on in Phase 2 | |

**User's choice:** "wio and T-Beam now. I don't have a RAK hardware to test"

| Option | Description | Selected |
|--------|-------------|----------|
| Target ceilings now | Limits from the plan (~640 KB image), RAM ceiling per board | |
| Measured size + margin | Today's size + 10 % | |
| Report only until Phase 2 | No failing limit yet | |

**User's choice:** "remember we need space for the OTA firmware upload". The follow-up question explained that the ~640 KB limit already counts the second image copy in the external flash.

| Option | Description | Selected |
|--------|-------------|----------|
| Build only, no hardware tests | RAK4631 keeps building in CI | ✓ |
| Move it to v2 | Drop it from the first version | |

| Option | Description | Selected |
|--------|-------------|----------|
| Minimal board now, rest in Phase 2 | Chip, flash, console, LED, `obl_board` node | ✓ |
| Whole board in Phase 1 | Full board definition now | |

| Option | Description | Selected |
|--------|-------------|----------|
| Copy in external flash | Limit = largest image leaving room for bootloader, both copies and the record; Wio ~640 KB | ✓ |
| Both copies internal | ~470 KB per image on the Wio, whole external flash for the track | |
| You decide in Phase 2 | | |

| Option | Description | Selected |
|--------|-------------|----------|
| Yes, make v0.7.1 neutral | Neutral wording, each change tagged | ✓ |
| Leave the v0.7 wording | | |

---

## Folder skeleton

| Option | Description | Selected |
|--------|-------------|----------|
| Grow per phase | Phase 1 creates only what it fills | ✓ |
| Whole tree now | Every planned folder with a README | |

| Option | Description | Selected |
|--------|-------------|----------|
| Generated from layout.toml | `purpose` field, generated table in `docs/architecture.md`, checked in CI | ✓ |
| Hand-written docs/architecture.md | | |
| Keep it in .planning/ARCHITECTURE.md | | |

| Option | Description | Selected |
|--------|-------------|----------|
| Own numbers from 0.1.0 | Firmware version apart from `obl-core` and specification versions | ✓ |
| Follow the spec like obl-core | Firmware 0.7.N | |

---

## Developer PC setup

| Option | Description | Selected |
|--------|-------------|----------|
| Container with the CI image | `.devcontainer/` with the GitHub CI image | ✓ |
| WSL2 guide only | | |
| Both | | |

| Option | Description | Selected |
|--------|-------------|----------|
| On the host, any OS | Board builds and flashing on the PC; only native_sim in the container | ✓ |
| Everything in the container | USB passthrough needed | |

| Option | Description | Selected |
|--------|-------------|----------|
| Standard west steps, run by CI | README lists Zephyr's steps; CI runs the same | ✓ |
| One setup script | Shell and PowerShell scripts | |

---

## Claude's Discretion

- The exact list of Phase 1 folders.
- How the manifest drift check works.
- The CI job split.
- A small `native_sim` test calling `obl_base_version()`.
- The RAM limits and the T-Beam's provisional flash limit.
- The PC check as a command or an optional hook.
- Whether F010, F011 and F013 are written now.
- Python 3.11 or newer with the standard library only (same as `obl-core`), decided without a question.
- The old placeholders go.

## Deferred Ideas

- The editor's questions on the v0.7.1 draft:
  - `fmt` value 2;
  - P2 `window`;
  - P5 integer curve;
  - P39 position of the accuracy fields;
  - P9 copy or reference;
  - numbers for the new ARMS instructions;
  - HTML and DOCX versions.
- `obl-shore` and `obl-ranking` still name v0.7 as their basis.
