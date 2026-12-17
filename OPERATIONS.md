# Operator exercises · S003–S006

Use only synthetic data. No command here connects to an agent, invokes a requested operation or changes real access. The simulator trusts the person at the keyboard. An agent with access to that terminal could impersonate the operator. Never connect this simulator to a production dispatcher.

## S003 · Review a request

Run `python3 guard.py examples/inventory.json` in an interactive terminal. Enter one line at a time.

```text
resume
request reviewer test:service:demo:read
request builder dev:repo:demo:write
```

The scoped read returns allow. For the pending write, check the printed agent and grant. Enter `approve TICKET` or `reject TICKET` with the printed ticket. Replay the same command and expect denial. A ticket represents one permission tuple, not a signed operation or authenticated user. Only synthetic decisions are printed.

| First matching condition | Result |
| --- | --- |
| Stopped, unknown agent or unknown access | Deny |
| Exact grant absent from either access list | Deny |
| Admin or access to secrets, identities, backups or audit resources | Deny |
| Any of the eight controls missing or unknown | Deny |
| Production access or any remaining non-read | Require operator decision |
| Remaining non-production reads | Allow |

Up to 32 pending requests per process. Each expires after 60 seconds on a monotonic clock. The inventory is reread before approval. A byte difference stops the exercise. Edits reverted between reads may go undetected. A malformed request or unreadable inventory stops an active session.

## S004 · Stop and resume

Request a second write. Enter `stop`, then request the read again. Expect denial. Enter `resume`, then try approving the old ticket. Expect denial again. Every resume clears the queue. Use `quit` to exit. Restarting always begins stopped. The exercise has no control over external processes, active jobs or credentials.

## S005 · Copy and restore the monitor history

After the [monitor exercise](MONITOR.md), pause the writer. Use a trusted checkpoint kept separately at recording time. Use fresh paths in trusted private directories and replace HEAD_DIGEST below. The same command handles backup and restore.

```sh
python3 recovery.py ../sentinel-demo ../offline-copy --head HEAD_DIGEST
python3 recovery.py ../offline-copy ../restored --head HEAD_DIGEST
python3 monitor.py verify ../restored --head HEAD_DIGEST
```

The source opens read-only. The copy is staged, checked for SQLite integrity and verified against the digest before creating the destination. Existing destinations are refused. Preserve the original if a check fails. Store the backup on separate protected media. The example alone does not provide physical separation or encryption.

Only the events database is copied. Retain the inventory, Python runtime and source independently. Use trusted databases only. A digest cannot establish the safety of arbitrary SQLite schema objects. A subsequent monitor check generates the dashboard again. Resume only after a human verifies the checkpoint, inventory and restored state.

## S006 · Offline operation

Print [DRILL.md](DRILL.md) in advance. Complete the paper exercise without the assistant, network or monitor. Record elapsed time and any missing instructions. The optional grader only checks the final fictional records.
