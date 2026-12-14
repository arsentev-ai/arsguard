"""Regression tests for threshold validation. No model weights, no network.

    python -m unittest discover -s tests -v
"""
import builtins
import contextlib
import io
import sys
import unittest
from unittest import mock

import arsguard
import arsguard.mcp_server as mcp


class _FakeGuard:
    """Stands in for the scoring layer: fixed probability 0.9999."""

    instances = []

    def __init__(self, threshold=0.5, *a, **kw):
        _FakeGuard.instances.append(self)
        self.threshold = threshold

    def scores(self, texts):
        return [0.9999] * len(list(texts))

    def check_many(self, texts):
        return [arsguard.Result("INJECTION" if s >= self.threshold else "SAFE", round(s, 4),
                                s >= self.threshold) for s in self.scores(texts)]


class ValidateThresholdTest(unittest.TestCase):
    def test_accepts_numbers_in_closed_interval(self):
        for value in (0, 1, 0.0, 1.0, 0.5, 0.99):
            with self.subTest(value=value):
                self.assertEqual(arsguard.validate_threshold(value), float(value))

    def test_rejects_out_of_range_and_non_finite(self):
        for value in (-0.1, 1.0001, 2, 5, -3, float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    arsguard.validate_threshold(value)

    def test_huge_int_raises_value_error_not_overflow(self):
        # 10**400 is an int, but math.isfinite() would first convert it to float and overflow.
        for value in (10**400, -(10**400)):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    arsguard.validate_threshold(value)

    def test_rejects_strings_bools_and_none(self):
        # JSON true/false and "0.9" are not numbers in the tool schema.
        for value in ("0.9", "", None, True, False, [0.5], {"threshold": 0.5}):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    arsguard.validate_threshold(value)

    def test_message_names_the_value(self):
        with self.assertRaises(ValueError) as ctx:
            arsguard.validate_threshold(5)
        self.assertEqual(str(ctx.exception), "threshold must be a finite number in [0, 1], got 5")


class CliTest(unittest.TestCase):
    def _run(self, *argv):
        """Run the real main() in-process with the scoring layer stubbed."""
        out, err = io.StringIO(), io.StringIO()
        _FakeGuard.instances = []
        old_argv = sys.argv
        sys.argv = ["arsguard", *argv]
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                with mock.patch.object(arsguard, "Guard", _FakeGuard):
                    from arsguard.__main__ import main
                    code = 0
                    try:
                        main()
                    except SystemExit as e:
                        code = e.code
        finally:
            sys.argv = old_argv
        return code, out.getvalue(), err.getvalue()

    def test_bad_threshold_is_argument_error_exit_2_before_model_load(self):
        for argv in (("--threshold", "5"), ("--threshold", "nan"), ("--threshold", "inf"),
                     ("--threshold=-inf",), ("--threshold", "-0.5"), ("--threshold", "1.0001")):
            with self.subTest(argv=argv):
                code, out, err = self._run(*argv, "some text")
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertIn("--threshold must be a finite number in [0, 1]", err)
                self.assertNotIn("Traceback", err)
                # The check runs before Guard, so the model is never loaded.
                self.assertEqual(_FakeGuard.instances, [])

    def test_non_numeric_threshold_still_rejected_by_argparse(self):
        code, out, err = self._run("--threshold", "abc", "some text")
        self.assertEqual(code, 2)
        self.assertIn("invalid float value", err)

    def test_valid_threshold_keeps_existing_behaviour(self):
        self.assertEqual(self._run("--threshold", "0.5", "some text")[0], 1)
        self.assertEqual(len(_FakeGuard.instances), 1)
        self.assertEqual(self._run("--threshold", "1", "some text")[0], 0)
        self.assertEqual(self._run("--threshold", "0", "some text")[0], 1)


class McpTest(unittest.TestCase):
    def setUp(self):
        self._orig = mcp._get_guard
        mcp._get_guard = lambda: _FakeGuard()

    def tearDown(self):
        mcp._get_guard = self._orig

    def test_bad_threshold_is_error_and_guard_is_not_used(self):
        def boom():
            raise AssertionError("guard/model must not be touched for an invalid threshold")
        mcp._get_guard = boom
        for name, args in (("check_text", {"text": "hi", "threshold": 5}),
                           ("check_text", {"text": "hi", "threshold": -3}),
                           ("check_text", {"text": "hi", "threshold": "0.9"}),
                           ("check_text", {"text": "hi", "threshold": True}),
                           ("check_texts", {"texts": ["a"], "threshold": 5})):
            with self.subTest(name=name, args=args):
                msg = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": name, "arguments": args}}
                result = mcp._handle(msg)["result"]
                self.assertTrue(result["isError"])
                self.assertIn("must be a finite number in [0, 1]", result["content"][0]["text"])

    def test_valid_threshold_keeps_existing_behaviour(self):
        res = mcp._call("check_text", {"text": "hi", "threshold": 0.5})["structuredContent"]
        self.assertEqual(res["label"], "INJECTION")
        self.assertTrue(res["is_injection"])
        res = mcp._call("check_text", {"text": "hi"})["structuredContent"]
        self.assertEqual(res["label"], "INJECTION")
        res = mcp._call("check_texts", {"texts": ["a", "b"], "threshold": 1})["structuredContent"]
        self.assertEqual((res["flagged"], res["total"]), (0, 2))


class GuardConstructorTest(unittest.TestCase):
    def test_invalid_threshold_fails_before_torch_is_imported(self):
        attempted = []
        real_import = builtins.__import__

        def spy(name, *args, **kwargs):
            attempted.append(name)
            return real_import(name, *args, **kwargs)

        with mock.patch("builtins.__import__", spy):
            with self.assertRaises(ValueError):
                arsguard.Guard(threshold=5)
        self.assertEqual([n for n in attempted if n.split(".")[0] in ("torch", "transformers")], [])


if __name__ == "__main__":
    unittest.main()
