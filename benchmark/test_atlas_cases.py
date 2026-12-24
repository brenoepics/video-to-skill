"""Audit the frozen inputs separately from any model predictions."""
from collections import Counter, defaultdict
import os
import re
import unittest

import atlas_cases
import terminal
import watch


def structure(lines):
    """Rename literal path components by order of appearance, keeping aliases."""
    names = {"demo": "demo", "seed.txt": "seed"}

    def rename(match):
        value = match.group()
        if value.startswith("demo."):
            return "demo.ext"
        return names.setdefault(value, str(len(names)))

    return tuple((op, re.sub(r"[A-Za-z0-9_.]+", rename, operands))
                 for op, operands in (line.split(" ", 1) for line in lines))


class AtlasCases(unittest.TestCase):
    def test_frozen_design(self):
        rows = atlas_cases.cases()
        self.assertEqual(len(rows), 200)
        self.assertEqual([r["id"] for r in rows], [f"atlas-{i:03d}" for i in range(1, 201)])
        self.assertEqual(Counter(r["difficulty"] for r in rows), {"easy": 67, "mid": 66, "hard": 67})
        self.assertEqual(Counter(r["history"] for r in rows), {True: 99, False: 101})
        self.assertEqual(len({r["category"] for r in rows}), 20)
        self.assertEqual(len({structure(r["commands"]) for r in rows}), 200)
        self.assertEqual(len({(tuple(r["empty"]), tuple(r["copies"])) for r in rows}), 200)
        for tier in ("easy", "mid", "hard"):
            long = sorted(r["duration_secs"] for r in rows
                          if r["difficulty"] == tier and r["duration_secs"] >= 180)
            self.assertEqual(long, [180, 300, 540])

    def test_commands_and_video_limits(self):
        counts = {"easy": range(2, 4), "mid": range(4, 6), "hard": range(6, 9)}
        for case in atlas_cases.cases():
            with self.subTest(case=case["id"]):
                lines = case["commands"]
                self.assertIn(len(lines), counts[case["difficulty"]])
                self.assertIsNotNone(terminal.script(lines))
                self.assertEqual(len(lines), len(case["durations"]))
                self.assertTrue(all(n >= 1 for n in case["durations"]))
                self.assertEqual(sum(case["durations"]), case["duration_secs"])
                self.assertTrue(set(case["empty"]).isdisjoint(case["copies"]))
                self.assertTrue(any("demo" in p for p in case["empty"] + case["copies"]))
                self.assertLessEqual(72 + 54 * (len(lines) - 1) + case["size"], 540)
                self.assertLessEqual((max(map(len, lines)) + 2) * case["size"] * 0.66 + 22, 960)

    def test_pairs_differ_only_in_middle_operation(self):
        families = defaultdict(list)
        for row in atlas_cases.cases():
            families[row["family"]].append(row)
        self.assertEqual(Counter(map(len, families.values())), {1: 152, 2: 24})
        for pair in families.values():
            if len(pair) == 1:
                continue
            a, b = pair
            for key in ["durations", "history", "size", "theme", "category", "difficulty"]:
                self.assertEqual(a[key], b[key])
            self.assertEqual(a["commands"][:1] + a["commands"][2:],
                             b["commands"][:1] + b["commands"][2:])
            self.assertEqual({r["commands"][1].split()[0] for r in pair}, {"touch", "cp"})
            self.assertNotEqual(watch.target(a, "new"), watch.target(b, "new"))

    @unittest.skipUnless(os.getenv("VTS_EXECUTION_TEST"), "requires Linux sandbox")
    def test_reference_and_omission_controls(self):
        exe = os.environ["VTS_EXECUTION_TEST"]
        for case in atlas_cases.cases():
            with self.subTest(case=case["id"]):
                watch.controls(exe, case)
                lines = case["commands"]
                self.assertEqual(terminal.run(exe, lines, case), "pass")
                for i in range(len(lines)):
                    self.assertIn(terminal.run(exe, lines[:i] + lines[i+1:], case),
                                  ("runtime_error", "wrong_state"), f"omit command {i}")
