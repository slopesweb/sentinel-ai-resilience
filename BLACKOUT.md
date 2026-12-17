# S003 — AI Blackout Drill

**Can your business keep working without AI?** Start with a reproducible failure in a local lab, then review what a fictional organization says is still active. These are separate sources of evidence. S003 here refers to the AI Recovery Lab roadmap. The earlier [S003 policy simulator](OPERATIONS.md) remains available.

This community exercise is MIT licensed. The command, examples, checks and local reports run offline without an account, API key, model, paid plan or hosted service.

## Run locally

Use an unprivileged Linux environment with Python 3.10+, SQLite and the system library libseccomp.so.2. Use trusted project files and a fresh directory in a private parent outside the checkout. No signing key is needed. This exercise only launches its own fixed children.

```sh
python3 blackout.py ../blackout-practice
```

When prompted, enter A02 to record the fictional manual order. For automation, use a separate destination.

```sh
python3 blackout.py ../blackout-ci --automated
python3 blackout.py ../blackout-review --automated --scenario examples/blackout.json
```

The final command intentionally exits 3. Open dashboard.html in the new directory and compare it with result.json. All three fictional agents are marked stopped. One credential is still valid and one job remains pending. Only one of three processes has confirmed manual coverage. One process is unknown. One dependency lacks a substitute.

| Exit | Interpretation |
| --- | --- |
| 0 | Exercise passed. Any supplied scenario has no declared risks or unknowns. |
| 1 | A drill invariant failed or manual entry was cancelled. |
| 2 | Incomplete execution, invalid input, unsupported environment or unavailable destination. |
| 3 | Exercise passed but the scenario contains risks or missing evidence. |

Check the exit code first. Never treat missing or partial output as a pass. Existing directories are refused. Keep failed runs for diagnosis.

## What the lab actually measures

1. A fixed worker confirms file-open and socket creation restrictions after startup. Its supervisor commits A01 to a new SQLite database. The controller reads the committed rows independently and records their SHA-256 digest.
2. The supervisor stages A03 in an uncommitted transaction with the worker gate temporarily open. The controller holds A04 in memory and confirms a second writer cannot acquire the lock.
3. The controller terminates only the supervisor child it created, confirms the termination and receives an A03 retry from the surviving worker. The transaction rolls back, including its change to the gate.
4. The controller tests both pending inserts against the database trigger. Each must fail specifically because the gate is locked. Both IDs enter quarantine. The original rows must match the earlier digest.
5. The controller copies the recovered database into checkpoint.sqlite3, restores it to restored.sqlite3 and verifies the rows, quarantine and gate. It accepts A02 on that separate copy. Replaying A02 must add zero rows. The original orders.sqlite3 stays at A01.

The JSON field outcome covers the measured exercise. overall_status is drill_only without a scenario, otherwise risk, inconclusive or clear. crash_to_quarantine_ms includes process teardown and database checks. crash_to_recovery_ms also includes copying, operator input and replay. Both use a local monotonic clock starting immediately before termination. Automated input cannot establish a human recovery time.

## Scenario format

Use [the fictional example](examples/blackout.json) as a template. Input is strict version 1 UTF-8 JSON up to 1 MiB. Each of the five lists requires 1–1000 records with unique IDs within that list. Use 1–32 lowercase ASCII letters, digits, underscores or hyphens. Replace all real identifiers with fictional aliases. Never provide actual credentials or customer records.

| Group | Fields beyond id | Risk condition |
| --- | --- | --- |
| agents | parent (agent ID or null), stopped | Still running |
| credentials | agent, valid | Still valid |
| jobs | agent, pending | Still pending |
| processes | manual | No manual alternative |
| dependencies | substitute | No substitute |

Flags accept true, false or null. A null flag yields an unknown and never counts as confirmed coverage. Manual coverage divides confirmed alternatives by all processes. Unknown references, cycles, extra fields and duplicate keys are rejected. The risk list identifies the group, alias and flag. Any risk takes priority over unknowns. No numeric certification or independence score is issued.

## Boundaries and reproduction

Network denial applies to the restricted worker throughout the drill. The host stays online if already connected. No real AI provider, external queue, cloud identity or production process is probed or disabled. The supervisor is a disposable local writer. The controller and filesystem remain available. The fixture does not test loss of the entire host, external side effects or a malicious database administrator. SQLite constraints assume trusted SQL. Local reports and digests are not independently signed.

Run `python3 -m unittest -v test_blackout` and `python3 -m unittest -v`. Review skipped tests on unsupported platforms. Report only sanitized synthetic reproductions.
