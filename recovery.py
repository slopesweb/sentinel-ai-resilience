"""Copy a verified monitor history into a new directory, without overwriting state."""
import argparse
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

from monitor import verify


def copy_history(source, destination, expected):
    path = (source / "events.sqlite3").resolve()
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as original:
        original.execute("BEGIN")
        count, head, _, _ = verify(original, expected)
        with TemporaryDirectory(dir=destination.parent) as tmp:
            staged = Path(tmp) / "events.sqlite3"
            with closing(sqlite3.connect(staged)) as replica:
                original.backup(replica)
                if replica.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError
                verify(replica, expected)
            destination.mkdir(mode=0o700)
            staged.rename(destination / "events.sqlite3")
    return count, head


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--head", required=True)
    args = parser.parse_args()
    try:
        count, head = copy_history(args.source, args.destination, args.head)
    except (OSError, ValueError, TypeError, RecursionError, sqlite3.Error):
        print("Copy failed. Check the trusted digest, source and new destination.", file=sys.stderr)
        return 2
    print(f"Verified {count} events at {head}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
