"""S002 offline inventory monitor. Python 3.10+."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
from contextlib import closing

from dashboard import render
from sentinel import read_file, review, unique

ZERO = "0" * 64


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def snapshot(path):
    try:
        data = json.loads(read_file(path), object_pairs_hook=unique)
        if not isinstance(data, dict):
            return None
        for agent in data["agents"]:
            for field in ("approved", "granted"):
                if isinstance(agent[field], list):
                    agent[field].sort()
        data["agents"].sort(key=lambda row: row["id"])
        raw = encode(data)
        review(raw)
        return raw
    except (KeyError, TypeError, OSError, ValueError, RecursionError):
        return None


def evaluate(raw, previous):
    if raw is None:
        return "HIGH", {"error": "Inventory unavailable or invalid"}
    report = review(raw, previous)
    changes = report.get("changes", [])
    severity = "REVIEW" if changes or report["gaps"] else "OK"
    if report["findings"] or any(c["change"] == "agent_removed" for c in changes):
        severity = "HIGH"
    for item in report["findings"]:
        if item["rule"] in ("recovery_conflict", "ungated_production") or (
            item["rule"] == "unapproved" and item["grant"].startswith("prod:")
        ):
            severity = "CRITICAL"
    return severity, report


def digest(parent, fields):
    return hashlib.sha256(encode([parent, *fields]).encode()).hexdigest()


def verify(db, anchor=None):
    head, count, previous, last = ZERO, 0, None, None
    for seq, stamp, raw, level, checksum in db.execute("SELECT * FROM events ORDER BY seq"):
        count += 1
        if seq != count or digest(head, [seq, stamp, raw, level]) != checksum:
            raise ValueError
        last = raw
        if raw is not None:
            previous = raw
        head = checksum
    if db.execute("SELECT checksum FROM tip").fetchall() != [(head,)]:
        raise ValueError
    if anchor is not None and (head != anchor or not count):
        raise ValueError
    return count, head, previous, last


def poll(db, source, state):
    raw = snapshot(source)
    with db:
        db.execute("BEGIN IMMEDIATE")
        count, head, previous, last = verify(db)
        changed = count == 0 or raw != last
        if changed:
            level, report = evaluate(raw, previous)
            stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
            fields = [count + 1, stamp, raw, level]
            head = digest(head, fields)
            db.execute("INSERT INTO events VALUES (?, ?, ?, ?, ?)", (*fields, head))
            db.execute("UPDATE tip SET checksum=?", (head,))
        else:
            prior = db.execute("SELECT raw FROM events WHERE raw IS NOT NULL AND seq < ? "
                               "ORDER BY seq DESC LIMIT 1", (count,)).fetchone()
            level, report = evaluate(raw, prior[0] if prior else None)
        history = db.execute("SELECT seq, stamp, level FROM events ORDER BY seq DESC LIMIT 20").fetchall()
    if changed and level != "OK":
        print(f"ALERT {level} event={history[0][0]} see dashboard.html", file=sys.stderr, flush=True)
    html = render(report, history, head)
    with tempfile.NamedTemporaryFile(dir=state, mode="w", encoding="utf-8", delete=False) as out:
        out.write(html)
    os.replace(out.name, state / "dashboard.html")
    if changed:
        print(encode({"event": history[0][0], "level": level, "head": head}), flush=True)
    return int(level != "OK")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init", "once", "watch", "verify"])
    parser.add_argument("state", type=Path, help="Dedicated private state directory")
    parser.add_argument("source", nargs="?", type=Path, help="Path to one v1 inventory")
    parser.add_argument("--interval", type=int, default=30, help="Polling interval in seconds")
    parser.add_argument("--head", help="Expected latest digest for verify")
    args = parser.parse_args()
    if (args.source is not None) != (args.command in ("once", "watch")):
        parser.error("Only once and watch require an inventory")
    if not 1 <= args.interval <= 86400 or (args.head is not None and args.command != "verify"):
        parser.error("Use 1–86400 seconds and reserve --head for verify")
    try:
        state = args.state.resolve()
        path = state / "events.sqlite3"
        if args.command == "init":
            state.mkdir(mode=0o700)
            with closing(sqlite3.connect(path)) as db:
                db.execute("CREATE TABLE events(seq INTEGER PRIMARY KEY, stamp TEXT, raw TEXT, "
                           "level TEXT, checksum TEXT)")
                db.execute("CREATE TABLE tip(checksum TEXT)")
                db.execute("INSERT INTO tip VALUES (?)", (ZERO,))
                db.commit()
            return 0
        if args.source and (args.source.resolve().is_relative_to(state) or
                            (args.source.exists() and not args.source.is_file())):
            raise ValueError
        mode = "ro" if args.command == "verify" else "rw"
        with closing(sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True)) as db:
            if args.command == "verify":
                db.execute("BEGIN")
                count, head, _, _ = verify(db, args.head)
                if not count:
                    raise ValueError
                print(encode({"events": count, "head": head}))
                return 0
            while True:
                result = poll(db, args.source, state)
                if args.command == "once":
                    return result
                time.sleep(args.interval)
    except KeyboardInterrupt:
        return 0
    except (OSError, sqlite3.Error, ValueError, TypeError, RecursionError):
        print("State, integrity or output error. Check paths and preserve evidence.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
