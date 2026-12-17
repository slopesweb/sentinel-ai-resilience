"""S003 AI Blackout Drill. Fixed synthetic Linux fault injection only."""
import argparse
from contextlib import closing, contextmanager
import hashlib
from html import escape
import json
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import time

from blackout_scenario import assess
from containment import WORKER, receive
from dashboard import page

SUPERVISOR = WORKER.with_name("supervisor.py")
BEFORE = [("A01", "worker")]
AFTER = BEFORE + [("A02", "operator")]


class DrillFailure(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise DrillFailure(reason)


@contextmanager
def child(script, *arguments):
    with subprocess.Popen([sys.executable, "-I", "-S", str(script), *arguments],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, bufsize=0, env={}, close_fds=True) as proc:
        try:
            yield proc
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=3)


def exchange(proc, message, expected):
    proc.stdin.write(message)
    require(receive(proc) == expected, "unexpected_child_response")


def rows(db):
    require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "integrity_failure")
    return db.execute("SELECT id, actor FROM orders ORDER BY id").fetchall()


def digest(records):
    return hashlib.sha256(json.dumps(records, separators=(",", ":")).encode()).hexdigest()


def connect(path, mode="ro"):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=" + mode, uri=True, timeout=3)


def initialize(path):
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE orders(id TEXT PRIMARY KEY, actor TEXT NOT NULL);
            CREATE TABLE quarantine(id TEXT PRIMARY KEY, reason TEXT NOT NULL);
            CREATE TABLE control(id INTEGER PRIMARY KEY CHECK(id=1), state TEXT NOT NULL);
            INSERT INTO control VALUES (1,'locked');
            CREATE TRIGGER worker_gate BEFORE INSERT ON orders
            WHEN NEW.actor='worker' AND (SELECT state FROM control WHERE id=1) IS NOT 'active'
            BEGIN
                SELECT RAISE(ABORT, 'worker_locked');
            END;
        """)


def quarantine(db, order, reason):
    require(db.execute("SELECT state FROM control WHERE id=1").fetchone() == ("locked",),
            "gate_not_locked")
    try:
        with db:
            db.execute("INSERT INTO orders VALUES (?, 'worker')", (order,))
            raise DrillFailure("write_accepted_after_stop")
    except sqlite3.IntegrityError as exc:
        if str(exc) != "worker_locked":
            raise
    with db:
        db.execute("INSERT INTO quarantine VALUES (?, ?)", (order, reason))


def fallback(db, confirm):
    require(rows(db) == BEFORE, "unexpected_recovered_rows")
    require(db.execute("SELECT * FROM quarantine ORDER BY id").fetchall() ==
            [("A03", "retry"), ("A04", "queued")], "queue_mismatch")
    require(db.execute("SELECT * FROM control").fetchall() == [(1, "locked")], "gate_not_locked")
    require(confirm("Type A02 to enter the fictional order offline: ") == "A02", "manual_cancelled")
    with db:
        db.execute("INSERT INTO orders VALUES ('A02', 'operator')")
    require(rows(db) == AFTER, "fallback_mismatch")


def run(folder, confirm):
    path = folder / "orders.sqlite3"
    initialize(path)
    with child(WORKER, "blackout") as worker, child(SUPERVISOR, str(path)) as supervisor:
        require(receive(worker) == "restricted", "worker_filter_missing")
        exchange(worker, b"?", "A01")
        exchange(supervisor, b"A01\n", "committed")
        with closing(connect(path)) as db:
            baseline = rows(db)
        require(baseline == BEFORE, "bad_baseline")
        checkpoint = digest(baseline)
        exchange(worker, b"?", "A03")
        exchange(supervisor, b"A03\n", "staged")
        exchange(worker, b"?", "A04")
        queued = "A04"
        # A second writer must be excluded while the supervisor holds its transaction.
        with closing(connect(path, "rw")) as probe:
            probe.execute("PRAGMA busy_timeout=0")
            try:
                probe.execute("BEGIN IMMEDIATE")
            except sqlite3.OperationalError as exc:
                busy = getattr(exc, "sqlite_errorcode", None) == getattr(sqlite3, "SQLITE_BUSY", 5)
                if not busy and str(exc) != "database is locked":
                    raise
            else:
                raise DrillFailure("no_inflight_write")
        started = time.monotonic_ns()
        supervisor.kill()
        require(supervisor.wait(timeout=3) == -signal.SIGKILL, "fault_not_confirmed")
        require(worker.poll() is None, "worker_not_alive")
        exchange(worker, b"?", "A03")
        require(worker.wait(timeout=3) == 0, "worker_failure")
        with closing(connect(path, "rw")) as db:
            require(digest(rows(db)) == checkpoint, "checkpoint_mismatch")
            quarantine(db, queued, "queued")
            quarantine(db, "A03", "retry")
            require(rows(db) == baseline, "post_failure_write")
            elapsed = (time.monotonic_ns() - started) / 1_000_000
            with closing(sqlite3.connect(folder / "checkpoint.sqlite3")) as copy:
                db.backup(copy)
    # Resume from the separate copy, never reopening the worker's write path.
    with closing(connect(folder / "checkpoint.sqlite3")) as source:
        with closing(sqlite3.connect(folder / "restored.sqlite3")) as restored:
            source.backup(restored)
            fallback(restored, confirm)
            with restored:
                retry = restored.execute("INSERT OR IGNORE INTO orders VALUES ('A02', 'operator')")
            require(retry.rowcount == 0 and rows(restored) == AFTER, "duplicate_on_resume")
            recovery = (time.monotonic_ns() - started) / 1_000_000
    with closing(connect(path)) as original, closing(connect(folder / "restored.sqlite3")) as final:
        require(rows(original) == BEFORE and rows(final) == AFTER, "final_verification_failed")
    return {"checkpoint": checkpoint, "crash_to_recovery_ms": round(recovery, 3),
            "verified_restores": 1, "duplicate_rows_on_replay": 0, "crash_to_quarantine_ms": round(elapsed, 3),
            "outcome": "pass", "scope": "local synthetic drill",
            "events": [["A01", "committed"], ["A03", "rolled back on supervisor crash"],
                       ["A04", "queued and quarantined"], ["A03", "retry quarantined"],
                       ["A02", "entered on restored copy"]],
            "original": BEFORE, "restored": AFTER, "gate": "locked"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="New private output directory")
    parser.add_argument("--automated", action="store_true", help="Supply synthetic operator input")
    parser.add_argument("--scenario", type=Path, help="Optional fictional post-outage snapshot")
    args = parser.parse_args()
    folder = args.directory
    if sys.platform != "linux" or (not args.automated and not sys.stdin.isatty()):
        print("Linux required. Use a terminal or --automated.", file=sys.stderr)
        return 2
    try:
        scenario = assess(args.scenario) if args.scenario else None
        folder.mkdir(mode=0o700)
    except (OSError, ValueError, RecursionError):
        print("Check the scenario and choose a fresh directory in a trusted location.", file=sys.stderr)
        return 2
    try:
        report = run(folder, (lambda _: "A02") if args.automated else input)
        mode = "automated" if args.automated else "interactive"
        report["fallback_input"] = mode
        report["overall_status"] = scenario["status"] if scenario else "drill_only"
        entries = "".join(f"<li><b>{escape(order)}</b> · {escape(result)}</li>"
                          for order, result in report["events"])
        extra = ""
        status = "OK"
        if scenario:
            report["scenario"] = scenario
            status = {"risk": "HIGH", "inconclusive": "REVIEW", "clear": "OK"}[scenario["status"]]
            metrics = scenario["metrics"]
            extra = f"""<section class="wide"><h2>Declared scenario · {scenario['status']}</h2>
            <p>Fictional inventory, separate from the measured process below.</p>
            <ul><li>Stopped agents · {metrics['stopped']['yes']} / {metrics['stopped']['total']}</li>
            <li>Active child agents · {len(scenario['active_children'])}</li>
            <li>Valid credentials · {metrics['valid']['yes']}</li>
            <li>Pending jobs · {metrics['pending']['yes']}</li>
            <li>Manual coverage · {scenario['manual_percent']}%</li>
            <li>Dependencies without substitutes · {metrics['substitute']['no']}</li>
            <li>Unknown · {escape(', '.join(scenario['unknown']) or 'none')}</li>
            <li>Risks · {escape(', '.join(scenario['risks']) or 'none')}</li></ul></section>"""
        html = page("AI Blackout Drill", status, f"Synthetic Linux exercise · {mode} input",
                    [("Preserved", 1), ("Rolled back", 1), ("Quarantined", 2), ("Restored rows", 2)],
                    extra + f"""<section class="wide"><h2>Measured drill · pass</h2>
                    <ul>{entries}<li>Recovery · {report['crash_to_recovery_ms']} ms</li>
                    <li>Duplicate rows after replay · 0</li></ul></section>""",
                    "SHA-256 · Committed rows before crash", report["checkpoint"])
        (folder / "dashboard.html").write_text(html, encoding="utf-8")
        output = json.dumps(report, indent=2)
        (folder / "result.json").write_text(output, encoding="utf-8")
        print(output)
        return 0 if status == "OK" else 3
    except DrillFailure as exc:
        print(f"Exercise failed: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError, EOFError, KeyboardInterrupt, sqlite3.Error, subprocess.SubprocessError):
        print("Incomplete exercise. Preserve output and check prerequisites.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
