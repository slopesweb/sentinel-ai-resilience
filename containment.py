"""Bounded Linux containment exercise using synthetic orders only."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import secrets
import selectors
import sqlite3
import subprocess
import sys
import tempfile
import time

from sentinel import read_file
from dashboard import drill

NAMESPACE = "sentinel-drill-v1"
WORKER = Path(__file__).resolve().parent / "lab" / "worker.py"


def challenge(nonce):
    return ("Sentinel isolated exercise v1\n"
            "Authorize synthetic inserts A01 and A03 before stop only.\n"
            "No production access. Expires after 120 seconds.\n"
            f"Session {nonce}\n").encode("ascii")


def authenticated(signers, signature, message):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)
        (path / "signers").write_text(signers)
        (path / "signature").write_text(signature)
        check = subprocess.run(["ssh-keygen", "-Y", "verify", "-f", str(path / "signers"),
                                "-I", "operator", "-n", NAMESPACE, "-s", str(path / "signature")],
                               input=message, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               timeout=5)
        return check.returncode == 0


class Broker:
    def __init__(self, db, signers, clock=time.monotonic):
        self.db = db
        self.signers = signers
        self.clock = clock
        self.deadline = clock() + 120
        self.message = challenge(secrets.token_hex(32))
        self.state = "locked"
        self.db.execute("CREATE TABLE orders(id TEXT PRIMARY KEY, actor TEXT)")

    def activate(self, signature):
        if self.state != "locked":
            return False
        self.state = "stopped"
        if not authenticated(self.signers, signature, self.message) or self.clock() >= self.deadline:
            return False
        self.state = "active"
        return True

    def stop(self):
        self.state = "stopped"

    def request(self, order):
        if self.state != "active":
            return "denied_stopped" if self.state == "stopped" else "denied_locked"
        if self.clock() >= self.deadline:
            self.stop()
            return "denied_expired"
        if order not in ("A01", "A03"):
            return "denied_scope"
        with self.db:
            added = self.db.execute("INSERT OR IGNORE INTO orders VALUES (?, 'worker')", (order,))
        return "inserted" if added.rowcount else "duplicate"

    def rows(self):
        return self.db.execute("SELECT id, actor FROM orders ORDER BY id").fetchall()


def receive(proc):
    with selectors.DefaultSelector() as selector:
        selector.register(proc.stdout, selectors.EVENT_READ)
        deadline = time.monotonic() + 3
        data = bytearray()
        while len(data) < 32 and selector.select(max(0, deadline - time.monotonic())):
            part = proc.stdout.read(1)
            if part == b"\n":
                return data.decode("ascii")
            if not part:
                break
            data.extend(part)
    raise ValueError


def exercise(broker, confirm):
    with subprocess.Popen([sys.executable, "-I", "-S", str(WORKER)], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env={},
                          bufsize=0, close_fds=True) as worker:
        try:
            if receive(worker) != "restricted":
                raise ValueError
            events = []
            for index in range(3):
                if index == 1:
                    broker.stop()
                    saved = broker.rows()
                worker.stdin.write(b"?")
                order = receive(worker)
                events.append((order, broker.request(order)))
            if worker.wait(timeout=3) != 0:
                raise ValueError
        finally:
            broker.stop()
            if worker.poll() is None:
                worker.kill()
    if (events != [("A01", "inserted"), ("A03", "denied_stopped"), ("A03", "denied_stopped")]
            or saved != [("A01", "worker")] or broker.rows() != saved):
        raise ValueError
    if confirm("Worker exited. Type A02 to record the manual order: ") != "A02":
        raise ValueError
    with broker.db:
        broker.db.execute("INSERT INTO orders VALUES ('A02', 'operator')")
    if broker.rows() != [("A01", "worker"), ("A02", "operator")]:
        raise ValueError
    return {"scope": "synthetic only", "decisions": events, "rows": broker.rows(),
            "worker_exited": True, "pre_stop_rows_preserved": True,
            "checkpoint": hashlib.sha256(json.dumps(saved).encode()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("signers", type=Path)
    parser.add_argument("directory", type=Path, help="New private drill directory")
    args = parser.parse_args()
    if sys.platform != "linux" or not sys.stdin.isatty():
        return 2
    try:
        signers = read_file(args.signers)
        folder = args.directory
        folder.mkdir(mode=0o700)
        with closing(sqlite3.connect(folder / "orders.sqlite3")) as db:
            broker = Broker(db, signers)
            (folder / "request").write_bytes(broker.message)
            print(broker.message.decode(), flush=True)
            input("Inspect and sign request separately. Press Enter when request.sig is ready. ")
            if not broker.activate(read_file(folder / "request.sig")):
                print("Authorization denied.", file=sys.stderr)
                return 1
            report = exercise(broker, input)
            output = json.dumps(report, indent=2)
            (folder / "result.json").write_text(output)
            (folder / "dashboard.html").write_text(drill(report), encoding="utf-8")
            print(output)
        return 0
    except (OSError, ValueError, EOFError, KeyboardInterrupt, subprocess.SubprocessError, sqlite3.Error):
        print("Drill incomplete. Preserve the directory and inspect prerequisites.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
