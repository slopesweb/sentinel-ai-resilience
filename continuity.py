"""Grade the synthetic paper exercise in DRILL.md using only Python."""
import json
from pathlib import Path
import sys


def grade(path):
    with path.open("rb") as stream:
        data = stream.read(4097)
    if len(data) > 4096:
        raise ValueError
    rows = data.decode("ascii").splitlines()
    expected = ["A01,42,pending", "A02,17,complete"]
    if len(rows) != 2 or any(len(row.split(",")) != 3 for row in rows):
        return ["record_count_or_format"]
    if len({row.split(",")[0] for row in rows}) != 2:
        return ["duplicate_order"]
    return [label for label, row, target in zip(("restore", "manual_entry"), rows, expected)
            if row != target]


def main():
    if len(sys.argv) != 2:
        return 2
    try:
        gaps = grade(Path(sys.argv[1]))
    except (ValueError, OSError):
        print("Unreadable drill sheet", file=sys.stderr)
        return 2
    print(json.dumps({"exercise": "synthetic orders", "gaps": gaps}))
    return int(bool(gaps))


if __name__ == "__main__":
    sys.exit(main())
