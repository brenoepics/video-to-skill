import unittest
import transfer


class Transfer(unittest.TestCase):
    def test_only_relevant_example_reaches_routed_arm(self):
        case = dict(group="v2", task="find active", single="old demo",
                    merged="Header\nExport v1. A\n```python\nold\n```\nExport v2. B\n```python\nnew\n```",
                    expected=b"secret")
        self.assertNotIn("demo", transfer.prompt(case, "bare"))
        self.assertNotIn("old", transfer.prompt(case, "routed"))
        self.assertIn("new", transfer.prompt(case, "routed"))
        for arm in transfer.ARMS:
            self.assertIn("find active", transfer.prompt(case, arm))
            self.assertNotIn("secret", transfer.prompt(case, arm))
        self.assertEqual(transfer.program("```python\npass\n```"), "pass")
        with self.assertRaises(ValueError):
            transfer.program("```python\npass")

    def test_frozen_solver_and_swapped_output(self):
        from unittest.mock import patch
        from argparse import Namespace
        case = dict(id="v1-values", group="v1", task="task", single="one",
                    merged="Header\nExport v1. A\n```python\npass\n```",
                    files={"in.csv": b"one"}, expected=b"two")
        cases = [case, dict(case, id="v1-order", expected=b"one")]
        args = Namespace(extractor="unused")
        def fake_run(extractor, code, files, checker):
            return "pass" if checker(files["in.csv"]) else "wrong_state"
        with patch("transfer.predict", return_value=("pass", {})) as infer, \
             patch("transfer.execute", side_effect=fake_run):
            rows = list(transfer.trials(args, cases))
        self.assertEqual(infer.call_count, 4)
        self.assertEqual([r["status"] for r in rows], ["wrong_state"]*4 + ["pass"]*4)
        self.assertEqual(transfer.summary(rows)["v1"]["bare"], 1)

    def test_one_fenced_program_with_commentary(self):
        self.assertEqual(transfer.program("Here:\n```python\npass\n```\nExplanation."), "pass")
        with self.assertRaises(ValueError):
            transfer.program("```python\npass\n```\n```python\npass\n```")
