import unittest
from unittest.mock import patch
import settled_replay as replay


class ReplayTests(unittest.TestCase):
    def test_counterfactual_requires_matching_input_video(self):
        with patch("subprocess.run") as run:
            with self.assertRaises(ValueError):
                replay.validate_video(b"changed", "not-the-same")
            run.assert_not_called()

    def test_counterfactual_does_not_reuse_different_requests(self):
        key = replay.key("gpt-5.1", ["a", "b"])
        self.assertNotEqual(key, replay.key("gpt-5.1", ["b", "a"]))
        self.assertNotEqual(key, replay.key("gpt-6-astra", ["a", "b"]))
        with patch.object(replay.watch, "PROMPT", "other"):
            self.assertNotEqual(key, replay.key("gpt-5.1", ["a", "b"]))

    def test_budget_rejects_calls_before_sending_or_repeating(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as folder:
            budget = replay.Budget(Path(folder), 1, 1)
            with self.assertRaises(ValueError):
                budget.reserve("a", 1.1)
            budget.reserve("a", 0.5)
            with self.assertRaises(ValueError):
                budget.reserve("a", 0.5)
            with self.assertRaises(ValueError):
                budget.reserve("b", 0.5)

    def test_counterfactual_sign_flip_treats_related_cases_as_one_unit(self):
        self.assertEqual(replay.family_p([(1, 1), (2, 1)]), 0.5)
        self.assertEqual(replay.family_p([(1, 1), (1, 1)]), 1)
        self.assertEqual(replay.family_p([(1, 1), (1, -1)]), 1)

    def test_summary_uses_changed_state_and_retains_failures(self):
        row = lambda status: dict(changed=status, original="pass", cost=0.1, images=3)
        pairs = [(7, row("pass"), row("rejected")), (8, row("rejected"), row("pass")),
                 (9, row("runtime_error"), row("pass"))]
        report = replay.summary(pairs)
        self.assertEqual((report["wins"], report["losses"]), (2, 1))
        self.assertEqual(report["settled"]["changed"], 2)
        self.assertEqual(report["uniform"]["changed"], 1)
        self.assertEqual(report["settled"]["images"], 9)
        self.assertAlmostEqual(report["settled"]["cost"], 0.3)

    def test_report_rejects_different_uniform_evidence(self):
        old = dict(video_sha256="video", bare_sha256=["a", "b"])
        with self.assertRaises(ValueError):
            replay.check_archive(old, {"sha256": "video", "bare": {"hashes": ["b", "a"]}})

    def test_same_request_reuses_paid_response(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from types import SimpleNamespace
        config = SimpleNamespace(model="gpt-5.1")
        usage = {"input_tokens": 400, "output_tokens": 20}
        with TemporaryDirectory() as folder, patch("providers.predict", return_value=("NONE", usage)) as send:
            budget = replay.Budget(Path(folder), 1, 1)
            first = replay.response(config, {}, budget, [b"jpeg"])
            again = replay.response(config, {}, budget, [b"jpeg"])
            self.assertEqual(first, again)
            send.assert_called_once_with(config, [b"jpeg"], replay.watch.PROMPT)

    def test_reporting_checks_prediction_request_identity(self):
        with self.assertRaises(ValueError):
            replay.verify_request({"usage": {}, "template": ["touch ITEM"]},
                                  {"usage": {}, "answer": "mkdir ITEM"})

    def test_probe_refuses_model_or_cap_override(self):
        row = dict(prompt=replay.watch.PROMPT, model="gpt-5.1", max_tokens=4096)
        self.assertTrue(replay.probe_matches(row))
        self.assertFalse(replay.probe_matches(dict(row, model="gpt-6-astra")))
        self.assertFalse(replay.probe_matches(dict(row, max_tokens=100)))
        self.assertFalse(replay.probe_matches(dict(row, prompt="altered")))

    def test_evidence_gate_before_grading_and_reporting(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "0.jpg").write_bytes(b"image")
            sha = replay.watch.digest(b"image")
            self.assertEqual(replay.evidence(root, dict(times=[1], hashes=[sha])), [b"image"])
            for meta in (dict(times=[], hashes=[]), dict(times=[1], hashes=[]),
                         dict(times=list(range(9)), hashes=[sha] * 9),
                         dict(times=[1], hashes=["wrong"])):
                with self.assertRaises(ValueError):
                    replay.evidence(root, meta)

    def test_export_allows_only_literal_templates(self):
        import verify_replay
        with self.assertRaises(ValueError):
            verify_replay.sanitize(dict(template=["rm file"]))
        self.assertEqual(verify_replay.sanitize(dict(template=["touch ITEM"], free="text")),
                         dict(template=["touch ITEM"], status="ready"))
        self.assertEqual(verify_replay.sanitize(dict(changed="rejected", answer="secret")),
                         dict(template=[], status="rejected"))

    def test_rescore_is_bound_to_the_template_export(self):
        with self.assertRaises(ValueError):
            replay.verified_rows({"templates_sha256": "different"}, {"rows": []})

    def test_offline_grade_rejects_failing_exact_templates(self):
        import verify_replay as verifier
        item = dict(id="atlas-001", model="test", video_sha256="a" * 64,
                    template=["touch ITEM"], status="ready")
        data = dict(manifest=verifier.atlas_cases.SHA256, rows=[item])

        def broken(extractor, row, case, name):
            self.assertEqual(name, "item_aaaaaaaaaa")
            row.update(exact=True, changed="runtime_error", original="pass")

        with patch.object(verifier.atlas_cases, "cases", return_value=[{"id": "atlas-001"}]), \
             patch.object(verifier.replay, "MODELS", ("test",)), \
             patch.object(verifier.watch, "controls") as controls, \
             patch.object(verifier.watch, "grade", side_effect=broken):
            with self.assertRaises(RuntimeError):
                verifier.verify(data, "binary")
            controls.assert_called_once()
