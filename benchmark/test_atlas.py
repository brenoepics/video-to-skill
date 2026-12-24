import unittest
import atlas

class AtlasTest(unittest.TestCase):
    def test_cost(self):
        usage = dict(input_tokens=1000, output_tokens=100, cache_read_input_tokens=100,
                     cache_creation_input_tokens=50)
        self.assertAlmostEqual(atlas.cost(usage, 2, 10), .0033)
        self.assertAlmostEqual(atlas.cost(dict(input_tokens=1000, output_tokens=100,
                                               input_tokens_details=dict(cached_tokens=200)), 2, 10), .003)

    def test_order(self):
        self.assertEqual(atlas.order(0), ("bare", "vts"))
        self.assertEqual(atlas.order(1), ("vts", "bare"))

    def test_two_second_clip_never_seeks_past_last_frame(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        import paired
        args = SimpleNamespace(frames=8, fixture_fps=6)
        with patch("paired.command", side_effect=[b"2.0"] + [b"jpeg"] * 8):
            times, _ = paired.prepare(args, "bare", "clip", None)
        self.assertEqual(len(times), 8)
        self.assertAlmostEqual(times[-1], 11/6)
        self.assertEqual(times[0], .125)

    def test_paid_checkpoints_and_abstentions(self):
        from pathlib import Path
        import tempfile
        from types import SimpleNamespace
        from unittest.mock import patch
        import atlas_report
        import providers
        import watch
        with tempfile.TemporaryDirectory() as tmp:
            case = {"id": "test", "family": 1}
            root = Path(tmp) / "test"
            root.mkdir()
            meta = {"times": [0], "hashes": [watch.digest(b"jpeg")]}
            atlas.save(root / "frames.json", dict(sha256="1", vts=meta, bare=meta))
            args = SimpleNamespace(work=Path(tmp), config=SimpleNamespace(model="gpt-5"),
                                   extractor="unused")
            for arm in ("bare", "vts"):
                (root / f"{arm}-0.jpg").write_bytes(b"jpeg")
            error = providers.IncompleteResponse("incomplete")
            error.usage = dict(input_tokens=200, output_tokens=100)
            with patch("providers.predict", side_effect=[("NONE", error.usage), error]) as predict:
                atlas.pair(args, 0, case)
                atlas.pair(args, 0, case)
                self.assertEqual(predict.call_count, 2)
            results = atlas_report.export(Path(tmp), ["gpt-5"], [case])
            self.assertEqual([r["status"] for r in results["rows"]], ["rejected", "incomplete"])
            self.assertTrue(all(r["cost"] > 0 for r in results["rows"]))

    def test_paired_interval(self):
        from atlas_report import interval
        self.assertEqual(interval([(1, 1), (2, 1)]), [100, 100])
        self.assertEqual(interval([(1, -1), (1, 1)]), [0, 0])

    def test_cannot_mix_experiments(self):
        import atlas_report
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as work:
            atlas.save(Path(work) / "config.json", dict(frames=2, manifest="old"))
            with self.assertRaises(ValueError):
                atlas_report.validate(Path(work), ["gpt-5"])
            with self.assertRaises(ValueError):
                atlas_report.validate(Path(work), ["gpt-5", "gpt-5"])
