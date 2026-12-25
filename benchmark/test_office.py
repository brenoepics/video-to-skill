import importlib.util
import unittest
from unittest.mock import patch, MagicMock

import office_execute as execution


class TestTransfer(unittest.TestCase):
    def test_rejects_unknown_actions_before_opening_document(self):
        adapter = MagicMock(CASES={1: "bold"})
        with patch.object(execution, "document") as opened, self.assertRaises(ValueError):
            execution.execute(None, "Writer", adapter,
                              dict(id=1, app="Writer", predicted="bold; run()"))
        opened.assert_not_called()

    def test_checks_committed_state_and_fails_closed(self):
        adapter = MagicMock(CASES={1: "bold", 2: "italic"})
        row = dict(id=1, app="Writer", predicted="italic")
        with patch.object(execution, "document"):
            adapter.check.side_effect = [False, True, False]
            result = execution.execute(None, "Writer", adapter, row)
            self.assertFalse(result["passed"])
            self.assertEqual(adapter.apply.call_args.args[1], "italic")
            self.assertEqual(adapter.check.call_args.args[1], "bold")
            adapter.check.side_effect = [False, False]
            with self.assertRaises(RuntimeError):
                execution.execute(None, "Writer", adapter, row)
            adapter.check.side_effect = [True]
            with self.assertRaises(RuntimeError):
                execution.execute(None, "Writer", adapter, row)

    def test_inconsistent_native_reads_abort_scoring(self):
        adapter = MagicMock(CASES={1: "duplicate_ellipse_twice"})
        adapter.check.side_effect = [False, True, False]
        with patch.object(execution, "document"), self.assertRaisesRegex(RuntimeError, "inconsistent"):
            execution.execute(None, "Draw", adapter,
                              dict(id=1, app="Draw", predicted="duplicate_ellipse_twice"))

    def test_unknown_app(self):
        with self.assertRaises(ValueError), execution.document(None, "shell"):
            self.fail("unexpected app")


@unittest.skipUnless(importlib.util.find_spec("cv2"), "install opencv-python-headless")
class TestFocus(unittest.TestCase):
    def test_timeline_and_budget(self):
        import numpy as np
        from office_frames import events, compose, COUNT, WIDTH, HEIGHT
        views = [np.zeros((216, 384), dtype=np.uint8) for _ in range(20)]
        for a in views[5:]:
            a[40:80, 90:102] = 255
        sample = events(list(range(20)), views, 20)
        self.assertEqual(sample[0], (0, None))
        self.assertEqual(sample[-1], (19, None))
        self.assertEqual(len(sample), COUNT)
        self.assertEqual([x[0] for x in sample], sorted(x[0] for x in sample))
        self.assertTrue(any(t == 4 and p is not None for t, p in sample))
        flat = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
        combined = compose(flat.copy(), 255-flat)
        self.assertEqual(combined.shape, flat.shape)
        self.assertTrue(np.any(combined))

    def test_manifest_and_prompt_separation(self):
        from office_frames import cases
        from office_predict import prompt, vocabulary
        tasks = cases()
        self.assertEqual(sum(c["split"] == "eval" for c in tasks), 200)
        self.assertEqual(len({c["id"] for c in tasks}), 220)
        for task in tasks:
            text = prompt(task["app"])
            self.assertNotIn(str(task["id"]), text)
            self.assertIn(", ".join(vocabulary(task["app"])), text)
