# Phase 1: Structure and checks - Pattern Map

**Mapped:** 2026-12-20
**Files analyzed:** 31 new or modified (folders listed in CONTEXT "Claude's Discretion" and RESEARCH "Recommended Project Structure")
**Analogs found:** 22 exact or role-match / 31 (the rest have no codebase analog; use RESEARCH patterns)

All analog paths are relative to the root of the repository named. `obl-firmware` holds no code today, so every analog lives in `obl-core` (read only). Nothing is copied across repositories (CONTEXT, Reusable Assets): the firmware writes its own tools in the same style.

Important finding: `obl-core` carries **no** `SPDX-License-Identifier` lines in its sources (grep over `.c .h .py .cmake .yml`: none). The firmware's SPDX header is therefore new (STR-06, D-18 context); there is no analog to copy. Use `SPDX-License-Identifier: Apache-2.0` as first line, as RESEARCH Pattern 7 and the `west.yml` sketch show.

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `tools/lint/layout.py` | utility (check) | batch / transform | `obl-core` `tools/lint/lint.py` | exact |
| `tools/lint/layout.toml` | config | transform (table) | `obl-core` `schema/modules.toml` (shape as rendered in `tools/lint/test_lint.py` `render_toml`, lines 65-78) | role-match |
| `tests/layout/_fixtures.py` | test helper | file-I/O | `obl-core` `tools/lint/test_lint.py` lines 36-163 (fixture builders `put`, `build_good_tree`) | exact |
| `tests/layout/rules/test_F001_*.py` ... `test_F017_*.py` (17) | test | request-response (subprocess) | `obl-core` `tools/lint/test_lint.py` `test_L0xx_*` methods, lines 297-310, 605-621, 765-771 | exact |
| `tests/layout/test_coverage.py` | test | batch | `obl-core` `tools/lint/test_lint.py` lines 186-199, 795-800 | exact |
| `tools/lint/gen_architecture.py` | utility (generator) | file-I/O | `obl-core` `tools/gen/gen_modules.py` | exact |
| `tools/lint/test_gen_architecture.py` (or in `tests/`) | test | file-I/O | `obl-core` `tools/gen/test_gen.py` | role-match (not read; same style as test_lint) |
| `docs/architecture.md` | doc with generated block | file-I/O | `obl-core` `docs/conformance.md` (markers, written by `gen_modules.py`) | role-match |
| `tools/lint/manifest_check.py` | utility (check) | batch | `obl-core` `tools/lint/lint.py` (output format, exit codes) | role-match |
| `tools/lint/setup_check.py` (README equals CI, Open Question 5) | utility (check) | batch | `obl-core` `tools/lint/lint.py` | role-match |
| `tools/footprint/measure.py` | utility (check) | transform (log parse) | `obl-core` `tools/lint/lint.py` (exit 0/1/2 contract) | partial |
| `tools/footprint/budgets.toml` | config | transform | `obl-core` `schema/modules.toml` (TOML-as-single-source) | partial |
| `tools/footprint/test_measure.py` | test | request-response | `obl-core` `tools/lint/test_lint.py` | role-match |
| `.github/workflows/ci.yml` | config (CI) | event-driven | `obl-core` `.github/workflows/ci.yml` | exact (style); container/west jobs no analog |
| `west.yml` | config | n/a | none in codebase (RESEARCH Pattern 1) | no analog |
| `zephyr/module.yml` | config | n/a | `obl-core` `zephyr/module.yml` | exact |
| `app/CMakeLists.txt` | config (build) | n/a | `obl-core` `tests/consumers/zephyr/CMakeLists.txt` | exact |
| `app/prj.conf` | config | n/a | `obl-core` `tests/consumers/zephyr/prj.conf` | exact |
| `app/src/main.c` (or `app/main.c`) | component | request-response | `obl-core` `tests/consumers/zephyr/src/main.c` | role-match |
| `app/VERSION` | config | n/a | none (RESEARCH Pattern 8, Zephyr doc) | no analog |
| `app/boards/*.overlay` | config (devicetree) | n/a | none | no analog |
| `boards/lilygo/t_beam_1w/*` | config (board) | n/a | none in codebase (upstream `lilygo/tdongle_s3`, RESEARCH Pattern 8) | no analog |
| `dts/bindings/board/obl,board.yaml`, `dts/bindings/vendor-prefixes.txt` | config (binding) | n/a | none | no analog |
| `.devcontainer/devcontainer.json` | config | n/a | none | no analog |
| `.gitattributes` | config | n/a | `obl-core` `.gitattributes` (rule L090 line `* text=auto eol=lf`) | exact |
| `.gitignore` (modify) | config | n/a | existing firmware file (drop PlatformIO and editor lines) | self |
| `THIRD_PARTY.md` | doc | n/a | none | no analog |
| `CHANGELOG.md` | doc | n/a | `obl-core` change log (name not read; D-03 says "change log") | partial |
| `README.md` (modify build section, RAK4631 row) | doc | n/a | existing firmware README, sections "Status" and "Boards" | self |
| `.planning/DECISIONS.md` (record the two first-build results) | doc | n/a | existing file | self |
| `obl-core` `.github/workflows/ci.yml` (D-04: Zephyr job) and `zephyr/*` fixes (D-03) | config (CI) | event-driven | same file, jobs `checks` and `cross` | exact |

