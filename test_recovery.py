from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from monitor import verify
from recovery import copy_history
import test_monitor
from test_monitor import BASE, DRIFT


class RecoveryTests(unittest.TestCase):
    cli = test_monitor.MonitorTests.cli

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.state = Path(folder.name) / "state"
        self.backup = self.state.parent / "copy"
        self.cli("init")
        self.cli("once", BASE)
        self.cli("once", DRIFT, code=1)
        with closing(sqlite3.connect(self.state / "events.sqlite3")) as db:
            self.head = verify(db)[1]

    def test_round_trip(self):
        copy_history(self.state, self.backup, self.head)
        restored = self.state.parent / "restored"
        self.assertEqual(copy_history(self.backup, restored, self.head), (2, self.head))
        self.state = restored
        self.cli("verify", "--head", self.head)
        self.cli("once", BASE, code=1)
        self.assertTrue((restored / "dashboard.html").exists())

    def test_existing_destination(self):
        self.backup.mkdir()
        marker = self.backup / "events.sqlite3"
        marker.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            copy_history(self.state, self.backup, self.head)
        self.assertEqual(marker.read_bytes(), b"keep")

    def test_wrong_anchor(self):
        with self.assertRaises(ValueError):
            copy_history(self.state, self.backup, "0" * 64)
        self.assertFalse(self.backup.exists())

    def test_corrupt(self):
        with closing(sqlite3.connect(self.state / "events.sqlite3")) as db:
            db.execute("DELETE FROM events WHERE seq=1")
            db.commit()
        with self.assertRaises(ValueError):
            copy_history(self.state, self.backup, self.head)
        self.assertFalse(self.backup.exists())
