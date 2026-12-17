import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from monitor import evaluate, snapshot

ROOT = Path(__file__).parent
BASE = ROOT / "examples/inventory.json"
DRIFT = ROOT / "examples/drift.json"


class MonitorTests(unittest.TestCase):
    def cli(self, command, *args, code=0):
        result = subprocess.run([sys.executable, ROOT / "monitor.py", command, self.state, *args],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, code, result.stderr)
        return result

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name) / "state"
        self.source = Path(tmp.name) / "current.json"
        self.db = self.state / "events.sqlite3"
        self.cli("init")

    def test_integrity(self):
        self.cli("verify", code=2)
        result = self.cli("once", BASE)
        head = json.loads(result.stdout)["head"]
        self.cli("verify", "--head", head)
        self.cli("verify", "--head", "wrong", code=2)
        self.cli("init", code=2)
        self.cli("verify", "--head", head)

    def test_edit(self):
        self.cli("once", BASE)
        with sqlite3.connect(self.db) as db:
            db.execute("UPDATE events SET level='HIGH'")
        self.cli("verify", code=2)
        self.cli("once", DRIFT, code=2)

    def test_truncation(self):
        self.cli("once", BASE)
        self.cli("once", DRIFT, code=1)
        with sqlite3.connect(self.db) as db:
            db.execute("DELETE FROM events WHERE seq=2")
        self.cli("verify", code=2)

    def test_recovery(self):
        self.cli("once", BASE)
        self.assertIn("HIGH", self.cli("once", self.source, code=1).stderr)
        self.source.write_text("hidden-content")
        self.assertEqual(self.cli("once", self.source, code=1).stderr, "")
        dashboard = self.state / "dashboard.html"
        self.assertIn("Visibility lost", dashboard.read_text())
        self.assertNotIn("hidden-content", dashboard.read_text())
        self.assertIn("CRITICAL", self.cli("once", DRIFT, code=1).stderr)
        self.assertIn("granted_added", dashboard.read_text())
        self.assertEqual(json.loads(self.cli("verify").stdout)["events"], 3)

    def test_dedup(self):
        data = json.loads(BASE.read_text())
        data["agents"].reverse()
        self.source.write_text(json.dumps(data))
        self.cli("once", BASE)
        self.assertEqual(self.cli("once", self.source).stdout, "")
        self.assertEqual(json.loads(self.cli("verify").stdout)["events"], 1)

    def test_severity(self):
        data = json.loads(BASE.read_text())
        data["agents"][0]["controls"]["manual_fallback"] = None
        self.assertEqual(evaluate(json.dumps(data), None)[0], "REVIEW")
        data["agents"][0]["granted"] = None
        self.assertEqual(evaluate(json.dumps(data), None)[0], "HIGH")

    def test_invalid(self):
        for raw in ("null", "[]", '{"agents":[1]}', '{"agents":[],"agents":[]}', "1e9999"):
            self.source.write_text(raw)
            self.assertIsNone(snapshot(self.source))
        self.cli("once", self.db, code=2)
        self.cli("watch", BASE, "--interval", "0", code=2)

    def test_watch(self):
        self.source.write_bytes(BASE.read_bytes())
        def tick(seconds):
            if self.source.read_bytes() == DRIFT.read_bytes():
                raise KeyboardInterrupt
            self.source.write_bytes(DRIFT.read_bytes())
        with patch("monitor.time.sleep", tick), patch("sys.argv", [
                "monitor.py", "watch", str(self.state), str(self.source)]), \
                patch("sys.stdout"), patch("sys.stderr"):
            from monitor import main
            self.assertEqual(main(), 0)
        self.assertEqual(json.loads(self.cli("verify").stdout)["events"], 2)