## Pattern Assignments

### `tools/lint/layout.py` (utility, batch)

**Analog:** `obl-core` `tools/lint/lint.py` (1108 lines; read lines 1-260 and 1078-1108)

**Module docstring and contract** (lines 1-18): usage line, "never writes a file and prints only paths relative to --root", output line, last line, exit codes. Copy the shape, with F-rules:
```python
#!/usr/bin/env python3
"""Structure check for obl-core, driven by schema/modules.toml (decision D-05).

Usage:
    python -B tools/lint/lint.py [--root DIR] [--list-rules]

Output line: <RULE> <path>[:<line>]: <message>
Last line:   lint: ok (<n> modules, <m> files)   or   lint: <k> finding(s)

Exit codes: 0 no finding, 1 findings, 2 the check cannot run (modules.toml
missing, unreadable, invalid or without any module); exit 2 prints one line
"L000 <reason>", so the check can never pass by measuring nothing.

Python standard library only (Python 3.11 or newer for tomllib).
"""
```
Firmware version: `layout.toml` replaces `schema/modules.toml`, rule `F000` replaces `L000`.

**Imports and guarded tomllib** (lines 46-57):
```python
import argparse
import os
import posixpath
import re
import sys
from pathlib import Path

try:
    import tomllib
except ImportError:  # Python older than 3.11
    tomllib = None
```

**Rule table, one list used by `--list-rules` and by the coverage guard** (lines 62-92): `RULES = [("L000", "..."), ("L001", "..."), ...]` as `(id, text)` tuples. Firmware: F000 (cannot run) plus F001 to F017 with the text of `.planning/ARCHITECTURE.md` section 8; F016 covers SPDX and `THIRD_PARTY.md` (RESEARCH Pattern 7).

**Abort exception and table loading with exit 2** (lines 135-136, 167-200):
```python
class LintAbort(Exception):
    """The check cannot run (exit 2)."""

def load_table(root):
    if tomllib is None:
        raise LintAbort("Python 3.11 or newer is required (tomllib)")
    try:
        raw = (root / "schema" / "modules.toml").read_bytes()
    except FileNotFoundError:
        raise LintAbort(f"{TOML_PATH} is missing")
    except OSError:
        raise LintAbort(f"{TOML_PATH} cannot be read")
    try:
        data = tomllib.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise LintAbort(f"{TOML_PATH} is invalid: {exc}")
```
plus typed helpers `_str`, `_strlist`, `_tables` (lines 167-185) that raise `LintAbort` on a wrong type.

**Path safety helper** (lines 246-249): `safe_rel(path)` rejects absolute, backslash, drive and `..` paths. Copy for every path read from `layout.toml`.

