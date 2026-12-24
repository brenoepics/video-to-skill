import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import terminal


class Terminal(unittest.TestCase):
    def test_only_simple_file_operations(self):
        self.assertEqual(
            terminal.script(["mkdir team", "cd team", "touch ticket"]),
            "mkdir team\ncd team\ntouch ticket",
        )
        for bad in [
            "",
            "mkdir /home",
            "mv ../file x",
            "touch -x",
            "touch foo;id",
            "echo hi",
            "cd ..",
            "touch a\nexit",
            "cat seed.txt",
        ]:
            self.assertIsNone(terminal.script([bad]), bad)

    def test_expected_tree_includes_files_and_contents(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            case = {"empty": ["out/", "empty"], "copies": ["out/data"]}
            (root / "seed.txt").write_text("start\n")
            (root / "out").mkdir()
            (root / "empty").touch()
            (root / "out/data").touch()
            self.assertFalse(terminal.correct(root, case))
            (root / "out/data").write_text("start\n")
            self.assertTrue(terminal.correct(root, case))
            (root / "extra").touch()
            self.assertFalse(terminal.correct(root, case))

    @unittest.skipUnless(os.getenv("VTS_EXECUTION_TEST"), "requires Linux nested user namespaces")
    def test_real_controls(self):
        for case in terminal.cases():
            extractor = os.environ["VTS_EXECUTION_TEST"]
            self.assertEqual(terminal.run(extractor, case["commands"], case), "pass")
            self.assertEqual(terminal.run(extractor, [], case), "wrong_state")
