# SPDX-License-Identifier: Apache-2.0
"""Tests of tools/footprint/measure.py, the size check.

Fixture logs and budget files are written to a temporary folder outside the
repository; the tool runs as a subprocess with `python -B` so that no bytecode
is written. One test reads the real budgets.toml.
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import tomllib
except ImportError:  # pragma: no cover - the tests need Python 3.11 or newer
    tomllib = None

HERE = Path(__file__).resolve().parent
MEASURE_PY = HERE / "measure.py"
REAL_BUDGETS = HERE / "budgets.toml"

HEADER = "Memory region         Used Size  Region Size  %age Used"
BOARD = "testboard/chip"


def table(rows, header=HEADER):
    """A linker table as text. rows: (name, used, size) with the units written out, e.g. ("FLASH", "22924 B", "788 KB")."""
    lines = [header]
    for name, used, size in rows:
        lines.append("%16s %12s %12s %9s" % (name + ":", used, size, "2.84%"))
    return "\n".join(lines) + "\n"


def raw_table(row_lines, header=HEADER):
    """A linker table whose rows are written out as they are, to test rows that table() cannot make."""
    return header + "\n" + "\n".join(row_lines) + "\n"


def log_text(*tables, noise=True):
    parts = []
    for t in tables:
        if noise:
            parts.append("[199/199] Linking C executable zephyr/zephyr.elf\n")
        parts.append(t)
        if noise:
            parts.append("Generating files from build/zephyr/zephyr.elf for board: testboard\n")
    return "".join(parts)


NRF_ROWS = [("FLASH", "22924 B", "788 KB"), ("RAM", "6080 B", "256 KB")]


def budget_text(flash_regions=("FLASH",), ram_regions=("RAM",), flash_max=1000000, ram_max=100000,
                flash_reason="Reason of the flash limit.", ram_reason="Reason of the RAM limit.",
                provisional=None, extra="", board=BOARD, role_set="base", schema="schema_version = 1\n"):
    def lst(items):
        return "[" + ", ".join('"%s"' % i for i in items) + "]"

    text = schema
    text += '[board."%s".%s]\n' % (board, role_set)
    text += "flash_regions = %s\n" % lst(flash_regions)
    text += "ram_regions = %s\n" % lst(ram_regions)
    text += "flash_max = %s\n" % (flash_max,)
    text += "ram_max = %s\n" % (ram_max,)
    if flash_reason is not None:
        text += 'flash_max_reason = "%s"\n' % flash_reason
    if ram_reason is not None:
        text += 'ram_max_reason = "%s"\n' % ram_reason
    if provisional is not None:
        text += "provisional = %s\n" % lst(provisional)
    return text + extra


class MeasureCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def write(self, name, text, binary=False):
        path = self.tmp / name
        if binary:
            path.write_bytes(text)
        else:
            path.write_bytes(text.encode("utf-8"))
        return path

    def run_tool(self, log=None, budgets=None, board=BOARD, role_set=None, extra=(), log_name="build.log",
                 budgets_name="budgets.toml"):
        """Run measure.py. log and budgets are texts or bytes (None: not given). Returns (code, stdout, stderr)."""
        args = [sys.executable, "-B", str(MEASURE_PY)]
        if log is not None:
            args += ["--log", str(self.write(log_name, log, isinstance(log, bytes)))]
        if budgets is not None:
            args += ["--budgets", str(self.write(budgets_name, budgets))]
        if board is not None:
            args += ["--board", board]
        if role_set is not None:
            args += ["--set", role_set]
        args += list(extra)
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        res = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", cwd=str(self.tmp), env=env)
        return res.returncode, res.stdout, res.stderr

    def check(self, log, budgets=None, **kw):
        return self.run_tool(log=log, budgets=budgets if budgets is not None else budget_text(), **kw)


class PassAndFailTests(MeasureCase):
    def test_pass_prints_report_line_and_ok(self):
        code, out, _ = self.check(log_text(table(NRF_ROWS)))
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        self.assertEqual(len(lines), 2, out)
        self.assertEqual(lines[0], "testboard/chip/base: flash 22924 B of 1000000 B (2.3%), ram 6080 B of 100000 B (6.1%)")
        self.assertEqual(lines[1], "footprint: ok (testboard/chip/base)")

    def test_equal_to_limit_passes_and_one_byte_more_fails_in_bytes(self):
        log_eq = log_text(table([("FLASH", "1000 B", "788 KB"), ("RAM", "50 B", "256 KB")]))
        log_over = log_text(table([("FLASH", "1001 B", "788 KB"), ("RAM", "50 B", "256 KB")]))
        bud = budget_text(flash_max=1000, ram_max=50)
        self.assertEqual(self.check(log_eq, bud)[0], 0)
        code, out, _ = self.check(log_over, bud)
        self.assertEqual(code, 1, out)
        self.assertIn("B001 testboard/chip/base: flash 1001 B exceeds the limit 1000 B by 1 B", out)

    def test_ram_equal_passes_and_one_byte_more_fails_with_b002(self):
        bud = budget_text(flash_max=100000, ram_max=50)
        code, out, _ = self.check(log_text(table([("FLASH", "10 B", "788 KB"), ("RAM", "51 B", "256 KB")])), bud)
        self.assertEqual(code, 1, out)
        self.assertIn("B002 testboard/chip/base: ram 51 B exceeds the limit 50 B by 1 B", out)
        self.assertNotIn("B001", out)

    def test_unit_conversion_at_the_limit(self):
        # 1 KB is 1024 B, so 640 KB is 655360 B: the Wio limit passes and one more KB fails.
        bud = budget_text(flash_max=655360, ram_max=100000)
        ok = log_text(table([("FLASH", "640 KB", "788 KB"), ("RAM", "6080 B", "256 KB")]))
        over = log_text(table([("FLASH", "641 KB", "788 KB"), ("RAM", "6080 B", "256 KB")]))
        self.assertEqual(self.check(ok, bud)[0], 0)
        code, out, _ = self.check(over, bud)
        self.assertEqual(code, 1, out)
        self.assertIn("flash 656384 B exceeds the limit 655360 B by 1024 B", out)

    def test_tiny_limit_fails_with_rule_used_and_limit(self):
        code, out, _ = self.check(log_text(table(NRF_ROWS)), budget_text(flash_max=1000, ram_max=100000))
        self.assertEqual(code, 1, out)
        self.assertIn("B001", out)
        self.assertIn("22924 B", out)
        self.assertIn("1000 B", out)
        self.assertEqual(out.splitlines()[-1], "footprint: 1 finding(s)")

    def test_both_over_prints_b001_before_b002(self):
        code, out, _ = self.check(log_text(table(NRF_ROWS)), budget_text(flash_max=10, ram_max=10))
        self.assertEqual(code, 1, out)
        lines = out.splitlines()
        rules = [ln.split(" ", 1)[0] for ln in lines if ln.startswith("B0")]
        self.assertEqual(rules, ["B001", "B002"])
        self.assertEqual(lines[-1], "footprint: 2 finding(s)")

    def test_several_regions_are_summed(self):
        rows = [("A", "100 B", "1 KB"), ("B", "1 KB", "1 KB"), ("C", "1 MB", "2 MB"), ("RAM", "5 B", "1 KB")]
        bud = budget_text(flash_regions=("A", "B", "C"), flash_max=100 + 1024 + 1048576)
        self.assertEqual(self.check(log_text(table(rows)), bud)[0], 0)
        bud = budget_text(flash_regions=("A", "B", "C"), flash_max=100 + 1024 + 1048576 - 1)
        code, out, _ = self.check(log_text(table(rows)), bud)
        self.assertEqual(code, 1, out)
        self.assertIn("flash 1049700 B exceeds", out)

    def test_units_b_kb_mb_gb_all_parse(self):
        rows = [("U1", "3 B", "1 KB"), ("U2", "2 KB", "1 MB"), ("U3", "1 MB", "1 GB"), ("U4", "0 GB", "1 GB"),
                ("U5", "1 GB", "4 GB"), ("RAM", "1 B", "1 KB")]
        total = 3 + 2048 + 1048576 + 0 + 1073741824
        bud = budget_text(flash_regions=("U1", "U2", "U3", "U4", "U5"), flash_max=total)
        code, out, _ = self.check(log_text(table(rows)), bud)
        self.assertEqual(code, 0, out)
        self.assertIn("flash %d B of %d B" % (total, total), out)

    def test_provisional_limits_are_marked(self):
        bud = budget_text(provisional=["ram_max"])
        code, out, _ = self.check(log_text(table(NRF_ROWS)), bud)
        self.assertEqual(code, 0, out)
        first = out.splitlines()[0]
        self.assertIn("ram 6080 B of 100000 B (6.1%) (provisional)", first)
        self.assertNotIn("(2.3%) (provisional)", first)

    def test_role_set_option_selects_the_entry(self):
        bud = budget_text(role_set="full", flash_max=5, ram_max=5)
        code, out, _ = self.check(log_text(table(NRF_ROWS)), bud, role_set="full")
        self.assertEqual(code, 1, out)
        self.assertIn("testboard/chip/full", out)


class LogParsingTests(MeasureCase):
    def test_last_table_counts(self):
        first = table([("FLASH", "90000 B", "788 KB"), ("RAM", "6080 B", "256 KB")])
        last = table(NRF_ROWS)
        bud = budget_text(flash_max=50000)
        code, out, _ = self.check(log_text(first, last), bud)
        self.assertEqual(code, 0, out)
        self.assertIn("flash 22924 B", out)
        # The other order: the last table is the big one.
        code, out, _ = self.check(log_text(last, first), bud)
        self.assertEqual(code, 1, out)

    def test_a_row_with_a_non_numeric_percentage_does_not_end_the_table(self):
        # a region of length zero prints a percentage that is not a number
        text = log_text(raw_table(["    ZERO:          0 B          0 B     -nan%",
                                   "   FLASH:      22924 B       788 KB      2.84%",
                                   "     RAM:       6080 B       256 KB      2.32%"]))
        code, out, _ = self.check(text)
        self.assertEqual(code, 0, out)
        self.assertIn("flash 22924 B", out)

    def test_an_unreadable_row_of_a_region_that_is_not_needed_is_skipped(self):
        text = log_text(raw_table(["     ODD:        ?? B       ?? KB      1.00%",
                                   "   FLASH:      22924 B       788 KB      2.84%",
                                   "     RAM:       6080 B       256 KB      2.32%"]))
        code, out, _ = self.check(text)
        self.assertEqual(code, 0, out)

    def test_an_unreadable_row_of_a_needed_region_exits_2_and_names_that_region(self):
        text = log_text(raw_table(["   FLASH:      22924 B       788 KB      2.84%",
                                   "     RAM:        ?? B       256 KB      2.32%"]))
        code, out, _ = self.check(text)
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("B000 "), out)
        self.assertIn("row of region RAM named in the ram budget", out)
        self.assertIn("cannot be read", out)

    def test_a_text_line_after_the_table_is_not_a_row(self):
        text = log_text(table(NRF_ROWS)).replace("Generating files", "Note: 100% done\nGenerating files")
        self.assertEqual(self.check(text)[0], 0)

    def test_header_without_rows_exits_2(self):
        code, out, _ = self.check(log_text(table([])))
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("B000 "), out)

    def test_last_table_without_rows_exits_2_even_if_an_earlier_one_has_rows(self):
        code, out, _ = self.check(log_text(table(NRF_ROWS), table([])))
        self.assertEqual(code, 2, out)

    def test_log_without_header_exits_2(self):
        code, out, _ = self.check("[1/2] Building C object foo.c.obj\nlinking done\n")
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("B000 "), out)

    def test_log_of_zero_bytes_exits_2(self):
        code, out, _ = self.check("")
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("B000 "), out)

    def test_crlf_endings_give_the_same_result(self):
        text = log_text(table(NRF_ROWS))
        code_lf, out_lf, _ = self.check(text)
        code_crlf, out_crlf, _ = self.check(text.replace("\n", "\r\n"))
        self.assertEqual((code_lf, out_lf), (code_crlf, out_crlf))
        self.assertEqual(code_lf, 0)

    def test_invalid_utf8_outside_the_table_is_tolerated(self):
        data = b"\xff\xfe broken bytes \x80\n" + log_text(table(NRF_ROWS)).encode("utf-8") + b"\xc3\x28 tail\n"
        code, out, _ = self.check(data)
        self.assertEqual(code, 0, out)

    def test_missing_region_exits_2_and_lists_the_regions_found(self):
        code, out, _ = self.check(log_text(table(NRF_ROWS)), budget_text(flash_regions=("FLASH", "NOPE")))
        self.assertEqual(code, 2, out)
        self.assertIn("B000", out)
        self.assertIn("NOPE", out)
        self.assertIn("FLASH, RAM", out)

    def test_region_named_twice_in_the_table_exits_2(self):
        rows = NRF_ROWS + [("FLASH", "5 B", "1 KB")]
        code, out, _ = self.check(log_text(table(rows)))
        self.assertEqual(code, 2, out)


class SysbuildLogTests(MeasureCase):
    """A sysbuild log holds one table per image; the check never takes one of them by chance (IN-02)."""

    APP_ROWS = [("FLASH", "22924 B", "788 KB"), ("RAM", "6080 B", "256 KB")]
    BOOT_ROWS = [("FLASH", "9000 B", "48 KB"), ("RAM", "2000 B", "256 KB")]

    @staticmethod
    def step(image):
        return "[7/12] Performing build step for '%s'\n" % image

    def sysbuild_log(self, order=("mcuboot", "app")):
        parts = []
        for image in order:
            rows = self.APP_ROWS if image == "app" else self.BOOT_ROWS
            parts.append(self.step(image) + log_text(table(rows)))
        return "".join(parts)

    def test_without_an_image_name_a_log_of_several_images_exits_2_and_names_them(self):
        for order in (("mcuboot", "app"), ("app", "mcuboot")):
            with self.subTest(order):
                code, out, _ = self.check(self.sysbuild_log(order))
                self.assertEqual(code, 2, out)
                self.assertTrue(out.startswith("B000 "), out)
                self.assertEqual(len(out.splitlines()), 1, out)
                self.assertIn("--image", out)
                self.assertIn("app", out)
                self.assertIn("mcuboot", out)

    def test_the_named_image_is_measured_whichever_table_comes_last(self):
        bud = budget_text(flash_max=50000)
        for order in (("mcuboot", "app"), ("app", "mcuboot")):
            with self.subTest(order):
                code, out, _ = self.check(self.sysbuild_log(order), bud, extra=["--image", "app"])
                self.assertEqual(code, 0, out)
                self.assertIn("flash 22924 B", out)
                code, out, _ = self.check(self.sysbuild_log(order), bud, extra=["--image", "mcuboot"])
                self.assertIn("flash 9000 B", out)

    def test_the_last_table_of_the_named_image_counts(self):
        text = (self.step("app") + log_text(table([("FLASH", "90000 B", "788 KB"), ("RAM", "6080 B", "256 KB")]))
                + self.step("app") + log_text(table(self.APP_ROWS)))
        code, out, _ = self.check(text, extra=["--image", "app"])
        self.assertEqual(code, 0, out)
        self.assertIn("flash 22924 B", out)

    def test_an_image_name_that_the_log_does_not_hold_exits_2(self):
        code, out, _ = self.check(self.sysbuild_log(), extra=["--image", "other"])
        self.assertEqual(code, 2, out)
        self.assertIn("other", out)
        self.assertIn("app, mcuboot", out)

    def test_an_image_name_for_a_log_without_image_steps_exits_2(self):
        code, out, _ = self.check(log_text(table(NRF_ROWS)), extra=["--image", "app"])
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("B000 "), out)

    def test_a_log_of_one_image_needs_no_image_name(self):
        text = log_text(table([("FLASH", "90000 B", "788 KB"), ("RAM", "6080 B", "256 KB")]), table(NRF_ROWS))
        code, out, _ = self.check(text, budget_text(flash_max=50000))
        self.assertEqual(code, 0, out)

    def test_a_log_with_one_image_step_needs_no_image_name_when_only_one_image_is_named(self):
        code, out, _ = self.check(self.step("app") + log_text(table(self.APP_ROWS)))
        self.assertEqual(code, 0, out)

    def test_the_help_text_says_which_table_is_taken(self):
        res = subprocess.run([sys.executable, "-B", str(MEASURE_PY), "--help"], capture_output=True, text=True,
                             encoding="utf-8")
        self.assertIn("--image", res.stdout)
        self.assertIn("last", res.stdout)


class BudgetErrorTests(MeasureCase):
    def exit2(self, budgets, **kw):
        code, out, _ = self.check(log_text(table(NRF_ROWS)), budgets, **kw)
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("B000 "), out)
        self.assertEqual(len(out.splitlines()), 1, out)
        return out

    def test_unknown_board_exits_2(self):
        self.exit2(budget_text(), board="other/board")

    def test_unknown_role_set_exits_2(self):
        self.exit2(budget_text(), role_set="nosuchset")

    def test_missing_reason_exits_2(self):
        self.exit2(budget_text(flash_reason=None))
        self.exit2(budget_text(ram_reason=None))

    def test_empty_reason_exits_2(self):
        self.exit2(budget_text(flash_reason=""))
        self.exit2(budget_text(ram_reason="   "))

    def test_limit_of_zero_or_below_exits_2(self):
        for bad in (0, -1):
            self.exit2(budget_text(flash_max=bad))
            self.exit2(budget_text(ram_max=bad))

    def test_limit_that_is_not_an_integer_exits_2(self):
        for bad in ("1000.5", '"1000"', "true"):
            self.exit2(budget_text(flash_max=bad))
            self.exit2(budget_text(ram_max=bad))

    def test_provisional_with_unknown_key_exits_2(self):
        self.exit2(budget_text(provisional=["flash_min"]))

    def test_unknown_key_in_the_entry_exits_2(self):
        self.exit2(budget_text(extra="surprise = 1\n"))

    def test_empty_or_missing_region_list_exits_2(self):
        self.exit2(budget_text(flash_regions=()))
        self.exit2(budget_text(ram_regions=()))

    def test_wrong_schema_version_exits_2(self):
        self.exit2(budget_text(schema="schema_version = 2\n"))
        self.exit2(budget_text(schema=""))

    def test_budgets_file_that_is_not_toml_exits_2(self):
        self.exit2("this is = = not toml [[[\n")

    def test_missing_budgets_file_exits_2(self):
        log = self.write("build.log", log_text(table(NRF_ROWS)))
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        res = subprocess.run([sys.executable, "-B", str(MEASURE_PY), "--log", str(log), "--board", BOARD,
                              "--budgets", str(self.tmp / "absent.toml")],
                             capture_output=True, text=True, encoding="utf-8", cwd=str(self.tmp), env=env)
        self.assertEqual(res.returncode, 2, res.stdout)
        self.assertTrue(res.stdout.startswith("B000 "), res.stdout)

    def test_missing_log_file_and_missing_arguments_exit_2(self):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        budgets = self.write("budgets.toml", budget_text())
        base = [sys.executable, "-B", str(MEASURE_PY), "--budgets", str(budgets)]
        for args in ([*base, "--log", str(self.tmp / "absent.log"), "--board", BOARD],
                     [*base, "--board", BOARD],
                     [*base, "--log", str(self.tmp / "x.log")]):
            res = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", cwd=str(self.tmp), env=env)
            self.assertEqual(res.returncode, 2, (args, res.stdout))
            self.assertTrue(res.stdout.startswith("B000 "), res.stdout)


class OutputTests(MeasureCase):
    def test_two_runs_print_identical_bytes_and_no_absolute_path(self):
        log = log_text(table(NRF_ROWS))
        bud = budget_text(flash_max=10, ram_max=10)
        runs = [self.check(log, bud) for _ in range(2)]
        self.assertEqual(runs[0], runs[1])
        self.assertNotIn(str(self.tmp), runs[0][1])
        self.assertNotIn(str(self.tmp.parent), runs[0][1])

    def test_b000_messages_hold_no_absolute_path(self):
        code, out, _ = self.check("", log_name="my build.log")
        self.assertEqual(code, 2)
        self.assertNotIn(str(self.tmp), out)
        self.assertIn("my build.log", out)

    def test_list_rules_prints_the_three_rules(self):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        res = subprocess.run([sys.executable, "-B", str(MEASURE_PY), "--list-rules"], capture_output=True,
                             text=True, encoding="utf-8", env=env)
        self.assertEqual(res.returncode, 0)
        self.assertEqual([ln.split(" ", 1)[0] for ln in res.stdout.splitlines()], ["B000", "B001", "B002"])


@unittest.skipIf(tomllib is None, "Python 3.11 or newer is required")
class LimitTests(unittest.TestCase):
    def test_a_limit_of_the_interpreter_ends_in_exit_2_with_one_line(self):
        import contextlib
        import importlib.util
        import io
        from unittest import mock
        spec = importlib.util.spec_from_file_location("oblfw_measure_under_test", str(MEASURE_PY))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for exc in (RecursionError, MemoryError):
            with self.subTest(exc.__name__):
                out, err = io.StringIO(), io.StringIO()
                with mock.patch.object(module, "run", side_effect=exc("limit")), \
                        contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = module.main(["--log", "x", "--board", BOARD])
                self.assertEqual(code, 2, (out.getvalue(), err.getvalue()))
                self.assertEqual(len(out.getvalue().splitlines()), 1, out.getvalue())
                self.assertTrue(out.getvalue().startswith("B000 "), out.getvalue())
                self.assertNotIn("Traceback", out.getvalue() + err.getvalue())


class RealBudgetsTests(MeasureCase):
    """The real budgets.toml. The boards and the limits are read from the file: Phase 2 replaces the
    limits by values of the flash map, so no test here pins a value or the wording of a reason."""

    def setUp(self):
        super().setUp()
        with open(REAL_BUDGETS, "rb") as handle:
            self.data = tomllib.load(handle)

    def entries(self):
        """(board, role set, entry) for every entry of the file."""
        return [(board, role_set, entry) for board, sets in sorted(self.data["board"].items())
                for role_set, entry in sorted(sets.items())]

    def test_the_file_holds_a_board_and_native_sim_is_not_one_of_them(self):
        self.assertTrue(self.entries())
        self.assertFalse([b for b in self.data["board"] if b.startswith("native_sim")])
        code, out, _ = self.run_tool(log=log_text(table(NRF_ROWS)), board="native_sim/native/64",
                                     extra=["--budgets", str(REAL_BUDGETS)])
        self.assertEqual(code, 2, out)

    def test_the_region_names_of_the_budget_are_read_from_a_log_that_has_them(self):
        """Only the reading of the names is proven: the log is built from the names of the file, so a
        wrong name (assumption A6) is found by the first real build log, not by this test."""
        for board, role_set, entry in self.entries():
            names = sorted(set(entry["flash_regions"]) | set(entry["ram_regions"]))
            rows = [(n, "1 B", "1 KB") for n in names]
            code, out, _ = self.run_tool(log=log_text(table(rows)), board=board, role_set=role_set,
                                         extra=["--budgets", str(REAL_BUDGETS)])
            self.assertEqual(code, 0, (board, out))
            self.assertIn("footprint: ok (%s/%s)" % (board, role_set), out)

    def test_a_log_without_the_regions_of_the_budget_exits_2_for_every_entry(self):
        for board, role_set, _entry in self.entries():
            code, out, _ = self.run_tool(log=log_text(table([("NO_SUCH_REGION", "1 B", "1 KB")])), board=board,
                                         role_set=role_set, extra=["--budgets", str(REAL_BUDGETS)])
            self.assertEqual(code, 2, (board, out))
            self.assertTrue(out.startswith("B000 "), out)

    def test_every_limit_is_positive_and_has_a_reason(self):
        for board, role_set, entry in self.entries():
            for key in ("flash_max", "ram_max"):
                self.assertIsInstance(entry[key], int, (board, key))
                self.assertGreater(entry[key], 0, (board, key))
                reason = entry[key + "_reason"]
                self.assertIsInstance(reason, str)
                self.assertTrue(reason.strip(), (board, role_set, key))

    def test_a_provisional_list_names_limits_of_the_entry_once(self):
        for board, role_set, entry in self.entries():
            provisional = entry.get("provisional", [])
            self.assertEqual(len(provisional), len(set(provisional)), (board, role_set))
            for key in provisional:
                self.assertIn(key, ("flash_max", "ram_max"), (board, role_set))

    def test_each_limit_is_enforced_to_the_byte_where_flash_and_ram_regions_are_separate(self):
        """A build of exactly the limit passes, one byte more fails; an entry whose flash and RAM share a region is skipped."""
        for board, role_set, entry in self.entries():
            for kind, regions in (("flash", entry["flash_regions"]), ("ram", entry["ram_regions"])):
                limit = entry[kind + "_max"]
                other = entry["ram_regions" if kind == "flash" else "flash_regions"]
                if set(regions) & set(other):
                    continue  # the regions are shared with the other kind: a one-region log cannot isolate this limit
                for used, want in ((limit, 0), (limit + 1, 1)):
                    rows = [(regions[0], "%d B" % used, "1 GB")] + [(r, "0 B", "1 GB") for r in regions[1:]]
                    rows += [(r, "0 B", "1 GB") for r in other]
                    code, out, _ = self.run_tool(log=log_text(table(rows)), board=board, role_set=role_set,
                                                 extra=["--budgets", str(REAL_BUDGETS)])
                    self.assertEqual(code, want, (board, kind, used, out))

    def test_no_limit_of_zero_is_written_in_the_file(self):
        for number, line in enumerate(REAL_BUDGETS.read_text(encoding="utf-8").splitlines(), 1):
            code = line.split("#", 1)[0].replace(" ", "")
            self.assertFalse(code.endswith("_max=0"), "line %d" % number)

    def test_header_carries_the_spdx_tag(self):
        first = REAL_BUDGETS.read_text(encoding="utf-8").splitlines()[0]
        self.assertEqual(first, "# SPDX-License-Identifier: Apache-2.0")


if __name__ == "__main__":
    unittest.main()