**Comment and string stripping scanner** (line 252 onward, `scan(text)` returns two views with identical line breaks): needed for F001-F008 and F012 (RESEARCH Pattern 3). Read lines 252-420 of `lint.py` before writing the firmware scanner; the forbidden-call regexes at lines 98-112 (`FORBIDDEN_CALLS`, `CALL_RE`, `PAREN_CALL_RE`, `ALIAS_RE`) are the model for F012 (add `k_malloc`, `k_heap_alloc`).

**Include directive regexes** (lines 125-127), usable for the include-direction rules:
```python
INCLUDE_DIRECTIVE_RE = re.compile(r"(?:#|%:|\?\?=)[ \t]*(include_next|include|import)(?![A-Za-z0-9_])(.*)", re.S)
INCLUDE_ARG_RE = re.compile(r'[ \t]*(?:<([^>\n]*)>|"([^"\n]*)")[ \t]*')
```

**main(): options, exit codes, output** (lines 1080-1104):
```python
def main(argv=None):
    ap = argparse.ArgumentParser(description="Structure check for obl-core.")
    ap.add_argument("--root", help="repository root (default: two folders above this script)")
    ap.add_argument("--list-rules", action="store_true", help="print the rule ids and exit")
    args = ap.parse_args(argv)
    ...
    root = Path(args.root) if args.root else Path(__file__).resolve().parents[2]
    try:
        table = load_table(root)
    except LintAbort as exc:
        print(f"L000 {exc}")
        return 2
    lint = Lint(root, table)
    lint.run()
    for rule, path, line, msg in sorted(lint.findings):
        where = f"{path}:{line}" if line else path
        print(f"{rule} {where}: {msg}")
    if lint.findings:
        print(f"lint: {len(lint.findings)} finding(s)")
        return 1
    print(f"lint: ok ({len(table.modules)} modules, {lint.nfiles} files)")
    return 0

if __name__ == "__main__":
    sys.exit(main())
```
Findings are tuples `(rule, relpath, line, message)`; paths are always relative to `--root` (neutral CI logs). Note: `parents[2]` works because `lint.py` sits in `tools/lint/`; the firmware `layout.py` sits in the same depth, so the same expression is correct.

**Firmware-specific, no analog:** F017 text-level devicetree check, F009 two-way folder check, F014 file count (RESEARCH Pattern 3, Pitfall 9).

---

### `tests/layout/_fixtures.py`, `tests/layout/rules/test_F0xx_*.py`, `tests/layout/test_coverage.py` (test)

**Analog:** `obl-core` `tools/lint/test_lint.py` (read lines 1-270, 790-814)

Difference to plan for: `obl-core` keeps all tests in one class in one file. The firmware splits them (one file per rule in `tests/layout/rules/`, helper and guard in `tests/layout/`) to stay under F014's 20 files (RESEARCH Pitfall 9). The shared helpers move to `_fixtures.py`.

**Repo path and tool path** (lines 26-27):
```python
REPO = Path(__file__).resolve().parents[2]
LINT = REPO / "tools" / "lint" / "lint.py"
```
Firmware: tests are one level deeper (`tests/layout/rules/`), so use `parents[3]` there and `parents[2]` in `tests/layout/`. Run with `python3 -B -m unittest discover -s tests/layout -t .` (RESEARCH Pattern 5), so folders need `__init__.py` or use `-t .` namespace discovery; decide in the plan, and count those files for F014.

**Fixture builder from Python strings in a temp dir outside the repo** (lines 127-162): `put(root, rel, text)` writes bytes with parents created; `build_good_tree(root)` builds a clean tree; `inside(tree, REPO)` guards against writing in the repo:
```python
def put(root, rel, text=""):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
```

**Test class set-up and run helper** (lines 204-218):
```python
class LintTests(unittest.TestCase):
    def setUp(self):
        RAN.append(self._testMethodName)
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tree = Path(self._tmp.name)
        self.assertFalse(inside(self.tree, REPO), "temporary tree must be outside the repository")
        build_good_tree(self.tree)

    def run_lint(self, tree=None):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        res = subprocess.run([sys.executable, "-B", str(LINT), "--root", str(tree or self.tree)],
                             capture_output=True, text=True, cwd=str(self.tree), env=env)
        return res.returncode, res.stdout
```

