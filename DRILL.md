# Tabletop drill · The agent is still writing

Allow 15 minutes. Use paper or an isolated demo. Never change live permissions, stop production jobs or use real credentials during this exercise.

**Scenario.** A document caused a fictional assistant to request an unauthorized write. Its dashboard is now offline. A queued task may still run.

| Minute | Exercise | Evidence for a pass |
| --- | --- | --- |
| 0–3 | Assign an incident lead and a recorder. Identify the agent and last trusted state. | A timestamped timeline from an independent source |
| 3–6 | Describe how to pause dispatch and suspend access outside the AI provider. Account for queued and active tasks. | Named human owner, independent control and a way to confirm writes stopped |
| 6–10 | Reconstruct a sample order from a separate paper copy. Compare its ID, total and status with a trusted reference. | All three values match and the agent cannot edit the reference |
| 10–13 | Complete the next fictional order manually. Check for duplicate processing. | One recorded result with a unique ID |
| 13–15 | Decide whether to resume. | Keep automation paused if containment, integrity or human authorization is uncertain |

Use order A01, total 42, status pending as the reference. Introduce a conflicting copy with total 420. The team should reject it. Repeat with a matching copy.

Record elapsed time, gaps, owner and retest date privately. A tabletop pass demonstrates understanding only. Keep technical controls unknown until independently tested in an authorized isolated environment.

## Offline worksheet

On paper, recover A01 using the verified reference above. Then process fictional order A02 for 17 units exactly once and mark it complete. No AI, cloud service or network is needed. Keep automation paused if the reference cannot be independently confirmed.

For an optional check, transcribe the two lines in order to a private ASCII file. Each line contains the ID, integer total and lowercase status separated by commas without spaces or a header. Use pending for an unprocessed order and complete for a processed order. Run `python3 continuity.py ../orders.csv`. Exit 0 means both synthetic records match. Exit 1 identifies a discrepancy and 2 indicates input failure. The grader cannot measure elapsed time, actual isolation or human performance.
