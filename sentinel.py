"""Offline review of declared agent permissions and recovery controls."""
import argparse
import json
import sys
from pathlib import Path

from inventory import assess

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


def read_file(path):
    with path.open("rb") as stream:
        data = stream.read(1048577)
    if len(data) > 1048576:
        raise ValueError
    return data.decode("utf-8")


def review(raw, previous=None):
    agents = json.loads(raw, object_pairs_hook=unique)
    if previous is not None:
        prior = json.loads(previous, object_pairs_hook=unique)
        if type(prior) is not dict:
            raise ValueError
        return assess(agents, CHECKS, prior)
    if type(agents) is dict:
        return assess(agents, CHECKS)
    if type(agents) is not list:
        raise ValueError
    rows = []
    for row in agents:
        if type(row) is not dict or "id" not in row:
            raise ValueError
        rows.append(dict(id=row["id"], owner="legacy", granted=[], approved=[],
                         controls={k: v for k, v in row.items() if k != "id"}))
    result = assess({"version": 1, "agents": rows}, CHECKS)
    order = {row["id"]: i for i, row in enumerate(rows)}
    result["gaps"].sort(key=lambda gap: order[gap["id"]])
    return {k: result[k] for k in ("agents", "gaps", "scope")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("--previous", type=Path, help="Compare with a previous v1 inventory")
    args = parser.parse_args()
    try:
        report = review(read_file(args.inventory), read_file(args.previous) if args.previous else None)
    except (OSError, ValueError, RecursionError):
        print("Invalid or unreadable inventory. Check README and examples.", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return int(any(report.get(k) for k in ("gaps", "findings", "changes")))


if __name__ == "__main__":
    sys.exit(main())