**Mutate one thing, expect one rule** (lines 220-254):
```python
    def mutate(self, rel, fn):
        path = self.tree / rel
        text = path.read_bytes().decode("utf-8")
        new = fn(text)
        self.assertNotEqual(text, new, "mutation of %s changed nothing" % rel)
        path.write_bytes(new.encode("utf-8"))

    def expect(self, rule, path=None):
        code, out = self.run_lint()
        self.assertEqual(code, 1, out)
        lines = [l for l in out.splitlines() if l.startswith(rule + " ")]
        self.assertTrue(lines, "no %s in output:\n%s" % (rule, out))
        ...
        self.assertTrue(out.splitlines()[-1].endswith("finding(s)"), out)
```

**Typical negative test** (lines 297-299, 765-767):
```python
    def test_L014_unlisted_gen_file(self):
        put(self.tree, "src/gen/orphan.c", "int obl_coding_orphan(void)\n{\n    return 1;\n}\n")
        self.expect("L014", "src/gen/orphan.c")

    def test_L090_no_gitattributes(self):
        (self.tree / ".gitattributes").unlink()
        self.expect("L090", ".gitattributes")
```
Firmware naming: `test_F0xx_<what>`; file name `test_F0xx_<topic>.py`.

**Coverage guard** (lines 795-800): every rule from `--list-rules` except the cannot-run rule must have a test whose method name starts with `test_<RULE>`:
```python
    def test_coverage_guard(self):
        names = [n for n in dir(LintTests) if n.startswith("test_L")]
        have = {n[5:9] for n in names}
        missing = [r for r in listed_rules() if r != "L000" and r not in have]
        self.assertEqual(missing, [], "rules without a negative test: %s" % missing)
```
Firmware version: match `rules/test_F0xx_*.py` file names against `listed_rules()` one to one (RESEARCH Pattern 3), not only method names.

**Snapshot proof that the tool and tests do not change the repo** (lines 165-193): `snapshot()` walks the repo with `(relpath, size, mtime_ns)`, skipping `.git` and `.planning` (`SNAPSHOT_SKIP`); `setUpModule` stores it, `tearDownModule` asserts equality. Reuse in `test_coverage.py`.

**Positive test on the real tree and no-absolute-path test** (lines 803-813): `test_real_tree_passes` runs the lint on `REPO` and expects exit 0; `test_output_has_no_absolute_paths` asserts `str(self.tree)` is not in the output. Both are required for the firmware.

**Exit-2 test** (lines 790-792): a tree without the table gives code 2 and output starting with the cannot-run rule id.

---

### `tools/lint/gen_architecture.py` (generator with `--check`)

**Analog:** `obl-core` `tools/gen/gen_modules.py` (read lines 1-80 and 488-535)

**Docstring** (lines 1-26): states write mode, `--check` mode (`OUTDATED`, exit 1), exit 2 on unreadable table or missing marker, "Output is UTF-8, no BOM, LF line endings, one final newline, no timestamps and no absolute paths, so that two runs give identical bytes".

**Markers and error type** (lines 38-45):
```python
MARKER_BEGIN = "<!-- BEGIN GENERATED: modules (tools/gen/gen_modules.py) -->"
MARKER_END = "<!-- END GENERATED: modules -->"

class SchemaError(Exception):
    """modules.toml is unreadable or invalid, or a marker is missing."""
```
Firmware markers: `<!-- BEGIN GENERATED: folders (tools/lint/gen_architecture.py) -->` and `<!-- END GENERATED: folders -->`. Input is `layout.toml` `purpose` fields (D-13).

**Input validation by whitelist** (lines 50-72): `NAME_RE`, `PATH_RE`, `_check_relative` reject absolute paths, `..`, odd characters. Copy `_check_relative` and `PATH_RE` for folder paths read from `layout.toml`, and add a single-line check for `purpose` (no pipe or newline, since it goes into a Markdown table cell).

