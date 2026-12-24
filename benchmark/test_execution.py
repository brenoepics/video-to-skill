import os
from pathlib import Path
import unittest

import execution as ex


class Execution(unittest.TestCase):
    def test_scorer_demands_complete_state(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            files = {"a": b"original"}
            (root/"a").write_bytes(b"original")
            (root/"result.csv").write_bytes(b"ok")
            self.assertTrue(ex.checked(root, files, lambda data: data == b"ok"))
            (root/"a").write_bytes(b"changed")
            self.assertFalse(ex.checked(root, files, lambda data: True))
            (root/"a").write_bytes(b"original")
            (root/"extra").touch()
            self.assertFalse(ex.checked(root, files, lambda data: True))
            (root/"extra").unlink()
            (root/"result.csv").unlink()
            (root/"result.csv").symlink_to("a")
            self.assertFalse(ex.checked(root, files, lambda data: True))

    def test_refuses_unavailable_sandbox(self):
        with self.assertRaises(OSError):
            ex.execute("/missing/extractor", "pass", {}, lambda data: True)

    @unittest.skipUnless(os.getenv("VTS_EXECUTION_TEST"), "requires Linux nested user namespaces")
    def test_actual_output_and_tampering(self):
        extractor = os.environ["VTS_EXECUTION_TEST"]
        files = {"in.csv": b"v\n42\n", "unrelated": b"keep", "result.csv": b"stale"}
        program = "open('result.csv','wb').write(open('in.csv','rb').read())"
        def run(code):
            return ex.execute(extractor, code, files, lambda d: d == files["in.csv"])
        self.assertEqual(run(program), "pass")
        self.assertEqual(run("pass"), "wrong_state")
        self.assertEqual(run(program + "; open('unrelated','w').close()"), "wrong_state")
        self.assertEqual(run("raise SystemExit(1)"), "runtime_error")

    @unittest.skipUnless(os.getenv("VTS_EXECUTION_TEST"), "requires Linux nested user namespaces")
    def test_swapped_commands_are_rejected_despite_zero_exit(self):
        import re
        from transfer_cases import _demo, _cases, matches

        extractor = os.environ["VTS_EXECUTION_TEST"]
        v1, v2 = (c for c in _cases("", "") if c["id"].endswith("replay"))
        files = {**v1["files"], **v2["files"]}
        for version, case, other in [("v1", v1, v2), ("v2", v2, v1)]:
            code = re.search(r"```python\n(.*?)\n```", _demo(version)["steps"][0]["actions"],
                             re.DOTALL).group(1)
            def check(expected):
                return ex.execute(extractor, code, files, lambda d: matches(d, expected))
            self.assertEqual(check(case["expected"]), "pass")
            self.assertEqual(check(other["expected"]), "wrong_state")
