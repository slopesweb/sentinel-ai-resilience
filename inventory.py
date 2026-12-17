"""Strict S001 inventory validation and offline comparison."""

import re

ALIAS = re.compile(r"[a-z0-9_-]{1,32}")
ENVIRONMENTS = ("dev", "test", "staging", "prod")
KINDS = ("repo", "database", "service", "host", "identity", "secret", "audit", "backup")
ACTIONS = ("read", "write", "delete", "execute", "admin")


def alias(value):
    if not isinstance(value, str) or not ALIAS.fullmatch(value):
        raise ValueError
    return value


def grants(items):
    if type(items) is not list:
        raise ValueError
    result = set()
    for item in items:
        if not isinstance(item, str) or item in result:
            raise ValueError
        env, kind, resource, action = item.split(":")
        alias(resource)
        if env not in ENVIRONMENTS or kind not in KINDS or action not in ACTIONS:
            raise ValueError
        result.add(item)
    return result


def validate(doc, checks):
    if type(doc) is not dict or set(doc) != {"version", "agents"}:
        raise ValueError
    if type(doc["version"]) is not int or doc["version"] != 1:
        raise ValueError
    if type(doc["agents"]) is not list or not doc["agents"]:
        raise ValueError
    agents = {}
    for row in doc["agents"]:
        if type(row) is not dict or set(row) != {"id", "owner", "controls", "granted", "approved"}:
            raise ValueError
        name = alias(row["id"])
        alias(row["owner"])
        controls = row["controls"]
        if name in agents or type(controls) is not dict or set(controls) != set(checks):
            raise ValueError
        if any(v is not None and type(v) is not bool for v in controls.values()):
            raise ValueError
        agents[name] = dict(row, approved=grants(row["approved"]),
                            granted=None if row["granted"] is None else grants(row["granted"]))
    return agents


def findings(row):
    if row["granted"] is None:
        yield {"rule": "unknown_grants", "action": "Verify access with the resource owner."}
        return
    for grant in sorted(row["granted"]):
        env, kind, _, action = grant.split(":")
        rules = {}
        if grant not in row["approved"]:
            rules["unapproved"] = "Remove excess access or obtain independent review."
        if action == "admin":
            rules["admin"] = "Replace administrative access with scoped actions."
        if kind in ("audit", "backup") and action != "read":
            rules["recovery_conflict"] = "Separate audit and recovery authority."
        if kind == "secret":
            rules["secret_access"] = "Review secret access and prefer brokered credentials."
        if env == "prod" and action != "read" and row["controls"]["human_gate"] is not True:
            rules["ungated_production"] = "Verify independent approval before production changes."
        for rule, advice in rules.items():
            yield {"rule": rule, "grant": grant, "action": advice}


def changes(before, after):
    for name in sorted(before.keys() | after.keys()):
        if name not in after:
            yield {"id": name, "change": "agent_removed"}
            continue
        new = after[name]
        if name not in before:
            yield {"id": name, "change": "agent_added"}
            continue
        old = before[name]
        if new["owner"] != old["owner"]:
            yield {"id": name, "change": "owner_changed", "from": old["owner"], "to": new["owner"]}
        for field in ("granted", "approved"):
            left, right = old[field], new[field]
            if left is None or right is None:
                if left != right:
                    yield {"id": name, "change": "grants_unknown" if right is None else "grants_known"}
                continue
            for suffix, delta in (("added", right - left), ("removed", left - right)):
                for grant in sorted(delta):
                    yield {"id": name, "change": field + "_" + suffix, "grant": grant}
        for key in sorted(new["controls"]):
            left, right = old["controls"][key], new["controls"][key]
            if left != right:
                yield {"id": name, "change": "control_changed", "control": key,
                       "from": left, "to": right}


def assess(doc, checks, previous=None):
    agents = validate(doc, checks)
    gaps, issues, inventory = [], [], []
    for name, row in sorted(agents.items()):
        actual = row["granted"]
        inventory.append({"id": name, "owner": row["owner"],
                          "granted": None if actual is None else sorted(actual),
                          "approved": sorted(row["approved"])})
        for key, advice in checks.items():
            value = row["controls"][key]
            if value is not True:
                gaps.append({"id": name, "control": key,
                             "status": "unknown" if value is None else "missing", "action": advice})
        issues.extend(dict(issue, id=name) for issue in findings(row))
    report = {"scope": "self-report only", "agents": len(agents), "inventory": inventory,
              "gaps": gaps, "findings": issues}
    if previous is not None:
        report["changes"] = list(changes(validate(previous, checks), agents))
    return report