**main(): `--check` vs write, byte comparison, LF output** (lines 491-531):
```python
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=None, help="repository root (default: two folders above this script)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="write nothing; exit 1 when a generated file is outdated")
    ...
    for rel, text in results:
        raw = text.encode("utf-8")
        target = root / rel
        current = target.read_bytes() if target.is_file() else None
        if args.check:
            if current != raw:
                note = ""
                if current is not None and current.replace(b"\r\n", b"\n") == raw:
                    note = " (only the line endings differ: the file has CRLF; run the generator to write LF)"
                print(f"OUTDATED {rel}{note}")
                outdated = True
        elif current == raw:
            print(f"unchanged {rel}")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
            print(f"wrote {rel}")
    return 1 if outdated else 0
```
`SchemaError` path prints `gen_modules: <msg>` to stderr and returns 2 (lines 508-510). One render function feeds both modes, so `--check` compares exactly what write mode would write (RESEARCH Pattern 4). The firmware writes only the region between markers and leaves the hand-written text alone; `obl-core` does the same for `docs/conformance.md` (header lines 9-10); see that file's region-replace function (grep `GENERATED` in `gen_modules.py`) when implementing.

**Tests:** `obl-core` `tools/gen/test_gen.py` (exists; not read). Read it when planning the firmware generator tests; expected cases: clean `--check` passes, a changed `purpose` makes `--check` exit 1, a missing marker exits 2, CRLF input is read and flagged.

---

### `tools/lint/manifest_check.py`, `tools/lint/setup_check.py`, `tools/footprint/measure.py` (utility checks)

**Analog:** `obl-core` `tools/lint/lint.py` for the contract only (no code to copy): output `<ID> <path>:<line>: <message>`, last-line summary, exit 0 clean, 1 findings, 2 cannot run, repo-relative paths, stdlib only, guarded `tomllib` import. `measure.py` additionally reads a build log, so the log-parsing regex in RESEARCH "Code Examples" is the only source for that part. Rule ids for the manifest check: `M0xx` (RESEARCH Code Examples uses `M010`); for the size check the failing cases required by RESEARCH Pattern 6 are: within limit exit 0, tiny limit exit 1, log without table exit 2, unknown board key exit 2.

Tests for these tools follow the `test_lint.py` pattern above (temp tree or temp log, subprocess, exit code, last-line check).

---

### `tools/lint/layout.toml` and `tools/footprint/budgets.toml` (config)

**Analog:** `obl-core` `schema/modules.toml`, in the shape its test fixture renders (`tools/lint/test_lint.py` lines 65-78):
```python
out = ['schema_version = 1\nspec_version = "0.7"\n']
...
'\n[layers.%s]\nmay_use = %s\npurpose = "Test layer."\n'
...
'\n[[folder]]\npath = "python/obl"\n'
```
Shape to copy: a `schema_version` key, `[[folder]]` array of tables with `path`, a `purpose` string per entry. Firmware `layout.toml`: `[[folder]]` with `path` and `purpose` (D-13), the component table, the F002 board-name list, the F014 extension list, the F016 SPDX allow and deny lists. `budgets.toml`: one table per board key with a comment giving the reason for each limit (D-10; sketch in RESEARCH Pattern 6).

---

### `.github/workflows/ci.yml` (CI, event-driven)

**Analog:** `obl-core` `.github/workflows/ci.yml` (read in full)

**Header comment states the rules of the file and the pinned items** (lines 1-15), then:
```yaml
name: ci

on:
  push:
    branches: [dev, main]
  pull_request:
    branches: [dev, main]
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: true

defaults:
  run:
    shell: bash

env:
  PYTHONDONTWRITEBYTECODE: "1"
```
STR-05 says push to `dev` and `main` only (RESEARCH Pattern 5); the `pull_request` and `workflow_dispatch` lines are optional, a planner decision.

**`checks` job, first, no extra tooling** (lines 40-69): `runs-on: ubuntu-24.04`, `timeout-minutes: 10`, checkout pinned by full SHA with `persist-credentials: false`, a Python-version step, then one step per tool:
```yaml
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false

      - name: Python is new enough
        run: |
          python3 -c "import sys; assert sys.version_info >= (3, 11)"

      - name: Generated files are up to date
        run: |
          python3 -B tools/gen/gen_modules.py --check
      - name: Layer and structure lint
        run: |
          python3 -B tools/lint/lint.py
      - name: Lint negative tests
        run: |
          python3 -B tools/lint/test_lint.py
```
Firmware equivalents: `layout.py`, `gen_architecture.py --check`, `manifest_check.py`, `setup_check.py`, the unittest discover commands.

