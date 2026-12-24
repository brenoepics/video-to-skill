import unittest

import gui


class GuiTests(unittest.TestCase):
    def setUp(self):
        self.case = dict(id="gui-001", steps=["open", "type", "save"], answer=1,
                         choices=["red", "blue", "pink", "green"], question="Color?")

    def test_prompt_keeps_the_key_private(self):
        self.assertEqual(gui.prompt(self.case), gui.prompt(dict(self.case, answer=0)))
        self.assertEqual(gui.prompt(self.case), gui.prompt(dict(self.case, steps=self.case["steps"][::-1])))

    def test_grade_requires_exact_order_and_detail(self):
        key = gui.key(self.case)
        letter = "ABCD"[gui.letters(self.case).index("blue")]
        self.assertTrue(gui.grade(self.case, key+" "+letter)["both"])
        self.assertFalse(gui.grade(self.case, key+" "+("A" if letter != "A" else "B"))["both"])
        self.assertFalse(gui.grade(self.case, key[::-1]+" B")["order"])
        self.assertFalse(gui.grade(self.case, key+" B\n123 A")["valid"])

    def test_correctness_survives_option_shuffle(self):
        reversed_case = dict(self.case, choices=self.case["choices"][::-1], answer=2)
        self.assertEqual(gui.prompt(self.case), gui.prompt(reversed_case))
        for choice in "ABCD":
            reply = gui.key(self.case) + " " + choice
            self.assertEqual(gui.grade(self.case, reply), gui.grade(reversed_case, reply))

    def test_exact_pairing_and_reused_controls(self):
        import gui_report
        cases = [dict(id=str(i), group="one source") for i in range(3)]
        rows = []
        for arm, scores in [("bare", [0, 1, 0]), ("settled", [1, 1, 0])]:
            for i, score in enumerate(scores):
                rows.append(dict(id=str(i), arm=arm, model="test", both=score, order=score,
                                 detail=True, images=8, cost=0.1))
        result = gui_report.summary(cases, rows[::-1], "test", "settled")
        self.assertEqual((result["wins"], result["losses"]), (1, 0))
        self.assertEqual(result["ci"], [33.33, 33.33])
        with self.assertRaises(ValueError):
            gui_report.summary(cases, rows[:-1], "test", "settled")
        with self.assertRaises(ValueError):
            gui_report.summary(cases, rows+[rows[0]], "test", "settled")

    def test_manifest_is_frozen_and_distinct(self):
        import json
        self.assertEqual(gui.settings()["manifest"],
                         "d8eb8f1f41f0d0b0f1a98c5aeeee2f63806b8bca28466686b3086d30a3ed0bdc")
        cases = json.loads(gui.MANIFEST.read_bytes())
        self.assertEqual(len(cases), 200)
        self.assertEqual(len(set(c["sha256"] for c in cases)), 200)
        for c in cases:
            self.assertEqual(len(set(c["steps"])), len(c["steps"]))
            self.assertEqual(len(set(c["choices"])), 4)
            self.assertIn(c["answer"], range(4))

    def test_same_count_reuses_only_the_bare_prediction(self):
        self.assertEqual(gui.control("matched", 8), "bare")
        self.assertEqual(gui.control("settled", 8), "settled")
        self.assertEqual(gui.control("matched", 7), "matched")

    def test_corrupt_checkpoint_does_not_trigger_fresh_calls(self):
        with self.assertRaises(ValueError):
            gui.check_inputs(self.case, {"hashes": ["one"], "prompt": "wrong"}, ["one"])

    def test_audit_exposes_only_referenced_ids(self):
        answer = gui.key(self.case)[::-1] + " " + "ABCD"[gui.letters(self.case).index("blue")]
        self.assertEqual(gui.decoded(self.case, answer), dict(predicted_steps=[3, 2, 1], choice=1))
        self.assertEqual(gui.decoded(self.case, answer + " unexpected text"),
                         dict(predicted_steps=[], choice=None))
