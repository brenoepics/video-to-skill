import unittest
from unittest.mock import patch

import office_report as report


def attempts():
    return [dict(id=code, app=app, expected=action, predicted=action if arm == "vts" else None,
                 arm=arm, model=model, passed=arm == "vts", cost=.02, seconds=.1)
            for app, cases in report.CASES.items() for code, action in list(cases.items())[5:]
            for model in report.MODELS for arm in report.ARMS]


class OfficeReportTests(unittest.TestCase):
    def test_rejects_mixed_budgets(self):
        rows = attempts()
        rows[0]["images"] = 1
        rows[1]["images"] = 8
        with self.assertRaises(ValueError):
            report.validated_pairs(rows)

    def test_rejects_duplicate_or_absent_results(self):
        rows = attempts()
        for bad in [rows[:-1], rows[1:] + rows[-1:], rows[1:]]:
            with self.assertRaises(ValueError):
                report.build(bad)

    def test_cannot_substitute_a_dev_case_or_mislabel_an_attempt(self):
        rows = attempts()
        dev = next(iter(report.CASES[rows[0]["app"]]))
        for bad in [dict(id=dev), dict(expected="other"), dict(passed=1), dict(cost=-1),
                    dict(cost=float("nan")), dict(seconds=float("inf")), dict(predicted="unknown"),
                    dict(passed=True), dict(model="other"), dict(arm="bare"), dict(app="other")]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                report.build([rows[0] | bad] + rows[1:])

    def test_cluster_preserves_all_models_and_repeated_actions(self):
        rows = attempts()[:16]
        # Treat the second clip as another recording of the same operation.
        pairs = [(rows[i], rows[i + 1]) for i in range(0, 16, 2)]
        for row in rows:
            row["expected"] = "example"
        one = report.summarize(pairs, "all")
        self.assertEqual((one["wins"], one["losses"], one["families"]), (8, 0, 1))
        self.assertEqual(one["ci95_pp"], [100, 100])
        self.assertEqual(one["family_sign_flip_p"], 1)
        self.assertIsNone(one["uniform"]["cost_per_pass"])
        self.assertEqual(one["vts"]["cost_per_pass"], .02)
        for row in rows[8:]:
            row["app"] = "Other"
        self.assertEqual(report.summarize(pairs, "all")["family_sign_flip_p"], .5)

    def test_uses_execution_outcome_and_omits_arbitrary_metadata(self):
        rows = attempts()
        rows[1].update(passed=False, answer="private response")
        with patch("office_report.interval", return_value=[0, 1]):
            data = report.build(rows[::-1])
        self.assertEqual(data["summary"][-1]["model"], "all")
        self.assertEqual(data["summary"][-1]["vts"]["passes"], 799)
        self.assertEqual(data["by_app"]["Writer"][-1]["vts"]["n"], 200)
        self.assertEqual(len(data["rows"]), 1600)
        self.assertNotIn("private response", str(data))