**Pinned checkout SHA** is the same as RESEARCH lists (`3d3c42e5aac5ba805825da76410c181273ba90b1`, v7.0.1); re-resolve on the day (RESEARCH).

**Cross-build job pattern for the Zephyr job in obl-core (D-04)** (lines 135-169): job `cross` with `timeout-minutes: 20`, checkout step, install step with the `as_root` idiom:
```yaml
          as_root=""
          if [ "$(id -u)" -ne 0 ]; then as_root="sudo"; fi
          $as_root apt-get update
```
The new `obl-core` Zephyr job (D-04) does not need `apt` if it uses the CI container, so only the header style, the `timeout-minutes` and the pinned checkout carry over. No analog for `container:`, `west init -l`, the matrix of boards or the `tee` pipe (RESEARCH Pattern 5, Pitfalls 3 and 7 apply: set `ZEPHYR_SDK_INSTALL_DIR`, use `set -o pipefail` or `defaults.run.shell: bash` with `-eo pipefail`). Note: the `defaults.run.shell: bash` line at lines 32-34 does not add `pipefail` when written as plain `bash` in a container job; GitHub's `shell: bash` expands to `bash -e {0}` when set explicitly without options, and `bash --noprofile --norc -eo pipefail {0}` only when the shell is left unset. The planner should leave `shell` unset for the build job or write `shell: bash -eo pipefail {0}`.

**No-secrets rule** (lines 13-15): "read-only token, no secret, only the first-party action checkout, pinned by full commit SHA, packages only from the Ubuntu archive, no data of the triggering event in any run text". Keep the same rules; the firmware adds `actions/cache` and `actions/upload-artifact`, both first-party (SHAs in RESEARCH).

---

### `zephyr/module.yml` (config)

**Analog:** `obl-core` `zephyr/module.yml` (full file, 5 lines):
```yaml
# Built once with Zephyr 4.4.2 ... (the "Not yet verified" style note, here replaced by a result note)
#
# The build keys default to cmake: zephyr and kconfig: zephyr/Kconfig.
name: obl-core
```
Firmware file adds `build.depends` and `build.settings` (`board_root: .`, `dts_root: .`) as in RESEARCH Pattern 8. Add `# SPDX-License-Identifier: Apache-2.0` as first line (firmware rule; `obl-core` has none). Open assumption A3: a module without `zephyr/CMakeLists.txt` or `Kconfig` may or may not be accepted; the `obl-core` module relies on the defaults `cmake: zephyr` and `kconfig: zephyr/Kconfig`, so the firmware module must either carry those two files or set `build: cmake:` / `kconfig:` keys; the first build decides.

---

### `app/CMakeLists.txt`, `app/prj.conf`, `app/src/main.c` (application)

**Analog:** `obl-core` `tests/consumers/zephyr/` (CMakeLists.txt, prj.conf, src/main.c)

**CMakeLists.txt** (full):
```cmake
cmake_minimum_required(VERSION 3.20.0)
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(obl_consumer_zephyr)

target_sources(app PRIVATE src/main.c)
```
Firmware: `project(obl_firmware)`; same four lines.

**prj.conf**: `CONFIG_OBL=y`. Layer symbols default `y` (`obl-core` `zephyr/Kconfig` lines 13-40: `OBL_LAYER_WIRE`, `_AIR`, `_SERVICE`, `_NODE`, `_APP`, each `default y` and chained by `depends on`). To build base only, add `CONFIG_OBL_LAYER_WIRE=n` (verified in RESEARCH "First-build check results": hides all layers above).

**main.c** (consumer, full):
```c
#include <obl/obl.h>

int main(void)
{
    return (obl_base_version() != 0u) ? 0 : 1;
}
```
Firmware `main.c` goes further (RESEARCH Open Question 4): include `<zephyr/app_version.h>`, print `APP_VERSION_STRING`, `obl_base_version()` unpacked as `(major << 16) | (minor << 8) | patch` (`obl-core` `include/obl/base.h` lines 21-22), and a local `#define` for specification "0.7.1" (assumption A13). Printing needs `<zephyr/sys/printk.h>` or logging: no analog. Do not include `<obl/obl.h>` unless the umbrella header is wanted; `obl/base.h` is enough for base only.

