import os
from pathlib import Path
import tempfile
import unittest

import watch


class Watch(unittest.TestCase):
    def test_balanced_design(self):
        cases = watch.cases(17)
        self.assertEqual(cases, watch.cases(17))
        self.assertNotEqual(cases, watch.cases(18))
        self.assertEqual(len(cases), 24)
        self.assertEqual(len({(c["family"], c["history"]) for c in cases}), 24)
        for case in cases:
            self.assertIsNotNone(watch.terminal.script(case["commands"]))
            self.assertNotEqual(watch.target(case, "demo")["seed"], watch.target(case, "new")["seed"])

    def test_reject_before_compilation(self):
        for answer in ["touch demo", "NONE", "touch ITEM; echo hi", "cp ../ITEM x", "touch $ITEM"]:
            with self.assertRaises(ValueError):
                watch.freeze("missing", answer, {}, [], [], Path("."))

    def test_error_counts_as_failure(self):
        ok = dict(changed="pass", original="pass", times=[0, 1])
        bad = dict(error="TimeoutError")
        summary = watch.summarize([dict(bare=bad, vts=ok), dict(bare=bad, vts=bad)])
        self.assertEqual(summary["wins"], 1)
        self.assertEqual(summary["neither"], 1)
        self.assertEqual(summary["bare"]["errors"], 2)
        self.assertEqual(summary["vts"]["images"], 2)

    @unittest.skipUnless(os.getenv("VTS_EXECUTION_TEST"), "Linux sandbox required")
    def test_compiled_templates_transfer(self):
        extractor = os.environ["VTS_EXECUTION_TEST"]
        for case in watch.cases(17) + watch.twins(63091):
            watch.controls(extractor, case)
            answer = "\n".join("$ " + line.replace("demo", "ITEM") for line in case["commands"])
            with tempfile.TemporaryDirectory() as directory:
                template, _ = watch.freeze(extractor, answer, case, [0], [b"fixture"], Path(directory))
            row = dict(template=template)
            watch.grade(extractor, row, case, "other")
            self.assertTrue(row["exact"])
            self.assertEqual(row["original"], "pass")
            self.assertEqual(row["changed"], "pass")

    def test_provider_free_pair(self):
        import json
        from unittest.mock import patch

        case = watch.cases(91)[0]
        answer = "\n".join(c.replace("demo", "ITEM") for c in case["commands"])
        with tempfile.TemporaryDirectory() as d:
            args = watch.options(["--model", "mock", "--extractor", "target/debug/vts-extract",
                                  "--seed", "91", "--out", str(Path(d) / "out.json"),
                                  "--bare-frames", "6", "--limit", "1"])
            with patch("watch.cases", return_value=[case, case]), patch("watch.controls"), \
                 patch("watch.paired.predict", side_effect=[TimeoutError(), (answer, {})]) as call, \
                 patch("watch.replay", return_value="pass"):
                self.assertEqual(watch.evaluate(args), 1)
            report = json.loads(args.out.read_text())
            self.assertEqual(report["summary"]["wins"], 1)
            self.assertEqual(report["pairs"][0]["bare"]["stage"], "predict")
            self.assertEqual(call.call_count, 2)
            for request, budget in zip(call.call_args_list, (6, 3), strict=True):
                self.assertEqual(request.args[2], watch.PROMPT)
                self.assertLessEqual(len(request.args[1]), budget)
            self.assertEqual(len(call.call_args_list[0].args[1]), 6)

    def test_twins_have_distinct_outcomes(self):
        args = watch.options(["--suite", "twins", "--out", "r.json", "--model", "sample"])
        cases = watch.twins(args.seed)
        self.assertEqual(len(cases), 16)
        for i in range(8):
            a, b = [c for c in cases if c["family"] == i]
            self.assertEqual(a["commands"][::2], b["commands"][::2])
            self.assertEqual(a["durations"], b["durations"])
            self.assertNotEqual(a["commands"][1], b["commands"][1])
            self.assertNotEqual(watch.target(a, "x"), watch.target(b, "x"))
