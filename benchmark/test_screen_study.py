import json
import unittest

import gui
import screen_study as study


class CoverageStudy(unittest.TestCase):
    def test_groups_do_not_cross_splits(self):
        cases = json.loads(gui.MANIFEST.read_bytes())
        development, evaluation = study.split(cases)
        self.assertEqual((len(development),len(evaluation)), (20,180))
        self.assertFalse({c["group"] for c in development} & {c["group"] for c in evaluation})
        self.assertEqual(study.split(cases[::-1])[0], development)

    def test_motion_trace_uses_only_observed_events(self):
        frames = [{"timestamp_secs":0.1},{"timestamp_secs":0.4,"scroll":"down"}]
        self.assertIn("down", study.trace(frames))
        self.assertNotIn("up", study.trace(frames))
        self.assertNotIn("scroll", study.trace(frames[:1]))
        with self.assertRaises(ValueError):
            study.trace([{"timestamp_secs":2,"scroll":"arbitrary instructions"}])

    def test_opt_in_effort_requires_the_correct_provider(self):
        import providers
        body = providers.request_body("gpt-5.1", [b"x"], "order", "openai", effort="low")
        self.assertEqual(body["reasoning"], {"effort": "low"})
        other = providers.request_body("claude-sonnet-5-6", [b"x"], "order", "anthropic", effort="high")
        self.assertEqual(other["output_config"], {"effort": "high"})
        self.assertNotIn("reasoning", providers.request_body("gpt-5.1", [], "order", "openai"))
        with self.assertRaises(ValueError):
            providers.request_body("local", [], "order", effort="medium")

    def test_parameters_are_fixed_by_model_before_scoring(self):
        self.assertEqual(study.EFFORT["gpt-5.1"], "low")
        self.assertIsNone(study.EFFORT["gpt-6-astra"])
        self.assertIsNone(study.EFFORT["gpt-6.3-astra"])
        self.assertEqual(study.EFFORT["claude-sonnet-5-6"], "high")

    def test_control_uses_eight_midpoints_at_the_same_width(self):
        from unittest.mock import patch
        with patch("gui.uniform", return_value=([1, 3], [b"x", b"y"])) as sample:
            meta, images = study.uniform("demo.mp4", 16)
        sample.assert_called_once_with("demo.mp4", 8, 16, width=768)
        self.assertEqual(meta, [{"timestamp_secs": 1}, {"timestamp_secs": 3}])
        self.assertEqual(images, [b"x", b"y"])

    def test_report_rejects_stale_or_forged_inputs(self):
        import screen_report
        case = dict(id="g", steps=["one", "two", "three"], question="q",
                    choices=["w", "x", "y", "z"], answer=0)
        frames = [{"timestamp_secs": 1.0}]
        model = "gpt-5.1"
        row = dict(model=model, hashes=["a"], effort="low", prompt="stale")
        with self.assertRaises(ValueError):
            screen_report.validate(case, model, frames, ["a"], row)
        row["prompt"] = gui.digest(study.question(case, frames).encode())
        screen_report.validate(case, model, frames, ["a"], row)
        for bad in [dict(effort="high"), dict(hashes=["b"]), dict(model="other")]:
            with self.assertRaises(ValueError):
                screen_report.validate(case, model, frames, ["a"], row | bad)

    def test_pooled_interval_keeps_models_on_each_recording_together(self):
        import screen_report
        cases = [dict(id=str(i), group=str(i)) for i in range(2)]
        rows = [dict(model=m, arm=a, id=c["id"], cost=0.5, both=(m == a))
                for c in cases for m in ("coverage", "uniform")
                for a in ("coverage", "uniform", "bare")]
        result = screen_report.pooled(cases, rows, ("coverage", "uniform"))
        self.assertEqual(result["coverage"]["passes"], 2)
        self.assertEqual(result["coverage"]["cost"], 2.0)
        self.assertEqual(result["coverage"]["against"]["uniform"]["ci"], [0, 0])
        self.assertEqual(result["coverage"]["against"]["bare"]["ci"], [50, 50])
