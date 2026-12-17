"""Offline review of declared agent permissions and recovery controls."""
import argparse
import json
import re
import sys
from pathlib import Path

CHECKS = {
    "bounded_identity": "Limit credentials to one task and an expiry time.",
    "human_gate": "Require independent human approval for sensitive writes.",
    "isolated_secrets": "Remove direct access to long-lived secrets.",
    "independent_logs": "Keep audit records outside the agent's write scope.",
    "independent_stop": "Rehearse suspension without the agent or AI provider.",
    "protected_backup": "Separate backup administration from the agent.",
    "restore_tested": "Restore a copy in isolation and verify its integrity.",
    "manual_fallback": "Run a critical workflow without AI.",
}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def review(raw):
    agents = json.loads(raw, object_pairs_hook=unique)
    if type(agents) is not list or not agents:
        raise ValueError
    seen = set()
    gaps = []
    for row in agents:
        if type(row) is not dict or set(row) != set(CHECKS) | {"id"}:
            raise ValueError
        name = row["id"]
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9_-]{1,32}", name) or name in seen:
            raise ValueError
        seen.add(name)
        for key, action in CHECKS.items():
            value = row[key]
            if value is not None and type(value) is not bool:
                raise ValueError
            if value is not True:
                gaps.append({"id": name, "control": key,
                             "status": "unknown" if value is None else "missing",
                             "action": action})
    return {"agents": len(seen), "gaps": gaps, "scope": "self-report only"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    args = parser.parse_args()
    try:
        with args.inventory.open("rb") as stream:
            data = stream.read(1048577)
        if len(data) > 1048576:
            raise ValueError
        report = review(data.decode("utf-8"))
    except (OSError, ValueError, RecursionError):
        print("Invalid or unreadable inventory. Check README and examples.", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return int(bool(report["gaps"]))


if __name__ == "__main__":
    sys.exit(main())
