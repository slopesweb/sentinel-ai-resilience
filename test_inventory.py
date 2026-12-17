import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from sentinel import review

ROOT = Path(__file__).parent
BASE = (ROOT / "examples/inventory.json").read_text()
DRIFT = (ROOT / "examples/drift.json").read_text()


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads(BASE)
        self.agent = self.doc["agents"][0]

    def compare(self):
        return review(json.dumps(self.doc), BASE)

    def test_scenario(self):
        result = review(DRIFT, BASE)
        self.assertEqual([i["rule"] for i in result["findings"]],
                         ["unapproved", "recovery_conflict", "ungated_production"])
        self.assertEqual(result["gaps"][0]["status"], "unknown")
        self.assertEqual([i["change"] for i in result["changes"]],
                         ["granted_added", "control_changed"])

    def test_reordering(self):
        self.doc["agents"].reverse()
        self.assertEqual(self.compare(), review(BASE, BASE))
        self.assertEqual(self.compare()["changes"], [])

    def test_high_risk_even_if_approved(self):
        grants = ["prod:secret:id:read", "dev:audit:log:admin"]
        self.agent.update(granted=grants, approved=grants)
        self.assertEqual({i["rule"] for i in self.compare()["findings"]},
                         {"secret_access", "admin", "recovery_conflict"})

    def test_exact_scope(self):
        self.agent["granted"] = ["prod:repo:demo:write", "dev:repo:demo:read",
                                 "dev:repo:other:write", "dev:service:demo:write"]
        self.assertEqual([i["rule"] for i in self.compare()["findings"]], ["unapproved"] * 4)

    def test_unknown_is_not_revoked(self):
        self.agent["granted"] = None
        self.assertEqual(self.compare()["findings"][0]["rule"], "unknown_grants")
        self.assertEqual(self.compare()["changes"], [{"id": "builder", "change": "grants_unknown"}])
        self.assertEqual(review(BASE, json.dumps(self.doc))["changes"][0]["change"], "grants_known")

    def test_owner_and_removal(self):
        self.agent.update(owner="team-b", approved=[], granted=[])
        self.doc["agents"][1]["id"] = "new"
        self.assertEqual({c["change"] for c in self.compare()["changes"]},
                         {"owner_changed", "agent_removed", "agent_added",
                          "approved_removed", "granted_removed"})

    def test_new_approval(self):
        self.agent["approved"].append("dev:repo:demo:read")
        self.assertEqual(self.compare()["changes"][0]["change"], "approved_added")

    def test_invalid_grants(self):
        for bad in (1, {}, "read", [None], ["prod:repo:*:read"], ["all:repo:demo:read"],
                    ["prod:other:demo:read"], ["dev:repo:demo:*"], ["dev:repo:demo:read"]*2):
            for key in ("approved", "granted"):
                with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                    self.agent[key] = bad
                    self.compare()
                self.agent[key] = []

    def test_strict_format(self):
        for bad in (dict(self.doc, version=True), dict(self.doc, version=2),
                    dict(self.doc, agents=[]), dict(self.doc, token="hidden"),
                    dict(self.doc, agents=[self.agent]*2)):
            with self.assertRaises(ValueError):
                review(json.dumps(bad))
        for patch in (dict(controls={}), dict(owner="bad name"), dict(approved=None),
                      dict(controls=dict(self.agent["controls"], human_gate=1)), dict(extra=True)):
            with self.assertRaises(ValueError):
                review(json.dumps(dict(version=1, agents=[dict(self.agent, **patch)])))

    def test_previous_validation(self):
        for previous in ("null", "[]", BASE.replace('"version":', '"version":1,"version":')):
            with self.assertRaises(ValueError):
                review(BASE, previous)

    def test_cli_status_and_privacy(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "input.json"
            for content, code in [(BASE.encode(), 0), (DRIFT.encode(), 1),
                                  (b"private-value", 2), (b"\xff", 2),
                                  (BASE.encode() + b" " * 1048576, 2),
                                  (b"[" * 5000, 2)]:
                path.write_bytes(content)
                run = subprocess.run([sys.executable, "sentinel.py", str(path),
                                      "--previous", "examples/inventory.json"],
                                     cwd=ROOT, capture_output=True)
                self.assertEqual(run.returncode, code)
                self.assertNotIn(b"private-value", run.stderr)
                if code == 2:
                    self.assertFalse(run.stdout)

    def test_change_only_exit(self):
        run = subprocess.run([sys.executable, "sentinel.py", "examples/inventory.json",
                              "--previous", "examples/drift.json"], cwd=ROOT, capture_output=True)
        self.assertEqual(run.returncode, 1)
        result = json.loads(run.stdout)
        self.assertFalse(result["gaps"] or result["findings"])
        self.assertTrue(result["changes"])
