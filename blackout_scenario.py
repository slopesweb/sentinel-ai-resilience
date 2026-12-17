"""Validate synthetic post-outage declarations and expose residual risks."""
import json

from inventory import alias
from sentinel import read_file, unique

FIELDS = {
    "agents": ("stopped", "parent"),
    "credentials": ("valid", "agent"),
    "jobs": ("pending", "agent"),
    "processes": ("manual", None),
    "dependencies": ("substitute", None),
}


def assess(path):
    doc = json.loads(read_file(path), object_pairs_hook=unique)
    if (type(doc) is not dict or set(doc) != set(FIELDS) | {"version"}
            or type(doc["version"]) is not int or doc["version"] != 1):
        raise ValueError
    parents = {}
    risks, unknown, metrics = [], [], {}
    for group, (flag, link) in FIELDS.items():
        records = doc[group]
        if type(records) is not list or not records or len(records) > 1000:
            raise ValueError
        seen = set()
        counts = {"total": len(records), "yes": 0, "no": 0, "unknown": 0}
        for item in records:
            keys = {"id", flag} | ({link} if link else set())
            if type(item) is not dict or set(item) != keys:
                raise ValueError
            name = alias(item["id"])
            if name in seen:
                raise ValueError
            seen.add(name)
            if link == "parent":
                parents[name] = None if item[link] is None else alias(item[link])
            elif link and alias(item[link]) not in parents:
                raise ValueError
            value = item[flag]
            key = f"{group}/{name}/{flag}"
            if value is None:
                counts["unknown"] += 1
                unknown.append(key)
            elif type(value) is bool:
                counts["yes" if value else "no"] += 1
                if value == (flag in ("valid", "pending")):
                    risks.append(key)
            else:
                raise ValueError
        metrics[flag] = counts
    for name in parents:
        visited = set()
        while name is not None:
            if name in visited or name not in parents:
                raise ValueError
            visited.add(name)
            name = parents[name]
    manual = metrics["manual"]
    return {"scope": "declared synthetic snapshot only", "metrics": metrics,
            "manual_percent": round(100 * manual["yes"] / manual["total"], 1),
            "active_children": sorted(a["id"] for a in doc["agents"]
                                      if a["parent"] and a["stopped"] is False),
            "risks": sorted(risks), "unknown": sorted(unknown),
            "status": "risk" if risks else "inconclusive" if unknown else "clear"}
