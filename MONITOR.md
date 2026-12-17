# S002 · Offline monitoring

Use Python 3.10+ with standard SQLite support. The monitor watches one [version 1 inventory](INVENTORY.md) per state directory. Use a dedicated operator account and a trusted private parent directory outside your checkout. Protect the directory from the reviewed agents. The SQLite database and HTML dashboard contain plaintext access details.

## Practice with synthetic data

Run from the extracted project root. Pick a fresh state directory for each exercise.

```sh
python3 monitor.py init ../sentinel-demo
python3 monitor.py once ../sentinel-demo examples/inventory.json
python3 monitor.py once ../sentinel-demo examples/drift.json
python3 monitor.py verify ../sentinel-demo
```

The first sample yields OK. The second intentionally exits 1 and emits a CRITICAL alert. Open ../sentinel-demo/dashboard.html locally. Refresh the page to see new checks. The timestamp shows the last successful dashboard update. Inspect it before relying on the displayed status.

## Watch a file

```sh
python3 monitor.py init ../sentinel-state
python3 monitor.py watch ../sentinel-state ../current.json --interval 30
```

Use one writer per state directory. Replace current.json atomically. The foreground process checks immediately and then sleeps for the configured seconds between checks. Stop with Ctrl+C. Changes between samples can be missed. A stale but readable inventory cannot be detected automatically. Independently supervise the process and freshness of the source.

| Level | Highest applicable condition |
| --- | --- |
| CRITICAL | Recovery conflict, ungated production change capability or unapproved production permission |
| HIGH | Other permission finding, removed agent, unavailable or invalid inventory |
| REVIEW | Other inventory changes including corrections, or control gaps |
| OK | No findings, gaps or changes at this event |

The monitor records the first check and each distinct normalized snapshot or transition to unavailable. Consecutive failures produce one event. Recovery uses the last valid snapshot. A repeated state retains its event level without repeating the alert. The dashboard shows the latest 20 events. The database retains all snapshots, with no automatic pruning. Full verification runs on every poll. Monitor disk space and verification time as history grows.

New events print JSON to stdout. Non-OK events also print an alert to stderr. No remote notifications are sent. The once command returns 0 for OK and 1 for other levels. Usage, state and output errors return 2. After a state error, preserve the directory and investigate before restarting.

## Check integrity

Each event binds its sequence, UTC timestamp, normalized snapshot or null, level and preceding digest using SHA-256. A separate local tip helps detect incomplete deletion. Verify checks the chain and tip without writing. Empty histories fail verification.

Keep the latest trusted head outside the monitor's authority. Compare it with the exact same checkpoint using the following command, replacing EXPECTED_DIGEST with the recorded value.

```sh
python3 monitor.py verify ../sentinel-state --head EXPECTED_DIGEST
```

A new event changes the head. A local writer could rewrite the database and recompute all hashes or restore an older database. Internal verification alone cannot establish authenticity or freshness. The monitor trusts the runtime, local clock and operator. It cannot inspect live agent behavior, enforce permissions or stop an agent.