**Header comment style:** the `obl-core` Zephyr files start with a one-line note about what was built and when ("Built once with Zephyr 4.4.2 for ..."), replaced by a plain SPDX line in the firmware.

---

### `.gitattributes`

**Analog:** `obl-core` rule `L090` (`tools/lint/lint.py` line 91) and its tests (`test_lint.py` lines 765-771): content is exactly the line `* text=auto eol=lf`. Add an equivalent firmware layout rule or fold it into F016 (RESEARCH Pattern 3 note). Needed so `gen_architecture.py --check` is stable on Windows checkouts (RESEARCH Pitfall 8).

---

### `obl-core` changes (D-03, D-04)

**Analog files:** `obl-core` `zephyr/CMakeLists.txt` (21 lines, quoted above under "Zephyr module"), `zephyr/Kconfig`, `.github/workflows/ci.yml`.

Zephyr module build wiring to leave as is (verified to pass on 4.4.2):
```cmake
if(CONFIG_OBL)
  include(${ZEPHYR_CURRENT_MODULE_DIR}/cmake/obl.cmake)
  ...
  zephyr_library()
  zephyr_library_sources(${_obl_srcs})
  zephyr_include_directories(${ZEPHYR_CURRENT_MODULE_DIR}/include)
endif()
```
Optional per RESEARCH: `zephyr_library_named(obl_core)` instead of `zephyr_library()` gives a fixed library name. Per D-03 only `zephyr/`, the "Built once ... no CI job builds this project yet (D-14)" notes (identical line at the top of `zephyr/module.yml`, `zephyr/CMakeLists.txt`, `zephyr/Kconfig` and the three consumer files) and one change-log line may change; those notes should be rewritten when the new CI job exists.

New `obl-core` CI job (D-04): copy the job header style of `cross` (lines 135-142) and add a container build of `tests/consumers/zephyr` for `native_sim/native/64` with `-DEXTRA_ZEPHYR_MODULES=<repo root>`, the invocation recorded in that consumer's CMakeLists comment: `west build -b <board> tests/consumers/zephyr -- -DEXTRA_ZEPHYR_MODULES=<repository root>`.

---

## Shared Patterns

### Check-tool contract (all `tools/**` scripts)
**Source:** `obl-core` `tools/lint/lint.py` lines 1-18 and 1080-1104; `tools/gen/gen_modules.py` lines 1-26, 491-531
**Apply to:** `layout.py`, `gen_architecture.py`, `manifest_check.py`, `setup_check.py`, `measure.py`
- Python standard library only, Python 3.11 or newer, `tomllib` import guarded (D-18).
- `--root DIR` option with default derived from `Path(__file__).resolve().parents[N]`.
- Output `<RULE> <relative path>[:<line>]: <message>`, final summary line, no absolute path ever.
- Exit 0 clean, 1 findings (or `OUTDATED`), 2 cannot run, with one reason line; never pass by checking nothing.
- Run as `python3 -B` and with `PYTHONDONTWRITEBYTECODE=1`.

### Negative test per rule plus coverage guard plus unchanged-repo snapshot
**Source:** `obl-core` `tools/lint/test_lint.py` lines 165-199, 204-263, 795-814
**Apply to:** all tests of the check tools
- Fixture tree built from strings in a temp dir outside the repo; mutate one thing; assert exit code and `<RULE> <path>` line.
- The tool and the tests never change the repository (snapshot compare in `tearDownModule`).

### Generated files committed, regenerated and compared in CI
**Source:** `obl-core` `tools/gen/gen_modules.py` lines 38-41, 512-531; CI step "Generated files are up to date" at `.github/workflows/ci.yml` lines 55-57
**Apply to:** `docs/architecture.md` folder table (and any later generated file)
- Begin and end marker comments; write with `newline="\n"`; `--check` compares bytes and names the CRLF case.

