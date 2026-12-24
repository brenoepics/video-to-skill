import unittest

from paired import score


class Scoring(unittest.TestCase):
    def test_order_duplicates_and_exact_literals(self):
        self.assertEqual(score(["A", "B"], ["B", "A", "A", "b"]),
                         {"ordered_f1": 1/3, "exact": False})
        self.assertEqual(score([], []), {"ordered_f1": 1, "exact": True})
        self.assertEqual(score([], ["extra"])["ordered_f1"], 0)

    def test_budget_and_parse(self):
        from paired import sample, parse
        self.assertEqual(sample(list(range(6)), 2), [1, 4])
        self.assertEqual(sample([1], 4), [1])
        self.assertEqual(parse("a\nb\n"), ["a", "b"])
        self.assertEqual(parse("NONE"), [])
        with self.assertRaises(ValueError):
            parse("  ")

    def test_errors_cannot_win_abstentions(self):
        from paired import summarize
        pair = {"bare": score([], []), "vts": {"error": "timeout"}}
        report = summarize([pair])
        self.assertEqual(report["paired_delta"], None)
        self.assertEqual(report["vts"]["failures"], 1)
        self.assertEqual(report["vts"]["ordered_f1"], 0)

    def test_request_excludes_labels(self):
        from paired import request_body
        body = request_body("vision", [b"sample"])
        content = body["messages"][0]["content"]
        self.assertEqual(content[-1]["image_url"]["url"], "data:image/jpeg;base64,c2FtcGxl")
        self.assertEqual(body["model"], "vision")

    def test_pair_with_real_media(self):
        import tempfile
        from pathlib import Path
        import demo
        import paired
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            demo.generate(root)
            args = paired.options([str(root / "cases.json"), "--model", "test",
                                   "--extractor", "target/debug/vts-extract",
                                   "--out", str(root / "report.json"), "--frames", "2"])
            with patch("paired.predict", side_effect=[("git status\ngit diff", {})] * 8):
                result = paired.run(args)
            self.assertEqual(result["summary"]["complete"], 4)
            self.assertTrue(result["pairs"][0]["vts"]["exact"])
            self.assertEqual(result["pairs"][0]["bare"]["frames"], 2)
            self.assertEqual(result["pairs"][1]["first"], "vts")

    def test_skill_only_reaches_treatment(self):
        import tempfile
        from pathlib import Path
        import paired
        import json
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "SKILL.md").write_text("private demo")
            cases = root / "cases.json"
            cases.write_text(json.dumps([{"task": "list files", "skill": "SKILL.md",
                                          "commands": ["hidden"]}]))
            args = paired.options([str(cases), "--model", "test", "--mode", "skill",
                                   "--out", str(root / "report.json")])
            with patch("paired.predict", return_value=("ls", {})) as predict:
                paired.run(args)
            bare, vts = [call.args[2] for call in predict.call_args_list]
            self.assertIn("list files", bare)
            self.assertNotIn("private demo", bare)
            self.assertIn("private demo", vts)
            self.assertNotIn("hidden", bare + vts)

    def test_failed_inference_does_not_lower_mean_latency(self):
        from paired import summarize
        good = dict(score([], []), inference_s=3, prep_s=1, frames=1)
        bad = {"error": "timeout", "inference_s": 120}
        result = summarize([dict(bare=good, vts=bad), dict(bare=good, vts=good)])
        self.assertEqual(result["vts"]["inference_s"], 3)
        self.assertEqual(result["vts"]["exact"], 0.5)
        self.assertEqual(result["complete"], 1)

    def test_refuse_unsafe_key_transport(self):
        import paired
        from unittest.mock import patch
        with patch.dict("os.environ", {"TEST_TOKEN": "test"}), patch("sys.stderr"), self.assertRaises(SystemExit):
            paired.options(["suite.json", "--out", "r.json", "--model", "test",
                            "--key-env", "TEST_TOKEN", "--endpoint", "http://example.com"])

    def test_truncation_is_diagnosed(self):
        from unittest.mock import patch
        import paired
        args = paired.options(["suite.json", "--mode", "skill", "--model", "test",
                               "--out", "r.json"])
        with patch("urllib.request.build_opener") as opener:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value = b'{"choices":[{"finish_reason":"length"}]}'
            row = paired.trial(args, "bare", "", [], "do nothing")
            self.assertIn("length", row["error"])
