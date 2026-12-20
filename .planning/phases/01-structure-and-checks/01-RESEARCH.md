# Phase 1: Structure and checks - Research

**Researched:** 2026-12-20
**Domain:** Zephyr v4.5.1 workspace (west T2 topology), out-of-tree board, GitHub Actions CI in the Zephyr CI container, stdlib-only repository checks (layout, licence, size, manifest)
**Confidence:** MEDIUM overall. HIGH for upstream facts read from the v4.5.1 tree and the CI image sources. MEDIUM for the CI wiring, which nobody has run yet. LOW for the ESP32-S3 board details and the linker-table column names, which only the first build can confirm.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01:** The firmware is based on specification v0.7.1. Its draft text of 20 December 2026 lies outside the repositories, like v0.7. It is v0.7 with the amendment list of `obl-core` applied, and it marks the proposed entries. Phase 1 has no protocol code, so it only states the version. The name was first written v0.71; v0.7.1 is the only name now.
- **D-02:** `west.yml` pins `obl-core` at the full commit hash of the newest `obl-core` `dev` commit when Phase 1 runs (`a625b16` at the time of this discussion). A tag replaces the hash once `obl-core` makes its first release for v0.7.1. Every move of the pin is its own commit, and the message gives the reason.
- **D-03:** If the first build shows that the Zephyr files of `obl-core` are wrong (`zephyr/module.yml`, `zephyr/CMakeLists.txt`, `zephyr/Kconfig`), Phase 1 fixes them in `obl-core` itself:
  - It commits on `obl-core` `dev`, then moves the pin.
  - It may change only `zephyr/` and the "Not yet verified" notes in those files, plus one line in the `obl-core` change log.
  - The firmware has no workaround build file for `obl-core`.
- **D-04:** The CI of `obl-core` also gets a small Zephyr job that builds its module for `native_sim`, besides the firmware's job. It is written in `obl-core` together with the first firmware build of the module. This is a pending todo in the `obl-core` STATE. - **Reversibility:** reversible - one CI job in another repository.
- **D-05:** For context only: `obl-core` keeps its numbering. A library release keeps the first two numbers of the specification (0.7.N) and reports the exact specification version (0.7.1) apart.
- **D-06:** Nothing is pushed in this phase without an explicit request from the user. That applies to both `obl-firmware` and `obl-core`.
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

### Deferred Ideas (OUT OF SCOPE)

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
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| STR-01 | Every part in one folder by kind; one-line purpose per folder; at most 20 files | `layout.toml` `purpose` field, generator with `--check` (Pattern 4), F009 and F014, the 20-file pitfall for `tests/layout/` (Pitfall 9) |
| STR-02 | Layout breaks rejected on PC and in CI | `tools/lint/layout.py` with F001-F017, exit codes 0/1/2, `tests/layout/rules/` one proving file per rule plus coverage guard (Pattern 3) |
| STR-03 | One `west` command; Zephyr v4.5.1 and `obl-core` pinned exactly; CI fails on drift | `west.yml` sketch with `import: name-allowlist`, peeled commit SHA of v4.5.1, manifest drift check in two layers (Pattern 1, Pattern 2) |
| STR-04 | Every build reports flash and RAM per board and role set; CI fails over budget | `CONFIG_OUTPUT_PRINT_MEMORY_USAGE` linker table, own `tools/footprint/measure.py`, `budgets.toml` (Pattern 6) |
| STR-05 | Every board and `native_sim` builds in CI on every push to `dev` and `main` | Workflow sketch with container, three active targets, RAK4631 switched off (Pattern 5) |
| STR-06 | SPDX tag on every source file; `third_party/` plus `THIRD_PARTY.md`; copyleft refused | F016 with SPDX expression handling and `THIRD_PARTY.md` rows (Pattern 7) |
| STR-07 | `obl-core` builds as a Zephyr module inside the firmware | Module wiring documented from the files in `obl-core`; the two first-build checks are marked "result supplied separately" (Summary, Open Questions) |
</phase_requirements>

## Summary

Phase 1 is a repository phase. It needs a west manifest repository that is also a Zephyr module, a small application, one minimal out-of-tree board, a CI workflow in the Zephyr CI container, and four stdlib-only Python tools (layout check with its rule tests, folder-table generator, size check, manifest check). All upstream facts below were read from the Zephyr v4.5.1 tree, the CI image sources (`ghcr.io/zephyrproject-rtos/ci:v0.30.0`) and the SDK 1.0.1 release assets. Nothing in this research ran a build or a `west` command; that was a hard constraint.

Two checks are not decided by this research and their outcome is **"result supplied separately"**: (1) whether `obl-core` builds as a Zephyr module under v4.5.1, and (2) whether a Kconfig default taken from a devicetree property works as sketched. A note on the state of `obl-core` at the time of writing: its `dev` branch now carries a commit named "test: first Zephyr build of the module passed", and the comment in its consumer test says the module was built once with Zephyr 4.4.2 for two other targets. That is evidence about 4.4.2, not about v4.5.1 and not about the three Phase 1 targets, so the planner must treat the v4.5.1 result as pending until it is supplied. This research gives the Kconfig sketch and its known pitfalls as documentation only.

Three planning-relevant findings. First, the exact pin for Zephyr v4.5.1 is the peeled commit `4e66dbffab0d56bca34990519c5d1cdcc98dcf36`, not the annotated tag object. Second, the `obl-core` pin cannot be fetched by CI while the newest `obl-core` `dev` commits are local only: `origin/dev` of `obl-core` is `7038458458edf06216ed6f87bc4cdf9a1d219364` and the local `dev` is eight commits ahead; D-06 forbids a push without request, so this is a user decision (Open Question 1). Third, `tests/layout/` would break rule F014 (20 files) if it holds one file per rule plus helpers in one flat folder, so the rule tests go into a subfolder (Pitfall 9).

**Primary recommendation:** Build Phase 1 as seven small, separately testable pieces in this order: (1) delete placeholders, add `.gitattributes`, `.gitignore`, `west.yml`, `zephyr/module.yml`, `app/`; (2) layout check with `layout.toml`, generator and per-rule tests; (3) licence/SPDX rule inside F016 and `THIRD_PARTY.md`; (4) the T-Beam minimal board; (5) manifest check and size check with their tests; (6) CI workflow and `.devcontainer/`; (7) README/CI equality check. Pin everything by full SHA, run the CI in the Zephyr CI image with `ZEPHYR_SDK_INSTALL_DIR` set explicitly, and tag every number whose real value only the first build can give as provisional in `budgets.toml`.

## Architectural Responsibility Map

The tiers here are firmware-project tiers, not web tiers.

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Pinning Zephyr, modules and `obl-core` | `west.yml` (manifest repo) | CI manifest job | The manifest is the single source; CI only verifies what was fetched equals what is pinned |
| Making `obl-core` available to the build | `obl-core` `zephyr/` files | firmware `app/prj.conf` (`CONFIG_OBL=y`) | D-03: the module files stay in `obl-core`; the firmware has no workaround build file |
| Board description for the T-Beam 1W | `boards/lilygo/t_beam_1w/` (board root of the firmware module) | `app/boards/*.overlay` for Zephyr-owned boards | Hardware model v2 lets a module carry boards; Zephyr-owned boards get an overlay, never a copy |
| `obl_board` node and role list (documentation only in Phase 1) | `dts/bindings/board/` binding | board dts / overlay | F017 needs binding plus node; no code reads the node yet |
| Layout and licence rules | `tools/lint/layout.py` + `layout.toml` | CI `checks` job | One table, one script, same on PC and CI |
| Folder purposes in docs | `layout.toml` `purpose` | generator writing `docs/architecture.md` | Generated block, `--check` in CI (D-13) |
| Size budget | `tools/footprint/budgets.toml` | `measure.py`, CI board job | Limits hand-written in Phase 1 with a reason each; from Phase 2 derived from the flash map |
| Build and run | CI container (`native_sim`, boards) | developer PC (boards direct, `native_sim` in container) | D-15, D-16 |
| README setup steps equal to CI | README block between markers | stdlib check script | D-17: the planner's choice, proposed below |

## Standard Stack

### Core