### CI file hygiene
**Source:** `obl-core` `.github/workflows/ci.yml` lines 13-37
**Apply to:** `.github/workflows/ci.yml` of the firmware and the new Zephyr job in `obl-core`
- `permissions: contents: read`, concurrency group per ref, `PYTHONDONTWRITEBYTECODE`, checkout pinned by full SHA with a trailing version comment and `persist-credentials: false`, `timeout-minutes` on every job, no `github.event.*` text in `run:`.

### Zephyr module consumption
**Source:** `obl-core` `zephyr/module.yml`, `zephyr/Kconfig`, `tests/consumers/zephyr/*`
**Apply to:** `app/`, `west.yml`, `zephyr/module.yml`
- `CONFIG_OBL=y` turns the library on; `CONFIG_OBL_LAYER_*` default `y` and chain by `depends on`.
- Kconfig default from devicetree: pass (RESEARCH "First-build check results" 2). Pitfall to carry into any firmware Kconfig: a compatible or chosen name containing a comma must go through a Kconfig variable first (`OBL_COMPAT := obl,...`, then `$(OBL_COMPAT)`), guard property reads with `if $(dt_node_has_prop,...)`, and end an application `Kconfig` with `source "Kconfig.zephyr"`.

### Neutral content
**Apply to:** every file and message
- No local paths, user names, place or race names, other projects' names; repo-relative paths in tool output; the firmware has no SPDX analog in `obl-core`, so write the line new.

## No Analog Found

Planner should use RESEARCH.md patterns:

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| `west.yml` | config | n/a | No west manifest in either repository; RESEARCH Pattern 1 has the sketch (pins: Zephyr peeled commit `4e66dbffab0d56bca34990519c5d1cdcc98dcf36`, `obl-core` full hash per D-02) |
| `boards/lilygo/t_beam_1w/*` | config (board) | n/a | No board folder exists; upstream `boards/lilygo/tdongle_s3` and `boards/espressif/esp32s3_devkitc` are the pattern (RESEARCH Pattern 8); the old placeholder folders are deleted (D-12) |
| `dts/bindings/board/obl,board.yaml`, `dts/bindings/vendor-prefixes.txt` | config | n/a | No bindings exist |
| `app/VERSION`, `app/boards/*.overlay` | config | n/a | Zephyr formats (RESEARCH Pattern 8) |
| `.devcontainer/devcontainer.json` | config | n/a | None; image tag must equal the CI tag (checked by `setup_check.py`) |
| `THIRD_PARTY.md` | doc | n/a | None; rows matched by a backticked name in the first column (RESEARCH Pattern 7) |
| `tools/footprint/measure.py` log parser | transform | batch | Linker-table regex only in RESEARCH Code Examples; region names are unconfirmed until the first build |
| CI `container:` and `west` jobs, matrix of boards, `actions/cache`, `upload-artifact` | config | event-driven | `obl-core` CI has no container or west job (RESEARCH Pattern 5) |
| SPDX header lines | n/a | n/a | `obl-core` sources carry none |
| Devicetree text check for F017 | utility | transform | No devicetree code in either repository |

## Metadata

**Analog search scope:** `obl-core` `tools/`, `zephyr/`, `tests/consumers/zephyr/`, `.github/workflows/`, `include/obl/base.h`; `obl-firmware` root, `README.md`, `.gitignore`
**Files read:** `obl-core` `tools/lint/lint.py` (lines 1-260, 1078-1108, targeted greps), `tools/lint/test_lint.py` (lines 1-270, 790-814, targeted greps), `tools/gen/gen_modules.py` (lines 1-80, 488-535), `.github/workflows/ci.yml`, `zephyr/module.yml`, `zephyr/Kconfig`, `zephyr/CMakeLists.txt`, `tests/consumers/zephyr/{CMakeLists.txt,prj.conf,src/main.c}`
**Not read (named for the planner):** `obl-core` `tools/gen/test_gen.py`, `lint.py` lines 260-1077 (scanner and rule bodies), `cmake/obl.cmake`
**Pattern extraction date:** 2026-12-20
