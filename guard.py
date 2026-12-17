"""Interactive tabletop simulator. Decisions never execute an action."""
import json
import secrets
import sys
import time
from pathlib import Path

from inventory import alias, grants, validate
from sentinel import CHECKS, read_file, unique


def policy(agents, name, grant):
    alias(name)
    grants([grant])
    row = agents.get(name)
    if row is None:
        return "deny", "unknown_agent"
    if row["granted"] is None:
        return "deny", "unknown_access"
    if grant not in row["granted"] or grant not in row["approved"]:
        return "deny", "outside_scope"
    env, kind, _, action = grant.split(":")
    if kind in ("secret", "identity", "backup", "audit") or action == "admin":
        return "deny", "protected_authority"
    if not all(row["controls"].values()):
        return "deny", "unverified_control"
    if env == "prod" or action != "read":
        return "pending", "operator_required"
    return "allow", "scoped_read"


class Exercise:
    def __init__(self, path, clock=time.monotonic):
        self.path = path
        self.clock = clock
        self.pending = {}
        self.stopped = True

    def inventory(self):
        raw = read_file(self.path)
        return raw, validate(json.loads(raw, object_pairs_hook=unique), CHECKS)

    def stop(self, reason):
        self.pending.clear()
        self.stopped = True
        return "stopped", reason

    def step(self, line):
        try:
            return self.command(line.split())
        except (ValueError, OSError, RecursionError):
            return self.stop("invalid_input_or_inventory")

    def command(self, parts):
        if parts == ["stop"]:
            return self.stop("operator_stop")
        if parts == ["resume"]:
            self.inventory()
            self.pending.clear()
            self.stopped = False
            return "ready", "operator_resume"
        if self.stopped:
            return "deny", "stopped"
        now = self.clock()
        self.pending = {k: v for k, v in self.pending.items() if now < v[0]}
        if len(parts) == 3 and parts[0] == "request":
            _, name, grant = parts
            raw, agents = self.inventory()
            result = policy(agents, name, grant)
            if result[0] == "pending":
                if len(self.pending) >= 32:
                    return "deny", "queue_full"
                ticket = secrets.token_hex(8)
                self.pending[ticket] = (now + 60, raw, name, grant)
                return (*result, ticket, name, grant)
            return result
        if len(parts) == 2 and parts[0] in ("approve", "reject"):
            item = self.pending.pop(parts[1], None)
            if item is None:
                return "deny", "invalid_or_expired_ticket"
            deadline, original, name, grant = item
            if parts[0] == "reject":
                return "deny", "operator_rejected"
            raw, agents = self.inventory()
            if raw != original or policy(agents, name, grant)[0] != "pending":
                return self.stop("inventory_changed")
            if self.clock() >= deadline:
                return "deny", "expired_ticket"
            return "allow", "operator_approved", name, grant
        raise ValueError


def main():
    if len(sys.argv) != 2 or not sys.stdin.isatty():
        print("Use an interactive terminal: python3 guard.py INVENTORY", file=sys.stderr)
        return 2
    session = Exercise(Path(sys.argv[1]))
    print("SIMULATION ONLY | STOPPED | resume, request AGENT GRANT, approve TICKET, reject TICKET, stop, quit")
    try:
        while True:
            line = input("simulation> ")
            if line.strip() == "quit":
                break
            print(*session.step(line))
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        session.stop("exit")
    return 0


if __name__ == "__main__":
    sys.exit(main())