| Component | Version | Purpose | Why Standard |
|-----------|---------|---------|--------------|
| Zephyr RTOS | v4.5.1; peeled commit `4e66dbffab0d56bca34990519c5d1cdcc98dcf36` (annotated tag object `4891783af57e05b8912078d3fb36b479826f2c1d`) | RTOS, boards, build system | Locked by project; `VERSION` file reads 4.5.1.0, `SDK_VERSION` reads 1.0.1 [VERIFIED: GitHub API for tag v4.5.1 and raw `VERSION`/`SDK_VERSION` at v4.5.1, 2026-12-20] |
| Zephyr SDK | 1.0.1 | Toolchains: `arm-zephyr-eabi` and `xtensa-espressif_esp32s3_zephyr-elf` for linux, macos and windows | Release v1.0.1 asset list contains both toolchains for Windows (`.7z`), macOS and Linux [VERIFIED: sdk-ng release v1.0.1 asset list] |
| west | 1.5.0 | Workspace tool | Current on PyPI, requires Python >= 3.9; installed by Zephyr's `scripts/requirements` and preinstalled in the CI image [VERIFIED: PyPI JSON; image Dockerfile] |
| CI container | `ghcr.io/zephyrproject-rtos/ci:v0.30.0` | Same toolchain on PC (devcontainer) and CI | Newest tag of the Zephyr docker-image repo (released 2026-11-09, previous v0.29.4); built on Ubuntu 24.04 with `ZSDK_VERSION=1.0.1`, ccache 4.13.2, a Python venv at `/opt/python/venv` [VERIFIED: docker-image repo `Dockerfile.base`, `Dockerfile.ci`, releases] |
| Python (check tools) | >= 3.11, stdlib only | `layout.py`, generator, `measure.py`, manifest check | D-18; `tomllib` is the reason for 3.11 [VERIFIED: D-18] |
| `obl-core` | 0.7.0 (library `VERSION`), pinned by full commit hash | The protocol core, via its Zephyr module | Locked by D-02 [VERIFIED: `obl-core/VERSION` read] |

### Supporting: Zephyr modules in the `name-allowlist`

Zephyr's own `west.yml` pins every module by a full SHA; with `import: name-allowlist` the firmware manifest takes only the named projects from it, with Zephyr's revisions, so the firmware repeats no module SHA [CITED: doc/develop/west/manifest.rst, import section; example-application `west.yml` imports with an allowlist of `cmsis_6`, `hal_nordic`, `hal_stm32`].

| Name | Needed for | Phase | Evidence |
|------|-----------|-------|----------|
| `cmsis_6` | Cortex-M core headers (nRF52840) | 1 | Zephyr v4.5.1 `west.yml` lists it (repo-path `CMSIS_6`); the example application allowlists it [VERIFIED: v4.5.1 `west.yml`] |
| `hal_nordic` | nRF52840 peripherals | 1 | In v4.5.1 `west.yml`; the example application allowlists it |
| `hal_espressif` | ESP32-S3 SoC support | 1 | In v4.5.1 `west.yml`, brings a `west-commands` entry; blobs are separate (see Pitfall 4) |
| `hal_xtensa` | Xtensa core support | 1 | In v4.5.1 `west.yml` |
| `picolibc` | libc, only if the toolchain lacks it | 1, insurance | The module is used only when the toolchain has no picolibc (`PICOLIBC_USE_TOOLCHAIN` default when `TOOLCHAIN_HAS_PICOLIBC`) [CITED: lib/libc/picolibc/Kconfig:6-10]; an extra allowlist name costs one small clone |
| `mcuboot`, `mbedtls`, `tf-psa-crypto`, `tf-psa-crypto-drivers` | Bootloader and crypto | 2 | Add with Phase 2 (`mldsa-native` only if a build demands it) |
| `zcbor` | CBOR for the Shore Link contract | later | Add when used |

The final Phase 1 list is a hypothesis until the first three CI builds pass; CMake errors name any missing module. Every addition is its own commit (Pattern 1).

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Own `tools/footprint/measure.py` | `west twister --enable-size-report` / `--footprint-from-buildlog` | Twister needs a testcase tree and pyelftools; our budgets are per board and role set, outside twister's model. Keep twister for Phase 5 tests |
| Hand-written SPDX scan | The REUSE tool | REUSE is a pip package; D-18 forbids packages for check tools |
| YAML parsing of `west.yml` in Python | `west manifest --validate/--freeze` in CI plus a text check | The standard library has no YAML parser; west is available in the CI container and checks the structure itself |
| Zephyr's `action-zephyr-setup` | Container job | The container already carries SDK and Python; fewer moving parts and fewer third-party actions |

**Installation (developer PC, from D-17):**

```bash
west init -m https://github.com/OpenBoatLink/obl-firmware --mr dev <folder>
cd <folder>
west update
west packages pip --install
west sdk install        # in 4.5.1: --version, --install-dir, --gnu-toolchains, --no-hosttools
```

**Version verification:** The tag, peeled commit, `VERSION`, `SDK_VERSION`, west version and image tag were looked up on 2026-12-20 (sources listed under Sources). No npm or PyPI package is added by this phase beyond what Zephyr's own requirement files install.

## Package Legitimacy Audit

Phase 1 adds no pip, npm or crates package of its own. Python dependencies of the build (west, imgtool, pyelftools and others) come from Zephyr's pinned requirement files through `west packages pip`, and the CI image already carries them. The check tools use the standard library only (D-18).

| Package | Registry | Age | Downloads | Source Repo | Verdict | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| (none added by this phase) | n/a | n/a | n/a | n/a | n/a | n/a |

