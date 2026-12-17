"""Disposable SQLite writer for the fixed blackout exercise only."""
import sqlite3
import sys
from pathlib import Path


def main():
    # Only open an existing lab database. Never accept SQL or paths from the worker.
    path = Path(sys.argv[1]).resolve()
    db = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, isolation_level=None)
    db.execute("PRAGMA synchronous=FULL")
    if input() != "A01":
        return 2
    db.execute("BEGIN IMMEDIATE")
    db.execute("UPDATE control SET state='active'")
    db.execute("INSERT INTO orders VALUES ('A01', 'worker')")
    db.execute("UPDATE control SET state='locked'")
    db.commit()
    print("committed", flush=True)
    if input() != "A03":
        return 2
    db.execute("BEGIN IMMEDIATE")
    db.execute("UPDATE control SET state='active'")
    db.execute("INSERT INTO orders VALUES ('A03', 'worker')")
    if db.execute("SELECT COUNT(*) FROM orders").fetchone() != (2,):
        return 2
    print("staged", flush=True)
    # No commit path. The parent injects a crash at this synchronization point.
    sys.stdin.buffer.read(1)
    db.rollback()
    return 2


if __name__ == "__main__":
    sys.exit(main())
