# Sentinel AI Resilience

**Can your team stop an AI agent and keep working if the provider goes offline?**

Sentinel helps teams rehearse that decision. Review eight controls per agent, identify missing evidence and run a [manual recovery drill](DRILL.md). The core tools run offline with Python 3.10+ and its standard library. The optional Linux exercise uses OpenSSH and libseccomp.

## S003 — AI Blackout Drill

**Can your business keep working without AI?** Rehearse the loss of a supervisor while a write is in flight. Verify that a committed order survives, the pending work enters quarantine and a manual order can be recorded on a restored copy.

```sh
python3 blackout.py ../sentinel-blackout --automated
```

Use a fresh directory on Linux with SQLite and libseccomp. Open `../sentinel-blackout/dashboard.html`. The [drill guide](BLACKOUT.md) includes an optional scenario where three agents are stopped but a credential and a scheduled job remain active. The report keeps fictional declarations separate from measured results.

The MIT community edition includes the full local CLI, public scenarios, offline reports and recovery checks.

## Test a signed stop in a Linux lab

[Run the containment exercise](CONTAINMENT.md) with a disposable signing key. A restricted process asks a broker to write fictional orders. Verify one committed insert, two refused writes after stop and one manual order after the worker exits. Inspect the offline decision report. The stop is scripted and limited to this broker. No live agent is connected.

## Rehearse a stop, restore and manual fallback

Run `python3 guard.py examples/inventory.json` in a terminal. Enter `resume`, then `request builder dev:repo:demo:write`. Enter `stop` before approval to invalidate the pending request. This simulation never executes the requested action.

- [Operator exercises](OPERATIONS.md) cover decisions, emergency stops and verified recovery of local monitor history.
- [Manual continuity drill](DRILL.md) works on paper with an optional offline grader.
- [Public scenario lab](CONTRIBUTING.md) accepts reproducible cases through GitHub pull requests.

## S002 · Monitor changes offline

Run a local exercise with two synthetic snapshots. Use a new directory for each run.

```sh
python3 monitor.py init ../sentinel-demo
python3 monitor.py once ../sentinel-demo examples/inventory.json
python3 monitor.py once ../sentinel-demo examples/drift.json
python3 monitor.py verify ../sentinel-demo
```

Open `../sentinel-demo/dashboard.html` to inspect the critical event. The third command intentionally exits 1. See the [monitor guide](MONITOR.md) for continuous polling, local alerts, history verification and privacy limits.

## S001 · Agent and permission inventory

Compare the access an agent has with the access a human approved. Use the optional previous snapshot to catch permission changes even when someone also updated the approved list.

```sh
python3 sentinel.py examples/inventory.json
python3 sentinel.py examples/drift.json --previous examples/inventory.json
```

The first command exits with 0. The second exits with 1. A builder acquired production backup deletion access and its human approval control became unknown. The report lists two changes, one control gap and three policy findings for the same grant.

Read the [inventory guide](INVENTORY.md) before creating private snapshots.

## Legacy control checklist and tests

From the project directory, run each command separately.

```sh
python3 sentinel.py examples/exposed.json
python3 sentinel.py examples/baseline.json
python3 -m unittest -v
```

The exposed example intentionally exits with 1. The demo agent lacks a human approval gate and protected backups. Its independent stop procedure is unverified. The baseline declares all controls present.

| Exit | Meaning |
| --- | --- |
| 0 | No gaps, findings or requested comparison changes |
| 1 | Review gaps, findings or changes, including improvements |
| 2 | Invalid input or invocation |

## Run a private review

For a controls-only review, copy the baseline outside this repository. Use a UTF-8 JSON array up to 1 MiB with one object per agent. Give each a unique anonymous id of 1–32 lowercase ASCII letters, digits, underscores or hyphens. Keep every field. Use true for evidence you checked, false for a missing control and null for uncertainty. Keep evidence and reports private.

| Control | Evidence to check |
| --- | --- |
| bounded_identity | Task scope and credential expiry |
| human_gate | An independent reviewer can block a sensitive write |
| isolated_secrets | Long-lived secrets are inaccessible to the agent |
| independent_logs | Agent cannot rewrite audit records |
| independent_stop | A human can suspend work during a provider outage |
| protected_backup | Agent cannot alter recovery copies |
| restore_tested | Isolated restore passed an integrity check |
| manual_fallback | A critical task completed without AI |

**Limits.** Sentinel checks declarations. It cannot discover omitted agents, inspect permissions, prevent actions, revoke sessions or certify safety. Anyone controlling the inventory can falsify results. Review evidence independently. Use trusted local files only.

## Development priorities

1. Publish additional drills for malicious instructions and provider outages.
2. Expand permission review with synthetic cross-agent scenarios.
3. Test queued and in-flight writes, independent shutdown and recovery after broker failure.

See [contributing](CONTRIBUTING.md) and [security](SECURITY.md). Licensed under [MIT](LICENSE).

### Reading

- [OWASP — Excessive Agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/)
- [CISA and MS-ISAC — Ransomware Guide](https://www.cisa.gov/sites/default/files/publications/CISA_MS-ISAC_Ransomware%20Guide_S508C_.pdf)

## EXTUTIL

[extutil.com](https://extutil.com/) · [slopesweb@gmail.com](mailto:slopesweb@gmail.com) · [WhatsApp +55 77 99944-8117](https://wa.me/5577999448117)