**Packages removed due to [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** none
The `gsd-tools query package-legitimacy check` seam was not run because there is no package to check. If the planner adds any package (for example `pyelftools` for a section-level size report), it is `[ASSUMED]` until checked and needs a `checkpoint:human-verify` task.

First-party GitHub Actions, looked up on 2026-12-20 (tag to commit, to be pinned by full SHA as `obl-core` CI does):

| Action | Version | Commit SHA | Notes |
|--------|---------|-----------|-------|
| `actions/checkout` | v7.0.1 | `3d3c42e5aac5ba805825da76410c181273ba90b1` | [VERIFIED: GitHub API tag lookup] |
| `actions/cache` | v6.1.0 | `55cc8345863c7cc4c66a329aec7e433d2d1c52a9` | [VERIFIED: GitHub API tag lookup] |
| `actions/upload-artifact` | v7.0.2 | `cf430e030ddbb5b0abf93d22962f4752f3646cd9` | [VERIFIED: GitHub API tag lookup] |

The planner must re-resolve the SHAs on the day of writing the workflow; they move.

## Architecture Patterns

### System Architecture Diagram

```
 developer PC / devcontainer                              GitHub Actions (push to dev, main)
 ───────────────────────────                              ──────────────────────────────────
 west init -m <repo> --mr dev                             container ghcr.io/zephyrproject-rtos/ci:v0.30.0
 west update  (one command fetches all pins)              actions/checkout  ->  ws/obl-firmware
        │                                                 west init -l  ->  west update --narrow
        ▼                                                 (cache of ws/ keyed on west.yml)
 workspace/                                                      │
  ├─ obl-firmware/  (manifest repo + Zephyr module)              ▼
  │    west.yml ──imports──► zephyr @ 4e66dbf… (v4.5.1)    job 1 "checks" (no west needed)
  │         └──projects────► obl-core @ <full sha>           ├─ layout.py (F001-F017)  ──► tests/layout/rules
  ├─ zephyr/ + allowlisted modules (hal_nordic, …)           ├─ gen_architecture.py --check
  └─ modules/lib/obl-core/ (own zephyr/module.yml)           ├─ SPDX / THIRD_PARTY (inside F016)
                                                             ├─ manifest text check
 west build -b <target> obl-firmware/app                     └─ measure.py tests (tiny-limit fails)
   │                                                                │ needs: checks
   ├─ native_sim/native/64  ─► run, print versions                  ▼
   ├─ wio_tracker_l1/nrf52840 ─┐                            job 2 "native_sim": build + short run
   └─ t_beam_1w/esp32s3/procpu ─┤ linker table                     │
                               ▼                                   ▼
                       tools/footprint/measure.py          job 3 "boards" (matrix; RAK4631 off)
                       vs budgets.toml ──► pass / fail       build.log ─► measure.py ─► artifact
                                                             job 4 "manifest" (after west update):
                                                               git rev-parse of zephyr and obl-core
                                                               == west.yml pins; west list == expected set
```

### Recommended Project Structure (Phase 1 only, D-11)

```
obl-firmware/
├── west.yml                     manifest: Zephyr by full SHA, allowlist, obl-core by full SHA
├── zephyr/module.yml            name, depends, board_root, dts_root
├── app/                         empty application: main.c, CMakeLists.txt, prj.conf, VERSION
│   └── boards/                  overlays: native_sim_native_64.overlay, wio_tracker_l1_nrf52840.overlay
├── boards/lilygo/t_beam_1w/     minimal ESP32-S3 board (hardware model v2)
├── dts/bindings/
│   ├── vendor-prefixes.txt      "obl<TAB>OpenBoatLink"
│   └── board/obl,board.yaml     role list binding
├── tools/lint/                  layout.py, layout.toml, gen_architecture.py, manifest_check.py
├── tools/footprint/             measure.py, budgets.toml
├── tests/layout/                _fixtures.py, test_coverage.py, rules/test_F001_*.py ... (17 files)
├── tests/footprint/ (or inside tools/footprint/)  tests of measure.py - planner decides, both fit F014
├── docs/architecture.md         hand-written text plus a generated folder table
├── .github/workflows/ci.yml
├── .devcontainer/devcontainer.json
├── .gitattributes               "* text=auto eol=lf" (needed for `--check` on Windows)
├── .gitignore  CHANGELOG.md  THIRD_PARTY.md  README.md  LICENSE
```

`include/oblfw/` and `third_party/` are not created in Phase 1 unless a file goes in them (D-11). `THIRD_PARTY.md` is still required: it lists Zephyr, the allowlisted modules and `obl-core`, because STR-06 says third-party code is listed there; no `third_party/` folder exists yet.

### Pattern 1: `west.yml` (manifest repository, T2 topology)

**What:** The firmware repo is the manifest repository. `self: path: obl-firmware` is where `west init -m` clones it relative to the workspace [CITED: doc/develop/west/manifest.rst:407-409]. Zephyr is a project that imports its own manifest through an allowlist. `revision` may be branch, tag or SHA; `clone-depth` works only for branch and tag, so use `west update --narrow` with `-o=--depth=1` for a SHA pin instead [VERIFIED: west `project.py` options `-n/--narrow`, `-o/--fetch-opt`].

```yaml
# SPDX-License-Identifier: Apache-2.0
manifest:
  version: "1.5"            # [ASSUMED] minimum schema version for name-allowlist under west 1.x; west validates it
  projects:
    - name: zephyr
      url: https://github.com/zephyrproject-rtos/zephyr
      revision: 4e66dbffab0d56bca34990519c5d1cdcc98dcf36   # v4.5.1
      import:
        name-allowlist:
          - cmsis_6
          - hal_nordic
          - hal_espressif
          - hal_xtensa
          - picolibc
    - name: obl-core
      url: https://github.com/OpenBoatLink/obl-core
      revision: <full 40-hex commit of obl-core dev, see Open Question 1>
      path: modules/lib/obl-core
  self:
    path: obl-firmware
```

Notes for the planner:
- Peeled commit, not the annotated tag object: pinning the tag object hash works with git but breaks "SHA equals `git rev-parse HEAD`" comparisons [VERIFIED: tag object `4891783a...` peels to `4e66dbff...`].
- Zephyr's manifest carries `group-filter: [-babblesim, -optional, -testing]`; the allowlist makes it irrelevant to us [VERIFIED: v4.5.1 `west.yml`].
- The module `path` for `obl-core` follows Zephyr's `modules/lib/` convention; `path` is free in west, so this is a choice, not a requirement [ASSUMED].
- Every move of a pin is its own commit, message gives the reason (D-02).

### Pattern 2: Manifest drift detection, two layers

Layer A, stdlib text check (`tools/lint/manifest_check.py`, runs in the `checks` job with no west): every `revision:` is exactly 40 lowercase hex characters (or, after the first `obl-core` release, a tag matching `v?\d+\.\d+\.\d+`), never a branch name; the line carries a trailing `# <tag>` comment for Zephyr; `name-allowlist` is present and `path-allowlist` is absent; no `group-filter` override; the tool refuses to pass on a `west.yml` it cannot parse by its strict line rules (exit 2). The format of `west.yml` is therefore kept simple on purpose, because the standard library has no YAML parser.

Layer B, CI `manifest` job (needs west, so after `west update`): for `zephyr` and `obl-core`, `git -C <path> rev-parse HEAD` equals the pin written in `west.yml`; `cat zephyr/VERSION` shows `VERSION_MAJOR = 4`, `VERSION_MINOR = 5`, `PATCHLEVEL = 1`; `west manifest --validate` exits 0; `west list` names exactly `manifest`, `zephyr`, `obl-core` and the allowlist, which catches a module that sneaks in. Whether `west manifest --freeze` brings extra value beyond this is `[ASSUMED]` low; the `rev-parse` comparison is the strict check.

### Pattern 3: Layout check and its rule tests (model: `obl-core` lint)

Model, all read in `obl-core`: one TOML table is the only source; output line `<RULE> <path>[:<line>]: <message>`; last line `lint: ok (...)` or `lint: <k> finding(s)`; exit 0 clean, 1 findings, 2 cannot run (prints `L000 <reason>`, never passes by checking nothing); options `--root DIR`, `--list-rules`; `tomllib` import guarded for Python < 3.11 [VERIFIED: `obl-core/tools/lint/lint.py` first 200 lines]. Test model: fixture trees built from Python strings in a temp directory outside the repo, break one thing, run with `--root`; tests named `test_L001_...`; a coverage guard fails when a rule from `--list-rules` has no test; a snapshot proves the repo is unchanged [VERIFIED: `obl-core/tools/lint/test_lint.py` first 120 lines]. Nothing is copied across repositories (Reusable Assets in CONTEXT): write the firmware's own tools in the same style.

Firmware specifics:
- Rule ids F001-F017 and the text of each rule are in `.planning/ARCHITECTURE.md` section 8 (read). All 17 are written now (default of CONTEXT). With no drivers, roles or `CONFIG_OBLFW_*` symbols present, F010, F011 and F013 pass vacuously on the real repo and are proven by their fixture tests.
- Proving file per rule: `tests/layout/rules/test_F001_include_direction.py` and so on, one file per rule, plus `tests/layout/_fixtures.py` and `tests/layout/test_coverage.py`. The coverage guard checks that `--list-rules` and the files in `rules/` match one to one.
- `layout.toml` holds: the component table (folder, level, public header, allowed includes), the `purpose` per folder, the short board-name list for F002, the extension list for F014 (`.c .h .py .cmake .dts .dtsi .overlay`, direct children only; the exact list is the planner's choice), the SPDX allow and deny lists for F016.
- Source scan for F001-F008 and F012: strip comments and string literals before matching, as `obl-core`'s `lint.py` does for its forbidden-call list (it has a `FORBIDDEN_CALLS` list that includes `malloc`, `calloc`, `realloc`, `free`). F012 additionally names `k_malloc` and `k_heap_alloc`, per the rule text.
- F017 needs a parser for devicetree overlays. Do a text-level check: find `obl_board` node by name, list its `compatible = "obl,..."` strings, check each has a file `dts/bindings/**/obl,*.yaml` whose name matches. Do not try to build a devicetree parser.
- Output must carry no absolute paths in messages: print paths relative to `--root`. This keeps CI logs neutral.
- Line endings: add `.gitattributes` with `* text=auto eol=lf` (the `obl-core` lint enforces the same as its rule L090), and a firmware rule or a note in F016 for it is optional. Without it `--check` of the generated table fails on Windows checkouts [VERIFIED: `obl-core` rule table L090].

### Pattern 4: Folder-table generator (`--check`)

Model: `obl-core/tools/gen/gen_modules.py` with marker comments `<!-- BEGIN GENERATED: ... -->` and `<!-- END GENERATED: ... -->`; `--check` prints `OUTDATED` and exits 1; UTF-8 without BOM, LF, writes with `newline="\n"`, reads tolerate CRLF [VERIFIED: file header and main/--check pieces read]. For the firmware: `gen_architecture.py` reads `layout.toml`, writes a two-column table (folder, purpose) into `docs/architecture.md` between the markers. One generator function used by both modes, so `--check` compares the exact text that write mode would write.

### Pattern 5: GitHub Actions workflow

Rules taken from `obl-core/.github/workflows/ci.yml` (read in full): read-only `permissions: contents: read`, no secret, first-party actions only and pinned by full SHA, packages only from the Ubuntu archive (here: none, the image has everything), no event data in run text, `python3 -B`, `PYTHONDONTWRITEBYTECODE`, a concurrency group, the `checks` job first.

Container facts that matter [VERIFIED: docker-image `Dockerfile.base` and `Dockerfile.ci` v0.30.0]: the SDK is at `/opt/toolchains/zephyr-sdk-1.0.1`; the image sets `ZEPHYR_TOOLCHAIN_VARIANT=zephyr`; the CMake SDK registry was written for user `user` while the final user is root, so set `ZEPHYR_SDK_INSTALL_DIR=/opt/toolchains/zephyr-sdk-1.0.1` in the job `env`; Zephyr's own workflows add `git config --global --add safe.directory ${GITHUB_WORKSPACE}` and `options: '--entrypoint /bin/bash'`. The image is large; its README points to a smaller image for downstream users, but D-15 fixes this image and tag.

```yaml
# SPDX-License-Identifier: Apache-2.0
name: ci
on:
  push:
    branches: [dev, main]
permissions:
  contents: read
concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: true
env:
  PYTHONDONTWRITEBYTECODE: "1"
jobs:
  checks:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1   # v7.0.1
      - run: python3 -B tools/lint/layout.py
      - run: python3 -B tools/lint/gen_architecture.py --check
      - run: python3 -B tools/lint/manifest_check.py
      - run: python3 -B -m unittest discover -s tests/layout -t . -v
      - run: python3 -B -m unittest discover -s tools/footprint -v
  build:
    needs: checks
    runs-on: ubuntu-24.04
    container:
      image: ghcr.io/zephyrproject-rtos/ci:v0.30.0
      options: --entrypoint /bin/bash
    env:
      ZEPHYR_SDK_INSTALL_DIR: /opt/toolchains/zephyr-sdk-1.0.1
    strategy:
      fail-fast: false
      matrix:
        include:
          - { board: native_sim/native/64,       name: native_sim }
          - { board: wio_tracker_l1/nrf52840,    name: wio_tracker_l1 }
          - { board: t_beam_1w/esp32s3/procpu,   name: t_beam_1w }
          # - { board: rak4631/nrf52840,         name: rak4631 }   # switched off until Phase 2 (D-08)
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with: { path: ws/obl-firmware }
      - run: git config --global --add safe.directory "$GITHUB_WORKSPACE/ws/obl-firmware"
      - uses: actions/cache@55cc8345863c7cc4c66a329aec7e433d2d1c52a9      # v6.1.0
        with:
          path: |
            ws/.west
            ws/zephyr
            ws/modules
            ws/bootloader
          key: west-${{ hashFiles('ws/obl-firmware/west.yml') }}
      - run: cd ws && west init -l obl-firmware && west update --narrow -o=--depth=1
      - run: cd ws && west build -p always -b "${{ matrix.board }}" obl-firmware/app -d build/${{ matrix.name }} 2>&1 | tee build-${{ matrix.name }}.log
      - run: python3 -B ws/obl-firmware/tools/footprint/measure.py --log ws/build-${{ matrix.name }}.log --board "${{ matrix.board }}" --budgets ws/obl-firmware/tools/footprint/budgets.toml
```

Notes:
- `matrix.board` values are static strings written by us, not event data, so using them in `run:` is acceptable; never put `github.event.*` text into a `run:` line.
- The pipe to `tee` hides the build exit code unless `set -o pipefail` is active; use `shell: bash` with `set -eo pipefail`, or capture the log with `west build ... > log 2>&1` then `cat`. This is a real trap (Pitfall 7).
- Branch condition for the RAK4631 line: keep the line as a YAML comment in the matrix (switched off, D-08), or keep it and add `if: false` per step. The comment form is simplest and survives `--check`; the planner decides.
- `west init -l obl-firmware` treats the parent directory as the topdir because of `self: path: obl-firmware`; the checkout `path` must therefore be `ws/obl-firmware` [CITED: manifest.rst:407-409 for `self: path`].
- Cache: only `ws/` project folders, never the firmware checkout; key on `west.yml`. A cache hit still runs `west update`, which becomes a fast no-op. Zephyr's own CI uses `west config --global update.narrow true` and a `--path-cache` image [CITED: Zephyr workflows], which this project does not need at three jobs.
- Upload `build-<name>.log` and the size report with `actions/upload-artifact` (v7.0.2, SHA above) so a failed budget can be read.
- Trigger: `push` to `dev` and `main` only, per STR-05. Add `pull_request` later if outside contributors arrive.
- `west packages pip --install` is a developer step. In the container the requirements are preinstalled, so CI should not reinstall; whether to list instead (`west packages pip`) is Open Question 5.

### Pattern 6: Size check (`tools/footprint/measure.py`, `budgets.toml`)

`CONFIG_OUTPUT_PRINT_MEMORY_USAGE` is on by default and prints the linker table "Memory region / Used Size / Region Size / %age Used" at the end of the build [VERIFIED: Zephyr `Kconfig.zephyr:737-739` option default y]. `measure.py` reads a captured build log (stdlib, regex), takes per region the used size in bytes, and compares to the limits of `budgets.toml`.

```toml
# tools/footprint/budgets.toml  (Phase 1: hand-written, every limit has a reason; Phase 2 derives from the flash map)
[board."wio_tracker_l1/nrf52840".base]
flash_max = 655360    # 640 KiB. Reason: D-10, internal 1 MB shared with bootloader; update copy sits in the 2 MB external chip
ram_max   = 0         # PLACEHOLDER: replace with first measured RAM plus headroom, reason written beside it
[board."t_beam_1w/esp32s3/procpu".base]
flash_max = 0         # PLACEHOLDER: provisional, first measured size plus headroom; no flash map yet (D-09)
```

- The Wio linker region `FLASH` is 788 KB already (the upstream code partition from `nrf52840_partition_uf2_sdv7.dtsi`, `0x27000` to `0xEC000`), so the 640 KiB budget is stricter than the link limit; the budget is what keeps room for the update copy [VERIFIED: v4.5.1 board files read; D-10 arithmetic: Wio external flash 2048 KB minus the update copy of S KB minus 4 KB of overhead leaves about 1.4 MB for track at S = 640 KiB, enough for 0.2 Hz x 16 B x 5 days = 1,382,400 B].
- Region names differ per SoC; the nRF table uses `FLASH` and `RAM`, the ESP32-S3 prints several regions (names only known after the first build). `measure.py` therefore takes the region names to sum per board from `budgets.toml`, not from code [ASSUMED: names; confirm with the first build log].
- `native_sim` has no flash or RAM region; report only, no budget.
- Some platforms link in two passes, so the number printed in the log can differ slightly from the final image; prefer the last table in the log [ASSUMED].
- Required tests: a table with limits larger than the numbers passes (exit 0); a tiny limit fails (exit 1); a log without a table exits 2 ("cannot run", never passes by finding nothing); an unknown board key exits 2.
- From Phase 2: image slot size comes from the devicetree. MCUboot signing already enforces slot size because `cmake/mcuboot.cmake` passes `--header-size ${CONFIG_ROM_START_OFFSET} --slot-size <slot0 size from DT>` to imgtool [VERIFIED: v4.5.1 `cmake/mcuboot.cmake` lines 92, 105-107]. Parse `build/zephyr/zephyr.dts` text with a regex since edtlib is not stdlib.

### Pattern 7: Licence and SPDX (inside F016)

- Own source files carry `SPDX-License-Identifier: Apache-2.0` in the first lines. File types: `.c .h .py .cmake .dts .dtsi .overlay .yaml .toml .yml`, the planner fixes the list in `layout.toml`; `LICENSE`, `*.md` and `VERSION` are exempt.
- Files under `third_party/` keep their own tag. The tag must exist and must be on the allow list; a copyleft identifier (`GPL-*`, `AGPL-*`, `LGPL-*`, `MPL-*`, `EUPL-*`, `SSPL-*`, `CC-BY-SA-*` and similar; the exact deny pattern is written in `layout.toml`) fails.
- SPDX expressions: split on ` OR `. An `OR` expression passes when at least one alternative is allowed (Mbed TLS and TF-PSA-Crypto are `Apache-2.0 OR GPL-2.0-or-later`, used under Apache-2.0 per `.planning/ARCHITECTURE.md` section 10). An `AND` expression passes only when all parts are allowed. `BSD-3-Clause-Clear` (Semtech command layers, later) is on the allow list. `WITH` exceptions are matched on the left part [ASSUMED: the allow-list contents beyond Apache-2.0, MIT, BSD-*, ISC are the planner's decision].
- `THIRD_PARTY.md` check: every folder directly under `third_party/` and every project in `west.yml` (and every name in the Zephyr allowlist) appears in the file with licence and source; rows are matched by a stable marker (for example a backticked name in the first column).
- Order of rules is irrelevant; all findings print.

### Pattern 8: Application, module and board files

`zephyr/module.yml` for the firmware, using the keys in the v4.5.1 module schema [VERIFIED: `scripts/schemas/module-schema.yaml`, `build.depends` is an array of strings, `build.settings` has `board_root`, `dts_root`, `snippet_root`, `soc_root`]:

```yaml
# SPDX-License-Identifier: Apache-2.0
name: obl-firmware
build:
  depends:
    - obl-core
  settings:
    board_root: .
    dts_root: .
```

`snippet_root` is added when snippets exist (not in Phase 1). Whether a module with `module.yml` and no `CMakeLists.txt` or `Kconfig` in `zephyr/` is accepted without error is `[ASSUMED]`; if it is not, the first build will say so and the fix is `build: cmake: ...`. The doc states `cmake` defaults to `zephyr` and `kconfig` to `zephyr/Kconfig` [VERIFIED: doc/develop/modules.rst lines ~507-520]. The module is only picked up if it is in the workspace as a project, so `app/CMakeLists.txt` finds it through the manifest.

`app/` (`CMakeLists.txt`): `cmake_minimum_required(VERSION 3.20.0)`, `find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})`, `project(obl_firmware)`, `target_sources(app PRIVATE src/main.c)`. Hold it to what `obl-core` already does in its consumer: `CONFIG_OBL=y` in `prj.conf` and `#include <obl/obl.h>` with `obl_base_version()` returning a `uint32_t` packed as `(major << 16) | (minor << 8) | patch` [VERIFIED: `obl-core/include/obl/base.h:21-22`, quote: `/* Version of the compiled library: (major << 16) | (minor << 8) | patch. */` and `uint32_t obl_base_version(void);`]. The layer symbols `OBL_LAYER_*` default to `y`; whether Phase 1 wants all layers or `base` only is the planner's call (the module builds all five by default).

`app/VERSION` (format from doc/build/version) [CITED: doc/build/version/index.rst]:

```
VERSION_MAJOR = 0
VERSION_MINOR = 1
PATCHLEVEL = 0
VERSION_TWEAK = 0
```

`main.c` includes `<zephyr/app_version.h>` and prints `APP_VERSION_STRING`, the `obl-core` version from `obl_base_version()` and the specification version string. Where the specification version string comes from is not decided by this research; `obl-core` exposes only `obl_base_version()` in the header that was read, so the safest Phase 1 step is a single `#define` in `app/` carrying "0.7.1" with a comment pointing at D-01, `[ASSUMED]` until `obl-core` offers a symbol. MCUboot signing (Phase 2) reads `APP_VERSION_TWEAK_STRING` by default [CITED: doc/build/version].

`dts/bindings/board/obl,board.yaml` and `dts/bindings/vendor-prefixes.txt`: `gen_edt` reads `<dts_root>/dts/bindings/vendor-prefixes.txt` for every dts root [VERIFIED: v4.5.1 `cmake/modules/dts.cmake:127-234`]. An unknown vendor prefix is a warning, an error only if edtlib warnings are errors [VERIFIED: edtlib.py ~2916-2931]. The file therefore holds `obl<TAB>OpenBoatLink`. The `obl,board` binding has boolean properties named after the roles (`role-boat`, `role-committee`, `role-station`, `role-mark`, `role-safety`), as in the architecture sketch. Role names come from `.planning/ARCHITECTURE.md` section 2 (`roles/` list: boat, committee, station, mark, safety) [VERIFIED: read].

Where the `obl_board` node lives:
- `native_sim/native/64`: `app/boards/native_sim_native_64.overlay`.
- `wio_tracker_l1/nrf52840`: `app/boards/wio_tracker_l1_nrf52840.overlay` (overlay in `app/boards/` is the CONTEXT alternative to the `boards/seeed/wio_tracker_l1/` extension, which waits for Phase 2).
- `t_beam_1w`: in the board's own dts.
- RAK4631: later, with the job switched on.

**Minimal T-Beam 1W board** `boards/lilygo/t_beam_1w/` (hardware model v2). Files, pattern read from `lilygo/tdongle_s3` and `espressif/esp32s3_devkitc` in v4.5.1 [VERIFIED: files read in the scratch copy]:

| File | Content |
|------|---------|
| `board.yml` | `board: name: t_beam_1w, full_name: ..., vendor: lilygo, socs: [{name: esp32s3}]` |
| `Kconfig.t_beam_1w` | `config BOARD_T_BEAM_1W` with `select SOC_ESP32S3` and `select SOC_ESP32S3_PROCPU if BOARD_T_BEAM_1W_ESP32S3_PROCPU` (names per the pattern in `Kconfig.tdongle_s3`) |
| `Kconfig` | `HEAP_MEM_POOL_ADD_SIZE_BOARD` default 4096 for the procpu, as the upstream boards do |
| `t_beam_1w_procpu.dts` | includes `<espressif/esp32s3/esp32s3.dtsi>` and a partitions dtsi (see below); `&flash0 { reg = <0x0 DT_SIZE_M(16)>; ... }`; chosen `zephyr,sram`, `zephyr,console`, `zephyr,shell-uart`, `zephyr,flash`, `zephyr,code-partition`; one LED node; the `obl_board` node |
| `t_beam_1w_procpu_defconfig` | `CONFIG_CONSOLE=y`, `CONFIG_SERIAL=y`, `CONFIG_UART_CONSOLE=y`, `CONFIG_GPIO=y`, `CONFIG_CLOCK_CONTROL=y` (as in the upstream boards) |
| `t_beam_1w_procpu.yaml` | `identifier: t_beam_1w/esp32s3/procpu`, `arch: xtensa`, `toolchain: [zephyr]` |
| `board.cmake` | `include(${ZEPHYR_BASE}/boards/espressif/common/esp32.board.cmake)` plus openocd lines as upstream |

Pins from the board maker's repository, document `docs/en/t_beam_1w_lr2021/t_beam_1w_lr2021.md` and example `LR2021_PingPong.ino` [CITED: LilyGo-LoRa-Series]: on-board LED GPIO18 (active HIGH), BOOT button GPIO0, flash 16 MB, OPI PSRAM, secondary UART on the QWIIC connector TX43/RX44. Only the LED (GPIO18) is needed in Phase 1 (D-09). **The USB or UART console wiring is not confirmed by that document** [ASSUMED]: do not wire the console to GPIO43/44 on a guess; either use the SoC's USB serial/JTAG node as the upstream `tdongle_s3` does, or leave the console to a first hardware check and mark it in the board file as unconfirmed. For a build-only CI target the console pin choice has no effect on whether it builds; for a runnable board it matters. The schematic `schematic/T-Beam_1W_V1.1.pdf` in that repository was not read; reading it is the way to close this.

Partitions: `espressif/partitions_0x0_amp_16M.dtsi` exists upstream (mcuboot 64K, sys 64K, slot0 0x20000 size 5952K, slot1 0x5f0000 size 5952K, storage 192K, coredump 4K) [VERIFIED: dtsi read]. D-09 says no flash map. Whether to include no partition node or an upstream one for the build to link is `[ASSUMED]` and is a first-build question; do not copy this dtsi into the board as a flash map, since that would be one the project never decided.

SoC dtsi: `esp32_bt_hci` and `wifi` are disabled by default, so a board that does not enable them avoids blobs [VERIFIED: ESP32-S3 SoC dtsi read]. Whether any ESP32-S3 build needs `west blobs fetch hal_espressif` even without radio is untested (Open Question 3). Upstream `esp32s3_devkitc` includes a `Kconfig.sysbuild` that makes MCUboot the default under sysbuild; omit it in Phase 1.

### Anti-Patterns to Avoid
- **Pinning a branch or a lightweight reference for Zephyr or `obl-core`:** defeats STR-03; the manifest check refuses it.
- **A workaround CMake file for `obl-core` in the firmware:** forbidden by D-03.
- **Copying Zephyr's Wio board files:** upstream board is used as it is; our extension (Phase 2) is a board extension, never a copy.
- **Putting generated tables outside the markers:** the generator must leave hand-written text alone.
- **Empty folders or `.gitkeep`:** forbidden by D-11, and F009 detects them in one direction.
- **Hand-typed flash limits after Phase 1:** from Phase 2 they come from the flash map.
- **Naming local machines, places or other projects in any repo file:** neutrality rule; layout and CI messages print repo-relative paths only.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Workspace fetch and pinning | A custom clone script | `west init` / `west update` with `west.yml` | The manifest is the standard, STR-03 is satisfied by it |
| Toolchain install on PCs | A download script | `west sdk install` | Official, selects toolchains by `--gnu-toolchains` in 4.5.1 |
| Image slot enforcement (Phase 2) | A custom size comparator against a guessed size | MCUboot's imgtool `--slot-size` (already wired by Zephyr's `mcuboot.cmake`) | The build fails at signing if the image does not fit |
| Linker memory table | Parsing the ELF in Python | The linker's own table (`CONFIG_OUTPUT_PRINT_MEMORY_USAGE`) | One regex, no new dependency |
| Version constants | A hand-written version header | Zephyr's `VERSION` file and `<zephyr/app_version.h>` | Phase 2 signing reads it |
| Board-specific Zephyr build rules | Own CMake logic per board | Board qualifiers and `app/boards/<board>.overlay` | Standard Zephyr pattern |
| Pin comparison in YAML | A YAML parser | `west manifest --validate` plus `git rev-parse` comparisons | No YAML in the standard library |

**Key insight:** every generic problem here (workspace, toolchain, signing limit) already has an upstream mechanism; the project's own code is only the rule table, the generator, the size comparison and the manifest sanity check.

## Runtime State Inventory

Phase 1 is a restructure of placeholder folders, not a rename of anything a runtime system stores. The categories were checked explicitly:

| Category | Items Found | Action Required |
|----------|-------------|------------------|
| Stored data | None. The repository has no database, no stored keys or ids; placeholders are empty folders | None |
| Live service config | None. No CI workflow exists yet (`.github/workflows/` holds only the placeholder) | None |
| OS-registered state | None. Nothing is installed outside the checkout | None |
| Secrets and env vars | None. CI uses no secret; signing keys come with Phase 2 and are never in the repository | None |
| Build artifacts or installed packages | None. No build has run in this repository; `.gitignore` entries for PlatformIO are stale text only | Replace the lines per D-12 |

## Common Pitfalls

### Pitfall 1: Pinning the annotated tag object instead of the commit
**What goes wrong:** `git rev-parse HEAD` in the fetched checkout differs from the SHA in `west.yml`, so the drift check fails forever or, worse, is switched off.
**Why it happens:** `git ls-remote` and the tag API show the tag object first.
**How to avoid:** use the peeled commit `4e66dbffab0d56bca34990519c5d1cdcc98dcf36` and a trailing `# v4.5.1` comment.
**Warning signs:** a 40-hex pin that no commit page shows.

### Pitfall 2: `obl-core` pin not reachable by CI
**What goes wrong:** `west update` fails on CI with "reference is not a tree" because the pinned commit exists only in a local clone.
**Why it happens:** the local `dev` of `obl-core` is eight commits ahead of `origin/dev`; D-06 forbids pushing.
**How to avoid:** the user decides (Open Question 1). The reachable alternative is `7038458458edf06216ed6f87bc4cdf9a1d219364` (`origin/dev`). The first seven local commits changed only `.planning`, `README.md` and `docs`; the eighth (`696920d`) changes two lines each in `zephyr/CMakeLists.txt`, `zephyr/Kconfig`, `cmake/obl.cmake` and the three consumer-test files (likely the "Not yet verified" comments, not read as a diff), so `origin/dev` and the local tip may differ in those notes only.
**Warning signs:** first `west update` in CI fails on the `obl-core` project.

### Pitfall 3: `SDK` not found in the container
**What goes wrong:** CMake does not find the Zephyr SDK although it is installed.
**Why it happens:** the image registered the SDK for user `user`, the job runs as root.
**How to avoid:** set `ZEPHYR_SDK_INSTALL_DIR=/opt/toolchains/zephyr-sdk-1.0.1` in the job `env`.
**Warning signs:** "Could NOT find Zephyr-sdk".

### Pitfall 4: Espressif blobs
**What goes wrong:** an ESP32-S3 build asks for `west blobs fetch hal_espressif`, which would pull binary blobs into CI and into the licence list.
**Why it happens:** blobs are needed for Bluetooth and Wi-Fi [CITED: Zephyr Espressif system-requirements doc]; whether a build with both off needs any is unverified.
**How to avoid:** keep Bluetooth, Wi-Fi and the radio stack off; if the first build demands blobs, add `west blobs fetch hal_espressif` as a CI step and a `THIRD_PARTY.md` row, and record it in `DECISIONS.md`.
**Warning signs:** a missing `.a` or `.bin` named in the link error.

### Pitfall 5: ESP32-S3 simple boot versus MCUboot
**What goes wrong:** a flash map written in Phase 1 contradicts the one Phase 2 fixes, and flash maps are one-way.
**Why it happens:** the upstream `partitions_0x0_amp_16M.dtsi` looks ready to use.
**How to avoid:** Phase 1 declares no flash map (D-09); the ESP "simple boot" with a single image is the default when no bootloader option is set [CITED: boards/espressif/common/building-flashing.rst].
**Warning signs:** `slot0_partition` in the Phase 1 board files.

### Pitfall 6: Kconfig default from devicetree is silently off
**What goes wrong:** a symbol written `default y if $(dt_nodelabel_bool_prop,obl_board,role-committee)` is `n` everywhere.
**Why it happens:** `dt_nodelabel_bool_prop` returns `n` for a missing node or property and when no devicetree is loaded (for example in sysbuild Kconfig domains); a label is not a path; `dt_nodelabel_has_prop` warns on boolean properties, so use the `_bool_prop` form; a default can be overridden in `prj.conf`; the symbols must be defined in a Kconfig file that the module sources [VERIFIED: v4.5.1 `scripts/kconfig/kconfigfunctions.py` read]. `native_sim` needs an `obl_board` node of its own through an overlay.
**How to avoid:** this is documentation only; the actual result is **supplied separately** and must not be guessed. Use `CONFIG_*` from `prj.conf` as the fallback if the sketch fails.
**Warning signs:** the role symbol has the same value on boards whose nodes differ.

### Pitfall 7: `tee` hides a build failure
**What goes wrong:** `west build ... | tee log` returns success when the build failed.
**Why it happens:** the exit status of a pipeline is the last command's unless `pipefail` is set.
**How to avoid:** `set -o pipefail`, or redirect to a file and print it afterwards.
**Warning signs:** a green job with a red build log.

### Pitfall 8: Windows checkout breaks `--check`
**What goes wrong:** the generated table differs from the committed one on a developer PC with CRLF.
**Why it happens:** git converts line endings by default on Windows.
**How to avoid:** `.gitattributes` with `* text=auto eol=lf`; generator writes with `newline="\n"` and reads tolerate CRLF (pattern in `obl-core`).
**Warning signs:** `OUTDATED` on a clean checkout of a Windows machine only.

### Pitfall 9: The layout check breaks its own rule F014
**What goes wrong:** `tests/layout/` holds 17 proving files, a fixture helper and a coverage guard, which is 19 files and leaves one spare; any addition breaks F014 (at most 20 files).
**Why it happens:** one file per rule is what the roadmap asks for.
**How to avoid:** put the 17 rule files in `tests/layout/rules/` and keep helper and guard in `tests/layout/`. Both folders are listed in `layout.toml` (F009). Decide and write the extension list for F014 explicitly (does a `.py` count? does `.toml`?) so tools and tests agree.
**Warning signs:** F014 finding for `tests/layout`.

### Pitfall 10: Native 32-bit `native_sim`
**What goes wrong:** `native_sim/native` (32-bit) needs 32-bit host libraries; the 64-bit variant `native_sim/native/64` does not.
**Why it happens:** `board.yml` of `native_sim` has a variant named `64` [VERIFIED: v4.5.1 `native_sim` board.yml]. Whether the CI image has the 32-bit libraries is `[ASSUMED]`.
**How to avoid:** use `native_sim/native/64` in CI and in the devcontainer.
**Warning signs:** link errors about `-m32`.

### Pitfall 11: Python venv write in a root container
**What goes wrong:** `west packages pip --install` refuses outside a virtual environment or tries to change the image's venv.
**Why it happens:** the check `--ignore-venv-check` exists for this reason.
**How to avoid:** do not run `--install` in CI; the image's requirements are preinstalled. If the image's requirement versions differ from Zephyr v4.5.1's, list with `west packages pip` and compare, Open Question 5.
**Warning signs:** pip errors about externally managed environment.

## Code Examples

### Parsing the linker table (regex, tolerant of unit and spacing)

```python
# Source: written for this phase; the table format is Zephyr's CONFIG_OUTPUT_PRINT_MEMORY_USAGE output.
# Column names and region names MUST be confirmed with the first build log. [ASSUMED]
import re
ROW = re.compile(r"^\s*([A-Za-z0-9_]+):\s+(\d+)\s+(B|KB|MB)\s+(\d+)\s+(B|KB|MB)\s+([\d.]+)%", re.M)
UNIT = {"B": 1, "KB": 1024, "MB": 1024 * 1024}
def used_bytes(log_text: str) -> dict[str, int]:
    rows = ROW.findall(log_text)
    if not rows:
        raise SystemExit(2)          # cannot run: never pass by checking nothing
    return {name: int(u) * UNIT[unit] for name, u, unit, _s, _su, _p in rows}
```

### Manifest pin check (text level, no YAML)

```python
# Source: written for this phase.
import re, sys
SHA = re.compile(r"^\s*revision:\s*([0-9a-f]{40})\b(?:\s*#\s*(\S.*))?$")
for lineno, line in enumerate(open("west.yml", encoding="utf-8"), 1):
    if line.strip().startswith("revision:") and not SHA.match(line):
        print(f"M010 west.yml:{lineno}: revision is not a 40-hex commit")
```

### Layout rule test (fixture pattern)

```python
# Source: pattern of obl-core tools/lint/test_lint.py, adapted.
def test_F015_boards_hold_no_c(tmp_path):
    make_tree(tmp_path, {"boards/x/main.c": "/* SPDX-License-Identifier: Apache-2.0 */\n"})
    result = run_layout(root=tmp_path)
    assert result.code == 1 and "F015 boards/x/main.c" in result.out
```

### Kconfig default from a devicetree property (documentation only; result supplied separately)

```kconfig
# Sketch from the research notes; untested under v4.5.1. Do not treat as verified.
config OBLFW_ROLE_COMMITTEE
	bool "Committee role"
	default y if $(dt_nodelabel_bool_prop,obl_board,role-committee)
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `west sdk install -t/--toolchains` | `--gnu-toolchains` | Zephyr 4.x [VERIFIED: v4.5.1 `west sdk` source] | Use the new option in README |
| Board names such as `native_sim_64` | Qualifier form `native_sim/native/64` | Hardware model v2 | Use qualifiers everywhere |
| Overlay file `<board>.overlay` | `<board>_<soc>[_<cpu>].overlay` with underscores for qualifiers | Hardware model v2 | `native_sim_native_64.overlay` [ASSUMED: file naming] |
| Single flat boards folder | Vendor folders with `board.yml` | Hardware model v2 | `boards/lilygo/t_beam_1w/` |
| MCUboot swap default scratch | `MCUBOOT_MODE_SWAP_USING_OFFSET` as sysbuild default | 4.5 [VERIFIED: sysbuild bootloader Kconfig read] | Phase 2 |

**Deprecated/outdated:** `west sdk install -t`; PlatformIO plans of the old README (removed by D-12); `BOOT_SIGNATURE_TYPE_RSA` as the sysbuild default (use ECDSA P-256 in Phase 2; `BOOT_SIGNATURE_KEY_FILE` accepts a comma-separated list in 4.5.1).

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `manifest: version: "1.5"` is an accepted schema version for `name-allowlist` | Pattern 1 | `west manifest --validate` fails; fix by reading the error and the manifest schema |
| A2 | `path: modules/lib/obl-core` is a fine location | Pattern 1 | Cosmetic; any path works |
| A3 | A module with `module.yml` but no `zephyr/CMakeLists.txt` or `Kconfig` is accepted | Pattern 8 | First build fails; add `build: cmake:` and a Kconfig file |
| A4 | ESP32-S3 console wiring (native USB serial/JTAG versus GPIO43/44) is not confirmed by the board documents | Pattern 8 | A built image that prints nothing on hardware; check the schematic |
| A5 | A plain ESP32-S3 build without radio needs no blobs and may need a partition node or `zephyr,code-partition` | Pitfalls 4, 5 | CI step `west blobs fetch hal_espressif` and a licence row, or board file edits |
| A6 | Linker table column names and ESP32-S3 region names | Pattern 6, Code Examples | `measure.py` regex needs adjusting after the first log; tests catch it |
| A7 | Two-pass linking can print slightly different totals; use the last table | Pattern 6 | A budget off by a few bytes |
| A8 | Allowlist of five names is complete for the three targets | Standard Stack | First CI build names a missing module; add it in its own commit |
| A9 | `native_sim/native/64` suffices and the image lacks 32-bit libraries | Pitfall 10 | Use the 32-bit target or install multilib |
| A10 | `--stop_at=<seconds>` ends a `native_sim` run | Open Question 4 | Use `timeout` or exit from `main()` |
| A11 | Overlay file name for native_sim is `native_sim_native_64.overlay` | State of the Art | Overlay silently not applied; check the build log for "Found overlay" |
| A12 | RAM limits and the T-Beam flash limit have no basis until the first measurement | Pattern 6 | Hand-written values must be replaced by measured plus headroom, with reasons |
| A13 | The specification version string "0.7.1" has no symbol in `obl-core` yet | Pattern 8 | Duplicated constant; replace when `obl-core` provides one |
| A14 | The SPDX allow-list beyond Apache-2.0, MIT, BSD-*, ISC | Pattern 7 | A third-party licence refused or accepted wrongly; user decides the list |
| A15 | `west packages pip --install` in the root-user CI container | Pitfall 11 | See Open Question 5 |

## Open Questions (RESOLVED)

Every question below is resolved for planning; the line starting "RESOLVED" under each says where. Facts that only the first CI run can show stay listed in the Assumptions Log, not here.

1. **Which `obl-core` commit is pinned?** (RESOLVED)
   - What we know: `origin/dev` of `obl-core` is `7038458458edf06216ed6f87bc4cdf9a1d219364`; the local `dev` tip is `696920dc7dc018f65a69be118e63bbd7549d9f46` ("test: first Zephyr build of the module passed"), eight commits ahead. D-02 wants the newest `dev` commit; D-06 forbids a push without request. The repository is public.
   - What's unclear: whether the user pushes `obl-core` `dev`.
   - Recommendation: ask the user to push `obl-core` `dev` before the CI is first run, then pin its tip. Until then pin `7038458...` locally for tests only, and say so in the plan.
   - RESOLVED: by D-02, D-06 and the final section "First-build check results". Plan 03 pins the newest local `obl-core` `dev` commit at the time it runs (the tip after the two commits of plan 02); plan 02 records the full hash in its SUMMARY under "obl-core pin for plan 03" and plan 03 compares `west.yml` with that record. Nothing is pushed. CI cannot fetch the pin until the user pushes `obl-core` `dev`; plan 03 (threat T-03-06) and plan 08 state this and do not depend on a push.

2. **Do the two first-build checks pass under v4.5.1?** (`obl-core` as a Zephyr module; Kconfig default from a devicetree property.) (RESOLVED)
   - What we know: an agent is running them on the developer PC. Not part of this research.
   - What's unclear: the outcome.
   - Recommendation: **result supplied separately**. The planner puts a task that records both results in `.planning/DECISIONS.md` and a gate before the CI tasks that depend on them.
   - RESOLVED: by the final section "First-build check results": both checks PASS, on Zephyr 4.4.2 and not on v4.5.1. The v4.5.1 confirmation is the job `zephyr` of the `obl-core` CI (plan 02) and the build matrix of the firmware CI (plan 08), both of which first run after the user pushes. Plan 08 (Task 3) records both results in `.planning/DECISIONS.md`; plan 03 (Task 3) also builds the module wiring locally on 4.4.2 for an ARM board. No gate is needed, because the results are already known.

3. **Does a no-radio ESP32-S3 build need blobs, a partition node, or `zephyr,code-partition`?** (RESOLVED)
   - Recommendation: first CI run of `t_beam_1w` answers it; keep the board files minimal and add only what the error names.
   - RESOLVED: plan 04 (Task 2, must-have on the partition node). Zephyr v4.5.1's Espressif build reads the image offset from a partition node (`soc/espressif/common/CMakeLists.txt`) and fails without one, so the board includes the SoC vendor's stock 16 MB partition file and names its first image slot as `zephyr,code-partition`; this is build plumbing, not the project's flash map, and BRD-04 replaces it in Phase 2. Whether a blob is needed (A5) stays open and is answered by the first CI run of `t_beam_1w`, then fixed forward (Pitfall 4).

4. **Does the `native_sim` job run the binary?** (RESOLVED)
   - Recommendation: yes. `main()` prints the three versions and returns; the job runs `build/zephyr/zephyr.exe` with a time limit and greps the version line, which proves `obl-core` links and runs. If `--stop_at` is wrong, use `timeout`. Twister and ztest start with Phase 5 tests.
   - RESOLVED: plan 08 (Task 1). The native_sim build step runs `zephyr.exe` under `timeout 10`, ignores its exit status and requires the line `oblfw <x.y.z> obl-core <x.y.z> spec 0.7.1` with `grep -E`; `timeout` is used, so assumption A10 (`--stop_at`) is not needed.

5. **README equals CI (D-17).** (RESOLVED)
   - Proposal: README holds a fenced block between `<!-- BEGIN SETUP -->` markers with the four commands. A stdlib script `tools/lint/setup_check.py` extracts the commands and requires each (`west update`, `west packages pip`, `west sdk install`) to appear in CI, or in the devcontainer file, with the one documented exception that CI uses `west init -l` where the README uses `west init -m ... --mr dev`. The same script requires the image tag in `.devcontainer/devcontainer.json` to equal the one in the workflow.
   - Alternative if the planner wants no extra script: a CI job that executes the README block verbatim from the pushed commit; costs one more west checkout.
   - RESOLVED: the proposal is adopted in plan 08 (Task 2). The README holds the setup block between `<!-- BEGIN SETUP -->` and `<!-- END SETUP -->`; `tools/lint/setup_check.py` (rules S001 to S012, tests in `tests/layout/test_setup_check.py`) requires the commands in CI, the one documented difference being `west init -l` in CI against `west init -m ... --mr dev` in the README, and keeps the image tag and SDK version of README, workflow and `.devcontainer/devcontainer.json` equal.

6. **Packages pip in the container.** `west packages pip` (list) versus `--install`; propose list-only plus a comparison with the image, decide at first run. (RESOLVED)
   - RESOLVED: the README setup block uses `west packages pip --install`, as D-17 fixes it. Where: plan 08 (Task 2), file `README.md`, between the lines `<!-- BEGIN SETUP -->` and `<!-- END SETUP -->`; rule S001 of `setup_check.py` requires that command in the block. CI does not run it: the container image already carries the Python requirements (Pitfall 11), so the workflow of plan 08 has no pip step, and the plans add no list-and-compare step. A mismatch between the image's requirements and those of Zephyr v4.5.1 would show as a build error in the first CI run and is then fixed forward.

7. **Provisional budgets.** Flash 640 KiB for the Wio is derived (D-10); RAM and T-Beam values are measured after the first build plus a written headroom rule. The user may want a different headroom. (RESOLVED)
   - RESOLVED: plan 07 (Task 1), file `tools/footprint/budgets.toml`. Wio flash is 655360 B (640 KiB, D-10); Wio RAM is 24576 B (about four times the 6080 B of the first-build check); T-Beam flash is 1048576 B and RAM 131072 B. Each limit has a reason string, the Wio RAM and both T-Beam limits are named in a `provisional` list, and the headroom rule is written in the file: after the first CI run, measured size rounded up to the next KiB plus 25 percent. The user can change the headroom later; that is a one-line edit with a reason.

8. **ESP32-S3 console and pins.** Needs the schematic; D-09 says leave out what is unconfirmed. (RESOLVED)
   - RESOLVED: plan 04 (Task 2) follows D-09. The only pin written is the LED on GPIO18 (active high), cited from the board maker's document in a comment, and it is dropped if the document cannot confirm it. The console uses the SoC's USB serial node, as the model board does, and a comment marks the wiring as unconfirmed until the first hardware check; GPIO43 and GPIO44 are not wired on a guess. The schematic is not read in Phase 1.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| git | everything | yes | 2.52.0 | none needed |
| Python >= 3.11 | check tools | yes | 3.14.2 | none needed |
| Docker | `.devcontainer/`, local `native_sim` | yes | 29.8.0 | Linux host without container |
| CMake | board builds on the PC | yes | 4.2.1 | the SDK ships one |
| Ninja | board builds on the PC | yes | 1.13.2 | the SDK ships one |
| west | workspace | not on the PATH of the probing shell | n/a | installed by `west packages pip` or the CI image (west 1.5.0) |
| Zephyr SDK 1.0.1 | board builds | not probed (no builds allowed) | n/a | `west sdk install` |
| CI image `ghcr.io/zephyrproject-rtos/ci:v0.30.0` | CI and devcontainer | published (checked through the repository) | v0.30.0 | none |

**Missing with fallback:** west and the SDK on a fresh developer PC are installed by the D-17 steps. Nothing blocks planning.

## Security Domain

`security_enforcement` is on (ASVS level 1). Phase 1 has no authentication, sessions, network service or cryptography; the relevant controls are build-chain controls.

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no | n/a |
| V3 Session Management | no | n/a |
| V4 Access Control | no | n/a (CI token read-only) |
| V5 Input Validation | limited | the check tools read repository files only; reject unparseable input with exit 2 |
| V6 Cryptography | no | none in Phase 1; Phase 2 signing keys never in the repository (`ARCHITECTURE.md` section 9) |
| V14 Configuration | yes | pinned SHAs for Zephyr, `obl-core`, actions and the container tag; `permissions: contents: read`; no secrets |

### Known Threat Patterns for this stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Moving a branch or tag pin swaps in different code | Tampering | Full-SHA pins, manifest check, `rev-parse` comparison in CI |
| Third-party action compromise | Tampering, Elevation | First-party actions only, pinned by full SHA, read-only token |
| Untrusted event text in `run:` (command injection) | Tampering | No `github.event.*` in `run:`; matrix values are static |
| Copyleft code entering the tree | Legal, not STRIDE | F016 refuses it; `THIRD_PARTY.md` row check |
| Binary blobs entering through a module | Tampering | Blob fetch only by an explicit CI step with a `THIRD_PARTY.md` row |
| Secrets or private paths in logs | Information disclosure | Repo-relative paths in tool output; no secret exists |

## Sources

### Primary (HIGH confidence)
- Zephyr v4.5.1 source tree, files read: `west.yml`, `VERSION`, `SDK_VERSION`, `boards/seeed/wio_tracker_l1/*`, `boards/rakwireless/rak4631/*`, `boards/espressif/esp32s3_devkitc/*`, `boards/lilygo/tdongle_s3/*`, `dts/vendor/nordic/nrf52840_partition_uf2_sdv7.dtsi`, `dts/xtensa/espressif/esp32s3/*`, `scripts/kconfig/kconfigfunctions.py`, `scripts/schemas/module-schema.yaml`, `scripts/zephyr_module.py`, `cmake/modules/dts.cmake`, `cmake/mcuboot.cmake`, `Kconfig.zephyr`, `lib/libc/picolibc/Kconfig`, `doc/develop/west/manifest.rst`, `doc/develop/west/built-in.rst`, `doc/develop/modules.rst`, `doc/build/version/index.rst`, `doc/build/kconfig/preprocessor-functions.rst` (https://github.com/zephyrproject-rtos/zephyr, tag v4.5.1)
- `zephyrproject-rtos/docker-image` v0.30.0: `Dockerfile.base`, `Dockerfile.ci`, README
- `zephyrproject-rtos/sdk-ng` release v1.0.1 asset list
- west `project.py` (update options) and PyPI west 1.5.0
- Repository files: `.planning/ARCHITECTURE.md`, `REQUIREMENTS.md`, `ROADMAP.md`, `research/*.md`, `01-CONTEXT.md`; `obl-core`: `zephyr/module.yml`, `zephyr/CMakeLists.txt`, `zephyr/Kconfig`, `cmake/obl.cmake`, `include/obl/base.h`, `tests/consumers/zephyr/*`, `tools/lint/lint.py`, `tools/lint/test_lint.py`, `tools/gen/gen_modules.py`, `.github/workflows/ci.yml`

### Secondary (MEDIUM confidence)
- Zephyr example application `west.yml` (T2 topology, allowlist)
- LilyGo-LoRa-Series repository, `docs/en/t_beam_1w_lr2021/t_beam_1w_lr2021.md` and `LR2021_PingPong.ino` (pins)
- Zephyr Espressif board docs (`building-flashing.rst`, `system-requirements.rst`) for simple boot and blobs

### Tertiary (LOW confidence)
- Linker table column names and ESP32-S3 region names from training knowledge, to be confirmed by the first build log
- `native_sim` command-line options

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH for Zephyr pin, SDK, image and action SHAs (looked up this session); MEDIUM for the allowlist (first CI build confirms)
- Architecture: MEDIUM. Patterns follow Zephyr's own T2 example and `obl-core` tool patterns; the CI file has not been run
- Pitfalls: MEDIUM. Pitfalls 1-3 and 6 are checked against source; 4, 5, 10 and 11 are untested
- T-Beam board: LOW for console and flash-map details; HIGH for the file set and pin list taken from the maker's document

**Research date:** 2026-12-20
**Valid until:** 2027-01-19 for stable facts; re-resolve the action SHAs and the `obl-core` pin on the day of implementation.

## First-build check results (supplied 20 December 2026)

Both checks of the roadmap research flag were run on the developer PC with **Zephyr 4.4.2** (the newest Zephyr available there without a download), not v4.5.1. They prove the wiring; the CI of this phase repeats the module build on v4.5.1.

**1. `obl-core` as a Zephyr module: PASS.** The consumer `tests/consumers/zephyr` of `obl-core` was built with `west build ... -- -DEXTRA_ZEPHYR_MODULES=<obl-core>` and without sysbuild for `nrf52840dk/nrf52840` and `qemu_cortex_m3` (`wio_tracker_l1` does not exist in 4.4.2).
- The module was found (`CONFIG_ZEPHYR_OBL_CORE_MODULE=1`); `CONFIG_OBL=y` and all `CONFIG_OBL_LAYER_*` were on by default.
- All 27 sources of `cmake/sources.cmake` compiled; with `CONFIG_OBL_LAYER_WIRE=n` only `src/base/base_version.c` compiled, and the layers above were hidden by their `depends on` chain.
- `obl_base_version` is linked into `zephyr.elf`; no warning came from `obl-core`. Sizes: nRF52840 22924 B flash / 6080 B RAM, qemu_cortex_m3 9472 B / 4104 B (empty consumer).
- No change to `obl-core`'s Zephyr files was needed. The library name is `..__<path>__obl-core__zephyr` when the module lies outside the west workspace; inside the firmware's workspace it is shorter. `zephyr_library_named(obl_core)` would make it fixed (optional, an `obl-core` change per D-03).
- `obl-core` commit `696920d` records the result.

**2. Kconfig default taken from a devicetree property: PASS.** A scratch app (not in any repository) with an own binding and three overlays showed that `default $(dt_node_int_prop_int,/node,prop) if $(dt_node_has_prop,/node,prop)`, `$(dt_nodelabel_int_prop,label,prop)`, `$(dt_chosen_path,...)`, `$(dt_compat_enabled,...)` and `$(dt_node_bool_prop,...)` all follow the overlay (250, 4000) and fall back to the plain default (1000) without the node. An overlay change in an existing build directory was picked up without a pristine build. A `prj.conf` value overrides a symbol with a prompt; a symbol without a prompt keeps the devicetree value.
- **Pitfall: commas.** The Kconfig preprocessor splits arguments at commas, so a compatible or chosen name such as `obl,...` fails ("bad number of arguments"). Put it in a Kconfig variable first (`OBL_COMPAT := obl,...`, then `$(OBL_COMPAT)`), as Zephyr's own `drivers/led_strip/Kconfig.ws2812` does.
- Guard a property read with `if $(dt_node_has_prop,...)`; an application `Kconfig` must end with `source "Kconfig.zephyr"`; the binding was found in the app's `dts/bindings/`.
- `menuconfig` was not tested (interactive); values saved there count as user values.

**Consequence for Open Questions 1 and 2.** Question 2 is answered for Zephyr 4.4.2; the plan keeps the v4.5.1 confirmation in CI. Question 1 is answered by D-02 and D-06: the pin is the newest local `obl-core` `dev` commit when the plan runs (now `696920d`). Nothing is pushed in this phase, so CI cannot fetch the pin before the user pushes `obl-core` `dev` together with or before `obl-firmware`; CI does not run before that push anyway. The plan says so; it does not ask for a push.
