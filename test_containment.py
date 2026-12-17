from contextlib import closing
import ctypes.util
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from containment import Broker, NAMESPACE, exercise


@unittest.skipUnless(shutil.which("ssh-keygen"), "OpenSSH required")
class ContainmentTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.key = Path(tmp.name) / "operator"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", self.key], check=True)
        self.signers = "operator " + self.key.with_suffix(".pub").read_text()
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.now = 0
        self.broker = Broker(self.db, self.signers, lambda: self.now)

    def sign(self, message, namespace=NAMESPACE):
        return subprocess.run(["ssh-keygen", "-Y", "sign", "-n", namespace, "-f", self.key],
                              input=message, capture_output=True, check=True).stdout.decode()

    def unlock(self):
        self.assertTrue(self.broker.activate(self.sign(self.broker.message)))

    def test_scope_and_stop(self):
        b = self.broker
        self.assertEqual(b.request("A01"), "denied_locked")
        self.unlock()
        self.assertEqual(b.request("A02"), "denied_scope")
        self.assertEqual(b.request("A01"), "inserted")
        self.assertEqual(b.request("A01"), "duplicate")
        b.stop()
        self.assertFalse(b.activate(self.sign(b.message)))
        self.assertEqual(b.request("A03"), "denied_stopped")
        self.assertEqual(b.rows(), [("A01", "worker")])

    def test_old_session(self):
        with closing(sqlite3.connect(":memory:")) as db:
            other = Broker(db, self.signers)
            self.assertFalse(other.activate(self.sign(self.broker.message)))

    def test_altered_request(self):
        self.assertFalse(self.broker.activate(self.sign(self.broker.message + b"extra")))

    def test_role(self):
        self.broker.signers = self.signers.replace("operator ", "observer ", 1)
        self.assertFalse(self.broker.activate(self.sign(self.broker.message)))

    def test_namespace(self):
        self.assertFalse(self.broker.activate(self.sign(self.broker.message, "other")))

    def test_expiry(self):
        self.now = 120
        self.assertFalse(self.broker.activate(self.sign(self.broker.message)))

    def test_expiry_after_activation(self):
        self.unlock()
        self.now = 121
        self.assertEqual(self.broker.request("A03"), "denied_expired")
        self.assertEqual(self.broker.rows(), [])

    @unittest.skipUnless(sys.platform == "linux" and ctypes.util.find_library("seccomp"),
                         "Linux and libseccomp required")
    def test_worker(self):
        self.unlock()
        def confirm(prompt):
            self.assertEqual(self.broker.state, "stopped")
            self.assertEqual(self.broker.rows(), [("A01", "worker")])
            return "A02"
        report = exercise(self.broker, confirm)
        self.assertTrue(report["worker_exited"])
        self.assertEqual(report["rows"], [("A01", "worker"), ("A02", "operator")])
        self.assertEqual(json.dumps(report).count("denied_stopped"), 2)


class DashboardTests(unittest.TestCase):
    def test_incident_page(self):
        from dashboard import render
        page = render({"findings": [{"id": "<tag>", "rule": "recovery_conflict"}]},
                      [(1, "time", "CRITICAL")], "abc")
        self.assertIn("&lt;tag&gt;", page)
        self.assertNotIn("<tag>", page)
        self.assertIn("default-src 'none'", page)
        self.assertIn("recovery conflict", page)

    def test_drill_page(self):
        from dashboard import drill
        page = drill({"decisions": [("A03", "denied_stopped")],
                      "rows": [("A02", "operator")], "checkpoint": "abc"})
        self.assertIn("denied_stopped", page)
        self.assertIn("Synthetic orders only", page)
        self.assertNotIn("<script", page)
