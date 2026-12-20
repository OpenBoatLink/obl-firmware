# Phase 1: Structure and checks - Context

**Gathered:** 2026-12-20
**Status:** Ready for planning

<domain>
## Phase Boundary

Phase 1 sets up the repository, not the device. At the end:

- one set of standard `west` steps gives a developer the workspace, with Zephyr v4.5.1 and `obl-core` pinned exactly;
- an empty application builds in CI for `native_sim`, the Wio Tracker L1 and the T-Beam 1W, and links `obl-core` through its Zephyr module;
- the layout check (F001 to F017), the size check and the licence check run on the PC and in CI, and a test proves each rule fires;
- every folder that exists has a one-line purpose, generated into `docs/architecture.md`.

No driver, service, role, radio, time base, flash map or bootloader is written in this phase. Those start in Phase 2.

Requirements: STR-01, STR-02, STR-03, STR-04, STR-05, STR-06, STR-07.

</domain>

<decisions>
## Implementation Decisions

### obl-core and the specification
- **D-01:** The firmware is based on specification v0.7.1. Its draft text of 20 December 2026 lies outside the repositories, like v0.7. It is v0.7 with the amendment list of `obl-core` applied, and it marks the proposed entries. Phase 1 has no protocol code, so it only states the version. The name was first written v0.71; v0.7.1 is the only name now.
- **D-02:** `west.yml` pins `obl-core` at the full commit hash of the newest `obl-core` `dev` commit when Phase 1 runs (`a625b16` at the time of this discussion). A tag replaces the hash once `obl-core` makes its first release for v0.7.1. Every move of the pin is its own commit, and the message gives the reason.
- **D-03:** If the first build shows that the Zephyr files of `obl-core` are wrong (`zephyr/module.yml`, `zephyr/CMakeLists.txt`, `zephyr/Kconfig`), Phase 1 fixes them in `obl-core` itself:
  - It commits on `obl-core` `dev`, then moves the pin.
  - It may change only `zephyr/` and the "Not yet verified" notes in those files, plus one line in the `obl-core` change log.
  - The firmware has no workaround build file for `obl-core`.
- **D-04:** The CI of `obl-core` also gets a small Zephyr job that builds its module for `native_sim`, besides the firmware's job. It is written in `obl-core` together with the first firmware build of the module. This is a pending todo in the `obl-core` STATE. — **Reversibility:** reversible — one CI job in another repository.
- **D-05:** For context only: `obl-core` keeps its numbering. A library release keeps the first two numbers of the specification (0.7.N) and reports the exact specification version (0.7.1) apart.
- **D-06:** Nothing is pushed in this phase without an explicit request from the user. That applies to both `obl-firmware` and `obl-core`.

