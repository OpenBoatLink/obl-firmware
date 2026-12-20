# SPDX-License-Identifier: Apache-2.0
"""Guard: every rule that layout.py lists has exactly one proving test file.

tests/layout/rules holds one file test_<ID>_<topic>.py per rule, and each file
defines at least one test method whose name starts with test_<ID>_. The cannot-run
rule F000 is exempt; it is proven in test_real_tree.py.
"""

import ast
import re
import tempfile
import unittest
from pathlib import Path

from _fixtures import REPO, SPDX, run_layout

RULES_DIR = REPO / "tests" / "layout" / "rules"
FILE_RE = re.compile(r"^test_(F[0-9]{3})_[A-Za-z0-9_]+\.py$")


def listed_rule_ids():
    code, out = run_layout(REPO, "--list-rules")
    assert code == 0, out
    return [line.split(" ", 1)[0] for line in out.splitlines() if line.strip()]


def method_names(path):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return [node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]


def coverage_problems(rule_ids, rules_dir):
    """Return a list of messages; empty when rules and test files match one to one."""
    problems = []
    wanted = [r for r in rule_ids if r != "F000"]
    files = {}
    for path in sorted(Path(rules_dir).glob("*.py")):
        if path.name == "__init__.py":
            continue
        match = FILE_RE.match(path.name)
        if not match:
            problems.append("%s is not named test_<RULE>_<topic>.py" % path.name)
            continue
        files.setdefault(match.group(1), []).append(path)
    for rule in wanted:
        found = files.get(rule, [])
        if not found:
            problems.append("rule %s has no test file" % rule)
        elif len(found) > 1:
            problems.append("rule %s has %d test files, expected one" % (rule, len(found)))
        elif not any(n.startswith("test_%s_" % rule) for n in method_names(found[0])):
            problems.append("rule %s: %s defines no method test_%s_*" % (rule, found[0].name, rule))
    for rule in sorted(set(files) - set(wanted)):
        problems.append("test file for unknown rule %s" % rule)
    return problems


class CoverageTests(unittest.TestCase):
    def test_rules_and_test_files_match_one_to_one(self):
        ids = listed_rule_ids()
        self.assertIn("F000", ids)
        self.assertEqual(len(ids), len(set(ids)), "a rule id is listed twice")
        self.assertEqual(coverage_problems(ids, RULES_DIR), [])

    def test_every_rule_file_carries_the_licence_tag(self):
        for path in RULES_DIR.glob("*.py"):
            self.assertIn(SPDX, path.read_text(encoding="utf-8").splitlines()[0], path.name)

    def test_guard_names_a_missing_rule(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(coverage_problems(["F000", "F777"], tmp), ["rule F777 has no test file"])

    def test_guard_names_an_unknown_rule_and_a_stray_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "test_F888_other.py").write_text("def test_F888_x(self):\n    pass\n")
            (Path(tmp) / "helper.py").write_text("")
            problems = coverage_problems(["F000"], tmp)
        self.assertEqual(len(problems), 2, problems)
        self.assertTrue(any("unknown rule F888" in p for p in problems), problems)
        self.assertTrue(any("helper.py" in p for p in problems), problems)

    def test_guard_names_a_file_without_a_test_method(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "test_F777_topic.py").write_text("def helper():\n    pass\n")
            problems = coverage_problems(["F000", "F777"], tmp)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("defines no method test_F777_", problems[0])

    def test_guard_names_two_files_for_one_rule(self):
        with tempfile.TemporaryDirectory() as tmp:
            for topic in ("a", "b"):
                (Path(tmp) / ("test_F777_%s.py" % topic)).write_text("def test_F777_x(self):\n    pass\n")
            problems = coverage_problems(["F000", "F777"], tmp)
        self.assertEqual(problems, ["rule F777 has 2 test files, expected one"])


if __name__ == "__main__":
    unittest.main()
