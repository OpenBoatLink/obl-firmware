# SPDX-License-Identifier: Apache-2.0
"""Tests of tools/lint/manifest_check.py, the manifest drift check.

Layer A reads west.yml as text: fixtures are written to a temporary folder
outside the repository. Layer B compares a fetched workspace with the pins:
its fixtures are small git repositories created in a temporary folder with
`git init`; nothing contacts a network and no identity of the user is used.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _fixtures import REPO, load_tool_module, main_that_hits_a_limit

MANIFEST_PY = REPO / "tools" / "lint" / "manifest_check.py"

H40 = "4e66dbffab0d56bca34990519c5d1cdcc98dcf36"
H40B = "51095200887d310c56d6e58769d275778e7c513e"


def west_text(zephyr_rev=H40, zephyr_comment="   # v4.5.1", core_rev=H40B, core_comment="   # obl-core dev",
              zephyr_import=True, allowlist=("cmsis_6", "hal_nordic"), extra_zephyr="", extra_core="",
              core_url="https://github.com/OpenBoatLink/obl-core", zephyr_url="https://github.com/zephyrproject-rtos/zephyr",
              self_block="  self:\n    path: obl-firmware\n", core_name="obl-core", extra_project=""):
    text = "# SPDX-License-Identifier: Apache-2.0\n# comment\nmanifest:\n  projects:\n"
    text += "    - name: zephyr\n"
    if zephyr_url is not None:
        text += "      url: %s\n" % zephyr_url
    if zephyr_rev is not None:
        text += "      revision: %s%s\n" % (zephyr_rev, zephyr_comment)
    text += extra_zephyr
    if zephyr_import:
        text += "      import:\n        name-allowlist:\n"
        for name in allowlist:
            text += "          - %s\n" % name
    text += "    - name: %s\n" % core_name
    if core_url is not None:
        text += "      url: %s\n" % core_url
    if core_rev is not None:
        text += "      revision: %s%s\n" % (core_rev, core_comment)
    text += "      path: modules/lib/obl-core\n"
    text += extra_core
    text += extra_project
    text += self_block
    return text


def line_of(text, needle, nth=1):
    """1-based number of the nth line that contains needle."""
    seen = 0
    for number, line in enumerate(text.split("\n"), 1):
        if needle in line:
            seen += 1
            if seen == nth:
                return number
    raise AssertionError("%r not found" % needle)


class ManifestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.root = self.tmp / "root"
        self.root.mkdir()

    def put_west(self, text, root=None):
        (root or self.root).joinpath("west.yml").write_bytes(text.encode("utf-8"))

    def run_tool(self, *args, root=None, env=None):
        full = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        if env:
            full.update(env)
        res = subprocess.run([sys.executable, "-B", str(MANIFEST_PY), "--root", str(root or self.root), *args],
                             capture_output=True, text=True, encoding="utf-8", cwd=str(self.tmp), env=full)
        return res.returncode, res.stdout

    def check(self, text, *args, **kw):
        self.put_west(text)
        return self.run_tool(*args, **kw)

    def assertFinding(self, out, rule, line=None, text=None):
        pattern = r"^%s west\.yml%s: " % (rule, (":%d" % line) if line else r"(?::\d+)?")
        hits = [ln for ln in out.splitlines() if re.match(pattern, ln)]
        self.assertTrue(hits, "no %s line in:\n%s" % (rule, out))
        if text:
            self.assertTrue(any(text in h for h in hits), (text, hits))


class LayerARevisionTests(ManifestCase):
    def test_a_good_manifest_passes(self):
        code, out = self.check(west_text())
        self.assertEqual(code, 0, out)
        self.assertEqual(out.splitlines()[-1], "manifest: ok (2 projects)")

    def test_real_west_yml_passes(self):
        res = subprocess.run([sys.executable, "-B", str(MANIFEST_PY)], capture_output=True, text=True,
                             encoding="utf-8", cwd=str(self.tmp), env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertEqual(res.stdout.splitlines()[-1], "manifest: ok (2 projects)")
        self.assertNotIn(str(REPO), res.stdout)

    def test_revision_of_39_digits_is_refused(self):
        text = west_text(zephyr_rev=H40[:-1])
        code, out = self.check(text)
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M002", line_of(text, "revision:"))

    def test_revision_of_41_digits_is_refused(self):
        text = west_text(zephyr_rev=H40 + "a")
        code, out = self.check(text)
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M002", line_of(text, "revision:"))

    def test_revision_with_an_uppercase_digit_is_refused(self):
        text = west_text(zephyr_rev=H40[:10].upper() + H40[10:])
        code, out = self.check(text)
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M002", line_of(text, "revision:"))

    def test_exactly_40_lowercase_digits_pass(self):
        code, out = self.check(west_text(zephyr_rev="0" * 40, core_rev="f" * 40))
        self.assertEqual(code, 0, out)

    def test_branch_name_and_main_are_refused(self):
        for name in ("dev", "main", "master", "release/1.0"):
            with self.subTest(name=name):
                text = west_text(core_rev=name)
                code, out = self.check(text)
                self.assertEqual(code, 1, out)
                self.assertFinding(out, "M002", line_of(text, "revision:", 2))

    def test_tag_name_for_zephyr_is_refused(self):
        text = west_text(zephyr_rev="v4.5.1")
        code, out = self.check(text)
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M002", line_of(text, "revision:"))

    def test_obl_core_tag_of_the_form_vx_y_z_passes_and_v1_2_does_not(self):
        code, out = self.check(west_text(core_rev="v0.7.1"))
        self.assertEqual(code, 0, out)
        text = west_text(core_rev="v1.2")
        code, out = self.check(text)
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M002", line_of(text, "revision:", 2))

    def test_project_without_revision_gives_m001(self):
        text = west_text(core_rev=None)
        code, out = self.check(text)
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M001", line_of(text, "name: obl-core"))


class LayerAStructureTests(ManifestCase):
    def test_zephyr_without_version_comment_gives_m003(self):
        text = west_text(zephyr_comment="")
        code, out = self.check(text)
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M003", line_of(text, "revision:"))

    def test_zephyr_comment_of_another_shape_gives_m003(self):
        for comment in ("   # v4.5", "   # four five one", "   # 4.5.1", "   # v4.5.1-rc1", "   # v4.5.1 extra"):
            with self.subTest(comment=comment):
                text = west_text(zephyr_comment=comment)
                code, out = self.check(text)
                self.assertEqual(code, 1, out)
                self.assertFinding(out, "M003", line_of(text, "revision:"))

    def test_zephyr_without_import_or_with_empty_allowlist_gives_m004(self):
        code, out = self.check(west_text(zephyr_import=False))
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M004")
        code, out = self.check(west_text(allowlist=()))
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M004")

    def test_forbidden_filter_keys_give_m005(self):
        cases = (
            "      path-allowlist:\n        - foo\n",
            "      group-filter: [-babblesim, -optional]\n",
            "      name-blocklist:\n        - foo\n",
            "      path-blocklist:\n        - foo\n",
        )
        for extra in cases:
            with self.subTest(extra=extra):
                text = west_text(extra_zephyr=extra)
                code, out = self.check(text)
                self.assertEqual(code, 1, out)
                key = extra.split(":")[0].strip()
                self.assertFinding(out, "M005", line_of(text, key))
                self.assertNotIn("M000", out)

    def test_url_missing_or_not_https_gives_m006(self):
        text = west_text(core_url=None)
        code, out = self.check(text)
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M006", line_of(text, "name: obl-core"))
        text = west_text(core_url="http://example.invalid/obl-core")
        code, out = self.check(text)
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M006", line_of(text, "url: http://"))
        code, out = self.check(west_text(core_url="git@example.invalid:obl-core"))
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M006")

    def test_duplicate_project_name_gives_m007(self):
        text = west_text(core_name="zephyr")
        code, out = self.check(text)
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M007", line_of(text, "name: zephyr", 2))

    def test_self_without_path_or_missing_gives_m008(self):
        code, out = self.check(west_text(self_block="  self:\n"))
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M008")
        code, out = self.check(west_text(self_block=""))
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M008")

    def test_several_findings_are_sorted_by_line_and_rule(self):
        text = west_text(zephyr_rev="dev", zephyr_comment="", core_url=None, core_rev="main")
        code, out = self.check(text)
        self.assertEqual(code, 1, out)
        found = [ln for ln in out.splitlines() if re.match(r"^M\d{3} ", ln)]
        keys = [(int(re.match(r"^M\d{3} west\.yml:(\d+):", ln).group(1)), ln[:4]) for ln in found]
        self.assertEqual(keys, sorted(keys))
        self.assertGreaterEqual(len(found), 4)
        self.assertEqual(out.splitlines()[-1], "manifest: %d finding(s)" % len(found))

    def test_two_runs_print_identical_bytes_and_no_absolute_path(self):
        text = west_text(zephyr_rev="dev", core_url="http://x.invalid/y")
        first = self.check(text)
        second = self.run_tool()
        self.assertEqual(first, second)
        self.assertNotIn(str(self.tmp), first[1])

    def test_crlf_gives_the_same_result(self):
        for text in (west_text(), west_text(zephyr_rev="dev")):
            lf = self.check(text)
            self.put_west(text.replace("\n", "\r\n"))
            crlf = self.run_tool()
            self.assertEqual(lf, crlf)


class LayerAUnreadableTests(ManifestCase):
    def assertCannotRun(self, text, expect_line=None):
        code, out = self.check(text)
        self.assertEqual(code, 2, out)
        lines = out.splitlines()
        self.assertEqual(len(lines), 1, out)
        self.assertTrue(lines[0].startswith("M000 "), out)
        if expect_line:
            self.assertIn("west.yml:%d:" % expect_line, lines[0])

    def test_empty_file_exits_2(self):
        self.assertCannotRun("")

    def test_comments_only_exits_2(self):
        self.assertCannotRun("# SPDX-License-Identifier: Apache-2.0\n# nothing else\n\n")

    def test_manifest_without_project_exits_2(self):
        self.assertCannotRun("# c\nmanifest:\n  projects:\n  self:\n    path: obl-firmware\n")

    def test_missing_file_exits_2(self):
        code, out = self.run_tool()
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("M000 "), out)

    def test_flow_style_list_exits_2_with_the_line(self):
        text = west_text()
        text = text.replace("        name-allowlist:\n          - cmsis_6\n          - hal_nordic\n",
                            "        name-allowlist: [cmsis_6, hal_nordic]\n")
        self.assertCannotRun(text, line_of(text, "name-allowlist"))

    def test_version_key_exits_2(self):
        text = "version: 0.13\n" + west_text()
        self.assertCannotRun(text, 1)

    def test_tab_indent_exits_2(self):
        text = west_text().replace("      url: https://github.com/OpenBoatLink", "\turl: https://github.com/OpenBoatLink")
        self.assertCannotRun(text, line_of(text, "\turl:"))

    def test_invalid_bytes_exit_2(self):
        self.put_west("")
        (self.root / "west.yml").write_bytes(b"manifest:\n  projects:\n    - name: \xff\xfe\n")
        code, out = self.run_tool()
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("M000 "), out)

    def test_duplicate_key_in_a_project_exits_2(self):
        text = west_text(extra_core="      path: elsewhere\n")
        self.assertCannotRun(text, line_of(text, "path: elsewhere"))

    def test_list_rules_prints_m000_to_m010(self):
        res = subprocess.run([sys.executable, "-B", str(MANIFEST_PY), "--list-rules"], capture_output=True,
                             text=True, encoding="utf-8", env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        self.assertEqual(res.returncode, 0)
        ids = [ln.split(" ", 1)[0] for ln in res.stdout.splitlines()]
        self.assertEqual(ids, ["M%03d" % n for n in range(11)])


GIT_ID = ("-c", "user.name=throwaway", "-c", "user.email=throwaway@example.invalid", "-c", "commit.gpgsign=false",
          "-c", "tag.gpgsign=false")


def git(folder, *args):
    res = subprocess.run(["git", *GIT_ID, "-C", str(folder), *args], capture_output=True, text=True, encoding="utf-8")
    if res.returncode != 0:
        raise AssertionError("git %s failed: %s" % (" ".join(args), res.stderr))
    return res.stdout.strip()


def make_repo(folder):
    folder.mkdir(parents=True, exist_ok=True)
    git(folder, "init", "-q")
    git(folder, "commit", "-q", "--allow-empty", "-m", "first")
    return git(folder, "rev-parse", "HEAD")


@unittest.skipIf(shutil.which("git") is None, "git is required for layer B")
class LimitTests(unittest.TestCase):
    def test_a_limit_of_the_interpreter_ends_in_exit_2_with_one_line(self):
        module = load_tool_module(MANIFEST_PY, "oblfw_manifest_under_test")
        for exc in (RecursionError, MemoryError):
            with self.subTest(exc.__name__):
                code, out, err = main_that_hits_a_limit(module, module, "run", ["--root", "."], exc)
                self.assertEqual(code, 2, (out, err))
                self.assertEqual(len(out.splitlines()), 1, out)
                self.assertTrue(out.startswith("M000 "), out)
                self.assertNotIn("Traceback", out + err)


class LayerBTests(ManifestCase):
    def setUp(self):
        super().setUp()
        self.ws = self.tmp / "ws"
        self.root = self.ws / "obl-firmware"
        self.root.mkdir(parents=True)
        self.zephyr = self.ws / "zephyr"
        self.core = self.ws / "modules" / "lib" / "obl-core"
        self.zephyr_head = make_repo(self.zephyr)
        (self.zephyr / "VERSION").write_text("VERSION_MAJOR = 4\nVERSION_MINOR = 5\nPATCHLEVEL = 1\n"
                                             "VERSION_TWEAK = 0\nEXTRAVERSION =\n", encoding="utf-8")
        self.core_head = make_repo(self.core)
        self.write_pins()

    def write_pins(self, zephyr=None, core=None, **kw):
        self.put_west(west_text(zephyr_rev=zephyr or self.zephyr_head, core_rev=core or self.core_head, **kw))

    def run_b(self, *extra, **kw):
        return self.run_tool("--workspace", str(self.ws), *extra, **kw)

    def test_matching_workspace_passes(self):
        code, out = self.run_b()
        self.assertEqual(code, 0, out)
        self.assertEqual(out.splitlines()[-1], "manifest: ok (2 projects)")
        self.assertNotIn(str(self.tmp), out)

    def test_different_head_gives_m009_at_the_revision_line(self):
        git(self.core, "commit", "-q", "--allow-empty", "-m", "second")
        code, out = self.run_b()
        self.assertEqual(code, 1, out)
        text = (self.root / "west.yml").read_text(encoding="utf-8")
        self.assertFinding(out, "M009", line_of(text, "revision:", 2), "obl-core")
        self.assertNotIn(str(self.tmp), out)

    def test_missing_project_folder_gives_m009(self):
        shutil.rmtree(self.core, onerror=lambda f, p, e: (os.chmod(p, 0o700), f(p)))
        code, out = self.run_b()
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M009", text="obl-core")

    def test_a_folder_that_is_not_a_checkout_gives_m009(self):
        shutil.rmtree(self.core / ".git", onerror=lambda f, p, e: (os.chmod(p, 0o700), f(p)))
        code, out = self.run_b()
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M009", text="obl-core")

    def test_zephyr_version_that_disagrees_gives_m010(self):
        (self.zephyr / "VERSION").write_text("VERSION_MAJOR = 4\nVERSION_MINOR = 4\nPATCHLEVEL = 2\n", encoding="utf-8")
        code, out = self.run_b()
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M010", text="4.4.2")

    def test_missing_version_file_gives_m010(self):
        (self.zephyr / "VERSION").unlink()
        code, out = self.run_b()
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M010")

    def test_version_file_without_a_number_gives_m010(self):
        (self.zephyr / "VERSION").write_text("VERSION_MAJOR = 4\nVERSION_MINOR = 5\n", encoding="utf-8")
        code, out = self.run_b()
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M010")

    def test_tag_pin_is_compared_with_the_commit_of_the_tag(self):
        git(self.core, "tag", "-a", "v0.7.1", "-m", "release")
        self.write_pins(core="v0.7.1")
        code, out = self.run_b()
        self.assertEqual(code, 0, out)
        git(self.core, "commit", "-q", "--allow-empty", "-m", "after the tag")
        code, out = self.run_b()
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M009", text="obl-core")

    def test_layer_a_findings_are_reported_together_with_layer_b(self):
        self.write_pins(zephyr_comment="")
        code, out = self.run_b()
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M003")

    def test_unsafe_project_path_gives_m009_and_is_never_followed(self):
        outside = self.tmp / "outside"
        make_repo(outside)
        self.put_west(west_text(zephyr_rev=self.zephyr_head, core_rev=self.core_head).replace(
            "path: modules/lib/obl-core", "path: ../outside"))
        code, out = self.run_b()
        self.assertEqual(code, 1, out)
        self.assertFinding(out, "M009", text="not a safe")

    def test_missing_workspace_folder_exits_2(self):
        code, out = self.run_tool("--workspace", str(self.tmp / "absent"))
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("M000 "), out)
        self.assertNotIn(str(self.tmp), out)

    def test_git_not_found_exits_2(self):
        empty = self.tmp / "nobin"
        empty.mkdir()
        code, out = self.run_b(env={"PATH": str(empty), "Path": str(empty)})
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("M000 "), out)
        self.assertIn("git", out)

    def test_without_workspace_layer_b_does_not_run(self):
        git(self.core, "commit", "-q", "--allow-empty", "-m", "second")
        code, out = self.run_tool()
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
