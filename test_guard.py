import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from guard import Exercise

BASE = Path(__file__).parent / "examples/inventory.json"
WRITE = "request builder dev:repo:demo:write"
READ = "request reviewer test:service:demo:read"


class GuardTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "input.json"
        self.path.write_bytes(BASE.read_bytes())
        self.now = 0
        self.session = Exercise(self.path, lambda: self.now)
        self.step = self.session.step
        self.assertEqual(self.step(READ), ("deny", "stopped"))
        self.assertEqual(self.step("resume")[0], "ready")

    def ticket(self):
        result = self.step(WRITE)
        self.assertEqual(result[0], "pending")
        return result[2]

    def modify(self, **fields):
        doc = json.loads(BASE.read_bytes())
        doc["agents"][0].update(fields)
        self.path.write_text(json.dumps(doc))

    def test_scoped_read(self):
        self.assertEqual(self.step(READ), ("allow", "scoped_read"))
        self.assertEqual(self.step(READ.replace("test:", "prod:"))[0], "deny")
        self.assertEqual(self.step(READ.replace("reviewer", "other"))[0], "deny")

    def test_single_use(self):
        cmd = "approve " + self.ticket()
        self.assertEqual(self.step(cmd), ("allow", "operator_approved", "builder", "dev:repo:demo:write"))
        self.assertEqual(self.step(cmd)[0], "deny")

    def test_reject(self):
        ticket = self.ticket()
        self.assertEqual(self.step("reject " + ticket)[1], "operator_rejected")
        self.assertEqual(self.step("approve " + ticket)[0], "deny")

    def test_deadline(self):
        ticket = self.ticket()
        self.now = 60
        self.assertEqual(self.step("approve " + ticket)[0], "deny")

    def test_stop(self):
        tickets = [self.ticket(), self.ticket()]
        self.step("stop")
        self.assertEqual(self.step(READ)[0], "deny")
        self.step("resume")
        for ticket in tickets:
            self.assertEqual(self.step("approve " + ticket)[0], "deny")
        self.assertEqual(Exercise(self.path).step(READ)[0], "deny")

    def test_change(self):
        ticket = self.ticket()
        self.modify(owner="other")
        self.assertEqual(self.step("approve " + ticket), ("stopped", "inventory_changed"))

    def test_protected(self):
        for grant in ("dev:repo:a:admin", "test:identity:a:read", "prod:backup:a:delete",
                      "dev:audit:a:write", "dev:secret:a:read"):
            self.modify(granted=[grant], approved=[grant])
            self.assertEqual(self.step("request builder " + grant)[1], "protected_authority")

    def test_prod_read(self):
        grant = "prod:repo:a:read"
        self.modify(granted=[grant], approved=[grant])
        self.assertEqual(self.step("request builder " + grant)[0], "pending")

    def test_missing_access(self):
        self.modify(granted=None)
        self.assertEqual(self.step(WRITE)[1], "unknown_access")
        self.modify(approved=[])
        self.assertEqual(self.step(WRITE)[1], "outside_scope")

    def test_unverified(self):
        controls = json.loads(BASE.read_bytes())["agents"][0]["controls"]
        for answer in (False, None):
            controls["human_gate"] = answer
            self.modify(controls=controls)
            self.assertEqual(self.step(WRITE)[1], "unverified_control")

    def test_invalid(self):
        self.assertEqual(self.step("request builder *")[0], "stopped")
        self.path.write_text("null")
        self.assertEqual(self.step("resume")[0], "stopped")

    def test_queue(self):
        for _ in range(32):
            self.ticket()
        self.assertEqual(self.step(WRITE)[1], "queue_full")