### Builds, boards and size
- **D-07:** Builds in Phase 1 CI on every push to `dev` and `main`:
  - the empty application for `native_sim`;
  - the Wio Tracker L1 (Zephyr's own board `wio_tracker_l1`, used as it is);
  - the T-Beam 1W (its first, small board folder in this repository).
- **D-08:** The RAK4631 is named in the same job file, switched off. Phase 2 switches it on together with its overlay. In the first version it is built only, never tested on hardware, because no board is at hand.
- **D-09:** The T-Beam 1W board in Phase 1 is minimal: `boards/lilygo/t_beam_1w/`, hardware model v2.
  - It has the ESP32-S3 chip, its flash, a serial console, one LED and the `obl_board` node.
  - It has no radio, power amplifier, GNSS, time pulse, power chip or flash map. Phase 2 adds those (BRD-04).
  - A pin that the board documents do not confirm is left out, never guessed.
  - The Phase 1 application has no Bluetooth, so CI fetches no Espressif blobs unless the build itself needs them.
- **D-10:** The size limit of a board is the largest image that leaves room for the bootloader, both image copies (the update over the air needs the second one) and the record.
  - On the Wio Tracker L1 the running image sits in the internal 1 MB. The downloaded copy sits in the external 2 MB flash, where each KB of image takes a KB from the track. The limit is therefore about 640 KB, which leaves five days of track at one fix every 5 s.
  - The T-Beam 1W has a 16 MB flash; its limit follows the same rule.
  - In Phase 1 the limits are written in `budgets.toml`, each with a comment giving its reason. From Phase 2 on they come from the flash map ("never typed by hand", `.planning/ARCHITECTURE.md` section 8).
  - A test with a tiny limit proves that the check fails.
  - Limits per role come with the roles (Phase 5). In Phase 1 the only build is the base without roles.
  - **Reversibility:** reversible in Phase 1. The flash map that Phase 2 fixes is one-way: it cannot change over the air once devices are given out.

### Folders and documents
- **D-11:** Folders grow with the phases. Phase 1 creates only the folders it fills.
  - The full target tree stays in `.planning/ARCHITECTURE.md` section 2.
  - `layout.toml` lists exactly the folders that exist (F009 in both directions).
  - Each later phase adds its folders in the same commit as their code.
  - No empty folders and no `.gitkeep` files.
- **D-12:** The old placeholders go: `boards/lilygo_t_beam_1w_lr2021/`, `boards/seeed_wio_tracker_l1_eink/`, `boards/seeed_wio_tracker_l1_oled/`, everything under `drivers/` (display none, sh1106 and ssd1680; gnss; radio lr11xx, lr2021, mock and sx126x), `lib/`, `src/` and `.github/workflows/.gitkeep`. `.gitignore` loses its PlatformIO and editor lines and gains the Zephyr build and test output folders.
- **D-13:** The one-line purpose of each folder lives in `layout.toml`, as a `purpose` field.
  - A small generator writes the folder table into `docs/architecture.md`, between marker comments.
  - CI runs the generator with `--check` and fails when the two differ, as `obl-core` does with its generated files.
  - The rest of `docs/architecture.md` is hand-written and short: the layers, the rules and the boundary with `obl-core`, drawn from `.planning/ARCHITECTURE.md`. It is the document that travels to `main`.
- **D-14:** The firmware has its own version numbers, starting at 0.1.0.
  - The number sits in Zephyr's application `VERSION` file, which Phase 2's image signing reads.
  - The application reports its firmware version and, apart, the `obl-core` and specification versions it carries (for example firmware 0.1.0, `obl-core` 0.7.0, specification 0.7.1).
  - `CHANGELOG.md` starts with "0.1.0 (not released)".

### Developer PC
- **D-15:** `native_sim` and the tests run in a container. A `.devcontainer/` folder uses the same Zephyr CI image and tag as the GitHub CI (`ghcr.io/zephyrproject-rtos/ci:v0.30.0` unless research finds a newer one that matches Zephyr v4.5.1 and SDK 1.0.1), so PC and CI have the same versions. On Linux the container is optional.
- **D-16:** Board builds and flashing run directly on the developer's PC, on any OS, with Zephyr SDK 1.0.1. Only `native_sim` and the tests need Linux or the container.
- **D-17:** Setup uses Zephyr's standard steps: `west init -m <repository> --mr dev <folder>`, `west update`, `west packages pip --install`, then `west sdk install`.
  - STR-03's "one `west` command" means that `west update` fetches every pinned source.
  - CI runs the same steps as the README, so the instructions cannot go stale.
  - The planner chooses how the two are kept equal.
- **D-18:** The check tools need Python 3.11 or newer (`tomllib`) and use the standard library only, the same rule as `obl-core`.

### Claude's Discretion
- The exact list of Phase 1 folders, within D-11. Probably:
  - the root files: `west.yml`, `zephyr/module.yml`, `THIRD_PARTY.md`, `CHANGELOG.md`;
  - `app/` (`main.c`, `prj.conf`, `VERSION`);
  - `boards/lilygo/t_beam_1w/`;
  - `dts/bindings/board/` (the `obl,board` binding that F017 needs);
  - `tools/lint/`, `tools/footprint/`, `tests/layout/`, `docs/`, `.github/workflows/`, `.devcontainer/`.
  - `include/oblfw/` and `third_party/` are created only if Phase 1 puts a file in them.
  - The Wio extension folder `boards/seeed/wio_tracker_l1/` waits for Phase 2 unless the `obl_board` node needs it now; an overlay in `app/boards/` is the alternative.
- How the manifest drift check works. For example: every project has a full hash or a release tag, never a branch; `west manifest --freeze` matches what was fetched.
- How the CI jobs are split and ordered. The order in `.planning/ARCHITECTURE.md` section 8 is: layout check and its tests first, then `native_sim`, then boards with the size check.
- Whether the `native_sim` build runs a small test (`twister` or ztest) that calls `obl_base_version()` to prove `obl-core` links.
- The RAM limits in `budgets.toml`, and the T-Beam's provisional flash limit, each with its reason.
- Whether the PC check is only a command (`python tools/lint/layout.py`) or also an optional git hook. Nothing installs itself.
- Whether F010, F011 and F013, which check drivers, roles and Kconfig symbols that do not exist yet, are written now with test files that prove they fire, or are written later. All 17 rules are named in STR-02 and in success criterion 2. The default is to write all of them now.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### This repository
- `.planning/ROADMAP.md` (Phase 1) — goal, five success criteria, research flag (two first-build checks and the Linux note)
- `.planning/REQUIREMENTS.md` — STR-01 to STR-07; BRD-03 and BRD-04 for what the RAK4631 and the T-Beam need later
- `.planning/ARCHITECTURE.md` — the target design:
  - §1 the nine rules;
  - §2 the full folder tree;
  - §3 layers and include direction;
  - §5 boards, abilities and the `obl_board` node;
  - §6 the boundary with `obl-core`;
  - §8 automatic checks F001 to F017, the size check and CI;
  - §9 rules for the code;
  - §10 third-party code;
  - §11 versions
- `.planning/DECISIONS.md` — decided items, including those of 20 December 2026: v0.7.1, the RAK4631 built only, the small T-Beam board in Phase 1, the update copy in external flash
- `.planning/PROJECT.md` — constraints and the Key Decisions table
- `.planning/research/STACK.md` — versions (Zephyr v4.5.1, SDK 1.0.1, CI image), the `west.yml` sketch with `name-allowlist`, setup steps, licences of modules and blobs
- `.planning/research/ARCHITECTURE.md` — the workspace layout of Zephyr's example application, board extensions and the Kconfig default from a devicetree property. Read the correction note at its top first.
- `.planning/research/PITFALLS.md` — pitfalls that touch structure, CI and versions
- `.planning/research/SUMMARY.md` — the conflicts table and the resolved points

### obl-core (pinned through `west.yml`)
- `obl-core` `zephyr/module.yml`, `zephyr/CMakeLists.txt`, `zephyr/Kconfig` — the module that STR-07 must build. `CONFIG_OBL` plus one symbol per layer; never built so far.
- `obl-core` `tools/lint/lint.py` and `tools/lint/test_lint.py` — the pattern for the layout check: one table, output `<RULE> <path>:<line>: <message>`, exit 1 on findings and 2 when it cannot run, negative tests, standard library only
- `obl-core` `tools/gen/gen_modules.py` — the `--check` pattern: generated files are committed, and CI regenerates them and fails on any difference
- `obl-core` `.github/workflows/ci.yml` — the job style and the Python version check (3.11 or newer)
- `obl-core` `.planning/ARCHITECTURE.md` §8 — library and specification numbering
- `obl-core` `.planning/V0.7.1-AMENDMENTS.md` — what v0.7.1 changes; not needed for Phase 1 code

### Zephyr (upstream)
- Zephyr board `boards/seeed/wio_tracker_l1` — used as it is in Phase 1; it has no time pulse, no e-ink variant and no MCUboot layout
- Zephyr board `boards/rakwireless/rak4631` — switched on in Phase 2
- Zephyr example application (T2 workspace) — the layout of the manifest repository and the module

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `LICENSE` (Apache-2.0, "Copyright 2026 OpenBoatLink Contributors") stays. Own files carry `SPDX-License-Identifier: Apache-2.0`.
- `README.md` already describes the planned firmware, boards and folders. Phase 1 updates its build section and the RAK4631 row ("built in CI, not tested on hardware").
- The `obl-core` lint and generator are the models for `tools/lint/layout.py` and the folder-table generator. Nothing is copied across repositories; the firmware writes its own tools in the same style.

### Established Patterns
- Workspace: the firmware repository is the west manifest repository and a Zephyr module (`zephyr/module.yml` with `board_root: .` and `dts_root: .`). Zephyr is imported with `name-allowlist`, and `obl-core` is a project in the manifest.
- Generated files are committed and checked in CI.
- Rule ids, output format and exit codes match the `obl-core` lint, so both read alike.

### Integration Points
- `obl-core` enters through its Zephyr module. The application turns it on with `CONFIG_OBL=y` in `app/prj.conf`.
- CI lives in `.github/workflows/` only.
- `.devcontainer/` uses the CI image.

### Current state of the repository
- No code. There are only the placeholder folders listed in D-12 and `.gitignore` lines from an earlier PlatformIO plan.

</code_context>

<specifics>
## Specific Ideas

- "remember we need space for the OTA firmware upload": the size limit must leave room for the second image copy. See D-10.
- "I don't have a RAK hardware to test": the RAK4631 is built only. See D-08.
- "we need to base the firmware on the v0.7.1 (badly named 0.71)": see D-01.
- The first two builds are checks in their own right:
  - whether `obl-core` builds as a Zephyr module;
  - whether a Kconfig default taken from a devicetree property works as the research sketched it.
  Their results go into `.planning/DECISIONS.md`.
- Files stay neutral: no names of places, sailing areas or other projects, and no details of any developer's computer, in files or in commit messages.

</specifics>

<deferred>
## Deferred Ideas

These are outside Phase 1. They come from the v0.7.1 draft and are questions for the specification editor:
- Should `fmt` value 2 stay "reserved for ISO-AR" now that P1 and ISO-AR are out of v0.7.1?
- Where does `window` sit in the fix block (P2)?
- How are the track curve and the placing of track points written in integers (P5)?
- Where exactly in the alert do `lat_acc` and `lon_acc` go (P39)?
- Should Shore Link be copied into the specification, or referenced (P9)?
- Which numbers do the new instructions get (P20, P31 and P32, now "ARMS.x")?
- HTML and DOCX versions of the v0.7.1 draft do not exist yet.

Also outside Phase 1:
- `obl-shore` and `obl-ranking` still name v0.7 as their basis, in their planning and, for `obl-shore`, in its contract files (`spec_version = "0.7"`). Moving them to v0.7.1 is their own decision.
- RAK4631 hardware tests: none in the first version.

</deferred>

---

*Phase: 01-structure-and-checks*
*Context gathered: 2026-12-20*
