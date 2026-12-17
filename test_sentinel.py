import json
import subprocess
import sys
import unittest
from pathlib import Path

from sentinel import CHECKS, review


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(id="demo", **dict.fromkeys(CHECKS, True))

    def test_each_control(self):
        for key in CHECKS:
            for answer, status in [(False, "missing"), (None, "unknown")]:
                result = review(json.dumps([dict(self.row, **{key: answer})]))
                self.assertEqual([(g["control"], g["status"]) for g in result["gaps"]],
                                 [(key, status)])

    def test_multiple(self):
        rows = [self.row, dict(self.row, id="second", human_gate=None)]
        self.assertEqual(review(json.dumps(rows))["gaps"][0]["id"], "second")

    def test_invalid(self):
        for rows in ([], {}, [self.row]*2, [{}], [dict(self.row, extra=True)],
                     [dict(self.row, id="bad\n")], [dict(self.row, human_gate=1)],
                     [dict(self.row, human_gate="true")]):
            with self.assertRaises(ValueError):
                review(json.dumps(rows))

    def test_duplicate_key(self):
        with self.assertRaises(ValueError):
            review('[{"id":"old",' + json.dumps(self.row)[1:] + ']')

    def test_cli(self):
        for path, code in [("examples/baseline.json", 0), ("examples/exposed.json", 1),
                           ("LICENSE", 2), ("absent.json", 2)]:
            proc = subprocess.run([sys.executable, "sentinel.py", path],
                                  cwd=Path(__file__).parent, capture_output=True)
            self.assertEqual(proc.returncode, code)
            if code == 2:
                self.assertFalse(proc.stdout)
            else:
                self.assertEqual(len(json.loads(proc.stdout)["gaps"]), 3 * code)
