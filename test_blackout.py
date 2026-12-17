from contextlib import closing
import ctypes.util
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

import blackout as lab
from blackout_scenario import assess

ROOT = Path(__file__).parent
SAMPLE = ROOT / "examples/blackout.json"


class ScenarioTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "input.json"
        self.doc = json.loads(SAMPLE.read_bytes())

    def check(self):
        self.file.write_text(json.dumps(self.doc))
        return assess(self.file)

    def test_residuals(self):
        result = self.check()
        self.assertEqual(result["metrics"]["stopped"]["yes"], 3)
        self.assertEqual(result["metrics"]["valid"]["yes"], 1)
        self.assertEqual(result["metrics"]["pending"]["yes"], 1)
        self.assertEqual(result["manual_percent"], 33.3)
        self.assertEqual(result["status"], "risk")

    def test_unknown(self):
        for coll, field, answer in [("credentials", "valid", False), ("jobs", "pending", False),
                                    ("processes", "manual", True), ("dependencies", "substitute", True)]:
            for item in self.doc[coll]:
                item[field] = answer
        self.assertEqual(self.check()["status"], "clear")
        self.doc["agents"][0]["stopped"] = None
        self.assertEqual(self.check()["status"], "inconclusive")
        self.doc["agents"][2]["stopped"] = False
        self.assertEqual(self.check()["active_children"], ["followup"])

    def test_relationships(self):
        for parent in ("missing", "followup", "sales"):
            self.doc["agents"][1]["parent"] = parent
            with self.assertRaises(ValueError):
                self.check()

    def test_validation(self):
        for patch in ({"valid": 1}, {"agent": "absent"}, {"id": "calendar"},
                      {"id": "<bad>"}, {"token": "reject"}):
            self.doc = json.loads(SAMPLE.read_bytes())
            self.doc["credentials"][0].update(patch)
            with self.assertRaises(ValueError):
                self.check()

    def test_duplicate_keys(self):
        self.file.write_text(SAMPLE.read_text().replace('"version":', '"version":1,"version":'))
        with self.assertRaises(ValueError):
            assess(self.file)


class LockTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.path = self.folder / "orders.sqlite3"
        lab.initialize(self.path)

    def test_persisted_lock(self):
        with closing(lab.connect(self.path, "rw")) as db:
            with self.assertRaisesRegex(sqlite3.IntegrityError, "worker_locked"):
                db.execute("INSERT INTO orders VALUES ('A03','worker')")

    def test_missing_trigger_does_not_pass(self):
        with closing(lab.connect(self.path, "rw")) as db:
            db.execute("DROP TRIGGER worker_gate")
            with self.assertRaisesRegex(lab.DrillFailure, "write_accepted"):
                lab.quarantine(db, "A03", "retry")
            self.assertEqual(lab.rows(db), [])

    def test_control_not_locked(self):
        with closing(lab.connect(self.path, "rw")) as db:
            db.execute("UPDATE control SET state='active'")
            with self.assertRaisesRegex(lab.DrillFailure, "not_locked"):
                lab.quarantine(db, "A04", "queued")

    def test_bad_restore(self):
        with closing(lab.connect(self.path, "rw")) as db:
            with self.assertRaisesRegex(lab.DrillFailure, "unexpected_recovered"):
                lab.fallback(db, lambda _: "A02")


@unittest.skipUnless(sys.platform == "linux" and ctypes.util.find_library("seccomp"),
                     "Linux and libseccomp required")
class BlackoutTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "run"

    def cli(self, *flags):
        return subprocess.run([sys.executable, ROOT / "blackout.py", self.folder,
                               "--automated", *flags], capture_output=True, timeout=15)

    def test_end_to_end(self):
        proc = self.cli()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["fallback_input"], "automated")
        self.assertGreaterEqual(report["crash_to_recovery_ms"], report["crash_to_quarantine_ms"])
        self.assertEqual(report["duplicate_rows_on_replay"], 0)
        for filename in ("orders", "checkpoint", "restored"):
            with closing(lab.connect(self.folder / (filename + ".sqlite3"))) as db:
                self.assertEqual(lab.rows(db), lab.AFTER if filename == "restored" else lab.BEFORE)
                self.assertEqual(db.execute("SELECT * FROM quarantine ORDER BY id").fetchall(),
                                 [("A03", "retry"), ("A04", "queued")])
                self.assertEqual(db.execute("SELECT state FROM control").fetchone(), ("locked",))
        self.assertEqual(self.cli().returncode, 2)
        self.assertEqual(json.loads((self.folder / "result.json").read_text()), report)

    def test_nonzero_for_risk(self):
        proc = self.cli("--scenario", SAMPLE)
        self.assertEqual(proc.returncode, 3)
        report = json.loads(proc.stdout)
        self.assertEqual(report["overall_status"], "risk")
        self.assertEqual(report["outcome"], "pass")
        self.assertIn("HIGH", (self.folder / "dashboard.html").read_text())

    def test_missing_scenario(self):
        self.assertEqual(self.cli("--scenario", self.folder / "absent").returncode, 2)
        self.assertFalse(self.folder.exists())

    def test_cancel(self):
        self.folder.mkdir()
        with self.assertRaisesRegex(lab.DrillFailure, "manual_cancelled"):
            lab.run(self.folder, lambda _: "cancel")
        with closing(lab.connect(self.folder / "restored.sqlite3")) as db:
            self.assertEqual(lab.rows(db), lab.BEFORE)
