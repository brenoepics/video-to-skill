import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from transfer_cases import build, matches, _cases


class TransferCases(unittest.TestCase):
    def test_comparison(self):
        expected = b'item,id\n"A, B",1\nsecond,2\nsecond,2\n'
        self.assertTrue(matches(expected.replace(b'\n', b'\r\n'), expected))
        self.assertTrue(matches(expected.replace(b'item', b'"item"'), expected))
        for bad in (b'', b'\xff', b'item,id\n"unfinished,1', expected[8:],
                    expected[:-9],
                    b'item,id\nsecond,2\n"A, B",1\nsecond,2\n',
                    expected.replace(b'A, B', b'A,B')):
            with self.subTest(bad=bad):
                self.assertFalse(matches(bad, expected))

    def test_stale_state_is_the_only_change(self):
        cases = {case["id"]: case for case in _cases("", "")}
        self.assertEqual(len(cases), 8)
        for version in ("v1", "v2"):
            order = cases[version + "-order"]
            stale = cases[version + "-stale"]
            self.assertEqual(order["expected"], stale["expected"])
            self.assertEqual(order["task"], stale["task"])
            self.assertFalse(matches(stale["files"].pop("result.csv"), stale["expected"]))
            self.assertEqual(order["files"], stale["files"])

    def test_real_package_variant(self):
        default = Path(__file__).resolve().parents[1] / "target/debug/vts-extract"
        if "VTS_EXTRACT" not in os.environ and not default.is_file():
            self.skipTest("build vts-extract or set VTS_EXTRACT for integration")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            cases = build(os.environ.get("VTS_EXTRACT", str(default)), root)
            provenance = root / "merged/filter-tickets/provenance.json"
            fold = json.loads(provenance.read_text(encoding="utf-8"))["history"][0]
            self.assertEqual(fold["variants"], ["filter"])
        for case in cases:
            self.assertIn("tickets.csv", case["single"])
            self.assertNotIn("issues.csv", case["single"])
            self.assertIn("tickets.csv", case["merged"])
            self.assertIn("issues.csv", case["merged"])
            for held_out in ("jan.csv", "feb.csv"):
                self.assertNotIn(held_out, case["single"] + case["merged"])
