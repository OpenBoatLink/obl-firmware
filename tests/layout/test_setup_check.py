# SPDX-License-Identifier: Apache-2.0
"""Tests of tools/lint/setup_check.py, the check that keeps README, CI and dev container equal.

Each test builds a small passing repository (README, ci.yml, devcontainer.json,
budgets.toml) in a temporary folder outside the repository, breaks one thing,
runs the tool with --root and checks the exit code and the rule lines.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _fixtures import REPO, load_tool_module, main_that_hits_a_limit

SETUP_PY = REPO / "tools" / "lint" / "setup_check.py"

SHA_A = "3d3c42e5aac5ba805825da76410c181273ba90b1"
SHA_B = "cf430e030ddbb5b0abf93d22962f4752f3646cd9"
IMAGE = "ghcr.io/example/ci:v1.2.3@sha256:" + "ab" * 32

GOOD_README = """# Example

Text before.

<!-- BEGIN SETUP -->
```sh
west init -m https://example.org/org/repo --mr dev ws
cd ws
west update
west packages pip --install
west sdk install --version 1.0.1
```
<!-- END SETUP -->

Text after.
"""

GOOD_CI = """# SPDX-License-Identifier: Apache-2.0
# A comment line of the fixture.
name: ci

on:
  push:
    branches: [dev, main]
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: true

jobs:
  checks:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@%(a)s # v7.0.1
        with:
          persist-credentials: false
      - run: |
          python3 -B tools/lint/layout.py

  build:
    needs: checks
    runs-on: ubuntu-24.04
    container:
      image: %(image)s
      options: --entrypoint /bin/bash
    env:
      ZEPHYR_SDK_INSTALL_DIR: /opt/toolchains/zephyr-sdk-1.0.1
    strategy:
      matrix:
        include:
          - { board: native_sim/native/64, name: native_sim }
          - { board: wio_tracker_l1/nrf52840, name: wio }
          # - { board: rak4631/nrf52840, name: rak4631 }  # switched off until Phase 2 (D-08)
    steps:
      - uses: actions/checkout@%(a)s # v7.0.1
        with:
          path: ws/obl-firmware
      - name: Fetch
        working-directory: ws
        run: |
          west init -l obl-firmware
          west update
      - name: Build
        env:
          BOARD: ${{ matrix.board }}
        run: |
          west build -b "$BOARD" app
      - uses: actions/upload-artifact@%(b)s # v7.0.2
        with:
          name: log-${{ matrix.name }}
          path: ws/log.txt
""" % {"a": SHA_A, "b": SHA_B, "image": IMAGE}

GOOD_DEV = json.dumps({
    "name": "example",
    "image": IMAGE,
    "containerEnv": {"ZEPHYR_SDK_INSTALL_DIR": "/opt/toolchains/zephyr-sdk-1.0.1"},
    "workspaceFolder": "/workspaces/ws/repo",
}, indent=2) + "\n"

GOOD_BUDGETS = """schema_version = 1

