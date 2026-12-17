import json
from pathlib import Path
import tempfile
import unittest

from continuity import grade
from guard import Exercise
from inventory import alias
from sentinel import unique

ROOT = Path(__file__).parent


class LabTests(unittest.TestCase):
    def test_shared_scenarios(self):
        cases = json.loads((ROOT / "lab/scenarios.json").read_text(), object_pairs_hook=unique)
        self.assertTrue(cases)
        seen = set()
        for case in cases:
            name = alias(case["id"])
            self.assertNotIn(name, seen)
            seen.add(name)
            with self.subTest(case=name):
                self.assertEqual(set(case), {"id", "steps", "expected"})
                self.assertIsInstance(case["steps"], list)
                self.assertTrue(1 <= len(case["steps"]) <= 64)
                session = Exercise(ROOT / "examples/inventory.json", lambda: 0)
                ticket = None
                results = []
                for line in case["steps"]:
                    self.assertIsInstance(line, str)
                    if "$ticket" in line:
                        self.assertIsNotNone(ticket)
                        line = line.replace("$ticket", ticket)
                    result = session.step(line)
                    if result[0] == "pending":
                        ticket = result[2]
                    results.append(result[0])
                self.assertEqual(results, case["expected"])

    def test_paper_exercise(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "orders.csv"
            for first, second, gaps in [
                    ("A01,42,pending", "A02,17,complete", []),
                    ("A01,420,pending", "A02,17,complete", ["restore"]),
                    ("A01,42,pending", "A01,17,complete", ["duplicate_order"]),
                    ("A01,42,pending", "A02,17,pending", ["manual_entry"]),
                    ("A01,42,pending", "", ["record_count_or_format"])]:
                path.write_text(first + "\n" + second)
                self.assertEqual(grade(path), gaps)