[board."wio_tracker_l1/nrf52840".base]
flash_regions = ["FLASH"]
ram_regions = ["RAM"]
flash_max = 655360
ram_max = 24576
"""


def mut(text, old, new, count=1):
    """Replace old by new and prove that old was there, so no test passes by changing nothing."""
    assert old in text, "fixture does not contain %r" % old
    return text.replace(old, new, count)


class SetupCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name) / "repo"
        self.root.mkdir()
        self.files = {
            "README.md": GOOD_README,
            ".github/workflows/ci.yml": GOOD_CI,
            ".devcontainer/devcontainer.json": GOOD_DEV,
            "tools/footprint/budgets.toml": GOOD_BUDGETS,
        }

    def write(self, root=None):
        base = root or self.root
        for rel, text in self.files.items():
            if text is None:
                continue
            path = base / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))

    def run_tool(self, *args, root=None):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        res = subprocess.run([sys.executable, "-B", str(SETUP_PY), "--root", str(root or self.root), *args],
                             capture_output=True, text=True, encoding="utf-8", env=env)
        return res.returncode, res.stdout

    def go(self):
        self.write()
        return self.run_tool()

    @staticmethod
    def rules(out):
        return {line.split(" ", 1)[0] for line in out.splitlines() if re.match(r"^S\d{3} ", line)}

    def only(self, rule):
        code, out = self.go()
        self.assertEqual(code, 1, out)
        self.assertEqual(self.rules(out), {rule}, out)
        self.assertRegex(out.splitlines()[-1], r"^setup: \d+ finding\(s\)$")
        return out

    def has(self, *rules):
        code, out = self.go()
        self.assertEqual(code, 1, out)
        for rule in rules:
            self.assertIn(rule, self.rules(out), out)
        return out

    def exit2(self, needle=None):
        code, out = self.go()
        self.assertEqual(code, 2, out)
        self.assertEqual(len(out.strip().splitlines()), 1, out)
        self.assertTrue(out.startswith("S000 "), out)
        if needle:
            self.assertIn(needle, out)
        return out

    def ci(self, old, new, count=1):
        self.files[".github/workflows/ci.yml"] = mut(self.files[".github/workflows/ci.yml"], old, new, count)

    def readme(self, old, new, count=1):
        self.files["README.md"] = mut(self.files["README.md"], old, new, count)

    def dev(self, **changes):
        data = json.loads(self.files[".devcontainer/devcontainer.json"])
        for key, value in changes.items():
            if value is None:
                data.pop(key, None)
            else:
                data[key] = value
        self.files[".devcontainer/devcontainer.json"] = json.dumps(data, indent=2) + "\n"


class PassingTests(SetupCase):
    def test_good_fixture_passes(self):
        code, out = self.go()
        self.assertEqual(code, 0, out)
        self.assertEqual(out.splitlines()[-1], "setup: ok")

    def test_real_repository_passes(self):
        code, out = self.run_tool(root=REPO)
        self.assertEqual(code, 0, out)
        self.assertEqual(out.splitlines()[-1], "setup: ok")

    def test_list_rules_prints_thirteen_lines(self):
        code, out = self.run_tool("--list-rules")
        self.assertEqual(code, 0, out)
        ids = [line.split(" ", 1)[0] for line in out.splitlines()]
        self.assertEqual(ids, ["S%03d" % n for n in range(13)])

    def test_default_root_is_two_folders_above_the_script(self):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        with tempfile.TemporaryDirectory() as tmp:
            res = subprocess.run([sys.executable, "-B", str(SETUP_PY)], capture_output=True, text=True,
                                 encoding="utf-8", cwd=tmp, env=env)
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertEqual(res.stdout.splitlines()[-1], "setup: ok")

    def test_crlf_files_give_the_same_result(self):
        for rel in list(self.files):
            self.files[rel] = self.files[rel].replace("\n", "\r\n")
        code, out = self.go()
        self.assertEqual(code, 0, out)


class ReadmeBlockTests(SetupCase):
    def test_s001_markers_missing(self):
        self.readme("<!-- BEGIN SETUP -->\n", "")
        self.readme("<!-- END SETUP -->\n", "")
        out = self.only("S001")
        self.assertIn("BEGIN SETUP", out)
        self.assertIn("END SETUP", out)

    def test_s001_begin_marker_twice(self):
        self.readme("Text after.", "<!-- BEGIN SETUP -->\nText after.")
        self.only("S001")

    def test_s001_end_marker_twice(self):
        self.readme("Text after.", "<!-- END SETUP -->\nText after.")
        self.only("S001")

    def test_s001_markers_in_the_wrong_order(self):
        self.readme("<!-- BEGIN SETUP -->", "<!-- TEMP -->")
        self.readme("<!-- END SETUP -->", "<!-- BEGIN SETUP -->")
        self.readme("<!-- TEMP -->", "<!-- END SETUP -->")
        out = self.only("S001")
        self.assertIn("before", out)

    def test_s001_init_without_mr_dev(self):
        self.readme(" --mr dev", " --mr main")
        out = self.only("S001")
        self.assertIn("west init -m", out)

    def test_s001_init_without_m(self):
        self.readme("west init -m https://example.org/org/repo", "west init https://example.org/org/repo")
        self.only("S001")

    def test_s001_no_west_update(self):
        self.readme("west update\n", "")
        out = self.only("S001")
        self.assertIn("west update", out)

    def test_s001_pip_without_install(self):
        self.readme("west packages pip --install", "west packages pip")
        out = self.only("S001")
        self.assertIn("pip --install", out)

    def test_s001_sdk_install_without_version(self):
        self.readme("west sdk install --version 1.0.1", "west sdk install")
        out = self.only("S001")
        self.assertIn("--version", out)

    def test_s001_no_sdk_install(self):
        self.readme("west sdk install --version 1.0.1\n", "")
        self.only("S001")

    def test_s001_block_without_a_fence(self):
        self.readme("```sh\n", "")
        self.readme("```\n", "")
        out = self.only("S001")
        self.assertIn("no fenced command", out)

    def test_s001_commands_outside_the_markers_do_not_count(self):
        block = GOOD_README.split("<!-- BEGIN SETUP -->")[1].split("<!-- END SETUP -->")[0]
        self.files["README.md"] = "# T\n\n" + block + "\n<!-- BEGIN SETUP -->\n<!-- END SETUP -->\n"
        self.only("S001")


class WorkflowCommandTests(SetupCase):
    def test_s002_no_west_init_l(self):
        self.ci("west init -l obl-firmware", "west init -m obl-firmware")
        out = self.only("S002")
        self.assertIn("west init -l", out)

    def test_s002_no_west_update(self):
        self.ci("          west update\n", "")
        out = self.only("S002")
        self.assertIn("west update", out)

    def test_s002_no_west_build(self):
        self.ci('west build -b "$BOARD" app', 'echo "$BOARD"')
        out = self.only("S002")
        self.assertIn("west build", out)

    def test_s002_a_comment_does_not_count(self):
        self.ci("          west update\n", "          # west update\n")
        self.only("S002")


class ImageAndSdkTests(SetupCase):
    def test_s003_images_differ(self):
        self.ci("v1.2.3@sha256", "v1.2.4@sha256")
        out = self.only("S003")
        self.assertIn("differs", out)

    def test_s003_dev_container_has_another_image(self):
        self.dev(image="ghcr.io/example/ci:v9")
        self.only("S003")

    def test_s003_workflow_has_no_image(self):
        self.ci("      image: %s\n" % IMAGE, "")
        self.only("S003")

    def test_s003_dev_container_has_no_image(self):
        self.dev(image=None)
        self.has("S003", "S009")

    def test_s004_workflow_folder_version_differs(self):
        self.ci("zephyr-sdk-1.0.1", "zephyr-sdk-1.0.0")
        out = self.only("S004")
        self.assertIn("differ", out)

    def test_s004_readme_version_differs(self):
        self.readme("--version 1.0.1", "--version 1.0.2")
        self.only("S004")

    def test_s004_dev_container_version_differs(self):
        self.dev(containerEnv={"ZEPHYR_SDK_INSTALL_DIR": "/opt/toolchains/zephyr-sdk-0.9.0"})
        self.only("S004")

    def test_s004_workflow_sets_no_sdk_folder(self):
        self.ci("      ZEPHYR_SDK_INSTALL_DIR: /opt/toolchains/zephyr-sdk-1.0.1\n", "      OTHER: x\n")
        self.only("S004")

    def test_s004_folder_without_a_version(self):
        self.ci("/opt/toolchains/zephyr-sdk-1.0.1", "/opt/toolchains/sdk")
        self.only("S004")


class MatrixTests(SetupCase):
    def test_s005_board_without_budget_key(self):
        self.ci("          # - { board: rak4631", "          - { board: foo_board/chip, name: foo }\n          # - { board: rak4631")
        out = self.only("S005")
        self.assertIn("foo_board/chip", out)

    def test_s005_budget_key_not_in_matrix(self):
        self.files["tools/footprint/budgets.toml"] += '\n[board."t_beam_1w/esp32s3/procpu".base]\nflash_regions = ["A"]\nram_regions = ["B"]\n'
        out = self.only("S005")
        self.assertIn("t_beam_1w/esp32s3/procpu", out)

    def test_s005_spelling_differs(self):
        self.ci("wio_tracker_l1/nrf52840,", "wio_tracker_l1,")
        code, out = self.go()
        self.assertEqual(code, 1, out)
        self.assertEqual(self.rules(out), {"S005"}, out)
        self.assertGreaterEqual(len([l for l in out.splitlines() if l.startswith("S005")]), 2, out)

    def test_s005_qualifier_part_missing(self):
        self.ci("native_sim/native/64", "native_sim/native")
        self.only("S005")

    def test_s005_empty_matrix(self):
        self.ci("          - { board: native_sim/native/64, name: native_sim }\n", "")
        self.ci("          - { board: wio_tracker_l1/nrf52840, name: wio }\n", "")
        out = self.only("S005")
        self.assertIn("no board", out)

    def test_s005_native_sim_missing(self):
        self.ci("          - { board: native_sim/native/64, name: native_sim }\n", "")
        self.only("S005")

    def test_s006_commented_line_missing(self):
        self.ci("          # - { board: rak4631/nrf52840, name: rak4631 }  # switched off until Phase 2 (D-08)\n", "")
        out = self.only("S006")
        self.assertIn("missing", out)

    def test_s006_line_is_active(self):
        self.ci("# - { board: rak4631", "- { board: rak4631")
        out = self.has("S006", "S005")
        self.assertIn("active", out)


class TriggerTests(SetupCase):
    def test_s007_pull_request_trigger(self):
        self.ci("  workflow_dispatch:\n", "  workflow_dispatch:\n  pull_request:\n")
        out = self.only("S007")
        self.assertIn("pull_request", out)

    def test_s007_other_branch_list(self):
        self.ci("[dev, main]", "[dev, main, feature]")
        self.only("S007")

    def test_s007_push_without_branches(self):
        self.ci("    branches: [dev, main]\n", "    tags: [v1]\n")
        self.only("S007")

    def test_s007_block_list_of_branches_passes(self):
        self.ci("    branches: [dev, main]\n", "    branches:\n      - dev\n      - main\n")
        code, out = self.go()
        self.assertEqual(code, 0, out)

    def test_s007_manual_start_missing(self):
        self.ci("  workflow_dispatch:\n", "")
        self.only("S007")

    def test_s007_inline_trigger_list(self):
        self.ci("on:\n  push:\n    branches: [dev, main]\n  workflow_dispatch:\n", "on: [push, workflow_dispatch]\n")
        self.only("S007")

    def test_s007_no_on_block(self):
        self.ci("on:\n  push:\n    branches: [dev, main]\n  workflow_dispatch:\n", "")
        self.only("S007")


class RunTextTests(SetupCase):
    def test_s008_event_namespace_in_a_run_line(self):
        self.ci('west build -b "$BOARD" app', 'echo "${{ github.event.head_commit.message }}"')
        self.has("S008")

    def test_s008_event_namespace_in_a_comment(self):
        self.ci("name: ci\n", "name: ci\n# data of github.event is never used here\n")
        out = self.only("S008")
        self.assertIn("event data", out)

    def test_s008_expression_in_a_block_run(self):
        self.ci('west build -b "$BOARD" app', 'west build -b "${{ matrix.board }}" app')
        out = self.only("S008")
        self.assertIn("expression", out)

    def test_s008_expression_in_an_inline_run(self):
        self.ci("      - run: |\n          python3 -B tools/lint/layout.py\n",
                "      - run: echo ${{ matrix.name }}\n")
        self.only("S008")

    def test_s008_expression_in_env_and_with_is_allowed(self):
        code, out = self.go()
        self.assertEqual(code, 0, out)
        self.assertIn("${{ matrix.board }}", self.files[".github/workflows/ci.yml"])

    def test_s008_block_ends_at_the_next_key(self):
        self.ci("          west update\n      - name: Build\n        env:\n          BOARD: ${{ matrix.board }}\n",
                "          west update\n      - name: Build\n        env:\n          BOARD: ${{ matrix.board }}\n          OTHER: ${{ matrix.name }}\n")
        code, out = self.go()
        self.assertEqual(code, 0, out)


class DevContainerTests(SetupCase):
    def test_s009_invalid_json(self):
        self.files[".devcontainer/devcontainer.json"] = '{ "image": "x", }\n'
        self.has("S009")

    def test_s009_not_an_object(self):
        self.files[".devcontainer/devcontainer.json"] = "[1, 2]\n"
        self.has("S009")

    def test_s009_no_image(self):
        self.dev(image=None)
        self.has("S009")

    def test_s009_no_sdk_entry(self):
        self.dev(containerEnv={"OTHER": "x"})
        self.only("S009")

    def test_s009_no_container_env(self):
        self.dev(containerEnv=None)
        self.only("S009")


class ActionPinTests(SetupCase):
    def test_s010_tag_instead_of_commit(self):
        self.ci("actions/checkout@" + SHA_A + " # v7.0.1", "actions/checkout@v7", 1)
        out = self.only("S010")
        self.assertIn("40-digit", out)

    def test_s010_short_hash(self):
        self.ci("actions/upload-artifact@" + SHA_B, "actions/upload-artifact@" + SHA_B[:7])
        self.only("S010")

    def test_s010_hash_of_41_digits(self):
        self.ci("actions/upload-artifact@" + SHA_B, "actions/upload-artifact@" + SHA_B + "0")
        self.only("S010")

    def test_s010_upper_case_hash(self):
        self.ci("actions/upload-artifact@" + SHA_B, "actions/upload-artifact@" + SHA_B.upper())
        self.only("S010")

    def test_s010_third_party_action(self):
        self.ci("actions/upload-artifact@" + SHA_B, "someone/upload-artifact@" + SHA_B)
        out = self.only("S010")
        self.assertIn("first-party", out)

    def test_s010_no_reference(self):
        self.ci("actions/upload-artifact@" + SHA_B, "actions/upload-artifact")
        self.only("S010")


class PermissionTests(SetupCase):
    def test_s011_write_permission(self):
        self.ci("  contents: read\n", "  contents: write\n")
        self.only("S011")

    def test_s011_extra_permission(self):
        self.ci("  contents: read\n", "  contents: read\n  packages: read\n")
        self.only("S011")

    def test_s011_no_permissions_block(self):
        self.ci("permissions:\n  contents: read\n\n", "")
        out = self.only("S011")
        self.assertIn("no top-level", out)

    def test_s011_job_level_write(self):
        self.ci("    needs: checks\n", "    needs: checks\n    permissions:\n      contents: write\n")
        self.only("S011")

    def test_s011_inline_value(self):
        self.ci("permissions:\n  contents: read\n", "permissions: write-all\n")
        self.only("S011")


class OrderTests(SetupCase):
    def test_s012_build_without_needs(self):
        self.ci("    needs: checks\n", "")
        out = self.only("S012")
        self.assertIn("needs: checks", out)

    def test_s012_needs_another_job(self):
        self.ci("    needs: checks\n", "    needs: other\n")
        self.only("S012")

    def test_s012_list_form_passes(self):
        self.ci("    needs: checks\n", "    needs: [checks]\n")
        code, out = self.go()
        self.assertEqual(code, 0, out)

    def test_s012_block_list_form_passes(self):
        self.ci("    needs: checks\n", "    needs:\n      - checks\n")
        code, out = self.go()
        self.assertEqual(code, 0, out)

    def test_s012_no_build_job(self):
        self.ci("  build:\n", "  other:\n")
        out = self.has("S012")
        self.assertIn("build", out)

    def test_s012_no_checks_job(self):
        self.ci("  checks:\n", "  verify:\n")
        self.only("S012")


class CannotRunTests(SetupCase):
    def test_readme_missing(self):
        self.files["README.md"] = None
        self.exit2("README.md")

    def test_ci_missing(self):
        self.files[".github/workflows/ci.yml"] = None
        self.exit2("ci.yml")

    def test_dev_container_missing(self):
        self.files[".devcontainer/devcontainer.json"] = None
        self.exit2("devcontainer.json")

    def test_budgets_missing(self):
        self.files["tools/footprint/budgets.toml"] = None
        self.exit2("budgets.toml")

    def test_ci_empty(self):
        self.files[".github/workflows/ci.yml"] = ""
        self.exit2("empty")

    def test_ci_only_blanks(self):
        self.files[".github/workflows/ci.yml"] = "\n  \n"
        self.exit2("empty")

    def test_budgets_not_toml(self):
        self.files["tools/footprint/budgets.toml"] = "[board\n"
        self.exit2("TOML")

    def test_budgets_without_board_entries(self):
        self.files["tools/footprint/budgets.toml"] = "schema_version = 1\n"
        self.exit2("board")

    def test_ci_with_no_matrix_board_is_a_finding_not_a_pass(self):
        self.files[".github/workflows/ci.yml"] = "name: ci\n"
        code, out = self.go()
        self.assertEqual(code, 1, out)
        self.assertIn("S005", self.rules(out))

    def test_readme_without_a_block_is_a_finding_not_a_pass(self):
        self.files["README.md"] = "# Example\n"
        self.only("S001")

    def test_ci_not_utf8(self):
        self.write()
        (self.root / ".github/workflows/ci.yml").write_bytes(b"\xff\xfe name: ci\n")
        code, out = self.run_tool()
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("S000 "), out)


class LimitTests(unittest.TestCase):
    def test_a_limit_of_the_interpreter_ends_in_exit_2_with_one_line(self):
        module = load_tool_module(SETUP_PY, "oblfw_setup_under_test")
        for exc in (RecursionError, MemoryError):
            with self.subTest(exc.__name__):
                code, out, err = main_that_hits_a_limit(module, module, "run", ["--root", "."], exc)
                self.assertEqual(code, 2, (out, err))
                self.assertEqual(len(out.splitlines()), 1, out)
                self.assertTrue(out.startswith("S000 "), out)
                self.assertNotIn("Traceback", out + err)


class RealDevContainerTests(unittest.TestCase):
    """The real dev container trusts only the repository folder it works in, not every folder."""

    def setUp(self):
        self.data = json.loads((REPO / ".devcontainer" / "devcontainer.json").read_text(encoding="utf-8"))

    def test_git_ownership_check_is_not_switched_off_for_every_folder(self):
        command = self.data["postCreateCommand"]
        self.assertNotIn("'*'", command)
        self.assertNotIn('"*"', command)
        self.assertNotRegex(command, r"safe\.directory\s+\*")

    def test_the_trusted_folder_is_the_workspace_folder_of_the_container(self):
        command = self.data["postCreateCommand"]
        self.assertIn("safe.directory", command)
        self.assertIn(self.data["workspaceFolder"], command)

    def test_the_readme_names_the_folder_layout_that_the_container_needs(self):
        text = (REPO / "README.md").read_text(encoding="utf-8")
        self.assertIn("ws/obl-firmware", text)
        self.assertTrue(self.data["workspaceFolder"].endswith("/ws/obl-firmware"))
        self.assertIn("must lie in `ws/obl-firmware`", text)


class OutputTests(SetupCase):
    def test_output_is_sorted_and_stable(self):
        self.ci("  contents: read\n", "  contents: write\n")
        self.ci("    needs: checks\n", "")
        self.ci("actions/upload-artifact@" + SHA_B, "actions/upload-artifact@v7")
        self.write()
        code1, out1 = self.run_tool()
        code2, out2 = self.run_tool()
        self.assertEqual((code1, out1), (code2, out2))
        self.assertEqual(code1, 1, out1)
        keys = []
        for line in out1.splitlines()[:-1]:
            match = re.match(r"^(S\d{3}) (\S+?)(?::(\d+))?: ", line)
            self.assertIsNotNone(match, line)
            keys.append((match.group(2), int(match.group(3) or 0), match.group(1)))
        self.assertEqual(keys, sorted(keys), out1)
        self.assertGreaterEqual(len(keys), 3)

    def test_output_holds_no_absolute_path(self):
        self.ci("  contents: read\n", "  contents: write\n")
        self.write()
        for args in ((), ("--list-rules",)):
            code, out = self.run_tool(*args)
            self.assertNotIn(str(self.root), out)
            self.assertNotIn(str(REPO), out)
            self.assertNotRegex(out, r"[A-Za-z]:\\")

    def test_exit_two_output_holds_no_absolute_path(self):
        self.files["README.md"] = None
        code, out = self.go()
        self.assertEqual(code, 2, out)
        self.assertNotIn(str(self.root), out)

    def test_findings_name_the_line(self):
        self.ci("  contents: read\n", "  contents: write\n")
        code, out = self.go()
        line_no = self.files[".github/workflows/ci.yml"].split("\n").index("permissions:") + 1
        self.assertIn("S011 .github/workflows/ci.yml:%d:" % line_no, out)


if __name__ == "__main__":
    unittest.main()
